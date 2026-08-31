# P3.3 Skill Workflow Integration Design

## Summary

P3.3 defines how the versioned scene-level Skill layer from P3.2 can later
enter Agent Core without changing the stable Graph or conflating it with the
existing clause-level payment, renewal, and breach executors.

The selected design is a trusted pre-Runner resolution boundary:

    Authenticated user selection + owned task/document metadata
      -> Skill Resolver
      -> immutable SkillWorkflowContext
      -> AgentCoreRunner
      -> existing Agent Graph

Resolution must happen after authentication and document ownership validation,
but before AgentState construction. The exact Skill version is pinned once per
run and reused for every retry. Planner remains an execution planner and does
not classify or resolve scene Skills.

This stage changes no production code, state, Graph, Prompt, Retriever,
Citation, report, API, persistence schema, or Evaluation behavior.

## Current Agent State

### Current fields

AgentState currently contains:

- trusted runtime, user question, and immutable skill_profile
- validated plan
- clause-level selected_skill, skill_result, and skill_evaluated_issues
- contract, legal, and merged Evidence pools
- retrieval-attempt, Evidence-sequence, retry, and tool-budget state
- candidate issues, verification, verified issue IDs, and final result
- node and tool traces

AgentRuntimeContext contains run_id, authenticated user_id, scoped vector
document_id, public Skill name, run mode, and fixed budgets. AgentState does
not contain a database task ID. The persisted Backend task is outside Agent
Core.

### Existing Skill fields

The existing selected_skill and skill_result represent one clause-level
deterministic capability:

- payment_review
- renewal_review
- breach_review

They do not identify a scene-level P3 Skill and have no version. Reusing
selected_skill for saas_contract_review@v1.0 would create incompatible
semantics and break the current execution node.

### Missing fields

There is no:

- scene skill_id
- scene skill_version
- workflow_version
- immutable scene workflow_context
- persisted binding between a Backend task and a scene Skill version

### Recommendation

Future implementation should add one separate immutable
SkillWorkflowContext owned by trusted runtime construction. Existing
clause-level fields should remain unchanged and be renamed only in a separately
approved migration, if ever needed.

## Current Graph

The current production v2 composition is:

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

The skill_selection and skill_execution nodes are clause-level N5
capabilities. The Reasoner and Verifier continue to own final candidate and
Evidence validation. Scene Skill integration must not create a parallel Graph
or bypass those gates.

The upload path currently creates a Backend Document and AnalysisTask, then an
asynchronous processor uploads/vectorizes the file and sends the fixed public
Skill commercial-legal.review to AI Service. Interactive Agent calls use the
same fixed public Skill after ownership verification.

## Skill Entry Point Decision

### Selected: Candidate B — trusted pre-Runner resolution

The future resolution point is the contract-review execution boundary after:

1. user authentication;
2. document ownership/scope validation;
3. explicit task or request Skill selection validation;

and before:

1. AgentCoreRunner.run();
2. AgentRuntimeContext construction;
3. create_agent_state();
4. Graph invocation.

Task creation may persist the explicit selection and version, but it must not
compile runtime policy. AI Service resolves the exact registered definition
again at its trusted boundary and creates the immutable Context. This prevents
a client or persisted free-form value from directly becoming Agent policy.

### Reason

- The exact version is fixed before any Planner or LLM call.
- Legacy and v2 execution can share one trusted selection contract.
- Planner output remains model-generated execution planning, not authorization.
- Retry paths reuse the same frozen Context.
- Registry status and legal-scope policy can fail closed before retrieval.
- Agent Graph topology and public report remain stable.
- Evaluation can instantiate the same Resolver offline.

### Rejected: Candidate A — Task creation owns resolution

Task creation is the correct place to record explicit selection, but the
Backend does not own AI Skill definitions and should not compile their policy.
Resolving only at task creation risks stale definitions, cross-service drift,
and trusting persisted strings without AI-side validation. It would also
couple Skill releases to Backend deployment.

### Rejected: Candidate C — Planner chooses the Skill

Planner is LLM-backed and runs after state construction. Using it as a Skill
router would make capability authorization nondeterministic, mix Prompt
behavior with product configuration, prevent exact pre-run version pinning,
and weaken reproducibility. A Planner validation failure could also occur
before the intended policy boundary becomes trustworthy.

### Runtime risk

Candidate B has the smallest runtime surface, but a later implementation still
requires regression protection for legacy mode, upload tasks, interactive
Agent calls, retries, historical tasks, and feature-flag-off behavior. Until
those changes are explicitly implemented, scene definitions remain offline
metadata.

## SkillWorkflowContext

The proposed object is immutable and content-free.

| Field | Purpose | Source |
|---|---|---|
| skill_id | Stable scene Skill identity | Explicit selection, validated against Registry |
| skill_version | Exact reproducible definition | Explicit pinned version |
| contract_type | Declared task scenario | Trusted task metadata, checked against definition |
| review_dimensions | Allowed review coverage | Copied from resolved definition |
| risk_taxonomy | Allowed risk-category references | Copied from resolved definition |
| legal_scope | Allowed legal-knowledge namespaces | Copied from resolved definition |
| workflow_template | Future workflow identifier | Copied from resolved definition |
| output_schema | Expected internal output-schema identifier | Copied from resolved definition |

The Context must not contain contract content, Evidence text, user question,
Prompt, LLM output, credentials, secrets, or mutable Registry references.

A future implementation should use a frozen Pydantic model or frozen dataclass
with exact fields and no extras. Collection fields should be immutable tuples.
The Context is a policy snapshot, not a service locator and not executable
workflow code.

## Skill Resolver

### Input

First-version input is explicit only:

- user-selected skill_id;
- user-selected or task-pinned skill_version;
- trusted task metadata such as declared contract type;
- the P3.2 SkillRegistry.

Automatic classification is deliberately excluded.

### Output

One immutable SkillWorkflowContext containing only registry-owned metadata plus
the validated contract type.

### Validation

The Resolver must deterministically verify:

1. exact skill_id + skill_version exists;
2. status is ACTIVE for a new task;
3. contract type is permitted by the definition;
4. review dimensions, taxonomy IDs, legal scopes, workflow template, and output
   schema come from the Registry, never the client;
5. no unsupported or extra input is copied into Context.

Historical replay may resolve DEPRECATED only through a separate replay/read
path; it must never make that version available to a new task.

### Failure handling

Unknown, missing, Draft, Deprecated, or contract-type-incompatible selections
fail before Agent state construction. They must not fall back to another scene
Skill, the latest version, keyword classification, or an LLM decision.
Errors should be stable categories without logging contract content or user
questions.

## Existing Skill Reuse

The layers have distinct responsibilities:

    Scene Skill
      -> references review dimensions and risk-taxonomy IDs
      -> permits an explicit set of clause-level capabilities
      -> existing Evidence/Legal RAG/Reasoner/Verifier remain authoritative

- Scene Skill defines the contract scenario, review coverage, legal scope,
  workflow ID, and output-schema ID.
- Risk Taxonomy defines stable risk categories and future severity/detection
  policy.
- Clause-level Legal Skill capabilities perform deterministic checks over
  already retrieved E/L Evidence.
- Reasoner and Verifier continue to create and validate final report issues.

Initial reuse should be explicit, versioned configuration rather than name or
keyword inference:

| Scene Skill | Reusable current capabilities | Unimplemented coverage |
|---|---|---|
| SaaS Review | payment, breach/liability | SLA, data protection, scene termination |
| NDA Review | none with an exact semantic match | confidentiality, disclosure, IP, duration |
| Service Agreement Review | payment, breach | scope and scene termination |

A Scene Skill may permit zero, one, or multiple clause capabilities. The
current Graph selects at most one capability, so multi-capability orchestration
must be a later reviewed implementation. P3.3 does not claim those gaps are
implemented and does not map approximate concepts merely to increase coverage.

## Lifecycle

The future lifecycle is:

1. Task created: record explicit skill_id and skill_version with the owned task;
   do not store expanded policy as client input.
2. Skill selected: accept manual selection only in the first version.
3. Context created: AI Service Resolver loads the exact Registry version,
   checks ACTIVE status and task metadata, then copies registry-owned policy.
4. Context frozen: assign it to the run before Planner and never re-resolve
   latest during retries.
5. Agent run: existing Graph receives the same immutable Context throughout
   the run; trusted nodes may consume only approved fields.
6. Trace record: record only scene Skill ID/version and workflow-template ID,
   not Prompt, contract, Evidence, or user question.
7. Evaluation reference: benchmark results bind to the same ID/version.
8. Historical replay: retrieve the exact pinned version even after
   deprecation; do not silently upgrade.

## AgentRun Compatibility

A future AgentRun/trace metadata extension should minimally record:

- skill_id
- skill_version
- workflow_version

Full reproducibility should correlate, rather than embed:

    Skill version
    + Prompt version
    + model version
    + legal-knowledge/index version
    + contract-evidence index identity

This stage does not modify AgentRunTrace, AgentRuntimeContext, AgentState,
Backend AnalysisTask, database schema, logs, or public API.

## Evaluation Impact

Future scene-level Gold Cases should pin:

    {
      "skill_id": "nda_review",
      "skill_version": "v1.0"
    }

The Evaluation adapter should resolve the exact definition with the same
deterministic Resolver and group results by:

- SaaS Review Benchmark;
- NDA Review Benchmark;
- Service Agreement Review Benchmark;
- Skill version.

Existing N5 clause-level Skill benchmarks remain separate. Scene benchmark
metrics should not be merged with payment/renewal/breach executor metrics
without an explicit mapping and version.

Recommended future checks include:

- selection/version accuracy;
- contract-type compatibility;
- risk coverage by taxonomy ID;
- Evidence binding and Legal Citation integrity;
- regression comparison within the same Skill version.

P3.3 changes no Evaluation model, dataset, Runner, metric, or report.

## Migration Risk

### Required future change surfaces

A later implementation may need narrowly scoped changes to:

- task/request selection input and ownership validation;
- Backend task persistence for ID/version pinning;
- trusted AI Service contract-review boundary;
- Resolver and immutable Context model;
- Agent runtime/state plumbing without changing Graph topology;
- safe Trace metadata;
- offline Evaluation adapters and Gold Case schema.

Report metadata should remain unchanged unless a separate API-compatible design
is approved.

### Risks and controls

| Risk | Control |
|---|---|
| Runtime breakage in legacy/v2 split | Resolve before branch selection; preserve no-context legacy path until migrated |
| Scene/clause Skill field collision | Use distinct workflow_context; retain existing selected_skill |
| Historical run silently changes | Pin exact version; never resolve latest |
| Client controls legal scope | Copy policy only from Registry |
| Deprecated Skill used for a new task | Fail closed at Resolver |
| Retry changes Skill | Freeze Context once per run |
| Existing upload API has fixed Skill | Add explicit compatibility/migration plan before any API change |
| Graph node proliferation | Keep resolution outside Graph |
| Regression in Evidence/Citation | Do not bypass existing Retriever, Reasoner, Verifier, or Report Adapter |
| Sensitive Trace data | Record IDs/versions only |

## Future Implementation Plan

No item below is implemented in P3.3.

1. Resolver foundation: implement and unit-test a pure Resolver and frozen
   SkillWorkflowContext outside Agent Core execution.
2. Offline compatibility: bind scene Skill ID/version in Evaluation fixtures
   before touching production routes.
3. Trusted boundary integration: accept only authenticated, owned, explicitly
   pinned selection and resolve immediately before Runner.
4. State plumbing: carry the immutable Context under a distinct field, without
   changing Graph topology or clause-level fields.
5. Capability policy: define an explicit versioned mapping from scene Skills to
   zero or more clause capabilities.
6. Persistence and Trace: pin minimal IDs/version with safe migration and
   content-free logs.
7. Regression gate: verify legacy mode, v2 mode, retries, Evidence/Citation,
   public response compatibility, and historical replay.

Each step requires a separate scope approval and tests before production
activation.

## Limitations

- No SkillWorkflowContext or Resolver is implemented.
- No manual Skill selection API exists.
- Backend tasks persist only the current public Skill name, not a scene
  Skill/version.
- No automatic contract classification exists.
- Existing clause-level selection supports at most one capability.
- Scene Skills do not affect Planner, Retriever, Reasoner, Verifier, report, or
  Evaluation.
- Trace and persisted task records do not yet bind scene Skill versions.
