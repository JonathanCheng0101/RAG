"""PostgreSQL persistence layer - thread-safe connection pool for high concurrency."""

import json
import logging
import time
from contextlib import contextmanager
from typing import Generator
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import psycopg2
import psycopg2.extras
import psycopg2.pool

from shared.config import settings

# One pool per process; threads borrow and return connections safely.
_pool: psycopg2.pool.ThreadedConnectionPool | None = None
logger = logging.getLogger(__name__)


def _build_dsn() -> str:
    dsn = settings.database_url
    sslmode = settings.database_sslmode
    if not sslmode:
        return dsn

    parsed = urlparse(dsn)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query.setdefault("sslmode", sslmode)
    return urlunparse(parsed._replace(query=urlencode(query)))


def _safe_dsn_details(dsn: str) -> dict[str, str | int | None]:
    parsed = urlparse(dsn)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    dbname = parsed.path.lstrip("/") or None
    return {
        "scheme": parsed.scheme or None,
        "host": parsed.hostname,
        "port": parsed.port,
        "dbname": dbname,
        "user": parsed.username,
        "sslmode": query.get("sslmode"),
    }


def _get_pool() -> psycopg2.pool.ThreadedConnectionPool:
    global _pool
    if _pool is None or _pool.closed:
        dsn = _build_dsn()
        try:
            _pool = psycopg2.pool.ThreadedConnectionPool(
                minconn=2,
                maxconn=100,
                dsn=dsn,
            )
        except Exception:
            logger.exception(
                "Failed to initialize PostgreSQL connection pool for %s",
                _safe_dsn_details(dsn),
            )
            raise
    return _pool


@contextmanager
def cursor() -> Generator[psycopg2.extensions.cursor, None, None]:
    pool = _get_pool()
    conn = pool.getconn()
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()
    finally:
        pool.putconn(conn)


def init_db() -> None:
    with cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS requests (
                id            TEXT PRIMARY KEY,
                query         TEXT NOT NULL,
                status        VARCHAR(20) NOT NULL,
                cache_hit     BOOLEAN DEFAULT FALSE,
                queued_at     DOUBLE PRECISION,
                started_at    DOUBLE PRECISION,
                completed_at  DOUBLE PRECISION,
                metadata      JSONB DEFAULT '{}'
            )
        """)
        # Index for analytics queries that filter/sort by time
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_requests_queued_at
            ON requests (queued_at DESC)
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_requests_status
            ON requests (status)
        """)


def insert_request(request_id: str, query: str, cache_hit: bool = False) -> None:
    with cursor() as cur:
        status = "completed" if cache_hit else "queued"
        now = time.time()
        cur.execute(
            """
            INSERT INTO requests (id, query, status, cache_hit, queued_at)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING
            """,
            (request_id, query, status, cache_hit, now),
        )


def mark_processing(request_id: str) -> None:
    with cursor() as cur:
        cur.execute(
            "UPDATE requests SET status = 'processing', started_at = %s WHERE id = %s",
            (time.time(), request_id),
        )


def mark_completed(request_id: str, timings_ms: dict) -> None:
    with cursor() as cur:
        cur.execute(
            """
            UPDATE requests
            SET status = 'completed', completed_at = %s, metadata = %s
            WHERE id = %s
            """,
            (time.time(), json.dumps({"timings_ms": timings_ms}), request_id),
        )


def mark_failed(request_id: str, error: str) -> None:
    with cursor() as cur:
        cur.execute(
            """
            UPDATE requests
            SET status = 'failed', completed_at = %s, metadata = %s
            WHERE id = %s
            """,
            (time.time(), json.dumps({"error": error}), request_id),
        )


def get_analytics() -> dict:
    with cursor() as cur:
        cur.execute("""
            SELECT
                COUNT(*)                                                       AS total_requests,
                SUM(CASE WHEN cache_hit THEN 1 ELSE 0 END)                    AS cache_hits,
                ROUND((AVG(completed_at - queued_at)
                    FILTER (WHERE completed_at IS NOT NULL))::numeric, 3)      AS avg_total_latency_s,
                ROUND((AVG(started_at   - queued_at)
                    FILTER (WHERE started_at IS NOT NULL))::numeric, 3)        AS avg_queue_wait_s,
                ROUND((AVG(completed_at - started_at)
                    FILTER (WHERE completed_at IS NOT NULL
                            AND started_at IS NOT NULL))::numeric, 3)          AS avg_processing_s,
                ROUND((PERCENTILE_CONT(0.95) WITHIN GROUP (
                    ORDER BY completed_at - queued_at
                ) FILTER (WHERE completed_at IS NOT NULL))::numeric, 3)        AS p95_total_latency_s,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END)         AS completed,
                SUM(CASE WHEN status = 'failed'    THEN 1 ELSE 0 END)         AS failed,
                SUM(CASE WHEN status IN ('queued', 'processing') THEN 1
                    ELSE 0 END)                                                AS in_flight
            FROM requests
        """)
        row = dict(cur.fetchone())

        # Per-minute breakdown - useful for load test graphs
        cur.execute("""
            SELECT
                DATE_TRUNC('minute', TO_TIMESTAMP(queued_at))    AS minute,
                COUNT(*)                                          AS requests,
                ROUND(AVG(completed_at - queued_at)::numeric, 3) AS avg_latency_s,
                ROUND(PERCENTILE_CONT(0.95) WITHIN GROUP (
                    ORDER BY completed_at - queued_at
                )::numeric, 3)                                    AS p95_latency_s
            FROM requests
            WHERE queued_at IS NOT NULL AND completed_at IS NOT NULL
            GROUP BY 1
            ORDER BY 1 DESC
            LIMIT 10
        """)
        recent = [dict(r) for r in cur.fetchall()]
        for r in recent:
            if r.get("minute") is not None:
                r["minute"] = r["minute"].isoformat()

    return {**row, "recent_minutes": recent}
