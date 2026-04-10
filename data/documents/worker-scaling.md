Title: Worker Scaling and Queue Dynamics
Location: cloud

When request arrival rate exceeds worker throughput, the queue grows and waiting time becomes a major component of end-to-end latency. Increasing the number of worker replicas can reduce backlog, but the improvement depends on whether retrieval, storage fetch, or generation is the current bottleneck.

Queue length is therefore a practical indicator of system pressure. If queue depth continues to increase even after adding workers, the team should examine slower downstream dependencies such as storage fetch latency, resource throttling, or uneven job duration.

Worker scaling is most effective when the workload is parallelizable and the main bottleneck sits inside the worker pipeline rather than at a shared external dependency.

Queue Theory and Worker Behavior

In a single-server queue model, the average number of requests waiting is proportional to the ratio of arrival rate to service rate. When arrival rate approaches service rate, queue length grows without bound. This is why small increases in traffic near the saturation point cause disproportionately large increases in latency.

A multi-worker system behaves differently. Adding workers increases the total service rate, which pushes the saturation point higher. However, if workers share a bottlenecked resource such as a rate-limited API or a single database connection pool, adding workers may not improve throughput proportionally.

The effective throughput of the worker pool is limited by the slowest shared resource. This is why profiling individual worker stages is necessary before scaling decisions are made. Simply adding more workers to a system bottlenecked at generation time will not reduce queue depth if generation is rate-limited.

Horizontal Scaling Strategies

Horizontal scaling for workers involves increasing the number of worker replicas. Each replica independently polls the queue and processes jobs. Because the queue is the only coordination mechanism, workers do not need to communicate with each other. This makes horizontal scaling straightforward from an operational standpoint.

The benefit of adding workers saturates when the bottleneck moves to a shared dependency. Common shared dependencies include the embedding model API, the vector store, the document storage service, and the database connection pool. Each of these must be evaluated when planning a scaling experiment.

In practice, worker count should be tuned to keep the queue depth near zero under normal load and allow some accumulation during traffic spikes. A queue that never fills means workers are idle and capacity is being wasted. A queue that continuously grows means the system is undersized.

Worker Resource Requirements

Each worker in the RAG pipeline consumes CPU and memory proportional to the size of the documents it processes. Embedding generation is CPU-intensive. Vector search with FAISS requires enough memory to hold the full index in RAM. Document loading from disk or network adds I/O wait time.

When sizing worker resources, the team should measure peak memory usage during processing of the largest documents in the corpus. If the FAISS index is large, workers may require significantly more memory than a naive estimate based on average document size.

CPU allocation affects embedding generation throughput. Insufficient CPU causes workers to queue internally, increasing per-request processing time even when the external queue is empty. The target is to allocate enough CPU so that embedding generation is not the internal bottleneck.

Autoscaling Considerations

Autoscaling workers based on queue depth is more responsive than scaling based on CPU utilization alone. Queue depth directly reflects processing backlog, while CPU utilization may remain low even when latency is degraded due to I/O wait.

A typical autoscaling policy for workers targets a queue depth of fewer than 10 items per worker. If queue depth exceeds this threshold for more than 2 minutes, a scale-out event is triggered. Scale-in events are delayed by 5 minutes to prevent oscillation.

Cooldown periods prevent thrashing. Without a cooldown, the autoscaler may add and remove workers faster than new instances can start and register. A minimum cooldown of 3 minutes between scale events is recommended for worker services with startup times under 60 seconds.

Uneven Job Duration

When job duration varies significantly, some workers may finish quickly while others take much longer. This creates an uneven load distribution where fast workers become idle while slow workers hold long-running jobs.

Long-running jobs caused by on-prem document retrieval are a common source of duration variance. A worker processing a query that requires fetching from the on-prem service may take 2 to 4 times longer than a worker handling a cloud-only query. If the on-prem service becomes slow, those workers are effectively removed from the pool for the duration of the slow fetch.

Timeouts on individual pipeline stages help bound the worst-case job duration. If the on-prem fetch times out, the worker falls back to the snippet from the vector search result and continues processing. This prevents a single slow dependency from occupying a worker indefinitely.

Worker Health and Failure Recovery

Workers are stateless by design. If a worker crashes during processing, the job is not automatically retried because the queue uses a pop-based model where the job is removed from the queue when it is retrieved. Implementing retry requires either a dead letter queue or a visibility timeout pattern.

With the current Redis-based queue, a crashed worker results in a lost job. The job status in Redis remains as processing and is never updated to completed or failed. The API will return the processing status indefinitely if polled.

To detect stuck jobs, the system should periodically scan for requests that have been in the processing state for longer than the maximum expected job duration. These jobs can be marked as failed and optionally requeued. The scan interval should be shorter than the maximum job timeout to avoid large numbers of stuck jobs accumulating.

Worker monitoring should track the number of jobs processed per minute, the per-stage timing breakdown, and the error rate. A sudden drop in jobs processed per minute without a corresponding drop in queue depth indicates that workers have become slow or are crashing silently.

Scaling Experiments and Measurement

To measure the effect of worker scaling, the experiment should hold concurrency and total request count constant while varying the number of workers. Each configuration should run long enough to allow the queue to reach steady state, which typically takes 2 to 5 minutes depending on arrival rate and processing time.

Metrics to collect during each experiment run include average end-to-end latency, p95 and p99 latency, queue depth over time, cache hit rate, worker utilization, and error rate. Queue depth over time is particularly informative because it shows whether the system is keeping up with load or falling behind.

The expected outcome of adding workers is a reduction in queue wait time and therefore a reduction in average and tail latency. If adding workers does not reduce latency, the bottleneck is likely at a shared dependency and the investigation should shift to that component.

Diminishing Returns

The benefit of adding workers diminishes as the shared dependency becomes the bottleneck. This inflection point can be identified by plotting latency versus worker count. Initially, latency decreases steeply as workers are added. The curve flattens as the shared bottleneck is approached, and eventually adding more workers has no effect.

At this point, improving throughput requires addressing the shared bottleneck directly. Options include increasing rate limits on external APIs, adding read replicas to the database, sharding the vector store, or caching intermediate results to reduce repeated work on shared resources.

Understanding where the inflection point falls in the worker count curve is valuable for capacity planning. It defines the practical maximum throughput of the current architecture and informs decisions about when infrastructure changes are needed.
