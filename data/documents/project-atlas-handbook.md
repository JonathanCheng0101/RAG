Title: Project Atlas Operations Handbook
Location: cloud

Project Atlas is an internal document search platform used by support engineers and site reliability teams. The production service handles traffic in three regions: us-central1, us-east1, and europe-west4. Disaster recovery traffic can be failed over to us-west1 when the primary region is unavailable.

The disaster recovery objective for Project Atlas is an RTO of 30 minutes and an RPO of 5 minutes. During a regional outage, the incident commander is responsible for approving failover and notifying the on-call platform engineer before traffic is shifted.

Atlas stores customer-facing search events for 30 days. Audit logs are retained for 365 days because they are used for compliance reviews and security investigations. Raw debug traces are kept for 7 days to control storage cost.

The search API should alert the on-call engineer when p95 latency stays above 900 milliseconds for 10 minutes. The database team should be paged immediately when replication lag exceeds 60 seconds or when write error rate rises above 2 percent.

After a severity one incident is resolved, the team must publish a customer summary within 24 hours and complete a retrospective within 5 business days. Action items are tracked by the platform lead until they are closed.

Service Level Objectives

Project Atlas defines three tiers of SLO targets. The availability SLO is 99.9 percent measured over a rolling 30-day window. The p50 latency target is 300 milliseconds, the p95 target is 900 milliseconds, and the p99 target is 2000 milliseconds. These targets apply to the search endpoint only. Administrative and metrics endpoints are excluded from SLO calculations.

Error budget is calculated as the total time in the window multiplied by the allowed error rate. When more than 50 percent of the monthly error budget has been consumed, the team must pause non-critical deployments and focus on reliability improvements. When the error budget is fully exhausted, all feature work stops until the budget recovers.

Burn rate alerts fire when the error budget is being consumed faster than the target allows. A burn rate of 1.0 means the budget is being consumed at exactly the rate that would exhaust it in 30 days. Alerts are configured at burn rates of 2.0, 5.0, and 14.4 to catch slow, medium, and fast burns respectively.

Deployment Procedures

All production deployments to Project Atlas must be preceded by a deployment checklist review. The checklist includes confirming that all automated tests pass, that staging has been running the target version for at least one hour, that the on-call engineer has been notified, and that a rollback procedure has been documented.

Deployments use a canary strategy where 5 percent of traffic is routed to the new version for at least 15 minutes before the rollout continues. If p95 latency increases by more than 20 percent during the canary phase, the deployment is automatically rolled back. The deployment pipeline monitors error rate, latency percentiles, and queue depth during the rollout.

Feature flags are used to decouple deployment from release. New features are deployed behind flags that are off by default. Flags are enabled gradually using percentage rollouts, starting at 1 percent and doubling every 30 minutes if metrics remain stable.

Hotfixes bypass the normal canary process but still require approval from the on-call engineer and the engineering lead. Hotfixes must be followed by a post-incident review within 48 hours.

On-Call Responsibilities

The on-call rotation includes all senior engineers on the platform team. Each rotation is one week long. The on-call engineer is responsible for acknowledging alerts within 5 minutes and beginning active investigation within 15 minutes.

For severity one incidents, the on-call engineer must declare an incident in the incident management system, page the engineering lead, and open a war room communication channel within 10 minutes of acknowledgment. Status updates must be posted every 30 minutes until the incident is resolved.

For severity two incidents, the on-call engineer may handle the investigation independently but must page the engineering lead if the issue is not resolved within 2 hours. Status updates are required every hour.

The on-call engineer has authority to roll back any deployment, disable any feature flag, and scale any service up to 4x its normal capacity without additional approval. Actions beyond these thresholds require sign-off from the engineering lead.

Escalation paths are documented in the runbook. The primary escalation for database issues goes to the database team lead. For infrastructure issues, escalation goes to the cloud platform team. For security incidents, escalation goes directly to the security team and must also include the CISO.

Capacity Planning

Project Atlas capacity planning reviews happen quarterly. The review examines peak traffic from the previous quarter, growth projections for the next two quarters, current headroom on each service tier, and any architectural changes that could affect capacity requirements.

The search service is sized to handle 150 percent of peak observed traffic. This headroom ensures that unexpected traffic spikes do not immediately saturate the system. During a capacity review, if projected growth would consume this headroom within 60 days, a capacity expansion is initiated immediately.

Database capacity is managed separately. The primary database cluster is sized to handle 200 percent of current peak query volume. Read replicas absorb most of the read traffic from the search service, leaving the primary for writes and analytical queries.

Storage capacity is reviewed monthly. Object storage for document data grows predictably and is managed through lifecycle policies that archive infrequently accessed documents to cheaper storage tiers after 90 days.

Security and Compliance

All data in Project Atlas is encrypted at rest using AES-256. Data in transit is protected by TLS 1.2 or higher. Internal service-to-service communication uses mutual TLS with certificates rotated every 90 days.

Access to the administration console requires multi-factor authentication. Service accounts use short-lived credentials issued by the internal identity provider. Credentials are valid for 12 hours and must be refreshed programmatically.

The compliance team conducts quarterly access reviews to ensure that only authorized personnel have access to production systems. Any access that cannot be justified is revoked within 24 hours of the review.

Security scanning runs on every pull request. Dependency vulnerabilities are triaged weekly. Critical vulnerabilities must be patched within 48 hours. High severity vulnerabilities must be patched within 7 days.

Penetration testing is conducted annually by an external firm. Findings are tracked to resolution, and remediation progress is reported to the security committee monthly until all findings are closed.

Incident Classification

Incidents are classified into four severity levels. Severity one incidents involve complete service outage, data loss, or a security breach. Severity two incidents involve significant degradation affecting more than 10 percent of users. Severity three incidents involve partial degradation or elevated error rates below 10 percent. Severity four incidents are minor issues that can be addressed during normal business hours.

Severity classification can be upgraded during an incident if the impact grows. It cannot be downgraded during an active incident. Downgrade can only happen after the incident is resolved and the situation has been stable for at least 30 minutes.

All incidents, regardless of severity, must be logged in the incident management system. Incidents that result in customer impact must have a corresponding entry in the status page. The status page is updated by the incident commander.

Data Retention and Deletion

Search query logs are retained for 30 days to support operational debugging. After 30 days, queries are deleted permanently. Aggregated statistics derived from query logs are retained indefinitely because they do not contain personally identifiable information.

User identifiers are pseudonymized before being stored in the search logs. The mapping between pseudonyms and real identifiers is stored in a separate access-controlled system and is only used for compliance investigations.

Document data uploaded to Atlas is retained as long as the document collection exists. When a collection is deleted, all associated documents are removed within 24 hours. Deletion is permanent and cannot be reversed.

Backup copies of document data are retained for 30 days. These backups are used only for disaster recovery and cannot be accessed for other purposes without written approval from the data governance team.

Monitoring and Alerting Standards

All services in Project Atlas must expose a health endpoint that returns within 500 milliseconds under normal conditions. The health endpoint must report the status of all critical dependencies including the database, cache, and message queue.

Dashboards for each service must display request rate, error rate, latency percentiles, and resource utilization. Dashboards are reviewed during incident response and capacity planning. New dashboards require review from the observability team before being added to the on-call rotation runbook.

Alerts must be actionable. Every alert must have a corresponding runbook entry that describes the likely causes and the steps to investigate and resolve the issue. Alerts without runbook entries are removed from the alerting configuration.

Alert fatigue is tracked as a metric. If an alert fires more than 10 times in a week without resulting in a real incident, the alert threshold is reviewed. Noisy alerts are either tuned or removed.
