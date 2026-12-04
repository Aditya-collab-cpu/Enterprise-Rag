# 5. HLD — High-Level Design

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-05

**In one line:** the HLD is the first document that names technology — it shows the whole system's architecture end to end and which service does each job.

The system is two pipelines around one database: an offline ingestion worker that builds a permission-tagged hybrid index in PostgreSQL, and an online API that retrieves, reranks and generates cited answers, with tracing and evaluation around both.

## End-to-end flow

```
INGESTION (offline)
 approved sources → parse & clean (strip hidden text) → PII/secret scan
 → structure-aware chunking (heading paths, parent sections)
 → metadata + allowed roles → embeddings + keyword index → PostgreSQL
 ↻ re-runs process only changed documents

QUERY (online)
 authenticated question → route → rewrite follow-ups → cache check (keyed by role set)
 → hybrid retrieval, pre-filtered by roles + current version → RRF fusion
 → cross-encoder rerank + threshold → context build (parents, dedupe, labels, budget)
 → grounded generation → citation validation + output guardrails → cited answer

AROUND BOTH
 trace per request · feedback storage · golden-set evaluation · budget alerts
```

## Service selection

| Concern | Choice | Why (see ADRs) |
| --- | --- | --- |
| API and web UI | Python + FastAPI, minimal web chat page | Simple, typed, async; one language for the whole system |
| Database, vectors, filters | PostgreSQL 16 + pgvector (HNSW index) | Vectors, metadata, roles and keyword search in one database; permission filter in SQL (ADR-001, ADR-006) |
| Keyword search | PostgreSQL full-text search | Hybrid search without another system (ADR-003) |
| Embeddings | OpenAI text-embedding-3-small | Low cost, good quality, one-time ingestion cost (ADR-002) |
| Reranker | Small open-source cross-encoder on CPU, in the API process | Free; data stays on our server (ADR-004) |
| LLM | OpenAI small, low-cost chat model, pinned in config | Fits the $5 budget; chosen by golden-set results (ADR-009) |
| Authentication | Amazon Cognito user pool; roles from Cognito groups (`cognito:groups` claim); FastAPI verifies JWT signatures; mock sign-in only for local dev and tests, disabled in deployment | Real OAuth 2.0 / OIDC auth with MFA and no extra server to run; free tier covers the demo (ADR-011, supersedes ADR-010) |
| Tracing | Structured JSON traces stored in PostgreSQL + application logs | Free, queryable, no data leaves the server |
| Packaging and hosting | Docker Compose on one AWS EC2 instance | Cheapest realistic deployment (ADR-005) |
| Secrets | AWS Systems Manager Parameter Store | Keys never in code or images |

## How the design meets the NFR

| NFR target | Design choice that delivers it |
| --- | --- |
| 0 permission leaks | Roles only from verified Cognito tokens (fail closed if verification fails); role filter inside the SQL query (pre-filter), default deny, role-keyed cache |
| p95 ≤ 5 s | Fast hybrid retrieval in one database; small reranker; capped context and answer length |
| ≤ $5 AI spend | Small models, embed once, cache answers, token caps |
| ≤ $100 cloud | One EC2 instance, no managed databases or load balancers |
| Recall@50 ≥ 90% | Hybrid search (vector + keyword) with RRF |
| Faithfulness ≥ 0.90 | Reranking, grounded prompt, citation validation |
| Freshness ≤ 24 h | Incremental re-ingestion by content hash |

## Deliberately out of v1

Agentic and graph RAG, multi-query and HyDE are deferred until golden-set results show a need (ADR-008); they cost more calls and the budget is small.