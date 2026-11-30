# P3.4.2 SkillWorkflowContext AgentRun Binding Design

## Summary

P3.4.2 defines a future, reproducible binding from the immutable scene-level
SkillWorkflowContext to an Agent execution, its Trace, and offline Evaluation.

The current repository has no persisted AgentRun entity. Agent Core generates
a UUID run_id inside AgentCoreRunner, stores Trace and LLM metrics in bounded
process memory, and returns only the verified report. The public API and
Backend task result do not expose or persist that run_id. The existing
TraceContext interface has trace_id and run_id fields but is not connected to
Runner or Trace storage.

The recommended future design is Option C, a hybrid binding:

    immutable SkillWorkflowContext record
      <- skill_context_id
    AgentRun
      - skill_context_id
      - minimal immutable Skill/workflow version snapshot
      - reproducibility version matrix
    Trace
      - trace_id
      - agent_run_id
      - skill_context_id
    Evaluation case execution
      - evaluation_run_id
      - case_id
      - agent_run_id
      - skill_context_id

This stage adds no model, persistence, migration, Runtime, Trace, Evaluation,
API, or Agent behavior change.

## Existing Runtime Audit

### AgentRun

There is no AgentRun database model or durable Agent-run repository.

AgentCoreRunner currently:

1. creates a UUID through run_id_factory;
2. injects it into strict AgentRuntimeContext;
3. creates AgentState;
4. starts an in-memory execution Trace;
5. invokes the Graph;
6. finishes the Trace as success or failed;
7. returns VerifiedAgentResult without the run ID.

AgentRuntimeContext forbids extra fields and currently contains run_id,
authenticated user_id, vector document_id, public Skill name, run mode, and
fixed budgets. It has no scene Skill ID/version, workflow version, task ID, or
metadata extension map.

Backend AnalysisTask persists the public Skill name and serialized report, but
not Agent Core run_id, Trace ID, scene Skill version, model version, Prompt
version, or knowledge version.

### Trace

AgentRunTrace contains:

- run_id
- start/end timestamps and duration
- run status
- node traces
- aggregated LLM metrics

AgentNodeTrace contains node name, status, timing, and content-free error
category. LLM metrics use the same run_id.

AgentExecutionTraceStore and LLMMetricsStore are bounded in-memory stores.
Their records disappear on process restart or eviction. AgentRunTrace has no
trace_id or Skill metadata.

A separate frozen TraceContext interface defines trace_id, run_id, node_name,
status, and latency, but it is not wired into AgentCoreRunner,
AgentExecutionTraceStore, logs, public responses, or Evaluation.

### Evaluation

Current Evaluation uses several different run concepts:

- RealEvaluationReport.run_id identifies an Evaluation report/suite.
- BenchmarkRuntimeMetrics.run_id is copied from Agent Trace or LLM metrics.
- Unified Benchmark aggregation can accept an optional Trace and metrics
  object, but has no scene Skill or Context fields.
- N5 Skill Gold Cases bind clause-level skill_id only and have no version.
- P1/P2 datasets version the dataset and legal knowledge, not scene Skills.

The Real Evaluation HTTP path cannot access internal Trace by default because
the public API does not expose Agent run_id. Runtime metrics are therefore
optional and may be null.

### Existing metadata extension

There is no generic trusted metadata extension in AgentRuntimeContext,
AgentRunTrace, or public response. Adding arbitrary metadata would weaken the
current strict-schema boundary and is not recommended.

The safest future binding point remains the trusted pre-Runner boundary
identified in P3.3: resolve and freeze Context before creating the canonical
AgentRun identity, then pass typed identifiers through explicit internal
fields.

## Binding Architecture

The future lifecycle is:

    User Request
      -> explicit Skill selection
      -> SkillResolver
      -> SkillWorkflowContext created
      -> Context assigned immutable identity and fingerprint
      -> AgentRun created with hybrid binding
      -> Context frozen for the full run and all retries
      -> Trace references AgentRun and Context
      -> Evaluation case execution references AgentRun and Context
      -> Context and version snapshot archived

The lifecycle states are conceptual, not implemented:

1. Created: Resolver produces a valid Context from one exact ACTIVE
   SkillDefinition version.
2. Frozen: a trusted binding service assigns skill_context_id and computes a
   canonical fingerprint. No field may change afterward.
3. Referenced: AgentRun, Trace, and Evaluation store identifiers and the
   approved version snapshot.
4. Archived: the Context and snapshot remain available after Skill
   deprecation, code deployment, Trace eviction, or Evaluation completion.

Retries are part of one AgentRun and must use the same skill_context_id.
A user retry that creates a new execution gets a new agent_run_id, but may
reference the same Context if every frozen version dimension is identical.

No component may resolve latest after AgentRun creation.

## AgentRun Binding Options

### Option A — copy fields directly

Proposed AgentRun fields:

- skill_id
- skill_version
- workflow_template
- workflow_version

Advantages:

- simple queries;
- no join or extra Context store;
- sufficient for basic version grouping;
- small initial implementation.

Disadvantages:

- duplicates metadata across runs;
- does not preserve the complete resolved Context;
- cannot prove review dimensions, taxonomy, and legal scope used at run time;
- future fields require repeated AgentRun schema changes;
- copied fields can drift unless a canonical snapshot/hash rule exists.

Option A is acceptable only for a short-lived prototype, not the preferred
reproducibility boundary.

### Option B — store only skill_context_id

AgentRun stores one reference to an immutable Context record.

Advantages:

- single canonical Context;
- complete versioned policy remains available;
- normalized storage;
- easy to extend Context without widening AgentRun.

Disadvantages:

- requires an additional durable, append-only store;
- AgentRun becomes unreadable if the Context record is lost;
- common queries require joins;
- exporting a run requires resolving another record;
- current project has no Context persistence layer.

Option B alone creates an unnecessary single point of provenance failure.

### Option C — hybrid reference plus snapshot

AgentRun stores:

- skill_context_id;
- skill_id;
- skill_version;
- workflow_template;
- workflow_version;
- skill_context_fingerprint;
- the remaining reproducibility version matrix.

The immutable Context store retains contract types, review dimensions, risk
taxonomy, legal scope, output schema, and creation metadata.

Advantages:

- direct filtering and benchmark grouping by Skill/version;
- complete Context remains resolvable;
- minimal snapshot permits audit if Context lookup is temporarily unavailable;
- fingerprint detects reference/snapshot mismatch;
- exports are self-describing without embedding policy or sensitive content;
- future Context fields do not require every query to change.

Disadvantages:

- small intentional duplication;
- creation must be transactional or otherwise atomic;
- consistency rules and retention policy are required;
- needs a separately approved persistence design and migration.

## Recommended Approach

Use Option C.

The hybrid snapshot should be treated as immutable provenance, not mutable
task metadata. At AgentRun creation:

1. resolve exact SkillDefinition through P3.4.1;
2. create immutable SkillWorkflowContext;
3. canonicalize only approved Context metadata;
4. assign skill_context_id;
5. compute skill_context_fingerprint from the canonical metadata, excluding
   created_at;
6. create AgentRun with the same ID/version/template/fingerprint;
7. verify snapshot equals the referenced Context before starting Trace;
8. reject the run if binding cannot be stored or validated.

Recommended future AgentRun metadata:

    agent_run_id
    skill_context_id
    skill_context_fingerprint
    skill_id
    skill_version
    workflow_template
    workflow_version
    prompt_version
    knowledge_version
    model_version
    code_version

workflow_template is the current P3.2 identifier such as
contract_review_v1. workflow_version should become an explicit field only when
a versioned workflow registry exists; code must not infer it by parsing the
template string.

The current Agent Core run_id should become, or map one-to-one to, canonical
agent_run_id. Introducing two independent IDs for the same execution would
create ambiguous joins.

## Trace Relationship

Future root Trace metadata should contain only:

- trace_id
- agent_run_id
- skill_context_id
- skill_id
- skill_version
- workflow_version
- status and timestamps

Node traces and LLM metrics remain joined through agent_run_id. A trace_id is a
Trace artifact identity; agent_run_id is the business execution identity.
They must not be used interchangeably.

Relationship:

    SkillWorkflowContext 1
      -> many AgentRuns when the same frozen context is reused

    AgentRun 1
      -> 1 root Trace

    root Trace 1
      -> many node traces
      -> many LLM call metrics

The Trace may duplicate Skill ID/version for operational search, but the
AgentRun binding remains authoritative. Any mismatch is a provenance error,
not a value to repair automatically.

Trace retention may be shorter than AgentRun/Context retention. Losing a
short-lived Trace must not make the run's Skill provenance unknowable.

Trace and logs must never store contract content, legal text, Evidence quotes,
Prompt content, model responses, user secrets, JWTs, API keys, or tokens.

## Evaluation Relationship

Future scene-level Gold Cases should pin:

    {
      "case_id": "saas_payment_001",
      "skill_id": "saas_contract_review",
      "skill_version": "v1.0"
    }

The execution record for one Evaluation case should separately identify:

- evaluation_run_id: the benchmark suite invocation;
- case_id: the Gold Case;
- agent_run_id: the concrete Agent execution;
- skill_context_id: the exact resolved Context;
- expected skill_id/version from Gold;
- actual skill_id/version from AgentRun snapshot.

This separation prevents the current overloaded term run_id from mixing an
Evaluation suite with an Agent execution.

A Benchmark Report should group and compare quality, runtime, and cost by exact
Skill version and version matrix. It must be able to answer:

- Did saas_contract_review v1.1 improve risk recall over v1.0?
- Did citation integrity regress for one workflow version?
- Did a knowledge or model change, rather than a Skill change, explain the
  result?
- Were all repeated runs executed with the same frozen Context?

Evaluation should fail closed or mark the case non-comparable when expected and
actual Skill versions differ. It must not rewrite Gold, silently upgrade a
Skill, or combine results across version matrices.

No Evaluation dataset, model, Runner, metric, or report is modified in P3.4.2.

## Version Strategy

At least these dimensions must be frozen per AgentRun:

| Dimension | Required value | Reason |
|---|---|---|
| Skill | skill_id + skill_version | Defines scene review policy |
| Context | skill_context_id + fingerprint | Proves complete resolved policy |
| Workflow | workflow_template + workflow_version | Identifies orchestration semantics |
| Prompt | prompt_version | Separates instruction changes |
| Knowledge | knowledge_version/index manifest ID | Reproduces legal evidence universe |
| Model | provider/model/version or deployment ID | Separates model behavior |
| Code | immutable commit/release identifier | Reproduces validators and adapters |

Contract Evidence index identity should also be correlated when available,
but contract content must not be copied into Skill Context or Trace.

Version rules:

- values are captured before the first Agent node;
- values are immutable for retries;
- no latest aliases are stored as final provenance;
- deprecated Skill versions remain resolvable for historical inspection;
- missing version dimensions are null/unknown, never guessed;
- benchmark comparisons declare which dimensions are held constant.

## Security Boundary

Allowed binding data:

- opaque identifiers;
- version strings;
- workflow/output configuration references;
- content-free fingerprints;
- timestamps and statuses.

Forbidden in Skill Context, AgentRun Skill snapshot, Trace, and Evaluation
binding metadata:

- contract or document text;
- Evidence and legal text;
- user question or Prompt;
- LLM raw output;
- user profile or personal information;
- JWT, API key, password, token, Cookie, or service credential.

Ownership identifiers required by business persistence should remain in their
existing protected domain and must not be copied into SkillWorkflowContext or
public benchmark reports.

Fingerprints must hash canonical approved metadata only. They must not hash
secret or contract content into a field that could become an identifier or
side channel.

## Future Implementation Plan

Nothing below is implemented in P3.4.2.

1. Define typed internal binding interfaces and canonical Context
   serialization; no Runtime integration.
2. Add unit tests for fingerprint stability, mismatch rejection, and version
   freezing.
3. Design an append-only Context/AgentRun persistence boundary and retention
   policy under a separate database review.
4. Bind canonical agent_run_id and Context before Trace start at the trusted
   pre-Runner boundary.
5. Extend root Trace with content-free IDs while preserving node and LLM metric
   behavior.
6. Add Evaluation case-execution linkage and exact version comparability rules.
7. Add historical replay and export tests without re-resolving latest.
8. Perform API compatibility, migration, privacy, and full regression review
   before production activation.

## Runtime Impact

None.

P3.4.2 does not modify AgentRun models, database schema, AgentState,
AgentCoreRunner, Graph, Planner, Reasoner, Verifier, Prompt, Retriever, Legal
RAG, Citation, report, API, Frontend, Evaluation Runner, configuration, or
feature flags. It does not create a migration or call DeepSeek.
