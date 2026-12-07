# 8. LLD — Low-Level Design

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-05

**In one line:** the LLD pins down the exact details engineers build from — every API request and response, every database table and column, and every state a document can be in.

Four API endpoints, seven tables and one document lifecycle define the build. Roles always come from the verified Cognito token, never from the request body.

## API contracts

| Method and path | Auth | Purpose |
| --- | --- | --- |
| POST /v1/chat | Any signed-in user | Ask a question; returns a cited answer |
| POST /v1/feedback | Any signed-in user | Thumbs up/down on a trace |
| POST /v1/admin/reindex | admin | Re-ingest changed documents |
| GET /v1/health | None | Liveness and dependency status |

Every authenticated request carries `Authorization: Bearer <Cognito JWT>`.

`POST /v1/chat` request:

```json
{
  "conversation_id": "c_123",
  "message": "And for international trips?"
}
```

Response:

```json
{
  "trace_id": "t_9f2",
  "answer": "International trips allow ... [S1].",
  "status": "answered",
  "citations": [
    {"label": "S1", "title": "Travel policy", "section": "International travel",
     "url": "https://handbook.example/travel#international", "version": 3, "updated": "2026-03-01"}
  ],
  "latency_ms": 2190
}
```

`status` is one of:

| Status | Meaning | Acceptance criterion |
| --- | --- | --- |
| `answered` | Cited answer returned | AC-1 |
| `declined_no_source` | Nothing passed the threshold ("I couldn't find that") | AC-4 |
| `declined_personal` | Personal-data question, redirected to HR portal | AC-9 |
| `error` | Safe message only, never stack traces | — |

Notice there is **no `roles` field** in the request: a user who sends one is ignored. Roles come only from the verified token (threat SEC-1).

## Database schema

| Table | Key columns | Notes |
| --- | --- | --- |
| documents | id, source_path, title, url, version, content_hash, department, allowed_roles text[], status, is_current, updated_at | One row per document version |
| chunks | id, document_id, parent_id, position, heading_path, text, tsv tsvector, embedding vector(1536), allowed_roles text[], is_current | HNSW index on embedding; GIN index on tsv and allowed_roles |
| parents | id, document_id, heading_path, text | Sections sent to the LLM |
| users | id (Cognito sub), email | Roles are never stored here; they come from the token |
| cache_entries | key_hash, role_set_hash, answer_json, source_versions, created_at | Invalidated when a cited document changes |
| traces | id, user_id, created_at, spans jsonb, tokens_in, tokens_out, cost_usd, status | 30-day retention |
| feedback | trace_id, user_id, rating, comment, created_at | Feeds the golden set |

The permission pre-filter is part of every retrieval query:

```sql
WHERE is_current AND allowed_roles && :user_roles
```

`&&` means "the two arrays share at least one value." An empty `allowed_roles` matches no user, which is default deny (BR-1).

## Document lifecycle

Every document version moves through these states; only `current` versions can ever be retrieved or cited.

```mermaid
stateDiagram-v2
    [*] --> fetched: source pulled (approved only)
    fetched --> skipped: hash unchanged
    fetched --> parsed: new or changed
    parsed --> scanned: cleaned, hidden text stripped
    scanned --> quarantined: PII/secret scan fails
    scanned --> embedded: chunked + tagged with roles
    embedded --> failed: embedding error
    failed --> embedded: retry
    embedded --> current: committed in one transaction
    current --> superseded: newer version committed
    current --> deleted: removed at source
    quarantined --> parsed: fixed and re-run
    skipped --> [*]
    superseded --> [*]
    deleted --> [*]
```

| State | Retrievable? | Meaning |
| --- | --- | --- |
| fetched / parsed / scanned / embedded | No | Work in progress |
| skipped | No change | Content hash unchanged; nothing to do |
| quarantined | No | Failed PII/secret scan; needs a human |
| failed | No | Embedding call failed; retried |
| current | Yes | The only state search and citations use |
| superseded | No | An older version, kept for audit |
| deleted | No | Removed at source; chunks purged |

## Key configuration (versioned)

| Setting | Initial value |
| --- | --- |
| Child chunk size / overlap | ~300 tokens / 15% |
| Candidates per retriever | 50 dense + 50 keyword, RRF k = 60 |
| Rerank keep / threshold | top 5 above a tuned score |
| Context budget | 3,000 tokens |
| Max answer | 400 tokens |
