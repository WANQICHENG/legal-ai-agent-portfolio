# P3.2 Legal Skill Model & Registry

## Summary

P3.2 adds a scene-level, versioned Legal Skill Definition Layer under the
existing `legal_skills` package. It is metadata-only: no definition is loaded
by Agent Core, no workflow is executed, and no existing clause-level Skill or
executor is replaced.

The new layer defines three contract-review scenarios:

- `saas_contract_review@v1.0`
- `nda_review@v1.0`
- `service_agreement_review@v1.0`

## Existing Compatibility

The project already has three distinct Skill concepts:

- `app.skill.SkillDefinition` describes external Markdown content used by the
  public Skill boundary.
- `AgentSkillProfile` is an immutable Agent capability policy.
- `legal_skills.LegalSkill` defines clause-level payment, renewal, and breach
  templates with deterministic executors.

P3.2 does not migrate or rename those components. The new
`legal_skills.scene_definition.SkillDefinition` is deliberately isolated in
its own module. Its Registry is not imported by the package root, Graph,
Runner, Planner, Reasoner, Verifier, Retriever, or existing executor service.

Migration required for existing runtime: none.

## SkillDefinition Design

A `SkillDefinition` contains only:

- `skill_id` and immutable `version`
- display metadata
- supported contract types
- review dimensions
- references to risk-taxonomy identifiers
- permitted legal-knowledge scopes
- future workflow-template identifier
- future output-schema identifier
- lifecycle status

`workflow_template` and `output_schema` are identifiers only. They contain
no executable code or Prompt text. The strict JSON Schema rejects unknown
fields and enforces lifecycle values and identifier formats.

## Registry Design

`SkillRegistry` is an in-memory metadata registry keyed by
`(skill_id, version)`. It supports:

- `register(skill)`
- `get(skill_id, version)`
- `list()`
- `exists(skill_id, version=None)`
- `get_for_new_run(skill_id, version)`

An exact duplicate ID/version is rejected without mutation. Multiple versions
of one Skill may coexist so historical runs can keep their pinned definition.
The Registry does not call an Agent, LLM, Retriever, database, or executor.

## Initial Skills

### SaaS Contract Review

Contract types: SaaS, software service, and cloud service agreements.

Review dimensions: payment, SLA, liability, termination, and data protection.

Legal scope: contract law and data protection.

### NDA Review

Contract types: nondisclosure and confidentiality agreements.

Review dimensions: confidentiality, disclosure, IP, and duration.

Legal scope: contract law, confidentiality, and IP.

### Service Agreement Review

Contract types: general and professional service agreements.

Review dimensions: scope, payment, breach, and termination.

Legal scope: contract law.

These definitions establish review scope only. They do not contain detection
rules, legal conclusions, contract text, or workflow execution.

## Version Strategy

Lifecycle values are:

- `DRAFT`: unavailable for a new task.
- `ACTIVE`: eligible for a future new task and offline Evaluation.
- `DEPRECATED`: unavailable for a new task but retained for historical
  reproducibility.

A version uses `v<major>.<minor>`. Publishing a changed definition requires a
new version; an older version must not be overwritten. Runtime activation is
intentionally deferred.

Future reproducibility should pin:

`skill_id + skill_version + prompt_version + model_version + knowledge_version`.

P3.2 does not modify AgentRun or any persistence schema.

## Risk Taxonomy Boundary

A Skill owns:

- contract scenario and supported contract types
- review dimensions
- permitted legal scope
- workflow and output-schema identifiers

Risk Taxonomy owns:

- stable risk-category identifiers
- severity policy
- detection and classification standards

A Skill references multiple risk categories. A risk is not a Skill, and the
same risk category may be referenced by multiple Skills.

## Evaluation Compatibility

Future Gold Cases may add:

```json
{
  "skill_id": "nda_review",
  "skill_version": "v1.0"
}
```

A future benchmark can resolve that exact definition before execution and
report results against the pinned version. P3.2 does not modify Evaluation
models, datasets, scoring, Runner, or reports.

## Security Boundary

Skill definitions permit only configuration metadata. They exclude contract
content, user data, Prompt text, credentials, JWTs, API keys, and model output.
The loader requires an exact field set and rejects unsupported properties.

## Limitations

- Definitions are not connected to Agent Runtime.
- Workflow templates and output schemas are identifiers, not implementations.
- Risk taxonomy identifiers are references; no new taxonomy service or
  severity policy is introduced.
- Lifecycle policy is enforced by the standalone Registry only and is not yet
  connected to task creation.
- No automatic contract-type or Skill classification exists.
