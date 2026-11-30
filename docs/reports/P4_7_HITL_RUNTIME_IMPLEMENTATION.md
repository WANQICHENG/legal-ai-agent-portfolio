# P4_7_HITL_RUNTIME_IMPLEMENTATION

## A. Architecture

P4.7 adds an independent Human-in-the-loop application layer around the existing multi-turn runtime:

```text
Verified Finding / typed business action
    -> ApprovalPolicyService
    -> ApprovalRequest (CREATED -> PENDING)
    -> Backend ApprovalGate
       -> PENDING: HTTP 409 WAITING_APPROVAL, no Turn and no Agent call
       -> APPROVED: claim one fresh continuation_agent_run_id
    -> safe ApprovalRuntimeContext(id/status/action only)
    -> AI ApprovalGate
    -> fresh ConversationRuntimeAdapter / AgentExecutionContext
    -> existing AgentCoreRunner and existing Graph
```

Approval is an orchestration and business-authorization layer. It does not participate in legal verification and does not change the P3 Agent implementation.

Existing architecture audit:

- Conversation owns the document, Skill/version, Review Mode, ordered timeline, and fresh-turn lifecycle.
- ConversationTurn already correlates each execution using a fresh `agent_run_id`; there is no independent persisted AgentRun aggregate.
- FindingLedger stores only verified report projections and evidence/citation references.
- AgentExecutionContext is reconstructed from pinned trusted metadata for every run and never stores AgentState.
- The Approval insertion point is after Finding Memory restoration and document ownership validation, but before user Turn creation and any Agent call.

## B. Approval Model

### ApprovalRequest

Implemented fields:

- `approval_id`;
- `conversation_id`;
- `turn_id`;
- optional `finding_id`;
- source `agent_run_id`;
- `approval_type`;
- `requested_action`;
- `status`;
- `requested_by`;
- `created_at`;
- `expires_at`;
- `decided_at`;
- `lock_version` for compare-and-set updates;
- optional `continuation_agent_run_id` for one-time approved continuation binding.

### ApprovalDecision

Implemented fields:

- `decision_id`;
- `approval_id` with a unique database constraint;
- authenticated `actor_id`;
- `APPROVE` or `REJECT`;
- optional bounded comment;
- `created_at`.

The first successful Decision wins. A repeated or terminal-state Decision returns deterministic HTTP 409 semantics (`APPROVAL_ALREADY_DECIDED`); a concurrent compare-and-set loser returns an Approval state conflict. No update silently overwrites a prior Decision.

### Policy

`ApprovalPolicyService` derives the Approval Type server-side:

- `CONFIRM_HIGH_RISK_FINDING` requires a same-Conversation Finding whose severity is `HIGH`, status is `VERIFIED`, and verification status is `VERIFIED_REPORT`;
- `RELEASE_REPORT` maps to `REPORT_RELEASE`;
- `FURTHER_ANALYSIS` maps to `FURTHER_ANALYSIS_SCOPE`.

Clients submit a typed requested action, not an arbitrary Approval Type or executable command. A lower-severity/unverified/cross-Conversation Finding cannot be used to forge high-risk approval.

## C. State Machine

Allowed transitions:

```text
CREATED -> PENDING
CREATED -> CANCELLED
PENDING -> APPROVED
PENDING -> REJECTED
PENDING -> EXPIRED
PENDING -> CANCELLED
```

All terminal states are immutable. In particular:

- `APPROVED -> PENDING` is forbidden;
- `REJECTED -> APPROVED` is forbidden;
- duplicate human decisions are forbidden;
- approval after expiry resolves the request as `EXPIRED` without creating a human Decision;
- explicit expiration before `expires_at` fails.

`ApprovalService` operations are transactional. `ApprovalRepository.transition` requires the expected status and `lock_version`, updates both atomically, and fails on a zero-row compare-and-set result. The Decision table also has a unique key on `approval_id`.

One Conversation may have at most one blocking `PENDING` request. Entering Pending atomically moves the Conversation from `ACTIVE` to `WAITING_APPROVAL`; any terminal resolution returns it to `ACTIVE` for a new user action. Rejection stops the requested action—it does not falsify the Finding or permanently disable the Conversation.

## D. Runtime Gate

### Backend gate

`ConversationRuntimeService` performs:

1. authenticated Conversation restoration;
2. verified Finding Memory reconstruction;
3. owned Document validation;
4. fresh UUID generation;
5. ApprovalGate execution/one-time approved continuation claim;
6. only then USER Turn creation and AI Service invocation.

If a Pending request exists, the gate returns `WAITING_APPROVAL:<approval_id>` as a 409 business conflict. Tests verify no USER Turn is appended and the AI client receives zero calls.

### AI gate

The internal Conversation request accepts an optional, extra-forbidden Approval object containing only:

- status;
- Approval ID;
- typed requested action.

`PENDING` returns `WAITING_APPROVAL`; `REJECTED`, `EXPIRED`, and `CANCELLED` return `APPROVAL_NOT_EXECUTABLE`. The Gate runs before ConversationRuntimeAdapter, AgentExecutionContext creation, or executor invocation. `NONE` and a valid `APPROVED` context may proceed.

The two gates are defense in depth. Backend is authoritative for persistence and ownership; AI refuses a non-executable state even if called directly through the internal service boundary.

## E. Resume Flow

Approval never resumes a serialized AgentState.

For an approved continuation:

1. the next continuation receives a newly generated UUID;
2. `ApprovalGate.prepareExecution` finds the oldest approved, unclaimed request;
3. a compare-and-set binds its nullable `continuation_agent_run_id` to that UUID exactly once;
4. replay sees no unclaimed Approval and cannot consume it again;
5. only Approval ID/status/action are serialized to the AI boundary;
6. ConversationRuntimeAdapter resolves pinned Skill/Review configuration again;
7. it builds a new AgentExecutionContext and replaces only its content-free request ID with the new run UUID;
8. the existing Agent runner starts the existing Graph from a fresh initial state.

No prior AgentState, model output, hidden reasoning, transcript, or human comment is restored into the new execution.

## F. Security Boundary

Ownership and isolation:

- all APIs derive the actor from authenticated application identity;
- Approval reads join through the user-owned Conversation;
- source Turn must match Conversation and source Agent run;
- optional Finding lookup is constrained by the same Conversation;
- the policy requires an already verified Finding for high-risk confirmation;
- at most one Pending request is admitted per Conversation.

Human authority is deliberately limited:

- Decision does not mutate Finding status, risk category, severity, verification status, evidence IDs, or legal citation IDs;
- Approval does not change Skill policy, taxonomy, Review Mode, Prompt, or Graph input policy;
- rejecting an action leaves a verified Finding verified;
- approving an action does not change a Finding to `CONFIRMED`.

Comment handling:

- comment is optional, trimmed, and bounded to 500 characters;
- it is stored only on ApprovalDecision;
- Approval responses omit it;
- timeline events omit it;
- Backend Agent request has no comment field;
- AI Approval schema rejects comment, Prompt, AgentState, and other extra fields;
- comment is never added to AgentExecutionContext or model input.

Persistence excludes Prompt, chain-of-thought, raw LLM/provider response, hidden reasoning, and AgentState. Timeline messages are fixed event codes such as `APPROVAL_REQUESTED` and `APPROVAL_APPROVED`, with an opaque Approval reference.

## G. Tests

Targeted Backend coverage includes:

- create and `CREATED -> PENDING`;
- server-side high-risk/release/further-analysis policy;
- approve and reject;
- invalid transitions;
- duplicate decision;
- expiration and premature-expiration rejection;
- compare-and-set conflict;
- safe Conversation `SYSTEM_EVENT`;
- same-Conversation Finding validation;
- Pending gate with no Turn/AI call;
- one-time approved continuation claim and replay safety.

Targeted AI coverage includes:

- Pending blocking with zero runner calls;
- Approved execution;
- distinct fresh AgentRun/ExecutionContext per execution;
- Rejected/Expired/Cancelled stop behavior;
- no AgentState/history restore;
- comment/Prompt/AgentState injection rejection.

P4.7 evaluation tests reuse the unchanged P4.6 Gold dataset:

- Approval Transition Accuracy: `1.0`;
- Unauthorized Continue Rate: `0.0`;
- Approval Decision Persistence: `1.0`;
- Replay Safety: `1.0`;
- report comment/Prompt/AgentState exclusion: PASS.

Final regression:

| Suite | Result |
| --- | --- |
| Backend | 93 passed, 0 failures/errors/skips |
| AI Service | 578 passed, 47 subtests passed |
| Frontend type-check | PASS |
| Frontend build | PASS |
| P4.6 + P4.7 repository evaluation tests | 10 passed |
| Legal offline evaluation | 6/6 |
| Legal Retrieval offline evaluation | 10/10 |
| Legal Agent offline evaluation | 4/4 |
| Skill offline evaluation | 3/3 |
| Scene Skill offline evaluation | 9/9 |
| Review Mode offline evaluation | 14/14 |
| Multi-turn offline evaluation | 6/6; all acceptance metrics pass |

Runtime validation used only Mock Agent Runner/clients. No real DeepSeek call was made.

## H. Runtime Impact

| Surface | Impact |
| --- | --- |
| Approval Runtime | YES — new independent orchestration layer |
| Conversation Runtime | YES — pre-run Gate and safe continuation metadata only |
| Finding Runtime | NO mutation; read-only policy/ownership reference only |
| Agent Graph | NO |
| Planner | NO |
| Legal Reasoner | NO |
| Verifier | NO |
| Prompt | NO |
| Skill Registry / Resolver | NO |
| Evidence / Citation Pipeline | NO |

## I. Git Audit

P4.7 implementation adds:

- Backend Approval enums, entities, mappers, schema, repository, policy, service, coordinator, gate, DTOs, controller, and tests;
- AI content-free Approval gate, schema binding, API enforcement, and tests;
- P4.7 evaluation assertions using unchanged P4.6 Gold;
- this implementation report.

P4.7 makes narrow integration edits only to the existing Conversation runtime adapter/request/service and AI Conversation schema/API. It does not modify Planner, Reasoner, Verifier, Agent Graph, Prompt, Skill Registry/Resolver, Evidence Pipeline, Citation Pipeline, P4.6 Gold, prior scoring, thresholds, or taxonomy.

Final repository checks include full regressions, `git diff --check`, temporary/cache artifact review, sensitive-information pattern review, branch/HEAD confirmation, and verification that no commit or push occurred.
