# P1 Evaluation Foundation

## Dataset Design

P1 adds six sample-only Gold Cases under `evaluation/datasets/legal_agent/`.

Coverage:

- SaaS: payment, SLA, and liability.
- NDA: confidentiality and intellectual property.
- Service agreement: termination and liability.

The referenced contracts are synthetic text fixtures. They contain no customer data,
production document IDs, user IDs, credentials, or private legal material.

## Metrics

The evaluator computes deterministic metrics without an LLM judge, embeddings, or
fuzzy matching:

- Risk precision, recall, and F1.
- Gold severity accuracy.
- Evidence coverage using document scope, positive page, non-negative chunk index,
  and non-blank quote.
- Citation accuracy for expected contract pages/chunks and legal source metadata.
- Unsupported claim rate.
- Three-run category similarity, severity agreement, and citation stability.

## Runner

`evaluation/legal_eval_runner.py` accepts an injected Agent execution adapter.
The bundled baseline adapter replays only versioned sample observations and never
calls the production Agent or DeepSeek.

Command:

```bash
python evaluation/scripts/run_evaluation.py --report-mode legal
```

Output:

`evaluation/reports/latest_legal_eval.json`

## Baseline

Version: `v0.4-baseline`

Cases: 6

The deterministic sample baseline currently scores 1.0 for risk precision, recall,
F1, severity accuracy, citation accuracy, evidence coverage, and consistency.
Unsupported claim rate is 0.0.

These figures validate the evaluation pipeline and fixtures. They are not a claim
about real-model or production quality. A future authorized real run can supply a
different external adapter while retaining the same Gold data and metric definitions.

## Tests

- P1 focused tests: 6 passed.
- Full AI Service suite: 359 passed, 23 subtests passed.
- No real Agent or DeepSeek call was made by P1 tests or baseline generation.

## Security

Generated reports store only case IDs, statuses, safe error categories, run counts,
and numeric metrics. They exclude questions, contract content, evidence quotes,
prompts, model responses, JWTs, API keys, user IDs, and credentials.

## Limitations

- The baseline observations are sample-only and deterministic.
- Public reports do not expose internal Evidence IDs; contract citation identity is
  evaluated with document ID, page, and chunk index.
- Legal citations are evaluated from structured legal source metadata.
- No human or LLM judge is included.
- No real provider variance or latency baseline is claimed in P1.
