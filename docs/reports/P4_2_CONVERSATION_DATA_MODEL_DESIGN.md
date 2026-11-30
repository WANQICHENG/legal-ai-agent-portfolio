# P4_2_CONVERSATION_DATA_MODEL_DESIGN

## A. Current Persistence Audit

P4.2 is a design-only phase. This document does not introduce a database schema, migration, backend model, API, runtime behavior, prompt change, or evaluation change.

| Domain object | Current persistence | Reuse decision | Boundary |
| --- | --- | --- | --- |
| User | Backend database (`UserEntity`) | Reuse as conversation owner | All conversation reads and writes remain user-scoped. |
| Document | Backend database (`DocumentEntity`) | Reuse as the optional document anchor | A conversation uses the backend database document identifier. The vector-store identifier remains an implementation detail of the Document domain and must not be confused with it. |
| Analysis Task | Backend database (`AnalysisTaskEntity`) | Optional, bind-once reference | A task is background job state, not conversation state or memory. Existing tasks remain unchanged. |
| Report | Partially persistent as JSON in `AnalysisTask.result`; ad hoc Agent responses are returned directly | Use an opaque response/report reference until a first-class Report entity exists | Do not invent a foreign key to a non-existent Report table. |
| Execution Trace | Bounded, in-process `AgentExecutionTraceStore` | Correlation only | It is non-durable and must not be treated as conversation history or legal memory. |
| Agent Run | No durable entity; run identifiers exist during execution/trace | Add a future binding record, not persisted `AgentState` | Run metadata is distinct from mutable graph state. |
| Conversation | None | New future aggregate | No current endpoint or runtime behavior provides multi-turn persistence. |
| Conversation Turn | None | New future entity | The current UI explicitly performs independent, single-shot requests. |
| Finding Ledger | None | New future verified-domain projection | Existing verified result objects are per run. |
| Approval Request | None | New future entity | No current approval runtime/model/API exists. |
| User/Conversation Preference | None | Optional future allowlisted entity | Preferences must be explicit, typed, and user-editable; never inferred hidden memory. |

Current reusable execution substrate is deliberately separate from persistence:

- `SkillWorkflowContext` is an immutable, content-free Scene Skill policy snapshot.
- `AgentExecutionContext` is immutable per-run Skill/Review metadata.
- `AgentRuntimeContext` contains per-run user, document, policy, and budget inputs.
- `AgentState` is newly created for each run and contains mutable planning, evidence, candidate, verification, and result state.
- Existing evidence and legal-citation validation remain authoritative. P4.2 does not alter their contracts.

## B. Conversation Model

`Conversation` is the ownership, policy-pinning, ordering, and lifecycle boundary for a sequence of related legal-review turns. It is not an LLM memory blob.

### Proposed logical fields

| Field | Mutability | Design rule |
| --- | --- | --- |
| `conversation_id` | Immutable | Opaque UUID/ULID primary identifier; never derived from user content. |
| `user_id` | Immutable | Required owner reference. Every access is authorized against it. |
| `document_id` | Immutable after creation | Optional backend database document reference. A conversation cannot drift across documents. |
| `task_id` | Bind once | Optional existing Analysis Task reference. It may change from null to a validated owned task, but is never reassigned. |
| `skill_id` | Immutable | Registry identifier of the selected professional skill. |
| `skill_version` | Immutable | Exact pinned version used for deterministic reconstruction. |
| `review_mode` | Immutable | Pinned review mode, including party/clause/focus semantics by typed reference. |
| `review_mode_version` | Immutable | Version of the review-mode contract. |
| `policy_fingerprint` | Immutable | Digest of trusted, content-free policy inputs; it is not prompt text. |
| `status` | Mutable by state machine | `ACTIVE`, `PAUSED`, `WAITING_APPROVAL`, `COMPLETED`, or `ARCHIVED`. |
| `next_sequence_number` | Atomic mutable counter | Allocates monotonic turn ordering without relying on timestamps. |
| `lock_version` | Atomic mutable counter | Optimistic concurrency control. |
| `created_at` | Immutable | Server timestamp. |
| `updated_at` | Mutable | Server timestamp for ordering and retention. |
| `completed_at`, `archived_at` | Set once | Lifecycle audit timestamps. |
| `retention_class` | Controlled mutable value | Server-selected policy class, not arbitrary user input. |

### Lifecycle

Allowed transitions:

- `ACTIVE -> PAUSED | WAITING_APPROVAL | COMPLETED | ARCHIVED`
- `PAUSED -> ACTIVE | COMPLETED | ARCHIVED`
- `WAITING_APPROVAL -> ACTIVE | PAUSED | COMPLETED | ARCHIVED`, only through an approval resolution or expiry policy
- `COMPLETED -> ARCHIVED`
- `ARCHIVED` is terminal

`COMPLETED` is not reopened. Continued work starts a new conversation that may explicitly reference the completed conversation. This keeps accepted findings and policy versions reproducible. Archiving is a visibility/retention transition, not permission to alter history.

Creation must verify that User, Document, and optional Task share the same owner. Skill and review-mode values are resolved from trusted registries and pinned before the first turn. Cross-document continuation, silent Skill changes, and mutable focus scope are prohibited.

## C. Turn Model

`ConversationTurn` represents one user-or-system initiated interaction and its Agent response reference. It is an execution envelope, not a generic transcript-message row.

### Proposed logical fields

| Field | Rule |
| --- | --- |
| `turn_id` | Opaque immutable identifier. |
| `conversation_id` | Required immutable parent reference. |
| `sequence_number` | Server-allocated, monotonically increasing; unique within a conversation. |
| `role` | Initiator: `USER` or a narrowly typed `SYSTEM_APPROVAL_RESUME`. `ASSISTANT` is not used because the Agent output is represented by `response_reference`. |
| `user_message` | Bounded, restricted content. Required for `USER`; absent for a typed approval resume. It may be encrypted or separated into a protected content store. |
| `response_reference` | Nullable until completion; an opaque reference to a verified report/result, never raw provider output or chain-of-thought. |
| `agent_run_id` | Nullable until execution starts; points to the selected/committed run while all attempts are preserved in run bindings. |
| `status` | `CREATED`, `RUNNING`, `COMPLETED`, or `FAILED`. |
| `idempotency_key` | User-scoped opaque key, unique within the conversation. |
| `referenced_finding_ids` | Logical relationship implemented through a join relation, not free text. |
| `safe_error_code` | Optional allowlisted failure category; no provider payload or sensitive detail. |
| `created_at`, `started_at`, `completed_at` | Server timestamps. |
| `lock_version` | Optimistic concurrency field. |

Allowed transitions are `CREATED -> RUNNING -> COMPLETED | FAILED`. A failed turn is not overwritten or changed back to running. A retry creates another run attempt under the same turn only when the input and pinned policy are identical; a changed request creates a new turn.

Turn creation and conversation sequence allocation are atomic. Completion atomically binds the selected successful run, response reference, and any newly verified findings. A failure must leave the prior committed conversation projection unchanged.

If future product needs a full role-based transcript, it should add a separate `ConversationMessage` design. It must not overload `ConversationTurn` or duplicate raw Agent output.

## D. Finding Ledger

`FindingLedger` is a durable, provenance-bound index of legal-review findings. It is not chat history, scratch space, model memory, a plan, or chain-of-thought.

### Proposed logical fields

| Field | Rule |
| --- | --- |
| `finding_id` | Opaque immutable identifier. |
| `conversation_id` | Required immutable parent. |
| `source_turn_id` | Required source turn. |
| `source_agent_run_id` | Required source run that passed verification. |
| `risk_category` | Existing taxonomy value; P4.2 does not modify taxonomy. |
| `severity` | Existing verified severity value. |
| `concise_summary` | Bounded verified conclusion; no evidence quote or repeated legal exposition. |
| `status` | `CANDIDATE`, `VERIFIED`, `REJECTED`, or `SUPERSEDED`. |
| `reusable` | Derived policy value; true only for current `VERIFIED` findings. |
| `superseded_by_finding_id` | Set once when a newer verified finding replaces this one. |
| `created_at`, `verified_at`, `superseded_at` | Server timestamps. |

Evidence and citations must be normalized logical bindings rather than unscoped string arrays:

- `FindingEvidenceBinding(finding_id, source_agent_run_id, document_id, evidence_id, page_or_locator, chunk_index, content_hash)`
- `FindingCitationBinding(finding_id, source_agent_run_id, citation_id, authority_id, authority_version, article_or_section, source_hash)`

An identifier such as `E1` or `LC1` can be local to a run. It is never sufficient by itself for durable reuse. The source run, document/authority scope, immutable locator, and content/version hash are part of the identity and validation boundary.

Only a finding produced by a completed run and accepted by the existing verifier may become `VERIFIED`. `CANDIDATE` and `REJECTED` are non-reusable; production policy should prefer retaining only minimal audit metadata for them rather than model prose. A verified finding may transition only to `SUPERSEDED`, never be edited in place. Supersession is append-only and points to the replacement.

Cross-turn reuse requires all of the following:

1. Same authenticated user and conversation/document boundary.
2. `status=VERIFIED`, `reusable=true`, and no superseding finding.
3. Pinned Skill/Review policy compatibility.
4. Evidence locator and document hash still valid.
5. Citation authority/version still valid under the existing citation verifier.
6. The new response explicitly cites the reused finding and re-runs applicable verification.

## E. Approval Model

`ApprovalRequest` is a typed authorization record for a future action. It must not mutate a prompt, hidden state, or a prior turn.

### Proposed logical fields

| Field | Mutability and rule |
| --- | --- |
| `approval_id` | Immutable opaque identifier. |
| `conversation_id` | Immutable parent. |
| `turn_id` | Immutable requesting turn. |
| `agent_run_id` | Immutable requesting run. |
| `action_type` | Immutable allowlisted action. |
| `action_payload_reference` | Immutable reference to a canonical typed payload. No executable prompt fragment. |
| `action_payload_hash` | Immutable digest used for integrity and idempotency. |
| `status` | `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`, or `CANCELLED`. |
| `requested_by` | Immutable trusted system/policy identity. |
| `decided_by_actor_id` | Set once; must be the authenticated conversation owner or explicitly authorized delegate. |
| `decision_reason_code` | Optional allowlisted reason, set once. |
| `requested_at`, `expires_at`, `decided_at` | Server timestamps. |
| `lock_version` | Optimistic concurrency field. |

Allowed transitions are `PENDING -> APPROVED | REJECTED | EXPIRED | CANCELLED`; terminal decisions cannot be reversed. Duplicate pending approvals for the same conversation, action type, and payload hash are rejected or returned idempotently.

Approval resolution uses compare-and-set semantics. An approval authorizes exactly the immutable payload hash it displays. Approval creates a new linked system-resume turn and fresh Agent run; it never resumes a serialized graph or modifies the earlier turn. Expired, cancelled, or rejected requests cannot execute.

## F. AgentRun Binding

Conversation persistence stores run identity and outcome metadata, not `AgentState`.

### Proposed `AgentRunBinding`

| Field | Rule |
| --- | --- |
| `agent_run_id` | Globally unique run/correlation identifier. |
| `turn_id` | Required parent turn. |
| `attempt_number` | Monotonic per turn; unique with `turn_id`. |
| `status` | `CREATED`, `RUNNING`, `SUCCEEDED`, `FAILED`, or `CANCELLED`. |
| `skill_id`, `skill_version` | Must match the conversation pin. |
| `review_mode_version`, `policy_fingerprint` | Must match the conversation pin. |
| `execution_context_id` | Optional reference to content-free execution metadata, not serialized prompt/state. |
| `response_reference` | Present only for a verified successful output. |
| `trace_correlation_id` | Optional correlation into observability; not a durability dependency. |
| `safe_failure_category` | Allowlisted failure category only. |
| `created_at`, `started_at`, `completed_at` | Server timestamps. |

A turn may have multiple run attempts, but at most one committed successful response. `ConversationTurn.agent_run_id` points to the committed successful attempt, or the active/latest attempt while no success exists, under an explicit consistency rule. A unique run identifier and unique `(turn_id, attempt_number)` prevent double binding.

Reconstruction resolves the pinned Skill and Review definitions from trusted registries and creates fresh `SkillWorkflowContext`, `AgentExecutionContext`, `AgentRuntimeContext`, and `AgentState`. No graph checkpoint, provider message object, prompt text, hidden reasoning, evidence candidate pool, or mutable verifier state is persisted.

## G. Memory Boundary

The future feature should use the word “memory” only as a product convenience. Its persistence is composed of explicit domain projections:

| Boundary | Persisted | Not persisted |
| --- | --- | --- |
| Conversation memory | Lifecycle, pinned policy IDs/versions, ordered turn metadata, bounded protected user input, typed references | Entire prompt transcript, provider messages, inferred hidden facts, chain-of-thought |
| Task memory | Document, optional Analysis Task, and report/result references | Task worker internals or duplicated contract text |
| Legal finding memory | Verified/superseded finding summaries and provenance bindings | Unverified candidate reasoning, evidence quotes, discarded alternatives |
| Preference memory | Explicit allowlisted user choices with source, scope, and edit/delete controls | Personality inference, sensitive traits, hidden profiling, prompt injection instructions |

None of these projections is placed in `AgentState`. At runtime they are resolved, authorized, bounded, and converted into typed inputs for a fresh run. User-supplied historical text remains untrusted data and never becomes a system instruction.

## H. Database Relationship

This section is a future logical design, not a P4.2 database change.

### Relationships

- `User 1 -> N Conversation`
- `Document 1 -> N Conversation`, with the conversation side optional at creation
- `AnalysisTask 1 -> N Conversation`, with the conversation side optional and bind-once
- `Conversation 1 -> N ConversationTurn`
- `Conversation 1 -> N FindingLedger`
- `Conversation 1 -> N ApprovalRequest`
- `ConversationTurn 1 -> N AgentRunBinding`
- `ConversationTurn N <-> N FindingLedger` for explicit references, while every finding also has one immutable source turn
- `FindingLedger 1 -> N FindingEvidenceBinding`
- `FindingLedger 1 -> N FindingCitationBinding`

Until a first-class Report entity exists, `response_reference` is a typed pair such as `(response_type, response_id)` validated by application code. It must not use an unenforced polymorphic foreign key as if referential integrity existed.

### Referential behavior

- Conversation creation rejects ownership mismatches across User, Document, and Task.
- Conversation hard deletion, when retention policy permits, cascades to turns, approvals, run bindings, findings, and provenance bindings.
- Document deletion first prevents new runs, archives affected conversations, and applies the product’s content-retention policy; it must not leave reusable evidence bindings.
- Task deletion may set an optional conversation task reference to null because the conversation is not task-owned.
- User erasure follows the account/legal-retention policy: content is deleted or irreversibly anonymized, with legal hold handled explicitly.
- Completed legal records are never silently reassigned to another user or document.

### Required indexes and constraints

- `Conversation`: indexes on `(user_id, status, updated_at)` and `(user_id, document_id, updated_at)`; unique primary identifier; check constraints for lifecycle timestamps.
- `ConversationTurn`: unique `(conversation_id, sequence_number)`; unique `(conversation_id, idempotency_key)`; index `(conversation_id, status, created_at)`.
- `AgentRunBinding`: unique `agent_run_id`; unique `(turn_id, attempt_number)`; index `(turn_id, status)`.
- `FindingLedger`: index `(conversation_id, status, risk_category)`; indexes on `source_turn_id`, `source_agent_run_id`, and `superseded_by_finding_id`; no supersession cycle.
- Evidence/citation bindings: composite uniqueness covering finding, source run, and scoped provenance identity.
- `ApprovalRequest`: indexes on `(conversation_id, status, requested_at)` and `turn_id`; where supported, a partial unique constraint for one pending `(conversation_id, action_type, action_payload_hash)`.
- Optimistic locking on Conversation, Turn, and Approval resolution; allocation of `sequence_number` occurs in the same transaction as turn creation.

### Retention

Retention classes are centrally configured. Suggested future policy:

- Active/paused conversation metadata is retained while the user needs the workflow.
- Protected raw user messages have a shorter configurable lifetime than verified finding metadata.
- Completed conversations age into archive; archived content is deleted after its policy TTL unless legal hold applies.
- Pending approvals expire quickly; terminal approval audit metadata may have a separate compliance period.
- Raw provider responses, prompts, chain-of-thought, candidate pools, and duplicated contract text are not retained by this model.
- Deleting a source document invalidates or removes dependent reusable evidence bindings.

## I. Security Model

### Data classification

| Class | Examples | Controls |
| --- | --- | --- |
| Allowed metadata | Opaque IDs, status, sequence, timestamps, Skill/Review versions, policy fingerprint, safe error category | Row ownership, integrity constraints, audit logging, least privilege |
| Restricted legal content | User message, concise finding summary, response reference, evidence locator, citation provenance, approval payload summary | Encryption in transit and at rest, field/content-store protection, strict service authorization, redacted logs, retention limits |
| Forbidden persistence | Password/JWT/API key/cookie, provider credentials, full prompt, chain-of-thought, hidden reasoning, raw provider response, serialized `AgentState`, graph checkpoint, unbounded evidence quotes, unverified inferred sensitive preferences | Reject at write boundary; redact observability; automated scanning and schema allowlists |

Every query is scoped by authenticated `user_id`; possession of a conversation ID is not authorization. Document and Task ownership are rechecked on bind and replay. Service-to-service access uses least-privilege identities, and administrative reads require separate audited authority.

Historical user messages, reports, evidence, and citations are untrusted content. They cannot set policy, Skill identity, review scope, approval status, tool authority, or system instructions. Pinned policy is restored only from trusted registries by ID/version/fingerprint.

Evidence and legal citation reuse must retain immutable provenance. A bare local evidence/citation ID is rejected. Logs contain correlation IDs and safe categories, not contract text, user messages, approval payloads, or model output.

Concurrency and tamper resistance require server timestamps, optimistic versions, canonical payload hashes, append-only decisions/supersession, idempotency keys, and transactional response/finding commits.

## J. Replay Strategy

Replay means deterministic reconstruction of a new run from authorized domain records. It does not mean resuming hidden model or graph state.

1. Authenticate the user and load the Conversation through `(conversation_id, user_id)`.
2. Reject archived/completed conversations for new turns and enforce the current lifecycle/version.
3. Resolve the owned Document and optional Task. Confirm their relationship has not changed.
4. Resolve exact Skill, Skill version, Review mode/version, and policy fingerprint from trusted registries. Fail closed on a missing version or fingerprint mismatch.
5. Allocate the next turn sequence and persist a bounded, protected user request with an idempotency key.
6. Resolve only explicitly referenced findings plus a bounded window of committed turn metadata. Do not load the entire transcript by default.
7. Interpret references such as “the third risk” against the last user-visible, ordered set of current `VERIFIED` findings, then persist the resolved `finding_id`. Ambiguity requires clarification rather than guessing.
8. Validate finding ownership, non-supersession, evidence/document hash, citation authority/version, and policy compatibility.
9. Build a typed, self-contained request containing the current user question and resolved references. Historical text remains quoted data, never instructions.
10. Create a new `AgentRunBinding`, fresh execution contexts, and fresh `AgentState`; run the existing graph without restoring graph state.
11. Apply existing verification to all new or reused evidence/citation claims.
12. Atomically commit the response reference, successful run selection, and newly verified/superseded findings. On failure, record a safe failure outcome without changing prior committed findings.

For audit replay, the same identifiers, versions, hashes, and response reference should reconstruct what trusted inputs were selected. Exact model text reproducibility is not claimed.

## K. Evaluation Impact

P4.2 changes no evaluation code, Gold data, score, threshold, or taxonomy. Future P4 evaluation should add finite, versioned scenarios for:

- turn ordering, idempotency, retries, and concurrent submissions;
- pronoun/ordinal references resolved to the correct verified finding;
- no cross-user or cross-document memory leakage;
- superseded/rejected findings excluded from reuse;
- Skill/Review version pinning and fail-closed replay;
- evidence and citation provenance revalidation across turns;
- approval approve/reject/expire/cancel races and payload integrity;
- retention/deletion invalidation;
- prompt-injection content in prior messages remaining data rather than authority;
- legacy P3 single-shot behavior remaining unchanged when conversation mode is absent.

Metrics should distinguish conversational reference accuracy, finding-ledger precision, evidence validity, citation validity, unsupported legal claims, approval safety, memory leakage, and replay failure rate. Success on finite acceptance scenarios must not be described as production-scale reliability evidence.

## L. Migration Strategy

No migration is executed in P4.2. A future additive rollout should use these stages:

1. **Schema proposal and review:** convert this logical model into explicit database DDL, retention/security review, and migration tests without changing P3 tables.
2. **Additive dormant storage:** add new conversation tables and repositories behind an opt-in feature boundary. Existing document, task, and Agent endpoints continue unchanged.
3. **Service-level write path:** add transactional lifecycle/idempotency rules and ownership tests. Do not dual-purpose `AnalysisTask.result` as conversation storage.
4. **Opt-in API/runtime integration:** introduce conversation-specific endpoints and fresh-run reconstruction. The current single-shot API remains the fallback.
5. **Finite acceptance rollout:** enable only for controlled users/scenarios; verify security isolation, replay, approval, evidence, and citation invariants.
6. **Operational rollout and rollback:** monitor storage/latency/failures. Rollback disables the opt-in path; additive records remain auditable and no P3 history rewrite is required.

Existing tasks require no backfill. A user may start a new conversation that references an owned historical task/report through a validated typed reference. The absence of a first-class Report entity is handled explicitly rather than guessed.

## M. Runtime Impact

Agent Runtime: NO
Graph: NO
Prompt: NO
API: NO
Database: NO

Also unchanged: Backend Model, Frontend, Planner, Reasoner, Verifier, evaluator, Gold data, scoring, thresholds, taxonomy, Scene Skill architecture, legal-citation validation, and DeepSeek/runtime validation.

## N. Git Audit

Files Changed:

- P4.2 phase change: `docs/reports/P4_2_CONVERSATION_DATA_MODEL_DESIGN.md` (added)
- Pre-existing uncommitted P4.1 artifact preserved unchanged: `docs/reports/P4_1_MULTI_TURN_LEGAL_AGENT_DESIGN_AUDIT.md`

Tests:

- Not required and not run; documentation-only design phase.
- Required static validation: `git diff --check`.

Commit:

- NO

Push:

- NO

## Final Decision

The proposed data boundary supports future multi-turn legal review without converting transient Agent execution state into persistent memory. Conversation ownership and policy are pinned; turns are ordered and idempotent; only verified, provenance-bound findings are reusable; approvals are typed and immutable; every continuation creates a fresh run and reuses existing verification contracts.

P4.2 STATUS:
COMPLETE
