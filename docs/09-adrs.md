# 9. ADRs — Architecture Decision Records

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-05

**In one line:** an ADR records one important decision — what we chose, what we rejected, why, and what it costs us — so anyone can later understand the reasoning, not just the result.

Eleven decisions shape v1. ADRs are never edited after acceptance: a changed decision gets a **new** ADR that supersedes the old one (ADR-011 supersedes ADR-010).

## Summary

| ADR | Decision | Rejected alternatives | Why | Trade-off accepted | Status |
| --- | --- | --- | --- | --- | --- |
| 001 | PostgreSQL + pgvector as the single store | Pinecone, Qdrant, OpenSearch | One system for vectors, metadata, roles and keyword search; free on our instance | Not proven at very large scale | Accepted |
| 002 | OpenAI text-embedding-3-small | Larger embedding model; local open-source model | Low one-time cost, good quality, no model hosting | Text leaves our server for embedding (acceptable: public handbook) | Accepted |
| 003 | Hybrid search with PostgreSQL full-text + RRF | Dense only; a separate BM25 engine | Catches exact terms and codes; no extra system | Postgres ranking is not true BM25 | Accepted |
| 004 | Self-hosted CPU cross-encoder reranker | Hosted rerank API; no reranking | Free, private, big precision gain | Adds ~hundreds of ms; limited input length | Accepted |
| 005 | One EC2 instance with Docker Compose | RDS, managed OpenSearch, load balancer, Kubernetes | Fits $100 credit; simple to operate | Single point of failure; manual scaling | Accepted |
| 006 | Permission pre-filter in SQL, default deny | Post-filtering; separate index per role | No under-fill; forbidden chunks never retrieved | Roles must be kept in sync on every chunk | Accepted |
| 007 | Structure-aware chunking with heading paths and parent sections | Fixed-size chunks; semantic chunking | Handbook is well-structured Markdown; precise search, complete context | More ingestion logic | Accepted |
| 008 | Defer agentic RAG, graph RAG, multi-query, HyDE | Building them in v1 | Extra calls and cost without proven need | Multi-hop questions may be weaker in v1 | Accepted |
| 009 | Small, low-cost OpenAI chat model, pinned in config | A larger model | Fits the $5 budget; swap if evals demand it | Possibly lower answer quality on hard questions | Accepted |
| 010 | Mock sign-in with signed role tokens | Real SSO (OIDC) | Realistic role checks with no identity provider | Not production authentication | **Superseded by ADR-011** |
| 011 | Amazon Cognito for authentication | Keep the mock; Auth0; Keycloak | Real OAuth 2.0 / OIDC with MFA, no extra server, fits AWS, free tier covers the demo | AWS dependency and setup work; mock must never be enabled in deployment | Accepted |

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