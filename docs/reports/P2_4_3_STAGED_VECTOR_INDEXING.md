# P2.4.3 Staged Vector Indexing

## Summary

P2.4.3 adds a repeatable and validated Legal Knowledge vector build pipeline with explicit staging and rollback-safe publishing. The verified `LegalDatasetBundle` is embedded into `legal_laws_staging`, fully validated, and only then may be copied to `legal_laws`.

The default Legal Retriever continues to use `legal_laws`. Contract RAG and `legal_documents` are unchanged.

## Index Pipeline

```text
LegalDatasetBundle
  -> LegalVectorRecord generation
  -> legal_laws_staging replacement
  -> count/content/metadata validation
  -> STAGED manifest
  -> explicit publish
  -> legal_laws copy
  -> production validation
  -> SUCCESS manifest
```

Build replaces staging deterministically, preventing stale records from earlier builds. Rebuilding the same Dataset preserves the same IDs, documents, metadata, vectors, and vector count.

## Embedding

The explicit CLI factory reuses the existing project `get_embedding_model()` adapter and configured model name. No new provider or model is introduced.

Current configuration:

- Model: `all-MiniLM-L6-v2`
- Runtime adapter: existing local Chroma ONNX embedding adapter
- Expected production dimension: 384
- Manifest dimension: observed from the actual embedding response

Tests inject a deterministic four-dimensional adapter and do not download or call an external model.

## Vector Metadata

Every Legal Article vector contains:

- `document_id`
- `article_id`
- `law_name`
- `article_number`
- `document_number`
- `version`
- `effective_date`
- `status`
- `source_url`
- `content_hash`
- `document_hash`
- `category`
- `source`

Metadata is string-serializable and retains the provenance needed for later Citation verification. It contains no user, contract, credential, prompt, or model-output fields.

## Staging Strategy

`LegalVectorStore` accepts only the two legal collection names:

- `legal_laws_staging`
- `legal_laws`

The build path requires the staging collection. It clears only staging, writes the complete new record set, then validates:

- expected Article count equals vector count;
- IDs are unique and exactly match the Dataset;
- all metadata fields and values match the source bundle;
- stored Article text matches the validated Article;
- record components are complete.

A failed or incomplete staging state is never promoted.

## Publish Process

Publish first revalidates staging. It exports the previous production records, copies all staging records to production, and validates production against the same bundle.

If copy or production validation fails, production is cleared and restored from the exported backup. The manifest remains STAGED and SUCCESS is never reported.

The implementation does not rely on Chroma collection rename support.

## Manifest

Explicit build/publish writes an atomic JSON manifest containing:

- Dataset version and UTC build time;
- target and staging collection names;
- document, source Article, and vector counts;
- configured embedding model and observed dimension;
- `STAGED` or `SUCCESS` status.

Manifest output contains no legal text or sensitive runtime data.

## Tests

Isolated Chroma integration tests cover:

- 16 verified Articles produce 16 vectors;
- build writes only `legal_laws_staging`;
- complete provenance metadata;
- publish copies staging into `legal_laws`;
- repeated build is idempotent;
- invalid staging cannot overwrite production;
- failed production validation restores the previous production index;
- explicit CLI build/publish delegation;
- manifest generation and status transitions.

All test vector stores use per-test temporary Chroma persistence.

## Security Audit

Vector metadata excludes:

- `user_id`
- JWT/token/password
- contract content
- prompt
- model output

The store rejects any collection name other than the two isolated Legal Knowledge collections. No operation can target `legal_documents`.

No Agent, LLM, Backend, Frontend, API, or database operation is added.

## Limitations

- Actual persistent indexing runs only when an operator explicitly supplies `--build-index` and then `--publish-index`.
- The publish rollback is process-local and record-copy based; it is not a distributed transaction.
- Manifest history currently keeps only the configured latest file.
- No Retriever ranking, Agent integration, or Citation UI change is included.
