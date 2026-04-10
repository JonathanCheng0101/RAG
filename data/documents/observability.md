Title: Observability for Bottleneck Analysis
Location: cloud

To diagnose bottlenecks in a RAG service, the system should record queue wait time, retrieval time, document fetch time, generation time, cache hit rate, and total request latency. These measurements reveal whether the system is limited by backlog, compute, or external I/O.

Request state transitions such as queued, processing, completed, and failed should be captured with timestamps. When combined with infrastructure metrics, these application-level events make it easier to explain why latency changes as concurrency rises.

A useful experiment compares low concurrency and high concurrency runs while keeping the query mix constant. That isolates the effect of load from the effect of different document paths.

Instrumentation Strategy

Effective observability begins with consistent instrumentation at every stage of the request lifecycle. Each stage should record its start time, end time, and any relevant metadata such as the number of documents retrieved or the size of the response generated. This data is stored alongside the request record and can be aggregated for analysis.

The instrumentation should be lightweight enough not to affect the measurements it is recording. A common mistake is adding synchronous database writes inside each pipeline stage, which adds latency to the measurement and distorts the results. Buffered or asynchronous writes are preferred.

Trace identifiers should propagate through all stages so that a complete end-to-end trace can be reconstructed for any request. When a request moves from the API to the queue to the worker, the same request identifier is used throughout, making it possible to join records from different components.

Latency Decomposition

End-to-end latency can be decomposed into the time spent in each stage of the pipeline. For a typical RAG request, the stages are queue wait time, embedding generation, vector search, document fetch, response generation, and result storage.

Queue wait time is the time between when the job is pushed into the queue and when a worker picks it up. This stage is sensitive to worker count and arrival rate. High queue wait time indicates that workers cannot keep up with incoming requests.

Embedding generation time depends on the model being used and whether the embedding is computed locally or via an external API. External API calls add network latency and may be subject to rate limits. Caching embeddings for repeated queries can eliminate this stage entirely.

Vector search time is typically fast for FAISS with a small corpus. As the corpus grows, search time increases. For very large corpora, approximate nearest neighbor algorithms are used to keep search time bounded.

Document fetch time varies significantly based on whether the document is in cloud storage or on-prem. Cloud fetches are typically fast and consistent. On-prem fetches are slower and more variable due to network conditions and legacy system performance.

Response generation time depends on the model and the length of the context. Longer contexts take more time. Generation time is also affected by the inference infrastructure, including GPU availability and batch size.

Metrics Design

Good metrics are high-cardinality where needed and low-cardinality elsewhere. Request latency should be recorded as a histogram with enough buckets to accurately represent the distribution. Using only averages hides the tail behavior that matters most for user experience.

Counter metrics track cumulative events such as total requests completed, total cache hits, and total errors. Gauges track current state such as queue depth, active worker count, and current cache size. Histograms track distributions such as latency and document size.

Rate-of-change metrics derived from counters are useful for alerting. The rate of errors per second is more useful than the total error count because it is comparable across time periods of different lengths. Alerting on rates rather than totals prevents alert fatigue during traffic spikes.

Dashboards should be organized by user journey rather than by service. A dashboard for the search request flow shows all stages from API ingestion through result delivery. This layout helps the on-call engineer quickly identify where in the pipeline a degradation is occurring.

Log Management

Structured logging enables programmatic analysis of log data. Each log line should be a JSON object with consistent fields including timestamp, request identifier, service name, severity level, and the log message. Additional fields can be added as needed for specific events.

Log sampling is used to control volume without losing important signals. At low traffic rates, all requests are logged. At high traffic rates, sampling rates are applied so that a representative subset of requests is logged at full detail. Errors and slow requests are always logged at full detail regardless of sampling rate.

Log retention is configured based on the type of log. Application logs are retained for 30 days. Security audit logs are retained for 365 days. Debug traces are retained for 7 days. Retention policies are enforced automatically by the log management system.

Log-based metrics extract structured data from logs and convert it into time series metrics. This allows log data to feed into the same alerting and dashboarding system as instrumented metrics. Common log-based metrics include request rate, error rate, and the distribution of queue wait times.

Distributed Tracing

Distributed tracing captures the complete path of a request through a distributed system. Each component adds a span to the trace, recording the operation it performed and the time it took. The spans are assembled into a trace tree that shows the causal relationship between operations.

Tracing is particularly valuable for diagnosing latency in hybrid systems where requests pass through both cloud and on-prem components. The trace shows exactly how much time was spent in each location and makes it easy to identify which component added the most latency.

Sampling strategy for traces must balance completeness against cost. Head-based sampling decides at the beginning of a request whether to trace it. Tail-based sampling collects traces for all requests but only retains the ones that are interesting, such as slow requests or requests with errors. Tail-based sampling is more expensive but captures more of the anomalies that matter.

Trace data is stored separately from log data because of its size and access patterns. Traces are typically queried by request identifier or by trace characteristics such as duration or error presence. Trace storage is sized to retain at least 48 hours of full-resolution trace data.

Alerting Best Practices

Alerts should fire on symptoms, not causes. An alert on high p95 latency is more useful than an alert on high CPU utilization because it directly reflects user impact. CPU utilization may be high without any user-visible degradation, or latency may be high due to I/O wait even when CPU is low.

Multi-window alerting uses multiple time windows to distinguish between transient spikes and sustained degradation. An alert that requires the condition to be true for both a 5-minute and a 60-minute window will not fire for brief spikes but will catch sustained issues quickly.

Runbook links should be included in every alert. The runbook describes the likely causes of the alert, the steps to investigate, and the actions to take in each scenario. An alert without a runbook forces the on-call engineer to investigate from scratch under pressure, which increases resolution time.

Alert routing ensures that alerts reach the right team. Infrastructure alerts go to the platform team. Application alerts go to the application team. Security alerts go to the security team with mandatory escalation to the CISO for critical findings. Alert routing configuration is reviewed quarterly.

Anomaly Detection

Statistical anomaly detection identifies unusual patterns without requiring manually defined thresholds. Common approaches include comparing current metrics to the same time window in previous weeks, detecting sudden changes using rate-of-change analysis, and using moving averages to separate signal from noise.

Anomaly detection is complementary to threshold-based alerting. Thresholds catch known bad states. Anomaly detection catches unexpected deviations that may indicate emerging problems before they reach threshold levels.

False positive management is important for anomaly detection. High false positive rates lead to alert fatigue and cause engineers to disable or ignore alerts. Anomaly detectors should be tuned using historical data to achieve a false positive rate that the on-call team can reasonably handle.

Capacity forecasting uses historical metric trends to project future resource requirements. By extrapolating current growth rates, the system can predict when capacity thresholds will be reached and trigger proactive expansion before user impact occurs.
