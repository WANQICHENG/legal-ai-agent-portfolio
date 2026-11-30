# P3.10 Skill + Review Mode Real Runtime Validation

## Summary

P3.10 executed the existing product upload path against the configured real
DeepSeek-compatible runtime without changing production prompts, policies,
retrieval, Graph, Verifier, Citation Builder, authentication, or model settings.
Four professional scenarios were submitted once each. All four reached a
successful Planner and trusted Skill/Review Mode runtime composition, then
failed at `legal_reasoner` with `LLMServiceError`; the safe trace classified the
wrapped failure as `UNKNOWN`. After three consecutive identical failures, the
client was stopped under the “Planner/Runtime large-scale failure” block
condition. The already submitted fourth task was allowed to finish naturally
and failed identically. The fifth scenario was not submitted.

P3.10 is a controlled real-runtime validation, not a statistically significant
production benchmark. No accuracy percentage is inferred from these runs.

## Runtime Environment

- Branch: `feat/agent-mvp-v1`.
- Baseline HEAD: `dae41b9fc4f700134403f804757dd26e1f2c5fec`.
- AI process: local Uvicorn, `AGENT_CORE_V2_ENABLED=true` and
  `DEMO_NETWORK_MODE=DIRECT` only in the validation process.
- Persisted/default Agent Core setting remained `false`.
- Backend: existing Spring local launcher, JWT and numeric ownership path.
- DeepSeek route: direct unauthenticated probe reached the provider and returned
  the expected HTTP 401 before inference.
- A dedicated ephemeral test login was created through the normal public user
  API. Its password and JWT remained process-local and are not present in the
  manifest, trace, evaluation report, or this report.
- The validation ASGI wrapper reused the production Runner and added only a
  content-free trace sink under `/tmp`; it did not alter runtime decisions.

## Test Fixtures

The three existing sample-only TXT fixtures were mechanically converted to
deterministic PDFs without adding clauses:

- `synthetic_saas_agreement.pdf`: 4 pages.
- `synthetic_nda.pdf`: 3 pages.
- `synthetic_service_agreement.pdf`: 3 pages.

The project PDF loader confirmed extractable text and pages 1–4 / 1–3 / 1–3.
No customer, personal, company, or production data is present. The safe
manifest stores fixture names and expected categories, not contract bodies.

## Scenario Matrix

| Scenario | Configuration | Attempt | Terminal result |
| --- | --- | ---: | --- |
| SaaS Comprehensive | `saas_contract_review` + `comprehensive` | 1 | Failed at LegalReasoner |
| SaaS Party A | `saas_contract_review` + `party_a` | 1 | Failed at LegalReasoner |
| SaaS Party B | `saas_contract_review` + `party_b` | 1 | Failed at LegalReasoner |
| NDA Comprehensive | `nda_review` + `comprehensive` | 1 | Failed at LegalReasoner |
| Service Clause Focused | `service_agreement_review` + `clause_focused(payment, termination)` | 0 | Not run after block condition |

No scenario was retried to improve quality. The preliminary multipart client
type error happened before an upload request was transmitted and before any
DeepSeek call, so it is a fixed test-fixture transport issue rather than a
scenario attempt.

## SaaS Comprehensive

- Database Document ID: 28; Task ID: 28.
- Vector Document ID: `ad50b4d2-aa0e-41f5-bf0e-c41b31dcd306`.
- Run ID: `ef353a24-7e17-441e-ae93-e50da5dd3e21`.
- Runtime metadata confirmed `saas_contract_review:v1.0`, professional policy
  `1.0`, `comprehensive`, neutral perspective, and the complete SaaS effective
  dimension set including payment, SLA, liability, termination, and data
  protection.
- Planner succeeded; LegalReasoner failed. Agent trace duration: 61.970 s.
- No verified report exists, so SaaS output alignment cannot be scored.

## SaaS Party A

- Database Document ID: 29; Task ID: 29.
- Vector Document ID: `485056da-1818-47fc-b5ac-8252ad3a8fbb`.
- Run ID: `cf05662f-ab97-4038-948c-69fea6c32630`.
- Runtime metadata confirmed the same SaaS Skill/policy/dimensions and
  `review_mode=party_a`, `perspective=party_a`.
- Planner succeeded; LegalReasoner failed. Agent trace duration: 59.018 s.
- No verified Party A risks or recommendations exist.

## SaaS Party B

- Database Document ID: 30; Task ID: 30.
- Vector Document ID: `b457b47f-5583-4d54-ae5a-d88256b93afe`.
- Run ID: `1e6d747e-5f81-4117-b2eb-42d8f5f5213c`.
- Runtime metadata confirmed the same SaaS Skill/policy/dimensions and
  `review_mode=party_b`, `perspective=party_b`.
- Planner succeeded; LegalReasoner failed. Agent trace duration: 52.199 s.
- No verified Party B risks or recommendations exist.

## NDA Comprehensive

- Database Document ID: 31; Task ID: 31.
- Vector Document ID: `c3927190-f36e-48dc-bc51-d3c7bc1a1b09`.
- Run ID: `0bd000ee-459b-429c-b5b2-f615c02a9dd5`.
- Runtime metadata confirmed `nda_review:v1.0`, professional policy `1.0`,
  comprehensive/neutral mode, and the NDA-specific effective dimensions.
- Planner succeeded; LegalReasoner failed. Agent trace duration: 57.407 s.
- No verified NDA report exists.

## Service Clause Focused

This scenario was intentionally not submitted after the repeated Runtime block
condition. It has no Document ID, Task ID, Run ID, DeepSeek attempt, or result.
Consequently Clause Focused real-output narrowing remains unvalidated.

## Perspective Comparison

The safe metadata proves that Party A and Party B entered the same SaaS policy
with different trusted `perspective` values. It does not prove output behavior:
both runs failed before producing verified risks, severity, or recommendations.
Perspective Alignment is therefore 0.0/not demonstrated, not a pass.

## Evidence Validation

Each upload created a distinct ownership-scoped vector document and the tasks
ended `FAILED`. No run reached a verified report, so there is no risk title,
bound Evidence ID, page, chunk, or quote suitable for PDF manual acceptance.
The required manual-acceptance tuple is therefore unavailable rather than
fabricated. Cross-document Evidence and exact PDF highlight cannot be asserted
from these failed runs.

## Legal Citation Validation

No run produced a verified Legal Citation. `law_name`, `article_number`,
version, `source_url`, and `content_hash` cannot be validated for P3.10 real
output. Existing deterministic Citation/provenance evaluation remains green,
but it is not substituted for the missing real-runtime result.

## Runtime Failures

| Scenario | Stage | Error category | Attempt |
| --- | --- | --- | ---: |
| SaaS Comprehensive | `legal_reasoner` | `UNKNOWN` (`LLMServiceError` wrapped as `AgentCoreExecutionError`) | 1 |
| SaaS Party A | `legal_reasoner` | `UNKNOWN` (`LLMServiceError` wrapped as `AgentCoreExecutionError`) | 1 |
| SaaS Party B | `legal_reasoner` | `UNKNOWN` (`LLMServiceError` wrapped as `AgentCoreExecutionError`) | 1 |
| NDA Comprehensive | `legal_reasoner` | `UNKNOWN` (`LLMServiceError` wrapped as `AgentCoreExecutionError`) | 1 |

All four Planners succeeded. The current observability layer wraps the upstream
cause as `LLMServiceError`, so retained metadata cannot safely distinguish an
empty provider response from an upstream API/transport failure. Because no run
reached Verifier, this is a production-path blocker but not evidence of
Verifier rejection. No prompt or algorithm change was attempted.

The existing Backend DEBUG SQL configuration also emitted ephemeral test-account
identifiers and a password hash to the local process stream. No raw password,
JWT, API key, contract text, prompt, or raw LLM output was written to the P3.10
trace or reports. Logging configuration was not changed because authentication
work is outside P3.10.

## Metrics

- Scenario success rate: 0/4 attempted (0.0); 1/5 not run after block.
- Skill Alignment: not observable from final output.
- Perspective Alignment: 0.0/not demonstrated.
- Focused Scope Precision: not observable.
- Evidence Validity: not observable.
- Legal Citation Validity: not observable.
- Unsupported Legal Claim Count: not observable because no verified issue was
  produced.
- Average Agent trace latency across four attempts: 57.649 seconds.
- Professional metadata validity: confirmed for all four attempted runs.
- Attempt count: four total; one per submitted scenario; zero retries.

## Regression Tests

- AI exact `pytest -q`: known capture temporary-file `FileNotFoundError` before
  collection.
- AI required fallback `pytest -q -s`: 500 passed, 23 subtests passed.
- P3.10 validation asset/security tests: 2 passed.
- Backend `mvn test`: 58 tests passed.
- Frontend `npm run type-check`: passed.
- Frontend `npm run build`: passed with existing Rollup annotation and chunk
  size warnings only.
- Legal evaluation: 6 cases; listed metrics 1.0 and unsupported claim rate 0.0.
- Legal retrieval: 10 cases; existing `wrong_law_rate=0.2`, other listed metrics
  1.0.
- Legal Agent: 4 cases; listed metrics 1.0 and unsupported claim rate 0.0.
- Skill evaluation: 3/3, overall 1.0.
- P3.7: 9/9, configuration accuracy 1.0.
- P3.8: 14/14, unauthorized scope rate 0.0.
- P3.10 evaluator: invoked against the real product path; stopped and emitted a
  bounded BLOCKED report after the repeated Runtime failure condition.

## Limitations

The four attempted runs cannot establish professional output quality, Party
A/B interpretation differences, Clause Focused precision, real Evidence
binding, Legal Citation provenance, or PDF highlight behavior. The synthetic
fixtures are small controlled samples, and even a future successful five-case
run would not be a statistical benchmark. In-memory trace/metrics do not retain
the original upstream error cause after process shutdown. Test documents/tasks
28–31 remain as isolated failed validation records for audit; ephemeral login
credentials were not retained.

## Final Decision

Professional Skill and Review Mode configuration reached the real Agent Runtime
without silent Generic fallback, but four consecutive runs failed at
LegalReasoner and no quality output was produced. The P3 Professional Legal
Skill Workflow cannot be declared complete.

P3.10 STATUS: BLOCKED
