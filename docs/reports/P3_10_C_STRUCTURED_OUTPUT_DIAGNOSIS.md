# P3.10-C Structured Output Diagnosis

## Summary

P3.10-C adds content-free diagnostics at the existing LegalReasoner structured
output boundary. JSON decoding failures and valid-JSON schema failures now have
separate stages and deterministic subtypes without storing model content,
prefixes, suffixes, decoded values, unknown model-generated keys, prompts,
contract text, Evidence, legal text, or reasoning text.

The existing parser, schema, prompt, provider, model, token limit, timeout,
retry behavior, graph, public exception chain, and HTTP behavior are unchanged.
This stage adds observation only; it does not strip Markdown, extract JSON,
repair output, retry, fall back, or use `reasoning_content`.

All deterministic and regression gates passed. One and only one controlled SaaS
+ Comprehensive product request was then executed. It succeeded through
LegalReasoner and Verifier, so `json_invalid` did not recur. Consequently the
historical P3.10-B failure remains `STRUCTURED_OUTPUT -> JSON_INVALID` with its
specific content-shape subtype unresolved. No second request was made.

## P3.10-B Baseline

The single P3.10-B controlled run established:

```text
LegalReasoner
-> non-empty message.content
-> ModelCandidateAnalysis.model_validate_json(raw)
-> Pydantic ValidationError(type=json_invalid, loc=())
-> llm_structured_output
-> AgentReasoningError / AgentCoreExecutionError
-> HTTP 502
```

P3.10-B proved that the empty-response gate was not involved in that run, but it
did not retain safe structural facts for the non-empty string. It therefore
could not distinguish non-JSON text, fenced JSON, explanatory text, truncation,
multiple JSON values, trailing content, or another syntax boundary.

## Structured Output Call Chain

The audited runtime chain is:

```text
LegalReasoner.reason
-> MetricsInstrumentedLLM.chat_json
-> LLMService.chat_json
-> LLMService.chat_json_with_metadata
-> AsyncOpenAI.chat.completions.create(response_format=json_object)
-> completion.choices[0].message.content
-> LLMService._require_content
-> LegalReasoner receives raw string
-> ModelCandidateAnalysis.model_validate_json(raw)
-> Pydantic Core JSON decoder
-> ModelCandidateAnalysis schema validation
-> professional candidate policy validation
-> CandidateRiskIssue construction
```

JSON decoder: Pydantic Core's JSON decoder invoked by
`BaseModel.model_validate_json()`.

Pydantic entry point:
`ModelCandidateAnalysis.model_validate_json(raw)` in `LegalReasoner.reason()`.

Expected top-level schema: a JSON object with required `issues`, where `issues`
is a list of `ModelCandidateRiskIssue`; both top-level and issue models use
`extra="forbid"`.

Validation boundary: JSON decoding happens before model validation. The new
diagnostic is computed only after the same Pydantic `ValidationError`; it does
not participate in acceptance or recovery.

## Parse vs Schema Boundary

`json_invalid` means the raw string could not be decoded as one JSON value. It
is classified at `parse_stage=json_decode` into:

- `NON_JSON_TEXT`
- `MARKDOWN_FENCED_JSON`
- `JSON_WITH_LEADING_TEXT`
- `JSON_WITH_TRAILING_TEXT`
- `TRUNCATED_JSON`
- `MULTIPLE_JSON_VALUES`
- `INVALID_JSON_SYNTAX`
- `UNKNOWN_JSON_INVALID`

When JSON decoding succeeds, Pydantic error codes are classified at
`parse_stage=schema_validation`:

- `missing` -> `SCHEMA_MISSING_FIELD`
- `literal_error` or `enum` -> `SCHEMA_ENUM_ERROR`
- `extra_forbidden` -> `SCHEMA_EXTRA_FIELD`
- `*_type` or `model_type` -> `SCHEMA_TYPE_ERROR`
- other schema errors -> `SCHEMA_OTHER`

Precedence is deterministic when one response produces multiple validation
errors. This diagnostic distinction does not change the existing coarse error
category or public failure behavior.

## Safe Diagnostic Model

`StructuredOutputDiagnostic` is immutable and allowlisted. It contains only:

- parse stage and subtype;
- content presence and length;
- starts/ends-with brace or bracket booleans;
- Markdown-fence presence;
- a coarse leading-character type and trailing-content boolean;
- safe JSON error code and position bucket;
- safe top-level type for successfully decoded JSON;
- validation error count, allowlisted schema paths, and Pydantic error types;
- brace, bracket, quote, and newline counts;
- allowlisted finish reason and output-token count.

Model content is used transiently for structural counting and standard-library
`JSONDecoder.raw_decode()` checks, then discarded. Decoded keys and values are
not retained. Pydantic locations are rendered only when each string segment is
a known `ModelCandidateAnalysis` schema field; any model-generated or unknown
key becomes the constant `<unrecognized_field>`.

For non-empty successful provider responses, the existing safe response
envelope is carried through the metrics wrapper only in the current context so
a later parser failure can include `finish_reason` and `output_tokens`.

## Deterministic Test Matrix

The new deterministic suite covers:

| Synthetic condition | Expected subtype |
| --- | --- |
| Chinese explanatory text | `NON_JSON_TEXT` |
| fenced JSON | `MARKDOWN_FENCED_JSON` |
| explanation before valid JSON | `JSON_WITH_LEADING_TEXT` |
| valid JSON plus trailing prose | `JSON_WITH_TRAILING_TEXT` |
| `{"issues":[` | `TRUNCATED_JSON` |
| two complete JSON objects | `MULTIPLE_JSON_VALUES` |
| balanced malformed syntax | `INVALID_JSON_SYNTAX` |
| missing required issue fields | `SCHEMA_MISSING_FIELD` |
| wrong `issues` type / top-level array | `SCHEMA_TYPE_ERROR` |
| invalid severity literal | `SCHEMA_ENUM_ERROR` |
| forbidden extra field | `SCHEMA_EXTRA_FIELD` |
| valid model output | normal pass, no diagnostic |

Additional tests prove one LegalReasoner call only, unchanged
`AgentReasoningError` with Pydantic cause, safe envelope propagation, no failure
event on valid output, no sensitive fixture content in serialization, and
redaction of a sensitive model-generated extra key.

Targeted result: 34 tests and 12 subtests passed before the final security
hardening; the post-hardening focused run passed 27 tests and 12 subtests.

## Regression

All required gates passed before the real request:

- AI service final full run: 528 passed, 35 subtests passed;
- backend Maven: 58 passed, zero failures/errors;
- frontend `npm run type-check`: passed;
- frontend `npm run build`: passed, with existing dependency annotation and
  chunk-size warnings only;
- Skill evaluation: 3/3, overall 1.0;
- Legal evaluation: 6 cases, all listed accuracy/coverage metrics 1.0 and
  unsupported claim rate 0.0;
- Legal retrieval: 10 cases, existing `wrong_law_rate=0.2`, all other listed
  metrics 1.0;
- Legal Agent benchmark: 4 cases, all listed retrieval/citation/reasoning and
  consistency metrics 1.0, unsupported claim rate 0.0;
- Scene Skill behavior: 9/9;
- Review Mode: 14/14, unauthorized scope rate 0.0.

Gold datasets and scoring logic were not changed by P3.10-C.

## Real Diagnostic Run

Executed: YES.

Attempts: 1 of 1.

Scenario: existing synthetic SaaS + Comprehensive fixture through the normal
Spring Boot JWT, upload, task, Agent Skill, Agent Core, and report path. No
Party A/B, NDA, or Service scenario was executed.

Runtime gates:

- validation AI process had `DEMO_NETWORK_MODE=DIRECT`;
- validation AI process had `AGENT_CORE_V2_ENABLED=true`;
- upper/lower HTTP, HTTPS, and ALL proxy variables were absent;
- AI health returned 200;
- backend protected endpoint returned 401;
- direct DeepSeek unauthenticated route probe returned expected 401 in 0.212
  seconds.

Observed result:

- backend document/task: 34/34;
- vector document: `2b9bdfbc-a82e-4628-af6c-aed487e04f88`;
- Agent run: `f921be9f-0472-4a9b-85e5-4ffb5f7970ea`;
- status: success;
- verified issues: 3;
- Planner: 14.761 seconds;
- LegalReasoner: 33.479 seconds, success;
- Verifier: 38.168 seconds, success;
- Agent trace: 88.144 seconds;
- product client: 89.652 seconds;
- internal LLM calls from the one product scenario: 6, with no scenario retry;
- total observed tokens: 14,876;
- evidence validity: 1.0;
- legal citation validity: 1.0;
- unsupported legal claims: 0.

The one request did not reproduce structured-output failure. Both validation
services were stopped immediately after the safe trace was read.

## Observed Structure

Because LegalReasoner parsed successfully, no failure diagnostic was emitted.
The requested failure-shape fields are therefore deliberately not inferred:

```text
content_length: NOT OBSERVED
starts_with_brace: NOT OBSERVED
starts_with_bracket: NOT OBSERVED
ends_with_brace: NOT OBSERVED
ends_with_bracket: NOT OBSERVED
markdown_fence_detected: NOT OBSERVED
trailing_non_whitespace_detected: NOT OBSERVED
json_error_code: NOT APPLICABLE
json_error_position_bucket: NOT APPLICABLE
finish_reason: NOT OBSERVED IN FAILURE DIAGNOSTIC
output_tokens: NOT OBSERVED IN FAILURE DIAGNOSTIC
subtype: NOT APPLICABLE; FAILURE NOT REPRODUCED
```

The only supported structure conclusion from this different run is that the
current output passed both JSON decoding and `ModelCandidateAnalysis` schema
validation. Its raw content was not recorded.

## Root Cause Refinement

Historical P3.10-B evidence remains:

```text
STRUCTURED_OUTPUT
└── JSON_INVALID
    └── SPECIFIC SUBTYPE NOT OBSERVED
```

The controlled P3.10-C run succeeded and neither confirms nor disproves any
particular historical shape. It cannot refine the historical failure to fenced
JSON, leading/trailing text, truncation, multiple values, invalid syntax, or a
schema error. P3.10-C completes the safe instrumentation needed to classify a
future recurrence, but it does not declare the overall P3.10 runtime-quality
work complete.

## Security Audit

The diagnostic schema and serialization contain no fields for raw content,
prefix/suffix, decoded keys/values, invalid JSON text, model response,
reasoning text, prompt, question, contract, Evidence, legal text, credentials,
request/response bodies, authorization, JWT, API key, password, or cookies.

Structural scans count delimiters while keeping content transient. Schema field
paths use an explicit allowlist, and unknown model-generated keys are replaced
with `<unrecognized_field>`. Tests inject sensitive content and a sensitive
extra key and prove both are absent from serialized diagnostics.

The validation-only trace for the real successful run contains safe IDs,
counts, classifications, citations, durations, and a SHA-256 output
fingerprint. It does not contain model response text, contract quotes, risk
text, suggestions, prompts, or credentials.

```text
Sensitive model output leaked by diagnostics: NO
Prompt leaked by diagnostics: NO
Contract/Evidence/legal text leaked by diagnostics: NO
Unknown model-generated key leaked by diagnostics: NO
Credentials leaked by diagnostics: NO
```

## Recommended Next Step

Do not change parsing behavior based on this successful run. Keep the new
content-free diagnostics active and wait for an independently authorized future
recurrence. If a recurrence yields a proven subtype, scope P3.10-D only to that
evidence: for example compatibility evaluation for fenced/leading/trailing
content, token-limit evaluation only for structurally open JSON with
`finish_reason=length`, or schema/prompt compatibility evaluation only for a
specific schema subtype. No such recovery belongs in P3.10-C.
