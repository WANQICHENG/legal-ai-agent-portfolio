# P3.7 Professional Legal Skill Behavior

## Summary

P3.7 upgrades the three existing scene-level Skills from passive metadata to
immutable professional behavior configuration consumed by the existing bounded
Agent Runtime. The selected `skill_id + skill_version` now deterministically
changes contract retrieval topics, Legal Knowledge scope, risk taxonomy, and
recommendation focus without adding a Skill, workflow engine, Graph node,
public API, or automatic Skill selection.

Professional behavior configuration is active. This phase does not claim an
improvement in live DeepSeek or production legal accuracy.

## Previous Limitation

Before P3.7, the path ended at runtime identifiers:

`SkillDefinition -> SkillResolver -> SkillWorkflowContext -> SkillRuntimeAdapter -> AgentExecutionContext`

`AgentCoreRunner` used the context request ID and logged safe Skill identifiers,
but the Scene Skill did not change evidence retrieval, legal retrieval,
reasoning scope, recommendations, or final behavior. P3.6 correctly recorded
`Agent Behavior Changed: NO`.

## Architecture

The P3.7 path is:

`SkillDefinition -> ProfessionalSkillPolicyRegistry -> SkillResolver -> SkillWorkflowContext -> SkillRuntimeAdapter -> AgentExecutionContext -> AgentProfessionalPolicy -> existing AgentCoreRunner`

Existing nodes consume only the minimal trusted policy fields:

- Evidence Collector: `contract_retrieval_scope`.
- Legal Retrieval: `review_dimensions` and `legal_retrieval_scope`.
- Legal Reasoner: `review_dimensions`, `risk_taxonomy`,
  `required_review_topics`, `recommendation_policy`, and legal scope.

The Agent Graph, retry routing, tool budgets, Evidence models, Citation builders,
Verifier, report adapter, and public schemas are unchanged.

## ProfessionalSkillPolicy

`ProfessionalSkillPolicy` is a frozen dataclass owned by a fail-closed Registry
keyed by exact `skill_id + skill_version`. It contains:

- review dimensions;
- risk taxonomy;
- contract retrieval scope identifiers;
- Legal Knowledge scope identifiers;
- required review topics;
- recommendation policy identifiers;
- policy version; and
- an explicit allowance to report insufficient legal basis.

The Resolver rejects an active Scene Skill whose policy is absent or does not
match the definition. The Runner re-resolves the policy from the default
Registry and requires exact equality before creating the internal frozen
`AgentProfessionalPolicy`. An LLM cannot create, select, replace, or expand the
policy.

## SaaS Review Policy

`saas_contract_review:v1.0`, policy `1.0`, covers:

- payment, SLA, automatic renewal, service suspension, liability, indemnity;
- intellectual property, data protection, termination and data exit; and
- dispute resolution.

Contract retrieval focuses on payment terms, service levels/credits,
renewal/suspension, liability/indemnity, IP/data, and termination/data exit.
Legal retrieval is limited to the currently indexed Civil Code, Personal
Information Protection Law, and Data Security Law. Recommendation focus covers
SLA clarity, service credits, liability caps, data-incident responsibility,
and termination/data exit.

The policy does not claim that the current 16 selected articles cover every
SaaS legal issue. Missing reliable legal support remains legal-basis
insufficient.

## NDA Review Policy

`nda_review:v1.0`, policy `1.0`, covers:

- definition of Confidential Information and confidentiality obligations;
- permitted use/disclosure and exceptions;
- intellectual property, duration, return/destruction;
- breach, remedies, and dispute resolution.

Contract retrieval focuses on definition, permitted use/disclosure, exceptions,
IP, duration, return/destruction, breach/remedies, and disputes. Legal retrieval
is limited to the Civil Code and Personal Information Protection Law currently
present in the verified index. The policy does not invent an NDA-specific law
or imply that one exists in the local knowledge base.

Recommendation focus covers definition precision, permitted disclosure,
confidentiality duration, return/destruction, and remedies.

## Service Agreement Review Policy

`service_agreement_review:v1.0`, policy `1.0`, covers:

- scope, delivery, acceptance, payment, and change control;
- breach, liability, indemnity, intellectual property;
- termination and dispute resolution.

Contract retrieval focuses on scope/deliverables, acceptance/payment triggers,
change control, breach/liability, indemnity/IP, and termination/disputes. Legal
retrieval is limited to the Civil Code. Recommendation focus covers precise
scope/deliverables, acceptance standards, payment triggers, change control,
and breach/termination mechanisms.

## Runtime Integration

`SkillWorkflowContext` now contains the matching immutable policy.
`SkillRuntimeAdapter` fingerprints that policy and binds it to the existing
`AgentExecutionContext`. `AgentCoreRunner` verifies Registry ownership and
copies only safe structured fields into `AgentRuntimeContext`.

No full workflow context is added as a separate `AgentState` field. The existing
trusted runtime object carries the minimal frozen configuration. Existing runs
without an execution context retain the generic baseline/fallback behavior.
There is no automatic contract classification and no Planner/LLM Skill
selection.

## Evidence / Legal Retrieval Impact

The Evidence Collector preserves all existing Planner calls and appends
policy-owned topic searches subject to the unchanged global tool/evidence
budgets. Query text is fixed by trusted scope identifiers; it never contains
hard-coded contract text. The existing `ContractEvidenceSearchTool` continues
to inject the authenticated `user_id` and current `document_id`, so the policy
cannot change ownership or document scope.

The Legal Retrieval node maps policy legal-scope identifiers to exact verified
law names and supplies an optional Chroma `law_name` filter to the existing
`legal_laws` Retriever. Category remains `contract`, status remains `active`,
and Retriever-owned metadata/provenance are unchanged. A Scene Skill cannot
supply a law name, article number, article content, or Citation.

## Evaluation

A separate sample-only dataset contains nine deterministic cases: three SaaS,
three NDA, and three Service Agreement cases. It checks expected dimensions,
excluded cross-scene dimensions, and exact Legal Knowledge scope.

Result: 9/9 passed; configuration accuracy 1.0.

This validates active professional behavior configuration and dataset wiring.
It is not a measurement of live model quality or legal accuracy.

Existing deterministic modes also passed without Gold/scoring changes:

- `legal`: 6 cases; positive metrics 1.0; unsupported claim rate 0.0.
- `legal-retrieval`: 10 cases; recall/law/version/source metrics 1.0;
  wrong-law rate 0.2.
- `legal-agent`: 4 cases; positive metrics 1.0; wrong-authority and
  unsupported-claim rates 0.0.
- `skill`: 3 legacy clause-Skill cases; all scores 1.0.

## Tests

Focused policy, Resolver, Runtime, Evidence retrieval, Legal retrieval,
Reasoner, Citation, and Provenance regression:

- 83 passed, 2 subtests passed.

Full AI Service regression:

- exact `venv/bin/pytest -q` was blocked before collection by the host's known
  global-capture temporary-file failure;
- complete rerun with capture disabled: 469 passed, 23 subtests passed;
- failures: 0; errors: 0.

## Security

The policy and safe logs contain only Skill/policy identifiers, versions,
dimension/taxonomy/legal-scope identifiers, and counts. They exclude contract
text, Evidence quote, legal full text, Prompt, raw model output, JWT, token,
password, user data, law article numbers, and Citation identifiers.

The policy cannot forge E/L/LC identifiers. Contract Evidence remains
Retriever-owned and scoped. Legal Citation continues to be built and validated
from Retriever-owned Legal Evidence. Verifier standards are unchanged.

## Known Limitations

- The verified Legal Knowledge base remains limited to 3 documents and 16
  selected articles; legal-basis insufficiency is expected for uncovered issues.
- Professional configuration changes retrieval and reasoning constraints, but
  the 9-case evaluation is deterministic and does not measure live DeepSeek
  performance.
- `OTHER_RELEVANT_RISK` preserves an obvious Evidence-grounded risk outside the
  scene taxonomy; it does not authorize taxonomy expansion or ungrounded claims.
- Generic review remains the existing baseline/fallback behavior.
- Review Mode/perspective, multi-turn, HITL, UI, dashboard, and additional Scene
  Skills remain out of scope.
