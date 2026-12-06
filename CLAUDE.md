# CLAUDE.md: Enterprise RAG Assistant (handoff for the coding agent)

Read this first. It sums up the design phase, so you can continue straight into the build.

## 1. What this project is

A **production-grade, enterprise-standard RAG assistant** built as a public portfolio project (GitHub + LinkedIn). Employees ask HR/IT/finance/security policy questions. The assistant answers **only from documents the user's role may see**, **with citations**, and says "I don't know" rather than guessing.

- **Owner:** Aditya (GitHub: `Aditya-collab-cpu/Enterprise-Rag`). Learning RAG deeply while building, so treat this as a teaching project too (see section 9).
- **Standard:** "ENTERPRISE STANDARD, being shown to the world. Design for production itself." Never treat it as a toy.
- **Pattern:** a **production target** architecture (multi-AZ AWS) plus a **demo profile** (the same containers on one EC2 instance) that fits the budget. Production-scale claims are proven by load tests on temporary, production-shaped infrastructure created and destroyed with Terraform.

## 2. Hard constraints

- **Budget:** ~$5 OpenAI API credit; $100 AWS free-trial credit. Track spend, and never leave paid infrastructure running.
- **Documents:** the public GitLab handbook (https://gitlab.com/gitlab-com/content-sites/handbook, `content/handbook/**/*.md`; likely a few thousand pages, exact count not yet measured) plus **fake test fixtures** (outdated policy version, poisoned doc from an unapproved source, hidden-instruction doc, fake PII and fake API key, a PDF with headers/footers/a table, HR-only synthetic compensation data). All fixtures are clearly labelled fake.
- **Corpus sizes:** a dev subset of ~200 pages (Phases 1–3) → the full handbook (Phase 4 onward, all demos and evals) → a synthetic 2M-chunk corpus (Phase 7 load test).
- **Secrets:** OpenAI key only in a local `.env` (git-ignored). In AWS: Secrets Manager + KMS. Never in code, images, logs or chat.
- **Machine:** Windows laptop. The repo is at `C:\aiprep\enterpriserag`, and the files use CRLF line endings.

## 3. Design docs (all in `docs/`, the source of truth)

| File | Contents |
| --- | --- |
| 01-brd.md | Business requirements, BR-1… (BR-8: fail closed on auth/permission errors) |
| 02-prd.md | Personas; acceptance criteria AC-1..AC-12 (Given/When/Then) |
| 03-frd.md | 25 functional requirements (FR-ING-*, FR-QRY-*, …), each traced to an AC |
| 04-nfr.md | **v2.0.** SLOs with production vs demo columns: 99.9% availability, p95 ≤ 5 s at 50 req/s, 2M chunks, 0 permission leaks, RPO ≤ 15 min, RTO ≤ 1 h, freshness ≤ 1 h, 1-year tamper-evident audit |
| 05-hld.md | **v2.0.** Production architecture, end-to-end flow, service selection, NFR mapping |
| 06-c4.md | **v2.0.** C4 Levels 1, 2, 3a (API components), 3b (ingestion worker components) in Mermaid |
| 07-sequence.md | Sign-in, ask a question, re-index flows (v1; touch-up pending) |
| 08-lld.md | Tables, state machine, the pre-filter SQL (v1; touch-up pending) |
| 09-adrs.md | **v2.0.** ADR-001..019 |
| 10-threatmodel.md | STRIDE, SEC-1..15 (v1; upgrade pending) |
| 11-deployment.md | v1 single-EC2 + Cognito (upgrade pending) |
| 12-testing.md | Golden set of 200 + smoke set of 30; AC → test traceability (upgrade pending) |

There's a mirror of these docs in a Claude Doc ("Enterprise RAG Assistant — Design Docs"), but the repo is canonical.

**Pending doc work, to finish "just ahead of code":** the threat model (OWASP Top 10 for LLMs, WAF, private networking, gateway, SQS/DLQ, Redis cache poisoning, supply chain) is due before Phase 3. Testing (load, chaos/failover, CI security scans, DLQ and idempotency tests) is due before Phase 5. Sequence and LLD touch-ups (Redis key design, rate limiter, gateway fallback, the S3→SQS→worker→DLQ flow, SQS message schema, idempotency, audit record schema) are due before Phase 6. Deployment (2-AZ topology, Terraform layout, dev/staging/prod, GitHub Actions → ECR → ECS blue/green) is due before Phase 7. Add a new **13-operations.md** (runbooks, incident severity levels, SLO burn-rate alerts, on-call, retention, restore drills) before Phase 7. ADRs are never rewritten. Change a decision with a new ADR that supersedes the old one; the only edit allowed on an old ADR is its Status field.

## 4. Architecture in brief

**Query path:** CloudFront + WAF → ALB → API (FastAPI) verifies the **Cognito JWT** (roles = `cognito:groups`: hr, finance, engineering, security, admin) → rate limiter (Redis) → router + follow-up rewriter → **answer cache (Redis, key = normalised question + sorted role set + index version)** → **hybrid retrieval** on the Aurora read replica (pgvector HNSW + Postgres full-text, **role pre-filter in SQL, default deny**) → RRF → **rerank service** (CPU cross-encoder, top 5 over a threshold; falls back to RRF order if down) → context builder (parents, dedupe, source labels, ~3k-token budget) → generator via the **LLM gateway** (cites [S1]…, ≤ 400 tokens) → guardrails (citation validation, PII masking, abstain when evidence is weak) → audit writer (S3 Object Lock) → streamed answer. OpenTelemetry spans on every step.

**Ingestion:** S3 (versioned) → event → SQS → autoscaled worker: consume (idempotent by doc hash) → parse → clean (strip hidden text/scripts) → PII and secrets scan → structure-aware chunking (heading paths, parent-child) → ACL tagger (default deny) → embed via the gateway (text-embedding-3-small) → commit the new version in **one transaction** (flip `is_current`, clear the cache). Three failures → DLQ + alert. An older version never overwrites a newer one.

**The key invariant:** `WHERE is_current AND allowed_roles && :user_roles`. Empty `allowed_roles` matches nobody. Roles come only from verified tokens. Every auth, permission or guardrail failure **fails closed**.

**Stack:** Python 3.11+, FastAPI, PostgreSQL + pgvector (Aurora in production), Redis, OpenAI (embeddings + a small chat model pinned per environment), a sentence-transformers cross-encoder, Cognito (mock auth only for local/test, and the app refuses to start with the mock on elsewhere), OpenTelemetry, Terraform, GitHub Actions, Docker.

**Deferred (ADR-008):** agentic/graph RAG, multi-query, HyDE. Add them only if golden-set results show a need.

## 5. Build plan (thin vertical slices; each phase ends working, tested, measured)

| Phase | Build | Done when |
| --- | --- | --- |
| **0. Foundation** ← START HERE | Repo structure, docker-compose (Postgres + pgvector, Redis), FastAPI skeleton with `/health` (checks DB + Redis), config from `.env`, `.env.example`, `.gitignore`, `pyproject.toml` (ruff, pytest), pre-commit, GitHub Actions CI (lint + test) | `docker compose up` works, `/health` green, CI green |
| 1. Data + golden set | Handbook downloader (full corpus capable; develop on a ~200-page subset), fake fixtures, the first 50 golden questions (question, user roles, relevant chunk IDs, reference answer; in employees' words; covering all roles and tricky cases) | Corpus + questions committed |
| 2. Naive baseline | Ingest → dense search → answer; eval runner (Recall@5, MRR, nDCG, faithfulness) | First baseline numbers recorded |
| 3. Permissions | Roles per chunk, SQL pre-filter, default deny, mock auth | Leak tests: **0 leaks** |
| 4. Retrieval quality | Hybrid + RRF, reranker, parent-child context; switch to the full handbook | Each piece beats the previous eval numbers |
| 5. Trustworthy answers | Citations + validation, abstain, guardrails, PII masking, injection defence; golden set to 200 | Release gate in CI |
| 6. Production features | LLM gateway, Redis cache + rate limits, SQS ingestion + DLQ, OpenTelemetry, audit log | Real traces match the sequence diagrams |
| 7. Cloud | Terraform demo profile (EC2 + Cognito); production-shaped stack applied → load-tested at 2M chunks → destroyed | Live URL, load-test report, destroy confirmed |
| 8. Polish | README with architecture diagram, eval dashboard, demo video | Resume/LinkedIn-ready |

Estimated OpenAI spend for the whole build is ~$1–2. Embedding the full handbook is roughly $0.10–0.20.

**Target repo layout:**
```
app/{api,ingestion,retrieval,generation,gateway,core}/
eval/  tests/{unit,integration,security}/  infra/terraform/
docker-compose.yml  pyproject.toml  .env.example  .github/workflows/
```

## 6. Immediate next step

Phase 0 is blocked only on confirming that the laptop has **Python 3.11+** and **Docker Desktop** (`python --version`, `docker --version`, `docker compose version`). Then build Phase 0 as listed above.

## 7. Engineering conventions

- Every module/test should trace to FR/AC/NFR IDs from the docs (in docstrings or test names), keeping the traceability chain intact.
- Interfaces before implementations: vector store, LLM provider and reranker behind interfaces (vendor independence, ADR-016).
- Config-driven: model names, thresholds, top-k and budgets live in config, versioned per environment.
- Tests: unit + integration + **security/leak tests** from day one. The eval gate blocks regressions.
- Small, focused commits with clear messages. Commit or push only when Aditya asks.

## 8. Progress log so far (public)

- Day 1: BRD. Day 2: PRD → threat model (v1 docs). LinkedIn posts drafted for both.
- 2026-12-06: enterprise upgrade of NFR, HLD, C4, ADRs to v2.0.
- Next LinkedIn post: Day 3, on the enterprise upgrade and Phase 0 foundation.

## 9. How to work with Aditya (important)

- **Teaching mode:** for each piece, give the big picture first, then step by step, with an analogy where it helps. Then a "Let's Check Your Understanding" with 1–2 questions, and wait for answers. If he says "next" / "move on" / "skip", move on.
- Keep explanations **simple and concrete**. He prefers tables and short explanations, and one step at a time. Never dump everything at once.
- Correct misconceptions respectfully, and don't just agree. Point out errors in provided material.
- Label extra information clearly as extra.
- After each milestone, offer the commit message and a short LinkedIn post draft.
- Tone: friendly (he calls you "champ"), professional, and focused.
