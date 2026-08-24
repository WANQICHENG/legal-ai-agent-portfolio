# Phase N5.2 — Contract Review Skill Execution Framework

## Scope

N5.2 adds a standalone deterministic execution layer for the N5.1 Legal Skill templates. It remains disconnected from Agent Core, the production app/skill executor, APIs, Retrievers, databases and model providers.

Implemented:

- BaseSkillExecutor business interface.
- SkillExecutionContext with bounded Evidence fragments.
- SkillRiskItem and SkillResult output models.
- PaymentReviewExecutor.
- RenewalReviewExecutor.
- BreachReviewExecutor.
- Explicit metadata-to-executor mapping in LegalSkillRegistry.
- LegalSkillExecutionService.
- Deterministic unit tests.

Not implemented:

- Agent Graph or production Skill integration.
- LLM or DeepSeek execution.
- Complex legal conclusions or statutory interpretation.
- Contract or Legal Retriever adapters.
- Skill-specific public API.
- Persistent executor registry.

## Execution architecture

    LegalSkill JSON
      -> Loader and Validator
      -> LegalSkillRegistry metadata

    Explicit Python mapping
      -> Executor type registry

    Evidence fragments
      -> SkillExecutionContext
      -> BaseSkillExecutor
      -> SkillResult

Skill JSON never contains Python module or class names. Mapping is explicit application code and remains separate from metadata.

## Execution models

SkillExecutionContext contains only:

- LegalSkill
- contract_evidence fragments with existing E identifiers and quote fragments
- legal_evidence fragments with existing L identifiers and article metadata/content

It intentionally excludes user_id, document_id, JWT, token, Prompt, user question and complete contract payloads.

SkillResult contains:

- skill_id
- risk_items
- required_evidence
- confidence
- status

Confidence is a deterministic signal-coverage ratio, not a probability, legal assurance or model confidence.

## Basic executors

PaymentReviewExecutor recognizes basic textual signals for payment arrangement, deadline, condition and overdue responsibility.

RenewalReviewExecutor recognizes basic textual signals for automatic renewal, notice period and termination method.

BreachReviewExecutor recognizes basic textual signals for breach responsibility, liquidated damages/compensation and liability limitation.

These are review-routing signals only. They do not determine enforceability, legality, governing law or final legal risk.

## Evidence binding

Every SkillRiskItem must contain at least one Evidence ID. BaseSkillExecutor validates that every returned E/L ID already exists in the supplied Context. Executors cannot allocate new Evidence IDs.

Empty contract evidence fails before execution. A non-empty Context with no matching signal returns status=insufficient_evidence and no risk items.

## Registry integration

LegalSkillRegistry stores Skill metadata and Executor types in separate maps. An executor can only be bound to an already registered Skill, must extend BaseSkillExecutor, and must declare the same skill_id. Duplicate mappings fail explicitly.

## Security

The execution layer performs no logging and has no imports of LLMService, Agent Core, app/skill, Retrievers, vector stores or database clients. It does not read or mutate legal_documents or legal_laws.

## Known limitations

The keyword signals are intentionally simple and are not production legal rules. The framework has no Agent adapter, semantic matching, negation handling, clause structure analysis, cross-clause reasoning, persistence, hot reload or dedicated Evaluation metrics. Agent integration is deferred to N5.3.
