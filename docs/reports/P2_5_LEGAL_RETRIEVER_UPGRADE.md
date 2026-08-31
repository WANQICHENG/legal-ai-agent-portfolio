# P2.5 Legal Retriever Upgrade

## Summary

P2.5 adds an opt-in legal-aware retrieval path over the existing isolated
`legal_laws` collection. The legacy `LegalRetriever.search()` API remains
compatible for the current Agent runtime, while `search_legal()` provides
intent mapping, metadata scoping, hybrid ranking, and content-free provenance
results.

## Retrieval Architecture

The new deterministic path is:

LegalRetrievalQuery -> Legal Intent Profile -> Chroma metadata filter ->
semantic candidates -> hybrid ranker -> LegalRetrievalResult.

The implementation continues to use the existing local
`all-MiniLM-L6-v2` embedding adapter and never queries `legal_documents`.

## Intent Mapping

P2.5 supports exactly seven intents:

- payment
- breach
- termination
- liability
- confidentiality
- ip
- data_protection

Intent profiles map user-facing risk language to the actual verified vector
categories `contract`, `privacy`, and `data_security`, plus preferred law
names and deterministic keyword sets. Unsupported intent text fails explicitly.

## Hybrid Retrieval

Candidate retrieval uses Chroma semantic similarity with metadata filters for:

- active status
- applicable verified category
- optional law scope

The centralized `LegalRetrievalConfig` weights are:

- semantic score: 0.6
- keyword/query-overlap score: 0.2
- metadata score: 0.2

No article-specific boost or additional embedding model is used.

## Ranking

Ranking considers active status, correct category, exact article-number match,
semantic similarity, and official-source metadata. Effective-date and explicit
law-scope constraints are fail-closed filters.

Every public retrieval result excludes article content and must carry matching:

- article_id
- document_id
- version
- content_hash
- source_url

The result and provenance models reject any identity or metadata mismatch.

## Evaluation

The sample-only retrieval dataset contains 10 cases covering contract breach,
damages, liquidated damages, termination, payment/performance, personal
information processing, and data security.

Metrics:

- Article Recall@K
- Law Accuracy
- Version Accuracy
- Wrong Law Rate
- Citation Source Accuracy

Measured against the existing 16-vector local `legal_laws` collection:

- Article Recall@5: 1.0
- Law Accuracy: 1.0
- Version Accuracy: 1.0
- Wrong Law Rate: 0.2
- Citation Source Accuracy: 1.0

The non-zero Wrong Law Rate reflects mixed PIPL/Data Security Law results in
data-protection Top-5 sets. It is retained as measured rather than hidden.

## Tests

Focused tests cover intent mapping, real metadata filtering, hybrid ranking,
law-scope isolation, provenance preservation, content-free result models,
dataset loading, deterministic metrics, and wrong-law accounting.

- Legal Knowledge plus P2.5 evaluation tests: 84 passed.
- Full AI Service: 423 passed, 23 subtests passed.
- P1 legal evaluation: 6 cases, all positive metrics 1.0 and unsupported rate 0.0.
- P2.5 legal retrieval evaluation: 10 cases completed.

## Security Audit

Retrieval result and evaluation report data contain only legal IDs, metadata,
provenance, scores, and metric values. They do not include user IDs, JWTs,
tokens, passwords, contract content, prompts, or model output.

No Agent, LLM, external legal database, or network service is invoked by the
deterministic evaluation.

## Limitations

- The verified legal dataset remains intentionally limited to 16 articles.
- Intent extraction is deterministic keyword mapping, not legal reasoning.
- Hybrid scoring does not provide cross-encoder reranking.
- P2.5 does not connect the new query model to the Agent Graph.
- Data-protection Top-5 results may correctly span more than one applicable law,
  which the strict Wrong Law Rate metric still counts when a case lists one law.
