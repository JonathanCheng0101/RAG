"""
Concurrent load test for the RAG API.

Usage:
    python scripts/load_test.py --concurrency 20 --total 100
    python scripts/load_test.py --concurrency 5 --total 50 --url http://localhost:8000
"""

import argparse
import asyncio
import random
import statistics
import time
import uuid

import httpx

QUERIES = [
    # Project Atlas Operations
    "What is the disaster recovery RTO for Project Atlas?",
    "Which regions are supported for production traffic?",
    "How long are audit logs retained?",
    "When should the on-call engineer page the database team?",
    "What are the SLA targets for the API?",
    "What is the on-call escalation policy?",
    "What is the RPO for Project Atlas?",
    "How long are search events stored?",
    "What happens after a severity one incident is resolved?",
    "What is the p95 latency alert threshold?",
    "How long must staging run before a production deployment?",
    "What is the error budget burn rate alert threshold?",
    "How long are debug traces retained?",
    "What is the deployment canary size?",
    "How many regions does Project Atlas serve?",
    # Caching
    "How does the caching layer work?",
    "What is the cache TTL strategy?",
    "How does Redis reduce worker load?",
    "What is a cache stampede and how is it prevented?",
    "What eviction policy should be used for query caches?",
    "How does cache hit rate affect queue depth?",
    "What is request coalescing?",
    "How does multi-level caching work?",
    "What metrics indicate cache memory pressure?",
    "How does semantic caching differ from exact-match caching?",
    "What is probabilistic early expiration?",
    "How does cache warming work?",
    # Worker Scaling
    "What happens when the queue grows too large?",
    "How are workers scaled?",
    "What is backpressure in this system?",
    "How does worker count affect queue depth?",
    "What causes uneven job duration across workers?",
    "How does autoscaling for workers differ from CPU-based scaling?",
    "What happens when a worker crashes mid-job?",
    "What is the saturation point for a worker pool?",
    "How should worker memory be sized for FAISS?",
    "What is the cooldown period for worker autoscaling?",
    "How do you detect stuck jobs in the processing state?",
    "What is the diminishing returns point when adding workers?",
    # RAG Pipeline
    "How are embeddings generated?",
    "How does FAISS perform vector search?",
    "What is the optimal chunk size for document retrieval?",
    "How does TF-IDF scoring combine with vector similarity?",
    "What happens when retrieved chunks are not relevant?",
    "How does parallel retrieval improve performance?",
    "What is result streaming in a RAG pipeline?",
    "How does chunk overlap prevent information loss?",
    "What is the tradeoff between chunk size and retrieval precision?",
    "How are embeddings cached to avoid repeated API calls?",
    # Hybrid Retrieval
    "How does hybrid retrieval affect latency?",
    "How does the system handle on-prem document retrieval?",
    "What fallback strategies exist for on-prem retrieval failures?",
    "How does the system route documents to cloud versus on-prem storage?",
    "What causes latency variance in hybrid retrieval?",
    "How does the on-prem network constraint affect performance?",
    "What timeout value should be used for on-prem fetches?",
    "How does caching help for on-prem queries specifically?",
    "What is worker pool separation for hybrid retrieval?",
    "How should on-prem latency be modeled for experiments?",
    # Observability
    "What metrics are tracked per request?",
    "How is end-to-end latency decomposed into stages?",
    "What is the difference between p95 and average latency?",
    "How does distributed tracing help in hybrid systems?",
    "What is tail-based sampling for traces?",
    "How should alerts be structured to avoid alert fatigue?",
    "What is anomaly detection and how does it complement threshold alerts?",
    "How does log sampling work at high traffic rates?",
    "What is a burn rate alert?",
    # Security
    "How are service credentials managed and rotated?",
    "What encryption standard is used for data at rest?",
    "How does just-in-time privileged access work?",
    "What is the vulnerability patching SLA for critical issues?",
    "How are audit logs protected from tampering?",
    # Incident Response
    "What are the severity levels for incidents?",
    "What is the first action after acknowledging an alert?",
    "What is blameless incident response?",
    "How does root cause analysis use the five whys technique?",
    "What is the post-incident customer summary deadline?",
]


def make_unique_query(query: str, unique: bool) -> str:
    """Append a unique suffix to bypass cache when needed."""
    if unique:
        return f"{query} [{uuid.uuid4().hex[:6]}]"
    return query


async def send_request(
    client: httpx.AsyncClient,
    base_url: str,
    query: str,
    semaphore: asyncio.Semaphore,
    results: list,
) -> None:
    async with semaphore:
        start = time.perf_counter()
        try:
            # Submit to async queue (decoupled path)
            r = await client.post(f"{base_url}/queries", json={"query": query}, timeout=10)
            r.raise_for_status()
            request_id = r.json()["request_id"]

            # Poll until completed
            for _ in range(60):
                poll = await client.get(f"{base_url}/queries/{request_id}", timeout=5)
                poll.raise_for_status()
                data = poll.json()
                if data["status"] in ("completed", "failed"):
                    break
                await asyncio.sleep(0.5)

            elapsed = time.perf_counter() - start
            results.append({
                "status": data["status"],
                "cached": data.get("cached", False),
                "elapsed_s": round(elapsed, 3),
                "timings_ms": data.get("timings_ms", {}),
            })
        except Exception as exc:
            elapsed = time.perf_counter() - start
            results.append({"status": "error", "cached": False, "elapsed_s": round(elapsed, 3), "error": str(exc)})


async def run(base_url: str, concurrency: int, total: int, no_cache: bool = False) -> None:
    semaphore = asyncio.Semaphore(concurrency)
    results: list = []

    queries = [make_unique_query(QUERIES[i % len(QUERIES)], no_cache) for i in range(total)]

    print(f"Starting load test: {total} requests, concurrency={concurrency}, target={base_url}")
    wall_start = time.perf_counter()

    async with httpx.AsyncClient() as client:
        tasks = [
            send_request(client, base_url, q, semaphore, results)
            for q in queries
        ]
        await asyncio.gather(*tasks)

    wall_elapsed = time.perf_counter() - wall_start

    completed = [r for r in results if r["status"] == "completed"]
    failed    = [r for r in results if r["status"] in ("failed", "error")]
    cached    = [r for r in completed if r["cached"]]
    latencies = [r["elapsed_s"] for r in completed]

    print("\n== Results ==================================")
    print(f"  Total requests   : {total}")
    print(f"  Completed        : {len(completed)}")
    print(f"  Failed / errors  : {len(failed)}")
    print(f"  Cache hits       : {len(cached)} ({100*len(cached)//max(len(completed),1)}%)")
    print(f"  Wall time        : {wall_elapsed:.2f}s")
    print(f"  Throughput       : {total/wall_elapsed:.1f} req/s")
    if latencies:
        print(f"\n== Latency (client-side, seconds) ========")
        print(f"  avg             : {statistics.mean(latencies):.3f}")
        print(f"  median          : {statistics.median(latencies):.3f}")
        print(f"  p95             : {sorted(latencies)[int(len(latencies)*0.95)]:.3f}")
        print(f"  max             : {max(latencies):.3f}")
        print(f"  min             : {min(latencies):.3f}")

    # Per-stage latency breakdown (cache misses only, where timings_ms is populated)
    non_cached = [r for r in completed if not r["cached"] and r.get("timings_ms")]
    if non_cached:
        stages = {}
        for r in non_cached:
            for stage, ms in r["timings_ms"].items():
                stages.setdefault(stage, []).append(ms)
        print(f"\n== Pipeline Stage Latency (avg ms, cache-miss only, n={len(non_cached)}) ==")
        total_stage_avg = 0
        for stage, values in stages.items():
            avg_ms = statistics.mean(values)
            total_stage_avg += avg_ms
            print(f"  {stage:<22} : {avg_ms:7.1f} ms")
        print(f"  {'total (sum of stages)':<22} : {total_stage_avg:7.1f} ms")
    if failed:
        print(f"\n== Errors ====================================")
        for r in failed[:5]:
            print(f"  {r}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--total", type=int, default=50)
    parser.add_argument("--no-cache", action="store_true", help="Bypass cache by making each query unique")
    args = parser.parse_args()
    asyncio.run(run(args.url, args.concurrency, args.total, args.no_cache))


if __name__ == "__main__":
    main()
