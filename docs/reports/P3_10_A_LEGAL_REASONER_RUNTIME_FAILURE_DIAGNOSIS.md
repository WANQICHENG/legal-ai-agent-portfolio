# P3.10-A LegalReasoner Runtime Failure Diagnosis

## Summary

P3.10-A traced the real product call path, explained why the retained failure was
`LLMServiceError / UNKNOWN`, added bounded content-free cause-aware diagnostics,
and performed one permitted controlled SaaS + Comprehensive request after all
regression and runtime gates passed.

The new run failed once at `legal_reasoner`, but the failure is no longer
unknown. Its safe diagnostic was:

- top-level runtime exception: `AgentCoreExecutionError`;
- node exception and root cause: `LLMEmptyResponseError`;
- safe category: `llm_empty_response`;
- coarse execution category: `LLM_ERROR`;
- HTTP response: 502 with the existing generic public detail;
- validation error count: 0;
- HTTP status from an upstream error: none.

For the requested top-level taxonomy, the root cause class is **UPSTREAM**, with
the more precise subtype **EMPTY_RESPONSE**. The SDK call returned far enough
for `LLMService.chat_json_with_metadata()` to inspect completion choices, but no
non-blank `message.content` was available. JSON decoding, Pydantic validation,
and professional policy validation were not reached.

P3.10-A is complete as a diagnosis. P3.10 quality validation remains blocked
until the empty-response condition is investigated in a separately scoped
follow-up.

## P3.10 Failure Evidence

The four earlier P3.10 attempts all reached Planner and Skill Runtime, then
failed in LegalReasoner around 40 seconds and surfaced as `LLMServiceError`,
`UNKNOWN`, and HTTP 502. Those four scenarios were not rerun.

The single P3.10-A run used the existing synthetic
`runtime-saas-comprehensive` fixture through the normal Spring Boot JWT,
upload, async task, AI upload, and Agent Skill product path. It created backend
document/task 32, vector document
`75015e1f-3c5e-400b-a4d5-0eea4d2bdf0b`, and Agent run
`25b091ad-a32b-47c4-8bc5-b31281c36630`.

Observed safe trace:

- Planner: success, 9.967 seconds;
- Skill Selection: success;
- Skill Execution: success;
- LegalReasoner: failed, 38.124 seconds;
- Agent trace: failed, 49.538 seconds;
- product-client elapsed time: 50.439 seconds;
- attempt count: exactly 1;
- failure: `LLMEmptyResponseError / llm_empty_response`;
- public response: existing HTTP 502 `Agent contract review failed`.

No second request was sent. Both local services were stopped after the safe
trace was read.

## LegalReasoner Call Chain

The real call chain is:

```text
Spring DocumentAnalysisProcessor
-> POST /agent/skill/chat
-> ContractReviewExecutor
-> AgentCoreRunner.run
-> compiled Agent Core graph
-> traced_node("legal_reasoner")
-> LegalReasoner.reason
-> MetricsInstrumentedLLM.chat_json
-> LLMService.chat_json_with_metadata
-> AsyncOpenAI.chat.completions.create
-> completion.choices[0].message.content (or no choice)
-> LLMService._require_content
-> LLMEmptyResponseError
-> traced_node failure classification
-> AgentCoreExecutionError (raise ... from exc)
-> Agent Skill API generic HTTP 502 mapping
```

`MetricsInstrumentedLLM` selects `chat_json_with_metadata` because the concrete
`LLMService` exposes it. The real failure occurred at the content-presence gate,
after the provider call and before `ModelCandidateAnalysis.model_validate_json`.

## Exception Mapping Audit

Before P3.10-A, SDK `APIError` subclasses were uniformly wrapped as
`LLMServiceError` using `raise ... from exc`. The cause was therefore preserved
in live memory, but node lifecycle logging and execution-trace classification
looked only at the outer exception. A top-level `LLMServiceError` matched no
known branch and became `unexpected` / `UNKNOWN`. The API then caught the final
`AgentCoreError` and intentionally returned a generic 502.

P3.10-A added one shared safe classifier that traverses bounded `__cause__` and
`__context__` chains without reading exception messages. It distinguishes:

- `llm_transport`: OpenAI connection errors and HTTPX transport errors;
- `llm_timeout`: OpenAI, HTTPX, or built-in timeout errors;
- `llm_upstream`: OpenAI status errors, with safe HTTP status when present;
- `llm_structured_output`: JSON decode and Pydantic `json_*` failures;
- `llm_schema_validation`: other Pydantic output validation failures;
- `llm_empty_response`: explicit non-blank content gate failure;
- `llm_policy`: explicit professional candidate policy failure;
- `internal`: explicitly diagnosed local adapter stage;
- `unknown`: no evidence-supported mapping.

Stable coarse trace behavior is retained: transport/upstream/empty response map
to `LLM_ERROR`, timeout maps to `TIMEOUT`, and structured/schema/policy maps to
`VALIDATION_ERROR`.

```text
Original exception visibility: YES (after safe diagnostics; previously not retained)
Cause chain preserved: YES
Category mapping complete: YES for the implemented, SDK-supported paths
```

No `raise ... from exc` loss was found. `LLMServiceError` did erase the outer
class identity but not its cause. The old `UNKNOWN` was caused by classifiers
that did not traverse that cause. Invalid JSON and Pydantic errors are not
wrapped as `LLMServiceError`; LegalReasoner wraps those as `AgentReasoningError`
with the validation error preserved as its cause.

## Structured Output Audit

The LegalReasoner structured path is:

```text
usable raw content
-> ModelCandidateAnalysis.model_validate_json
-> Pydantic JSON/schema checks
-> professional candidate allowlist checks
-> trusted runtime CandidateRiskIssue construction
```

Diagnostics record only error count, safe field paths, and Pydantic error codes.
They never record raw output. Invalid JSON maps to `llm_structured_output`;
missing/invalid schema fields map to `llm_schema_validation`; explicit risk or
recommendation allowlist violations map to `llm_policy`.

The real P3.10-A run recorded zero validation errors and failed before raw
content reached `model_validate_json`. Structured output, schema, and policy are
therefore excluded as the cause of this run.

## Transport Audit

Runtime facts before the sole real request:

- `DEMO_NETWORK_MODE=DIRECT` in the running AI process;
- `AGENT_CORE_V2_ENABLED=true`;
- upper- and lower-case HTTP/HTTPS/ALL proxy variables unset in that process;
- `NO_PROXY` scoped to DeepSeek hosts;
- direct DeepSeek probe: expected HTTP 401 in 0.135 seconds;
- DeepSeek base URL: `https://api.deepseek.com`;
- model: `deepseek-v4-flash`;
- API key configured: yes, value not printed;
- HTTPX `trust_env=true`, but the AI child had no proxy variables;
- OpenAI SDK 2.54.0 and HTTPX 0.28.1 (audited installed versions).

Deterministic tests prove that wrapped `APIConnectionError` and
`RemoteProtocolError` now map to `llm_transport`, including the historical
peer-closed/incomplete-read family. The real run did not produce any connection
or transport exception. It cannot be classified as the same historical
transport failure.

## Timeout Audit

```text
Configured timeout:
  OpenAI SDK request timeout = 60.0 seconds
  OpenAI SDK max_retries = 1
  Backend connect timeout = 5 seconds
  Backend read timeout = 120 seconds
  validation client task deadline = 300 seconds
  separate LegalReasoner/node timeout = none found
  separate AI endpoint timeout = none found
Observed failure duration:
  LegalReasoner = 38.124 seconds
  Agent trace = 49.538 seconds
  product client = 50.439 seconds
Likely timeout: NO for the P3.10-A run
```

The explicit root exception is `LLMEmptyResponseError`, not
`APITimeoutError`, `ReadTimeout`, or backend/client timeout. The ~38-second node
failure does not equal any configured boundary. Earlier ~40-second failures
were unproven before P3.10-A; the new evidence supports empty response for the
single diagnostic run only and does not retroactively prove all four earlier
failures were identical.

## Diagnostic Changes

- Added a bounded, thread-safe, content-free LegalReasoner diagnostic collector.
- Added shared cause-aware classification used by lifecycle logs, execution
  trace, and LLM metrics.
- Added explicit `LLMEmptyResponseError`, preserving the existing
  `LLMServiceError` catch contract.
- Added an explicit professional-policy error subtype, preserving `ValueError`
  and `AgentReasoningError` behavior.
- Replaced provider `logger.exception` with safe typed/status logging that does
  not serialize exception messages or response bodies.
- Enhanced the validation-only wrapper with safe root-class/category metadata.
- Added validation-only single-case selection so the permitted real check could
  not run the five-case matrix.

Success behavior, prompts, policies, graph topology, model, token limit,
temperature, timeout, retry configuration, provider, endpoint, retriever,
citation, and verifier were not changed.

## Tests

All functional regression gates passed:

- targeted LegalReasoner/trace/metrics tests: 36 passed;
- validation asset plus new diagnostic tests: 12 passed;
- full AI service `venv/bin/pytest -q -s`: 510 passed and 23 subtests passed;
- backend `mvn test`: 58 passed;
- frontend `npm run type-check`: passed;
- frontend `npm run build`: passed (existing Rollup annotation/chunk warnings);
- Skill evaluation: 3/3, overall 1.0;
- Legal evaluation: 6 cases, listed quality metrics 1.0 and unsupported claim
  rate 0.0;
- Legal retrieval: 10 cases, existing `wrong_law_rate=0.2`, other listed
  metrics 1.0;
- Legal Agent benchmark: 4 cases, listed metrics 1.0 and unsupported claim rate
  0.0;
- Scene Skill behavior: 9/9, configuration accuracy 1.0;
- Review Mode: 14/14, unauthorized scope rate 0.0.

Deterministic failure tests cover wrapped `APIConnectionError`,
`APITimeoutError`, HTTP 503, empty response, invalid JSON, schema validation,
policy, internal, and unknown. They also prove the original exception and
public response contract remain unchanged and diagnostic logs exclude supplied
sensitive marker strings.

## Optional Real Validation

Executed: YES, exactly once.

Scenario: existing synthetic SaaS + Comprehensive fixture.

Result: failed once with `LLMEmptyResponseError`, safe category
`llm_empty_response`, coarse category `LLM_ERROR`, and existing HTTP 502. The
safe trace contains no prompt, contract content, evidence quote, legal text,
raw model output, request/response body, JWT, API key, password, or cookie.

The test created an ephemeral local user and isolated failed document/task 32.
Credentials were process-only and not retained. No retry or second scenario was
submitted.

## Root Cause Classification

**ROOT CAUSE CLASS: UPSTREAM**

Precise subtype: **EMPTY_RESPONSE** (`LLMEmptyResponseError` /
`llm_empty_response`).

Evidence supports only this bounded statement: the OpenAI-compatible completion
call returned without an SDK API/transport/timeout exception, but
`completion.choices[0].message.content` was absent or blank (or the choices list
was empty), so the local non-empty-content gate failed before JSON parsing.
Current safe evidence does not distinguish an empty choices list from a choice
with blank content, and it does not expose a safe finish reason because the
existing code checks content before logging finish metadata.

This run provides no evidence for transport, timeout, HTTP 5xx, JSON decode,
schema validation, policy validation, or internal adapter failure.

## Security Audit

The new diagnostic event schema is allowlisted and bounded. It records event
and component names, node, run ID, stage, exception classes, safe category,
duration, validation counts/paths/codes, optional HTTP status, unavailable retry
attempt as `None`, and timestamp.

It does not read or serialize exception messages. It does not record question,
contract content, Evidence text, legal text, prompt, raw model response,
request/response bodies, API key, JWT, password, or cookie. Unit tests inject
sensitive markers into messages and payload-adjacent values and verify they do
not appear in diagnostics.

```text
Sensitive content leakage: NO
```

The backend's pre-existing DEBUG SQL logging can print ephemeral usernames and
password hashes; P3.10-A did not change that logging. No plaintext password,
JWT, API key, prompt, contract text, Evidence quote, or raw LLM output appeared
in the new diagnostics or safe trace.

## Recommended Next Action

Open a separately scoped P3.10-B empty-response investigation. First add only
content-free completion-shape metadata before the non-empty gate, such as
choice count, content-present boolean, finish reason, and available token
counts. That would distinguish empty choices from blank content without logging
raw output. Reproduce at most under a newly authorized controlled protocol,
then decide whether the issue belongs to provider/model compatibility or
response handling.

Do not change prompts, schema, model, endpoint, token limit, retry, timeout,
provider, Graph, Skill/Review policy, retriever, citation, or verifier based on
this one empty-response observation alone.

Checklist:

- [x] LegalReasoner failure chain traced
- [x] `UNKNOWN` source explained
- [x] Safe diagnostic coverage improved
- [x] transport / timeout / structured-output / upstream / internal distinguishable
- [x] Prompt unchanged
- [x] Retry unchanged
- [x] Timeout unchanged
- [x] Agent Graph unchanged
- [x] Skill behavior unchanged
- [x] Sensitive contents not logged by diagnostics
- [x] Full regression PASS
- [x] Commit: NO
- [x] Push: NO
