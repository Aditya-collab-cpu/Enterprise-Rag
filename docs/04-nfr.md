# 4. NFR — Non-Functional Requirements

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-05

**In one line:** the FRD says *what* the system does; the NFR says *how well* it must do it — how secure, how fast, how cheap, how accurate, how fresh — as numbers we can measure.

The hard limits are zero permission leaks, p95 answer time of 5 seconds or less, and a total project spend within $5 of AI credit and $100 of cloud credit. Scale targets are deliberately small: the design should scale, but this budget can't prove it.

| Category | Requirement | Target | Measured by |
| --- | --- | --- | --- |
| Security | Restricted content never reaches unauthorized users | 0 leaks | Permission test suite on every build |
| Security | Secrets never in code, logs or traces | 0 findings | Secret scanning in CI; log redaction checks |
| Security | Traffic encrypted in transit | TLS on all public endpoints | Deployment check |
| Latency | End-to-end answer time | p95 ≤ 5 s, p50 ≤ 3 s | Per-request traces |
| Latency | Stage budgets (p95) | Rewrite 300 ms, retrieval 200 ms, rerank 500 ms, context 100 ms, LLM 3,500 ms, checks 400 ms | Span timings |
| Throughput | Concurrent users for the demo | 5 users, 2 requests/s sustained | Small load test |
| Availability | Single-instance demo, best effort | Recover within 2 h (RTO); lose ≤ 24 h of data (RPO) | Nightly backup restore test |
| Cost | Project-lifetime AI spend | ≤ $5, hard provider limit | Provider dashboard + per-request cost in traces |
| Cost | Cloud spend | ≤ $100 credit; alerts at 25%, 50%, 75% | Budget alerts |
| Cost | Per-query token caps | Context ≤ 3,000 tokens; answer ≤ 400 tokens | Enforced in code; traced |
| Quality | Answer accuracy | ≥ 85% | Golden set |
| Quality | Retrieval recall | Recall@50 ≥ 90% | Golden set |
| Quality | Faithfulness | ≥ 0.90 | Golden set, judged |
| Quality | Valid citations | 100% | Label validation |
| Quality | Correct abstention on no-answer questions | ≥ 90% | No-answer subset |
| Freshness | Updated policy reflected | ≤ 24 h automated; ≤ 15 min on manual re-index | Ingestion logs |
| Observability | Requests traced | 100% (full detail sampled), 30-day retention | Trace store |
| Privacy | Personal data in logs and traces | Redacted; 30-day retention | Log review |
| Maintainability | Every model, prompt, threshold and index is versioned | Regression gate blocks a release if golden-set scores drop | CI pipeline |

## Glossary

- **p50 / p95:** half / 95% of requests finish faster than this (1 in 20 is slower than p95).
- **RTO (Recovery Time Objective):** how long the system may be down after a failure.
- **RPO (Recovery Point Objective):** how much recent data we can afford to lose.
- **Regression gate:** an automatic check that blocks a release if quality scores drop.