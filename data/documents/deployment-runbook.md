Title: Deployment and Release Runbook
Location: cloud

The deployment runbook documents the procedures for releasing changes to Project Atlas. Following this runbook ensures that deployments are safe, reversible, and observable. Engineers who are new to the team must read this runbook and shadow two deployments before performing one independently.

All deployments require a deployment record in the change management system. The record includes the deployment window, the engineer responsible, a description of the change, the expected impact, the rollback procedure, and the success criteria.

Emergency deployments, called hotfixes, follow an abbreviated process. Hotfixes still require a deployment record and approval from the on-call engineer and engineering lead. The abbreviated process skips the staging soak period but retains all monitoring requirements.

Pre-Deployment Checklist

Before beginning any deployment, the engineer must verify that all automated tests pass in the continuous integration pipeline. A failed test suite is a blocking condition. No deployment may proceed with known test failures unless the engineering lead explicitly approves an exception and the reasoning is documented.

The staging environment must be running the target version for at least one hour before a production deployment begins. Staging receives production traffic patterns through traffic mirroring, which allows realistic testing without affecting real users. Metrics from the staging soak period are reviewed before production deployment begins.

The on-call engineer must be informed before any deployment begins. If the on-call engineer objects to the timing or has concerns about the change, the deployment is postponed until the concerns are addressed. The on-call engineer carries responsibility for the system during and after the deployment.

A rollback procedure must be documented before deployment begins. The rollback procedure must be executable within 10 minutes. Any deployment where the rollback procedure cannot be completed in 10 minutes requires additional approval from the engineering lead.

Canary Deployment Process

Production deployments use a canary strategy. The new version is deployed to a small fraction of the infrastructure while the old version continues serving the majority of traffic. If the canary behaves correctly, the rollout continues. If problems are detected, the canary is rolled back without affecting most users.

The initial canary size is 5 percent of production capacity. The canary runs for 15 minutes before the rollout continues. During this period, the deployment engineer monitors p95 latency, error rate, and cache hit rate. If any of these metrics degrades by more than the threshold, the deployment is automatically rolled back.

Automatic rollback thresholds are configured in the deployment pipeline. The default thresholds are a 20 percent increase in p95 latency, a doubling of the error rate, or any 5xx error rate above 1 percent. These thresholds can be adjusted for specific deployments but must be documented in the deployment record.

If the canary passes, the rollout continues in stages. After the initial 5 percent canary, the rollout proceeds to 25 percent, 50 percent, and then 100 percent. Each stage is held for 10 minutes before advancing. The full rollout from canary start to 100 percent takes approximately 45 minutes.

The deployment engineer must be actively monitoring metrics throughout the rollout. Automated monitoring provides alerts, but the engineer is responsible for catching issues that fall below alert thresholds. An engineer who steps away during a rollout without a designated replacement is in violation of the deployment policy.

Rollback Procedures

A rollback returns the system to the previous known-good version. Rollbacks are initiated by the deployment engineer or the on-call engineer. Any engineer can initiate a rollback if they observe a problem. Asking permission before initiating a rollback is not required, but the rollback must be reported to the incident channel immediately.

For containerized services, rollback is performed by updating the service to use the previous container image tag. The deployment pipeline stores the previous image tag and can execute the rollback with a single command. The rollback follows the same canary strategy as the original deployment to avoid introducing another disruption.

Database migrations cannot be automatically rolled back. If a deployment includes a database migration, the rollback procedure must account for this. Additive migrations such as adding a new column can be rolled back by reverting the application code. Destructive migrations such as dropping a column require a forward fix rather than a rollback.

Configuration changes are rolled back by reverting to the previous configuration version. Configuration is stored in version control, so the previous version is always available. Configuration changes take effect immediately for services that poll configuration dynamically.

After a rollback, the deployment is considered failed and must be reviewed before reattempting. The review identifies why the deployment failed and what changes are needed to prevent the same failure. A failed deployment that is retried without a review risks the same failure occurring again.

Environment Promotion

Changes flow through environments in a defined order: development, staging, and production. A change must be stable in an environment for a minimum period before being promoted to the next environment.

Development is the initial integration environment. Changes are deployed to development continuously as code is merged. Development runs with reduced capacity and does not receive real user traffic. It is used for integration testing and early detection of compatibility issues.

Staging is a production-like environment that runs at reduced capacity but with realistic configuration. Staging receives mirrored production traffic. A change must run in staging for at least one hour without issues before it can be promoted to production. Staging infrastructure is identical to production to catch environment-specific issues.

Production is the live environment. Changes are only promoted to production after passing the staging soak period and completing the pre-deployment checklist. Production deployments happen during defined deployment windows to avoid disruptions during peak traffic periods.

Feature Flags

Feature flags decouple deployment from release. A feature can be deployed to production in a disabled state, tested internally, and gradually enabled for users without requiring a separate deployment step.

Feature flags are stored in the feature flag service and evaluated at runtime. Flags can be targeted by user segment, geographic region, or percentage of traffic. The flag state can be changed without restarting the service.

Each feature flag has a designated owner who is responsible for managing its lifecycle. Flags are expected to be temporary. After a feature is fully rolled out and stable, the flag should be removed from the code and the flag service. Accumulated flags increase code complexity and the risk of flag interaction bugs.

Flag targeting should start at 1 percent of traffic and double every 30 minutes if metrics remain stable. The doubling schedule continues until the flag is at 100 percent. At 100 percent, the flag should be removed within two weeks.

Post-Deployment Verification

After a deployment completes, the engineer runs a set of smoke tests to verify that core functionality is working. Smoke tests cover the most important user journeys and should complete in under 5 minutes. If a smoke test fails, the deployment is immediately rolled back.

Metric monitoring continues for 2 hours after a deployment completes. This monitoring period catches issues that were not apparent during the canary phase, such as memory leaks that take time to manifest or database query patterns that only become problematic at scale.

The deployment record is updated with the actual deployment time, any issues encountered, and the outcome. This information is used for retrospectives and for tuning the deployment process over time. Incomplete deployment records are flagged during the next weekly process review.

For significant changes, a more extended monitoring period of 24 hours is required. Changes that modify core pipeline logic, alter database schemas, or affect the caching layer are considered significant and require the extended monitoring period.

Dependency Management

All external dependencies are pinned to specific versions. Unpinned dependencies can change unexpectedly when a new version is released, causing deployments to fail or behavior to change without an explicit code change.

Dependency updates are reviewed in a dedicated process separate from feature development. Automated tools create pull requests for dependency updates. Engineers review the changelog for each update and run the full test suite before merging. Security-motivated dependency updates are expedited through the normal vulnerability management process.

Breaking changes in external APIs must be handled carefully. When an external API releases a breaking change, the migration plan is documented before the old version is deprecated. The new API version is used alongside the old version during the transition period. The old version is removed only after all callers have been updated.

License compliance is checked automatically for all dependencies. Dependencies with licenses that are incompatible with the project's license requirements are blocked from being added. The legal team must review and approve any new dependency with a non-standard license.
