# P5.5 Legal AI Agent Demo Experience

Status: **PASS — desktop frontend Demo acceptance with synthetic/mocked APIs.**

Date: 2026-09-03. Branch: `feat/agent-mvp-v1`.
HEAD: `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2` (unchanged).
Commit: NO. Push: NO.

## A. Demo Goal

Present the existing system as a Professional Legal AI Contract Review Demo. This phase improves the frontend experience, not Agent capabilities, legal judgments, risk scores or production reliability.

Desktop 1920×1080 and laptop 1366×768 are the acceptance targets. P5.4's documented 390px / 125% CSS zoom overflow remains unresolved and its audit report is unchanged. The P5.5 instructions explicitly make mobile non-blocking; this does not retrospectively pass P5.4.

## B. User Flow

```text
Public landing (/)
  → Start Review
  → Existing login when unauthenticated
  → Upload + existing Review Type / Mode / perspective setup
  → Existing task submission and analysis status
  → Risk Dashboard + report-order highlights
  → Original finding detail
  → Existing evidence locators / citation metadata
  → Ask AI reading shortcut
  → Existing read-only conversation (question not sent)
```

The existing `/dashboard`, `/documents/upload`, `/tasks/:id` and `/conversations/:id` flow is reused. There is no second task workflow or mock mode inside production components. Only `/` changes from a redirect into a public landing page. The existing authentication guard still protects upload, reports and conversations.

To open the frontend:

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Visit `http://127.0.0.1:5173/`. A real interactive review still requires existing backend/AI dependencies, a valid login and the normal runtime configuration. This phase did not enable or validate that deployment. Automated Demo acceptance uses intercepted synthetic API responses, not real login, uploads, database writes or model execution.

## C. Landing Experience

- New `Landing.vue` provides a concise bilingual product introduction, Start Review CTA and SaaS/NDA/service-agreement capability summaries.
- The workflow illustration is explicitly labeled as a schematic, not a real report or runtime progress record. It contains no invented risk counts or verification results.
- The CTA links to the existing protected upload route. A logged-out test confirms redirection to `/login?redirect=/documents/upload`.
- App navigation and login provide a route back to the product homepage. The existing workspace remains available.
- The public page makes no API or model requests. Its scene descriptions are product copy, not a second Skill catalog/resolver or runtime instruction set.
- Typography, muted navy/teal color, spacing and a bounded two-column hero prioritize desktop readability. Long content uses normal vertical scrolling at laptop height.

## D. Review Experience

### Upload and setup

- The setup ribbon explains Upload Contract → Review Setup → Start Review.
- File readiness is derived from existing local file selection. A selected file is explicitly marked as not yet uploaded; submission state uses the existing loading flag.
- PDF is emphasized for the Demo while existing TXT support, validation, drag/drop, size/name display and submission behavior remain intact.
- Successful receipt is represented only after the existing task response/navigation, with the existing success notification and task progress page.
- Review types/modes still come from the current API. Comprehensive, party perspective and clause-focused selections retain their existing compatibility rules. Risk scan remains the existing mapping; revision advice is labeled as planned and disabled.
- Upload, ReviewTypeSelector and workspace `<script>` blocks were compared to the phase-start snapshots and are byte-for-byte unchanged. No Skill selection or API contract change occurred.

### Analysis progress

- The visible state still comes from the actual task status: pending or processing.
- Four bilingual explanatory rows describe clause extraction, risk identification, evidence checking and report preparation.
- Every row says its result is awaiting confirmation. There are no timer-based completion checks, invented percentages, duration promises or simulated Agent node transitions.
- The existing received-contract milestone is retained. Indeterminate animation indicates waiting, not measured progress; reduced-motion support remains.

## E. Risk Dashboard

- Existing overall risk, counts, categories and filters are retained without changing risk calculations.
- New `ReportHighlights.vue` shows at most the first three report issues in their existing order. It does not sort by severity or calculate priority.
- Copy explicitly says this is a reading shortcut, not a new priority judgment. Empty reports produce no fabricated highlights.
- Clicking a highlight clears display filters, opens the original finding and moves keyboard focus to its summary. All original findings remain available.
- Tests include mismatched overall/issue severity and immutable fixtures to demonstrate that the display does not reinterpret the report rating or mutate its issues.

## F. Finding Detail

- Original severity/category, report clause, risk explanation and recommendation remain unchanged.
- The existing RiskItem receives a presentation-only DOM locator for highlight navigation and a keyboard-focusable summary.
- The follow-up button visibly says Ask AI while preserving the existing accessible Chinese action name.
- P5.4 EvidenceCitationPanel, trust badge, URL/hash presentation helpers and report parser are unchanged in this phase.
- Evidence/citation presence is not promoted to verification. Missing verification fields remain not provided; unverified quote text remains hidden. Source URLs are still rendered as sanitized domains only.

## G. Conversation Entry

Three Demo reading shortcuts are provided:

- Explain this issue.
- How can I modify this clause?
- What is the risk for buyer?

`followUpTopics.ts` contains only public IDs and labels. The selected topic travels in a frontend route query to the existing conversation page; it is not submitted to any message/model endpoint. The destination visibly says the question has not been sent.

The original legal-reference and party-A shortcuts remain available. An initial P5.2 regression caught their accidental removal; the UI was corrected and the original P5.2 assertions passed without being relaxed. Legacy `law` and `party_a` deep links also remain readable.

The new-question entry does not create a conversation, send messages or invoke the Agent. When the task has no existing conversation, the existing neutral empty state remains. A Demo requiring live generated follow-up answers is outside this phase.

## H. Security Boundary

- No prompt, system message, hidden reasoning, provider payload, raw model output or credential is intentionally rendered by the new components.
- Report highlights render escaped text from existing public fields, not HTML or raw report payloads.
- Login now uses the existing fixed public-error mapper instead of displaying a backend response's `message` directly. A mocked server-error sentinel was verified absent from the UI.
- Existing P5.4 tests still check hidden quote/provider fields, URL query/fragment secrets, absent verification metadata and neutral missing/ambiguous citations.
- Credential-pattern scans on this phase's frontend files found no long API-key pattern, private-key header or JWT-shaped value. No `.env` content was read/copied; synthetic authentication fixtures are not real credentials.
- Browser test APIs were mocked. The new landing, highlights and question metadata add no network/model call. Existing conversation traffic remains read-only.
- This is a scoped display-security check, not arbitrary sensitive-text redaction of user-authored messages, contracts or every public metadata field.

### Validation

| Check | Final result |
| --- | --- |
| `npm run type-check` in frontend | PASS |
| `npm run build` in frontend | PASS; 1733 modules |
| P5.3 presentation tests | 5 passed |
| P5.4 trust component tests | 8 passed |
| New P5.5 component tests | 7 passed |
| Existing P5.2 UI flow | 1920×1080 and 1366×768 PASS |
| Existing P5.3 dashboard flow | 1920×1080 and 1366×768 PASS |
| New P5.5 Demo flow, including P5.4 desktop trust assertions | 1920×1080 and 1366×768 PASS |
| `git diff --check` | PASS |

Component command:

```bash
cd frontend
node --test tests/p5_3_risk_presentation.cjs tests/p5_4_trust_components.cjs tests/p5_5_demo_components.cjs
```

Browser command from the repository root, with external Playwright 1.58.2 and its matching Chromium available via NODE_PATH / PLAYWRIGHT_BROWSERS_PATH:

```bash
node frontend/tests/p5_5_demo_flow.cjs
```

`P54_BASE_URL` selects the reused harness's frontend URL (default localhost:5173). `P54_SCREENSHOTS` and `P55_SCREENSHOTS` optionally select disposable screenshot output directories. The P5.4 harness now exports its runner and accepts optional audit hooks; direct execution retains its original assertions and all three viewports, including the previously failing mobile zoom case. The P5.5 runner selects only the two desktop viewports as explicitly required by this phase.

Desktop coverage includes public landing, protected upload redirect, sanitized login failure, upload/type/mode selection, task progress, report rating/filter preservation, highlight navigation/focus, evidence/citation boundary, missing/empty/error states, original PDF paging, old conversation links and new unsent reading topics. No uncaught browser page errors or horizontal overflow occurred in the passing runs, including the existing desktop 125% zoom checks.

Homepage, progress and report screenshots were inspected. Existing short-lived task-created notifications are not treated as analysis-step or evidence-verification proof. TXT's unavailable PDF preview and the synthetic blank PDF are expected fixture states, not claims of real document rendering accuracy.

Existing Rollup annotation/large-chunk warnings remain. The initial root-directory npm invocation was corrected to the frontend directory; final type/build/tests ran successfully there. No Backend/AI full regression or production/model validation was requested or rerun in P5.5.

## I. Runtime Boundary

| Component | Impact in P5.5 |
| --- | --- |
| Agent Graph | NO CHANGE |
| Planner | NO CHANGE |
| Reasoner | NO CHANGE |
| Verifier | NO CHANGE |
| Prompt | NO CHANGE |
| Retriever | NO CHANGE |
| Citation Builder | NO CHANGE |
| Evidence Pipeline | NO CHANGE |
| Skill Registry / Resolver / Runtime | NO CHANGE |
| Conversation Runtime | NO CHANGE |
| Finding Ledger Runtime | NO CHANGE |
| HITL Runtime | NO CHANGE |
| Backend / AI Service / API contracts | NO CHANGE |
| Risk judgments / taxonomy / model parameters | NO CHANGE |
| Evaluation / Gold / thresholds | NO CHANGE |

Phase-start file hashes confirm no existing non-frontend file changed. Older uncommitted P4/P5 changes are preserved and must not be attributed to P5.5.

P5.5 file scope (17 frontend files plus this report):

```text
frontend/src/pages/Landing.vue
frontend/src/pages/Dashboard.vue
frontend/src/pages/DocumentUpload.vue
frontend/src/pages/Login.vue
frontend/src/pages/ConversationDetail.vue
frontend/src/router/index.ts
frontend/src/components/AppShell.vue
frontend/src/components/AnalysisProgress.vue
frontend/src/components/ReviewTypeSelector.vue
frontend/src/components/ReportHighlights.vue
frontend/src/components/LegalRiskReportPanel.vue
frontend/src/components/RiskItemCard.vue
frontend/src/components/ConversationEntry.vue
frontend/src/utils/followUpTopics.ts
frontend/tests/p5_4_trust_flow.cjs
frontend/tests/p5_5_demo_components.cjs
frontend/tests/p5_5_demo_flow.cjs
docs/reports/P5_5_LEGAL_AI_AGENT_DEMO_EXPERIENCE.md
```

No commit, push, staging, branch change or history rewrite. The existing dirty worktree is retained intentionally. Temporary patch copies, browser tooling, synthetic screenshots and generated build caches are disposable, not product data.

Decision: **P5.5 PASS within the requested desktop frontend Demo scope.** Live runtime availability and production reliability are not proven by mocked UI acceptance. P5.4's mobile limitation remains documented.

Validated on finite acceptance scenarios; not production-scale reliability evidence.
