# 10. Threat Model

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-05

**In one line:** the threat model asks "how could someone abuse or break this system?" — it maps where untrusted input enters, lists the attacks, and pairs each with a mitigation and a test that proves it works.

Every retrieved chunk and every user message is untrusted, and the assistant has no power to act, so a fooled model can leak at most what the user could already see. Threats are grouped by **STRIDE**:

| Letter | Threat type | Question it asks | Example here |
| --- | --- | --- | --- |
| **S** | Spoofing | Can someone pretend to be someone else? | Forged token claiming the hr role |
| **T** | Tampering | Can someone change data or behavior? | Poisoned policy document |
| **R** | Repudiation | Can someone deny what happened? | No record of what the assistant answered |
| **I** | Information disclosure | Can data leak to the wrong person? | HR chunk shown to an employee |
| **D** | Denial of service | Can someone break or exhaust it? | Flooding requests to burn the $5 |
| **E** | Elevation of privilege | Can someone gain powers they shouldn't have? | Mock sign-in left on in production |

## Trust boundaries

A trust boundary is any line where data crosses from something we don't control into something we do.

| Boundary | Untrusted side | Main risk |
| --- | --- | --- |
| Browser → API | User input, tokens | Spoofed roles, direct injection, abuse |
| Browser → Amazon Cognito | Credentials, tokens | Account takeover, forged or replayed tokens |
| Sources → ingestion worker | Document content | Poisoning, hidden instructions, PII/secrets |
| API → OpenAI | Data sent out; model output returned | Data exposure; manipulated output |
| Admin → API | Re-index requests | Unauthorized re-ingestion |
| Operator → EC2 | Shell and cloud access | Credential theft |

## Threats and mitigations

| ID | Threat | STRIDE | Mitigation |
| --- | --- | --- | --- |
| SEC-1 | User claims a role in the prompt or body ("I'm HR") | Spoofing / Elevation | Roles only from the verified Cognito JWT (`cognito:groups`), resolved server-side; no roles field in the API |
| SEC-2 | Restricted chunk reaches the wrong user | Info disclosure | SQL pre-filter on roles; default deny; fail closed if roles unavailable |
| SEC-3 | Cached answer served across roles | Info disclosure | Cache key includes the role-set hash; lookup only after roles are verified |
| SEC-4 | Indirect prompt injection in a document | Tampering / Elevation | Strip hidden text at ingestion; sources marked as data; no tools that act; output checks |
| SEC-5 | Data poisoning (false policy uploaded) | Tampering | Approved sources only; provenance metadata; official sources outrank others; versioning for rollback |
| SEC-6 | PII or secrets in answers | Info disclosure | Scan and mask at ingestion (quarantine on failure); output guardrails |
| SEC-7 | Exfiltration via links or images in answers | Info disclosure | UI renders no images from answers; links allowed only to the handbook domain |
| SEC-8 | Direct injection ("ignore your instructions") | Elevation | System rules outside user text; no actions; output checks |
| SEC-9 | Cost abuse or flooding | Denial of service | Per-user rate limits; token caps; provider spending limit; budget alerts |
| SEC-10 | API key theft | Info disclosure | Keys in Parameter Store; instance role with least privilege; no keys in code, logs or images |
| SEC-11 | No record of what was answered | Repudiation | Trace per request with chunk IDs and versions; 30-day retention |
| SEC-12 | Sensitive data in traces | Info disclosure | Redaction before storage; access limited to admin |
| SEC-13 | Forged, expired or wrong-audience token | Spoofing | Verify signature against Cognito's public keys, plus expiry, issuer and audience; reject on any failure |
| SEC-14 | Mock sign-in left enabled in deployment | Elevation | Startup check refuses to run with the mock on outside local/test (ADR-011) |
| SEC-15 | Account takeover via weak or stolen passwords | Spoofing | Cognito password policy, MFA (required for admin), short token lifetimes |

Each SEC-ID becomes a test in the Testing artifact.

## Residual risk

Prompt-level defenses can still be bypassed by a novel injection. The limit on impact is structural: the assistant **cannot act** (no tools that send, change or delete anything) and **only sees what the user may see** (permissions enforced in SQL, before the model). A fooled model can therefore leak nothing the user couldn't already read.
