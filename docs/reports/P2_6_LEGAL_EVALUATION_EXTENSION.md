# P2.6 Legal Evaluation Extension

## Summary

P2.6 adds an external, deterministic benchmark for legal retrieval,
authority alignment, Citation provenance, legal grounding, unsupported claims,
and three-run authority consistency. It does not change Agent Runtime or any
production retrieval behavior.

The default `legal-agent` command replays explicitly marked `sample_only`
observations. It does not invoke DeepSeek or the production Agent API.

## Dataset

- Dataset: `evaluation/datasets/legal_agent/legal_agent_cases_v2.json`
- Version: `p2.6-v1`
- Cases: 4
- Coverage: payment, termination, breach, and multi-authority data protection
- Knowledge version: `1.0`
- Inputs and evidence are synthetic evaluation fixtures only.

Each Gold Case records the risk category, expected authorities and articles,
expected contract-evidence location, answer requirements, forbidden claims,
and expected severity. Agent-shaped observations are kept separately from the
Gold annotations.

## Metrics

### Retrieval

- Article Recall@K: exact expected law/article pairs returned in Top-K.
- Authority Recall: expected laws represented in the returned set.
- Precision: exact expected law/article pairs divided by returned pairs.
- Wrong Authority Rate: unexpected returned laws divided by returned laws.

### Citation

Each legal Citation must resolve to an existing verified LegalArticle and
exactly match its law name, article number, version, source URL, and content
hash. The evaluator reports Citation integrity plus field-level authority,
version, source, and hash accuracy.

### Grounding

Grounding checks deterministic presence of a risk statement, contract
Evidence, legal basis, and recommendation. A legal claim is unsupported when
it has no legal Citation, cites an article outside the verified knowledge
universe, or contains a case-specific forbidden claim.

### Consistency

Three observations are required per case. Authority Set Similarity is the
average pairwise Jaccard similarity of exact law/article Citation sets.

## Runner

Run:

```bash
ai-service/venv/bin/python evaluation/scripts/run_evaluation.py \
  --report-mode legal-agent
```

The command writes
`evaluation/reports/latest_legal_agent_benchmark.json`. Existing
`legal` and `legal-retrieval` modes remain unchanged.

## Baseline

The deterministic sample-only baseline produced:

- Article Recall@K: 1.0
- Authority Recall: 1.0
- Retrieval Precision: 1.0
- Wrong Authority Rate: 0.0
- Citation Integrity: 1.0
- Grounding Score: 1.0
- Unsupported Claim Rate: 0.0
- Authority Set Similarity: 1.0

These numbers validate the evaluator and fixtures; they are not a claim about
live model quality.

## Tests

P2.6 tests cover multi-law and multi-article Gold Cases, exact retrieval
metrics, wrong-authority accounting, Citation version/source/hash integrity,
unsupported legal claims, three-run consistency, report generation, and
sensitive-field exclusion.

## Security Audit

The generated benchmark report contains only case identifiers, version
identifiers, status, and numeric metrics. It excludes questions, Prompt text,
contract Evidence quotes, raw model responses, user identifiers, credentials,
and tokens.

## Limitations

- The initial P2.6 baseline is offline and sample-only.
- No LLM Judge, embedding similarity, fuzzy matching, or human score is used.
- Authority consistency measures Citation-set stability, not semantic
  equivalence.
- A live authorized Agent adapter can be added later without changing metric
  definitions.
