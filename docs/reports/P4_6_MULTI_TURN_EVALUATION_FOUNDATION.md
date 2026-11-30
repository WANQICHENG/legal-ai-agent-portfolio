# P4_6_MULTI_TURN_EVALUATION_FOUNDATION

## A. Existing Evaluation Audit

P4.6 extends the existing repository-level offline evaluation family. The audit found these reusable conventions:

- `evaluation/scripts/run_evaluation.py` is the unified entry point for score, benchmark, Legal, Legal Retrieval, Legal Agent, and Skill reports.
- Legal Agent evaluation separates sample-only Gold cases from checked-in baseline observations and computes deterministic metrics without an LLM judge.
- Scene Skill and Review Mode evaluations validate sample-only datasets and report per-case deterministic pass/fail results.
- Existing report writers serialize dataclass results to bounded JSON files under `evaluation/reports/`.
- Existing scoring is exact-match/set based. P4.6 does not change P1, P2, or P3 metrics, thresholds, datasets, Gold annotations, or report files.

The P4.6 adapter follows those conventions in `evaluation/multiturn_evaluation.py`. It imports only Python standard-library modules and does not import the Agent, Conversation, Finding, Approval, LLM, embedding, or vector-store implementations.

## B. Dataset Design

The Gold dataset is `evaluation/datasets/legal_agent/multi_turn_cases.json`; its formal JSON Schema is `evaluation/schemas/multiturn_case_schema.json`.

Dataset properties:

- version: `p4.6-v1`;
- `sample_only: true` is mandatory;
- six synthetic cases;
- no real user data, production identifier, credential, or contract body;
- each case pins `case_id`, `skill_id`, `skill_version`, `document_type`, and two or more turns;
- each turn defines `turn_id`, `role`, a synthetic message, `expected_state`, `expected_findings`, and `expected_action`;
- Finding expectations contain only stable IDs, risk category, severity, lifecycle status, and citation IDs.

The six cases cover:

1. verified Finding retention and correct follow-up reference;
2. cross-turn category/severity/status consistency;
3. Conversation A/B memory isolation;
4. refusal to invent a nonexistent historical IP Finding;
5. pending, approved, rejected, and expired Approval behavior plus terminal-state persistence;
6. stable legal citation references across turns.

## C. Metrics

All metrics use exact IDs/enums/actions. There is no fuzzy matching, semantic similarity, model judge, or configurable threshold.

| Metric | Deterministic calculation |
| --- | --- |
| Finding Retention Accuracy | Required historical Finding IDs recovered / evaluated recall turns. |
| Finding Consistency Score | Findings with exactly matching `risk_category`, `severity`, and `status` / expected Finding observations. |
| Memory Hallucination Rate | Recalled Finding IDs not expected for the turn / all recalled Finding IDs; zero when no Finding is recalled. |
| Cross Conversation Isolation | Turns with no recalled ID outside their allowlisted Conversation Finding set / evaluated turns. |
| Approval Transition Accuracy | Approval turns whose exact status and action both match Gold / approval turns. |
| Citation Continuity | Expected citation ID sets retained by the same Finding / citation-bearing Finding observations. |
| Replay Consistency | Cases whose normalized repeated runs are identical / cases. `run_id` is deliberately excluded. |

P4.7 preparation metrics are also emitted by the offline evaluator:

- Approval Request Correctness;
- Approval Decision Persistence;
- Unauthorized Continue Rate;
- Expired Approval Handling;
- Replay Safety.

These metrics evaluate fixtures only. They do not imply that an HITL Runtime exists.

## D. Runner

Unified execution:

```bash
python evaluation/scripts/run_evaluation.py --report-mode multi-turn
```

Optional arguments:

- positional dataset path overrides the default Gold dataset;
- `--multiturn-baseline` overrides the default baseline fixture;
- `--output` overrides the report path.

The default output is `evaluation/reports/latest_multiturn_eval.json`. A structural or sample-only violation fails safely before a report is written.

## E. Baseline

`evaluation/datasets/legal_agent/multi_turn_baseline.json` is a finite offline framework fixture. It contains synthetic, exact observations and `replay_count: 3` for every case.

It uses no:

- LLM or DeepSeek request;
- embedding model;
- vector store;
- network request;
- Agent Graph;
- Conversation/Finding/HITL Runtime.

Baseline result:

| Metric | Result |
| --- | ---: |
| Finding Retention Accuracy | 1.0 |
| Finding Consistency Score | 1.0 |
| Memory Hallucination Rate | 0.0 |
| Cross Conversation Isolation | 1.0 |
| Approval Transition Accuracy | 1.0 |
| Citation Continuity | 1.0 |
| Replay Consistency | 1.0 |
| Unauthorized Continue Rate | 0.0 |

This proves the deterministic evaluation framework and fixture agree. It is not real-model, runtime-scale, or production reliability evidence.

## F. Security Boundary

The generated report contains only:

- dataset/baseline versions and sample-only marker;
- case count;
- aggregate metrics;
- bounded failures containing only `case_id`, `turn_id`, metric name, and safe code;
- boolean security checks.

The report does not contain user data, contract text/body, turn messages, Prompt, chain-of-thought, reasoning traces, evidence quotes, raw LLM/model output, credentials, or tokens. `sanitize_report_payload` recursively removes prohibited keys, and report generation performs a second prohibited-key assertion before writing.

The evaluator never derives Conversation ownership from user-supplied text. Isolation is scored only from explicit synthetic Conversation-scoped Finding allowlists.

## G. Tests

P4.6 targeted tests:

```text
tests/evaluation/test_multiturn_evaluation.py
8 passed
```

Coverage includes:

- dataset loading and required Conversation Gold fields;
- Draft 2020-12 JSON Schema validation;
- rejection of a non-sample dataset;
- complete metric calculation;
- cross-Conversation leak and hallucination detection;
- Approval transition and unauthorized-continue detection;
- replay mismatch detection;
- recursive report security filtering and generated-report content checks.

Regression results:

| Suite | Result |
| --- | --- |
| AI Service | 570 passed, 47 subtests passed |
| Existing AI evaluation tests | 55 passed |
| Backend | 75 passed, 0 failures/errors/skips |
| Legal offline evaluation | 6/6 |
| Legal Retrieval offline evaluation | 10/10 |
| Legal Agent offline evaluation | 4/4 |
| Skill offline evaluation | 3/3 |
| Scene Skill offline evaluation | 9/9 |
| Review Mode offline evaluation | 14/14 |

P1, P2, P3, P4.3, and P4.4 regression evidence remains passing. No real DeepSeek validation was run.

## H. Runtime Impact

| Surface | Impact |
| --- | --- |
| Agent Runtime | NO |
| Conversation Runtime | NO |
| Finding Runtime | NO |
| HITL Runtime | NO |
| Prompt | NO |
| Planner / Reasoner / Verifier | NO |
| Skill Runtime | NO |

P4.6 adds an evaluation adapter, synthetic Gold/schema/baseline, tests, a sanitized report, and this report only.

## I. Git Audit

P4.6 changes are limited to:

- `evaluation/multiturn_evaluation.py`;
- `evaluation/datasets/legal_agent/multi_turn_cases.json`;
- `evaluation/datasets/legal_agent/multi_turn_baseline.json`;
- `evaluation/schemas/multiturn_case_schema.json`;
- `evaluation/scripts/run_evaluation.py` for the new `multi-turn` mode;
- `evaluation/reports/latest_multiturn_eval.json`;
- `tests/evaluation/`;
- this report.

Existing P1/P2/P3 Gold files, scoring, thresholds, taxonomy, Agent Graph, Runtime, and Prompt files were not modified by P4.6. Final validation includes `git diff --check`, path-scope review, generated-artifact review, and confirmation that no commit or push occurred.
