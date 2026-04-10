Title: Security Policy and Access Control
Location: cloud

The security policy for Project Atlas defines the controls that protect confidentiality, integrity, and availability of the system and its data. All engineers who work on Atlas are required to read and acknowledge the security policy annually.

Security controls are layered. No single control is expected to prevent all attacks. The combination of access controls, encryption, monitoring, and response procedures provides defense in depth. When one control fails, others limit the damage.

Policy violations must be reported to the security team within 24 hours of discovery. Self-reporting is encouraged and treated favorably in the event review process. Concealing a policy violation is treated more seriously than the violation itself.

Access Control Principles

Access to Project Atlas systems follows the principle of least privilege. Engineers are granted the minimum access needed to perform their job responsibilities. Access is granted explicitly and expires when no longer needed. There is no default access.

Role-based access control is used to manage permissions at scale. Roles define sets of permissions appropriate for different job functions. Engineers are assigned to roles rather than being given individual permissions. Role assignments are reviewed quarterly.

Privileged access to production systems requires just-in-time provisioning. Engineers who need elevated access for an incident or maintenance task request it through the access management system, receive time-limited credentials, and have their actions logged. Standing privileged access is not permitted.

Service-to-service authentication uses short-lived tokens issued by the internal identity provider. Tokens are valid for one hour and are automatically refreshed by service clients. Static credentials for service accounts are not permitted. All service credentials are rotated on a schedule of 90 days maximum.

Encryption Standards

All data in Project Atlas is encrypted at rest. The encryption key management system rotates encryption keys annually. Data encrypted with old keys is re-encrypted within 30 days of a key rotation. Key access is logged and reviewed monthly.

Data in transit is protected by TLS 1.2 or higher. TLS 1.0 and 1.1 are disabled. The cipher suite is restricted to algorithms with forward secrecy. Certificate validity is verified on all connections. Self-signed certificates are not permitted in production environments.

Internal service-to-service communication uses mutual TLS. Each service presents a certificate that identifies itself to the other service. Both sides verify the certificate against the internal certificate authority. This prevents unauthorized services from connecting to internal APIs.

Encryption keys for sensitive configuration values such as database passwords and API keys are stored in the secrets management system. Keys are never stored in application code, environment variable files, or configuration repositories. Access to secrets is logged and audited.

Vulnerability Management

Security scanning is integrated into the continuous integration pipeline. Every pull request is scanned for dependency vulnerabilities, insecure code patterns, and secrets that may have been accidentally committed. Scans that find critical issues block the pull request from being merged.

Dependency vulnerability tracking uses a software composition analysis tool that monitors all dependencies continuously, not just at build time. When a new vulnerability is disclosed for a dependency that Atlas uses, the tool creates a ticket with the severity and remediation guidance.

Critical vulnerabilities with a CVSS score of 9.0 or higher must be patched within 48 hours. High severity vulnerabilities with a score of 7.0 to 8.9 must be patched within 7 days. Medium severity vulnerabilities must be patched within 30 days. Low severity vulnerabilities are addressed in the next scheduled release.

Container images are scanned for vulnerabilities before being pushed to the registry and before being deployed. Images with critical vulnerabilities are blocked from deployment. The base image for all Atlas containers is updated monthly to incorporate security patches.

Network Security

The Atlas production environment is deployed in a private network with no direct public internet access except through the load balancer. Internal services communicate over private network addresses. Traffic between services does not traverse the public internet.

The load balancer terminates TLS for external connections. Internal traffic from the load balancer to the API service uses TLS but with a different certificate. This ensures that traffic is encrypted at every hop, even within the private network.

Network access control lists restrict traffic between network segments. The database tier is in a separate network segment from the application tier. Database traffic is only permitted from application tier IP ranges. The on-call engineer cannot connect directly to the database from their workstation without going through an approved bastion host.

DDoS protection is enabled at the load balancer layer. Rate limiting is applied to all public endpoints. The rate limit is set high enough that normal users are never affected but low enough that automated attacks are throttled. Rate limiting is applied per source IP address and per authenticated user.

Penetration Testing and Red Team Exercises

External penetration testing is conducted annually by a qualified third-party firm. The scope includes the external API, the authentication system, the internal network from the perspective of a compromised service, and the supply chain including CI/CD pipelines and third-party dependencies.

Findings from penetration tests are classified using the same severity scale as vulnerability management. Critical and high findings must be remediated before the next penetration test. Medium findings are tracked to resolution with quarterly check-ins. Low findings are addressed based on risk assessment.

Red team exercises are conducted separately from penetration testing. Red team exercises simulate realistic attack scenarios including phishing, credential theft, and insider threats. The goal is to test the detection and response capabilities of the security team, not just the technical controls.

Purple team exercises combine red team attacks with blue team defenders. The red team attacks in real time while the blue team defends and detects. After each exercise, both teams review what worked and what did not. This format is the most effective way to improve detection and response capabilities.

Security Incident Response

Security incidents are handled by the security team with support from the engineering team. Security incidents follow a different process from operational incidents because they may require forensic preservation of evidence, coordination with legal counsel, and reporting to regulatory bodies.

The first priority in a security incident is containment. Compromised systems should be isolated from the network to prevent lateral movement. Evidence should be preserved before any remediation actions are taken. Remediation actions can destroy forensic evidence if applied before evidence is collected.

The security team has authority to shut down any service or revoke any credential without prior approval from the engineering team when responding to an active security incident. This authority is necessary because speed is critical in containing a breach.

Customer notification requirements for security incidents are determined by the legal and compliance team. Data breaches that expose personally identifiable information may trigger notification obligations under applicable privacy regulations. The security team coordinates with legal counsel to determine notification requirements and timelines.

Post-incident security reviews are more detailed than operational incident retrospectives. They include a forensic timeline, an assessment of how the attacker gained access and moved laterally, an evaluation of which controls failed or were bypassed, and a comprehensive set of remediation recommendations.

Compliance and Auditing

Project Atlas must comply with internal information security standards and applicable regulatory requirements. The compliance team conducts annual assessments against relevant standards and tracks findings to closure.

Audit logs are collected from all systems and stored in a tamper-evident log archive. Audit logs capture authentication events, authorization decisions, data access, and administrative actions. Logs are retained for 365 days and are available for review by the security team, the compliance team, and authorized external auditors.

Access to audit logs is strictly controlled. Only the security team and compliance team have standing access. Engineering team members can request temporary access for incident investigation with approval from the security lead. All access to audit logs is itself logged.

Quarterly access reviews compare current access assignments against job responsibilities. Access that cannot be justified by current responsibilities is revoked. Engineers who have changed roles within the organization are reviewed at the time of the role change in addition to the quarterly review.
