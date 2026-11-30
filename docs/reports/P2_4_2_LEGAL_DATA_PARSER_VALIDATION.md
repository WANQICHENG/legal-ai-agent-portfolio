# P2.4.2 Legal Data Parser & Validation Pipeline

## Summary

P2.4.2 adds a deterministic, offline path from the P2.4.1 verified JSON datasets to typed `LegalDocument` and `LegalArticle` objects collected in a `LegalDatasetBundle`. The pipeline performs validation only and is ready to become input to a later staged indexer.

No Agent Runtime, Retriever, Citation, Prompt, API, Embedding, Chroma, Backend, or Frontend behavior is changed.

## Parser Implementation

`legal_knowledge/parser.py` supports:

- parsing one explicit dataset file;
- parsing multiple explicit dataset files into one bundle;
- parsing all files referenced by the validated local Registry;
- preserving all document and article metadata;
- deriving IDs only from JSON payload fields, never from filenames;
- deterministic, content-independent error reporting.

Each parsed record is constructed through the existing P2.2 `validate_document()` and `validate_article()` functions.

## Validation Rules

The pipeline retains existing strict Schema validation and adds bundle integrity validation:

- required document and article fields;
- legal status, date, version, URL, and SHA-256 syntax;
- global document and article ID uniqueness;
- unique `document_number + version`;
- unique `document_id + article_number + version`;
- every Article must reference a Document in the parsed bundle;
- source snapshot paths must stay inside the Dataset root.

Failures raise `LegalDatasetPipelineError` containing `ValidationIssue` records with only code, level, object type, object ID, and a safe message.

## Hash Verification

- Article hash: SHA-256 of the exact UTF-8 bytes of `article.content`.
- Document hash: SHA-256 of the complete bytes of `document.source_snapshot`.
- Any difference emits `HASH_MISMATCH` and rejects the bundle.
- Missing snapshots and paths escaping the Dataset root are rejected separately.

No legal text is included in validation error output.

## Duplicate Detection

The validation stage rejects:

- `DUPLICATE_DOCUMENT_ID`;
- `DUPLICATE_DOCUMENT_VERSION`;
- `DUPLICATE_ARTICLE_ID`;
- `DUPLICATE_ARTICLE_VERSION`;
- `ORPHAN_ARTICLE`.

Checks apply across all files in a multi-file parse, not only within one source JSON file.

## CLI

Validate-only:

```bash
cd ai-service
venv/bin/python -m legal_knowledge.ingestion --validate-only
```

Dry run:

```bash
cd ai-service
venv/bin/python -m legal_knowledge.ingestion --dry-run
```

Both commands parse the registered 3 documents and 16 articles. Dry-run reports 16 estimated vectors and `legal_laws` as the future target, but always reports `Index Created: NO`. The module imports no Indexer, Vector Store, Chroma, or Embedding component.

## Tests

Focused tests cover:

- single-file and multi-file parsing;
- metadata and payload ID preservation;
- missing required fields;
- Article and Document hash mismatch;
- orphan Article detection;
- duplicate ID and composite version detection;
- validate-only output;
- dry-run output and absence of indexing dependencies;
- safe structured CLI failure output.

The existing Legal Knowledge and complete AI Service test suites are also executed as regression gates.

## Security Audit

Validation events and CLI failures never include user IDs, JWTs, tokens, passwords, contract/customer content, prompts, model output, Article content, or snapshot content. Only legal metadata IDs, validation categories, hashes through comparison, and safe result counts are processed.

No network request, model call, database mutation, vector operation, or external service is introduced.

## Limitations

- This phase does not create embeddings or vector records.
- The CLI does not stage, replace, or write any Chroma collection.
- No automatic download, source refresh, amendment reconciliation, or legal-effect update is implemented.
- Parser input is limited to the existing strict P2.2 JSON Dataset shape.
