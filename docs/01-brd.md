# 1. BRD — Business Requirements

**Project:** Enterprise RAG Assistant
**Status:** In review · **Last updated:** 2026-12-04

Employees need accurate, cited answers to handbook questions in seconds, without ever seeing content they are not authorized to see, at a fixed low running cost. The BRD contains no technology choices: those belong in the HLD and ADRs.

## Problem statement

Employees rely on a handbook of thousands of pages for policies on leave, expenses, travel, security and engineering practices.

- Finding an answer takes too long, so people ask HR or IT directly, creating repetitive tickets.
- Employees sometimes act on outdated or misremembered policies.
- Some sections (HR, finance) are sensitive and must only be visible to authorized staff.

## Stakeholders

| Stakeholder | Interest |
| --- | --- |
| Sponsor: Head of People Operations | Fewer repetitive HR questions, consistent answers |
| End users: all employees | Fast, trustworthy answers |
| Content owners: HR, Finance, IT, Security | Their policies represented correctly and kept current |
| Security and Compliance | No leaks of restricted content; auditability |
| Platform / IT operations | Reliable and affordable to run |

## Objectives

1. Employees get accurate, cited answers to policy questions in seconds.
2. Fewer repetitive questions reach HR and IT.
3. Restricted content is never exposed to unauthorized employees.
4. Policy changes are reflected quickly after publication.
5. Running costs stay within a fixed budget.

## Scope

| In scope | Out of scope (for now) |
| --- | --- |
| Questions about handbook content: HR, Finance, Engineering, Security sections | Taking actions (booking leave, filing expenses) |
| Role-based access to restricted sections | Personal data questions ("What's my leave balance?") |
| Answers with citations to the source section | Languages other than English |
| A web chat interface and an API | Other company systems (email, CRM, ticketing) |

## Success metrics

Targets are assumptions, refined in the NFR.

| Metric | Target | How it is measured |
| --- | --- | --- |
| Answer accuracy | ≥ 85% | Golden set, judged answers |
| Permission leaks | 0 | Security test suite |
| Answers with valid citations | 100% | Citation label checks |
| Correct "I don't know" on unanswerable questions | ≥ 90% | No-answer cases in the golden set |
| Policy changes reflected | Within 24 hours | Time from update to first correct answer |
| Running cost | Within monthly budget | Cost per query × query volume, tracked per request; budget alerts |
| Typical answer time | A few seconds | Latency percentiles |

## ROI (illustrative)

Assuming 1,000 employees each look up a policy twice a week and save 5 minutes per lookup: 1,000 × 2 × 5 = 10,000 minutes, about 167 hours saved per week, plus fewer HR and IT tickets. Costs are AI usage fees plus hosting, held within a fixed monthly budget, so even modest savings justify the running cost.

## Constraints and assumptions

- Budget: about $5 of AI API credit and about $100 of time-limited cloud credit.
- The company, users and roles are simulated; content comes from a public handbook (check its license before redistributing).
- English only; one-person team.

## Risks

| Risk | Why it matters | Addressed in |
| --- | --- | --- |
| Wrong answers about policy | Employees act on bad information | NFR, Testing |
| Restricted content leaks | Compliance breach | Threat model |
| Outdated answers | Policies change | FRD, Deployment |
| Low adoption | No value delivered | PRD |
| Budget overrun | Credits run out | NFR |
