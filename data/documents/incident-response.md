Title: Incident Response Playbook
Location: cloud

An incident response playbook defines the steps that engineers follow when a service disruption is detected. A well-defined playbook reduces the time to resolution by ensuring that the response is coordinated and consistent regardless of who is on call.

The playbook is not a substitute for engineering judgment. It provides a starting point for investigation and a framework for communication. Engineers should deviate from the playbook when the situation requires it, but they should document their reasoning when they do.

Playbooks are living documents. They are updated after each incident to incorporate lessons learned. Outdated playbooks that do not reflect the current system state are worse than no playbook because they direct investigation effort toward components that are no longer relevant.

Detection and Initial Response

Incidents are detected through automated alerting, user reports, or engineer observation. Automated alerts are the preferred detection mechanism because they are faster and more consistent than manual observation.

When an alert fires, the on-call engineer acknowledges it within 5 minutes. Acknowledgment signals that a human is aware of the issue and is beginning investigation. Unacknowledged alerts escalate to the backup on-call engineer after 10 minutes.

The first action after acknowledgment is to assess the impact. Impact assessment answers three questions: what is broken, who is affected, and how severely. The answers determine the severity classification and the appropriate response level.

For severity one and two incidents, the on-call engineer opens a war room communication channel and invites relevant stakeholders. The incident commander role is assumed by the engineer who declared the incident until explicitly transferred to another person.

Communication During Incidents

Status page updates are required for any incident with user-visible impact. The first update should be posted within 15 minutes of incident declaration. Subsequent updates are posted every 30 minutes for severity one incidents and every hour for severity two incidents.

Status page entries should describe the user-visible symptom, not the internal technical details. Users do not need to know which database table is corrupted or which microservice is failing. They need to know what functionality is affected and when a resolution is expected.

Internal communication in the war room should be separated from external status communication. The war room is for technical discussion and coordination. The status page is for user communication. Mixing the two leads to internal details being shared publicly and customer-appropriate language being lost in technical discussions.

Post-incident communication includes a customer summary published within 24 hours and a full retrospective published within 5 business days. The customer summary describes the impact, the root cause at a high level, and the steps taken to prevent recurrence. The retrospective is more detailed and includes a timeline, contributing factors, and action items.

Investigation Techniques

Incident investigation uses the scientific method. The engineer forms a hypothesis about the cause of the issue, identifies what evidence would confirm or refute the hypothesis, and collects that evidence. This is more efficient than randomly exploring dashboards and logs.

The first hypothesis should be based on the alert that triggered the investigation. If the alert fires for high p95 latency, the hypothesis might be that a specific pipeline stage became slow. Evidence would include stage-level latency metrics and recent changes to that stage.

Bisection narrows the investigation by identifying the point at which the system transitioned from healthy to unhealthy. By comparing metrics before and after the transition, the engineer can identify what changed. Deployment history, configuration changes, and traffic pattern changes are all candidates.

External dependency failures are a common cause of incidents. Before focusing investigation on internal components, the engineer should check the status of all external dependencies including APIs, databases, and network infrastructure. Many incidents are caused by external factors that are outside the team's control.

Containment and Mitigation

Containment limits the blast radius of an incident while investigation continues. Common containment actions include disabling a feature flag that is causing errors, rolling back a recent deployment, reducing traffic to an affected component, or routing traffic to a backup service.

Containment actions may not fix the root cause, but they reduce user impact while the team works on a full resolution. The decision to apply containment is the incident commander's responsibility. Containment actions that affect traffic routing or service availability require approval from the engineering lead for severity one incidents.

Mitigation is the set of actions that restores service to normal operation. Mitigation may be temporary, such as restarting a crashed service, or permanent, such as fixing a bug. Temporary mitigations must be tracked and converted to permanent fixes within a defined time window.

After mitigation, the system should be monitored for recurrence. The on-call engineer remains on heightened alert for 2 hours after resolution. If the issue recurs within this window, the incident is reopened rather than treated as a new incident.

Root Cause Analysis

Root cause analysis identifies the underlying cause of the incident rather than just the proximate cause. A proximate cause is what failed. The root cause is why it failed and why the failure was not caught earlier.

The five whys technique helps identify root causes by repeatedly asking why a failure occurred. Each answer leads to a deeper question. The process continues until the team reaches a systemic cause that can be addressed to prevent recurrence.

Root causes are often systemic rather than individual. A configuration error is a proximate cause. The root cause might be an inadequate configuration review process. A crashed service is a proximate cause. The root cause might be insufficient capacity planning. Fixing the proximate cause prevents one specific failure. Fixing the root cause prevents a class of failures.

Action items from root cause analysis should be specific, assigned to a named owner, and have a due date. Generic action items such as improve monitoring are not useful because they do not identify what specific monitoring improvement is needed or who will implement it.

Blameless Culture

Blameless incident response focuses on system failures rather than individual errors. Engineers are more likely to report incidents, share information openly, and participate honestly in retrospectives when they are not afraid of being blamed for mistakes.

Blameless does not mean consequence-free. Engineers who repeatedly make the same mistakes or who act recklessly may still face consequences. Blameless means that honest mistakes made by skilled engineers working in good faith are treated as information about system vulnerabilities, not as personal failures.

Retrospectives conducted in a blameless culture produce more accurate timelines and more useful action items. When engineers are afraid of blame, they omit or alter information to protect themselves. This makes it harder to understand what actually happened and harder to prevent recurrence.

The incident commander sets the tone for blameless culture. If the incident commander treats mistakes as personal failures or assigns blame during the retrospective, other participants will become defensive and the quality of the retrospective will suffer.

Runbook Maintenance

Runbooks should be tested regularly, not just during incidents. Tabletop exercises walk through incident scenarios without an actual outage, allowing the team to identify gaps in the runbook before they matter.

Every runbook entry should include the commands needed to investigate and resolve the issue, not just a description. Engineers under stress during an incident should not have to construct commands from documentation. Copy-pasteable commands reduce errors and speed up resolution.

Runbook entries should specify which team owns each step. When an investigation step requires involvement from another team, the runbook should identify the escalation contact and the expected response time. This prevents investigation delays caused by uncertainty about who to contact.

Version history for runbooks helps the team understand when a procedure was last validated. Runbook entries that have not been reviewed in more than 6 months should be flagged for review during the next capacity planning cycle.
