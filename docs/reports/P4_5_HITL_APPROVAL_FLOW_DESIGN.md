# P4_5_HITL_APPROVAL_FLOW_DESIGN

## A. Current Architecture Audit

P4.5 is a design-only phase. It introduces no database table, migration, Backend/Frontend/API behavior, Agent runtime change, test, or real-model call.

### Existing reusable boundaries

| Existing component | Current fact | Future Approval relationship |
| --- | --- | --- |
| Conversation | User-owned aggregate with pinned Document, Task, Skill/version, Review Mode, lifecycle, and monotonic turn sequence | Required Approval owner/scope. One Conversation may have many Approval Requests. |
| Conversation status | Includes `WAITING_APPROVAL`, but current runtime does not enter or enforce it | Future blocking Approval state. It must be driven transactionally by pending Approval state, not arbitrary client input. |
| ConversationTurn | Ordered `USER`, `ASSISTANT`, or `SYSTEM_EVENT` record with optional `agent_run_id` and response reference | `turn_id` identifies the user/assistant turn that caused the request. A safe `SYSTEM_EVENT` may reference an Approval event, but the Approval table remains canonical. |
| FindingLedger | Verified-domain projection bound to Conversation, source Turn, Agent run, evidence references, and citation references | Optional `finding_id` target for high-risk confirmation. Approval cannot edit the Finding or replace verification. |
| Finding status | Supports `VERIFIED` and `CONFIRMED`, with forward-only transitions | A successful high-risk business confirmation may authorize `VERIFIED -> CONFIRMED`; evidence, citations, category, severity, and verification status remain unchanged. |
| Agent run | `agent_run_id` is durably correlated on Turn/Finding; there is no independent AgentRun database entity | Approval stores the source run identifier. An approved continuation creates a different new run identifier; it never resumes serialized run state. |
| SkillWorkflowContext | Immutable trusted Scene Skill policy snapshot | Re-resolved by pinned ID/version for the post-approval run; Approval cannot modify it. |
| AgentExecutionContext | Immutable per-run trusted metadata, including optional verified Finding memory | Recreated for the new run. Approval decision/comment is not silently appended to it. A future typed approved-action reference may be handled at orchestration boundary only after separate review. |

### Current HITL gaps

The repository currently has no:

- `ApprovalRequest` or `ApprovalDecision` entity;
- approval policy engine or deterministic trigger evaluation;
- persistence for immutable requested actions/payload hashes;
- decision actor, expiry, idempotency, or compare-and-set semantics;
- authorization path for deciding an Approval;
- blocking guard that prevents Agent continuation while approval is pending;
- durable link from a Finding confirmation to its human Approval;
- distinction between factual verification and business authorization in an audit record;
- API/UI for rendering an action and recording an informed decision;
- HITL evaluation dataset or transition/security metrics.

The existing `WAITING_APPROVAL`, `SYSTEM_EVENT`, and `CONFIRMED` values are useful integration points but are not themselves an HITL implementation.

## B. HITL Use Cases

### Scenario A — High Risk Confirmation

Trigger:

- the existing Agent produces a verified Finding;
- deterministic policy evaluates its existing severity/category and requires human business confirmation.

Flow:

1. Verified Finding is committed as `VERIFIED` with evidence/citation provenance.
2. Policy creates an Approval Request for `CONFIRM_HIGH_RISK_ACTION`.
3. Conversation moves from `ACTIVE` to `WAITING_APPROVAL` in the same transaction.
4. Human sees category, severity, bounded title, evidence/citation references, and exact requested action—not hidden reasoning.
5. `APPROVED`: Approval Decision is committed; Finding may transition `VERIFIED -> CONFIRMED`; a new Agent run may generate remediation advice.
6. `REJECTED`: no remediation run starts. The Finding remains `VERIFIED`; rejection of a business action does not falsify a verified risk.

### Scenario B — Report Release Approval

Trigger:

- Agent finishes and the verified report is stored as a draft response reference;
- policy for `RELEASE_REPORT` requires a human gate.

Flow:

1. Draft report and its Findings remain immutable.
2. Approval Request shows the report reference, intended audience/channel, and release action.
3. Before approval the report cannot be marked released or delivered through a future release mechanism.
4. `APPROVED`: a release service may perform exactly the approved typed action and record its outcome.
5. `REJECTED/EXPIRED/CANCELLED`: report remains a draft; no release occurs.

Human approval authorizes release. It does not assert that the report is legally correct and does not bypass Verifier/evidence/citation requirements.

### Scenario C — Further Analysis Approval

Trigger:

- user asks to deepen analysis beyond the pinned/previously accepted scope;
- deterministic policy classifies the requested typed scope as requiring confirmation.

Flow:

1. Current user request is stored as a Turn.
2. Server resolves proposed scope into typed dimensions/actions; free-form text is not executable authority.
3. Approval Request binds the requesting Turn, relevant Findings, prior/source run, exact scope payload, budget class, and expiry.
4. `APPROVED`: a new Agent run is created with the original pinned Skill and an explicitly authorized typed scope supported by that Skill.
5. `REJECTED/EXPIRED/CANCELLED`: no new Agent run begins.

Approval cannot expand beyond the registered Skill policy. Unsupported scope is denied rather than offered for approval.

## C. Approval Model

### ApprovalRequest

Required logical fields:

| Field | Mutability and rule |
| --- | --- |
| `approval_id` | Immutable opaque UUID/ULID. |
| `conversation_id` | Immutable required owner aggregate. |
| `turn_id` | Immutable requesting/source Turn; must belong to the Conversation. |
| `finding_id` | Optional immutable target; when present it must be a reusable Finding in the same Conversation. |
| `agent_run_id` | Immutable source run correlation. It is not the future continuation run ID. |
| `approval_type` | Immutable enum: `HIGH_RISK_CONFIRMATION`, `REPORT_RELEASE`, or `FURTHER_ANALYSIS_SCOPE`. |
| `requested_action` | Immutable typed action identifier, never a Prompt or executable free-form instruction. |
| `status` | State-machine controlled: `CREATED`, `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`, or `CANCELLED`. |
| `requested_by` | Immutable actor/type, normally trusted `SYSTEM_POLICY`; it must not claim to be the LLM. |
| `approved_by` | Nullable authenticated actor ID, set only for `APPROVED`. For all terminal decisions prefer a general `decided_by_actor_id` alongside this compatibility field. |
| `created_at` | Immutable server timestamp. |
| `expires_at` | Immutable server timestamp fixed at creation; no indefinite pending gate by default. |
| `decided_at` | Set once for a terminal decision. |

Recommended integrity fields:

- `policy_id` and `policy_version`;
- `action_payload_reference` or bounded typed canonical JSON;
- `action_payload_hash` covering the exact human-visible action;
- `idempotency_key`;
- `lock_version` for optimistic concurrency;
- `decided_by_actor_id` and actor type;
- `continuation_agent_run_id`, nullable and bind-once after approved execution begins;
- safe cancellation/expiry reason code.

The requested payload may contain only typed identifiers and allowlisted scope, for example Finding ID, report reference, release audience, review dimensions, and budget class. It must not contain a Prompt, chain-of-thought, model output, contract excerpt, evidence quote, or arbitrary tool command.

### ApprovalDecision

| Field | Rule |
| --- | --- |
| `decision_id` | Immutable opaque ID. |
| `approval_id` | Required unique reference; one human Decision per Approval Request. |
| `actor` | Authenticated actor ID/type authorized for this Conversation/action. |
| `decision` | `APPROVE` or `REJECT`. |
| `comment` | Optional bounded restricted text, stored separately from action authority. |
| `created_at` | Immutable server timestamp. |

`EXPIRED` and `CANCELLED` are system/requester resolution events and need not fabricate an `ApprovalDecision`. Their actor/reason metadata belongs to an immutable Approval event/audit record.

### Human comment boundary

The optional comment:

- may be displayed in the audit trail;
- is bounded, sanitized/escaped, encrypted according to legal-content policy, and excluded from ordinary logs;
- does not become Prompt, system instruction, Skill policy, Finding content, evidence, citation, or verification result;
- cannot alter the canonical action payload or payload hash;
- if it requests a changed scope/action, the server creates a new typed user Turn and a new Approval Request after validation. The original decision remains immutable.

## D. State Machine

### Approval Request transitions

| Current | Allowed next state | Preconditions |
| --- | --- | --- |
| `CREATED` | `PENDING` | Ownership, references, policy/version, action payload/hash, expiry, and uniqueness validated. |
| `CREATED` | `CANCELLED` | Creation transaction cannot activate or requester cancels before presentation. |
| `PENDING` | `APPROVED` | Authorized human, unexpired request, payload hash matches, compare-and-set succeeds. |
| `PENDING` | `REJECTED` | Authorized human and compare-and-set succeeds. |
| `PENDING` | `EXPIRED` | Server time is at/after immutable expiry; resolved atomically. |
| `PENDING` | `CANCELLED` | Authorized requester/system cancels before decision. |
| Terminal | none | `APPROVED`, `REJECTED`, `EXPIRED`, and `CANCELLED` are immutable. |

Forbidden jumps include:

- `CREATED -> APPROVED/REJECTED/EXPIRED`;
- any terminal state back to `PENDING`;
- changing `APPROVED <-> REJECTED`;
- deciding after expiry/cancellation;
- approving a payload different from the one displayed;
- using a second decision to overwrite the first.

All terminal transitions use one atomic compare-and-set on `(approval_id, status=PENDING, lock_version, payload_hash)`. Exactly one concurrent decision wins. Repeated calls with the same idempotency key return the committed result; conflicting repeats return a safe conflict.

### Conversation coordination

For the first version, allow at most one blocking `PENDING` Approval per Conversation. This avoids ambiguous simultaneous continuations.

- `ACTIVE/PAUSED -> WAITING_APPROVAL` when a blocking request becomes `PENDING`.
- While waiting, ordinary Agent message execution is rejected; only view, decide, cancel, or close operations are accepted.
- `APPROVED -> ACTIVE` before dispatching the new run, under a continuation lease/idempotency record.
- `REJECTED/EXPIRED/CANCELLED -> ACTIVE` when the workflow may continue without the action, or `PAUSED` when explicit user revision is required. The approval type defines this deterministic outcome.
- Conversation is not moved to `COMPLETED` merely because one Approval is rejected.

## E. Approval Policy

`ApprovalPolicy` is a deterministic, versioned application policy—not an LLM response.

Recommended fields:

| Field | Purpose |
| --- | --- |
| `policy_id` | Stable identifier. |
| `policy_version` | Exact immutable version recorded on the request. |
| `rule_type` | `FINDING_SEVERITY`, `ACTION_TYPE`, `SCOPE_CHANGE`, or an allowlisted composite. |
| `condition` | Typed canonical condition, not code or Prompt text. |
| `action` | `REQUIRE_APPROVAL`, `ALLOW`, or `DENY`. |
| `priority` | Deterministic ordering when several rules match. |
| `approval_type` | Request type created by `REQUIRE_APPROVAL`. |
| `expiry_seconds` | Bounded policy-specific lifetime. |
| `status` | Draft/active/retired lifecycle for administrative management. |

Initial rules:

1. A verified Finding whose existing severity is `high` or `critical` may require `HIGH_RISK_CONFIRMATION` before remediation/action continuation.
2. `RELEASE_REPORT` requires `REPORT_RELEASE` regardless of severity when the target audience/channel is external or otherwise governed.
3. Further analysis that changes typed review dimensions, action budget, or external side effects requires `FURTHER_ANALYSIS_SCOPE`.
4. A requested action outside registered Skill/Review policy is `DENY`, not approvable.

Policy consumes only trusted fields: verified Finding metadata, typed action/scope, Conversation status, pinned Skill/version, and authenticated actor/tenant configuration. It cannot inspect hidden reasoning or accept model-authored severity overrides.

Policy evaluation output should be a small immutable record: matched policy/version, decision, approval type, requested action, canonical payload hash, expiry, and safe reason code.

## F. Finding Integration

Verifier and Human have separate authority:

| Component | Authority | Not authorized to do |
| --- | --- | --- |
| Verifier | Determine whether a risk claim is supported by trusted evidence/citations under existing rules | Approve business release, remediation, budget, or scope. |
| Human approver | Accept/reject the exact proposed business action after seeing verified references | Rewrite risk facts, evidence, citations, verification outcome, Skill policy, or taxonomy. |

High-risk integration:

```text
Verified Finding
    -> deterministic ApprovalPolicy
    -> PENDING ApprovalRequest(finding_id)
    -> Human Decision
       -> APPROVED: optional VERIFIED -> CONFIRMED + new run/action
       -> other terminal state: Finding remains VERIFIED
```

The future transaction that confirms a Finding must record `confirmation_approval_id` (as a field or immutable relation) and verify:

- Finding belongs to the same Conversation;
- Finding is still `VERIFIED`, not superseded/rejected;
- Approval type/action specifically authorizes confirmation of that Finding;
- Approval is `APPROVED`, unconsumed, and payload hash matches;
- evidence and citation references remain unchanged.

Human rejection never automatically changes a verified Finding to `REJECTED`. Finding `REJECTED` denotes a Finding lifecycle/verification-domain action, not refusal of a business proposal.

Approval does not replace the existing Verifier and cannot repair missing evidence or citation validity.

## G. Conversation Integration

### Relationships

- `Conversation 1 -> N ApprovalRequest`
- `ConversationTurn 1 -> N ApprovalRequest`, typically one active request per typed action
- `FindingLedger 1 -> N ApprovalRequest`, optional on the Approval side
- source `agent_run_id 1 -> N ApprovalRequest` by durable correlation
- `ApprovalRequest 1 -> 0..1 ApprovalDecision`
- `ApprovalRequest 1 -> 0..1 continuation Agent run` by bind-once identifier

Canonical approval data lives in independent Approval tables. Conversation stores lifecycle and ordered audit references; Turn message storage is not the Approval database.

Future `SYSTEM_EVENT` turns may record content-free events such as:

- `APPROVAL_REQUESTED` with `approval_id` reference;
- `APPROVAL_APPROVED/REJECTED/EXPIRED/CANCELLED` with decision/event reference;
- `APPROVED_CONTINUATION_STARTED` with new run reference.

They must not copy comments, action payloads, evidence text, Prompt, or provider output. Sequence allocation continues using the existing Conversation transaction rules.

### Multi-turn workflow

Turn 1:

1. User requests contract analysis.
2. Existing Agent produces verified high Payment Finding.
3. Finding Ledger commits `VERIFIED` Finding.
4. Approval policy requires human confirmation.
5. Approval Request becomes `PENDING`; Conversation becomes `WAITING_APPROVAL`; safe system event is appended.
6. The current run finishes. No graph suspension/checkpoint is persisted.

Turn 2 / human decision:

1. Authenticated human loads the immutable requested action and provenance references.
2. Decision endpoint verifies owner/role, expiry, state/version, payload hash, Finding status, and idempotency.
3. Approval becomes `APPROVED`; Decision and safe system event are committed.
4. Finding may become `CONFIRMED` without changing its evidence/citations.
5. Conversation returns to `ACTIVE` under a one-time continuation lease.
6. A new Agent run is created with fresh Skill/Execution contexts and current verified Finding memory.
7. Existing Legal Agent Graph generates a new verified result; Conversation appends the response normally.

No previous AgentState, hidden reasoning, or provider messages are resumed.

## H. Security Boundary

### Allowed persistence

- Approval identity/type/status;
- exact typed requested-action reference and canonical payload hash;
- Conversation/Turn/Finding/source-run/continuation-run references;
- policy ID/version and safe reason codes;
- authenticated actor IDs/types;
- server timestamps, expiry, version, idempotency key;
- bounded optional human comment as restricted audit content.

### Forbidden persistence or authority

- Prompt or system instruction;
- chain-of-thought, hidden reasoning, raw completion/provider response;
- serialized AgentState/graph checkpoint;
- model-authored approval decision;
- executable free-form human comment;
- evidence quote/full contract duplication in Approval;
- direct edits to Finding category, severity, evidence, citations, verification, taxonomy, or Skill policy;
- credentials, JWT, API keys, tokens, passwords, or cookies.

### Required controls

- authorize every read/decision through authenticated Conversation ownership and explicit approver role;
- do not reveal existence of foreign Approval IDs—return scoped not-found;
- CSRF protection and same-origin controls for browser decisions;
- reauthentication/step-up authentication for governed high-impact actions where policy requires;
- show exact action, target, Finding/report references, expiry, and consequence before decision;
- canonicalize and hash the human-visible action; decide only the matching hash;
- immutable one-decision constraint, compare-and-set, idempotency, and replay protection;
- server-controlled expiry; client clocks are not trusted;
- HTML escape/sanitize comments, length-limit them, encrypt restricted content, and redact logs;
- append immutable security audit events without legal text or secrets;
- rate limit creation/decision endpoints and alert on repeated unauthorized/conflicting attempts;
- fail closed on missing/superseded Finding, invalid citation/evidence continuity, retired policy, or Skill-version mismatch.

Approval authorizes only the exact requested action. It cannot broaden tool access, model parameters, runtime budgets, document scope, or external side effects beyond registered policy.

## I. Runtime Boundary

Correct future sequence:

```text
Existing Agent Graph
    -> Verified Finding / verified draft Report
    -> deterministic Approval Policy
    -> durable Approval Request
    -> current Agent run ends
    -> authenticated Human Decision
    -> transactional lifecycle/provenance checks
    -> fresh AgentExecutionContext and new Agent run
    -> existing Legal Agent Graph
```

Not allowed:

```text
Human comment -> Prompt -> LLM
Approval -> mutate AgentState -> resume Graph
Approval -> overwrite Finding/Evidence/Citation
LLM says “approved” -> execute action
```

The future continuation input is a server-generated typed approved-action reference plus already permitted verified Finding memory. The comment is audit/user content only. If a new natural-language user request is needed, it becomes a normal new Turn and passes the ordinary request boundary; it is not smuggled through the Decision.

### Future API design (not implemented)

`POST /api/conversations/{id}/approvals`

- only for explicitly allowed user-initiated approval types such as further-analysis scope;
- server recomputes policy and canonical action; browser cannot declare that approval is required or forge Finding/run scope;
- requires idempotency key.

`GET /api/approvals/{id}`

- owner/approver scoped;
- returns safe human-visible action, references, status, expiry, and decision metadata;
- excludes hidden runtime/model content.

`POST /api/approvals/{id}/decision`

- body: `decision`, optional bounded `comment`, `expected_version`, `action_payload_hash`, and idempotency key;
- server supplies actor identity;
- performs one atomic terminal transition;
- approved continuation dispatch is idempotent and bind-once.

An optional list endpoint should be Conversation-scoped and default to pending/recent records. No endpoint may directly set Finding evidence/citation/verification fields.

## J. Evaluation Impact

P4.5 changes no Evaluation Runner. A future HITL evaluation dataset should use deterministic finite scenarios covering all three Approval types and concurrency/security failures.

Metrics:

1. **Approval correctness**: policy creates a request exactly when the typed rule requires it and denies out-of-policy actions.
2. **Wrong approval transition**: count forbidden jumps, terminal overwrites, double decisions, or decisions after expiry; target zero.
3. **Unauthorized continuation**: no new run/release/remediation occurs without matching approved request, authorized actor, and payload hash; target zero.
4. **Decision persistence**: committed status, Decision actor, timestamps, policy/version, and action hash are complete and immutable.
5. **Finding consistency after approval**: category, severity, verification, evidence, and citations remain identical; only allowed status/provenance changes occur.
6. **Conversation audit completeness**: source Turn/run, request, decision/event, Finding/report target, and continuation run are traceable without hidden content.

Required negative cases:

- foreign-user and foreign-Conversation access;
- expired/cancelled approval replay;
- simultaneous approve/reject race;
- approval payload changed after presentation;
- superseded/rejected Finding;
- unsupported Skill scope;
- missing/invalid evidence or citations;
- comment containing prompt injection, HTML/script, secrets, or forged commands;
- duplicate continuation dispatch after an approved retry;
- report released before approval;
- rejection incorrectly changing a verified Finding to `REJECTED`.

Passing finite HITL scenarios must not be described as production-scale reliability evidence.

## K. Migration Strategy

P4.5 performs no migration. A future P4.6 implementation should be additive and staged:

1. **Schema review**: define `approval_requests`, `approval_decisions`, and optionally append-only `approval_events`; complete security/privacy/retention review.
2. **Additive database migration**: foreign keys to Conversation, Turn, optional Finding; run identifiers remain correlation strings until/unless a durable AgentRun table is separately designed.
3. **Constraints/indexes**:
   - indexes on `(conversation_id, status, created_at)` and `(expires_at, status)`;
   - unique Decision per Approval;
   - unique idempotency key within Conversation/actor scope;
   - one blocking pending Approval per Conversation, via partial unique constraint or transactional guard supported by the database;
   - immutable payload hash and policy/version;
   - referential check in service that Turn/Finding share the Conversation.
4. **Repository/service state machine**: compare-and-set transitions, owner/role authorization, expiry worker, cancellation, immutable events, and decision idempotency.
5. **Approval Policy Engine**: deterministic typed rules outside Agent Graph and model prompts.
6. **Conversation guard**: transactionally coordinate `WAITING_APPROVAL`, safe system events, and normal message rejection while blocked.
7. **Continuation dispatcher**: outbox/lease pattern to create at most one fresh run after approval; no graph checkpoint restore.
8. **Opt-in API/UI**: exact-action display, accessible decision UX, CSRF/step-up controls, safe comment handling.
9. **Finite acceptance and rollback**: feature-gated rollout; disabling HITL creation leaves existing records auditable and does not alter P3 paths.

Existing P3 Agent Graph, P4 Conversation/Turn/Finding tables, Task flow, evidence/citation contracts, Gold data, thresholds, and taxonomy remain unchanged. Existing Conversations need no backfill; new approvals are created only for future typed actions.

## L. Runtime Impact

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

Database:
NO

API:
NO

Also unchanged in P4.5: Backend, Frontend, AgentState, Skill Registry/Resolver, SkillWorkflowContext, AgentExecutionContext, Finding Ledger runtime, evidence/citation pipelines, Evaluation Runner, and real-model behavior.

## M. Git Audit

Files Changed:

- P4.5 phase: `docs/reports/P4_5_HITL_APPROVAL_FLOW_DESIGN.md` only.
- Existing uncommitted P4.1–P4.4 implementation and reports preserved unchanged during this phase.

Tests:

- Not required and not run; P4.5 is design-only.
- No Approval runtime or DeepSeek validation was performed.

Commit:

- NO

Push:

- NO

Required validation:

- `git diff --check`: **PASS**
- P4.5 scope verification: **PASS**; only the specified report was added in this phase

## Final Decision

The design places human authorization after verified legal output and before a separately created continuation run. It keeps factual verification, business approval, conversation audit, and Agent execution as distinct authorities. Approval can authorize an exact typed action, but cannot modify legal facts, evidence, citations, Skill policy, hidden state, or Prompt.

P4.5 STATUS:
COMPLETE
