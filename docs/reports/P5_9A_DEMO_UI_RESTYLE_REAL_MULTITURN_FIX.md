# P5.9A Demo UI Restyle + Real Multi-turn Fix

## Decision

STATUS: PASS — local, finite Demo acceptance only.

Validated on finite acceptance scenarios; not production-scale reliability evidence.

Date: 2026-09-03. Branch: `feat/agent-mvp-v1`.
HEAD remains `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2`.
Commit: NO. Push: NO. No deployment or new branch.

## A. Root Cause and Database

The running Backend connected to local MySQL `legal_ai`. Initially only
`users`, `documents`, and `analysis_tasks` existed. Thus existing Conversation
repository operations could not access `conversations`.

Applied the existing, unmodified SQL files in dependency order:

1. `backend/src/main/resources/db/conversation_schema.sql`
2. `backend/src/main/resources/db/finding_ledger_schema.sql`
3. `backend/src/main/resources/db/approval_schema.sql`

Verified actual tables: `conversations`, `conversation_turns`, `finding_ledger`,
`approval_requests`, `approval_decisions`, plus the original three tables.
The existing foreign keys and indexes were applied; no business schema edits,
new migration framework, DROP, DELETE, or data reset was used.

Before and immediately after migration: 22 users, 40 documents, 40 tasks.
After real testing: 22 users, 42 documents, 42 tasks. The two additional
documents/tasks are this phase's synthetic Demo uploads, retained as evidence.
Existing data was not removed.

## B. Actual 502 Diagnosis and Minimal Fix

The first real browser upload created task `48`, which failed during analysis.
A diagnostic reproduction used that same synthetic document, real provider,
existing `/agent/skill/chat` handler, existing executor, and the running AI
process's environment. It did not substitute a model response.

Diagnostic run: `ac6711a3-08b6-4f31-90d4-a9b6e3b5632a`.

| Observation | Actual result |
| --- | --- |
| Agent Graph | Started |
| Planner | Success, finish reason `stop` |
| Legal Reasoner | Success, finish reason `stop`, 902 output tokens |
| Failed node | Verifier |
| Root exception | `LLMEmptyResponseError` |
| Safe category | `llm_empty_response` |
| Empty subtype | `CONTENT_EMPTY_STRING` |
| Finish reason | `length` |
| Output / configured budget | 4096 / 4096 tokens |
| Content length | 0 |
| Provider thinking output present | Yes; only presence/length metadata inspected |
| HTTP mapping | 502 |

This establishes a reproduced provider-output budget failure, not a schema
validation error, authentication failure, or transport timeout for this run.
It does not establish that every historical 502 had the same cause.

Minimal production-source fix: Verifier passes `thinking_mode="disabled"`
when the existing client accepts that keyword, following the existing
Reasoner's provider-output setting. Legacy clients without the keyword retain
their existing call contract. No automatic retry or fake fallback was added.

Verifier prompts, JSON decision schema, evidence gate, legal-citation gate,
semantic-decision enforcement, finalization and thresholds are unchanged.
Model name, max token budget and timeout values are unchanged. The provider
thinking parameter is deliberately changed for Verifier; this is not claimed
to be a zero-change model invocation.

Restarted only the local AI service to load the tested fix, preserving its
environment. Safe trace logging was observed without recording prompts,
contract content, provider response bodies, or reasoning text in this report.

## C. Real Multi-turn Acceptance

Real browser path, without intercepted or fixture responses:

Homepage → login → upload synthetic SaaS TXT contract → comprehensive review
→ risk report → risk detail → create conversation → first question/reply
→ second question/reply → reload persisted history.

| Item | Receipt |
| --- | --- |
| Task | `49`, SUCCESS |
| Scene / mode (confirmed in DB) | `saas_contract_review` / `comprehensive` |
| Initial report Graph | `e072f9b8-e7c7-45f4-a02c-d451062c8d62`, SUCCESS |
| Conversation | `df1a73d8-2a61-4169-93b2-8e8f7dfbdee9`, ACTIVE |
| First reply | HTTP 200, COMPLETED |
| First reply Graph | `697c77bc-2e27-4d3c-b677-f1b1a9ba605a`, SUCCESS |
| Second reply | HTTP 200, COMPLETED |
| Second reply Graph | `8c7e51d1-3833-45d3-a6ae-ca7aae4a1ba2`, SUCCESS |
| Persisted turns | USER / ASSISTANT / USER / ASSISTANT; sequences 1–4; all COMPLETED |
| Finding repository | 7 records for the accepted conversation |

All observed model calls in these three successful Graph runs ended with
`finish_reason=stop`. No empty response or truncation was observed in them.
Graph durations were approximately 34.6 s, 24.4 s and 33.5 s respectively.

A separate read-only browser check reloaded the actual persisted conversation
and asserted two rendered USER cards and two rendered ASSISTANT cards.
Both desktop sizes showed a visible composer with no horizontal overflow.
This check issued zero new analysis calls.

Earlier browser harness download/navigation/matcher problems were corrected
and are not counted as successful runtime evidence. The failed task and the
diagnostic reproduction remain part of the acceptance history.

## D. UI Restyle and Chinese Localization

Preserved Vue, Element Plus, existing router, APIs and component architecture.
No second site, Skill registry, or conversation system was introduced.
Applied light blue/purple glow backgrounds, rounded surfaces, quieter borders,
consistent buttons and clearer heading hierarchy.

- Homepage: Chinese brand, headline, CTAs, three contract types and workflow.
- Login/upload: Chinese product copy and existing contract/mode selection.
- Workbench: existing contract, scene, mode, report rating and item count in
  the header; PDF/report layout preserved; legacy single-question tab subdued.
- Risk dashboard/details: category labels mapped for display only; original
  category keys, severity, report ordering and filter membership retained.
- Conversation: Chinese assistant/loading/error labels; roles remain distinct;
  existing history scrolling, fill-only suggestions, draft retention and
  duplicate protection retained.
- Human review: Chinese state labels and existing audit-only decisions.
- Element Plus Chinese locale enabled, including built-in dialog controls.

Unknown categories get a neutral Chinese fallback, not a guessed category.
`revision_advice` remains unavailable metadata; no automatic rewriting ability
was added. Source content, filenames and identifiers are not translated or
invented. User-authored content can naturally contain non-Chinese text.

## E. Evidence / Citation and Security Boundary

Missing per-item verification still displays `未提供`. Citation/source
existence, source effectiveness, hashes and PDF location do not imply verified
evidence, citation validation or human approval.

Unverified quotations remain hidden and their highlighter action remains
disabled. Only existing report metadata is displayed. URL presentation still
allows only a public hostname, excluding credentials, paths, queries and
fragments. No trust status is manufactured by the UI.

Approval comments still use the existing decision API, not chat messages or
prompts. SYSTEM_EVENT cards are not assistant answers. Unknown backend errors
remain mapped to user-facing text rather than internal traces.

Change-scoped secret-pattern and sensitive-file-path scans found no candidates.
No `.env`, credential, private-key or real token file was added or modified.
The supplied test login was used only for local authentication and was not
stored in source, tests or this report. The reusable real harness obtains
credentials through process environment variables and does not print them.

## F. Tests

| Check | Result |
| --- | --- |
| Backend Conversation/Approval targeted | 37 tests, 13 suites; 0 failures/errors/skips |
| AI Conversation/Agent targeted | 194 passed, 40 subtests passed |
| Full AI `venv/bin/pytest -q -s` | 603 passed, 47 subtests passed |
| Frontend type-check | PASS |
| Frontend build | PASS; 1743 modules |
| Relevant frontend unit tests | 41 passed |
| P5.8 showcase browser regression | PASS at 1920×1080 and 1366×768; fixtures only |
| P5.6 conversation browser regression | PASS at both desktop sizes; fixtures only |
| P5.7 approval browser regression | PASS at both desktop sizes; fixtures only |
| Real upload + two replies + persisted history | PASS, receipts in section C |
| Real history DOM/layout read-only check | PASS at both desktop sizes |
| `git diff --check` / cached equivalent | PASS |

New Verifier tests check explicit provider mode, identical prompt and decision
for equivalent responses, legacy-client compatibility, deterministic rejection
without a provider call, and continued fail-closed handling of empty output.
New UI tests check Chinese category labels, immutable internal category keys,
neutral unknowns and removal of obsolete English product labels.

Real harness: `frontend/tests/p5_9a_real_flow.cjs`. It requires a running local
stack, an externally installed Playwright/browser, and process-only
`DEMO_USERNAME` / `DEMO_PASSWORD`. Running it creates a new synthetic task and
performs real model calls; it is not part of automatic fixture regression.

Build warnings remain for existing large bundles and third-party pure-comment
annotations. They did not fail compilation. No dependency lockfile changes.

## G. Runtime Boundary

Agent Graph, Planner, Reasoner, prompts, Retriever, Citation Builder, Evidence
Pipeline, Skill selection/core, Conversation, Finding and HITL logic: unchanged
by this phase. Evaluation, Gold data, taxonomy and scoring: unchanged.

Verifier: one provider-call output-mode change, documented in section B.
Verifier legal decision logic: unchanged. Database: existing SQL applied only.
Backend source/API: unchanged. No additional Agent capability was introduced.

## H. Git and Artifacts

The original 167 staged files were preserved. SHA-256 of
`git diff --cached --raw` before and after:
`f4f0d43ef1211a7498da64ac0b12b47475a38df5f314270caa0f54831e328280`.

This phase adds 32 unstaged modifications and four new untracked files:

- `ai-service/tests/agent_core/test_verifier_output_budget.py`
- `frontend/tests/p5_9a_localization.cjs`
- `frontend/tests/p5_9a_real_flow.cjs`
- this report

Modified files are the single Verifier call site, frontend pages/components,
presentation helpers/style/locale/title, and seven existing UI test files with
equivalent Chinese assertions. No files were staged, unstaged, reset or restored.

Generated evaluation bytecode was moved out of the repository into the
task-specific `/tmp/p59a-work.vV46oA/evaluation-pycache` directory (recoverable).
Browser packages, patch transport copies, diagnostic harness and screenshots
remain under `/tmp/p59a-work.vV46oA`, outside Git. No real login state was saved.

## I. Known Limitations

- This proves one successful local SaaS comprehensive review with two real
  follow-ups, not broad legal quality, indefinite memory, concurrency or
  production reliability. The existing bounded memory architecture was not
  expanded or independently benchmarked here.
- The real uploaded file was synthetic TXT. PDF layout/locator protections
  were covered by existing fixture browser tests, not a second real PDF run.
- Human-review state transitions were regression-tested with fixtures and
  existing Backend tests; no new real approval scenario or model continuation
  was initiated.
- Mobile and 125% zoom are non-gating for this phase, not a new comprehensive
  acceptance claim. Desktop screenshots/overflow and real chat visibility were
  checked at the two requested sizes.
- Provider output remains nondeterministic. Planner's existing settings and
  all existing timeouts remain unchanged; finite successful calls do not
  guarantee future absence of timeouts or output-length failures.
- This remains a local environment. The existing startup approach and ignored
  local configuration are required after a service restart; no deployment was
  performed and no secrets were moved into version control.

Commit: NO. Push: NO.
