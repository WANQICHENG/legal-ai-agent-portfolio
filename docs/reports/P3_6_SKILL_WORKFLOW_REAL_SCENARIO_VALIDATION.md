# P3.6 Skill Workflow Real Scenario Validation

## Summary

P3.6 validates that all three existing scene-level Skills can be resolved,
adapted, and bound to the existing Agent runner without changing Agent
inference or output. Validation uses synthetic scenario fixtures, the real
compiled Agent Graph, deterministic mock LLM responses, and isolated fake
contract/legal retrievers. No DeepSeek or external service is called.

## Runtime Validation Flow

The validated path is:

`SkillRegistry -> SkillResolver -> SkillWorkflowContext ->
SkillRuntimeAdapter -> AgentExecutionContext -> AgentCoreRunner ->
existing Agent Graph`

The optional execution context binds the run ID and logs only the Skill context
ID, Skill ID, and Skill version. It is not added to AgentState, graph input,
prompts, evidence, or public reports.

The internal `TraceContext` interface can represent the three Skill
identifiers. The current `AgentRunTrace` store continues to record the
context-bound run ID and node lifecycle, but does not persist the Skill fields.

## SaaS Skill Validation

- Skill: `saas_contract_review:v1.0`
- Fixture: `synthetic_saas_agreement.pdf`
- Coverage fixture: payment, liability, termination
- Resolver and runtime adapter: PASS
- Existing graph execution: PASS
- Contract evidence and legal citation: PASS
- Baseline/injected report equality: PASS

## NDA Skill Validation

- Skill: `nda_review:v1.0`
- Fixture: `synthetic_nda.pdf`
- Coverage fixture: confidentiality, intellectual property
- Resolver and runtime adapter: PASS
- Existing graph execution: PASS
- Contract evidence and legal citation: PASS
- Baseline/injected report equality: PASS

## Service Skill Validation

- Skill: `service_agreement_review:v1.0`
- Fixture: `synthetic_service_agreement.pdf`
- Coverage fixture: breach, termination
- Resolver and runtime adapter: PASS
- Existing graph execution: PASS
- Contract evidence and legal citation: PASS
- Baseline/injected report equality: PASS

## Agent Behavior Comparison

For every scenario, the same deterministic Agent request is executed once on
the legacy path and once with scene Skill metadata. The complete
`VerifiedAgentResult` and adapted `LegalRiskReport` payloads must be exactly
equal. The validation also confirms the existing public report field set and
does not add Skill metadata to Agent output.

## Evidence/Citation Validation

Each injected run validates:

- contract document scope, filename, page, chunk index, and quote
- `E1` contract evidence binding
- `L1` legal evidence binding
- deterministic `LC1` legal citation
- legal article ID, version, source URL, and content hash provenance
- legal report sources remain separated into contract and legal types
- legal article content is excluded from report citation metadata

## Evaluation Compatibility

A future Gold Case can represent the exact Skill version using:

```json
{
  "case_id": "saas_payment_001",
  "skill_id": "saas_contract_review",
  "skill_version": "v1.0"
}
```

This allows a future Evaluation adapter to resolve the same immutable Skill
version before invoking the Runner. P3.6 does not modify Evaluation models,
metrics, datasets, or runners.

## Security Audit

Runtime context, Trace interfaces, and captured logs were checked for contract
content, document text, evidence quotes, prompts, model output, API keys, and
JWTs. Only safe identifiers, versions, run/context IDs, timings, and counts are
recorded.

## Test Results

The dedicated P3.6 tests execute all three scenarios through the existing
compiled Graph and compare legacy/injected outputs. The full AI Service suite
is also executed as regression verification.

## Limitations

- Scenario fixtures are synthetic in-memory records, not uploaded PDFs.
- LLM responses and retrievers are deterministic test doubles; DeepSeek and
  production Chroma are not called.
- Scene Skill metadata does not yet alter or execute a workflow.
- Skill fields are not persisted in `AgentRunTrace`, a database, or reports.
- This phase validates non-regression, not scene-specific review quality.
