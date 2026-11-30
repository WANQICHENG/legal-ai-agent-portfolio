# P3.10-E LegalReasoner Output-Length Runtime Hardening

## Summary

P3.10-E implemented one bounded, node-specific runtime change: LegalReasoner JSON output budget increased from 4096 to 8192 tokens. Planner and Verifier remain at the shared 4096-token default. Prompt, schema, model, provider, temperature, timeout, retry, Agent Graph, retrieval, Skill Policy, and Review Mode were not changed.

All deterministic, backend, frontend, and offline evaluation regressions passed. The fixed real-runtime matrix did not pass its mandatory gate: SaaS Comprehensive succeeded, but SaaS Party B failed with a provider read timeout. Neither scenario was retried. The budget was not increased again.

Final result: **BLOCKED**.

## P3.10-D Evidence

Existing P3.10-D evidence was reused without making another DeepSeek request during diagnosis:

- A2 SaaS Comprehensive: `llm_empty_response / CONTENT_EMPTY_STRING`, `finish_reason=length`, `output_tokens=4096`.
- SaaS Party B: `llm_structured_output / TRUNCATED_JSON`, `finish_reason=length`, `output_tokens=4096`.

Therefore:

```text
A2 token ceiling reached: YES
Party B token ceiling reached: YES
```

Both failures ended exactly at the old configured ceiling.

## Token Configuration Audit

```text
Model: deepseek-v4-flash
Current LegalReasoner max output tokens before P3.10-E: 4096
Where configured: ai-service/app/services/llm_service.py, JSON_MAX_TOKENS
Is shared with Planner: YES

Planner max output tokens: 4096
Verifier max output tokens: 4096
```

The runtime path is:

```text
LegalReasoner
→ MetricsInstrumentedLLM
→ LLMService.chat_json_with_metadata
→ AsyncOpenAI.chat.completions.create
```

The current official DeepSeek model page lists JSON Output support for `deepseek-v4-flash` and a maximum output well above 8192, while the official WorkBuddy integration example uses `maxOutputTokens: 8192`. The selected value is therefore a conservative bounded budget supported by the current provider/model documentation:

- [DeepSeek Models & Pricing](https://api-docs.deepseek.com/quick_start/pricing)
- [DeepSeek WorkBuddy integration](https://api-docs.deepseek.com/quick_start/agent_integrations/workbuddy/)
- [DeepSeek Chat Completion API](https://api-docs.deepseek.com/api/create-chat-completion/)

## Root Cause

P3.10-D established a direct causal chain for both observed failures:

```text
LegalReasoner
→ provider reaches configured 4096 output-token ceiling
→ finish_reason=length
→ empty usable content or truncated JSON
→ Structured Output contract fails
```

The failure was not caused by Markdown fences, missing repair logic, lowered schema tolerance, Skill selection, Review Mode resolution, retrieval, or Verifier behavior.

Schema audit:

- Top-level required fields: `issues`.
- Per-issue required fields: `clause`, `risk`, `severity`, `evidence_ids`, `suggestion` (5).
- Per-issue optional/defaulted fields: `legal_evidence_ids`, `requires_legal_evidence`, `risk_category`, `recommendation_focus` (4).
- Maximum expected issues: no schema-level maximum is defined.
- Duplicated evidence/legal prose: none. The model emits ID references, not contract quotes, pages, filenames, document IDs, legal article text, or source metadata.
- Trusted runtime regeneration: `candidate_id`, bound Evidence objects, and verified Legal Citations are generated after model output. The prompt already forbids the model from emitting those fields.
- No schema field was removed or weakened.

## Minimal Runtime Change

The global JSON default remains:

```text
JSON_MAX_TOKENS = 4096
```

LegalReasoner now explicitly supplies:

```text
LEGAL_REASONER_MAX_TOKENS = 8192
```

`LLMService.chat_json` and `chat_json_with_metadata` accept a positive bounded integer argument. Omitted calls retain 4096. Invalid unbounded/non-positive values such as `None`, zero, negative integers, and booleans are rejected.

Safe response and call metadata now includes:

- `configured_max_output_tokens`
- `output_tokens`
- `finish_reason`
- `output_budget_utilization = output_tokens / configured_max_output_tokens`

## Behavior Boundary

The only production behavior change is a larger bounded output budget for LegalReasoner.

```text
Prompt changed: NO
Schema changed: NO
Skill behavior changed: NO
Review Mode changed: NO
Retriever changed: NO
Graph changed: NO
Planner changed: NO
Verifier changed: NO
Model changed: NO
Provider changed: NO
Temperature changed: NO
Retry changed: NO
Timeout changed: NO
JSON repair added: NO
Fallback added: NO
```

Planner and Verifier continue to omit the node override and therefore use 4096.

## Deterministic Tests

Targeted tests:

```text
44 passed, 16 subtests passed
```

Coverage includes:

- LegalReasoner passes 8192.
- Default JSON calls remain 4096.
- Planner and Verifier retain their existing default behavior.
- Explicit budget reaches the provider request.
- Budget, output count, finish reason, and utilization are recorded without content.
- `None`, zero, negative, and boolean budgets are rejected.
- Existing `finish_reason=length`, empty-response, and truncated-JSON diagnostics remain valid.
- Metrics contain neither prompts, evidence, nor model response bodies.

Full AI service:

```text
531 passed, 39 subtests passed
0 failures
0 errors
```

Backend:

```text
58 tests passed
BUILD SUCCESS
```

Frontend:

```text
npm run type-check: PASS
npm run build: PASS
```

## Evaluation Regression

All existing deterministic evaluation modes passed without Gold or scoring changes:

- Legal: 6 cases; risk/citation/evidence primary metrics 1.0; unsupported claim rate 0.0.
- Legal Retrieval: 10 cases; recall, law accuracy, version accuracy, and citation source accuracy 1.0.
- Legal Agent: 4 cases; retrieval, citation integrity, grounding, and severity metrics 1.0; unsupported claim rate 0.0.
- Skill: 3/3 passed; overall score 1.0.
- Scene Skill: 9/9 passed.
- Review Mode: 14/14 passed; unauthorized scope rate 0.0.

## Real Runtime Verification

Exactly two fixed product-path attempts were executed. There were no retries.

| Scenario | Status | Run ID | LegalReasoner budget | Output tokens | Finish reason | Total latency |
| --- | --- | --- | ---: | ---: | --- | ---: |
| SaaS Comprehensive | SUCCESS | `e64b1843-a046-4419-bced-0492e688a6f5` | 8192 | 4242 | `stop` | 78.642s |
| SaaS Party B | FAILED | `671c8a94-76ea-40cd-98d8-03a357bb988a` | 8192 | unavailable | unavailable | 128.570s |

Comprehensive entered and passed Verifier. Party B failed in LegalReasoner with:

```text
root_cause_class=ReadTimeout
safe_category=llm_timeout
LegalReasoner duration=120.786s
Verifier not entered
```

Party B did not return provider usage or a finish reason, so there is no evidence that it reached the new ceiling. Its failure nevertheless triggers the mandatory BLOCKED decision. It was not rerun.

## Token Utilization

SaaS Comprehensive:

```text
configured_max_output_tokens=8192
output_tokens=4242
finish_reason=stop
output_budget_utilization=0.517822265625 (51.78%)
new ceiling reached=NO
```

SaaS Party B:

```text
configured_max_output_tokens=8192
output_tokens=unavailable
finish_reason=unavailable
output_budget_utilization=unavailable
failure=ReadTimeout
```

The successful Comprehensive result required 4242 output tokens, directly exceeding the former 4096 limit by 146 tokens while finishing normally. This is concrete evidence that the bounded increase addressed that scenario's former length failure.

## Latency Impact

Comparison with the directly corresponding P3.10-D failures:

| Scenario | Before reasoner | After reasoner | Delta | Before total | After total | Delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Comprehensive A2 → P3.10-E | 41.222s | 38.202s | -3.020s | 54.805s | 78.642s | +23.837s |
| Party B → P3.10-E | 40.162s | 120.786s | +80.624s | 56.449s | 128.570s | +72.121s |

For additional successful-run context, P3.10-D Comprehensive A1 was 35.276s in LegalReasoner and 77.364s total. P3.10-E Comprehensive changed those values by +2.926s and +1.278s respectively.

No performance-related production setting was changed.

## Evidence / Citation Validation

SaaS Comprehensive:

```text
verified_issue_count=4
Verifier PASS=YES
Evidence validity=1.0
Legal Citation validity=1.0
Unsupported legal claims=0
```

SaaS Party B produced no verified report:

```text
verified_issue_count=not available
Verifier PASS=NO (not entered)
Evidence validity=not evaluable
Legal Citation validity=not evaluable
Unsupported legal claims in verified output=not evaluable
```

The absence of a Party B verified result independently fails the mandatory acceptance gate.

## Security Audit

The added runtime metrics contain only allowlisted scalar metadata. They do not store:

- prompt or messages
- raw model output
- reasoning text
- contract text
- Evidence or legal text
- JWT or authorization headers
- API keys
- passwords

The response envelope retains only presence flags, lengths, token counts, safe finish reason, safe model/provider identifiers, bounded request ID, duration, and the configured budget/utilization. The validation trace uses the same content-free fields.

The controlled harness creates a random ephemeral account in memory for the request and does not write its password or JWT into reports or traces.

## Known Limitations

- Party B failed with a provider read timeout under the unchanged timeout/retry policy.
- Because the phase explicitly forbids timeout, retry, prompt, schema, model, provider, and architecture changes, P3.10-E cannot address that failure.
- A timeout yields no provider output usage or finish reason; new-ceiling utilization for Party B is unknown.
- Two controlled attempts are a bounded validation, not a statistical reliability benchmark.
- No automatic repair, fallback, Markdown stripping, reasoning fallback, or retry was introduced.
- The budget must not be increased from 8192 to 16384 based on this result; any further work requires a new diagnosis and architecture decision.

## Final Decision

The implementation and all deterministic gates passed. Comprehensive demonstrated that the 8192 LegalReasoner budget can convert the former 4096 length failure into a normal, verified response. However, the fixed Party B attempt failed with `llm_timeout`, so both required runtime scenarios did not succeed.

```text
Commit: NO
Push: NO
P3.10-E STATUS: BLOCKED
```
