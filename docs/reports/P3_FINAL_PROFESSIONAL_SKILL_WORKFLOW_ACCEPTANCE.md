# P3 Final Professional Skill Workflow Acceptance

## Summary

P3 is accepted after the focused-scope output contract remediation in R2 and
the LegalReasoner output-budget stabilization in R3. The final authorized
Service Clause Focused run completed the Agent Graph with structured primary
categories limited to `payment` and `termination`, Focused Scope Precision
`1.0`, Evidence validity `1.0`, Citation validity `1.0`, and zero unsupported
legal claims. The Reasoner completed with `finish_reason=stop` at 900 of 8192
configured output tokens.

The historical acceptance attempts, including precision `0.6667`, the invalid
`user_id=p3-fix` harness attempt, the replacement precision `0.4`, and the R2
Reasoner truncation, remain recorded below. They are retained as failure and
remediation evidence and are not rewritten as successful runs.

## Frozen Runtime Configuration (Initial Acceptance)

```text
Branch: feat/agent-mvp-v1
Previous HEAD: dae41b9fc4f700134403f804757dd26e1f2c5fec

LegalReasoner:
max_output_tokens=8192
timeout=90s per transport attempt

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
```

No token, timeout, retry, prompt, schema, model, provider, Skill Policy, Review Mode, Retriever, or Agent Graph setting was changed during this initial acceptance matrix.

## Initial Scenario Matrix (Historical)

| Scenario | Runtime status | Issues | Severity | Output tokens | Finish | Reasoner | Verifier | Total |
| --- | --- | ---: | --- | ---: | --- | ---: | ---: | ---: |
| SaaS Party A | SUCCESS | 3 | high 1, medium 2 | 5486 | `stop` | 49.009s | 35.571s | 105.207s |
| SaaS Party B | SUCCESS | 2 | high 1, medium 1 | 5305 | `stop` | 46.850s | 26.755s | 85.526s |
| NDA Comprehensive | SUCCESS | 3 | high 2, medium 1 | 2850 | `stop` | 25.407s | 32.108s | 66.397s |
| Service Clause Focused | SUCCESS / SCOPE FAIL | 1 | high 1 | 2282 | `stop` | 22.573s | 2.906s | 36.538s |

Run IDs:

```text
Party A: 3526354e-b480-475a-8299-eb66ff3eed43
Party B: ceb3e395-1757-4cf5-a7f3-9ac1475dff7e
NDA: 5c681ca8-f838-49a2-862e-20fe551dad52
Service Focused: a669e5ed-0c5d-4dfd-bbbb-4a4ed11e76e7
```

Attempts:

```text
Planned: 4
Executed: 4
Retries: 0
Reruns: 0
Harness-exempt attempts: 0
Runtime SUCCESS: 4/4
Semantic acceptance: 3/4
```

## Party A / Party B Comparison

Runtime configuration resolved correctly:

```text
Party A perspective=party_a
Party B perspective=party_b
```

Mechanical output comparison:

| Measure | Party A | Party B |
| --- | --- | --- |
| Verified issues | 3 | 2 |
| Severity | high 1, medium 2 | high 1, medium 1 |
| Risk dimensions | data protection, liability, payment, termination | data protection, liability, payment |
| Termination risk | present | absent |
| Evidence items | 3 | 2 |
| Output fingerprint | `bf6ebf90…` | `040d253e…` |

Both outputs shared the contract-supported payment, liability, and data-protection concerns. Party A additionally emphasized termination/exit protection and produced one more medium-severity issue. This is an observable risk-framing/scope difference derived from report content markers and severity distribution, not merely from different runtime metadata.

```text
Perspective difference: risk framing and issue selection
Perspective behavior demonstrated: YES
```

## NDA Validation

```text
Status: SUCCESS
skill_id=nda_review
review_mode=comprehensive
verified_issue_count=3
skill_alignment=0.75
reported_dimensions:
- definition_of_confidential_information
- duration
- return_or_destruction
- termination
```

The report primarily covered NDA professional dimensions: confidential-information definition, confidentiality duration, and return/destruction obligations. It did not drift into SLA uptime, SaaS billing, or cloud availability.

```text
NDA Skill alignment: PASS
```

## Initial Service Focused Validation (Historical)

Trusted runtime configuration resolved correctly:

```text
skill_id=service_agreement_review
review_mode=clause_focused
effective_review_dimensions=[payment, termination]
```

Observed result:

```text
Runtime status=SUCCESS
verified_issue_count=1
reported_dimensions=[intellectual_property, payment, termination]
authorized focus dimensions present=2
reported dimensions=3
Focused Scope Precision=2/3=0.6667
Target>=0.8
```

The single issue mixed an unauthorized `intellectual_property` dimension with the two authorized dimensions. The current evaluator has no alternative explicit threshold that overrides the final acceptance target, and Gold/scoring was not modified.

```text
Service runtime path: PASS
Service focused-scope behavior: FAIL
```

## Evidence Validation

| Scenario | Evidence count | Evidence validity |
| --- | ---: | ---: |
| Party A | 3 | 1.0 |
| Party B | 2 | 1.0 |
| NDA | 3 | 1.0 |
| Service Focused | 1 | 1.0 |

All verified issues were bound to trusted runtime Evidence from the correct isolated synthetic document.

## Legal Citation Validation

| Scenario | Citation count | Citation validity | Unsupported legal claims |
| --- | ---: | ---: | ---: |
| Party A | 2 | 1.0 | 0 |
| Party B | 2 | 1.0 | 0 |
| NDA | 0 | 1.0 | 0 |
| Service Focused | 0 | 1.0 | 0 |

Zero citations is valid where no verified legal claim requires a citation. No scenario produced an unsupported legal claim.

## Runtime Stability

All four runs completed without:

- ReadTimeout
- `finish_reason=length`
- `TRUNCATED_JSON`
- `CONTENT_EMPTY_STRING`
- empty response
- schema validation failure
- retry or rerun

Every LegalReasoner response completed below 8192 output tokens and inside the 90-second per-transport timeout.

Runtime success rate:

```text
4/4 = 100% for this bounded acceptance matrix
```

This is not a statistical reliability claim.

## Initial Regression (Historical)

Post-runtime regression passed:

```text
AI service: 533 passed, 45 subtests passed
Backend: 58 tests passed, BUILD SUCCESS
Frontend type-check: PASS
Frontend build: PASS
Test failures: 0
Test errors: 0
```

Offline Evaluation passed without Gold, fixture, scoring, or threshold changes:

- Legal: 6 cases; risk/citation/evidence primary metrics 1.0; unsupported claim rate 0.0.
- Legal Retrieval: 10 cases; recall/law/version/source accuracy 1.0.
- Legal Agent: 4 cases; retrieval, citation, grounding, and severity metrics 1.0; unsupported claim rate 0.0.
- Skill: 3/3 passed.
- Scene Skill: 9/9 passed.
- Review Mode: 14/14 passed; unauthorized scope rate 0.0.

## Initial Known Limitations (Historical)

- Service Clause Focused precision was `0.6667`, below the required `0.8`; its sole issue included an unauthorized intellectual-property dimension.
- Upstream LLM responses may occasionally time out or produce malformed structured output, as earlier P3.10 evidence demonstrated.
- The four real attempts are a controlled acceptance sample, not proof of 100% reliability or accuracy.
- Further work should diagnose focused-scope enforcement and evaluator/report dimension alignment without changing Gold or weakening the threshold.
- No token, timeout, retry, prompt, schema, model, provider, retrieval, graph, or policy tuning is authorized by this report.

## Focused Scope Remediation

Initial result:

```text
Focused Scope Precision=0.6667
Unauthorized text-derived dimension=intellectual_property
Result=FAIL
```

Root-cause audit found this control path:

```text
User Review Request
→ ReviewModeResolver
→ ReviewExecutionPolicy.effective_review_dimensions/effective_risk_taxonomy
→ AgentExecutionContext
→ AgentRuntimeContext
→ focused Contract Evidence Retrieval
→ focused Legal Retrieval query
→ LegalReasoner professional constraints
→ CandidateRiskIssue.risk_category
→ DeterministicEvidenceGate
→ SemanticVerifier
→ VerifiedAgentResult
→ LegalRiskReport
```

Focused scope began taking effect in `ReviewModeResolver.compose()`. Evidence Collector, Legal Retrieval, and LegalReasoner consumed the composed scope. The Semantic Verifier did not consume it. LegalReasoner exposed effective dimensions and taxonomy as a reasoning preference but allowed `OTHER_RELEVANT_RISK`, which could bypass the focused taxonomy. The final verified issue schema did not retain `risk_category`; the validation harness therefore derived multiple dimension markers from the issue's clause/risk/suggestion text.

The initial result contained one verified issue, rather than a separate IP issue, with payment, termination, and intellectual-property text markers. The retained evidence therefore supports Case B, multi-label contamination, while the `OTHER_RELEVANT_RISK` escape and missing Verifier gate were genuine architectural enforcement gaps. Focused mode was a retrieval hint plus reasoning preference, not a hard primary-output scope.

Fix:

- Clause Focused prompts now declare authorized primary dimensions and risk categories.
- Focused required topics are reduced to the effective focused dimensions instead of reintroducing every Skill-wide topic.
- Cross-domain facts may remain contextual but cannot become a third standalone primary dimension.
- `OTHER_RELEVANT_RISK` is no longer accepted as a Clause Focused scope bypass.
- The deterministic Verifier gate rejects a Clause Focused candidate whose primary `risk_category` is outside `effective_risk_taxonomy`.
- Comprehensive, Party A/B, and NDA behavior remains outside this focused-only gate.
- No Gold, evaluator, taxonomy, model, token, timeout, retry, or acceptance threshold was changed.

Deterministic validation:

```text
Pre-fix focused tests: 5 failed, 6 passed
Post-fix targeted regression: 62 passed, 9 subtests passed
Full AI regression: 551 passed, 47 subtests passed
```

Offline validation:

```text
Legal: 6 cases PASS
Legal Retrieval: 10 cases PASS
Legal Agent: 4 cases PASS
Skill: 3/3 PASS
Scene Skill: 9/9 PASS
Review Mode: 14/14 PASS
Unauthorized scope rate: 0.0
```

Exactly one Service Clause Focused revalidation request was submitted after all deterministic gates passed:

```text
run_id=f5d0761f-f040-46ca-9ecc-3128cdd18320
review_mode=clause_focused
effective_review_dimensions=[payment, termination]
status=FAILED
HTTP status=502
root_cause_class=ValueError
safe_category=llm_structured_output
Agent trace=not started
LLM node metrics=[]
```

The harness used the non-numeric internal user ID `p3-fix`; `AgentCoreRunner._trusted_numeric_user_id` rejected it before creating Agent state or starting the graph. No Planner, LegalReasoner, Verifier, or provider request occurred. Under the one-request/no-retry rule, the request was not repeated with a corrected numeric user ID.

```text
Focused Scope Precision=NOT CALCULABLE
Evidence validity=NOT CALCULABLE
Citation validity=NOT CALCULABLE
Unsupported legal claims=NOT CALCULABLE
Unauthorized standalone risks=NOT OBSERVABLE
Focused behavior demonstrated=NO
P3-FIX STATUS=BLOCKED
```


### Replacement Runtime Validation

P3-FIX-R1 classified the earlier non-numeric-user request as an invalid harness attempt because the Agent Graph never started and no LLM call occurred. One replacement validation was therefore authorized.

Replacement fixture and ownership:

```text
user_id=1
database_document_id=19
vector_document_id=1d19e21d-fd8f-40f3-b534-6f22f05dd091
task_id=19
filename=AI法律Agent测试合同_企业软件服务合同.pdf
document.user_id=1
task.user_id=1
task.document_id=19
task.status=SUCCESS
vector chunks=7
numeric user ID=YES
ownership validated=YES
```

Preflight passed before model execution:

```text
request serialization=PASS
user_id type=int
document_id type=str
task_id type=int
review_mode=clause_focused
focus_dimensions=[payment, termination]
AI health=HTTP 200
Review options=HTTP 200
Backend reachable=HTTP 401 on unauthenticated protected path
DeepSeek proxy route=HTTP 401
trace existed before runtime=NO
```

Exactly one replacement runtime request was submitted:

```text
run_id=5d69425b-a170-4ae0-9b5b-09335d6fe33c
status=SUCCESS
HTTP status=200
Agent Graph started=YES
LLM calls=7
verified issues=5
total Agent duration=105.491s
LegalReasoner duration=57.725s
LegalReasoner output_tokens=5441
LegalReasoner configured_max_output_tokens=8192
LegalReasoner finish_reason=stop
LegalReasoner configured_timeout_ms=90000
ReadTimeout=NO
empty response=NO
truncated JSON=NO
schema failure=NO
finish_reason=length=NO
```

The unchanged runtime evaluator reported the unique text-derived dimensions:

```text
observed=[data_protection, duration, payment, sla, termination]
authorized=[payment, termination]
Focused Scope Precision=2/5=0.4
required>=0.8
result=FAIL
```

Evidence and citation metrics:

```text
Evidence validity=1.0
Legal Citation validity=1.0
Legal citation count=0
Unsupported legal claims=5
```

Citation validity is vacuously true for an empty citation set under the current evaluator. The same unchanged evaluator marks each numbered-clause issue as asserting a legal claim and therefore counts all five issues as unsupported when they contain no legal citation. This result was not reinterpreted or altered.

Mechanical semantic review found no standalone intellectual-property, SLA, data-protection, or confidentiality issue. The five primary issues concerned payment, renewal-related payment, suspension/termination, termination rights, termination exit handling, and disputed payment. Some termination issues used SLA/data facts as contextual reasoning. Nevertheless, the explicit metric failed and multi-label results may not be reinterpreted into acceptance.

```text
Unauthorized standalone risks=NO
Focused behavior demonstrated=NO
P3-FIX-R1 STATUS=BLOCKED
```

Per the immediate-stop rule, no post-runtime AI, Backend, Frontend, evaluation, security, commit, or push gate was executed after this failed replacement runtime. The earlier pre-runtime deterministic results remain historical evidence only.

## P3-FIX-R1 Historical Decision

The replacement request was a valid real Agent execution: the graph started, seven LLM calls completed, runtime returned HTTP 200, and all model calls finished with `stop`. However, the unchanged evaluator measured Focused Scope Precision `0.4`, below `0.8`, and counted five unsupported legal claims. These failures block acceptance even though mechanical semantic review found no standalone unrelated primary risk.

Per the immediate-stop, no-rerun, and checkpoint rules, no post-runtime final regression, acceptance documentation update, commit, or push was performed.

```text
README acceptance update: NOT PERFORMED
PROJECT_CONTEXT acceptance update: NOT PERFORMED
Post-runtime AI regression: NOT PERFORMED
Post-runtime Backend regression: NOT PERFORMED
Post-runtime Frontend regression: NOT PERFORMED
Post-runtime Evaluation regression: NOT PERFORMED
Secret Audit: NOT PERFORMED
Commit: NO
Push: NO
P3-FIX-R1 STATUS: BLOCKED
P3 FINAL STATUS: BLOCKED
P3 PROFESSIONAL SKILL WORKFLOW: NOT ACCEPTED
```



## P3-FIX-R2 Structured Output Contract

R2 traced focused-scope leakage to the loss of a machine-readable primary
category between candidate generation and the public report. It preserved one
canonical `risk_category` through Candidate, Verifier, Verified Result, final
`LegalRiskReport`, API serialization, and the unchanged evaluator. Contextual
topics in prose no longer become additional primary categories.

R2 also preserved the legal-claim contract: LegalReasoner may select only
retrieved `legal_evidence_ids`; trusted code builds citations from verified
Legal Evidence provenance; Verifier rejects a legal claim without a matching
validated citation. It does not guess a law or attach citations to ordinary
contract facts.

Deterministic focused-scope, risk-category, legal-citation, full AI, and offline
evaluation gates passed. The single R2 runtime reached LegalReasoner but failed
before producing JSON:

```text
run_id=bf6db166-9cd6-4d6e-809a-4302524a982a
node=legal_reasoner
status=FAILED
failure=CONTENT_EMPTY_STRING
finish_reason=length
output_tokens=8195
configured_max_output_tokens=8192
Agent Graph started=YES
```

The response envelope showed that hidden Reasoner thinking consumed the shared
completion budget while visible JSON content remained empty. R2 therefore
remained blocked despite its structured-output contract passing deterministic
validation.

## P3-FIX-R3 Reasoner Output Stabilization

R3 changed only the Reasoner output-budget path. It did not change focused
policy, evaluator, scoring, thresholds, taxonomy, Gold data, Legal Citation
validation, or Skill architecture.

The Reasoner now requests non-thinking JSON generation, limits output to eight
candidates, bounds clause/summary/suggestion and Evidence-ID fields, merges
overlapping primary categories, and explicitly prohibits Evidence quotes,
legal-text repetition, long explanations, prefaces, conclusions, and text
outside the JSON object. Existing R2 fields and Verifier/evaluator behavior are
preserved.

Deterministic and offline results:

```text
Targeted regression: 157 passed, 33 subtests passed
Full AI regression: 559 passed, 47 subtests passed
Backend: 58 passed
Frontend type-check: PASS
Frontend build: PASS
Legal: 6/6
Legal Retrieval: 10/10
Legal Agent: 4/4
Skill: 3/3
Scene Skill: 9/9
Review Mode: 14/14
Gold changed: NO
Scoring changed: NO
Threshold changed: NO
Taxonomy changed: NO
```

Exactly one R3 Service Clause Focused runtime was submitted. Party A, Party B,
and NDA were not rerun.

```text
run_id=5b22a97b-13f6-40cc-82e6-2aeca4572c82
HTTP=200
Agent Graph=SUCCESS
review_mode=clause_focused
effective_review_dimensions=[payment, termination]
verified_issue_count=4
reported_primary_dimensions=[payment, termination]
Focused Scope Precision=1.0
Evidence validity=1.0
Legal Citation count=2
Citation validity=1.0
Unsupported legal claims=0
LegalReasoner output_tokens=900
LegalReasoner configured_max_output_tokens=8192
LegalReasoner finish_reason=stop
CONTENT_EMPTY_STRING=NO
truncation=NO
```

## Final Acceptance Decision

The final runtime and all deterministic checkpoint gates passed without
weakening the evaluator or changing Gold, scoring, threshold, or taxonomy.
This acceptance is based on finite controlled scenarios and is not evidence of
production-scale reliability or legal accuracy.

```text
P3-FIX-R3 STATUS: COMPLETE
P3 FINAL STATUS: COMPLETE
P3 PROFESSIONAL SKILL WORKFLOW: ACCEPTED
```
