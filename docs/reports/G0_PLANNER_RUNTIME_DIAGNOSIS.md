# G0 Planner Runtime Failure Diagnosis

## Failure

- Failure window: 2026-08-24 local time, after Document #26 was created at 16:01:14 and before the next fixture was created at 16:03:34.
- Request ID: not available. The current API/service logs do not generate or persist a request correlation ID.
- Trace IDs:
  - c3ae78db-e532-45dd-96d5-50ce31997587
  - 3710fa64-6342-47d7-8ca2-f1c64556cea7
  - 52c2dc19-e6c7-4aab-872a-753173cc88c0
- HTTP result: 502 for each repeated Backend Agent request.
- Error type: AgentPlanningError, classified by execution tracing as VALIDATION_ERROR.
- Public validation message: Agent contract review failed.
- Internal Planner wrapper message: planner returned an invalid structured plan.

## Runtime Flow

1. Browser/API request calls POST /api/documents/{id}/agent with a non-blank question.
2. Backend resolves the authenticated owner and owned Document, then sends skill, question, top_k=5, and context.document_id to AI Service with trusted internal headers.
3. AI Service adds trusted user_id and creates a fresh Agent Core V2 runner invocation.
4. AgentCoreRunner creates a new AgentRuntimeContext and a complete AgentState for every call.
5. Planner builds its JSON-schema prompt, calls chat_json(), parses the raw result as AgentPlan, then validates runtime policy.
6. Planner failure propagates as AgentPlanningError; the AI endpoint maps AgentCoreError to HTTP 502.

## Planner Input Contract

### Required AgentPlan fields

- intent: literal contract_review
- party_role: string or null
- jurisdiction: string
- review_scope: list of enumerated review dimensions
- assumptions: list of strings
- missing_context: list of strings
- steps: discriminated list of contract_evidence_search or contract_metadata steps

### Additional constraints

- AgentPlan, each step, and related input models use extra=forbid.
- Evidence search steps require non-blank purpose/query and top_k between 1 and 5.
- Runtime policy rejects an intent, tool, or review dimension outside the commercial review profile; it also enforces the trusted tool budget.

### Validation Location

Planner.plan() calls AgentPlan.model_validate_json(raw) immediately after chat_json(). It catches Pydantic ValidationError, ValueError, and TypeError and wraps them as AgentPlanningError. The execution trace classifier maps that exception class to VALIDATION_ERROR.

## Difference Analysis

| Field | Successful Task #27 initial analysis | Repeated Agent request failures | Impact |
|---|---|---|---|
| Backend question | Fixed Chinese upload review instruction | Fixed English multi-topic contract-risk question | The question is the material Planner prompt difference and can influence model JSON shape/content. |
| top_k in AI request | 20 | 5 | Not a Planner-state input. AgentCoreRunner uses its own trusted max_evidence budget, so this is not evidence of a Planner input defect. |
| user/document IDs | User #5 / Document #27 on the successful task | User #4 / Document #26 for the three failures | Both are numeric, non-blank, owned/scoped contexts; no missing scope error occurred. |
| skill | commercial-legal.review | commercial-legal.review | Same. |
| runtime mode/budgets | Fresh BATCH_REVIEW context with fixed trusted limits | Same construction on every request | Same. |
| conversation/history | None | None | Agent Core does not restore historical Task State. |
| contract/legal evidence at Planner stage | Not yet collected | Not yet collected | Planner failure happens before retrieval; evidence cannot be the direct validation input. |

## Validation Error Evidence

- All three direct Agent runs reached the Planner node and failed with VALIDATION_ERROR.
- The failure happens after a real chat_json() call and before Evidence Collector, so the request did not fail Backend request validation, ownership validation, or document-scope validation.
- Two earlier upload-backed runs reached LegalReasoner instead, demonstrating that the same runner/state-construction path can pass Planner on other model responses.
- The exact underlying Pydantic field error cannot be recovered from current retained logs: raw model JSON, prompt, and exception details are intentionally not logged; in-memory traces were removed by the later AI Service restart.

## Root Cause

Root Cause Category: C

Evidence: the trusted request and fresh State are structurally complete. The failing boundary is the strict LLM-to-AgentPlan structured-output validation/policy boundary. The observed model output in the repeated calls did not satisfy AgentPlan parsing or policy requirements and was therefore rejected as designed.

This diagnosis does not prove that the schema is semantically wrong or that a particular field is too strict. It proves that strict Planner structured-output validation is the failing layer, while the exact invalid/missing/disallowed field is unavailable under the current safe logging policy.

## Impact

- The request returns a generic HTTP 502 rather than a verified report.
- Graph execution stops before Evidence Collector, Legal Retriever, LegalReasoner, Verifier, and report adaptation.
- No contract retrieval or citation result is produced for the three failed direct calls.
- The successful Task #27 shows the upload-backed route can complete, so this is not a universal document scope, authentication, or persistence failure.

## Recommended Fix Scope

Do not implement in this phase.

The smallest future P0 investigation scope is Planner structured-output reliability and safe field-level validation observability only:

1. retain a content-free validation summary (error type and field path, not raw prompt/output);
2. use that summary to distinguish invalid JSON, missing required fields, invalid literals/enums, forbidden extra fields, or policy rejection;
3. reproduce with a controlled test double before changing any Prompt, schema, retry policy, or runtime behavior.

Do not change authentication, document ownership, retrieval, citation binding, Feature Flag defaults, or database schema as a response to this diagnosis.
