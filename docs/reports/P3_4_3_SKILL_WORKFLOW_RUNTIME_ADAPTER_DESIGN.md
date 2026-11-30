# P3.4.3 Skill Workflow Runtime Adapter Design

## Summary

P3.4.3 defines a future typed adapter boundary between the immutable
SkillWorkflowContext and Agent Core execution. It does not implement that
adapter or connect a scene Skill to Runtime.

The recommended target is Option C: an explicit AgentExecutionContext envelope.
A pure SkillRuntimeAdapter converts a resolved, frozen SkillWorkflowContext and
its P3.4.2 run binding into content-free SkillRuntimeMetadata. A trusted
execution coordinator combines that metadata with the existing authenticated
execution request and invokes AgentCoreRunner.

    SkillWorkflowContext + AgentRunBinding
      -> SkillRuntimeAdapter
      -> SkillRuntimeMetadata
      -> AgentExecutionContext
      -> AgentCoreRunner
      -> existing Agent Graph

The Adapter never selects a Skill, reads a contract, constructs a Prompt,
calls an LLM, retrieves Evidence, executes tools, or performs legal reasoning.

This stage changes no Runtime, State, Graph, Runner, API, persistence,
Evaluation, or Agent behavior.

## Current Runtime Audit

### Current entry

The authenticated public path is:

    POST /agent/skill/chat
      -> internal user identity validation
      -> public SkillDefinition lookup
      -> SkillExecutor
      -> ContractReviewExecutor.execute
      -> user_id and document_id scope validation
      -> legacy execution or Agent Core v2

The Backend upload path creates Document and AnalysisTask records, uploads and
indexes the document through AI Service, then calls the same fixed public Skill
commercial-legal.review. Interactive document Agent requests validate document
ownership before calling that AI endpoint.

### Agent Runner

For v2, ContractReviewExecutor creates or reuses AgentCoreRunner and calls
run with:

- authenticated user_id;
- scoped vector document_id;
- user question;
- fixed public Skill name.

AgentCoreRunner currently owns:

- run_id creation;
- strict AgentRuntimeContext construction;
- AgentState creation;
- Trace start/finish;
- Graph invocation;
- verified-result validation.

It returns VerifiedAgentResult without returning run or Trace metadata.

### State object

AgentState is a strict TypedDict containing runtime, question, capability
profile, plan, clause-level Skill fields, Evidence pools, candidates,
verification, final result, and traces.

The existing selected_skill and skill_result fields belong to clause-level
payment, renewal, and breach execution. They are not a scene-level workflow
boundary and must not be reused for SkillWorkflowContext.

### Graph initialization

AgentCoreRunner.from_services composes a fixed Graph with Planner, clause-level
Skill Selection, Evidence Collector, Legal Retrieval, Evidence Merge,
clause-level Skill Execution, Legal Reasoner, and Verifier.

The Graph is compiled before a request is executed. Scene Skill resolution is
request-specific and therefore must not mutate the compiled Graph or shared
node instances.

### Injection point candidate

The safest future injection point remains after authentication, ownership, and
SkillResolver validation but before AgentCoreRunner creates run_id, Runtime
Context, State, and Trace.

A trusted execution coordinator should own this boundary. It receives an
explicit scene Skill selection, obtains SkillWorkflowContext, creates the
P3.4.2 binding, invokes the Adapter, and passes one immutable
AgentExecutionContext to Runner.

## Adapter Responsibility

### Context conversion

The Adapter accepts only:

- a valid immutable SkillWorkflowContext;
- a valid immutable AgentRun/Context binding from P3.4.2.

It returns SkillRuntimeMetadata containing approved identifiers and immutable
policy references.

Proposed metadata:

    skill_context_id
    skill_context_fingerprint
    skill_id
    skill_version
    workflow_template
    workflow_version
    output_schema
    review_dimensions
    risk_taxonomy
    legal_scope

contract_types may be retained as context provenance but should not be treated
as an automatically detected contract type. Automatic classification is out of
scope.

### Runtime metadata injection

The Adapter does not modify AgentState. A future AgentExecutionContext envelope
should keep trusted execution input and Skill metadata separate:

    AgentExecutionContext
      execution_request
        authenticated user scope
        document scope
        question
        public Skill/mode
      run_binding
        agent_run_id
        trace_id
        skill_context_id
      skill_metadata
        SkillRuntimeMetadata
      reproducibility
        workflow/prompt/knowledge/model/code versions

The Skill metadata subobject must never contain user ID, document ID, question,
contract content, Evidence, or credentials.

The execution_request already needs authenticated scope and the question to
run Agent Core. Keeping it separate prevents accidental serialization of those
fields into Trace, Evaluation metadata, or Skill configuration.

### Version freeze

Before Trace start, the Adapter must verify that:

1. Skill metadata matches the referenced Context;
2. Context fingerprint matches canonical approved metadata;
3. Skill ID/version and workflow identifiers match the AgentRun snapshot;
4. every collection is copied as an immutable tuple;
5. no latest alias or mutable Registry reference remains.

The resulting AgentExecutionContext is immutable for the complete AgentRun and
all bounded retries. Adapter invocation happens once per AgentRun, not once per
node or retry.

## Responsibility Boundary

### SkillResolver

Responsible for:

- explicit skill_id and skill_version lookup;
- exact version validation;
- ACTIVE lifecycle enforcement for new runs;
- immutable SkillWorkflowContext creation.

Not responsible for Runtime, Trace, Agent execution, or persistence.

### SkillRuntimeAdapter

Responsible for:

- validating Context against the run binding;
- copying content-free metadata;
- freezing Runtime metadata;
- producing a typed AgentExecutionContext boundary.

Not responsible for:

- Skill selection or fallback;
- contract classification;
- risk detection;
- legal reasoning;
- Prompt generation;
- tool or Retriever execution;
- Graph routing;
- report construction.

### Agent Graph

Responsible for existing Agent logic:

- planning;
- scoped Evidence collection;
- Legal Retrieval;
- deterministic clause capability execution;
- legal reasoning;
- verification;
- final result.

The Graph must not decide which scene Skill/version is authorized.

## Injection Options

### Option A — add skill_context directly to AgentState

Example:

    AgentState.skill_context = SkillWorkflowContext

Advantages:

- direct access from every node;
- small conceptual model;
- no new outer envelope.

Disadvantages:

- couples core Graph state to the scene Skill package;
- changes every state fixture and alternate Graph constructor;
- risks collision with existing clause-level Skill fields;
- makes serialization and retry mutation harder to control;
- encourages Planner/Reasoner Prompt injection;
- does not solve AgentRun/Trace binding before State creation;
- requires immediate Runtime and regression changes.

Decision: reject.

### Option B — Runtime Wrapper around unchanged Runner

Example:

    SkillAwareRunner
      -> Adapter
      -> existing AgentCoreRunner.run

Advantages:

- initially low intrusion;
- existing Runner signature and Graph remain unchanged;
- useful for offline proof-of-concept validation.

Disadvantages:

- existing Runner cannot receive or retain Skill metadata;
- Trace starts inside Runner without Context IDs;
- metadata would live in an unverified sidecar;
- Runner-generated run_id is not known atomically to the wrapper;
- Graph and deterministic runtime policies cannot consume approved metadata;
- wrapper success and Runner failure lifecycles can diverge.

Decision: useful only as a temporary test harness, not the production target.

### Option C — explicit AgentExecutionContext

Example:

    TrustedExecutionCoordinator
      -> SkillResolver
      -> AgentRunBindingFactory
      -> SkillRuntimeAdapter
      -> AgentExecutionContext
      -> AgentCoreRunner

Advantages:

- one immutable input for run identity, scope, versions, and Skill metadata;
- clean separation between sensitive execution request and safe metadata;
- Trace can start with AgentRun and Context IDs atomically;
- long-term support for reproducibility and Evaluation;
- avoids putting raw Skill Context into Graph State;
- preserves deterministic authorization outside LLM nodes;
- supports later typed policy compilation without arbitrary metadata maps.

Disadvantages:

- requires a future Runner entry change;
- requires explicit compatibility for legacy callers;
- needs new tests for construction, lifecycle, and Trace binding;
- must avoid becoming an untyped “everything context” object.

Decision: recommended.

## Recommended Architecture

Use Option C with three narrow types:

### SkillRuntimeMetadata

Content-free, frozen metadata produced only by SkillRuntimeAdapter.

It contains the Context/binding IDs, Skill ID/version, workflow identifiers,
output schema reference, and immutable allowed policy identifiers.

### AgentExecutionRequest

The existing trusted execution inputs represented as a typed object:

- authenticated user scope;
- scoped document ID;
- question;
- public Skill and run mode.

It is not safe Trace or Evaluation metadata and must not be serialized by the
Adapter.

### AgentExecutionContext

A frozen envelope containing:

- AgentExecutionRequest;
- canonical AgentRun/Trace binding;
- SkillRuntimeMetadata;
- reproducibility version references.

AgentCoreRunner should eventually accept this envelope through a separately
approved migration. It should derive the current AgentRuntimeContext and
AgentState through one trusted factory. Unknown metadata maps and arbitrary
client context must remain forbidden.

Scene Skill policy should not be appended to Planner or Reasoner Prompt.
If future nodes need policy, a separate deterministic compiler should convert
approved metadata into typed tool allowlists, retrieval filters, and output
validation rules before the Graph. That compiler is not part of this stage.

## Future Runtime Flow

    User Request
      -> authentication
      -> document ownership and scope validation
      -> explicit scene Skill ID/version validation
      -> SkillResolver
      -> immutable SkillWorkflowContext
      -> AgentRun binding and version snapshot
      -> SkillRuntimeAdapter
      -> immutable AgentExecutionContext
      -> AgentCoreRunner
      -> existing Agent Graph
      -> Planner
      -> Evidence Collector
      -> Legal Retriever
      -> clause Skill capability, when applicable
      -> Legal Reasoner
      -> Verifier
      -> Report Adapter
      -> persisted result

The Adapter runs before Planner and before Trace start. It does not become a
Graph node. Retries reuse the same AgentExecutionContext.

Legacy execution must remain explicit. A missing scene Context must not silently
resolve a default for a new scene-enabled task. During migration, existing
legacy callers may use a separately typed legacy execution request until they
are upgraded.

## Trace Binding

P3.4.2 recommends hybrid AgentRun binding. The Adapter consumes that trusted
binding and exposes only safe Trace metadata:

- skill_context_id;
- skill_id;
- skill_version;
- workflow_version.

The root Trace should also have trace_id and agent_run_id. Node traces and LLM
metrics remain linked by canonical agent_run_id.

The Adapter must not send these into node summaries as arbitrary text. Trace
storage should have typed root metadata, and child nodes should inherit IDs
without copying Context collections.

Allowed Trace data:

- opaque IDs;
- versions;
- statuses;
- timing;
- error categories.

Forbidden Trace data:

- contract or document text;
- Evidence or legal text;
- user question;
- Prompt;
- LLM response;
- JWT, API key, Cookie, password, service token, or user secret.

A Trace mismatch with AgentRun/Context is a validation failure. It must not be
repaired by choosing another Context.

## Evaluation Compatibility

Future scene-level Gold Cases pin:

    {
      "case_id": "saas_payment_001",
      "skill_id": "saas_contract_review",
      "skill_version": "v1.0"
    }

Evaluation execution should use the same production boundary:

    Evaluation Case
      -> explicit SkillResolver
      -> AgentRun binding
      -> SkillRuntimeAdapter
      -> AgentExecutionContext
      -> controlled Agent Runner
      -> Benchmark linkage

Evaluation must not call create_agent_state directly or construct Skill runtime
metadata manually. Otherwise it could evaluate a path different from
production and bypass ACTIVE/version/fingerprint validation.

Offline unit tests may substitute a fake Runner after the Adapter boundary, but
must use real Resolver and Adapter validation. Benchmark output should compare
expected Skill ID/version with the immutable AgentRun snapshot, not mutable
Registry state.

No Evaluation code or data is changed in P3.4.3.

## Security Boundary

SkillWorkflowContext and SkillRuntimeMetadata are content-free configuration
metadata. They exclude:

- contract and document text;
- Evidence and legal article content;
- user question and Prompt;
- model output;
- user information;
- API keys, JWTs, tokens, Cookies, passwords, and service credentials.

AgentExecutionRequest necessarily carries authenticated scope and the question
for execution, but the Adapter must treat it as opaque and keep it outside
SkillRuntimeMetadata, Trace metadata, fingerprints, and public Evaluation
reports.

The Context fingerprint uses only canonical approved Skill metadata. It must
not hash contract, Evidence, question, Prompt, credential, or user data.

The Adapter must fail closed for:

- missing Context or run binding;
- mutable/non-canonical collections;
- ID/version mismatch;
- fingerprint mismatch;
- unknown workflow/output schema identifiers;
- unsupported extra metadata.

It must not log rejected values beyond stable error category and safe
identifiers.

## Runtime Impact

None.

P3.4.3 adds no Adapter implementation and does not modify AgentCoreRunner,
AgentState, Graph, Planner, Reasoner, Verifier, Prompt, Retriever, Legal RAG,
Citation, report, API, Frontend, database schema, migration, Evaluation,
configuration, or feature flags. It does not call DeepSeek.

## Future Implementation Plan

Nothing below is implemented in P3.4.3.

1. Define frozen SkillRuntimeMetadata and AgentExecutionContext models outside
   Agent Core Runtime.
2. Implement a pure SkillRuntimeAdapter with fingerprint and binding validation;
   no Runner integration.
3. Add unit tests for immutable copies, mismatch rejection, sensitive-field
   exclusion, and deterministic serialization.
4. Exercise Resolver + Adapter in offline Evaluation with a fake Runner, without
   constructing AgentState directly.
5. Design a typed legacy compatibility path and Runner entry migration under a
   separate approval.
6. Bind AgentRun/Trace IDs before Runner starts and retain the current Graph
   topology.
7. Introduce deterministic policy compilation only after separate Prompt,
   Retriever, and verifier impact reviews.
8. Run full Agent, Trace, Evaluation, API, and feature-flag regression before
   production activation.
