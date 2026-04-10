Title: Hybrid Cloud and On-Prem Retrieval
Location: onprem

Hybrid retrieval introduces latency variance because some documents can be fetched from fast cloud storage while others still live in slower on-prem systems. Even when vector search is quick, the total response time is often determined by the slowest document fetch.

This makes storage location an important factor in performance analysis. A query that retrieves mostly cloud documents may complete quickly, while a query that depends on on-prem documents can take much longer and increase queue wait time for later requests.

In a distributed evaluation, hybrid retrieval is useful because it reproduces a realistic enterprise constraint rather than an idealized all-cloud architecture.

On-Prem Infrastructure Characteristics

On-premises infrastructure introduces constraints that cloud systems do not have. Network bandwidth between the on-prem data center and the cloud environment is limited and shared. Peak usage periods cause congestion that increases fetch latency unpredictably.

Legacy storage systems on-premises often lack the performance optimizations available in cloud object storage. Random access patterns that are fast in cloud storage may be slow on spinning disk arrays or legacy NAS systems. Sequential read patterns perform better but may not match the access patterns of a document retrieval system.

Authentication and authorization for on-prem systems often involves additional round trips to internal identity providers. These round trips add latency that does not appear in cloud-to-cloud requests. In some environments, token refresh adds several hundred milliseconds to the first request after a period of inactivity.

Firewall rules and network policies between the cloud and on-prem environments can cause intermittent failures that are difficult to reproduce in testing. Packet filtering, intrusion detection systems, and VPN concentrators can all introduce latency or drop connections under certain traffic patterns.

Latency Modeling

The latency distribution for on-prem fetches is not normal. It has a long tail caused by occasional slow responses from legacy systems, network congestion, and retry behavior. Using average latency to represent on-prem performance significantly underestimates the impact on user experience.

A realistic model uses a base latency plus a random component drawn from a heavy-tailed distribution. This produces a mix of fast responses and occasional very slow responses that better reflects what users actually experience.

For performance experiments, simulating on-prem latency with a uniform distribution between a minimum and maximum value is a simplification that understates variance. If the goal is to measure how the system handles variable fetch times, the distribution should include a small probability of very long fetches, similar to what a real on-prem system produces.

The p95 and p99 latency for on-prem fetches are more important than the average for capacity planning. Tail latencies determine how long workers are occupied processing on-prem queries and therefore how many workers are needed to maintain acceptable queue depth.

Fallback Strategies

When on-prem retrieval fails or times out, the system has several options. The simplest is to return an error for the affected request. This is safe but results in a poor user experience for queries that require on-prem documents.

A better approach is to fall back to the snippet extracted during vector search. The snippet is a portion of the document text that was stored in the vector index. It may be shorter or less complete than the full document, but it allows the system to generate a partial answer rather than failing entirely.

Graceful degradation can also involve routing the request to a secondary on-prem site if one exists. Secondary sites may have stale data but provide better availability than the primary site during outages. The system should track which site was used so that the user can be informed if the result may be based on older data.

Timeout values for on-prem fetches should be set conservatively. A timeout that is too short will cause unnecessary fallbacks during periods of normal but slow performance. A timeout that is too long will tie up workers during actual outages, reducing system capacity precisely when it is most needed.

Document Routing

The decision about which documents live in cloud storage versus on-prem storage is made based on data sensitivity, regulatory requirements, and migration progress. Sensitive documents that cannot leave the on-prem environment are served from there regardless of the latency impact.

Document metadata includes the storage location so that the retrieval layer can route fetch requests to the correct backend. Location metadata is set when documents are ingested and is stored as part of the document record.

Migration of documents from on-prem to cloud storage is a gradual process. The system must support mixed-location corpora during the migration period. Routing logic must be updated atomically with the actual data move to avoid requests being sent to the wrong location.

Routing tables that map document identifiers to storage locations must be kept consistent across all worker replicas. In a distributed system, stale routing information can cause fetch failures after a migration. A central routing configuration with version tracking helps prevent this problem.

Performance Isolation

To prevent on-prem slowness from affecting cloud-only queries, the system can use separate worker pools for on-prem and cloud queries. On-prem workers handle only queries that require on-prem document fetches. Cloud workers handle the remainder. This ensures that a slow on-prem response does not occupy a worker that could be processing fast cloud queries.

Worker pool separation requires routing logic at the queue level. When a job is pushed into the queue, the API must determine whether it requires on-prem access and route it to the appropriate sub-queue. Workers subscribe to one or both queues depending on their configuration.

The tradeoff is that separate pools are less flexible. If on-prem traffic is low and cloud traffic is high, on-prem workers may be idle while cloud workers are overloaded. A mixed-pool approach with a timeout-based fallback allows workers to accept on-prem jobs only when the on-prem queue depth is below a threshold.

Monitoring Hybrid Systems

Hybrid retrieval systems require monitoring at the boundary between cloud and on-prem. Latency and error rate for on-prem fetches should be tracked separately from cloud fetches to isolate the source of any degradation.

Connectivity health between the cloud and on-prem environment should be monitored continuously. Synthetic probes that make small fetch requests to the on-prem service at regular intervals can detect degradation before it affects real user traffic.

On-prem system health metrics such as storage utilization, CPU usage, and network bandwidth should be accessible to the cloud monitoring system. Without visibility into on-prem infrastructure, it is difficult to distinguish between problems on the cloud side and problems on the on-prem side.

Alert routing for on-prem issues must reach the team responsible for on-prem infrastructure, which is often a different team from the one responsible for the cloud service. Cross-team escalation paths should be documented and tested before an actual incident occurs.

Cache Implications for Hybrid Retrieval

Caching is especially valuable for queries that require on-prem document fetches because it eliminates the slow fetch entirely on subsequent requests. A query that would normally take 3 seconds due to on-prem retrieval latency can be served in under 100 milliseconds if the result is in cache.

Cache hit rate for on-prem queries tends to be higher than for cloud-only queries in operational knowledge bases because on-prem documents often contain stable reference material such as legacy system documentation and compliance policies that multiple users need.

When on-prem results are cached, the cache TTL must be chosen carefully. On-prem systems may be updated less frequently than cloud systems, but changes can be significant when they do occur. A TTL of several hours is often appropriate, with explicit invalidation when documents are updated.

Cache warming for on-prem queries is particularly valuable. Pre-populating the cache with results for common on-prem queries during off-peak hours eliminates the latency penalty for those queries during peak traffic. The warming process runs the full retrieval pipeline, so it must be scheduled when worker capacity is available.
