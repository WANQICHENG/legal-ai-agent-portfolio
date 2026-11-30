# P5.6 Multi-turn Legal Assistant Demo UX

Status: **PASS — functional API wiring and deterministic desktop Demo acceptance.**

Date: 2026-09-03. Branch: `feat/agent-mvp-v1`. HEAD: `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2` (unchanged). Commit: NO. Push: NO.

Real DeepSeek execution, production deployment and mobile 125% zoom are not acceptance gates and were not run.

## A. Demo Flow

`Risk Dashboard → Finding → Ask AI → existing conversation (or explicit create-and-enter) → type question → Send → actual message API → structured assistant reply → second follow-up`

Production frontend code calls real HTTP endpoints; it contains no simulated assistant responses. Browser tests intercept those requests with synthetic fixtures. Passing tests therefore demonstrate wiring and UI behavior, not a real model's answer quality or live service availability.

## B. Conversation UI

- Contract assistant header shows available filename, review type, perspective and conversation state. Missing metadata remains explicitly unavailable.
- USER messages are visually right-aligned; ASSISTANT reports appear on the left; SYSTEM_EVENT messages use separate status cards with allowlisted labels.
- Empty history provides a neutral invitation to ask a question, not an invented assistant message claiming a review was completed.
- The composer remains visible while history scrolls independently. Long reports and citation IDs stay within the desktop layout. A new reply is positioned at its beginning for reading.
- Sending appends a local pending user state and a generic Legal Agent waiting message. There are no simulated reasoning steps, node names or percentages.
- WAITING_APPROVAL disables sending and offers “查看审批”. The dialog explains the existing state and missing approval detail identifier; it cannot approve, reject or continue execution. Full HITL UI is deferred.
- Minimal homepage/Finding-entry wording was updated so the product no longer incorrectly describes all conversations as read-only.

## C. Real API Connection

Existing APIs audited: `POST /api/conversations`, `GET /api/conversations/{id}`, `GET /api/conversations/{id}/messages`, and `POST /api/conversations/{id}/messages`.

Message path remains:

```text
Frontend sendConversationMessage({ message })
→ Backend ConversationController
→ existing ConversationRuntimeService
→ restored owned conversation + verified Finding memory + approval gate
→ POST /agent/conversation/chat
→ existing ConversationRuntimeAdapter / SkillExecutor
→ existing AgentCoreRunner (fresh run ID for each send)
→ persisted user/assistant turns and verified structured report
```

Only trimmed user text is sent, with the existing 8000-character bound. No frontend finding metadata, history, prompt or reconstructed Agent context is appended. The client waits up to 180 seconds for this synchronous endpoint; timeout does not cancel or prove failure of the server run.

Returned turns are checked for conversation identity, role, completion state and basic shape, then merged by server turn ID/sequence. The duplicate raw response envelope is not retained for presentation. Successful submission clears the draft and refreshes persisted history; failed/uncertain submission retains the draft and requires a read-only refresh before another send. There is no automatic retry.

### Minimal creation compatibility adapter

The existing create API requires a pinned Skill version, but task report metadata and public review-options intentionally omit it. Rather than hard-code a browser version, this phase adds:

- Backend `POST /api/tasks/{taskId}/conversations`: no client configuration body. Checks current-user ownership and successful task status, reads stored review configuration, obtains the current server version, then invokes the **existing ConversationService.create**.
- Internal authenticated AI `GET /agent/conversation/configuration`: returns only current Skill version and existing professional skill/mode identifiers. It reads existing product metadata; no executor/model call occurs. Public review-options remain unchanged and still hide versions.

The adapter rejects generic review, custom review/topics that cannot be recovered from stored counts, missing/malformed metadata and unavailable version information. It never silently substitutes a review type, focus scope or topic. Creation is an explicit user action, does not run the Agent and does not copy task findings into a new ledger.

## D. Finding Context

Navigation carries the original report ordinal and task identity, not hidden content. The conversation page reads the owned original task report to display the clause title, severity and category. A mismatched task query cannot select a displayed finding. The ordinal is explicitly labeled as a reading position, **not** a persistent Finding ID.

This display context never enters the message request. Actual Agent facts continue to come from the server's Conversation/Finding Runtime. “查看原风险依据” links back to the task; existing report trust components render only available data and do not infer Verified/PASS.

## E. Suggested Follow-ups

The composer provides exactly these four fixed shortcuts:

1. 为什么这是风险？
2. 合同原文在哪里？
3. 中国法律依据是什么？
4. 帮我修改这个条款

They only fill the input. Existing navigation reading topics remain available through an explicit “填入问题” action. Only clicking Send triggers analysis. Asking for a revision does not add automatic document-editing capability.

## F. Error Handling

Friendly fixed messages cover unavailable network/service, 401, 403, missing conversation/document, 409 state/configuration conflicts, rate limits and runtime failure. Backend/provider error bodies and stack traces are not displayed.

Drafts survive uncertain sends; the UI does not blindly repeat a POST. RUNNING history turns and non-ACTIVE/WAITING_APPROVAL conversations block further sends. Permission denial clears old displayed conversation data. Generation/identity checks prevent late send or metadata responses from populating a different conversation after navigation.

## G. Security

- Structured completed assistant reports are parsed using the existing report allowlist. Unknown/malformed assistant payloads show a neutral fallback, never raw model/provider text.
- USER text is escaped; system events are not rendered as assistant answers or arbitrary event payloads.
- Existing Evidence/Citation presentation and validation logic were not modified. URL secrets and hidden-response sentinels remain absent in tests.
- The new bootstrap reads owned server-side task data. Client risk labels do not establish ownership or Agent facts.
- No real environment credentials were read/copied; scoped credential-pattern scanning found no private-key/JWT/long API-key matches in new production paths.
- Temporary `/tmp/p56-*` work files remain outside formal source. No cleanup-only audit or deployment work was performed.

## H. Tests

| Check | Result |
| --- | --- |
| Frontend `npm run type-check` | PASS |
| Frontend `npm run build` | PASS; 1737 modules |
| P5.6 deterministic frontend API/presentation tests | 9 passed |
| Related P5.3/P5.4/P5.5 component regression | 20 passed; 29 total with P5.6 |
| P5.6 browser flow: 1920×1080 / 1366×768 | Both PASS |
| Existing P5.5 desktop flow | Both PASS |
| Backend targeted creation + existing conversation tests | 17 passed |
| AI targeted metadata + existing conversation/product integration | 15 passed |
| `git diff --check` | PASS |

Browser tests verify explicit creation, finding context, empty-input blocking, fill-only shortcuts, two consecutive messages, pending/duplicate-send protection, separate system events, structured response trust, preserved failed draft/read-only reconciliation, approval gating, late-response isolation, network/401/403/404 errors, long IDs, scrollable history and composer visibility. All browser service calls are mocked; real model calls: **0**. Desktop screenshots were inspected.

Commands from their respective service directories:

```bash
# frontend
npm run type-check
npm run build
node --test tests/p5_6_conversation.cjs tests/p5_4_trust_components.cjs tests/p5_5_demo_components.cjs tests/p5_3_risk_presentation.cjs
# backend
mvn -q -Dtest=TaskConversationStartControllerTest,ConversationControllerTest,ConversationRuntimeServiceTest,ConversationRuntimeAdapterTest,ConversationServiceImplTest test
# ai-service
PYTHONDONTWRITEBYTECODE=1 venv/bin/pytest -q -s -p no:cacheprovider tests/conversation/test_conversation_configuration.py tests/conversation/test_conversation_runtime.py tests/legal_skills/test_p3_product_integration.py
```

Browser runner: `node frontend/tests/p5_6_conversation_flow.cjs` from repository root, with external Playwright 1.58.2/Chromium and the frontend running. `P56_BASE_URL` defaults to localhost:5173; optional `P56_SCREENSHOTS` selects a temporary output directory. Existing bundle warnings remain non-blocking. AI pytest initially hit an environment output-capture error; rerunning the same selected tests with `-s` passed.

## I. Runtime Boundary

Agent Graph: **NO CHANGE**. Planner: **NO CHANGE**. Reasoner: **NO CHANGE**. Verifier: **NO CHANGE**. Prompt: **NO CHANGE**.

Retriever, Citation Builder, Evidence Pipeline, Skill Registry/Resolver/behavior, Review Mode semantics, Finding Ledger semantics, HITL semantics, Evaluation and Gold: **NO CHANGE**.

Backend changes are limited to one task-to-existing-create controller and its tests. AI changes are limited to the authenticated metadata GET and its tests; the existing `/agent/conversation/chat` function was compared against the phase-start copy and is unchanged. No second Chat Runtime was introduced.

Known Demo limitations: live backend/database/AI availability is still required for real use and was not validated here; replies remain the current runtime's structured contract reports rather than a newly designed free-text chat schema; new conversations start with their own ledger and do not inherit original task findings; users should name the clause in their question. Bootstrap uses the current server Skill version, not a historical version absent from old task reports. Missing/custom/generic task configurations cannot use this convenience create path. Approval detail/decisions and the previous mobile zoom issue remain deferred. No cross-tab/server idempotency protocol was added.

All pre-existing uncommitted work is retained. No staging, commit or push. Stop after P5.6; P5.7/P5.8 were not started.

Validated on finite acceptance scenarios; not production-scale reliability evidence.
