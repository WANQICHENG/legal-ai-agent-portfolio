# Phase N5.1 — Legal Skill Layer Foundation

## Scope

N5.1 creates an isolated, declarative Legal Skill configuration framework. It does not connect Skill templates to Agent Core, the existing production app/skill executor, any Retriever, Prompt, model or API.

Implemented:

- Pure LegalSkill data model.
- Dependency-free JSON Schema declaration.
- Strict Validator with explicit failure and no automatic repair.
- JSON Loader for local templates.
- Independent in-memory LegalSkillRegistry.
- Three sample-only workflow templates.
- Deterministic unit tests.

Not implemented:

- Executable contract risk rules.
- Agent Runtime or production Skill registration.
- Prompt generation or LLM invocation.
- Retriever or Citation integration.
- Skill-specific Evaluation metrics.
- External Skill download or synchronization.

## Package layout

    legal_skills/
      models.py
      schema.py
      validator.py
      loader.py
      registry.py
      datasets/
        payment_review.json
        renewal_review.json
        breach_review.json
      skills/
        README.md

The package does not import app.agent_core, app.skill, LLMService, contract RAG or legal RAG.

## LegalSkill model

Each template declares:

- skill_id
- name
- description
- category
- version
- status
- risk_dimensions
- analysis_steps
- required_evidence
- output_schema
- sample_only

The model contains no execution callback, Agent node, Prompt, legal conclusion or user-scoped data.

## Validation

Validation fails explicitly for:

- missing or unsupported fields;
- blank IDs, names or categories;
- versions outside major.minor or major.minor.patch;
- status outside active/inactive;
- invalid or duplicate array entries;
- malformed output schema;
- output schemas containing runtime-sensitive fields;
- duplicate skill_id registration.

Input values are not silently trimmed, filled or repaired.

## Sample templates

The payment, renewal and breach templates define only generic review goals, evidence categories and result shapes. They contain no statute text, legal holdings, contract language or customer data and are all marked sample_only=true.

## Future integration boundary

A future phase may bind an explicitly approved skill_id/version to Agent planning and Evaluation cases. That phase must define activation policy, legal review, version pinning, prompt boundaries and regression tests. N5.1 performs no such binding.

## Security

Skill data contains no document_id, user_id, JWT, API key, service token, Prompt, model output, contract text or legal article corpus. It neither reads nor writes legal_documents or legal_laws.

## Known limitations

The templates are configuration examples, not legal capabilities. Registry state is process-local and intentionally has no persistence, hot reload, dependency resolution, version migration or production activation behavior.
