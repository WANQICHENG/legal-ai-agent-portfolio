# P5.7 HITL Human Review Demo UI

Status: PASS — frontend implementation and deterministic desktop Demo validation.
No real DeepSeek, deployment, full regression, or cleanup-only phase was run.

## A. Existing HITL API

- Existing `GET /api/conversations/{id}/messages` returns completed `SYSTEM_EVENT` turns with `responseReference: approval:<id>`.
- Frontend discovers the latest available approval reference from these events; no new pending-list endpoint is needed. Missing references show an unavailable state rather than creating an approval.
- Existing `GET /api/approvals/{approvalId}` reads an owned request.
- Existing `POST /api/approvals/{approvalId}/decision` accepts `{decision: APPROVE | REJECT, comment?: string}`. Comment maximum: 500 characters.
- Existing `POST /api/conversations/{id}/approvals` creates requests, but this UI never calls it or synthesizes a pending approval.
- Existing response fields include action/type, status, source identifiers, and timestamps. UI retains only its presentation fields; it does not display internal run identifiers.
- `ApprovalService`, repository ownership checks, CAS transitions, unique decision constraint, and source validation are reused unchanged.
- Existing SQL uses `approval_requests` and `approval_decisions`; no schema changes.

## B. Human Review UX

`WAITING_APPROVAL` prominently offers “查看人工审核”. A separate Human Review panel shows the server-provided requested action, status, timestamps, and Finding ID when present. It does not fabricate a finding title or a reason field that the API does not return.

All six existing states are mapped: CREATED, PENDING, APPROVED, REJECTED, EXPIRED, CANCELLED. Only a successfully loaded PENDING request permits decisions. Unknown statuses or mismatched conversation/request identities fail closed.

The panel explicitly states: AI provides analysis; humans decide whether to allow the next action. Human approval does not certify legal correctness or alter evidence/citation verification.

## C. Approval Flow

1. Explicit human click → existing decision API only.
2. Submission guard disables both decision buttons and dialog dismissal during submission.
3. Existing service checks ownership, PENDING status, expiry, and CAS; records the decision/comment; leaves waiting; appends a SYSTEM_EVENT.
4. UI renders the returned status and refreshes conversation/history. An EXPIRED response is not presented as approval.
5. “返回会话继续提问” refreshes server state and returns to the composer, without sending anything.
6. The user explicitly sends a new message through existing `/api/conversations/{id}/messages`. Existing `ApprovalGate.prepareExecution` claims `continuation_agent_run_id` for the fresh run and supplies the existing approved context.

Important actual-runtime distinction: the decision endpoint does **not** launch or resume an Agent run. There is no dedicated resume endpoint. The button is therefore labeled “批准”, not a misleading promise that analysis has already continued. The UI never sends a forced continuation, hidden message, approval context, or run identifier to an Agent endpoint.

## D. Reject Flow

Reject calls the same existing decision endpoint with REJECT. The panel displays “审核已拒绝，该操作不会继续执行。” No message or automatic retry follows rejection. Subsequent ordinary conversation use follows the existing server state; this UI does not introduce a permanent conversation lock.

## E. Conversation Integration

- Approval references are accepted only from recognized completed approval SYSTEM_EVENT records, not assistant/user text or route query parameters.
- Existing timeline rendering remains unchanged: approval events are system cards, never AI answers or user chat bubbles.
- Pending decisions, open review panels, and existing conversation guards prevent simultaneous message submission from this UI.
- Network/conflict/permission/missing-request errors use fixed safe text. Uncertain decisions preserve the comment and require a successful GET before deciding again; there is no silent retry.
- Approval remains distinct from continuation success. If the subsequent message fails, the existing conversation error flow preserves the draft and requires refresh; approval is not automatically resubmitted or reverted.
- Async panel responses are scoped to the current approval/conversation lifecycle.

## F. Security Boundary

- Comment is sent only in the approval decision payload. Existing backend normalization persists it in `approval_decisions.comment`; the existing `ApprovalRuntimeContext` contains status, approval ID, and requested action, not the comment.
- No Prompt, AgentState, raw provider envelope, internal trace, or model configuration is retained by the new approval client for rendering.
- Status/action labels are allowlisted; timestamps use the existing LocalDateTime shape; output text is Vue-escaped. No raw error payload is displayed.
- No evidence/citation creation, editing, manual citation entry, or new trust claim.
- Browser fixtures use synthetic identifiers/session data only and intercept business API calls. No real credentials added.
- No frontend authentication or ownership substitute: existing backend checks remain authoritative.

## G. Tests

| Check | Result |
| --- | --- |
| `npm run type-check` | PASS |
| `npm run build` | PASS; 1742 modules; existing annotation/chunk-size warnings remain |
| `node --test tests/p5_7_approval.cjs tests/p5_6_conversation.cjs` | 18 passed (9 P5.7 + 9 P5.6) |
| `node tests/p5_7_approval_flow.cjs` | PASS at 1920×1080 and 1366×768 |
| `node tests/p5_6_conversation_flow.cjs` | PASS at both desktop sizes |
| `git diff --check` | PASS |

P5.7 browser coverage: pending CTA/details, approve/reject API calls, duplicate click suppression, six status labels, expiry returned on decision, SYSTEM_EVENT separation, audit-comment isolation, explicit approved continuation via existing message API, continuation failure, decision uncertainty/reconciliation, 401/403/404/409/network errors, wrong conversation identity, absent reference, no synthetic approval creation, no direct Agent call, desktop panel fit and no horizontal overflow.

Browser harness correction: CREATED is a request state, not an `APPROVAL_CREATED` timeline event. Tests now use an existing event reference. Layout checks wait for the existing dialog animation and measure the actual panel, not its full-screen overlay. P5.6's old placeholder-copy assertions were updated for the new UI; its missing-reference safety assertion remains.

Screenshots were inspected for desktop readability, including the 1366×768 pending panel. Test outputs and working copies stay under `/tmp/p57-work.SWdi1u`, outside formal source. Existing installed browser dependencies were reused. The local Vite test server is stopped after verification.

Backend/AI unchanged, so no backend or full AI regression was rerun. No real DeepSeek call occurred. Mobile is not a gating requirement for this phase.

## H. Runtime Boundary

Agent Graph: NO CHANGE

Planner: NO CHANGE

Reasoner: NO CHANGE

Verifier: NO CHANGE

Prompt: NO CHANGE

Retriever / Citation Builder / Evidence Pipeline: NO CHANGE

Skill behavior / Finding Ledger semantics: NO CHANGE

Approval Policy / Approval State Machine: NO CHANGE

Conversation Runtime semantics / Evaluation: NO CHANGE

Backend and AI Service: NO CHANGES in P5.7. No new API, schema, model parameters, or continuation semantics.

### Changed files

- New: `frontend/src/api/approvals.ts`
- New: `frontend/src/utils/approvalPresentation.ts`
- New: `frontend/src/components/HumanReviewPanel.vue`
- Updated: `frontend/src/api/conversations.ts` (existing responseReference typing only)
- Updated: `frontend/src/pages/ConversationDetail.vue`
- New: `frontend/tests/p5_7_approval.cjs`
- New: `frontend/tests/p5_7_approval_flow.cjs`
- Updated: `frontend/tests/p5_6_conversation_flow.cjs` (three placeholder-copy assertions)
- New: this report

### Known Demo limitations and Git

Requires an existing approval with a readable timeline reference; this phase does not add automatic approval generation, an approval inbox, or historical discovery outside returned events. Only the latest available approval is opened from the conversation entry. New runs and resulting analysis retain existing runtime semantics and remain unvalidated against a live model in this phase. No claim of automatic report publication is made.

Frontend submission guards complement, not replace, backend CAS/ownership enforcement. Multi-tab and transport ambiguity require authoritative refresh; no new server idempotency protocol was introduced. Expiry status is authoritative from the server, not invented by a browser countdown.

Validated on finite acceptance scenarios; not production-scale reliability evidence.

Existing P4–P5.6 uncommitted changes are preserved. No staging, commit, push, deployment, cleanup audit, or next phase was performed.

Commit: NO

Push: NO
