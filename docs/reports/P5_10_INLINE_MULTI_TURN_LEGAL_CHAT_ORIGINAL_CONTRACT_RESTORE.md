# P5.10 Inline Multi-turn Legal Chat + Original Contract Restore

Date: 2026-09-03. Branch: `feat/agent-mvp-v1`.
HEAD: `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2` (unchanged).

## Decision

P5.10 STATUS: **BLOCKED — final local service reload and real three-turn model acceptance await authorization.**

Implementation and deterministic regression are complete. Real authenticated, local read-only browser checks passed. These do not establish real multi-turn model quality; no real follow-up model answer was obtained in this phase. Do not interpret the synthetic browser answers as real model evidence.

## Original Contract Restore

- Restored the existing EvidenceCitationPanel action using `document_id`, `page`, `chunk_index`, `quote` and the existing TaskDetail/PdfPreview handlers. No PDF parser, re-indexing or viewer algorithm change.
- Missing per-evidence verification no longer disables a valid owned-document locator. Unknown/mismatched document, missing/out-of-range page and non-PDF still disable navigation with a reason.
- Verification remains “未提供”; locating or highlighting text is not verification.
- Real local browser: existing successful task #47, Finding index 2, “第16条 责任限制”; original PDF page 5/6 and visible existing quote highlights confirmed. The highlight covers the returned chunk/quote; it is not a newly inferred clause boundary or a legal verification result.

## Inline Chat

- TaskDetail keeps the PDF on the left and `风险报告 | 合同智能问答` on the right.
- Finding follow-up selects the existing report issue by index, switches tabs and loads/creates the task's P4 Conversation without navigating to a standalone page or sending a question automatically.
- Conversation is mounted after first opening and retained across tab changes. The chat tab survives page reload through a query parameter; persisted turns are read from the existing server API.
- Natural-language message component renders only the final answer and a small allowlisted reference list. Legacy report messages remain readable as historical records, not transformed into new chat answers.
- Standalone ConversationDetail remains auxiliary; its new submissions use the same follow-up endpoint.

## Natural Language Answer / Runtime Mapping

`TaskDetail → existing task Conversation → POST /api/conversations/{id}/follow-up → owned context restoration + existing ApprovalGate → POST /agent/conversation/follow-up → bounded answer service → existing Conversation turn persistence`.

- New response fields: `response_type=follow_up_answer`, natural `answer`, `related_finding_id`, discussion metadata, `contract_references`, `legal_citations`, `status=COMPLETED`.
- The browser submits only the current message and optional Finding index. It does not submit trusted risk descriptions, evidence, history, prompts or execution settings.
- New AI service reuses existing scoped DocumentRetriever, legal retriever, citation builder/validator and LLMService. It does not run the comprehensive review graph or create another Conversation store/Agent Core.
- The follow-up-specific prompt is new; existing Planner, Reasoner, Verifier and review prompts are unchanged by P5.10. Follow-up generation requests bounded JSON with a 3,000-token cap and no thinking output; global model configuration and existing review parameters are not changed.
- New answers do not create or upgrade verified Finding Ledger entries.

## Multi-turn Memory / Finding Context

- Backend restores owned successful task/report and verifies task/document linkage before resolving the selected issue.
- Stable discussion reference uses `task:<taskId>:issue:<index>`, an owned report-issue identity, not a fabricated Finding Ledger UUID. After reload the last completed follow-up restores that selection against the owned report again.
- Only completed adjacent USER/ASSISTANT follow-up pairs for the selected discussion are included: at most six messages, at most 2,000 characters each and 8,000 total.
- System events, approval comments, failed/running turns, legacy full reports and other Finding discussions are excluded from model context.
- Model/provider envelopes, chain-of-thought and prompts are not persisted. Only user text and the typed final answer/reference object use existing Conversation persistence.

## Evidence / Citation Grounding

- Retrieval always receives the authenticated user and owned document ID; returned foreign-document evidence is rejected.
- Report locators prioritize matching retrieved chunks but are not substituted for fresh scoped retrieval as facts.
- Model reference IDs must exist in the current retrieved contract/legal sets. Reference metadata is materialized server-side; unknown IDs or missing required references fail closed.
- Legal references use the existing citation builder/validator. No full legal source text is returned in the public answer object; source URLs are omitted from the new public citation projection. The frontend does not render raw provider metadata or source URL query parameters.
- Missing contract evidence produces an explicit insufficiency response without an LLM call. Explicit legal-basis questions with no legal retrieval similarly disclose the limitation.
- Revision examples are labeled as suggested text, not existing contract language, with professional-review qualification.
- The reference checks establish identifier/source integrity, not semantic correctness of every generated sentence; no UI-generated Verified/PASS/Trusted status is added.

## HITL Compatibility

- Existing backend ApprovalGate and AI approval checks remain in the execution path; pending approval prevents turn submission/model work.
- Existing HumanReviewPanel handles approval/rejection. WAITING_APPROVAL disables the composer and offers “查看审核”; no new approval state machine or automatic post-approval model call.
- Send button/in-flight guard and RUNNING-turn check prevent duplicate local submissions. Failure keeps the draft and requires history refresh before retry; no automatic resend.

## Real E2E

Verified without external model calls:

1. Real local login using the user-provided test account, with credentials only in process memory.
2. Open existing successful task #47 and select its responsibility-limitation Finding.
3. Restore original page 5 and visible quote highlighting.
4. Open inline chat while remaining on `/tasks/47`; PDF stays present.
5. Desktop 1920×1080 and laptop 1366×768: no horizontal overflow or browser page errors; input and selection state visible.

Not executed:

| Required question | Result |
| --- | --- |
| 这个责任限制条款有什么问题？ | Awaiting egress authorization |
| 那如果我是甲方应该怎么改？ | Awaiting egress authorization |
| 给我一个可以直接替换的版本。 | Awaiting egress authorization |
| Reload real generated history, then “合同原文在哪里？” | Not proven for real model-generated history |

The environment's automatic safety reviewer rejected the real-send command before execution because the specific contract payload and DeepSeek destination had not been explicitly authorized for egress. No workaround or indirect model send was attempted. Only a read-only mode, which returns before any follow-up request/retrieval/model call, was subsequently executed. The complete opt-in real harness remains available for use after authorization.

## Tests

- Backend complete `mvn -q test`: **120 passed, 0 failures/errors/skips**. Includes Conversation/task integration and 12 new context/runtime/controller/validation tests.
- AI complete `venv/bin/pytest -q -s`: **617 passed, 47 subtests passed**. Includes 14 new follow-up tests for context, natural output contract, scope, reference integrity, missing evidence, strict final fields and approval/auth boundaries.
- Frontend type-check: **PASS**; production build: **PASS** (existing large-bundle/annotation warnings remain).
- Frontend deterministic suites: **46 passed** across P5.3/P5.4/P5.5/P5.6/P5.7/P5.9A/P5.10.
- New deterministic browser flow: **PASS**, with all APIs intercepted: no automatic send, inline selection, natural-answer presentation, send locking, safe errors, failure draft retention, tab retention, reload history and WAITING_APPROVAL.
- P5.4's old assertion that missing verification must disable a valid PDF locator was intentionally updated to the explicit P5.10 requirement; verification-status safeguards remain tested.
- Earlier real harness attempts failed on ambiguous nested DOM selectors before model submission; selectors were narrowed. The final read-only run passed. No failed selector attempt is counted as a model runtime result.

## Files Changed by P5.10

Frontend:

- `src/pages/TaskDetail.vue`, `src/pages/ConversationDetail.vue`
- `src/api/conversations.ts`
- `src/components/ConversationTimeline.vue`, `src/components/EvidenceCitationPanel.vue`
- New `src/components/InlineConversation.vue`, `src/components/FollowUpMessage.vue`, `src/utils/followUpAnswer.ts`
- `tests/p5_4_trust_components.cjs`
- New `tests/p5_10_inline_chat.cjs`, `tests/p5_10_ui_flow.cjs`, `tests/p5_10_real_flow.cjs`

Backend:

- `ConversationController.java`, `ConversationRuntimeService.java`
- New `FollowUpContextBuilder.java`
- New DTOs `FollowUpAnswer.java`, `FollowUpMessageRequest.java`, `FollowUpMessageResponse.java`
- Constructor wiring in `ConversationRuntimeServiceTest.java`
- New `FollowUpContextBuilderTest.java`, `FollowUpControllerTest.java`, `FollowUpRuntimeTest.java`

AI:

- `app/api/conversation_runtime.py`
- New `app/schemas/follow_up.py`, `app/services/follow_up_answer_service.py`
- New `tests/conversation/test_follow_up_answer.py`, `test_follow_up_api.py`, `test_follow_up_legal_grounding.py`

Documentation: this report.

## Local Runtime Reload

An earlier local restart loaded the main P5.10 implementation, and real read-only browser checks succeeded against it. The final reload was rejected by the environment safety reviewer before execution, citing service-disruption and environment-secret handling risks. The currently running services therefore predate the last small defensive changes (null document/report guards and the follow-up public citation URL/perspective projection), although the final source passed regression. No alternate restart method was attempted. Final real E2E requires an authorized reload of the local Backend and AI Service as well as explicit approval to send the selected contract excerpts/questions to DeepSeek.

## Security / Git / Limitations

- Final changed-file scan: 195 files inspected, zero sensitive-filename candidates or private-key/live-key-pattern matches. This is a bounded pattern scan, not a comprehensive security certification. `git diff --check`: PASS.
- No credentials, actual prompts, user contract text, model replies or screenshots were added to the report or committed. Test fixtures are synthetic; real browser harness accepts credentials via environment only.
- No Docker/deployment, schema migration, evaluation threshold/Gold/taxonomy/risk calculation or review-mode semantics changes.
- Original review graph, legal retrieval algorithm, citation validator, Evidence pipeline, Finding Ledger and approval state machine are unchanged by this phase. Existing earlier-phase staged/unstaged work is preserved; this is not a claim that the whole dirty worktree equals HEAD.
- The 167 pre-existing staged files are unchanged. Staged raw-diff SHA-256 remains `f4f0d43ef1211a7498da64ac0b12b47475a38df5f314270caa0f54831e328280`.
- Generated root evaluation bytecode is moved outside the repository to the phase's temporary workspace; production source/tests/reports are retained.
- Known limits: real three-turn DeepSeek behavior and chat-originated PDF location after real generated history are unproven; bounded history is not indefinite memory; the in-flight guard is single-service-instance protection, not distributed idempotency. Legacy report-style historical messages are not rewritten.
- Validated on finite acceptance scenarios; not production-scale reliability evidence.

Commit: NO. Push: NO.
