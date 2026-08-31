# P3.1 Legal Skill Architecture Audit

## Summary

The repository already contains three different concepts named "Skill":

1. `app/skill` is the public execution boundary. It loads a Markdown
   `SkillDefinition`, binds `commercial-legal.review` to
   `ContractReviewExecutor`, and returns the existing `LegalRiskReport`.
2. `AgentSkillProfile` is an immutable Agent Core capability policy with
   allowed tools, intents, review dimensions, and node instructions.
3. `legal_skills` is a declarative, versioned, sample-only registry with
   deterministic payment, renewal, and breach executors.

N5.3 already placed deterministic `skill_selection` and `skill_execution`
nodes in Agent Core v2. Their outputs are stored in `AgentState`, but
`skill_evaluated_issues` is not consumed by `LegalReasoner`, `Verifier`,
`AgentReportAdapter`, or the public response. Current Skill execution is an
internal signal path, not a scene-level workflow controlling final analysis.

P3 should not add another parallel router. The recommended extension is a
versioned workflow layer at the trusted contract-review boundary that resolves
a scene-level Skill before Agent state construction and compiles it into an
immutable runtime policy. Planner remains an execution planner, not a Skill
router.

No production code, Prompt, Graph, Retriever, Evaluation rule, API, or feature
flag was changed during this audit.

## Current Agent Architecture

### Entry Point

The contract-review entry is:

```text
POST /agent/skill/chat
  -> app.api.agent_skill.agent_skill_chat
  -> app.skill.SkillExecutor
  -> app.skill.ContractReviewExecutor
```

`ContractReviewExecutor` validates authenticated `user_id` and required
`document_id` before either path:

- `AGENT_CORE_V2_ENABLED=false` (the default): scoped Contract Retriever,
  one structured LLM review, program-owned Evidence binding, then
  `LegalRiskReport`.
- Explicit v2 activation: `AgentCoreRunner`, verified internal output,
  `AgentReportAdapter`, then the same public `LegalRiskReport` schema.

A separate legacy `/agent/chat` LangGraph exists under `app/agent`. It has a
simple keyword router and delegates contract review to `app/skill`. It is not
the Agent Core v2 workflow and must not become a second P3 integration target.

### Graph Nodes and Workflow

The fully wired `AgentCoreRunner.from_services()` graph is:

```text
START
  -> planner
  -> skill_selection
  -> evidence_collector
  -> legal_retrieval
  -> evidence_merge
  -> skill_execution
  -> legal_reasoner
  -> verifier
       -> END
       -> evidence_collector (bounded retry)
```

If Legal Retriever is absent, legal retrieval and merge are skipped. If Skill
nodes are omitted by a test or alternate constructor, the older
Planner -> Collector -> Reasoner -> Verifier path remains. Production v2 wiring
supplies Skill nodes and Legal Retriever.

| Node/boundary | Trusted input | Output/state update |
|---|---|---|
| API/executor | authenticated user, document scope, question, public Skill | selects legacy or v2 path |
| Runner | user/document scope, fixed budgets, fixed commercial profile | runtime context and initial AgentState |
| Planner | question, runtime mode, capability profile | validated AgentPlan and allowlisted tool steps |
| Skill Selection | AgentPlan and question | payment, renewal, breach, or no Skill |
| Evidence Collector | plan/retry queries, tool registry, budgets | scoped E-numbered contract Evidence |
| Legal Retrieval | question and review scope | L-numbered Legal Evidence or fail-soft empty result |
| Evidence Merge | E and L pools | typed merged view while preserving both pools |
| Skill Execution | selected Skill and existing E/L Evidence | SkillResult and skill_evaluated_issues |
| Legal Reasoner | plan, E Evidence, L Evidence, profile | R-numbered CandidateRiskIssue values |
| Verifier | candidates and trusted E/L pools | verified issues, retry state, final internal result |
| Report Adapter | verified result and expected document scope | public LegalRiskReport and sources |

`LegalReasoner` reads `evidence_pool` and `legal_evidence` directly. It
does not read `skill_result`, `skill_evaluated_issues`, or
`merged_evidence`. `Verifier` verifies Reasoner candidates only. Existing
Skill signals cannot bypass final gates, but also cannot constrain or improve
the final report.

On retry, the graph returns to Contract Evidence Collector. Legal retrieval is
already marked attempted, Skill execution runs again over updated contract
Evidence, and Reasoner/Verifier repeat within fixed budgets.

### Existing Skills

The public registry activates one external Skill:

- `commercial-legal.review` -> `ContractReviewExecutor`.

The independent `legal_skills` registry loads three active but `sample_only`
templates and explicit Python executor mappings:

- `payment_review`
- `renewal_review`
- `breach_review`

Each executor performs simple deterministic keyword matching against existing
Evidence fragments. It does not call an LLM, database, Retriever, or external
service and cannot mint E/L identifiers.

### Risk Analysis and Report Generation

The final v2 risk path remains:

```text
LLM candidate
  -> deterministic Evidence gate
  -> semantic verifier
  -> program-owned E/L binding
  -> verified risk
  -> public report
```

Verifier creates `VerifiedRiskIssue` only from supported candidates and
trusted Evidence. Legal Citations are built from retriever-owned Legal
Evidence. `AgentReportAdapter` revalidates document scope, Evidence metadata,
legal bindings, and Citation provenance before emitting `LegalRiskReport`.
The public API does not expose selected Skill, SkillResult, AgentState, Prompt,
Trace, or metrics.

### Extension Points

- `ContractReviewExecutor._execute_agent_core()`: trusted pre-run boundary
  after authentication and document scope validation.
- `AgentCoreRunner.from_services()`: dependency composition boundary.
- `AgentSkillProfile`: existing capability-policy object.
- `ToolRegistry`: tool allowlist and budget enforcement.
- `LegalSkillRegistry`: separation of metadata and executor class.
- `SkillRiskEvaluationAdapter`: fail-closed Evidence-ID binding.
- Offline Skill benchmark: deterministic selection/risk/binding evaluation.

### Architecture Risks

- Three Skill representations can drift in name, version, category,
  instructions, and activation status.
- The current selector chooses only one clause-level Skill. Ordered keyword
  rules can underrepresent a multi-risk question.
- Selection has no contract type, party role, transaction context, legal
  scope, or pinned Skill version.
- `sample_only=true` is metadata, not an activation gate. The default v2
  factory loads these templates; they are safe today primarily because their
  outputs do not affect the final report.
- Risk categories are split between enums and free strings.
- The Skill adapter assigns severity `unknown`; no approved deterministic
  category-to-severity policy exists.
- Integrating P3 into both legacy `/agent/chat` and Agent Core would create
  divergent workflow implementations.

## Existing Risk Taxonomy

### Existing Categories

The central `ReviewDimension` enum contains:

- `service_scope`
- `payment`
- `term`
- `renewal`
- `termination`
- `liability`
- `other`

Public severity is strictly enumerated as `low`, `medium`, `high`,
`critical`, and `unknown`.

The three declarative Skills add granular free-string dimensions:

- Payment: `payment_terms`, `payment_delay`, `payment_condition`,
  `overdue_liability`.
- Renewal: `automatic_renewal`, `notice_period`,
  `termination_method`.
- Breach: `breach_responsibility`, `liquidated_damages`,
  `liability_limitation`.

### Storage, Schema, and Version

Planner review scope uses an enum. Skill dimensions are JSON strings validated
against the selected template. LLM risks use free-text clause/risk fields plus
strict severity. Evaluation categories are dataset strings.

Skill templates have version `1.0`, but the taxonomy has no independent ID
or version, and selected Skill/version is not pinned in runtime state or Trace.

### Missing

- Canonical risk IDs shared across Planner, Skills, Reasoner, Evaluation, and
  reports.
- Confidentiality, IP, data protection, SLA/availability, and acceptance.
- Parent-child relationships between review dimensions and granular risks.
- Deterministic severity criteria and an explicit unknown policy.
- Taxonomy migrations and backward-compatible Evaluation mappings.

## Existing Skill Capability

### Reusable

- Validated, versioned LegalSkill data model and JSON loader.
- Registry with duplicate rejection and explicit executor mappings.
- Pure deterministic execution and Evidence-fragment context.
- SkillResult with status, confidence, requirements, and bound risk items.
- Deterministic Agent node selection for three clause-level Skills.
- Fail-closed adapter from SkillResult to verified-shaped internal signals.
- Sample-only Gold Cases and deterministic benchmark mode.

### Missing

- Scene-level SaaS, NDA, and Service Agreement Skills.
- Workflow model/registry distinct from clause-level executors.
- Contract-type input and deterministic resolution policy.
- Version pinning from selection through Trace and Evaluation.
- Canonical risk taxonomy and legal-scope policy.
- Merge rules between Skill signals and Reasoner candidates.
- Professional promotion state separate from sample-only metadata.
- Multi-Skill composition and conflict resolution.

## Prompt Boundary

Planner, Reasoner, and Verifier prompts are Python strings in their node
modules. `AgentSkillProfile` contributes short instruction strings. The
legacy review path injects the full Markdown Skill Definition into its Prompt.

The `legal_skills` JSON `analysis_steps` and `output_schema` are not
inserted into Agent Core prompts. This separation should remain.

Future Skill versions should not concatenate arbitrary JSON or Markdown into
node prompts. A validated workflow should compile into a small typed policy:
allowed dimensions, legal scope, Evidence requirements, output contract, and
version identifiers. Any later Prompt rendering should use allowlisted fields
and be separately scoped and tested.

## Extension Point Recommendation

### Option A: Pre-Graph Skill Selection

Low risk and keeps routing out of Planner, but selection alone does not define
workflow, taxonomy version, legal scope, or policy compilation. By itself it
would add a fourth Skill representation.

### Option B: Planner-Internal Routing

Not recommended. Planner is LLM-backed with a strict structured-output
boundary. Skill/version routing here would couple product policy to Prompt
variance and mix deterministic configuration with model planning.

### Option C: Trusted Workflow Layer

Recommended. Resolve a versioned scene-level Skill at the contract-review
boundary after authentication/document scoping and before Agent state creation:

```text
ContractReviewExecutor
  -> SkillWorkflowResolver (deterministic)
  -> pinned SkillWorkflowContext
  -> AgentCoreRunner
  -> existing bounded Graph
```

The resolver compiles the workflow into the existing capability profile and
internal state. Graph topology can initially remain unchanged; current
clause-level Skill nodes can be workflow components. This preserves one
production execution path, keeps routing out of Planner, and lets exact
Skill/taxonomy versions reach Trace and Evaluation without changing public API.

## Future Skill Model

P3.2 should design, but not execute, a model similar to:

```text
SkillDefinition
  id
  name
  version
  status
  contract_types[]
  review_dimensions[]
  risk_categories[]
  risk_taxonomy_version
  legal_scope[]
  workflow_template
  required_evidence[]
  allowed_tools[]
  output_schema
```

Supporting identities should include `workflow_id`, `workflow_version`, and
an explicit promotion status such as draft/validated/active. The model must be
metadata and policy only: no user data, contract text, raw Prompt, model output,
credentials, dynamic Python class paths, or unreviewed executable code.

## Boundary Decision

### Skill

A Skill defines a contract scenario and review workflow: applicable contract
types, required dimensions, legal scope, Evidence requirements, workflow
template, allowed capabilities, output contract, and pinned versions.

### Risk Taxonomy

Risk Taxonomy defines stable risk IDs, hierarchy, descriptions, detection
criteria, severity guidance, and version compatibility. It is shared across
Skills and Evaluation.

### Relationship

A Skill selects risk categories and their review order/policy. A risk category
may be reused by many Skills. One risk must not equal one Skill, and Skill IDs
must not be used as risk-category IDs.

## Skill Roadmap

### SaaS Contract Review

- Purpose: subscription/software-service transactions.
- Risk coverage: service scope, SLA, payment, renewal, termination, liability,
  confidentiality, IP, data processing, and portability.
- Legal scope: approved Civil Code coverage plus PIPL/Data Security Law when
  personal-data or security issues are in scope.

### NDA Review

- Purpose: confidentiality obligations and permitted disclosure.
- Risk coverage: definition, exclusions, use/disclosure, compelled disclosure,
  duration, return/destruction, remedies, and IP boundaries.
- Legal scope: only the verified corpus available at activation time. Current
  knowledge is insufficient for a broad production NDA opinion and must fail
  soft rather than use model memory.

### Service Agreement Review

- Purpose: general service procurement/delivery arrangements.
- Risk coverage: scope, deliverables, acceptance, payment, breach, liability,
  term, and termination.
- Legal scope: approved Civil Code performance, termination, breach, damages,
  and liquidated-damages articles.

## Evaluation Impact

The current offline Skill benchmark covers clause-level selection, risk-signal
detection, and Evidence-ID binding. P3 should extend Gold identity without
changing P1/P2 metrics:

```json
{
  "skill_id": "saas_contract_review",
  "skill_version": "1.0",
  "workflow_id": "saas_review_v1",
  "taxonomy_version": "1.0",
  "contract_type": "saas",
  "expected_risk_categories": ["payment", "sla", "liability"]
}
```

Future metrics should cover scene-level Skill selection, version pinning,
required risk recall/precision, workflow-stage coverage, Evidence/Citation
integrity, legal-scope compliance, wrong-authority rate, unsupported claims,
and regression grouping by taxonomy version.

Fixtures remain synthetic/sample-only unless separately authorized. Reports
store IDs, versions, status, and metrics—not questions, quotes, contract text,
Prompt content, or raw model output.

## Security Boundary

Skill metadata may contain Skill/workflow IDs and versions, contract-type
labels, risk-category IDs, legal-scope identifiers, required Evidence types,
and output-schema identifiers.

It must not contain or log user IDs, contract content, Evidence quotes,
questions, Prompt text, model responses, API keys, JWTs, cookies, passwords, or
tokens. User/document scope remains owned by `AgentRuntimeContext` and must
never come from Skill JSON or model output.

Skill execution must continue to accept only existing E/L IDs and must not
control filenames, pages, quotes, article provenance, or source metadata.

## Implementation Plan

### P3.2: Skill Model and Registry Design

Add scene-level workflow models/schema/registry, canonical taxonomy references,
promotion status, and deterministic validation. Keep them disconnected from
Agent Runtime.

Expected new files:

- `ai-service/legal_skills/workflow_models.py`
- `ai-service/legal_skills/workflow_schema.py`
- `ai-service/legal_skills/workflow_registry.py`
- `ai-service/legal_skills/risk_taxonomy.py`
- `ai-service/legal_skills/datasets/workflows/*.json`

### P3.3: Skill Workflow Resolver

Implement deterministic contract-type/explicit-intent resolution, reject
ambiguity, and compile a validated workflow into immutable internal policy.

### P3.4: Taxonomy and Workflow Evaluation

Add sample-only scene-level Gold Cases. Validate Skill/version selection,
taxonomy coverage, and Evidence policy while preserving P1/P2 and N5.4 reports.

### P3.5: Bounded Runtime Integration

Only after model/Evaluation approval:

- resolve at ContractReviewExecutor before AgentCoreRunner;
- carry pinned workflow context in Agent state;
- derive AgentSkillProfile from validated policy;
- define a fail-closed merge contract for Skill signals and candidates;
- keep Verifier and AgentReportAdapter as mandatory final gates;
- leave public API and default feature flag unchanged.

Likely future modified files are limited to:

- `app/skill/executors/contract_review_executor.py`
- `app/agent_core/runner.py`
- `app/agent_core/state.py`
- `app/agent_core/schemas.py`
- a new workflow-policy adapter
- Evaluation-only Skill datasets/models/tests

Planner, Reasoner, Verifier, Prompt, Graph topology, and public schemas should
not change during P3.2 model work. Any later change must be separately scoped.

## Limitations

- This is a source audit, not runtime/model-quality validation.
- Existing clause-level templates are sample-only and use simple keywords.
- Current Skill signals do not affect final Agent output.
- Current selection is single-Skill and has no contract-type classifier.
- Taxonomy/workflow versions are not pinned in runtime state or reports.
- Current verified Legal Knowledge coverage is intentionally small.
- No implementation, test modification, Agent/DeepSeek call, commit, or push
  was performed in P3.1.
