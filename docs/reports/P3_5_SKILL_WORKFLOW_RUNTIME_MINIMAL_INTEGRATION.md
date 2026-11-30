# P3.5 Skill Workflow Runtime Minimal Integration

## Summary

P3.5 adds a content-free runtime metadata boundary between the existing
`SkillWorkflowContext` and `AgentCoreRunner`. It does not execute a scene
Skill and does not alter Agent inference, graph routing, or report output.

## Runtime Integration Point

The integration point is the keyword-only, optional
`execution_context` argument on `AgentCoreRunner.run()`. Existing callers
that omit it continue to obtain the run ID from the existing runner factory.
Callers that provide it bind the frozen request ID and safe Skill identifiers
to that run before the existing state and graph are created.

The execution context is deliberately not copied into `AgentState` and is not
included in graph input.

## AgentExecutionContext

`AgentExecutionContext` is an immutable metadata snapshot containing:

- request ID
- Skill context ID
- Skill ID and version
- workflow template and optional workflow version
- creation time

It contains no contract, evidence, prompt, model output, user credential, or
API credential data.

## SkillRuntimeAdapter

`SkillRuntimeAdapter` accepts only a validated `SkillWorkflowContext`. It
copies safe metadata, generates a request ID, and derives a stable
content-independent context fingerprint. It does not select a Skill, call an
Agent, invoke an LLM, or execute a workflow.

Invalid input fails closed with `INVALID_SKILL_CONTEXT`. Unknown Skill and
version errors remain the responsibility of the existing `SkillResolver`.

## Backward Compatibility

The legacy runner path remains available without any new required argument.
The graph receives the same `AgentState` shape and the public
`VerifiedAgentResult` remains unchanged.

## Trace Metadata

The internal `TraceContext` interface now exposes optional
`skill_context_id`, `skill_id`, and `skill_version` fields. Runner
lifecycle logging emits only those identifiers plus the run ID. No node trace,
Agent state, API response, or database schema was changed.

## Tests

Tests cover:

- Skill context to runtime context conversion
- immutable metadata snapshots
- fail-closed unknown and invalid Skill handling
- legacy runner compatibility without a Skill context
- safe metadata binding without graph-input changes
- sensitive-field exclusion from context and logs

## Security Boundary

Only identifiers, versions, workflow references, and timestamps cross the
adapter. Contract text, evidence, prompts, model output, JWTs, secrets, and API
keys are excluded by construction and verified by tests.

## Runtime Impact

The only runtime change is an optional metadata parameter and safe identifier
logging at the runner boundary. Planner, Collector, Reasoner, Verifier, Graph,
retrieval, citation, report generation, and Agent output behavior are
unchanged.

## Limitations

- No API or task flow currently resolves and supplies a scene Skill context.
- Scene Skill definitions still do not execute workflow logic.
- Trace metadata is an internal in-memory/interface hook; it is not persisted.
- Workflow version remains optional until a dedicated workflow version source
  is implemented.
