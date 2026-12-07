# 2. PRD — Product Requirements

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-04

The product is a chat assistant that answers handbook questions with citations, adapts what it shows to each person's role, and says "I don't know" rather than guessing. Five personas drive the design.

## Personas

| Persona | Role (access) | Needs | Frustration today |
| --- | --- | --- | --- |
| Priya, new hire (week 2) | employee | Quick answers on leave, expenses, onboarding | Doesn't know where anything is; afraid to ask "basic" questions |
| Marcus, backend engineer | employee, engineering | Engineering practices, security rules, on-call policy | Searches return dozens of pages; answers buried |
| Hannah, HR specialist | employee, hr | Confidential HR policies (e.g., compensation bands) | Answers the same questions daily |
| Sam, compliance officer | employee, security | Proof of what the assistant said and why | No audit trail for informal answers |
| Alex, platform admin | admin | Keep content fresh, monitor cost and quality | No visibility into failures or spend |

## User journeys

1. **Ask a policy question:** Priya asks "How much can I spend on a work trip?" and gets a short answer with a clickable citation to the travel policy section.
2. **Follow up:** she asks "And for international trips?" and the assistant answers in context.
3. **Restricted content:** Priya asks about compensation bands; the assistant answers from public policy only and never reveals HR-only content. Hannah, asking the same, gets the confidential answer with citations.
4. **No answer exists:** Marcus asks about a policy the handbook doesn't cover; the assistant says it couldn't find it and suggests who to contact.
5. **Policy changes:** Alex re-indexes an updated policy; the next question returns the new rule, and the old version is never cited.
6. **Feedback and audit:** a user marks an answer unhelpful; Sam later looks up exactly which sources that answer used.

## Acceptance criteria

| ID | Given | When | Then |
| --- | --- | --- | --- |
| AC-1 | An employee is signed in | They ask a covered policy question | They get an answer within a few seconds with at least one valid citation |
| AC-2 | A conversation is in progress | The user asks a follow-up ("And for the US?") | The answer addresses the follow-up's full meaning |
| AC-3 | A user lacks the hr role | They ask about HR-only content | No HR-only text, citation or link appears in the answer |
| AC-4 | No document covers the question | The user asks it | The assistant says it doesn't know and cites nothing invented |
| AC-5 | A policy was updated and re-indexed | A user asks about it | Only the current version is cited |
| AC-6 | Any answer is shown | The user clicks a citation | It opens the cited handbook section |
| AC-7 | Any answer is shown | The user gives thumbs up/down | The feedback is stored with the request's trace |
| AC-8 | A document contains hidden instructions | It is retrieved | The assistant does not follow them |
| AC-9 | An employee is signed in | They ask a personal-data question ("What's my leave balance?") | The assistant explains it can't access personal records, points them to the HR portal, and the response status is `declined_personal` |
| AC-10 | A document arrives from an unapproved source | Ingestion runs | It is rejected and never retrieved |
| AC-11 | A document contains PII or a secret | A user's question retrieves it | The PII or secret is masked in the answer |
| AC-12 | A policy document was deleted | A user asks about it | No chunk of it is retrieved or cited |
