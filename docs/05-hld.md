# 5. HLD — High-Level Design

**Project:** Enterprise RAG Assistant
**Status:** In review · **Version:** 2.0 · **Last updated:** 2026-12-06

**In one line:** the HLD is the first document that names technology — it shows the whole system's architecture end to end and which service does each job.

The production target is a multi-AZ AWS deployment: stateless API and rerank services on ECS Fargate behind a WAF and load balancer, queue-driven ingestion workers, Aurora PostgreSQL with pgvector, Redis for caching and rate limits, an LLM gateway in front of the model providers, and OpenTelemetry tracing throughout. The demo profile runs the same containers on one EC2 instance.

## Production target architecture

```mermaid
flowchart TB
    user["👤 Employees · Admins"]
    idp["Corporate IdP<br/>(SAML / OIDC)"]

    subgraph edge["Edge"]
        cf["CloudFront + AWS WAF"]
        alb["Application Load Balancer<br/>2 AZs"]
    end

    subgraph priv["Private subnets · 2 AZs · ECS Fargate"]
        api["API service<br/>stateless, autoscaled"]
        rr["Rerank service<br/>cross-encoder, autoscaled"]
        gw["LLM gateway<br/>routing, retries, cost caps"]
        wk["Ingestion workers<br/>autoscaled on queue depth"]
    end

    subgraph data["Data · Multi-AZ, KMS-encrypted"]
        au[("Aurora PostgreSQL + pgvector<br/>writer + read replica")]
        rd[("ElastiCache Redis<br/>answer cache, rate limits")]
        s3raw["S3 raw documents"]
        q["SQS ingestion queue<br/>+ dead-letter queue"]
        audit["S3 audit log<br/>Object Lock, 1 year"]
    end

    web["Web UI<br/>static files on S3, served by CloudFront"]
    cog["Amazon Cognito<br/>federated to IdP"]
    sm["Secrets Manager + KMS"]
    obs["OpenTelemetry → CloudWatch / X-Ray<br/>dashboards, SLO alerts"]
    llm["OpenAI (primary)<br/>fallback provider"]

    user --> cf
    cf --> web
    cf --> alb --> api
    user --> cog --> idp
    api --> cog
    api --> rd
    api --> au
    api --> rr
    api --> gw --> llm
    api --> audit
    s3raw -->|object events| q --> wk
    wk --> gw
    wk --> au
    api -.-> sm
    wk -.-> sm
    api -.-> obs
    wk -.-> obs
```

## End-to-end flow

1. **Ingestion (event-driven):** a new or changed document lands in S3 → an event puts a message on SQS → an autoscaled worker parses, cleans (strips hidden text), scans for PII/secrets, chunks with heading paths and parents, attaches allowed roles, embeds through the LLM gateway, and commits the new version in one Aurora transaction. Failures go to a dead-letter queue for review. Freshness target: ≤ 1 hour.
2. **Query (online):** CloudFront and WAF filter traffic → load balancer → API verifies the Cognito JWT and resolves roles → route → rewrite follow-ups → Redis cache check (keyed by role set) → hybrid retrieval on the Aurora read replica, pre-filtered by roles and current version → RRF → rerank service → context build → grounded generation through the LLM gateway → citation validation and output guardrails → streamed, cited answer.
3. **Around both:** OpenTelemetry traces on every request; audit records to S3 with Object Lock; golden-set evaluation gates every release; budget and SLO alerts.

## Service selection

| Concern | Production choice | Demo profile | Why (ADRs) |
| --- | --- | --- | --- |
| Edge security | CloudFront + AWS WAF | Security group, own-IP only | Blocks common attacks and abusive traffic (ADR-019) |
| Load balancing | Application Load Balancer across 2 AZs | None | Health checks; survives an AZ failure |
| Compute | ECS Fargate services in private subnets, autoscaled | Docker Compose on one EC2 | No servers to patch; per-service scaling (ADR-012, supersedes ADR-005) |
| Database, vectors, filters | Aurora PostgreSQL + pgvector, Multi-AZ, read replica, point-in-time recovery | PostgreSQL + pgvector container | Vectors, metadata, roles and keyword search in one transactional store (ADR-001, ADR-013) |
| Keyword search | PostgreSQL full-text search | Same | Hybrid search without another system (ADR-003) |
| Cache and rate limits | ElastiCache Redis, Multi-AZ | Redis container | Fast shared cache across API tasks (ADR-015) |
| Ingestion | S3 → SQS → autoscaled workers, dead-letter queue | Same queue, one worker | Decouples ingestion from queries; scales with backlog (ADR-014) |
| Reranker | Dedicated rerank service (CPU, GPU later if needed) | Same container | Scales independently of the API (ADR-004, ADR-018) |
| LLM access | LLM gateway: provider routing, fallback, retries, timeouts, per-team cost caps | Same gateway, one provider | Vendor independence; protects SLOs and budget (ADR-016) |
| Embeddings | OpenAI text-embedding-3-small via the gateway | Same | Low cost, good quality (ADR-002) |
| Answer model | Small, low-cost chat model, pinned per environment | Same | Chosen by golden-set results (ADR-009) |
| Identity | Cognito federated to the corporate IdP; roles from groups | Cognito users and groups | SSO, MFA, verified tokens (ADR-011) |
| Secrets | Secrets Manager + KMS, rotated | Secrets Manager | Rotation and audit (ADR-019) |
| Observability | OpenTelemetry → CloudWatch / X-Ray; dashboards; SLO burn-rate alerts | Traces in PostgreSQL | Standard, vendor-neutral tracing |
| Audit log | S3 with Object Lock, 1-year retention | 30 days in PostgreSQL | Tamper-evident record for compliance |
| Infrastructure | Terraform; separate dev, staging and prod | Same Terraform, demo profile | Reproducible environments (ADR-017) |
| Delivery | GitHub Actions → ECR → ECS blue/green deploys | Same pipeline, restart | Zero-downtime release and fast rollback |

## How the design meets the NFR

| NFR target | Design choice that delivers it |
| --- | --- |
| 99.9% availability; survive one AZ | Services and data in 2 AZs; load balancer health checks; Multi-AZ Aurora and Redis |
| p95 ≤ 5 s at 50 requests/s | Stateless autoscaled API; read replica for retrieval; Redis cache; separate rerank service; streamed answers |
| 2M chunks | pgvector HNSW index on Aurora; role pre-filter inside the index query; tested with a synthetic corpus |
| 0 permission leaks | Roles only from verified tokens; SQL pre-filter; default deny; role-keyed cache; fail closed |
| RPO ≤ 15 min, RTO ≤ 1 h | Aurora point-in-time recovery; Terraform rebuilds infrastructure |
| Freshness ≤ 1 h | Event-driven S3 → SQS ingestion |
| Tamper-evident 1-year audit | S3 Object Lock |
| Vendor independence | LLM gateway; vector store behind an interface |
| Zero-downtime releases, rollback ≤ 5 min | ECS blue/green deployment |
| Cost control | Gateway cost caps; token caps; cache; budget alerts; demo profile destroyed when idle |

## Capacity notes

At 50 requests/s with about 3 seconds of generation each, roughly 150 model calls run at once (50 × 3). Provider rate limits must be raised to match before go-live, and the LLM gateway queues or falls back when limits are hit. All production sizing is validated by load tests before go-live.

## Deliberately out of v1

Agentic and graph RAG, multi-query and HyDE are deferred until golden-set results show a need (ADR-008): they add model calls, cost and latency without proven benefit for single-hop policy questions.

## New ADRs this version introduces

ADR-012 ECS Fargate (supersedes ADR-005 single EC2) · ADR-013 Aurora PostgreSQL · ADR-014 SQS-driven ingestion · ADR-015 Redis cache · ADR-016 LLM gateway · ADR-017 Terraform + three environments · ADR-018 dedicated rerank service · ADR-019 WAF and Secrets Manager. These are written up in the ADR document update.
