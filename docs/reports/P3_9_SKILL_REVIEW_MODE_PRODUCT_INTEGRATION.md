# P3.9 Skill + Review Mode Product Integration

## Summary

P3.9 connects the existing P3.7 Professional Skill policies and P3.8 Review
Modes to the established upload-to-report product path. It adds explicit
contract-type, review-mode, focus-dimension, and bounded custom-review controls
without adding a Scene Skill, database migration, report schema, model
provider, or automatic classification.

## Existing Product Flow

Before P3.9 the real path was:

`DocumentUpload.vue` fixed `commercial-legal.review` -> multipart `skill` ->
`DocumentUploadController` -> `analysis_tasks.skill_name` ->
`DocumentAnalysisProcessor` -> `/agent/skill/chat` -> `SkillExecutor` ->
`ContractReviewExecutor` -> legacy execution or `AgentCoreRunner` under its
feature flag.

The former UI fields “审查类型 / 合同综合审查” represented the execution Skill
`commercial-legal.review`; they did not represent a Scene Skill. P3.9 keeps
that execution Skill and adds a separate product review configuration.

## API Contract

- `GET /api/review-options` proxies the authenticated request to the internal
  `GET /agent/skill/review-options` endpoint. Options and Chinese presentation
  labels come from server-side registries/policies; versions are not exposed.
- `POST /api/documents/upload` accepts the existing file and execution Skill,
  plus `skillId`, `reviewMode`, repeated `focusDimensions`, and repeated
  `customTopics` multipart fields.
- Spring sends the AI service `skill_id`, `review_mode`, `focus_dimensions`, and
  `custom_topics`. The AI service maps both professional versions to the fixed
  constant `v1.0`.
- `/agent/skill/chat` retains its existing three-field response contract:
  `skill`, `analysis`, and `sources`.
- Invalid professional configurations return HTTP 400 with a stable error code
  and a generic public message; Pydantic/internal exception text is not used as
  the business error response.

## Security Boundary

The browser controls only the four product review fields. It cannot supply
`user_id`, vector identity, legal scope, risk taxonomy, recommendation policy,
workflow template, policy version, prompt, model, tools, service token, or
credentials. Spring derives numeric user identity from JWT, creates the vector
identity, and keeps document/task ownership calls scoped to that user. The AI
request model forbids unknown top-level fields and builds runtime policy from
trusted registries.

## Skill Selection

The product offers `generic`, `saas_contract_review`, `nda_review`, and
`service_agreement_review`. Generic is the existing baseline and is not a
fabricated professional Scene Skill. The three professional selections resolve
their existing P3.7 definitions and fixed `v1.0` policies. An unknown or failed
professional selection fails closed and never falls back to generic.

## Review Mode Selection

The product exposes all five P3.8 registry IDs: `comprehensive`, `party_a`,
`party_b`, `clause_focused`, and `custom`. Generic permits only comprehensive
mode. Professional mode resolution produces the immutable
`ReviewExecutionPolicy`; Party A and Party B preserve Skill/evidence scope while
changing perspective.

## Focus Dimensions

Focus controls appear only for Clause Focused mode. Their candidates are
generated from the selected professional policy, so NDA does not expose SaaS
dimensions such as SLA. Switching contract type removes dimensions no longer
allowed. Empty focus or focus outside the selected Skill scope fails closed.

## Custom Review

Custom mode shows one Chinese textarea with a 120-character limit, live count,
explicit empty-value validation, and no automatic submission. Spring enforces
per-topic, count, and aggregate bounds; the P3.8 resolver repeats the trusted
semantic limit. Raw custom text is forwarded only for the active analysis and
is not persisted as result metadata or written by P3.9 logging.

## AI Runtime Integration

Professional requests follow `SkillResolver` -> `ReviewModeResolver` ->
`ProfessionalSkillPolicy` -> `ReviewExecutionPolicy` ->
`SkillRuntimeAdapter` -> `AgentCoreRunner`. An explicit professional execution
context always selects Agent Core even when the generic feature flag is off.
Generic requests keep the pre-existing feature-gated baseline path. The Agent
Graph, Verifier, Citation Builder, and runtime ownership rules were not changed
by P3.9.

## Backend Ownership

Spring remains the only browser-facing business gateway. Review validation is
performed before document creation, while authenticated user ID continues to
scope document storage, task creation, task status, and AI internal headers.
The trusted vector UUID is server-generated. No database migration was needed.

## Frontend UX

The upload page now shows hierarchical Chinese controls for contract type,
review mode, conditional focus dimensions, and conditional custom review. It
uses the existing visual system, does not expose internal IDs or versions, does
not create fake progress, and does not submit automatically. Task Detail maps
stored IDs back through server-provided options and shows the selected Chinese
contract type, mode, and focus labels.

## Evidence / Citation Regression

P3.9 continues to use the single existing `LegalRiskReport`. The
`ContractEvidence`, report-source parsing, PDF preview/exact highlight, Legal
Citation, provenance, and contract/legal retrieval isolation contracts were
not modified. The focused Evidence/Citation/Skill suite passed 248 tests and 9
subtests.

## Tests

- AI targeted product/runtime integration: 26 passed.
- Full AI fallback run: 498 passed and 23 subtests passed, with zero failures
  and zero errors. Exact `pytest -q` encountered the known capture temporary
  file `FileNotFoundError` before collection, so the required `pytest -q -s`
  fallback was used.
- Spring Backend: `mvn test` passed, 58 tests.
- Frontend: `npm run type-check` and `npm run build` passed. Build emitted only
  existing Rollup annotation/chunk-size warnings.
- Legal evaluation: 6/6; all listed accuracy/coverage metrics 1.0 and
  unsupported claim rate 0.0.
- Legal retrieval: 10/10 dataset run; article/law/version/source metrics 1.0,
  existing `wrong_law_rate` 0.2.
- Legal Agent: 4/4; retrieval, Citation, reasoning, and consistency metrics 1.0
  with unsupported claim rate 0.0.
- Existing Skill evaluation: 3/3, overall 1.0.
- P3.7 behavior evaluation: 9/9, configuration accuracy 1.0.
- P3.8 Review Mode evaluation: 14/14; mode, focus, and perspective accuracy
  1.0; unauthorized scope rate 0.0.
- No real DeepSeek call was made.

## Known Limitations

Generic review intentionally supports only comprehensive mode because no
generic professional Scene Skill exists. Custom input is bounded to one UI
topic even though the transport/resolver supports a bounded list. Task metadata
uses the existing result JSON wrapper and therefore requires no database
migration; legacy results without the wrapper continue to render with the
generic “合同审查” heading. P3.9 validates deterministic integration, not
production DeepSeek quality or legal accuracy.
