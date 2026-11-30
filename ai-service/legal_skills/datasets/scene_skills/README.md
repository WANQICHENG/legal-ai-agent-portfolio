# Scene-level Legal Skill Definitions

These JSON files are versioned metadata for contract-review scenarios. They
define contract types, review dimensions, risk-taxonomy references, permitted
legal scopes, and identifiers for a future workflow and output schema.

They are not imported by Agent Core, are not executable, and contain no Prompt,
contract content, customer data, credentials, or model output.

Lifecycle policy:

- `DRAFT`: definition work in progress; unavailable to a new task.
- `ACTIVE`: eligible for a future new task and offline Evaluation.
- `DEPRECATED`: unavailable to a new task; retained for historical run
  reproducibility.

A registry key is `skill_id + version`. Publishing a new version must not
overwrite a historical definition. Future Gold Cases may pin both
`skill_id` and `skill_version`; no runtime binding is implemented in P3.2.
