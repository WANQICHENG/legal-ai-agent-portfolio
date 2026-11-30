# P5.2 Contract Review User Flow Experience

Status: PASS — UI scope / mocked browser validation

Date: 2026-09-02

Branch: `feat/agent-mvp-v1`

HEAD: `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2` (unchanged)

Commit: NO

Push: NO

## A. Existing Flow Audit

Existing flow:

`DocumentUpload (file + P5.1 review selector) → existing upload API → TaskDetail polling → LegalRiskReportPanel + PdfPreview → existing single-call AgentWorkspace`

Reused the existing upload route, review selection API, task route, authenticated HTTP client, report panel, PDF preview and app shell. No parallel upload/task/Skill system was introduced.

The P4 backend already supplies conversation detail and message queries, but there was no frontend Conversation page or task-scoped conversation discovery query. A minimal read-only discovery endpoint and history page were added.

Task status only supplies PENDING / PROCESSING / SUCCESS / FAILED with coarse 0/50/100 progress. It does not supply reliable per-stage completion or ETA. The final report also does not expose an independent per-issue Verified flag.

## B. New User Journey

`Select contract → Review setup → Existing upload/task creation → Honest analysis status → Risk overview → Expand finding/evidence/citation`

From a report with an existing associated conversation:

`Continue asking entry → Select existing conversation / reading topic → Read-only conversation history`

No conversation is automatically created and no question is sent. Without an existing conversation, the entry shows an explicit empty state and disables shortcuts.

Existing single-call AgentWorkspace remains available under “单次问答（原入口）”; its API and behavior were not changed or exercised by this phase.

## C. Review Setup UX

- Selected filename, file size and type are shown before submission; wording makes clear the file is not uploaded yet.
- Empty / unsupported files are rejected by the UI; existing backend validation remains authoritative.
- P5.1's three review types and selector are reused; internal Skill IDs are not shown.
- Comprehensive, risk scan, focused dimensions and disabled revision-advice metadata remain as implemented in P5.1.
- Neutral / Party A / Party B perspective is exposed only for comprehensive selection when existing review options advertise those modes.
- Perspective maps to the existing `party_a` / `party_b` review mode, not a new behavior or a composite mode.
- Changing review type/mode resets perspective. Focused and risk-scan modes cannot be combined with party perspective by this UI.
- Upload and task APIs are unchanged; public, persistent error messages are displayed on failure.

## D. Analysis Progress

New AnalysisProgress displays contract receipt and an indeterminate pending/processing indicator. The five workflow descriptions are explicitly unconfirmed substeps, not invented completed checkpoints. No percentages or estimated completion times are fabricated.

The UI consumes existing task status only; polling stops on completion/error/unmount, and route-generation guards prevent late responses from overwriting another task. A failed state read provides a retry action and does not continue claiming automatic status updates.

No Agent node names, prompts or hidden reasoning are shown.

## E. Report Experience

RiskSummaryCard displays actual issue counts for all / critical / high / medium / low / unknown. Clicking a count filters RiskItemCards; filtering does not modify report data or evaluation semantics.

The existing summary, recommendations and source viewer remain available. Issues can be expanded individually. Empty findings do not imply the contract is safe; an explicit manual-review message is shown.

Malformed reports never fall back to displaying raw response text.

## F. Finding Detail

RiskItemCard displays the existing clause title, risk explanation, severity, contract evidence, filename/page, legal citations and recommendation.

Legal citations are associated only through the issue's existing `legal_citation_ids` and source `citation_id`. Unrelated report-level legal sources are not presented as this issue's support. Missing required/matched citations get a manual-review notice.

Contract source navigation reuses existing document identity/page checks and PDF actions. TXT/no-page references display a clear unavailable-preview explanation.

Labels say “已返回合同依据” / “已关联法律引用”. The UI does not invent “Verified” based on evidence presence; it explicitly explains the lack of an independent per-item verification flag. No verifier or citation validation logic changed.

## G. Conversation Entry

Added backward-compatible, read-only:

`GET /api/tasks/{taskId}/conversations`

The endpoint first verifies task ownership, then filters conversations by authenticated user and task. It returns at most 20 recent summaries containing only conversationId, status and updatedAt. It does not create, restore, continue or mutate conversations.

The new authenticated `/conversations/:id` page uses existing GET detail/messages APIs. It renders human user messages, allowlisted structured final reports and fixed event/status labels; it does not render arbitrary assistant response blobs.

Shortcut text is an allowlisted reading topic with “尚未发送”, not a submitted question. No Conversation, Finding or HITL runtime changes; no new model invocation path.

## H. Testing

| Check | Result |
| --- | --- |
| Backend targeted query tests | 3 passed |
| Backend complete regression | 102 tests; 0 failures/errors/skips |
| AI Service complete regression | 597 passed; 47 subtests passed |
| Frontend type-check | PASS |
| Frontend production build | PASS; 1719 modules transformed |
| Mocked browser 1920×1080 | PASS |
| Mocked browser 1366×768 | PASS |
| Browser model / Agent calls | 0 |
| Git diff whitespace check | PASS |

Commands:

```sh
cd backend
mvn test
cd ../ai-service
PYTHONDONTWRITEBYTECODE=1 venv/bin/pytest -q -s -p no:cacheprovider
cd ../frontend
npm run type-check
npm run build
```

Optional browser regression: `frontend/tests/p5_2_user_flow.cjs`. It requires externally installed Playwright and a Chromium browser plus a running frontend development server. For example, with those already available:

```sh
NODE_PATH=/path/to/external/node_modules node frontend/tests/p5_2_user_flow.cjs
```

It defaults to localhost:5173; optional P52_BASE_URL and P52_SCREENSHOTS override the local server/screenshot directory. The harness intercepts all actual /api/ requests; unexpected endpoints fail. All contracts, reports, auth state and conversation records are synthetic.

Both viewport runs cover setup/perspective submission, processing feedback, successful report, severity filtering, matched/unmatched legal citations, conversation navigation, failed analysis, malformed/empty report, forbidden access, network failure, upload failure and empty conversation discovery. No horizontal overflow or uncaught page errors. Native details/buttons preserve keyboard interaction; reduced-motion styling is provided for the progress animation.

Temporary browser dependencies/screenshots are outside the repository. The test host initially lacked CJK fonts; existing Windows fonts were referenced through a temporary fontconfig setup to rerun the visual checks. No font or dependency was added to the project.

Build retains existing Rollup annotation and large-chunk warnings; these are non-blocking and were not suppressed.

## I. Security

- Scoped credential-pattern scan of 15 source/test files: no matches.
- No .env/credential contents were read or copied into source or reports.
- New query response contains no contract/message/prompt/configuration payload.
- Error presentation uses fixed public text; server exception/stack-trace messages are not rendered.
- Structured report parsing selects display fields and ignores unknown internal metadata. An injected hidden-field sentinel is asserted absent in browser tests.
- No v-html, raw assistant fallback, new frontend credential, model configuration or prompt.
- Existing authenticated HTTP handling is reused. Test auth is synthetic, not a credential.
- Temporary patch copies are removed before handoff; no generated browser artifacts enter Git.
- Prior P4/P5.1 uncommitted work remains intact.

This is a scoped audit, not a repository-wide or production penetration test.

## J. Runtime Boundary

| Component | P5.2 impact |
| --- | --- |
| Agent Graph | NO CHANGE |
| Planner | NO CHANGE |
| Reasoner | NO CHANGE |
| Verifier | NO CHANGE |
| Prompt | NO CHANGE |
| Legal Retriever | NO CHANGE |
| Citation Builder / Evidence Pipeline | NO CHANGE |
| Skill Resolver / Skill Runtime | NO CHANGE |
| Conversation Runtime | NO CHANGE |
| Finding Ledger Runtime | NO CHANGE |
| HITL Runtime | NO CHANGE |
| AI Service | NO CHANGE |
| Evaluation thresholds / Gold datasets | NO CHANGE |

P5.2 changed files:

```text
frontend/src/pages/DocumentUpload.vue
frontend/src/pages/TaskDetail.vue
frontend/src/router/index.ts
frontend/src/components/LegalRiskReportPanel.vue
frontend/src/components/AnalysisProgress.vue
frontend/src/components/RiskSummaryCard.vue
frontend/src/components/RiskItemCard.vue
frontend/src/components/ConversationEntry.vue
frontend/src/pages/ConversationDetail.vue
frontend/src/api/conversations.ts
frontend/src/utils/legalReport.ts
frontend/src/utils/uiError.ts
frontend/tests/p5_2_user_flow.cjs
backend/src/main/java/com/legalaiagent/backend/controller/TaskConversationQueryController.java
backend/src/test/java/com/legalaiagent/backend/controller/TaskConversationQueryControllerTest.java
docs/reports/P5_2_CONTRACT_REVIEW_USER_FLOW_EXPERIENCE.md
```

Four existing frontend files were updated; eleven source/test files and this report were added. Git's aggregate diff includes older P4/P5.1 work and must not be misattributed to P5.2.

Limitations: existing conversations only, read-only entry, no sending/approval actions; full long reports may require vertical scrolling; TXT cannot use PDF navigation. Actual PDF rendering and live frontend/backend/model end-to-end behavior were not revalidated by the synthetic browser scenario. No real DeepSeek or P4.8 production scenario was run.

Acceptance is for this UI scope plus deterministic regression, not production deployment or new Agent capability.

Validated on finite acceptance scenarios; not production-scale reliability evidence.
