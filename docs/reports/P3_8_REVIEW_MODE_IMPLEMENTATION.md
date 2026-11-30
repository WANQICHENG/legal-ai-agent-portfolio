# P3.8 Review Mode Implementation

## Summary

P3.8 adds a standalone, versioned Review Mode layer above the existing scene
Skill professional policy and below the existing Agent Runtime. It implements
five modes: `comprehensive:v1.0`, `party_a:v1.0`, `party_b:v1.0`,
`clause_focused:v1.0`, and `custom:v1.0`.

This phase changes internal AI configuration and runtime behavior only. It does
not change the frontend, Spring backend, public API, database, Agent Graph,
Citation Builder, Verifier, or feature flags.

## Architecture

The trusted internal path is:

```text
Explicit Scene Skill selection -> ProfessionalSkillPolicy
Explicit Review Mode selection -> ReviewModeResolver
Optional bounded focus/custom input
                    |
                    v
          immutable ReviewExecutionPolicy
                    |
                    v
 SkillRuntimeAdapter -> AgentExecutionContext -> AgentCoreRunner
                    |
                    v
       existing Evidence / Legal Retrieval / Reasoner nodes
```

The Review Mode Registry is configuration-only and cannot execute an Agent.
The Runner reconstructs the registered composition and rejects a supplied
policy if it differs from the trusted result.

## Review Mode Model

`ReviewModeDefinition`, `ResolvedReviewMode`, and `ReviewExecutionPolicy` are
frozen dataclasses. Definitions contain mode identity/version, perspective,
scope behavior, recommendation constraints, input requirements, and active
status. Resolution is explicit and fail-closed with stable error codes.

Scene Skill identity and Review Mode identity remain independent. No combined
Skill identifiers or automatic contract/mode classification were added.

## Comprehensive Review

Comprehensive Review uses the neutral perspective and preserves every review
dimension, risk category, contract retrieval scope, legal scope, and authorized
recommendation category from the selected professional Skill policy.

## Party A Review

Party A Review preserves all Skill dimensions and all evidence acquisition
scope. It sets the trusted perspective to `party_a` and supplies the structured
recommendation constraints `protect_party_a_benefits` and
`reduce_party_a_risk_exposure`.

The perspective may affect risk interpretation, severity consideration, and
recommendation wording. It cannot change contract facts, Evidence IDs, legal
Evidence, or Citation construction.

## Party B Review

Party B Review preserves all Skill dimensions and evidence acquisition scope.
It sets the perspective to `party_b` and supplies the distinct constraints
`control_party_b_liability` and
`preserve_party_b_operational_flexibility`.

Deterministic mock tests use the same document, Evidence, legal Evidence, and
Skill for Party A and Party B. Evidence IDs and citations remain identical,
while risk interpretation and recommendations are observably different.

## Clause Focused Review

Clause Focused Review requires at least one explicit `focus_dimensions` value.
The resolver rejects an empty selection with `FOCUS_DIMENSIONS_REQUIRED` and a
dimension outside the selected Scene Skill with `INVALID_FOCUS_DIMENSION`.

Its effective dimensions are exactly the selected dimensions intersected with
the Skill-owned scope. Contract retrieval topics and Reasoner risk categories
are narrowed deterministically. The Skill legal scope is never changed.

## Custom Review

Custom Review accepts 1 to 8 structured topic strings. Each string is limited
to 120 characters and total normalized content is limited to 600 characters.
Empty, duplicate, invalid, or oversized values fail closed.

A small deterministic alias table maps recognized topics only to dimensions
already authorized by the Scene Skill. Unmapped topics remain user-controlled
scope and produce no new effective dimension. In the Reasoner context they are
explicitly labeled untrusted user scope and cannot override system safety,
Evidence, legal provenance, Citation, risk taxonomy, or verification rules.

## Skill / Mode Composition

Composition is deterministic:

- Comprehensive, Party A, and Party B retain all Skill dimensions.
- Clause Focused uses only explicit, Skill-authorized focus dimensions.
- Custom uses only deterministically mapped, Skill-authorized dimensions.
- Effective risk taxonomy and contract retrieval scope are derived by
  filtering trusted Skill configuration.
- Legal scope and authorized recommendation categories are copied exactly from
  the Skill policy and cannot be expanded by Review Mode.

## Runtime Impact

The runtime context now carries both the base `ProfessionalSkillPolicy` and the
composed `ReviewExecutionPolicy`. The existing Graph is unchanged.

Evidence Collector consumes the composed contract retrieval scope. Legal
Retriever consumes effective dimensions but retains the Skill-owned legal
scope. Legal Reasoner consumes structured perspective, effective dimensions,
recommendation constraints, and bounded custom scope. Candidate risk category
validation uses the effective taxonomy.

## Evidence / Citation Safety

Party A and Party B produce the same contract retrieval scope. Review Mode has
no fields for Evidence content, Evidence IDs, Citation IDs, legal source URL,
legal content hash, or provenance metadata.

The Citation Builder and Verifier were not modified. Existing Citation,
provenance, legal knowledge, contract Evidence, and Skill Runtime tests passed.
The Runner also rejects a composed policy whose legal scope or other derived
fields differ from the registered deterministic composition.

## Evaluation

`evaluation/review_mode_eval.py` evaluates 14 sample-only deterministic cases.
The result is:

- Mode Resolution Accuracy: `1.0`
- Focus Scope Accuracy: `1.0`
- Perspective Accuracy: `1.0`
- Unauthorized Scope Rate: `0.0`

These metrics validate Review Mode configuration and runtime policy behavior.
They do not measure or claim real legal-review accuracy.

All existing evaluations also passed without changing old Gold data. The legal
retrieval fixture continues to report its existing `wrong_law_rate` of `0.2`.

## Tests

- P3.8 Review Mode tests: `21 passed`.
- Citation/provenance/legal knowledge/contract Evidence/Skill Runtime focused
  regression: `240 passed, 9 subtests passed`.
- Full AI regression: `490 passed, 23 subtests passed`, zero failures/errors.
- The exact `venv/bin/pytest -q` command hit the known host capture temporary
  file `FileNotFoundError` before collection; the permitted
  `venv/bin/pytest -q -s` fallback completed successfully.
- Existing legal, legal-retrieval, legal-agent, skill, and P3.7 scene behavior
  evaluations passed.

## Security

Runtime/trace logging includes only Review Mode ID, perspective, effective
dimension identifiers, and custom topic count. It does not log custom topic
text, contract text, Evidence quotes, legal full text, prompts, raw model
output, JWTs, passwords, or tokens.

Custom topics remain explicitly untrusted. No mode may supply or override
Evidence, Citation, legal provenance, system safety, or Verifier policy.

## Limitations

- Review Mode is internal-only in P3.8; no API or UI selection exists yet.
- Mode selection and Scene Skill selection must be supplied explicitly by a
  trusted caller; no automatic or LLM classification is implemented.
- Custom topic mapping is intentionally small and deterministic. Unmapped
  topics do not expand active Skill dimensions.
- Perspective behavior is validated with deterministic mocks and structured
  policy constraints, not production legal-quality benchmarks.
- Multi-turn interaction, HITL, and automatic party-role inference remain out
  of scope.
