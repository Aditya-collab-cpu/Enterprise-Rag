# 4. NFR — Non-Functional Requirements

**Project:** Enterprise RAG Assistant
**Status:** In review · **Version:** 2.0 · **Last updated:** 2026-12-06

**In one line:** the FRD says *what* the system does; the NFR says *how well* it must do it — how secure, how fast, how available, how scalable, how cheap, how accurate — as numbers we can measure.

The system is designed for a 10,000-employee company and held to production targets. Every target is stated twice: the **production target** the architecture must meet, and the **demo profile** the same code runs at on this project's budget. Production-scale targets are proven by load tests on temporary, production-shaped infrastructure created and destroyed with Terraform.

## Service level objectives (SLOs)

| SLO | Production target | Error budget | Demo profile |
| --- | --- | --- | --- |
| Availability (successful responses / all requests, monthly) | 99.9% | ≈ 43 min of failure per month | Best effort |
| Latency: end-to-end answer | p95 ≤ 5 s, p50 ≤ 3 s | 5% of requests may exceed p95 | Same |
| Latency: time to first token (streamed) | p95 ≤ 1.5 s | — | Same |
| Correctness: answer accuracy on golden set | ≥ 85% | Release blocked below target | Same |

When an error budget is spent, new feature releases pause until reliability work restores it.

## Requirements by category

| Category | Requirement | Production target | Demo profile | Measured by |
| --- | --- | --- | --- | --- |
| **Scale** | Users | 10,000 employees; 500 concurrently active at peak | 5 demo users | Load test |
| **Scale** | Throughput | 50 requests/s sustained at peak; API scales horizontally | 2 requests/s | Load test on production-shaped stack |
| **Scale** | Corpus size | 2M chunks across 100,000 documents, without breaching latency SLOs | Handbook subset | Load test with synthetic corpus |
| **Scale** | Ingestion throughput | 10,000 documents/hour | Handbook subset | Ingestion job metrics |
| **Availability** | Fault tolerance | Survives loss of one availability zone with no data loss | Single instance | Zone-failure game day |
| **Recovery** | RTO / RPO | RTO ≤ 1 h; RPO ≤ 15 min (point-in-time recovery) | RTO ≤ 2 h; RPO ≤ 24 h | Quarterly restore drill |
| **Deployability** | Releases | Zero-downtime rolling or canary deploys; rollback ≤ 5 min | Restart with previous image | Deployment pipeline logs |
| **Security** | Permission leaks | 0 | 0 | Security suite on every build |
| **Security** | Encryption | TLS 1.2+ in transit; KMS encryption at rest for database, backups, logs | Same | Infrastructure policy checks |
| **Security** | Identity | SSO via corporate IdP (SAML/OIDC through Cognito); MFA for admins | Cognito users; MFA for admins | Configuration review |
| **Security** | Secrets | In Secrets Manager; rotated at least every 90 days; never in code, logs or images | Same store, manual rotation | Secret scanning in CI; rotation logs |
| **Security** | Vulnerabilities | No critical or high CVEs in released images; penetration test before go-live | No critical CVEs | Container and dependency scans in CI |
| **Security** | Abuse protection | WAF; per-user limit 30 requests/min; per-team cost caps | Per-user rate limit | WAF and gateway metrics |
| **Privacy** | Personal data | Redacted from logs and traces; deletion requests completed within 30 days | Redacted | Log review; deletion runbook |
| **Privacy** | Data residency | All data stored in one approved AWS region | Same | Infrastructure policy checks |
| **Auditability** | Audit log | Every retrieval and answer recorded (user, chunk IDs, versions); tamper-evident; kept 1 year | Kept 30 days | Audit log review |
| **Cost** | Unit cost | Cost per answered query tracked; target set after first measurement at production scale | ≤ $5 total AI spend; ≤ $100 cloud credit | Per-request cost in traces; budget alerts |
| **Cost** | Token caps | Context ≤ 3,000 tokens; answer ≤ 400 tokens | Same | Enforced in code; traced |
| **Quality** | Retrieval recall | Recall@50 ≥ 90% | Same | Golden set (200 questions) |
| **Quality** | Faithfulness | ≥ 0.90 | Same | Golden set, judged |
| **Quality** | Valid citations | 100% | Same | Label validation |
| **Quality** | Correct abstention | ≥ 90% on no-answer questions | Same | Golden set |
| **Quality** | Online monitoring | Thumbs-down and abstention rates tracked daily; alert on a 50% week-over-week rise | Tracked | Dashboards and alerts |
| **Freshness** | Updated policy reflected | ≤ 1 h after publication (event-driven ingestion) | ≤ 15 min on manual re-index | Ingestion lag metric |
| **Observability** | Tracing and alerting | 100% of requests traced with OpenTelemetry; dashboards; SLO burn-rate alerts | Traces stored in PostgreSQL | Observability platform |
| **Maintainability** | Infrastructure | 100% of infrastructure defined in Terraform; dev → staging → prod promotion | Same code, demo profile | Repository review |
| **Maintainability** | Versioning | Every model, prompt, threshold and index versioned; regression gate blocks releases that lower golden-set scores | Same | CI pipeline |
| **Portability** | Vendor independence | LLM and embedding providers swappable through a gateway without code changes; vector store behind an interface | Same design | Architecture review |
| **Accessibility** | Web UI | WCAG 2.1 AA | Same | Accessibility audit |

## Glossary

- **SLO (Service Level Objective):** a target the team commits to internally, such as 99.9% availability.
- **SLA (Service Level Agreement):** a promise to customers, often with penalties; set looser than the SLO so there is a safety margin.
- **Error budget:** the failure an SLO allows (99.9% allows ≈ 43 minutes a month); spending it pauses risky releases.
- **p50 / p95:** half / 95% of requests finish faster than this.
- **Time to first token:** how long until the first words of a streamed answer appear.
- **RTO (Recovery Time Objective):** how long the system may be down after a failure.
- **RPO (Recovery Point Objective):** how much recent data we can afford to lose.
- **Game day:** a planned exercise that deliberately breaks part of the system to prove recovery works.
