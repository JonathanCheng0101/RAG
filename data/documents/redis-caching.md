Title: Redis Caching for Repeated Queries
Location: cloud

Redis reduces repeated work in a RAG pipeline by storing completed answers for previously seen queries. When the same or a very similar query appears again, the API can serve the cached answer immediately instead of sending the request through retrieval and generation a second time.

This behavior lowers average latency and also protects downstream workers from unnecessary load. In a scaling experiment, a higher cache hit rate often leads to smaller queue sizes, lower worker utilization, and more stable tail latency under bursty traffic.

Caching is especially useful for internal knowledge bases because many users ask overlapping operational questions such as runbook procedures, deployment checks, and incident response steps.

Cache Key Design

The cache key determines which queries are considered equivalent and can share a cached result. The simplest approach is to use the exact query string as the key after normalizing whitespace and converting to lowercase. This ensures that queries that differ only in formatting are treated as identical.

Semantic cache keys use an embedding of the query rather than the literal text. Two queries that mean the same thing but use different words will have embeddings that are close in vector space, allowing the cache to return a hit even when the exact strings differ. Semantic caching requires a similarity threshold to determine how close two embeddings must be to count as a match.

The tradeoff in semantic caching is between precision and recall. A low threshold means only very similar queries match, which is safe but misses opportunities to serve cached results. A high threshold means more queries match, which improves cache hit rate but risks returning results that are not quite right for the query.

For operational knowledge bases where query intent is consistent and predictable, a normalized exact-match key is often sufficient and avoids the complexity of semantic comparison. Semantic caching is more valuable in consumer-facing systems where query phrasing varies widely.

Cache TTL Strategy

Time-to-live determines how long a cached result remains valid. Short TTL values ensure freshness but reduce hit rate. Long TTL values improve hit rate but risk serving stale results.

For a document corpus that changes infrequently, a TTL of several hours or even a full day is appropriate. The risk of stale results is low because the underlying documents do not change often. For a corpus that is updated frequently, a shorter TTL or an explicit invalidation mechanism is needed.

Query-specific TTL can be implemented by inspecting the query content and applying different TTLs based on query type. Queries about static facts such as retention policies and SLA targets can have long TTLs. Queries about current system state should have short TTLs or bypass the cache entirely.

Cache warming is the practice of pre-populating the cache with results for expected queries before traffic arrives. This is useful for predictable query patterns such as shift-change operational questions that spike at the same time each day. Warming eliminates cold-start latency for those queries.

Eviction Policies

Redis supports multiple eviction policies that determine which keys are removed when memory is full. The LRU policy removes the least recently used keys first. This works well for query caches because popular queries stay in cache while infrequent queries are evicted.

The LFU policy removes the least frequently used keys, which is better at retaining keys that are used regularly even if they were not used recently. For operational knowledge bases where certain runbook entries are queried daily, LFU may outperform LRU.

The TTL-based eviction policy removes the key with the shortest remaining TTL first. This is useful when different keys have very different TTLs and you want to ensure that keys close to expiration are cleared before recently added keys.

Memory sizing for the cache should be based on the number of unique queries expected within the TTL window, multiplied by the average result size. Undersizing the cache causes frequent evictions, which reduces hit rate. Oversizing wastes memory that could be used for other purposes.

Cache Stampede Prevention

A cache stampede occurs when many requests for the same key arrive simultaneously, all find a cache miss, and all attempt to generate the result at the same time. This creates a sudden spike in worker load that can overwhelm the system.

Probabilistic early expiration is one mitigation strategy. Before the TTL expires, some requests are treated as cache misses even though the key is still valid, allowing the result to be refreshed in the background while most requests are still served from cache. This spreads the refresh work over time rather than concentrating it at expiration.

Mutex-based locking prevents multiple workers from generating the same result simultaneously. When a cache miss is detected, the first request acquires a lock, generates the result, and populates the cache. Other requests wait for the lock to be released and then read from cache. This eliminates redundant work but adds latency for the requests that wait.

Request coalescing is a related technique where multiple identical in-flight requests are deduplicated at the API level. Instead of each request independently checking the cache and queuing a job, the API detects that the same query is already being processed and returns the same job identifier to all waiting requesters. All of them poll the same request ID and receive the result when it is ready.

Multi-Level Caching

A multi-level cache hierarchy uses Redis as a fast shared cache and an in-process cache as an even faster local cache. The in-process cache stores the most recently used results in application memory, eliminating the network round trip to Redis for very hot queries.

The in-process cache must be small because application memory is limited. It should use LRU eviction and a very short TTL to ensure consistency with Redis. When the in-process cache misses, the request falls through to Redis. When Redis misses, the request goes to the worker pipeline.

Multi-level caching is most beneficial when a small number of queries account for a large fraction of traffic. In these cases, the in-process cache absorbs most requests without any network I/O. For workloads with uniform query distributions, the benefit is smaller.

Cache Monitoring

Cache hit rate is the primary metric for evaluating cache effectiveness. A hit rate below 30 percent suggests that the query distribution is too diverse for the current TTL and key design. A hit rate above 80 percent suggests that the cache is well-matched to the workload.

Cache miss latency, which is the latency for requests that must go through the full pipeline, should be tracked separately from cache hit latency. Mixing the two in a single average can mask changes in system performance. If the hit rate increases while miss latency increases, the average may remain stable even though the system is degrading for uncached queries.

Memory utilization and eviction rate should be monitored to detect memory pressure. A rising eviction rate combined with a falling hit rate indicates that the cache is too small for the current workload. Adding memory or reducing TTL can address this.

Cache error rate tracks failures to read from or write to Redis. A non-zero error rate means some requests are bypassing the cache even though they could be served from it. Cache errors should be rare in a healthy system and should trigger investigation when they appear.

Redis Cluster Considerations

In a high-traffic system, a single Redis instance may become a bottleneck. Redis Cluster distributes keys across multiple nodes using consistent hashing. Each node handles a subset of the keyspace, allowing the total throughput to scale with the number of nodes.

Cache key distribution must be considered when using Redis Cluster. If many keys hash to the same slot, one node becomes a hot spot. Monitoring per-slot key distribution and command rate helps identify this pattern.

Replication in Redis Cluster provides fault tolerance. Each primary node has one or more replicas. If a primary fails, a replica is promoted. During the failover, requests that hit the affected slot may experience increased latency or errors. Applications should be designed to handle cache errors gracefully by falling through to the worker pipeline.

Network bandwidth is a constraint for large cached values. If individual cache entries are large, the bandwidth required to serve cache hits may become significant. Compression can reduce bandwidth at the cost of CPU. The tradeoff depends on the relative cost of bandwidth and CPU in the deployment environment.
