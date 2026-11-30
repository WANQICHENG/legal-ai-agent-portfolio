# P4_3_CONVERSATION_RUNTIME_IMPLEMENTATION

## A. Architecture

P4.3 adds an isolated Conversation Runtime around the accepted P3 Agent workflow. Repository audit confirmed that the persistence owner is the Spring Boot Backend using MyBatis-Plus and MySQL; the AI Service is FastAPI/Python and owns Skill restoration and Agent execution. The implementation follows those actual boundaries rather than introducing a second persistence stack.

```text
Authenticated User Message
        |
        v
Backend ConversationController
        |
        v
ConversationService -- MySQL Conversation / Turn metadata
        |
        v
ConversationContext -- pinned metadata + bounded references only
        |
        v
Backend ConversationRuntimeAdapter
        |
        v
AI /agent/conversation/chat
        |
        v
AI ConversationRuntimeAdapter
        |
        v
fresh AgentExecutionContext -- agent_run_id bound as request_id
        |
        v
existing SkillExecutor -> AgentCoreRunner -> existing Agent Graph
        |
        v
Verified LegalRiskReport
        |
        v
Backend appends final ASSISTANT turn
```

Each message starts a fresh Agent run. Conversation history, prior `AgentState`, hidden model state, and raw provider output are not restored or injected into the Agent Graph or Prompt.

Existing flows remain parallel and unchanged:

- Existing Task flow: `AnalysisTask -> /agent/skill/chat -> AgentCoreRunner -> Report`.
- Existing single-shot Agent flow: `/api/documents/{id}/agent -> /agent/skill/chat`.
- New Conversation flow: `/api/conversations/{id}/messages -> /agent/conversation/chat`.

## B. New Components

### Backend domain and persistence

- `ConversationEntity`, `ConversationStatus`
- `ConversationTurnEntity`, `ConversationTurnRole`, `ConversationTurnStatus`
- `ConversationMapper`, with owned row locking and optimistic sequence advance
- `ConversationTurnMapper`
- additive `conversation_schema.sql`

### Backend runtime

- `ConversationService` / `ConversationServiceImpl`
- `ConversationContext`
- `ConversationRuntimeAdapter`
- `ConversationRuntimeService`
- `ConversationController`
- bounded request/response DTOs

### AI Service runtime

- `ConversationAgentChatRequest`, with extra fields forbidden
- `legal_skills.conversation_runtime.ConversationContext`
- `ConversationRuntimeAdapter`
- `/agent/conversation/chat`

The AI adapter resolves the pinned Scene Skill ID/version and Review Mode through the existing trusted registries and resolvers. It creates a fresh immutable `AgentExecutionContext` and binds its content-free `request_id` to the persisted `agent_run_id`. It does not change the Skill registry, resolver, `SkillWorkflowContext`, or `AgentState`.

## C. Data Flow

### Create and restore

1. Backend resolves the authenticated `user_id`.
2. Optional Document and Task references are checked against that owner; a Task/Document mismatch fails closed.
3. Conversation stores its immutable Skill ID/version and Review Mode configuration.
4. Restore loads owned metadata, ordered recent turns, and completed assistant response references.
5. Recent turn text and response references remain Backend domain data. The runtime request uses only the current user message and pinned Skill/Review metadata.

### Message execution

1. Backend restores and authorizes the Conversation and owned Document.
2. A UUID `agent_run_id` is created.
3. A `USER` turn is appended with `RUNNING` status.
4. Backend sends the current message, document scope, pinned Skill/Review metadata, conversation ID, and run ID to the new internal AI endpoint.
5. AI validates identifiers and exact Scene Skill version, restores a fresh `AgentExecutionContext`, and invokes the existing `SkillExecutor`/`AgentCoreRunner` path.
6. Existing Agent verification produces the final structured report.
7. Backend stores only the final serialized `AiSkillChatResponse`, the `agent_run_id`, and an `agent-run:<id>` response reference in a completed `ASSISTANT` turn.
8. The user turn becomes `COMPLETED`. A failed call marks it `FAILED` and appends no assistant result.

### Sequence safety

Turn append runs inside a transaction:

- select the owned Conversation row `FOR UPDATE`;
- read `next_sequence_number`;
- conditionally advance it only when the expected value still matches;
- insert the Turn with the allocated sequence;
- rely additionally on unique `(conversation_id, sequence_number)`.

This prevents duplicate sequence numbers for concurrent writes to one Conversation. User and assistant turns share the same `agent_run_id`, so their execution pairing does not depend on adjacent timestamps.

## D. API

New authenticated Backend endpoints:

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/conversations` | Create an owned Conversation with pinned Document/Task and Skill/Review metadata. |
| `GET` | `/api/conversations/{id}` | Read owned Conversation status and safe configuration metadata. |
| `POST` | `/api/conversations/{id}/messages` | Persist one user message, run a fresh Agent execution, and append the final assistant response. |
| `GET` | `/api/conversations/{id}/messages` | Return persisted turns in ascending sequence order. |
| `POST` | `/api/conversations/{id}/close` | Transition an owned Conversation to `COMPLETED`. |

New internal AI endpoint:

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/agent/conversation/chat` | Restore trusted pinned Skill/Review execution metadata and invoke the existing Agent runtime. |

The AI endpoint remains protected by existing internal service-token and user-ID middleware. Existing `/tasks`, `/documents/{id}/agent`, `/agent/skill/chat`, upload/review endpoints, and their request contracts were not changed.

## E. Persistence

The additive schema creates:

- `conversations`: owner, optional Document/Task references, pinned Skill ID/version, Review Mode configuration, lifecycle, atomic next sequence, timestamps.
- `conversation_turns`: ordered role/message rows, optional run/reference binding, lifecycle, timestamp.

Persisted content is limited to:

- conversation metadata;
- explicit user messages;
- final verified assistant response;
- Agent run and response references;
- lifecycle and ordering metadata.

Not persisted:

- prompt or prompt transcript;
- chain-of-thought or hidden reasoning;
- raw provider/LLM response;
- serialized `AgentState` or graph checkpoint;
- planner scratch state, candidate pool, or verifier internals;
- credentials, JWT, API keys, or cookies.

The schema is additive and does not alter the current `users`, `documents`, or `analysis_tasks` tables. P4.3 did not apply the schema to a live database; deployment must run the reviewed additive SQL before enabling the new endpoints.

## F. Security Boundary

- Every Backend operation derives `user_id` from authenticated identity and scopes Conversation, Document, and Task access to it.
- Conversation UUID possession alone is not authorization.
- Task and Document ownership and relationship are verified before persistence.
- Browser message requests contain only the current bounded message; users cannot supply run IDs, vector Document IDs, history, prompts, runtime state, or output references.
- The Backend creates both conversation/run identifiers and uses the trusted Document record to resolve vector scope.
- The internal AI schema uses `extra="forbid"`; prompt/history/AgentState/raw-output injection fields are rejected.
- AI reconstructs Skill policy from existing trusted registries by exact ID/version and fails closed on version mismatch or a non-professional generic context.
- Historical turn content and verified references are not added to Prompt, `AgentExecutionContext`, or `AgentState`.
- Safe exceptions are returned without provider output or internal endpoint details.

## G. Tests

### New deterministic coverage

Backend Conversation tests: 10 passed.

- create owned Conversation;
- optional Document binding and pinned review metadata;
- append turns;
- row lock plus monotonic sequence allocation;
- sequence conflict fails closed;
- context restoration and completed response references;
- authenticated API delegation and ordered history;
- AgentRun binding across user/assistant turns;
- adapter excludes history and forbidden runtime fields;
- persisted entity fields exclude prompt, reasoning, provider output, and Agent state.

AI Conversation plus directly related P3 tests: 19 passed.

- Skill context/version restore;
- Review Mode restore;
- persisted run ID reaches fresh `AgentExecutionContext` and Runner;
- mocked `Conversation -> Context -> ExecutionContext -> SkillExecutor` path;
- unavailable version and generic/non-professional context fail closed;
- request extras for prompt/history/AgentState/raw output are rejected;
- existing context-free AgentCoreRunner path remains valid.

### Full regression

- Backend: **68 passed, 0 failures, 0 errors**.
- AI Service: **564 passed, 47 subtests passed**.
- Frontend type-check: **PASS**.
- Frontend build: **PASS**.

The Frontend build retained pre-existing non-fatal Rollup annotation and chunk-size warnings. No production or real-model call was made.

Runtime validation:

- Mock Agent runtime: **PASS**.
- Real DeepSeek: **NOT RUN (prohibited in P4.3)**.

## H. Runtime Impact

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

- `AgentState` structure;
- Skill Registry and Skill Resolver;
- `SkillWorkflowContext`;
- evidence and citation pipelines;
- evaluator, Gold data, scoring, thresholds, and taxonomy;
- existing Task, upload, review, and single-shot Agent behavior.

P4.3 adds a new caller and persistence envelope around the existing verified runtime. It does not add LLM conversational memory.

## I. Git Audit

Implementation scope:

- Backend: additive Conversation entities, mappers, schema, service/runtime adapter, DTOs, controller, and tests.
- AI Service: additive Conversation schema, adapter, endpoint, tests, plus router registration in `app/main.py`.
- Documentation: this P4.3 report.
- Existing uncommitted P4.1 and P4.2 reports preserved.

Validation:

- `git diff --check`: **PASS**.
- Forbidden Agent Core/Graph/Planner/Reasoner/Verifier/Skill Registry/Resolver/Workflow Context files: unchanged.
- Secret and debug-artifact audit: **PASS**; generated Python cache removed.

Commit:
NO

Push:
NO

P4.3 STATUS: COMPLETE
