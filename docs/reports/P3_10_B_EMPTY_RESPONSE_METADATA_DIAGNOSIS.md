# P3.10-B Empty Response Metadata Diagnosis

## Summary

P3.10-B added content-free response-envelope diagnostics at the exact boundary
where `LLMService.chat_json_with_metadata()` has received an OpenAI-compatible
completion but is about to raise the existing `LLMEmptyResponseError`.

The implementation can now distinguish zero choices, missing message/content
fields, null content, empty strings, whitespace-only strings, and non-text
content. It records only shape, length, allowlisted finish reason, token counts,
model/provider identifiers, safe request ID, duration, and presence/count
metadata for reasoning content, refusal, and tool calls. It never stores their
text or the raw completion.

After all regression and security gates passed, one controlled SaaS +
Comprehensive product request was executed. Empty response did not recur. The
request returned non-empty content and then failed Pydantic JSON parsing with
`json_invalid`. Therefore the historical P3.10-A empty response cannot be
refined to `NO_CHOICES`, `CONTENT_NULL`, or another concrete envelope subtype
from this run. Its evidence-supported subtype remains
`UNKNOWN_EMPTY_RESPONSE`.

P3.10-B is complete as the requested safe diagnostic instrumentation and
bounded real observation. It does not implement recovery.

## P3.10-A Baseline

P3.10-A established the real chain:

```text
LegalReasoner
-> MetricsInstrumentedLLM
-> LLMService.chat_json_with_metadata
-> AsyncOpenAI.chat.completions.create
-> message.content presence gate
-> LLMEmptyResponseError
-> AgentCoreExecutionError
-> HTTP 502
```

Its single real run produced `LLMEmptyResponseError / llm_empty_response`, but
the response envelope had already been discarded. The available evidence could
prove only that no usable content reached the non-empty gate; it could not
distinguish empty choices, absent message/content, null, empty, whitespace, or
other non-text output.

## Empty Response Detection Audit

Before P3.10-B, JSON chat handled the completion as follows:

```text
completion.choices
-> first choice or None
-> choice.message.content or None
-> _require_content(answer)
-> if not answer or not answer.strip(): LLMEmptyResponseError
```

Current empty-response condition before this stage:

```python
not answer or not answer.strip()
```

For strings, that included `None`, `""`, and whitespace-only content but erased
the distinction. A zero-length choices list and null content both became the
same `answer=None`. Missing message/content and non-text compatible-endpoint
results had no safe subtype.

Current metadata available before error was raised, but not retained:

- completion and choices;
- first choice and message;
- finish reason;
- usage object and prompt/completion/total tokens;
- response model;
- compatible-endpoint extension fields on the message.

Metadata currently lost in P3.10-A:

- choice count and first-choice presence;
- message/content-field presence;
- content type and length;
- finish reason;
- usage presence and token counts;
- reasoning/refusal/tool-call presence and safe lengths/counts;
- provider request ID and model returned by the envelope.

Recommended minimal observation point: immediately after
`AsyncOpenAI.chat.completions.create()` returns and before `_require_content()`.
P3.10-B implements the observation only at that boundary.

Installed SDK audit used OpenAI 2.54.0. Its actual types declare:

- `ChatCompletion.choices: list[Choice]`;
- `Choice.message: ChatCompletionMessage`;
- `Choice.finish_reason` as the SDK finish-reason literal;
- `ChatCompletionMessage.content: Optional[str]`;
- optional `refusal` and `tool_calls`;
- optional `CompletionUsage` with prompt, completion, and total tokens.

The SDK model does not declare `reasoning_content`, but a synthetic
`ChatCompletionMessage` confirmed that compatible-endpoint extra fields are
retained in `model_extra` and accessible as attributes. P3.10-B therefore
observes only its presence and length.

## Safe Envelope Metadata

The immutable `LLMResponseEnvelopeDiagnostic` allowlist contains:

- `choice_count`, `first_choice_present`;
- `message_present`, `content_field_present`, `content_present`;
- `content_length`, `content_type`;
- allowlisted `finish_reason`;
- `usage_present`, `input_tokens`, `output_tokens`, `total_tokens`;
- bounded `response_model`, constant provider, request duration;
- `reasoning_content_present`, `reasoning_content_length`;
- `tool_calls_present`, `tool_call_count`;
- `refusal_present`, `refusal_length`;
- validated safe request ID;
- `empty_response_subtype`.

`content_present` means a non-null content value is present. Thus an empty
string has `content_present=true` and `content_length=0`, while null has
`content_present=false` and `content_length=null`. `content_field_present`
separately distinguishes a missing field from a present null field.

Unknown finish-reason text is reduced to `unknown`; arbitrary provider strings
are not logged. Request IDs are retained only when short and composed of
alphanumeric characters, hyphen, underscore, or period.

## Empty Response Subtypes

P3.10-B implements deterministic precedence:

```text
choices count = 0                       -> NO_CHOICES
first choice but message absent         -> NO_MESSAGE
message but content field absent        -> NO_CONTENT_FIELD
content is null                         -> CONTENT_NULL
content is a non-string value           -> NON_TEXT_RESPONSE
content == ""                            -> CONTENT_EMPTY_STRING
content is only whitespace              -> CONTENT_WHITESPACE_ONLY
otherwise                               -> not an empty response
```

`UNKNOWN_EMPTY_RESPONSE` is reserved for a historical or future empty failure
whose envelope was not captured. Finish reason and zero output-token metadata
remain independent evidence; they are not treated as the primary subtype.

No subtype changes public HTTP behavior.

## Diagnostic Implementation

- Added immutable, allowlisted response-envelope metadata.
- Captured envelope metadata after completion return and before the existing
  content gate.
- Attached the safe diagnostic to the existing `LLMEmptyResponseError`.
- Propagated it through the existing bounded cause-aware failure details and
  LegalReasoner collector.
- Added the envelope only to the validation-only safe trace on failures.
- Kept `LLMEmptyResponseError`, `LLMServiceError` catch behavior, coarse
  `LLM_ERROR`, and public HTTP 502 behavior unchanged.
- Added detection for non-text compatible-endpoint content so it raises the
  same empty-response exception rather than leaking or parsing the value.

No success fallback, empty JSON substitution, retry, second request, or use of
`reasoning_content` as model output was added.

## Deterministic Tests

The targeted diagnostics suite passed 40 tests and covers:

- `choices=[]` -> `NO_CHOICES`;
- first choice with no message -> `NO_MESSAGE`;
- message with no content field -> `NO_CONTENT_FIELD`;
- `content=None` -> `CONTENT_NULL`;
- `content=""` -> `CONTENT_EMPTY_STRING`;
- `content="   "` -> `CONTENT_WHITESPACE_ONLY`;
- non-text content -> `NON_TEXT_RESPONSE`;
- normal `{"foo":"bar"}` content passes unchanged;
- empty content plus usage preserves token counts;
- output tokens greater than zero plus reasoning content records only
  presence/length;
- tool calls and refusal record only presence/count/length;
- envelope propagates through a wrapped exception cause;
- safe serialization excludes supplied prompt, reasoning, refusal, tool
  payload, contract, and Evidence markers.

## Regression

All required regression gates passed before the real request:

- AI service `venv/bin/pytest -q -s`: 519 passed, 23 subtests passed, zero
  failures/errors;
- backend `mvn test`: 58 passed;
- frontend `npm run type-check`: passed;
- frontend `npm run build`: passed with existing dependency annotation and
  chunk-size warnings;
- Skill evaluation: 3/3, overall 1.0;
- Legal evaluation: 6 cases, listed metrics 1.0 and unsupported claim rate 0.0;
- Legal retrieval: 10 cases, existing `wrong_law_rate=0.2`, other listed
  metrics 1.0;
- Legal Agent benchmark: 4 cases, listed metrics 1.0 and unsupported claim rate
  0.0;
- Scene Skill behavior: 9/9;
- Review Mode: 14/14, unauthorized scope rate 0.0.

Gold cases and scoring were not changed.

## Real Diagnostic Run

Executed: YES.

Attempts: 1 of 1.

Scenario: existing synthetic SaaS + Comprehensive fixture through the normal
Spring Boot JWT/upload/task and Agent Skill product path.

Runtime gate evidence:

- AI child `DEMO_NETWORK_MODE=DIRECT`;
- `AGENT_CORE_V2_ENABLED=true` only in that validation process;
- upper/lower HTTP, HTTPS, and ALL proxy variables unset in that process;
- AI health 200;
- backend protected test endpoint 401;
- direct DeepSeek route probe returned expected 401 in 0.272 seconds.

Result:

- backend document/task: 33/33;
- vector document: `7a10b663-e51f-4c1c-8f44-07c03ad9ffaa`;
- Agent run: `15b2f3ba-efcd-4d15-bea6-09e111b45c00`;
- Planner: success, 11.713 seconds;
- Skill Selection and Skill Execution: success;
- LegalReasoner: failed, 39.215 seconds;
- Agent trace: 52.367 seconds;
- product client: 54.798 seconds;
- failure: `AgentReasoningError` caused by Pydantic `ValidationError`;
- safe category: `llm_structured_output`;
- error code: `json_invalid` at safe path `response`;
- HTTP: existing generic 502;
- response-envelope failure diagnostic: none, because content was non-empty and
  the empty-response gate did not fail.

No second request was sent. Both services were stopped after reading the safe
trace.

## Observed Envelope

The P3.10-B real request did not reproduce an empty response. The only safe
facts about its envelope are that the LLM call returned a non-empty string and
LegalReasoner reached `ModelCandidateAnalysis.model_validate_json()`. The raw
string was not recorded.

```text
choice_count: NOT OBSERVED (empty-response diagnostic not triggered)
message_present: NOT OBSERVED
content_present: true, inferred only from reaching JSON validation
content_length: NOT OBSERVED
finish_reason: NOT OBSERVED
usage_present: NOT OBSERVED
input_tokens: NOT OBSERVED
output_tokens: NOT OBSERVED
total_tokens: NOT OBSERVED
reasoning_content_present: NOT OBSERVED
reasoning_content_length: NOT OBSERVED
empty_response_subtype: NOT APPLICABLE TO THIS RUN
```

No inference is made about the P3.10-A envelope from this different failure.

## Security Audit

The diagnostic schema has no fields for prompt, messages, raw content,
reasoning text, refusal text, tool arguments, completion object, raw response,
request/response body, question, contract, Evidence, legal text, authorization,
API key, JWT, password, or cookie.

The implementation reads compatible-endpoint extension values only long enough
to calculate type/presence/length; it does not retain or log the values.
`to_safe_dict()` serializes only the immutable allowlist. Tests inject sensitive
markers into content-adjacent fields and assert they are absent from serialized
diagnostics and logs.

The validation-only success path retains its pre-existing SHA-256 output
fingerprint behavior; it does not write verified output. P3.10-B added no model
content logging.

```text
Sensitive model output leaked: NO
Prompt leaked: NO
Contract/Evidence/legal text leaked: NO
Credentials leaked by diagnostics: NO
```

## Root Cause Refinement

Historical P3.10-A root cause remains:

```text
UPSTREAM
└── EMPTY_RESPONSE
    └── UNKNOWN_EMPTY_RESPONSE
```

Missing evidence: the P3.10-A response envelope was not instrumented, and the
single authorized P3.10-B request did not reproduce empty response. Therefore
there is no evidence-supported choice count, message/content presence, finish
reason, usage, or reasoning-content shape for that historical failure.

The separate P3.10-B real run is classified as:

```text
STRUCTURED_OUTPUT
└── JSON_INVALID
```

This new result neither disproves nor refines the earlier empty-response event.

## Recommended Next Step

Do not implement recovery or alter Prompt, model, provider, max tokens, timeout,
or retry. Preserve the new diagnostics until another empty response occurs in
an independently authorized validation or normal controlled runtime. If it
occurs, the safe trace will directly yield `NO_CHOICES`, `CONTENT_NULL`, empty
string, whitespace, non-text, or missing-field evidence, together with token
and reasoning/tool/refusal shape.

Separately scope the newly observed `json_invalid` real failure before making
any response-handling change. Any proposal to consume `reasoning_content`,
fallback to empty JSON, repair malformed JSON, or retry belongs to a later
P3.10-C decision with explicit correctness and security evaluation.
