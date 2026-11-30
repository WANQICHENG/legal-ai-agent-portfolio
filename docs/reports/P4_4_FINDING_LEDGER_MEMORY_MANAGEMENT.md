# P4_4_FINDING_LEDGER_MEMORY_MANAGEMENT

## A. P4.3 Integration Plan

Repository audit confirmed the P4.3 durable and runtime chain:

```text
Conversation
    |
ConversationTurn (USER / ASSISTANT)
    |
agent_run_id
    |
final verified LegalRiskReport
```

P4.4 extends it additively:

```text
Conversation
    |
ASSISTANT source Turn
    |
AgentRun identifier
    |
Finding Ledger (verified projection only)
    |
FindingMemoryBuilder
    |
typed FindingMemoryContext
    |
AgentExecutionContext
```

The trusted Finding creation boundary is the final `LegalRiskReport` returned by the existing Agent runtime. That report is produced only after the current Verifier, evidence binding, legal-citation validation, and report adapter. P4.4 does not accept Reasoner candidates, verifier scratch state, raw completions, or arbitrary report-shaped browser input.

The Backend owns durable Finding persistence. The AI Service owns validation of the safe Finding memory schema and its optional binding to a fresh immutable `AgentExecutionContext`.

## B. Finding Ledger Model

The additive `FindingLedgerEntity` contains:

- `finding_id`
- `conversation_id`
- `source_turn_id`
- `agent_run_id`
- `risk_category`
- `severity`
- `title`
- `status`
- `evidence_ids`
- `legal_citation_ids`
- `verification_status`
- `created_at`
- `updated_at`

Despite the requested column names, the stored arrays contain scoped references rather than unsafe bare run-local identifiers:

- Contract evidence: immutable document/chunk/page locator such as `doc-1#chunk=7#page=2`; evidence quotes are not stored in the ledger.
- Legal citation: run-scoped reference such as `<agent_run_id>:LC1`; the `agent_run_id` column supplies the source execution boundary.

Finding lifecycle:

- `DISCOVERED -> VERIFIED | REJECTED`
- `VERIFIED -> CONFIRMED | SUPERSEDED | REJECTED`
- `CONFIRMED -> SUPERSEDED | REJECTED`
- `SUPERSEDED` and `REJECTED` are terminal

Only `VERIFIED` and `CONFIRMED` are reusable. `FindingService` creates ledger rows directly as `VERIFIED` because its only accepted input is `VerifiedFindingResult`. It has no method accepting discovered Reasoner output.

## C. Repository and Service

### FindingRepository

Implemented responsibilities:

- `create`
- conversation-scoped `get`
- `listByConversation`
- `listVerified`
- state update
- `supersede`

The default list query applies an explicit database predicate for `VERIFIED` and `CONFIRMED`. It never returns `DISCOVERED`, `REJECTED`, or `SUPERSEDED` into the memory path.

### FindingService

Implemented responsibilities:

- accept a typed `VerifiedFindingResult` only;
- atomically append the final assistant turn and its verified Finding rows;
- bind each Finding to Conversation, source Turn, and Agent run;
- enforce forward-only state transitions;
- authorize list/status operations through the owned Conversation;
- generate a bounded non-reasoning Finding summary from category, severity, and status.

`VerifiedReportFindingAdapter` extracts only clause title, category, severity, evidence locators, and legal citation references from the final verified report. It deliberately drops:

- risk explanation;
- recommendation/suggestion;
- evidence quote;
- report summary;
- model/provider payload metadata.

Assistant-turn append, sequence advance, and Finding inserts occur in the same post-Agent transaction. A Finding persistence failure rolls back the assistant turn and sequence allocation rather than committing a partial ledger projection.

## D. Memory Context Builder

`FindingMemoryBuilder` queries only reusable ledger rows and produces:

```json
{
  "verified_findings": [
    {
      "finding_id": "opaque UUID",
      "risk_category": "PAYMENT_RISK",
      "severity": "high",
      "status": "CONFIRMED",
      "evidence_references": ["doc-1#chunk=7#page=2"],
      "legal_citation_references": ["agent-run-id:LC1"]
    }
  ]
}
```

Ordering is stable by creation time and Finding ID. This makes a bounded ordinal reference such as “the third risk” resolvable against the current reusable set without loading the full transcript.

Backend and AI schemas allow only:

- Finding ID;
- risk category;
- severity;
- `VERIFIED` or `CONFIRMED` status;
- evidence references;
- citation references.

They exclude title, explanation, recommendation, Prompt, history, raw completion, hidden reasoning, model output, and Agent state. AI validation caps the ledger projection at 50 findings and 20 evidence/citation references per finding.

## E. Agent Runtime Boundary

For every new conversation message:

1. Backend restores the owned Conversation.
2. `FindingMemoryBuilder` creates a filtered typed memory context.
3. Backend sends current user message, pinned Skill/Review metadata, and filtered Finding memory to the internal Conversation endpoint.
4. AI validates the Finding schema and rejects unknown fields or non-reusable statuses.
5. `ConversationRuntimeAdapter` restores the existing Skill context and attaches Finding memory to the new immutable `AgentExecutionContext`.
6. Existing `SkillExecutor` and `AgentCoreRunner` execute normally.

The Finding context is intentionally not copied into `AgentState`. `AgentCoreRunner`, Agent Graph, Planner, Reasoner, Verifier, and Prompt do not read it. Therefore P4.4 establishes a safe external-memory and execution-boundary contract; it does not silently add LLM conversational memory. Any future semantic use must have a separately reviewed typed adapter and cannot bypass the current prohibition on history/Prompt injection.

## F. Multi-turn Validation

Deterministic mock scenarios cover:

### Turn 1

- final verified report contains a Payment Risk;
- adapter discards Reasoner explanation, suggestion, and evidence quote;
- Finding is stored as `VERIFIED`, bound to assistant Turn and Agent run.

### Turn 2

- user asks “继续分析第三个风险”;
- the ordered third reusable Finding is restored as structured `PAYMENT_RISK` memory;
- only status and evidence/citation references reach `AgentExecutionContext`;
- no prior Reasoner explanation or conversation history is restored.

### Turn 3 design

- user asks whether the risk requires modification;
- future orchestration resolves the referenced `finding_id` from the verified set;
- existing evidence/citation references must be revalidated before any new recommendation is accepted;
- current P4.4 does not inject that Finding into Graph/Prompt and does not claim real-model semantic continuation.

Runtime validation:

- Mock Conversation -> Finding Memory -> AgentExecutionContext -> Runner: **PASS**.
- Finding memory absent from Runner-created AgentState: **PASS**.
- Real DeepSeek: **NOT RUN (prohibited)**.

## G. Memory Safety and Isolation

Persistence allowlist:

- category and severity;
- lifecycle/verification status;
- scoped evidence and citation references;
- Conversation, source Turn, and Agent run identifiers;
- bounded title in the durable ledger only.

Persistence denylist:

- Prompt and entire conversation history;
- chain-of-thought and hidden reasoning;
- raw completion/provider response;
- Reasoner candidate or unsupported model judgment;
- evidence quote/full contract text;
- recommendation explanation;
- serialized `AgentState` or graph checkpoint;
- credentials, JWT, tokens, cookies, and API keys.

Isolation rules:

- Finding lookup always includes `conversation_id`.
- user-facing Finding service operations first authorize the Conversation owner.
- memory queries use the current Conversation ID only.
- Assistant source Turn and Finding both reference the same Conversation and run.
- unknown AI request fields are rejected by Pydantic `extra="forbid"`.
- non-verified statuses are rejected at both repository selection and AI validation boundaries.

## H. Evaluation Extension Design

No Evaluation Runner, Gold data, score, threshold, or taxonomy was modified. A future Multi-turn Memory evaluation should add finite scenarios and these independent metrics:

1. **Finding Retention**: Turn 2 resolves the intended verified Finding from Turn 1.
2. **Finding Consistency**: confirmed category/severity/status are not silently mutated.
3. **Memory Hallucination**: response does not reference a Finding absent from the reusable ledger.
4. **Citation Continuity**: reused citations remain bound to the original run and pass current citation validation.
5. **Cross-Conversation Isolation**: Conversation A cannot query or receive Conversation B findings.

Additional failure cases should cover superseded/rejected exclusion, ambiguous ordinal reference, deleted document/evidence invalidation, concurrent confirmation/supersession, malformed scoped references, and prompt-injection text in prior assistant/user messages. Passing finite scenarios must not be represented as production-scale reliability evidence.

## I. Database

Added `finding_ledger_schema.sql` with:

- primary key on `finding_id`;
- foreign keys to Conversation and source Turn;
- index `(conversation_id, status, risk_category)`;
- indexes on source Turn and Agent run;
- cascade only from the owning Conversation/Turn lifecycle.

It is an additive table and does not modify `conversation_schema.sql`, `analysis_tasks`, Documents, Users, or existing Agent data. P4.4 did not apply SQL to a live database.

## J. Tests and Regression

Targeted P4.3/P4.4:

- Backend: **17 passed**.
- AI Conversation Memory: **11 passed**.

Coverage includes:

- create verified Finding;
- forward-only lifecycle transition;
- conversation-scoped lookup/isolation;
- default verified/confirmed query;
- source Turn and AgentRun binding;
- evidence quote/reasoning/recommendation exclusion;
- Finding memory construction and forbidden-field filtering;
- exact third-Finding structured restoration;
- AI schema rejection for unverified status and forbidden fields;
- safe `AgentExecutionContext` binding;
- no Finding memory in `AgentState`;
- P4.3 empty-memory compatibility.

Full regression:

- Backend: **75 passed, 0 failures, 0 errors**.
- AI Service: **570 passed, 47 subtests passed**.
- Frontend type-check: **PASS**.
- Frontend build: **PASS**.

Frontend retained the existing non-fatal Rollup annotation and chunk-size warnings.

## K. Runtime Impact

Agent Graph:
NO

Planner:
NO

Reasoner:
NO

Verifier:
NO

Prompt:
NO

Also unchanged:

- AgentState structure;
- Skill Registry and Skill Resolver;
- SkillWorkflowContext;
- Citation Builder;
- Evidence Pipeline;
- Evaluation Runner;
- existing Task flow.

`AgentExecutionContext` gained one optional typed `finding_memory_context` field. Its default is null, preserving legacy/P3 behavior. It contains only the verified allowlist and is not propagated by Runner into graph state.

## L. Git Audit

P4.4 changes:

- additive Backend Finding entity/mapper/repository/service/memory builder/schema;
- verified report-to-Finding adapter;
- minimal P4.3 Conversation Runtime integration;
- additive AI Finding memory schema and ExecutionContext binding;
- Backend and AI deterministic tests;
- this report.

P4.1, P4.2, and P4.3 uncommitted work remains preserved.

Required final checks:

- `git diff --check`: **PASS**
- forbidden-core-file audit: **PASS**
- sensitive credential/debug artifact scan: **PASS**; generated Python cache removed

Commit:
NO

Push:
NO

P4.4 STATUS: COMPLETE
