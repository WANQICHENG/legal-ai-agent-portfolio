# P3.10-D Limited Runtime Stability Revalidation

## Summary

P3.10-D ran the existing product-path validator under a frozen configuration to
measure runtime stability, without tuning or changing production behavior. The
matrix was stopped after attempt 4 of 6 because mandatory immediate-block
conditions became unavoidable: SaaS Party B had no successful report, and even
if both remaining scenarios succeeded the maximum possible result was only 4/6,
below the required 5/6.

Two scenarios succeeded and two failed. A1 SaaS Comprehensive and SaaS Party A
produced verified reports with valid contract Evidence, trusted legal citation
provenance, and zero unsupported legal claims. A2 failed with
`llm_empty_response / CONTENT_EMPTY_STRING`; Party B failed with
`llm_structured_output / TRUNCATED_JSON`. Neither failure was retried. NDA and
Service Clause Focused were not run after the mandatory stop.

Therefore the limited matrix does not demonstrate sufficient current runtime
stability to continue P4, and the professional workflow is not accepted by this
gate.

## Frozen Runtime Configuration

- Branch: `feat/agent-mvp-v1`.
- HEAD: `dae41b9fc4f700134403f804757dd26e1f2c5fec`.
- Default `agent_core_v2_enabled`: `false`.
- Validation-only AI child: `AGENT_CORE_V2_ENABLED=true`.
- Validation-only network mode: `DEMO_NETWORK_MODE=DIRECT`.
- HTTP/HTTPS/ALL proxy variables: absent in the AI child.
- Model, provider, temperature, max tokens, timeout, retry, Prompt, Graph,
  Planner, LegalReasoner, Verifier, retrieval ranking, Skill Policy, and Review
  Mode: unchanged throughout the matrix.
- SHA-256 checks for Graph, Planner, LegalReasoner, Verifier, LLM service, and
  configuration matched before and after runtime execution.
- AI health: 200; backend authentication boundary: 401.
- Direct content-free DeepSeek probe: expected 401 in 0.228 seconds.
- Chroma `legal_documents`: accessible, count 80.
- Chroma `legal_laws`: accessible, count 16.

## Scenario Matrix

| Scenario | Attempt | Status | Failure category / subtype | Total latency |
| --- | ---: | --- | --- | ---: |
| A1 SaaS Comprehensive | 1 | SUCCESS | — | 77.364s |
| A2 SaaS Comprehensive | 1 | FAILED | `llm_empty_response / CONTENT_EMPTY_STRING` | 54.805s |
| B SaaS Party A | 1 | SUCCESS | — | 83.219s |
| C SaaS Party B | 1 | FAILED | `llm_structured_output / TRUNCATED_JSON` | 56.449s |
| D NDA Comprehensive | 0 | NOT RUN | mandatory block condition | — |
| E Service Clause Focused | 0 | NOT RUN | mandatory block condition | — |

Each executed upload used the existing synthetic SaaS PDF and a newly created
isolated test account. No production or user contract was used.

## Attempt Budget

```text
Planned attempts: 6
Executed attempts: 4
Retries: 0
Quality reruns: 0
Harness-exempt failures: 0
Not run after mandatory block: 2
```

Stopping after attempt 4 complied with the immediate-block rule. Continuing
could not have restored the 5/6 threshold and would have spent real requests
without changing the decision.

## SaaS Comprehensive A1

- Document/task: 35/35.
- Run/trace lookup ID: `4f121ae9-e246-480b-b689-3c50b4bca543`.
- Skill: `saas_contract_review:v1.0`.
- Review Mode / perspective: `comprehensive / neutral`.
- Planner: success, 11.385s.
- LegalReasoner: success, 35.276s.
- Verifier: success, 26.546s.
- Verified issues: 2.
- Severity distribution: low 1, medium 1.
- Observed risk-dimension categories: payment, termination.
- Contract Evidence items: 2, valid.
- Legal citations: 1, trusted provenance valid.
- Unsupported legal claims: 0.

## SaaS Comprehensive A2

- Document/task: 36/36.
- Run/trace lookup ID: `b86c6da1-13ca-4c50-81bc-a30bfaf59635`.
- Planner: success, 9.962s.
- LegalReasoner: failed, 41.222s.
- Verifier: not entered.
- Failure: `llm_empty_response / CONTENT_EMPTY_STRING`.
- Safe envelope: `finish_reason=length`, `output_tokens=4096`, content length 0.
- No verified result or public legal report existed.
- Retry: none.

## SaaS Party A

- Document/task: 37/37.
- Run/trace lookup ID: `5c6604b2-70f8-4b40-94f8-f1992dc4347f`.
- Skill: `saas_contract_review:v1.0`.
- Review Mode / perspective: `party_a / party_a`.
- Planner: success, 16.249s.
- LegalReasoner: success, 36.587s.
- Verifier: success, 26.358s.
- Verified issues: 3.
- Severity distribution: high 1, medium 2.
- Observed risk-dimension categories: liability, payment, SLA.
- Perspective marker: `availability_protection`.
- Contract Evidence items: 3, valid.
- Legal citations: 1, trusted provenance valid.
- Unsupported legal claims: 0.

## SaaS Party B

- Document/task: 38/38.
- Run/trace lookup ID: `60a754c9-9799-405c-afed-8c8d22f68688`.
- Runtime metadata correctly selected `party_b / party_b`.
- Planner: success, 12.551s.
- LegalReasoner: failed, 40.162s.
- Verifier: not entered.
- Failure: `llm_structured_output / TRUNCATED_JSON`.
- Safe structure: began with an object, did not close with an object or array,
  content length 1900, error position late, `finish_reason=length`,
  `output_tokens=4096`.
- No Party B verified result or public legal report existed.
- Retry: none.

## NDA Comprehensive

Not run. The mandatory block condition was reached before scenario D. NDA
runtime skill alignment and professional output relevance were therefore not
validated by P3.10-D.

## Service Clause Focused

Not run. The mandatory block condition was reached before scenario E. Runtime
focus propagation and Focused Scope Precision were therefore not validated by
P3.10-D.

## Runtime Success Rate

```text
Successful / planned: 2 / 6 = 33.33%
Successful / executed: 2 / 4 = 50.00%
Required: at least 5 / 6 plus every core capability gate
Median executed latency: 66.9065s
Maximum executed latency: 83.219s
```

The numeric gate failed. Party B, NDA, and Service Focused also lacked successful
reports, independently blocking acceptance.

## Comprehensive Stability

Not demonstrated. A1 succeeded but A2 did not produce a verified report.
Therefore the following cross-report metrics are not defined and were not
inferred:

```text
Risk Category Jaccard Similarity: NOT CALCULABLE
Severity Agreement: NOT CALCULABLE
Citation Stability: NOT CALCULABLE
Evidence Validity comparison: A1 valid; A2 has no report
```

The final verified schema does not retain the candidate's internal
`risk_category`; the safe evaluator exposes risk-dimension marker categories.
Even that proxy cannot be compared because A2 failed before verification.

## Perspective Comparison

Runtime metadata differed correctly:

```text
Party A: review_mode=party_a, perspective=party_a
Party B: review_mode=party_b, perspective=party_b
```

Party A demonstrated an `availability_protection` output marker. Party B did not
produce a report, so risk framing, severity, and recommendation perspective
could not be compared.

```text
Perspective output difference: NOT DEMONSTRATED
Perspective Alignment: NOT CALCULABLE
Gate: FAIL
```

Metadata difference alone was not treated as proof of behavior.

## Focused Scope Validation

Not demonstrated because Service Clause Focused was not run after the immediate
block.

```text
Configured focus dimensions: payment, termination
Runtime propagation: NOT OBSERVED
Focused Scope Precision: NOT CALCULABLE
Gate: FAIL
```

## Evidence Validation

All issues in both successful scenarios were mechanically checked through the
existing deterministic evidence gate, verified-result finalization, report
adapter, safe trace, and evaluator.

- Evidence IDs were bound to verified issues.
- Document IDs matched the scenario's vector document.
- Filename matched the synthetic SaaS fixture.
- Pages were positive and chunk indices non-negative.
- Quotes were machine-checked as non-empty inside the deterministic gate and
  report adapter but were not persisted to the P3.10-D evaluation report.
- A1: 2/2 Evidence items valid.
- Party A: 3/3 Evidence items valid.

Successful-scenario Evidence validity: 1.0. Failed and unexecuted scenarios had
no report and are not presented as Evidence-valid successes.

## Legal Citation Validation

The report adapter fail-closed validation matched each citation against trusted
Legal Evidence before producing a public report. P3.10-D additionally compared
safe citation provenance fields against local `legal_laws` metadata:
`article_id`, `law_name`, `article_number`, `version`, `source_url`, and
`content_hash`.

- A1: 1/1 citation valid.
- Party A: 1/1 citation valid.
- Successful-scenario legal citation validity: 1.0.
- No LLM-created citation outside trusted provenance was accepted.

## Runtime Failure Analysis

Two distinct LegalReasoner failure classes occurred once each:

1. A2: `llm_empty_response / CONTENT_EMPTY_STRING`.
2. Party B: `llm_structured_output / TRUNCATED_JSON`.

Both had `finish_reason=length` and `output_tokens=4096`. No failure class
repeated twice, but total failures reached two, Party B lacked a successful
report, and the maximum achievable success count fell below 5/6. These are
sufficient immediate-block conditions. P3.10-D did not modify tokens, Prompt,
timeout, retry, or parsing behavior in response.

## Regression

Post-runtime regression passed:

- AI service: 528 passed, 35 subtests passed, zero failures.
- Backend: 58 passed, zero failures/errors.
- Frontend type-check: passed.
- Frontend production build: passed with existing dependency annotation and
  chunk-size warnings only.
- Skill evaluation: 3/3, overall 1.0.
- Legal evaluation: 6 cases; listed quality metrics 1.0 and unsupported claim
  rate 0.0.
- Legal retrieval: 10 cases; existing wrong-law rate 0.2, other listed metrics
  1.0.
- Legal Agent benchmark: 4 cases; listed metrics 1.0 and unsupported claim rate
  0.0.
- Scene Skill behavior: 9/9.
- Review Mode: 14/14 with unauthorized scope rate 0.0.

Gold data and scoring were not changed.

## Security Audit

The persisted P3.10-D evaluation JSON and this report contain only allowlisted
IDs, enums, counts, booleans, timings, structural failure metadata, provenance
metadata, and aggregate metrics. They do not contain authentication tokens,
credentials, prompts, raw model output, reasoning text, contract full text,
contract quotes, risk prose, suggestions, or legal article full text.

The four trace records are validation-only and contain no raw model response,
prompt, reasoning text, contract quote, risk prose, suggestion, or credential.
Synthetic fixture content was used only transiently inside the normal runtime
and validators.

## Known Limitations

- The matrix stopped at the first point where acceptance became mathematically
  impossible, as required; NDA and Service Focused remain unvalidated.
- Comprehensive output stability is unknown because A2 failed.
- Party perspective behavior is not demonstrated because Party B failed.
- Both observed failures ended at the configured 4096 output-token boundary,
  but tuning or causal remediation is outside P3.10-D.
- Four attempts are a deliberately limited validation sample, not a statistical
  reliability benchmark.
- A separate `trace_id` is not emitted; `run_id` is the trace-store lookup key
  and is reported as both run and trace identifier.

## Final Decision

```text
P3.10-D STATUS: BLOCKED
P3 PROFESSIONAL SKILL WORKFLOW: NOT ACCEPTED
```

Dominant outcome: two distinct isolated LegalReasoner failures across four
executed attempts, affecting A2 SaaS Comprehensive and SaaS Party B. Mandatory
capability gates for Party B, NDA, and Service Focused were not satisfied. No
additional real request, diagnosis, tuning, commit, or push was performed.
