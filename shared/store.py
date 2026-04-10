import json
import time
from uuid import uuid4

from redis import Redis

from shared.config import settings
import shared.db as db
from shared.models import PipelineResult, QueryResponse, RequestRecord, StoredJob


class RedisStore:
    def __init__(self) -> None:
        self.redis = Redis.from_url(settings.redis_url, decode_responses=True)

    def _request_key(self, request_id: str) -> str:
        return f"request:{request_id}"

    def _cache_key(self, query: str) -> str:
        return f"cache:{query.strip().lower()}"

    def create_request(self, query: str) -> QueryResponse:
        cached = self.get_cached(query)
        if cached is not None:
            request_id = str(uuid4())
            now = time.time()
            record = RequestRecord(
                request_id=request_id,
                query=query,
                status="completed",
                created_at=now,
                updated_at=now,
                cached=True,
                result=cached["result"],
                source=cached["source"],
                citations=cached.get("citations", []),
                timings_ms=cached.get("timings_ms", {}),
            )
            self.redis.set(self._request_key(request_id), record.model_dump_json())
            db.insert_request(request_id, query, cache_hit=True)
            return QueryResponse(**record.model_dump())

        request_id = str(uuid4())
        now = time.time()
        record = RequestRecord(
            request_id=request_id,
            query=query,
            status="queued",
            created_at=now,
            updated_at=now,
        )
        self.redis.set(self._request_key(request_id), record.model_dump_json())
        self.redis.rpush(
            settings.queue_name,
            StoredJob(request_id=request_id, query=query).model_dump_json(),
        )
        db.insert_request(request_id, query, cache_hit=False)
        return QueryResponse(request_id=request_id, status="queued")

    def get_request(self, request_id: str) -> QueryResponse | None:
        raw = self.redis.get(self._request_key(request_id))
        if raw is None:
            return None
        return QueryResponse(**json.loads(raw))

    def set_processing(self, request_id: str) -> RequestRecord:
        record = self._load_record(request_id)
        record.status = "processing"
        record.updated_at = time.time()
        self._save_record(record)
        db.mark_processing(request_id)
        return record

    def set_completed(self, request_id: str, query: str, pipeline_result: PipelineResult) -> None:
        record = self._load_record(request_id)
        record.status = "completed"
        record.updated_at = time.time()
        record.result = pipeline_result.result
        record.source = pipeline_result.source
        record.citations = [citation.model_dump() for citation in pipeline_result.citations]
        record.timings_ms = pipeline_result.timings_ms
        self._save_record(record)
        db.mark_completed(request_id, pipeline_result.timings_ms)
        self.redis.setex(
            self._cache_key(query),
            settings.cache_ttl_seconds,
            json.dumps(
                {
                    "result": pipeline_result.result,
                    "source": pipeline_result.source,
                    "citations": [citation.model_dump() for citation in pipeline_result.citations],
                    "timings_ms": pipeline_result.timings_ms,
                }
            ),
        )

    def set_failed(self, request_id: str, error: str) -> None:
        record = self._load_record(request_id)
        record.status = "failed"
        record.updated_at = time.time()
        record.result = error
        self._save_record(record)
        db.mark_failed(request_id, error)

    def pop_job(self) -> StoredJob | None:
        item = self.redis.blpop(settings.queue_name, timeout=settings.worker_poll_seconds)
        if item is None:
            return None
        _, payload = item
        return StoredJob(**json.loads(payload))

    def get_cached(self, query: str) -> dict | None:
        raw = self.redis.get(self._cache_key(query))
        return None if raw is None else json.loads(raw)

    def queue_length(self) -> int:
        return int(self.redis.llen(settings.queue_name))

    def request_counts(self) -> dict[str, int]:
        counts = {"queued": 0, "processing": 0, "completed": 0, "failed": 0}
        for key in self.redis.scan_iter(match="request:*"):
            raw = self.redis.get(key)
            if raw is None:
                continue
            status = json.loads(raw)["status"]
            counts[status] = counts.get(status, 0) + 1
        return counts

    def _load_record(self, request_id: str) -> RequestRecord:
        raw = self.redis.get(self._request_key(request_id))
        if raw is None:
            raise KeyError(f"request {request_id} not found")
        return RequestRecord(**json.loads(raw))

    def _save_record(self, record: RequestRecord) -> None:
        self.redis.set(self._request_key(record.request_id), record.model_dump_json())
