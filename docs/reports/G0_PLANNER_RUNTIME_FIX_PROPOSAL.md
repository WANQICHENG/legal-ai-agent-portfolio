# G0 Planner Runtime Fix Proposal

## Root Cause

The G0 repeated requests failed after Planner chat_json() returned and before Evidence Collector. Planner attempts AgentPlan.model_validate_json(raw), then applies trusted profile policy. ValidationError, ValueError, and TypeError are wrapped as AgentPlanningError and map to HTTP 502.

The trusted request, user/document scope, and fresh AgentState were structurally complete. The failure is the LLM-to-AgentPlan structured-output boundary. The exact invalid field or policy rule is unknown because the current safe logs omit raw output and Pydantic field paths.

## Current Boundary

### Planner Output Pipeline

Planner node -> MetricsInstrumentedLLM -> LLMService.chat_json() -> raw JSON string -> AgentPlan.model_validate_json() -> Planner runtime policy validation.

### LLM Response Type

- AsyncOpenAI chat completion.
- model: configured DeepSeek-compatible model.
- response_format: json_object.
- max_tokens: 4096.
- stream: false.
- timeout: 60 seconds; SDK max_retries: 1.

### Parser and Schema

- Parser: Pydantic model_validate_json(raw).
- Schema: AgentPlan with extra=forbid.
- Policy: only contract_review intent; approved tools only; approved review dimensions only; bounded number of steps.

## AgentPlan Constraints

### Required fields

- intent (must be contract_review)
- party_role (string or null)
- jurisdiction (string)
- review_scope (list)
- assumptions (list)
- missing_context (list)
- steps (list)

### Enums and nested constraints

- review_scope accepts only service_scope, payment, term, renewal, termination, and liability.
- Each step is a discriminated contract_evidence_search or contract_metadata object.
- contract_evidence_search requires non-blank purpose/query and top_k in 1..5.
- extra=forbid applies to the plan and individual steps.

### Potential failure points

1. Invalid JSON despite JSON object mode.
2. Required field missing or wrong JSON type.
3. Unrecognized review dimension, intent, or tool.
4. Extra field rejected by extra=forbid.
5. Search step top_k outside 1..5 or blank purpose/query.
6. Structurally valid plan rejected by the trusted policy/budget checks.

## Prompt Analysis

- JSON requirement: explicit. The prompt says to output only a JSON object conforming to AgentPlan JSON Schema.
- Schema alignment: the complete model JSON Schema, allowed tools, allowed intents, review dimensions, and planner instructions are provided.
- Example: no concrete minimal valid AgentPlan example is provided.
- Potential mismatch: JSON mode guarantees JSON syntax, not semantic adherence to the full discriminated nested schema, enum vocabulary, extra-field prohibition, or runtime allowlist. A broad multi-topic user question can increase plan complexity and increase the chance of an invalid value.

## Current Recovery

| Mechanism | Current behavior |
|---|---|
| Planner retry | None |
| Planner output repair | None |
| Planner fallback | None |
| SDK transport retry | One retry only for API/transport behavior, not schema validation |
| Graph retry | Verifier-driven evidence retrieval retry only; unavailable when Planner fails |

## Options

### Option A - Content-free validation diagnostics

Capture only the validation category and field locations after Planner parsing/policy failure. Do not log prompt, user question, contract content, raw model response, API key, JWT, evidence quote, or exception message.

- Advantages: lowest risk; no change to Planner output acceptance, Agent behavior, cost, or latency; distinguishes JSON syntax, missing/type, enum, extra field, discriminated step, and policy/budget failures.
- Disadvantages: does not itself improve runtime success.
- Security: strong, if only allowlisted error category, field path, and count are retained.

### Option B - Planner output repair

On first validation failure, send the invalid output to a constrained repair call and validate the returned plan again.

- Advantages: can recover some formatting or enum/shape errors.
- Disadvantages: adds an LLM call, latency, cost, new failure modes, and a second Prompt boundary; it must safely constrain/review untrusted model output and must not accidentally include user/contract context in logs.
- Security: medium risk; requires careful redaction and a strict one-attempt bound.
- Current evidence: insufficient to choose a repair design because the field-level failure is not known.

### Option C - Relax AgentPlan Schema

Reduce required fields, enum limits, nested validation, or extra-field rejection.

- Advantages: may reduce immediate validation failures.
- Disadvantages: weakens the trusted execution boundary and can admit unapproved tools/dimensions or malformed planning data; it risks changing runtime behavior without evidence that a constraint is unnecessary.
- Security: highest risk among the options.

## Recommendation

Recommended: Option A first.

Reason: it is the minimum safe P0 step. It preserves the strict AgentPlan security boundary and all existing Agent behavior while collecting the minimum information needed to identify the actual failed constraint. It avoids an ungrounded Prompt, Schema, retry, or repair change.

Risk: low, provided the record is allowlisted and content-free. The design must explicitly reject storing raw output, prompt, question, contract text, evidence, credentials, or provider response bodies.

Expected impact: the next controlled run can classify whether the defect is invalid JSON, required-field/type, enum/tool/dimension, extra field, or policy/budget. It does not claim to make the next run succeed.

Need P0 Implementation: YES.

## P0 Implementation Scope

Do not implement in G0.6.

1. Add a small internal validation-summary mapper at the Planner boundary.
2. Emit/store only: node name, error category, sorted field paths or policy rule name, and error count.
3. Preserve the existing exception type, HTTP 502 mapping, retry count, schema, Prompt, Feature Flag default, and Agent graph.
4. Add deterministic unit tests with synthetic invalid Planner JSON for each allowed summary category.
5. Re-run one authorized controlled runtime request after review. Only then decide whether a bounded repair path is justified.

Option B is a later decision only if diagnostics prove a narrow, repairable formatting/schema failure. Option C is not recommended without evidence that a specific constraint is semantically unnecessary.
