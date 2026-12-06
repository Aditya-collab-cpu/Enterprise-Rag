# 9. ADRs — Architecture Decision Records

**Project:** Enterprise RAG Assistant
**Status:** In review · **Version:** 2.0 · **Last updated:** 2026-12-06

**In one line:** an ADR records one important decision (what we chose, what we rejected, why, and what it costs us) so anyone can later understand the reasoning, not just the result.

Nineteen decisions shape the system. ADRs are never rewritten after acceptance: a changed decision gets a **new** ADR that supersedes the old one. The only edit ever made to an accepted ADR is its **Status** field (for example "Superseded by ADR-012"), so readers of the old record are pointed to the new one.

Version 2.0 adds ADR-012 to ADR-019, which take the design from a single-instance build to a production target (see HLD v2.0). The single-instance setup lives on as the **demo profile**: same containers, same code, smaller footprint.

## Summary

| ADR | Decision | Rejected alternatives | Why | Trade-off accepted | Status |
| --- | --- | --- | --- | --- | --- |
| 001 | PostgreSQL + pgvector as the single store | Pinecone, Qdrant, OpenSearch | One system for vectors, metadata, roles and keyword search | Must be load-tested at 2M chunks | Accepted · hosting refined by ADR-013 |
| 002 | OpenAI text-embedding-3-small | Larger embedding model; local open-source model | Low cost, good quality, no model hosting | Text leaves our network for embedding | Accepted |
| 003 | Hybrid search with PostgreSQL full-text + RRF | Dense only; a separate BM25 engine | Catches exact terms and codes; no extra system | Postgres ranking is not true BM25 | Accepted |
| 004 | Self-hosted CPU cross-encoder reranker | Hosted rerank API; no reranking | Private, big precision gain | Adds latency; limited input length | Accepted · deployment refined by ADR-018 |
| 005 | One EC2 instance with Docker Compose | RDS, load balancer, Kubernetes | Fits $100 credit; simple to operate | Single point of failure; manual scaling | **Superseded by ADR-012** (kept as the demo profile) |
| 006 | Permission pre-filter in SQL, default deny | Post-filtering; separate index per role | No under-fill; forbidden chunks never retrieved | Roles must be kept in sync on every chunk | Accepted |
| 007 | Structure-aware chunking with heading paths and parent sections | Fixed-size chunks; semantic chunking | Precise search, complete context | More ingestion logic | Accepted |
| 008 | Defer agentic RAG, graph RAG, multi-query, HyDE | Building them in v1 | Extra calls and cost without proven need | Multi-hop questions may be weaker in v1 | Accepted |
| 009 | Small, low-cost chat model, pinned per environment | A larger model | Cost; swap if evals demand it | Possibly lower quality on hard questions | Accepted |
| 010 | Mock sign-in with signed role tokens | Real SSO (OIDC) | Role checks with no identity provider | Not production authentication | **Superseded by ADR-011** |
| 011 | Amazon Cognito for authentication | Keep the mock; Auth0; Keycloak | Real OAuth 2.0 / OIDC with MFA; federates to a corporate IdP | AWS dependency; mock must never run in deployment | Accepted |
| 012 | ECS Fargate services across 2 AZs | Single EC2; EKS (Kubernetes); Lambda | No servers to patch; per-service autoscaling; survives an AZ loss | Higher cost than one instance; AWS-specific | Accepted · supersedes ADR-005 |
| 013 | Aurora PostgreSQL (Multi-AZ, read replica) to host pgvector | Self-managed Postgres on EC2; RDS PostgreSQL | Automatic failover, point-in-time recovery, replicas for read scaling | Cost; pgvector version follows Aurora releases | Accepted |
| 014 | Event-driven ingestion: S3 → SQS → workers, with DLQ | Cron batch job; ingestion inside the API | Freshness ≤ 1 h; ingestion load never slows queries; failures kept | More moving parts; workers must be idempotent | Accepted |
| 015 | ElastiCache Redis for answer cache and rate limits | Cache in PostgreSQL; in-process cache | Fast and shared across API tasks; atomic counters | Another managed service; cache keys must include roles | Accepted |
| 016 | LLM gateway in front of all model providers | Direct SDK calls from each service; managed gateway product | One place for fallback, retries, timeouts, cost caps and usage logs | Another service on the hot path; must be highly available | Accepted |
| 017 | Terraform for all infrastructure; dev, staging, prod | Console clicks; CloudFormation; AWS CDK | Reproducible, reviewable, destroyable environments | State file must be protected; learning curve | Accepted |
| 018 | Reranker as its own service | Reranker inside the API container | Scales independently; heavy CPU work isolated from the API | One more network hop | Accepted |
| 019 | CloudFront + AWS WAF at the edge; Secrets Manager + KMS for secrets | Public load balancer only; Parameter Store; env files | Blocks common attacks and abuse; rotated, audited secrets | Cost; WAF rules need tuning | Accepted |

## Full records for v2.0

### ADR-012: Run services on ECS Fargate across two Availability Zones

Status: Accepted · Supersedes ADR-005 · Date: 2026-12-06

- **Context:** The NFR targets 99.9% availability, surviving the loss of one AZ, and p95 ≤ 5 s at 50 requests/s. One EC2 instance (ADR-005) is a single point of failure and cannot scale out.
- **Decision:** Run the API, rerank service, LLM gateway and ingestion workers as separate ECS Fargate services in private subnets across two AZs, behind an Application Load Balancer. Each service autoscales on its own signal (CPU and request count for the API, queue depth for workers). The demo profile runs the same container images with Docker Compose on one EC2 instance.
- **Alternatives considered:**
  - *Single EC2 (ADR-005):* cheapest, but fails the availability and scale targets.
  - *EKS (Kubernetes):* powerful and portable, but a control plane to pay for and a large operational burden for four services.
  - *Lambda:* scales to zero, but cold starts and the reranker's model size make p95 latency hard to hold.
- **Consequences:**
  - Easier: no servers to patch; rolling and blue/green deploys; a failed task is replaced automatically.
  - Harder: networking (VPC, subnets, security groups) and higher baseline cost.
  - How we'd know it was wrong: if we outgrow Fargate's limits or need GPUs for reranking at scale, a new ADR moves the affected service to EKS or EC2-backed ECS.

### ADR-013: Host pgvector on Aurora PostgreSQL

Status: Accepted · Refines ADR-001 · Date: 2026-12-06

- **Context:** ADR-001 chose PostgreSQL + pgvector. Production needs automatic failover, RPO ≤ 15 min, RTO ≤ 1 h, and read capacity for 50 requests/s of retrieval.
- **Decision:** Use Aurora PostgreSQL with the pgvector extension: a writer and at least one read replica in another AZ, point-in-time recovery, KMS encryption. Ingestion writes to the writer; retrieval reads from the replica.
- **Alternatives considered:**
  - *Postgres on EC2:* full control, but backups, failover and patching are ours to build.
  - *RDS PostgreSQL Multi-AZ:* simpler, but slower failover and less flexible replicas than Aurora.
- **Consequences:**
  - Easier: managed failover and backups; replicas scale reads.
  - Harder: replica lag means a just-ingested document can take seconds to appear; pgvector version follows Aurora's supported versions.
  - How we'd know it was wrong: if load tests at 2M chunks miss the p95 target even with tuning, a new ADR evaluates a dedicated vector database behind the existing store interface.

### ADR-014: Event-driven ingestion with S3, SQS and a dead-letter queue

Status: Accepted · Date: 2026-12-06

- **Context:** Documents must be searchable within 1 hour of change. Ingestion is bursty and must never slow down queries. Failed documents must not disappear silently.
- **Decision:** New or changed documents land in a versioned S3 bucket. Object events put a message on SQS. Autoscaled workers process each message and commit the new document version in one transaction. After three failed attempts a message moves to a dead-letter queue, which raises an alert. Workers are idempotent: a document hash means a repeated message changes nothing.
- **Alternatives considered:**
  - *Nightly cron job:* simple, but misses the freshness target.
  - *Ingestion inside the API:* fewer parts, but bursts would hurt query latency.
- **Consequences:**
  - Easier: freshness, isolation, automatic retries, visible failures.
  - Harder: idempotency and ordering must be designed in (an older version must never overwrite a newer one).
  - How we'd know it was wrong: a DLQ that keeps growing or freshness misses in the dashboards.

### ADR-015: ElastiCache Redis for answer cache and rate limits

Status: Accepted · Date: 2026-12-06

- **Context:** Many API tasks run at once. Repeated questions should be fast and cheap, and per-user rate limits must hold across all tasks.
- **Decision:** Use Multi-AZ ElastiCache Redis. Cache keys combine the normalised question with the user's **sorted role set** and the index version, so a cached answer can never reach a user with different permissions and re-indexing invalidates old answers. Rate limits use atomic Redis counters per user and per team.
- **Alternatives considered:** *cache in PostgreSQL* (adds load to the database on the hot path); *in-process cache* (each task has its own copy, so hit rates are low and rate limits don't hold).
- **Consequences:** fast shared cache and reliable limits; one more service; if Redis is down, the API skips the cache and **denies** requests it cannot rate-limit (fail closed).

### ADR-016: Put an LLM gateway in front of all model providers

Status: Accepted · Date: 2026-12-06

- **Context:** Every answer and embedding depends on an outside provider that can be slow, rate-limited or down. Costs must be capped per team, and the business wants no lock-in to one vendor.
- **Decision:** All model calls go through an internal LLM gateway service. It owns provider routing, fallback to a second provider, retries with backoff, timeouts, per-team token and cost caps, and usage logging. No other service holds provider API keys.
- **Alternatives considered:**
  - *Direct SDK calls in each service:* simplest, but fallback, caps and keys get duplicated everywhere.
  - *A managed or open-source gateway product:* faster to start, but another vendor or dependency on the hot path; can replace our implementation later behind the same interface.
- **Consequences:**
  - Easier: switching models or providers is a config change; one place to see and cap spend.
  - Harder: the gateway is on every request's critical path, so it runs as at least two tasks in two AZs.
  - Risk to watch: a fallback model may answer differently, so it must pass the golden set before it is enabled.

### ADR-017: Terraform for all infrastructure, with dev, staging and prod

Status: Accepted · Date: 2026-12-06

- **Context:** Production-shaped infrastructure must be reproducible, reviewed like code, and cheap to create for load tests and destroy afterwards.
- **Decision:** Every AWS resource is defined in Terraform modules, with remote state in S3 (encrypted, versioned) and state locking. Three environments (dev, staging, prod) use the same modules with different sizes. The demo profile is a Terraform variable set.
- **Alternatives considered:** *console clicks* (not reproducible); *CloudFormation* and *AWS CDK* (both fine, but Terraform is the most widely used and works beyond AWS).
- **Consequences:** reviewable changes with `terraform plan` in pull requests; the state file is sensitive and access to it is restricted.

### ADR-018: Run the reranker as its own service

Status: Accepted · Refines ADR-004 · Date: 2026-12-06

- **Context:** The cross-encoder is CPU-heavy and holds a model in memory. Inside the API it would make every API task large and scale the wrong thing.
- **Decision:** Deploy the reranker as a separate internal service that scales on its own CPU use. If it is slow or down, the API falls back to the RRF order with a stricter score threshold, and the trace records the fallback.
- **Alternatives considered:** *keep it in the API* (simpler, but wasteful scaling and noisy-neighbour latency).
- **Consequences:** independent scaling, a path to GPUs later; one more network hop of a few milliseconds.

### ADR-019: Edge protection with CloudFront and WAF; secrets in Secrets Manager with KMS

Status: Accepted · Date: 2026-12-06

- **Context:** An internet-facing assistant attracts bots, scraping and common web attacks. Database credentials and provider API keys must be rotated and their use audited.
- **Decision:** All traffic enters through CloudFront with AWS WAF (managed rule sets, rate-based rules). The load balancer accepts traffic only from CloudFront. Secrets live in Secrets Manager, encrypted with a customer-managed KMS key, rotated on a schedule, and read by services at startup through IAM roles.
- **Alternatives considered:** *public load balancer only* (no edge filtering); *Parameter Store* (cheaper, but no built-in rotation); *environment files* (secrets end up in images and logs).
- **Consequences:** fewer attacks reach the services; secret use appears in CloudTrail; WAF rules need tuning to avoid blocking real users.

## Example in full: ADR-011

**ADR-011: Use Amazon Cognito for authentication** — Status: Accepted · Supersedes ADR-010 · Date: 2026-12-05

- **Context:** Permissions depend entirely on knowing who the user is and which roles they hold. ADR-010's mock sign-in was a placeholder that could not be used in a real deployment, and the project runs on AWS.
- **Decision:** Use an Amazon Cognito user pool. Roles are Cognito groups (`hr`, `finance`, `engineering`, `security`, `admin`), delivered in the token's `cognito:groups` claim. FastAPI verifies every token's signature with Cognito's public keys. If verification fails or keys are unavailable, deny (BR-8). The mock sign-in remains only for local development and automated tests, behind a setting that is off in deployment.
- **Alternatives considered:**
  - *Keep the mock:* zero setup, but not production authentication and a weak portfolio story.
  - *Auth0:* mature and easy, but another outside vendor holding user data.
  - *Keycloak:* open source and powerful, but another server to run and secure on a small instance.
- **Consequences:**
  - Easier: real sign-in, MFA, password policies and token expiry without building them; the API never sees passwords.
  - Harder: AWS-specific setup (user pool, app client, groups); local development needs the mock.
  - Risk to watch: the mock must never be enabled in deployment. A startup check refuses to run with the mock on outside local/test.
  - How we'd know it was wrong: if Cognito's free tier or limits no longer fit, or a real employer identity provider is required, write a new ADR moving to OIDC with that provider.

## Template for new ADRs

**ADR-NNN: Title** — Status: proposed / accepted / superseded by ADR-MMM · Date

- **Context:** the problem and constraints that force a decision
- **Decision:** what we chose, stated precisely
- **Alternatives considered:** what else we looked at, and why not
- **Consequences:** what gets easier, what gets harder, risks to watch, and how we'll know if it was wrong
