# 7. Sequence Diagrams

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-05

**In one line:** C4 shows what *exists*; sequence diagrams show what *happens*, step by step over time, for one scenario.

Three flows cover the system: signing in, asking a question, and re-indexing a changed document. Read each top to bottom: time flows downward, each vertical line is a participant, each arrow is a message, and `alt` boxes are "if / else" branches.

## Flow 1 — Sign-in

The browser gets a signed token from Cognito; the API never sees the password.

```mermaid
sequenceDiagram
    autonumber
    actor U as Employee
    participant W as Web chat UI
    participant CG as Amazon Cognito

    U->>W: Open the assistant
    W->>CG: Redirect to Cognito sign-in
    U->>CG: Email + password (+ MFA)
    CG-->>W: Signed tokens (JWT with cognito:groups)
    W-->>U: Chat page ready
    Note over W: Token sent with every request; never stored in the URL
```

## Flow 2 — Ask a question

Roles are resolved from the verified token before anything else; permissions are applied inside the SQL query; every step is traced.

```mermaid
sequenceDiagram
    autonumber
    actor U as Employee
    participant W as Web chat UI
    participant A as API (auth + router)
    participant C as Answer cache
    participant PG as PostgreSQL + pgvector
    participant RR as Reranker (in API)
    participant O as OpenAI API

    U->>W: "And for international trips?"
    W->>A: POST /v1/chat + JWT
    A->>A: Verify JWT signature (Cognito public keys) → roles
    alt Token invalid or roles unavailable
        A-->>W: 401 / denied (fail closed, BR-8)
    end
    A->>A: Route: small talk / personal / knowledge
    alt Personal-data question
        A-->>W: Decline + point to HR portal (declined_personal)
    end
    A->>O: Rewrite follow-up into standalone question
    O-->>A: "What is the travel limit for international trips?"
    A->>C: Lookup (question + role-set hash)
    alt Cache hit
        C-->>A: Cached cited answer
        A-->>W: Answer + citations
    else Cache miss
        A->>O: Embed question
        O-->>A: Question vector
        A->>PG: Vector search + keyword search, WHERE is_current AND roles match
        PG-->>A: 50 + 50 candidates (only allowed chunks)
        A->>A: RRF fusion
        A->>RR: Score candidates vs original question
        RR-->>A: Top 5 above threshold
        alt Nothing above threshold
            A-->>W: "I couldn't find that" (declined_no_source)
        else Enough evidence
            A->>PG: Fetch parent sections
            A->>A: Build context: dedupe, label [S1]..[S5], 3k-token budget
            A->>O: Grounded prompt (sources as data, cite every claim)
            O-->>A: Draft answer with [S1] labels
            A->>A: Validate labels, mask PII/secrets, strip untrusted links
            A->>C: Store answer (keyed by role set)
            A-->>W: Answer + clickable citations + trace_id
        end
    end
    A->>PG: Save trace (timings, scores, chunk IDs, tokens, cost)
    W-->>U: Show cited answer
```

## Flow 3 — Re-index a changed document

Only changed documents are processed; the new version replaces the old atomically, and cached answers that cited it are cleared.

```mermaid
sequenceDiagram
    autonumber
    actor AD as Admin
    participant A as API
    participant I as Ingestion worker
    participant H as GitLab handbook
    participant O as OpenAI API
    participant PG as PostgreSQL + pgvector

    AD->>A: POST /v1/admin/reindex + JWT
    A->>A: Verify JWT; require admin role
    A->>I: Start re-index job
    A-->>AD: 202 Accepted (job id)
    I->>H: Fetch pages from approved sources only
    H-->>I: Markdown pages
    I->>I: Content hash per document
    alt Hash unchanged
        I->>I: Skip (no cost)
    else New or changed document
        I->>I: Parse, clean, strip hidden text
        I->>I: Scan for PII / secrets
        alt Scan fails
            I->>PG: Mark document quarantined
        else Clean
            I->>I: Structure-aware chunks + metadata + allowed roles
            I->>O: Embed chunks (batched)
            O-->>I: Vectors
            I->>PG: Transaction: insert new version, mark old superseded
            I->>PG: Clear cache entries that cited this document
        end
    end
    I->>PG: Record ingestion status
    AD->>A: GET status
    A-->>AD: Indexed / quarantined counts
```

## What each flow proves

| Flow | Requirements it shows working |
| --- | --- |
| 1. Sign-in | FR-PLT-1, ADR-011, threat SEC-1 |
| 2. Ask a question | AC-1 to AC-4, AC-9, AC-11; BR-1, BR-3, BR-4, BR-8; FR-PLT-2, FR-PLT-5 |
| 3. Re-index | AC-5, AC-10, AC-11; FR-ING-1 to FR-ING-7; FR-PLT-4 |
