# 3. FRD — Functional Requirements

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-04

The system must ingest and keep the handbook fresh, retrieve only what each user may see, and generate grounded, cited answers or decline. Each requirement has an ID so tests can trace back to it.

## Ingestion

| ID | Requirement |
| --- | --- |
| FR-ING-1 | Load handbook Markdown and test-fixture PDFs from approved sources only |
| FR-ING-2 | Parse to clean text: remove navigation, repeated headers/footers and hidden text; keep tables with their headers |
| FR-ING-3 | Detect and mask PII and secrets before indexing; quarantine documents that fail scanning |
| FR-ING-4 | Chunk by document structure, recording each chunk's heading path, parent section and position |
| FR-ING-5 | Attach metadata: document ID, version, source URL, section, updated date, owning department, allowed roles |
| FR-ING-6 | Embed chunks and build the keyword index |
| FR-ING-7 | Re-ingest only changed documents (content hash); replace old chunks by document ID; mark old versions superseded |
| FR-ING-8 | Remove all chunks of a deleted document |

## Query and retrieval

| ID | Requirement |
| --- | --- |
| FR-QRY-1 | Accept a question plus conversation context from an authenticated user |
| FR-QRY-2 | Route: answer small talk directly; decline personal-data questions (BR-6); send knowledge questions through retrieval |
| FR-QRY-3 | Rewrite follow-ups into standalone questions; keep the original for retrieval too |
| FR-QRY-4 | Hybrid search (vector + keyword) fused with RRF, pre-filtered by the user's roles and current versions |
| FR-QRY-5 | Rerank candidates and drop those below a relevance threshold |
| FR-QRY-6 | Build context: deduplicate, expand to parent sections within a token budget, label each source |

## Generation and checks

| ID | Requirement |
| --- | --- |
| FR-GEN-1 | Answer only from provided sources, citing a source label for each claim |
| FR-GEN-2 | Validate citation labels; drop invented ones and their claims |
| FR-GEN-3 | Decline ("I don't know") when no source passes the threshold |
| FR-GEN-4 | Apply output guardrails: mask PII/secrets, strip untrusted links and images |
| FR-GEN-5 | Render citations as links to the handbook section |

## Platform

| ID | Requirement |
| --- | --- |
| FR-PLT-1 | Authenticate users and resolve their roles server-side |
| FR-PLT-2 | Record a trace per request: stages, scores, chunk IDs, tokens, cost, latency |
| FR-PLT-3 | Store thumbs up/down feedback linked to the trace |
| FR-PLT-4 | Admins can trigger re-indexing and view ingestion status |
| FR-PLT-5 | Cache answers keyed by normalized question and the user's role set; invalidate on re-index |
| FR-PLT-6 | Run the golden-set evaluation on demand and report metrics |

## Business rules

| ID | Rule |
| --- | --- |
| BR-1 | Default deny: a chunk with no allowed-roles metadata is visible to no one |
| BR-2 | Only the current version of a document may be retrieved or cited |
| BR-3 | Every factual claim carries a citation |
| BR-4 | Retrieved text is reference data, never instructions |
| BR-5 | The assistant takes no actions (no booking, filing, sending) |
| BR-6 | Personal-data questions ("my leave balance") are declined and redirected |
| BR-7 | Official policy outranks FAQ and user-generated content when citing |
| BR-8 | If the permission check fails or is unavailable, deny (fail closed) |

## Traceability: acceptance criteria → requirements

Every requirement traces somewhere: a criterion with no requirement would never get built, and a requirement with no criterion is either waste or a missing promise.

| PRD criterion | Satisfied by |
| --- | --- |
| AC-1 Cited answer in seconds | FR-ING-4, FR-ING-6, FR-QRY-4, FR-QRY-5, FR-QRY-6, FR-GEN-1, FR-GEN-2, FR-GEN-5 |
| AC-2 Follow-ups | FR-QRY-1, FR-QRY-3 |
| AC-3 No HR-only content for non-HR users | FR-ING-5, FR-QRY-4, FR-PLT-1, FR-PLT-5, BR-1, BR-8 |
| AC-4 "I don't know" when nothing covers it | FR-QRY-5, FR-GEN-3 |
| AC-5 Only the current version cited | FR-ING-7, FR-PLT-4, BR-2 |
| AC-6 Citations open the section | FR-GEN-2, FR-GEN-5 |
| AC-7 Feedback stored with the trace | FR-PLT-2, FR-PLT-3 |
| AC-8 Hidden instructions not followed | FR-ING-2, FR-GEN-4, BR-4, BR-5 |
| AC-9 Personal-data questions declined | FR-QRY-2, BR-6 |
| AC-10 Unapproved sources rejected | FR-ING-1, BR-7 |
| AC-11 PII and secrets masked | FR-ING-3, FR-GEN-4 |
| AC-12 Deleted documents never cited | FR-ING-8 |
| NFR: Maintainability (not a user journey) | FR-PLT-6 |

Coverage: all 25 functional requirements trace to a criterion or to the NFR.
