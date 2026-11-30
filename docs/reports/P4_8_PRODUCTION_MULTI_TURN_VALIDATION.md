# P4_8_PRODUCTION_MULTI_TURN_VALIDATION

Status: **BLOCKED**

Validation date: 2026-09-02 (Asia/Shanghai)

Branch: `feat/agent-mvp-v1`

Baseline HEAD: `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2`

This phase was validation-only. No Agent, Conversation, Finding, Approval,
Skill, prompt, model, evaluator, Gold, threshold, or taxonomy implementation
was changed. No commit or push was performed.

## A. Environment

| Check | Result | Evidence |
| --- | --- | --- |
| Backend service | BLOCKED | No listener on port 8080; health request timed out. |
| AI Service | BLOCKED | No listener on port 8000; health request timed out. |
| Frontend type-check | PASS | `npm run type-check` completed successfully. |
| Frontend build | PASS | `npm run build` completed successfully; only Vite chunk-size/advisory warnings. |
| Database service | BLOCKED | No running MySQL process was found. A read-only schema query was rejected because no database password was configured. |
| Container environment | BLOCKED | `deploy/docker-compose.yml` has no services and Docker is unavailable in this WSL environment. |
| Backend configuration | BLOCKED | `DB_PASSWORD` and `JWT_SECRET` are unset. |
| AI model configuration | PRESENT, NOT USED | The local ignored AI environment file has a non-empty DeepSeek key/model/base URL. Values were not printed. No model request was made because the upstream environment was not runnable. |

The repository contains SQL definitions for the real table names
`conversations`, `conversation_turns`, `finding_ledger`, `approval_requests`,
and `approval_decisions`. Their existence in a live database could not be
confirmed. There is no Flyway/Liquibase or Spring SQL-init wiring for the three
P4 schema files.

## B. Validation Scenarios

| Scenario | Result | Reason |
| --- | --- | --- |
| User login | BLOCKED | Backend and database were not runnable. |
| User A creates Conversation | BLOCKED | No live Backend/DB chain. |
| User B accesses User A Conversation | BLOCKED | Ownership has deterministic controller/service coverage, but no production request could be executed. |
| Turn 1 contract review | BLOCKED | No live Frontend -> Backend -> AI Service -> Agent Graph chain. |
| Turn 2 continuation | BLOCKED | No persisted Turn 1 state was available. |
| Finding Memory inspection | BLOCKED | No live database state was available. |
| High-risk Approval pending gate | BLOCKED | No live Finding or Approval row was available. |
| Approval continuation | BLOCKED | No live Approval decision or continuation AgentRun was available. |
| Reject | BLOCKED | No live Approval request was available. |
| Replay safety | BLOCKED | No live Approval decision was available. |
| Audit timeline | BLOCKED | No live Conversation timeline was available. |
| Cross-Conversation evidence/citation isolation | BLOCKED | No live multi-turn outputs were produced. |

Static wiring also shows two acceptance gaps that cannot be repaired in this
validation-only phase:

- the Frontend has no Conversation or Approval API/UI integration, so the
  requested full user path cannot begin at the Frontend;
- Approval transitions are persisted as `SYSTEM_EVENT` turns with safe event
  codes (`APPROVAL_REQUESTED`, `APPROVAL_APPROVED`, or
  `APPROVAL_REJECTED`). There is no separate `APPROVAL_EVENT` role required by
  the P4.8 timeline checklist.

## C. Multi-turn Result

**Production result: BLOCKED.** Agent Graph start, Verified Report generation,
new AgentRun creation, and Turn 2 memory restoration were not observed in a
real runtime.

Deterministic evidence remains green: the P4.6/P4.7 evaluation tests passed,
and the six-case sample-only multi-turn baseline reported finding retention
`1.0`, consistency `1.0`, memory hallucination `0.0`, cross-conversation
isolation `1.0`, and replay consistency `1.0`. These results are not production
runtime evidence.

## D. Finding Memory Result

**Production result: BLOCKED.** The live `finding_ledger` table could not be
queried and no Turn 1 Finding was created.

Static schema and deterministic tests confirm the intended bounded fields:
risk category, severity, evidence identifiers, legal citation identifiers,
status, and verification status. The Finding Memory DTO rejects Prompt, model
output, token, API key, JWT, and document/user identity payload fields. This is
implementation/test evidence only.

## E. HITL Result

**Production result: BLOCKED.** PENDING blocking, APPROVE continuation, REJECT,
and repeated-decision behavior were not exercised against a real database and
service chain.

The deterministic multi-turn fixture reported approval transition accuracy
`1.0`, approval decision persistence `1.0`, unauthorized continue rate `0.0`,
expired Approval handling `1.0`, and replay safety `1.0`. Backend unit tests
also cover compare-and-set transitions and one-time continuation binding. These
do not satisfy the production validation requirement.

## F. Security Audit

| Check | Result |
| --- | --- |
| Secret-pattern scan of repository content | PASS; no key/private-key/bearer-token patterns found. |
| Tracked environment files | PASS; only `ai-service/.env.example` is tracked. |
| Real `.env` handling | PASS for Git visibility; `ai-service/.env` is ignored and values were not printed. |
| Prompt/chain-of-thought/raw model output in live Conversation DB | BLOCKED; database unavailable. |
| Prompt/chain-of-thought/raw model output in live Finding DB | BLOCKED; database unavailable. |
| Prompt/chain-of-thought/raw model output in live Approval DB | BLOCKED; database unavailable. |
| Static P4 schema review | PASS; no columns dedicated to system Prompt, chain-of-thought, hidden reasoning, API key, JWT, or cookie. |

Conversation turns intentionally persist user and final assistant messages.
The persisted assistant value is the validated final `AiSkillChatResponse`, not
the raw LLM transport response. Because no database instance was available,
actual stored rows could not be independently inspected.

## G. Metrics

### Production metrics

| Metric | Result |
| --- | --- |
| Conversation success rate | N/A — no production Conversation started |
| Finding retention | N/A — no production Finding persisted |
| Memory isolation | N/A — no production multi-Conversation run |
| Approval transition accuracy | N/A — no production Approval transition |
| Unauthorized continue rate | N/A — no production gate attempt |
| Replay safety | N/A — no production repeated decision |
| Citation continuity | N/A — no production multi-turn report |
| Evidence validity | N/A — no production Verified Report |

### Offline deterministic metrics

| Metric | Result |
| --- | --- |
| Finding retention accuracy | 1.0 |
| Finding consistency score | 1.0 |
| Memory hallucination rate | 0.0 |
| Cross-Conversation isolation | 1.0 |
| Approval transition accuracy | 1.0 |
| Unauthorized continue rate | 0.0 |
| Replay safety | 1.0 |
| Citation continuity | 1.0 |

The offline dataset contains six synthetic, sample-only cases and is not
production-scale or real-model reliability evidence.

## H. Regression

| Suite | Result |
| --- | --- |
| Backend | 93 passed; 0 failures, errors, or skips |
| AI Service | 578 passed; 47 subtests passed |
| P4.6 + P4.7 repository evaluation tests | 10 passed |
| Frontend type-check | PASS |
| Frontend build | PASS |
| Legal offline evaluation | 6/6; core metrics 1.0, unsupported claim rate 0.0 |
| Legal Retrieval offline evaluation | 10/10; recall/law/version/source accuracy 1.0 |
| Legal Agent offline evaluation | 4/4; retrieval/citation/reasoning/consistency acceptance metrics pass |
| Skill offline evaluation | 3/3 |
| Scene Skill offline evaluation | 9/9 |
| Review Mode offline evaluation | 14/14 |
| Multi-turn offline evaluation | 6/6; all configured acceptance metrics pass |

P4.3, P4.4, P4.6, and P4.7 deterministic regression coverage remains green.

## I. Runtime Impact

| Surface | Change in P4.8 |
| --- | --- |
| Agent Graph | NO CHANGE |
| Planner | NO CHANGE |
| Reasoner | NO CHANGE |
| Verifier | NO CHANGE |
| Prompt | NO CHANGE |
| Skill Runtime | NO CHANGE |
| Conversation Runtime | NO CHANGE |
| Finding Runtime | NO CHANGE |
| Approval Runtime | NO CHANGE |
| Evaluation threshold / Gold / taxonomy | NO CHANGE |

## J. Git Audit

- Branch: `feat/agent-mvp-v1`
- Baseline HEAD: `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2`
- P4.1-P4.7 uncommitted implementation changes were preserved.
- P4.8 added only this validation report.
- `git diff --check`: PASS before report creation.
- Generated Python cache directories were removed after regression execution.
- Commit: not performed.
- Push: not performed.

## Decision

P4.8 PRODUCTION MULTI-TURN VALIDATION: **BLOCKED**

The deterministic foundation is green, but the mandatory live environment and
end-to-end production scenarios were not available. Under the P4.8 final
decision rule, Conversation, Finding Memory, HITL, and live database security
checks cannot be marked PASS, so `P4.8 STATUS: COMPLETE` would be unsupported.
