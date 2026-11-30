# P5_1_REVIEW_TYPE_PRODUCTIZATION

Status: COMPLETE — product metadata, UI, mapping, and deterministic regression.

Date: 2026-09-02. Branch: `feat/agent-mvp-v1`.
Baseline HEAD: `7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2`.

This is not a real-model or production deployment acceptance. P4 deployment
work remains paused. No real DeepSeek call was made.

## A. Existing Skill Audit

The existing `legal_skills` implementation already contains `SkillDefinition`,
`SkillRegistry`, `SkillResolver`, `SkillWorkflowContext`, `SkillRuntimeAdapter`,
and `AgentExecutionContext`. The three active scene definitions are:

- `saas_contract_review:v1.0`
- `nda_review:v1.0`
- `service_agreement_review:v1.0`

The new product catalog delegates to these definitions and the existing
`product_review_options()` and `resolve_product_review()` functions. It does
not introduce another Skill registry, execution engine, or legal policy.

## B. Review Type Model

Public metadata includes `review_type_id`, `display_name`, `description`,
`supported_contract_types`, `default_skill_id`, `available_review_modes`,
mode presentation/availability, and existing review dimensions.

| Product | Existing default Skill |
| --- | --- |
| SaaS 服务合同审查 | `saas_contract_review` |
| NDA 保密协议审查 | `nda_review` |
| 服务协议审查 | `service_agreement_review` |

Contract types come from the existing scene definitions. Focus dimensions
come from the existing professional policies. NDA retains the canonical
`definition_of_confidential_information`, `return_or_destruction`, `breach`,
and `remedies` identifiers; no new `liability` dimension or taxonomy was added
to NDA merely to match a product label.

## C. Review Mode

| Product mode | Runtime behavior |
| --- | --- |
| 综合审查 / `comprehensive` | Existing comprehensive mode |
| 风险扫描 / `risk_scan` | Explicit product alias of comprehensive; no speed guarantee or changed model behavior |
| 条款专项 / `clause_focused` | Existing focused mode; at least one valid scene-specific dimension required |
| 修改建议 / `revision_advice` | Metadata only; visibly disabled and rejected by the selection API |

The alias limitation is disclosed in the UI and API metadata. No timeout,
token budget, prompt, or Reasoner behavior was changed to simulate a faster
scan. Legacy generic, Party A, Party B, and custom modes remain accessible
through the compatibility entry and their unchanged APIs.

## D. API Changes

New authenticated Backend routes:

- `GET /api/review-types`: public product catalog inside the existing
  `ApiResponse` envelope.
- `POST /api/review-types/{reviewTypeId}/selection`: accepts `reviewMode` and
  `focusDimensions`; returns the existing `ReviewConfigurationRequest` shape
  (`skillId`, canonical `reviewMode`, `focusDimensions`, `customTopics`).

The Backend uses the existing authenticated `AiServiceClient` to call new
metadata-only AI routes under `/agent/skill/review-types`. No model/retriever
dependency is requested by those routes. Unknown review types, unavailable
modes, empty/invalid focus, and cross-scene dimensions are rejected. Upstream
errors are sanitized; catalog unavailability fails closed rather than using
invented defaults.

Existing `/api/review-options`, document upload, task lifecycle, and Agent
request/response contracts are unchanged.

## E. Frontend UX

The existing Create Review/upload page now defaults to a professional selector:

- three selectable cards with contract-specific descriptions;
- four visible mode choices, with revision advice clearly marked unavailable;
- scene-specific focused checkboxes, cleared when type or mode changes;
- current selection summary, loading state, failure/retry state;
- native keyboard-accessible radios and checkboxes with focus outlines;
- responsive single-column cards on narrow screens;
- disabled submit until file and required selection are ready;
- a compatibility toggle preserving the previous generic/party/custom UI.

The file upload and resulting task navigation are reused. No frontend code
constructs execution policies, prompts, model settings, or legal logic.

## F. Runtime Mapping

The concrete path is:

`ReviewTypeSelector -> Backend selection API -> AI metadata mapping -> existing
resolve_product_review -> SkillResolver -> SkillWorkflowContext ->
SkillRuntimeAdapter -> AgentExecutionContext`.

The canonical selection returned by the server is sent through the unchanged
document upload and `DocumentAnalysisProcessor` flow. At execution, the
existing AI Skill endpoint resolves and validates it again before the existing
SkillExecutor/AgentCoreRunner path. The metadata selection request itself does
not execute the Agent.

Mapping tests verify all three Skills and all executable product modes. An API
integration test resolves a Service Agreement payment-focused choice and
verifies the resulting immutable execution context at the existing executor
boundary using a deterministic fake executor. This is not a real-model run.

## G. Testing

| Check | Result |
| --- | --- |
| New Backend Review Type tests | 6 passed |
| New AI Review Type tests | 19 passed |
| Full Backend regression | 99 passed; 0 failures/errors/skips |
| Full AI Service regression | 597 passed; 47 subtests passed |
| Frontend `npm run type-check` | PASS |
| Frontend `npm run build` | PASS |

Negative coverage includes invalid IDs/path segments, unavailable revision
mode, empty/null/foreign focus dimensions, authentication, extra AI request
fields, and sanitized unavailable upstream responses. The existing Agent,
Conversation, Finding, HITL, and evaluation tests remain in the full suite.

Build output retains existing advisory Rollup annotation and bundle-size
warnings. No warning thresholds were changed. Browser visual/E2E validation
was not run (Playwright/browser tooling was not installed in the workspace).

## H. Security

Product metadata is limited to public labels, identifiers, supported contract
types, dimensions, and availability/mapping information. Tests assert that the
catalog contains no prompt, key, password, token, hidden instruction, or model
configuration fields. The new AI input model rejects extra fields. Existing
Backend authentication and AI internal-service authentication remain active.

No credentials or environment files were added or copied. Negative tests use
synthetic data and the existing development-only authentication fixture.
No contract content, hidden reasoning, or raw model response was collected.

## I. Runtime Impact

| Surface | P5.1 change |
| --- | --- |
| Frontend product UI | YES |
| Public metadata / selection API and DTO | YES |
| Product selection mapping | YES — delegates to existing resolver |
| Agent Graph | NO CHANGE |
| Planner | NO CHANGE |
| Reasoner | NO CHANGE |
| Verifier | NO CHANGE |
| Prompt | NO CHANGE |
| Legal Retriever / Citation Builder / Evidence Pipeline | NO CHANGE |
| Skill Runtime / professional policy / taxonomy | NO CHANGE |
| Conversation / Finding Ledger / HITL Runtime | NO CHANGE |
| Evaluation logic / Gold / scoring / thresholds | NO CHANGE |

Files added: AI product metadata, metadata API router, and tests; Backend
Review Type controller, selection DTO, and tests; Frontend selector, API client,
and types; this report. Existing-file edits are limited to adding the AI router
registration in `app/main.py` and integrating the selector in
`DocumentUpload.vue`. Prior P4 modifications were preserved.

Git whitespace check: PASS. Commit: NO. Push: NO.

Validated on finite acceptance scenarios; not production-scale reliability evidence.
