# P5.3 Legal Risk Dashboard & Evidence Visualization

Status: PASS — frontend scope, deterministic regression and mocked browser validation.
Date: 2026-09-02.
Branch: `feat/agent-mvp-v1`.
HEAD: `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2` (unchanged).
Commit: NO. Push: NO.

## A. Existing Report Audit

Reused the existing TaskDetail → LegalRiskReportPanel → RiskSummaryCard / RiskItemCard flow, existing PdfPreview, and P5.2 read-only ConversationEntry. No second task flow, dashboard route, risk model or Skill registry was created.

Data comes from existing LegalRiskReport: risk_level, issues, summary, recommendations and sources. Finding fields already include risk_category, severity, clause, evidence, suggestion, requires_legal_evidence and legal_citation_ids. ContractEvidence supplies document_id, filename, page, chunk_index and quote. LegalReportSource supplies citation_id, law/article/source/status and optional date.

VerifiedRiskIssue is an internal runtime type. Its verification/evidence binding does not expose an independent per-item verification result in the public LegalRiskReport contract. The UI therefore does not infer PASS/Verified from the internal class name, a successful task or the presence of a citation.

No backend query/DTO or AI changes were needed.

## B. Dashboard Design

RiskSummaryCard now displays:

- The exact existing report overall risk_level, with a display label and “报告评级”.
- Total returned findings plus critical / high / medium / low / unknown counts.
- Existing severity filters and a category distribution section.

Counts are simple report-item counts; no weighting, threshold, severity reassignment or overall-risk calculation is performed. A browser fixture intentionally supplies overall LOW with a CRITICAL finding and confirms the overall display remains LOW.

Missing/unknown overall risk is not promoted to another level. Zero findings explicitly do not imply the contract is safe.

## C. Risk Visualization

Horizontal bars use existing risk_category values and show counts and proportions of returned findings, not risk scores. Category values are preserved, including unfamiliar/case-distinct values. Missing categories are visibly marked “未分类（报告未提供）”; no legal classification is inferred from prose.

Category and severity filters intersect; “全部分类”, the existing all-severity selection and empty-filter reset allow recovery. Filters reset when a report changes. Counts describe the original report, not an altered risk assessment.

The small riskPresentation utility contains presentation labels/counts only; it does not introduce an alternative risk data structure or taxonomy.

## D. Finding Detail

Existing RiskItemCard keeps native expandable details and shows:

- Original issue ordinal and clause.
- Existing severity and report category.
- Clause association, risk explanation and recommendation.
- EvidenceCitationPanel using the same issue/source objects.
- “继续询问” where an existing task context supplies the handler.

No Agent steps, prompts, raw response blobs or hidden reasoning are displayed. Unknown/missing information gets an explicit unavailable label rather than fabricated content.

## E. Evidence Display

EvidenceCitationPanel shows returned filename, page and clause association alongside the contract quote.

“关联条款（报告）” is the existing issue clause, not a newly extracted document section locator. Page/chunk/source identity remain provided by the existing data.

“查看合同原文” emits the existing source event. TaskDetail retains its existing document-identity/page/PDF guards and PdfPreview locator implementation. Missing page, mismatched document or unsupported TXT preview uses the existing public explanation.

Verification status is shown as “未提供”. Location availability is not treated as evidence verification.

A synthetic two-page PDF browser test confirms clicking the evidence action moves the existing preview from page 1 to page 2 and marks selected evidence. The PDF is intentionally blank; exact quote highlighting is not claimed. The existing “已跳转到引用页，但未能精确定位原文” state remains truthful.

## F. Citation Display

Only issue-bound existing legal_citation_ids are inspected. Each ID is matched against report source citation_id:

- One source: “已关联报告来源”, original law/article/source and source status.
- No source: “引用来源缺失”, with manual-review guidance.
- Multiple distinct returned matches: ambiguity warning, no arbitrarily chosen trusted source.
- No citation IDs: explicit missing citation text, including whether the existing issue says legal evidence is required.

Source “active” is labeled as the source's current-effectiveness marker, not as independently verified trust.

“来源验证：未提供” and “完整性验证：未提供” explicitly describe unavailable metadata. No new legal citation is generated, and no Citation Builder or validation behavior changed. Existing report-level sources remain separately accessible.

## G. Conversation Entry

The per-finding action reuses the existing task-owned conversation summary list. With an available existing conversation, it opens that read-only conversation with an allowlisted risk reading topic and a positive numeric report ordinal.

The ordinal is explicitly a reading locator, not a persisted Finding ID or newly saved memory. No clause, contract quote or arbitrary prompt is put in the URL.

If no conversation is available/loading/failed, the action focuses the existing conversation section so the user sees its status/empty explanation. It does not create a conversation, send a message, restore runtime state or trigger Agent execution.

No new API client or backend endpoint was added. Existing single-call AgentWorkspace remains available separately and is not automatically invoked.

## H. Testing

| Check | Result |
| --- | --- |
| Frontend type-check | PASS |
| Frontend production build | PASS; 1723 modules |
| Presentation deterministic tests | 5 passed |
| P5.3 browser 1920×1080 | PASS |
| P5.3 browser 1366×768 | PASS |
| P5.2 browser regression, both viewports | PASS |
| Backend complete regression | 102 tests, 0 failures/errors/skips |
| AI complete regression | 597 passed, 47 subtests passed |
| Browser Agent/model calls | 0 |
| Git diff whitespace | PASS |

Commands executed:

```sh
cd frontend
npm run type-check
npm run build
node --test tests/p5_3_risk_presentation.cjs

cd ../backend
mvn test

cd ../ai-service
PYTHONDONTWRITEBYTECODE=1 venv/bin/pytest -q -s -p no:cacheprovider
```

Browser scripts use external Playwright (1.58.2 during this run), an installed Chromium headless browser and a local frontend server:

```sh
NODE_PATH=/path/to/external/node_modules node frontend/tests/p5_3_dashboard.cjs
NODE_PATH=/path/to/external/node_modules node frontend/tests/p5_2_user_flow.cjs
```

P5.3 accepts optional P53_BASE_URL (default localhost:5173) and P53_SCREENSHOTS. Its harness intercepts all actual /api/ paths and rejects unexpected endpoints. Synthetic fixtures cover original overall rating, category/severity intersection, filter reset, missing categories, evidence/citations, citation IDs/trust labels, per-finding read-only navigation, PDF page navigation, malformed/empty reports, permission/network/upload errors and absent conversations.

Both requested viewports have no document horizontal overflow or uncaught page errors. Screenshots were inspected with existing local CJK fonts enabled only for the temporary browser environment. Long reports still require vertical scrolling; no claim that the entire report fits one screen.

Initial immediate-URL assertion was corrected to await asynchronous router completion. This was a test timing issue, not runtime modification.

Existing Rollup annotation and >500 kB bundle warnings remain; no thresholds or dependencies were changed to suppress them.

## I. Security

- Credential-pattern scan of all 10 changed frontend source/test files: no matches.
- New production display paths contain no v-html, raw-error forwarding, credential literals or hidden-reasoning rendering.
- Existing allowlisted report parser/public error helper are reused without changes.
- Hidden-field and raw-error sentinels remain absent in both browser suites.
- Test auth, reports, PDF and history are synthetic; no real environment files, keys or contract data are used.
- Internal authentication token handling remains unchanged and is not displayed.
- P5.3 browser tools, fonts, screenshots and patch copies are temporary, outside Git; removed after validation. Formal tests/report/source remain.
- No real DeepSeek, retrieval, Agent graph or production scenario was executed.

This is a scoped UI audit, not a claim of production security certification.

## J. Runtime Boundary

| Component | P5.3 impact |
| --- | --- |
| Agent Graph | NO CHANGE |
| Planner | NO CHANGE |
| Reasoner | NO CHANGE |
| Verifier | NO CHANGE |
| Prompt | NO CHANGE |
| Retriever | NO CHANGE |
| Citation Builder | NO CHANGE |
| Evidence Pipeline | NO CHANGE |
| Skill Resolver / Skill Runtime | NO CHANGE |
| Conversation Runtime | NO CHANGE |
| Finding Ledger Runtime | NO CHANGE |
| HITL Runtime | NO CHANGE |
| Legal risk calculation / decision logic | NO CHANGE |
| Evaluation thresholds / Gold data | NO CHANGE |
| Backend / AI Service | NO CHANGE |

Initial-file hash comparison confirms only these 10 frontend files changed/were added, plus this report:

```text
frontend/src/components/ConversationEntry.vue
frontend/src/components/EvidenceCitationPanel.vue
frontend/src/components/LegalRiskReportPanel.vue
frontend/src/components/RiskItemCard.vue
frontend/src/components/RiskSummaryCard.vue
frontend/src/pages/ConversationDetail.vue
frontend/src/pages/TaskDetail.vue
frontend/src/utils/riskPresentation.ts
frontend/tests/p5_3_dashboard.cjs
frontend/tests/p5_3_risk_presentation.cjs
docs/reports/P5_3_LEGAL_RISK_DASHBOARD_EVIDENCE_VISUALIZATION.md
```

Six existing frontend files were modified; four frontend files and this report were added. Older P4/P5.1/P5.2 uncommitted work remains preserved. No commit, push, staging, new branch or history rewrite.

Limitations: absent public verification metadata remains absent; this phase does not manufacture a green trust result. Conversation is an existing-record, read-only entry; no follow-up model response was produced or validated. Browser validation is API-mocked, not live backend/database/model end-to-end evidence.

Validated on finite acceptance scenarios; not production-scale reliability evidence.
