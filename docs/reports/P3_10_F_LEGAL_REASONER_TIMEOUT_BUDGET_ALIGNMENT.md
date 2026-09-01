# P3.10-F LegalReasoner Timeout Budget Alignment

## Summary

P3.10-F confirmed that the P3.10-E Party B blocker was a transport read timeout, then made one bounded, node-specific timeout alignment. LegalReasoner retains its 8192-token output budget and now supplies a 90-second SDK timeout per transport attempt. Planner and Verifier continue to use the shared 60-second SDK default.

The existing SDK `max_retries=1` was not changed. Therefore the old effective timeout envelope was approximately two 60-second transport attempts, while the LegalReasoner-specific envelope is approximately two 90-second attempts plus bounded SDK backoff. No application retry, fallback, repair, or global backend timeout change was added.

All deterministic regressions and evaluations passed. The fixed runtime order was followed exactly: Party B succeeded first, then Comprehensive succeeded as the control. Both passed Verifier, Evidence, citation, unsupported-claim, token-ceiling, and finish-reason gates.

Final result: **COMPLETE**.

## P3.10-E Baseline

P3.10-E established:

```text
SaaS Comprehensive:
status=SUCCESS
configured_max_output_tokens=8192
output_tokens=4242
finish_reason=stop
LegalReasoner latency=38.202s
total_latency=78.642s

SaaS Party B:
status=FAILED
safe_category=llm_timeout
root_cause_class=ReadTimeout
LegalReasoner latency=120.786s
total_latency=128.570s
provider status=unavailable
usage metadata=unavailable
```

The Comprehensive result proved that 8192 fixed at least one real 4096-token ceiling failure. Party B became the only timeout blocker.

## Timeout Chain

The complete runtime path and timeout layers are:

```text
LegalReasoner
→ MetricsInstrumentedLLM
→ LLMService.chat_json_with_metadata
→ openai AsyncOpenAI 2.54.0
→ httpx 0.28.1
→ provider
```

Before P3.10-F:

```text
LegalReasoner SDK timeout: 60s per transport attempt
Planner SDK timeout: 60s per transport attempt
Verifier SDK timeout: 60s per transport attempt

HTTP connect timeout: 60s
HTTP read timeout: 60s
HTTP write timeout: 60s
HTTP pool timeout: 60s

SDK max_retries: 1
Agent node timeout: none
Backend AI connect timeout: 5s
Backend AI read timeout: 120s
Backend write/pool timeout: not separately configured
```

The scalar `AsyncOpenAI(timeout=60.0)` instantiates `httpx.Timeout(timeout=60.0)`, setting all four httpx stages to 60 seconds. The installed OpenAI SDK retries timeout exceptions while retries remain; `max_retries=1` therefore permits two transport attempts for one logical SDK call.

## Root Cause Evidence

Existing P3.10-E evidence, with no diagnostic re-call, showed:

```text
exception_class=AgentCoreExecutionError
safe_category=llm_timeout
root_cause_class=ReadTimeout
elapsed LegalReasoner time=120.785516s
configured read timeout=60s per attempt
SDK max_retries=1
provider response status=unavailable
usage metadata=unavailable
```

Code propagation is:

```text
httpx.ReadTimeout
→ openai.APITimeoutError
→ LLMServiceError
→ AgentCoreExecutionError
```

The OpenAI SDK implementation catches the httpx timeout, consumes the one configured retry, and raises `APITimeoutError` from the final timeout. LLMService then raises `LLMServiceError` from that SDK exception. The safe diagnostic walker follows `__cause__` to `ReadTimeout`.

The 120.786-second LegalReasoner duration matches two exhausted 60-second read windows plus bounded retry overhead.

```text
Party B root cause: READ_TIMEOUT
Configured boundary actually reached: YES
Party B ReadTimeout occurred at layer: httpx read, wrapped by OpenAI SDK
```

## Previous Timeout Configuration

```text
Global LLM SDK timeout: 60s per transport attempt
Global SDK max_retries: 1

LegalReasoner:
max_output_tokens=8192
timeout=60s per transport attempt
effective timeout envelope≈120s plus retry backoff

Planner:
max_output_tokens=4096
timeout=60s per transport attempt

Verifier:
max_output_tokens=4096
timeout=60s per transport attempt
```

The timeout was a shared client default that predated the LegalReasoner 8192 output budget.

## New Timeout Configuration

```text
LegalReasoner:
max_output_tokens=8192
timeout=90s per transport attempt
effective timeout envelope≈180s plus existing bounded retry backoff

Planner:
max_output_tokens=4096
timeout=60s per transport attempt
changed=NO

Verifier:
max_output_tokens=4096
timeout=60s per transport attempt
changed=NO

SDK max_retries=1
changed=NO

Backend connect/read timeout=5s/120s
changed=NO
```

The 90-second value is explicit, finite, and node-specific. It aligns the former approximately 120-second logical SDK envelope to approximately 180 seconds without setting a single 180-second transport wait, without allowing 600 seconds, and without changing the existing retry count. The successful Party B request completed its LegalReasoner call in 48.417 seconds, well inside the dedicated per-attempt boundary.

LLMService rejects non-finite, non-positive, boolean, and greater-than-300-second timeout arguments. LegalReasoner itself uses the much lower explicit 90-second value.

## Token Budget

The P3.10-E token hardening is retained unchanged:

```text
LegalReasoner max_output_tokens=8192
Planner max_output_tokens=4096
Verifier max_output_tokens=4096
16384 used=NO
unlimited used=NO
```

Runtime utilization:

| Scenario | Output tokens | Budget | Utilization | Finish reason |
| --- | ---: | ---: | ---: | --- |
| Party B | 5954 | 8192 | 72.68% | `stop` |
| Comprehensive | 4214 | 8192 | 51.44% | `stop` |

Neither reached the ceiling.

## Runtime Behavior Boundary

```text
Prompt changed: NO
Schema changed: NO
Model changed: NO
Provider changed: NO
Temperature changed: NO
Retriever changed: NO
Skill/Review Mode changed: NO
Agent Graph changed: NO
Planner behavior changed: NO
Verifier behavior changed: NO
SDK retry changed: NO
Application retry added: NO
JSON/Markdown repair added: NO
reasoning_content fallback added: NO
Backend global timeout changed: NO
```

The only runtime behavior change is the LegalReasoner-specific finite timeout passed with its existing 8192 output budget.

## Deterministic Regression

Targeted timeout/LegalReasoner tests:

```text
46 passed, 22 subtests passed
```

Coverage verifies:

- LegalReasoner supplies `max_tokens=8192` and `timeout_seconds=90.0`.
- Default LLM calls still supply 4096 and 60 seconds.
- Planner and Verifier retain default timeout/budget behavior.
- Normal structured output makes exactly one mocked provider call.
- ReadTimeout remains `llm_timeout`.
- Safe metrics record `configured_timeout_ms=90000`, `timeout_stage=read`, and `timeout_type=ReadTimeout`.
- The metrics layer invokes its delegate once and adds no retry/fallback.
- `None`, zero, negative, infinity, boolean, and 600-second timeout values are rejected.
- Prompt, response body, Evidence, and credentials are absent from metrics.

Full regression:

```text
AI service: 533 passed, 45 subtests passed
Backend: 58 tests passed, BUILD SUCCESS
Frontend type-check: PASS
Frontend build: PASS
Failures: 0
Errors: 0
```

## Evaluation Regression

All current allowed evaluation modes passed without Gold, fixture, scoring, or threshold changes:

- Legal: 6 cases; risk/citation/evidence metrics 1.0; unsupported claim rate 0.0.
- Legal Retrieval: 10 cases; recall/law/version/source accuracy 1.0.
- Legal Agent: 4 cases; retrieval, citation, grounding, and severity metrics 1.0; unsupported claim rate 0.0.
- Skill: 3/3 passed, overall score 1.0.
- Scene Skill: 9/9 passed.
- Review Mode: 14/14 passed, unauthorized scope rate 0.0.

## Party B Validation

Exactly one Party B attempt was executed first.

```text
status=SUCCESS
run_id=0215c764-d97c-408a-9d4d-361958704536
perspective=party_b
perspective_markers=[operational_burden]

LegalReasoner:
status=SUCCESS
configured_max_output_tokens=8192
configured_timeout_ms=90000
output_tokens=5954
finish_reason=stop
output_budget_utilization=0.726806640625
latency=48.417s
timeout_stage=none
timeout_type=none

Verifier:
status=SUCCESS
latency=21.852s

total_latency=81.319s
verified_issue_count=4
Evidence validity=1.0
Legal Citation validity=1.0
Unsupported legal claims=0
retry after failure=NO
```

No timeout, `finish_reason=length`, truncated JSON, or empty response occurred.

## Comprehensive Control Validation

Exactly one Comprehensive control attempt was executed only after Party B passed.

```text
status=SUCCESS
run_id=bf4a97cc-bce8-4d6a-be3c-fc58c1e3e63d
perspective=neutral

LegalReasoner:
status=SUCCESS
configured_max_output_tokens=8192
configured_timeout_ms=90000
output_tokens=4214
finish_reason=stop
output_budget_utilization=0.514404296875
latency=35.248s
timeout_stage=none
timeout_type=none

Verifier:
status=SUCCESS
latency=41.952s

total_latency=90.992s
verified_issue_count=2
Evidence validity=1.0
Legal Citation validity=1.0
Unsupported legal claims=0
```

No timeout, `finish_reason=length`, truncated JSON, or empty response occurred.

## Latency Impact

| Scenario | Baseline reasoner | P3.10-F reasoner | Delta | Baseline total | P3.10-F total | Delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Party B | 120.786s failed | 48.417s success | -72.369s | 128.570s failed | 81.319s success | -47.251s |
| Comprehensive | 38.202s success | 35.248s success | -2.954s | 78.642s success | 90.992s success | +12.350s |

Verifier latency:

```text
Party B: previously not entered → 21.852s PASS
Comprehensive: 25.361s → 41.952s, delta +16.591s
```

Reliability, not speed, was the phase objective. Both runs remained finite and completed without exhausting the 90-second LegalReasoner per-attempt boundary.

## Evidence Validation

```text
Party B Evidence validity=1.0
Comprehensive Evidence validity=1.0
Invalid Evidence references=0
```

Both reports bind every verified issue to trusted runtime Evidence from the correct isolated document.

## Legal Citation Validation

```text
Party B Legal Citation validity=1.0
Comprehensive Legal Citation validity=1.0
Unsupported legal claims=0
```

All emitted citations retained trusted source URLs, versions, article identifiers, and content hashes. No verified issue asserted an unsupported legal claim.

## Security Audit

Added timeout telemetry is content-free and allowlisted:

- `configured_timeout_ms`
- `elapsed_ms`
- `timeout_stage`
- `timeout_type`
- `configured_max_output_tokens`
- `output_tokens`
- `finish_reason`
- `output_budget_utilization`

It does not record prompts, messages, response bodies, reasoning, contract text, Evidence text, legal text, authorization/JWT, API keys, passwords, or provider credentials.

Timeout type and stage are derived only from allowlisted exception class names. Runtime reports retain no ephemeral account password or JWT.

## Known Limitations

- This is a two-attempt controlled validation, not a statistical reliability benchmark.
- The OpenAI SDK's existing `max_retries=1` remains; P3.10-F did not redesign retry policy.
- The effective timeout envelope includes SDK retry backoff and is not an Agent-level wall-clock deadline.
- Backend read timeout remains 120 seconds. Both successful requests returned normally; no backend timeout change was required or authorized.
- A future recurrence of ReadTimeout, `length`, truncated JSON, or empty response must not trigger 16384 tokens, 300-second timeouts, or added retry. It would require output-contract/batching/architecture analysis.

## Final Decision

All required implementation, deterministic, evaluation, Party B, Comprehensive, Evidence, citation, and unsupported-claim gates passed.

```text
Commit: NO
Push: NO
P3.10-F STATUS: COMPLETE
```
