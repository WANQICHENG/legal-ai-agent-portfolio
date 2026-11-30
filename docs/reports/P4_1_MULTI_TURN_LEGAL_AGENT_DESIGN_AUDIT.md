# P4.1 Multi-turn Legal Agent Design Audit

## Audit Scope and Baseline

This is an architecture-only audit of branch `feat/agent-mvp-v1` at
`7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2`. It does not modify the Agent
Runtime, Graph, Prompt, Planner, LegalReasoner, Verifier, Skill Registry,
Review Mode, API schema, database schema, frontend, Evaluation, or feature
flags. No production runtime or external model was invoked.

The audit distinguishes six state domains that must not be collapsed:

1. conversation state: ordered user/assistant turns and follow-up references;
2. Agent execution state: one bounded Graph invocation;
3. task state: asynchronous document-analysis job status and result;
4. human approval state: an auditable authorization state machine;
5. Evidence/Citation state: verified sources and provenance for one result;
6. Skill context state: immutable Scene Skill and Review Mode policy snapshots.

## A. Current Architecture

### A.1 Product entry paths

The current product has two legal-analysis entry paths.

The upload-analysis path is asynchronous:

```text
User
  -> DocumentUpload.vue
  -> POST /api/documents/upload
  -> Document + AnalysisTask rows
  -> DocumentAnalysisProcessor
  -> POST AI /agent/skill/chat
  -> Product Review resolution
  -> AgentExecutionContext
  -> AgentCoreRunner
  -> Existing Legal Agent Graph
  -> LegalRiskReport + Evidence/Citation
  -> AnalysisTask.result
  -> GET /api/tasks/{id}
  -> TaskDetail.vue
```

The document-Agent path is synchronous and independent per request:

```text
User question
  -> AgentWorkspace.vue
  -> POST /api/documents/{databaseDocumentId}/agent
  -> Backend document ownership check
  -> POST AI /agent/skill/chat
  -> AgentCoreRunner
  -> Existing Legal Agent Graph
  -> LegalRiskReport + Evidence/Citation
  -> latestReport in current browser component
```

Code evidence:

- `frontend/src/components/AgentWorkspace.vue:19-22` holds one question and one
  `latestReport`; lines 68-77 clear and replace that report for every request.
- The UI explicitly says `单次分析` and `每次提问独立处理` at lines 93-95 and
  122-123.
- `frontend/src/api/agent.ts:7-20` sends only `{question}` to one document route.
- `backend/.../AgentController.java:37-63` resolves document ownership and
  forwards only the current question, a fixed top-k, and vector document ID.
- `ai-service/app/api/agent_skill.py:42-94` resolves Skill/Review configuration
  for the request and returns one report.
- `ai-service/app/agent_core/runner.py:146-193` creates a new runtime and a new
  `AgentState` for every invocation.

The Backend Task API is not a conversation API. `AnalysisTaskEntity` stores one
user, document, skill name, status, result, and timestamps. The only Task read
route is `GET /api/tasks/{id}`. The task result persists the upload analysis;
ad-hoc document-Agent answers are returned directly and are not appended to the
task or another durable history.

The AI service also exposes `/chat`, `/rag/chat`, and `/agent/chat`. Each accepts
one message/question and constructs one provider call or one fresh graph state.
None accepts a conversation ID, prior messages, a turn number, or a memory
snapshot.

### A.2 Current classification

The current system is **A. single-shot analysis**, not **B.
conversation-aware agent**. It has a chat-shaped endpoint and UI, but no
conversation identity, ordered message history, turn restoration, follow-up
reference resolution, durable memory, or resume semantics.

### A.3 Reusable P3 foundations

The following foundations materially reduce P4 risk:

- authenticated user and owned-document boundaries in the Backend;
- immutable Scene Skill and Review Mode policy resolution;
- a content-free `AgentExecutionContext` with versioned Skill identity;
- a fresh, bounded `AgentState` for deterministic Graph execution;
- structured primary risk categories and verified final results;
- contract Evidence isolation and verified Legal Citation provenance;
- per-run IDs, bounded content-free traces, and LLM metrics;
- a persistent document/task system that can be referenced, but not reused as
  conversation storage.

These are sufficient foundations for a separate conversation orchestrator.
They are not, by themselves, multi-turn capability.

## B. Conversation Capability

### B.1 Persistent conversation model

Exact source searches found no runtime or database implementation of:

- `Conversation`;
- conversation `Message`;
- `ChatHistory` or thread history;
- conversation `Memory`;
- conversation checkpoint/checkpointer;
- human approval request/decision.

Occurrences of `message` are request fields, API envelope messages, validation
messages, or local variables. `Session` in Spring Security config denotes a
stateless authentication policy. `history.md` references under imported Skill
definition documents describe external legal-workspace methods; they are not
product entities or executable conversation storage.

```text
Current: No persistent conversation entity.
Current: No persistent message entity.
Current: No conversation-to-task or conversation-to-run relation.
Current: No previous-turn restoration.
```

### B.2 Required boundary definitions

Future P4 components should use these meanings:

- **Conversation**: a user-owned, document-pinned orchestration aggregate.
- **Turn/Message**: one ordered user input and its product-facing response.
- **Agent run**: one fresh invocation with one run ID; never the conversation.
- **Task**: a background job lifecycle; never the conversation or approval.
- **Approval**: a separate authorization record and state machine; never an
  assistant message flag.
- **Memory**: bounded, typed, provenance-aware state derived from accepted
  turns; never raw chain-of-thought.

One conversation should be pinned to one `user_id` and one owned database
document/vector document pair. Switching documents should create a new
conversation rather than mutate scope in place.

## C. State Ownership Matrix

### C.1 Current ownership

| Data | Current owner | Lifetime / persistence | Multi-turn assessment |
| --- | --- | --- | --- |
| Authenticated user | Backend security and `CurrentUserService` | request/auth token | reusable ownership root |
| Database/vector document mapping | Backend `DocumentEntity` | database | reusable; must remain user-scoped |
| Upload analysis status/result | Backend `AnalysisTaskEntity` | database | task state only, not conversation |
| Current user question | Frontend ref, request DTO, then `AgentState.question` | one request/run | no prior messages |
| Previous messages | none | none | missing |
| Conversation ID / turn order | none | none | missing |
| Runtime budgets and run scope | `AgentRuntimeContext` | one Agent run | reusable unchanged |
| Plan and retry decisions | `AgentState` | one Graph run | intentionally ephemeral |
| Selected internal Legal Skill | `AgentState.selected_skill` / `skill_result` | one Graph run | do not persist as chat history |
| Scene Skill version and policy | `SkillWorkflowContext` | immutable resolved snapshot | reusable/pinnable |
| Review Mode composition | `AgentExecutionContext` and runtime policy | immutable per request/run | restore from trusted identifiers |
| Contract Evidence | vector store; selected `AgentState` entries | vectors persistent, selection per run | reference verified selections only |
| Legal Evidence | legal store; selected `AgentState` entries | legal corpus persistent, selection per run | reference provenance, do not copy law text |
| Candidate/verifier decisions | `AgentState` | one run | not durable memory |
| Verified risks/citations | `VerifiedAgentResult` then `LegalRiskReport` | task result for upload; response-only for ad-hoc Agent | suitable source for verified finding ledger |
| Node/tool trace | `AgentState.node_trace/tool_trace` | one run | not conversation data |
| Execution trace/metrics | in-process bounded stores, default 100 runs | non-durable, content-free | correlation only |
| Previous verified decisions | none as a conversation ledger | none | missing |
| Human approval | none | none | missing |
| User output preferences | none | none | missing |

### C.2 What AgentState contains

`AgentState` currently stores the current question, runtime scope, Skill
profile, plan, selected Skill, Skill result, contract/legal/merged Evidence,
retry/tool budgets, candidate issues, verification, verified IDs, final result,
and node/tool traces. This is correct for a bounded execution state.

It does **not** store previous messages, a conversation ID, a task ID, a prior
turn result ledger, approval state, or user preferences. Those omissions should
not be fixed by adding chat history fields to `AgentState`.

### C.3 Context boundaries

- `SkillWorkflowContext` owns a frozen, content-free Scene Skill policy
  snapshot: identity, versions, contract types, dimensions, taxonomy, legal
  scope, workflow template, output schema, and professional policy.
- `AgentExecutionContext` owns one run's content-free Skill/Review metadata and
  request ID. Its validation ensures Review Mode cannot exceed Skill policy.
- `AgentRuntimeContext` owns trusted per-run user/document identity, fixed
  budgets, run mode, and copied professional/review policy.
- `TraceContext` and `AgentExecutionTraceStore` own safe correlation/status and
  timing data. The store is process-local and bounded; it is not memory.

## D. Memory Analysis

### D.1 Short-term conversation memory

Example: `继续分析第三个风险` must resolve `第三个风险` against an earlier,
ordered, visible result.

| Decision | Recommendation |
| --- | --- |
| Needed | yes |
| Save time | atomically after accepting a user message and after finalizing its response |
| Owner | Conversation service/context store |
| Stored form | ordered turn IDs, bounded user text, product response/report reference, referenced verified finding IDs |
| Restore time | before intent/reference resolution for the next turn |
| Forbidden | copying the entire chat history into `AgentState` or every Prompt |

The resolver should select only the minimum relevant prior turn/finding and
produce a typed reference resolution. A turn should remain replayable from its
persisted input snapshot and trusted references.

### D.2 Task memory

Task memory answers which document-analysis job and baseline report the
conversation is grounded in.

| Decision | Recommendation |
| --- | --- |
| Needed | yes |
| Save time | conversation creation and explicit task-link transition |
| Owner | Backend conversation orchestration layer |
| Stored form | user ID, database document ID, vector document ID reference, optional baseline task ID/report version |
| Rule | task status remains owned by Task service; conversation stores a reference, not copied task state |

### D.3 Legal reasoning memory

The system must not persist hidden reasoning or infer durable facts from raw
model prose. It may persist a **Verified Finding Ledger** derived only after the
Verifier and report adapter succeed.

Each finding should carry a stable conversation-scoped ID, originating run and
turn IDs, primary risk category, severity, bounded product-facing summary,
contract Evidence locators, Legal Citation IDs/provenance, status, and
supersession link. A later turn may confirm, refine, or supersede a finding; it
must not silently overwrite history.

| Decision | Recommendation |
| --- | --- |
| Needed | yes, in structured form only |
| Save time | after verified final result, in the same completion transaction as the assistant turn |
| Owner | Conversation finding repository; source remains verified Agent output |
| Forbidden | chain-of-thought, raw provider output, unsupported claims, unverified candidates |

### D.4 User preference memory

Output language, detail level, table/list format, and similar presentation
choices may be useful. They must be explicit, allowlisted, and separated from
legal findings.

| Decision | Recommendation |
| --- | --- |
| Needed | optional after core multi-turn correctness |
| Save time | only on explicit user action or an unambiguous structured preference command |
| Owner | conversation-scoped preferences first; account profile only in a later explicit feature |
| Forbidden | inferring durable preferences from contract text, legal facts, or hidden model output |

### D.5 Memory invariants

- memory is scoped by authenticated user and one document;
- only committed turns are visible to later turns;
- message order is monotonic and protected by optimistic locking;
- repeated requests require idempotency keys;
- failed/aborted Agent runs do not create verified findings;
- summaries link to source turn/finding IDs and cannot become unsupported fact;
- retention/deletion follows the document/conversation lifecycle;
- prompt text and chain-of-thought are never memory.

## E. HITL Design

There is currently no approval model, endpoint, state, Graph interrupt, or
resume mechanism. P4 should add approval at the Conversation orchestration
boundary rather than suspend or mutate the existing Graph.

### E.1 Approval record

A future approval request should contain:

- approval ID, conversation ID, and originating turn ID;
- authenticated owner and requesting policy/version;
- allowlisted action type;
- bounded action summary and target finding/document references;
- canonical payload hash, expiry, and idempotency key;
- status: `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`, or `CANCELLED`;
- requested, decided, and expiry timestamps;
- decision actor and structured reason code;
- optional user comment stored as user content, never as an instruction channel.

Terminal decisions must be immutable. Approval must be checked against current
user/document ownership and the exact action payload hash, not merely an
approval ID.

### E.2 Approval workflow

```text
Conversation turn
  -> Intent/Policy Resolver identifies approval-required action
  -> Persist PENDING approval request
  -> Return product-facing approval request (do not run action)
  -> Human approves or rejects through authenticated endpoint
  -> Orchestrator validates actor, state, expiry, version, and payload hash
  -> APPROVED creates a new linked turn/run
  -> Existing Agent Graph executes fresh if analysis is required
  -> Result and approval audit are appended separately
```

Human feedback must not be concatenated directly into a system Prompt. An
allowlisted approved action is mapped to a typed orchestration command; any
free-form comment remains untrusted user content and follows normal validation.

## F. Multi-turn Workflow

### F.1 Recommended flow

```text
Conversation
  -> authenticated User Message
  -> idempotent Turn creation
  -> Intent + Follow-up Reference Resolver              [NEW]
  -> ConversationContext update/restore                 [NEW]
  -> pending Approval gate, if required                  [NEW]
  -> restore pinned SkillWorkflowContext                 [REUSE P3]
  -> create fresh AgentExecutionContext                  [REUSE P3]
  -> create bounded self-contained Turn Directive        [NEW ADAPTER]
  -> AgentCoreRunner                                     [REUSE P3]
  -> Existing Legal Agent Graph                          [REUSE P3]
  -> Verified result + Report + Citation                 [REUSE P3]
  -> append assistant turn and verified finding ledger   [NEW]
  -> return Conversation response
```

`ConversationContext` should contain identifiers and typed state: conversation
and turn IDs, pinned document/task references, pinned Skill/Review identity,
relevant committed finding references, preferences, pending approval
references, and an optimistic version. It should not contain raw contract
chunks, legal corpus text, provider responses, or hidden reasoning.

The Follow-up Reference Resolver converts phrases such as `第三个风险` into a
stable verified finding ID before invoking the Agent. It must fail safely on
missing, ambiguous, stale, cross-document, or unauthorized references.

Each turn remains a fresh Agent run. P4 must not use LangGraph state as a
long-lived conversation object and must not introduce chat history into the
existing Graph. This preserves bounded budgets, replay, deterministic
evaluation, Evidence isolation, and trace clarity.

### F.2 P3 reuse boundary

P4 reuses without redesign:

- Scene Skill Registry/Resolver and professional policy;
- Review Mode resolver/composition;
- SkillWorkflowContext and AgentExecutionContext validation;
- AgentCoreRunner and existing Graph nodes/edges;
- Evidence retrieval and user/document isolation;
- Verifier, risk-category contract, Citation Builder, and report adapter;
- per-run trace and metrics.

P4 adds a layer above them: conversation persistence, turn orchestration,
reference resolution, typed memory, approval, and conversation evaluation.

## G. Evaluation Impact

P1-P3 Evaluation scores one execution/result. P4 needs versioned, sample-only
**Conversation Gold Cases** with an ordered initial state and multiple turns.

Example case:

```text
Turn 1: analyze the contract risks
Turn 2: deepen the payment risk
Turn 3: provide a revision recommendation for that risk
```

Each Gold turn should define:

- current user message and allowed prior turn/finding references;
- pinned document, Skill, Review Mode, and policy versions;
- expected intent and resolved reference IDs;
- expected primary risk categories and minimum Evidence/Citation identities;
- expected memory writes and forbidden writes;
- expected approval state, when applicable;
- whether failure should leave conversation state unchanged.

Required metrics include:

- context-retention and follow-up-reference accuracy;
- intent-following accuracy;
- answer/finding consistency and contradiction rate;
- Evidence validity and cross-document leakage rate;
- Legal Citation validity and citation-identity consistency across turns;
- unsupported claim and hallucinated-memory rates;
- stale/superseded finding handling;
- approval transition correctness and unauthorized-resume rate;
- replay/idempotency consistency;
- turn failure containment.

Evaluation should compare structured state and verified outputs. It must not
score hidden reasoning, require chain-of-thought retention, or treat a model
summary as a trusted memory fact. P4.1 implements none of these evaluators.

## H. API Impact

No API is changed in P4.1. Future product-level routes will likely need:

```text
POST /api/conversations
POST /api/conversations/{conversationId}/messages
GET  /api/conversations/{conversationId}
GET  /api/conversations/{conversationId}/messages?cursor=...
POST /api/conversations/{conversationId}/approvals/{approvalId}/decision
```

Design requirements:

- derive `user_id` from authentication; never trust it from request bodies;
- create conversations only for an owned document;
- pin and return explicit Skill/Review versions;
- bound message length, page size, turn count/window, and response size;
- require idempotency keys for message and approval writes;
- use optimistic conversation versions to prevent concurrent turn reordering;
- expose product-facing reports and source metadata, not Prompts or raw model
  responses;
- use opaque conversation/turn/approval IDs and enforce ownership on every
  lookup;
- distinguish `202/PENDING_APPROVAL`, completed response, and failed turn;
- never reuse `AnalysisTask.result` as a mutable message transcript.

An internal AI call may remain single-turn: the Backend orchestrator restores
trusted context and invokes one fresh Agent run. Conversation APIs do not
require the existing Graph itself to become conversation-aware.

## I. Security Boundary

Multi-turn persistence increases aggregation and retention risk. A conversation
can reveal contract facts, user strategy, Evidence selections, legal positions,
and approval decisions even when no single turn contains the whole matter.

### I.1 Persistence classification

| Data | Persist? | Rule |
| --- | --- | --- |
| conversation/turn IDs, owner, document/task refs, timestamps, status | yes | indexed and ownership-scoped |
| bounded user message | conditional yes | encrypted at rest, retention/deletion policy, treated as untrusted content |
| product-facing assistant report | yes or immutable report reference | only public schema, no raw provider envelope |
| verified finding ledger | yes | only post-Verifier structured fields with run/turn provenance |
| contract Evidence locator | yes | IDs/page/chunk/source reference; avoid duplicate quote by default |
| contract Evidence quote | avoid duplication | resolve under document authorization; persist only if product/legal retention requires it |
| Legal Citation metadata | yes | citation/article/version/hash/source; no duplicated legal corpus body |
| Skill/Review identity and policy version/fingerprint | yes | restore through trusted registry and verify on replay |
| approval request/decision audit | yes | immutable terminal decision and actor/timestamps |
| allowlisted presentation preferences | optional | separate from legal findings |
| Prompt/system instructions | no | never conversation data |
| chain-of-thought/reasoning transcript | no | never persist or expose |
| raw model output/provider envelope | no | retain only safe diagnostics/fingerprint if needed |
| API keys, JWTs, service tokens, cookies | never | secrets/auth subsystem only |
| full Trace | no as conversation memory | content-free correlation/metrics only, separate retention |

### I.2 Mandatory controls

- user + document ownership checks on create/read/write/delete;
- tenant-safe database indexes and repository predicates;
- no cross-document or cross-conversation memory retrieval;
- encryption at rest and TLS in transit for persisted message/report content;
- bounded retention, user-visible deletion, and cascading cleanup policy;
- log redaction: no message, contract text, Evidence quote, Prompt, raw response,
  authorization header, cookie, or approval free text;
- content-safe trace fields limited to IDs, states, node names, timing, token
  counts, safe error categories, and fingerprints;
- Prompt-injection treatment for every restored user message and memory summary;
- citation revalidation when a stored finding is reused or rendered;
- immutable audit of approval transitions without exposing sensitive payloads;
- fail closed on missing ownership, ambiguous references, stale policy, citation
  mismatch, or memory provenance failure.

## J. Recommended Architecture

```text
Frontend Conversation UI
        |
        v
Backend Conversation API + Ownership Boundary
        |
        v
Conversation Orchestrator
  - Turn transaction / idempotency / optimistic lock
  - Intent and follow-up reference resolution
  - ConversationContext and Verified Finding Ledger
  - Approval gate
        |
        v
ConversationContext
  - IDs and ordered committed turns
  - pinned document/task references
  - pinned Skill/Review identity
  - relevant verified finding references
  - approval/preference references
        |
        v
SkillWorkflowContext                         [P3]
        |
        v
AgentExecutionContext                       [P3]
        |
        v
AgentCoreRunner                             [P3]
        |
        v
Existing Legal Agent Graph                  [P3]
        |
        v
Verified Result -> Report + Evidence/Citation [P3]
        |
        v
Atomic Turn Append + Finding/Approval Audit [P4]
```

Architectural decision: **P4 must not redesign the Agent.** It should add a
Conversation orchestration layer above the P3 execution boundary. Conversation
state supplies trusted IDs and typed references; each Graph execution remains
fresh, bounded, evidence-scoped, and independently traceable.

Readiness decision:

- The project **does have a viable foundation** for multi-turn orchestration:
  strong identity/document scope, immutable Skill context, structured verified
  results, Evidence/Citation provenance, and run-level observability.
- The project **does not currently provide multi-turn behavior**: all durable
  conversation, message, memory, approval, concurrency, replay, and
  conversation-evaluation components are absent.

## K. Implementation Roadmap

### P4.2 Conversation Model

**Goal:** add durable, user/document-scoped Conversation, Turn/Message, and
run-link models plus repository/service boundaries.

**Modification scope:** database migrations/entities, repositories, domain
models, retention/deletion rules, ownership queries, idempotency and optimistic
version fields. No Graph/Prompt changes.

**Acceptance:** unique ordered turns; enforced user/document scope; concurrent
write conflict tests; idempotent create/append; cascade/retention tests; no
Prompt/raw output/secret fields; migrations reversible in test environments.

### P4.3 Conversation Runtime

**Goal:** introduce Conversation API/orchestrator, intent/reference resolution,
trusted context restoration, and one fresh P3 Agent run per eligible turn.

**Modification scope:** Backend API/service orchestration, internal turn DTOs,
conversation context assembler, Skill/Review restoration, Agent run/turn
correlation, frontend only when this phase explicitly authorizes it. Existing
Graph nodes and edges remain unchanged.

**Acceptance:** deterministic three-turn fixture resolves `第三个风险` to a
stable verified finding; Skill/Review/document scope remains pinned; each turn
has a distinct run ID; failed runs do not commit assistant/finding state;
duplicate message requests do not duplicate runs.

### P4.4 Memory Management

**Goal:** implement bounded relevant-turn selection, Verified Finding Ledger,
supersession, and allowlisted conversation preferences.

**Modification scope:** memory repository/services, deterministic reference
selection, compaction/summarization contract, provenance and stale-state rules.
No chain-of-thought storage and no raw-history field in `AgentState`.

**Acceptance:** context-window bounds; exact provenance back to turn/run and
Evidence/Citation; no cross-document retrieval; stale findings handled
explicitly; memory fabrication tests; deletion/retention behavior verified.

### P4.5 HITL Approval Flow

**Goal:** add durable approval requests and authenticated decision/resume flow.

**Modification scope:** approval state model/repository/API, policy gate,
frontend approval presentation, audit records, expiry/cancel behavior. Resume
starts a linked fresh run rather than restoring hidden Graph state.

**Acceptance:** complete state-transition matrix; actor and ownership checks;
payload-hash binding; idempotent decisions; expired/rejected approval cannot
execute; no raw human comment becomes a trusted Prompt instruction.

### P4.6 Multi-turn Evaluation

**Goal:** add offline Conversation Gold Cases, deterministic harness, metrics,
and regression gates for context, citations, memory, and approval.

**Modification scope:** versioned sample-only datasets, evaluator/report schema,
fake runtime fixtures, baseline reports. Existing P1-P3 single-run metrics stay
available and unchanged.

**Acceptance:** at least representative three-turn follow-up, contradiction,
ambiguous reference, cross-document isolation, citation continuity, failure
containment, idempotency, and approval cases; deterministic repeatability; no
real contracts or secrets in reports.

### P4.7 Production Validation

**Goal:** perform a finite, explicitly authorized real multi-turn validation
after all deterministic/security gates pass.

**Modification scope:** validation harness and safe content-free report only;
no threshold weakening or unbounded reruns.

**Acceptance:** controlled turn sequence completes; correct context/finding
references; Evidence/Citation validity; zero cross-document leakage and
unsupported remembered claims; approval enforcement where applicable; bounded
latency/token/storage metrics; security and deletion checks. Results remain
finite acceptance evidence, not production-scale reliability proof.

## L. Runtime Impact

```text
Agent Runtime: NO
Graph: NO
Prompt: NO
Planner: NO
LegalReasoner: NO
Verifier: NO
Skill Registry: NO
Review Mode: NO
API: NO
Database: NO
Frontend: NO
Evaluation: NO
Feature Flag: NO
Production Runtime: NOT RUN
DeepSeek: NOT CALLED
```

## M. Git Audit

```text
Baseline branch: feat/agent-mvp-v1
Baseline HEAD: 7b8ae45562e52c4d85b7233b8f9bd7fbf5001ae2
Files Changed: docs/reports/P4_1_MULTI_TURN_LEGAL_AGENT_DESIGN_AUDIT.md only
Tests: NOT RUN (architecture-only phase)
Allowed check: git diff --check
Commit: NO
Push: NO
```

## Final Decision

The existing P3 architecture is suitable as the execution substrate for a
multi-turn legal product, provided P4 adds persistence and orchestration above
the Agent boundary. Directly placing chat history, approvals, or durable memory
inside `AgentState` would weaken replayability, evaluation, security isolation,
and trace clarity and is not recommended.

```text
P4.1 STATUS: COMPLETE
```
