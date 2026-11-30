# P3.4.1 Skill Resolver Implementation

## Summary

P3.4.1 implements a standalone, deterministic boundary that converts an
explicit scene-level Skill ID and version into an immutable
SkillWorkflowContext.

The implementation is not imported by Agent Core and is not connected to the
Graph, Runner, State, API, task creation, Retriever, Prompt, or Evaluation.
It performs no contract classification, Skill execution, LLM call, retrieval,
or external I/O.

## Existing Registry Usage

The Resolver reuses the P3.2 SkillRegistry without modification:

- exists(skill_id) distinguishes an unknown Skill.
- get(skill_id, version) resolves an exact version.
- SkillStatus determines whether the version is ACTIVE.
- Registry-owned SkillDefinition metadata is copied into the Context.

No second Registry, automatic latest-version lookup, or runtime executor
mapping was introduced.

## SkillWorkflowContext

SkillWorkflowContext is a frozen, slotted dataclass containing:

- skill_id
- skill_version
- skill_name
- contract_types
- review_dimensions
- risk_taxonomy
- legal_scope
- workflow_template
- output_schema
- timezone-aware created_at

Collection fields are immutable tuples. The Context copies values from the
registered SkillDefinition and does not retain a mutable Registry reference.

workflow_template and output_schema remain identifiers only. The Context cannot
execute them.

## Resolver Design

SkillResolver receives an existing SkillRegistry and an optional clock. The
clock injection makes created_at deterministic in tests.

The supported flow is:

    explicit skill_id + explicit skill_version
      -> normalize selection
      -> verify Skill exists
      -> verify exact version exists
      -> require ACTIVE status
      -> validate required definition collections
      -> copy immutable Context

The convenience resolve_skill function delegates to the same Resolver. There
is no content-based or LLM-based selection path.

## Validation Rules

Resolution requires:

1. a non-blank registered skill_id;
2. a non-blank exact skill_version;
3. an existing ID/version pair;
4. ACTIVE lifecycle status;
5. non-empty contract types, review dimensions, risk taxonomy, and legal scope;
6. a structurally valid, timezone-aware Context.

All policy fields are copied from the Registry. Callers cannot supply review
dimensions, taxonomy IDs, legal scope, workflow template, or output schema.

## Failure Handling

All resolution failures use SkillResolutionError with one stable code:

| Code | Meaning |
|---|---|
| SKILL_NOT_FOUND | The explicit Skill ID is absent |
| SKILL_VERSION_NOT_FOUND | The Skill exists but the exact version is absent |
| SKILL_NOT_ACTIVE | The version is DRAFT or DEPRECATED |
| INVALID_SKILL_DEFINITION | Registered metadata cannot form a valid Context |

The Resolver fails closed. It does not select a fallback Skill, choose a latest
version, repair metadata, inspect contract content, or call an LLM. Error
messages contain only the stable code.

## Security Boundary

Context and errors exclude:

- contract or document content
- Evidence
- Prompt
- model output
- API keys, JWTs, tokens, and user secrets
- user or document identifiers

Allowed data is limited to versioned Skill metadata and a creation timestamp.

## Tests

Unit tests cover:

- resolution of all three initial scene Skills;
- exact metadata copying for SaaS Review;
- unknown Skill;
- unknown version;
- Draft and Deprecated rejection;
- incomplete definition rejection;
- immutable Context;
- sensitive-field exclusion;
- deterministic timestamp injection.

Evaluation was not modified. A future Gold Case can bind skill_id and
skill_version directly to this deterministic Resolver.

## Runtime Impact

None. The modules have no import or call path from Agent Core, the public Skill
executor, Backend, API, or Frontend. Existing clause-level Skills remain
unchanged.

## Limitations

- Resolver accepts only explicit ID/version selection.
- It does not validate a selected contract type because task metadata is not
  part of P3.4.1 input.
- It is not connected to task persistence, Agent State, Trace, or Evaluation.
- Deprecated versions remain readable directly from Registry for historical
  tooling, but Resolver rejects them for new Context creation.
- No automatic classification or workflow execution exists.
