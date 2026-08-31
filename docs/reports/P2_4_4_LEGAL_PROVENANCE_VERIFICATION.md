# P2.4.4 Legal Provenance Verification

## Summary

P2.4.4 adds deterministic, fail-closed provenance verification without changing
Agent runtime behavior, retrieval ranking, prompts, public APIs, or citation
generation logic. The verified local dataset contains 3 legal documents and 16
articles.

## Provenance Chain

The validated chain is:

Official source snapshot -> LegalDocument -> LegalArticle -> vector metadata ->
LegalRetriever result -> LegalEvidence (L#) -> LegalCitation (LC#).

Legal citations remain program-built from trusted LegalEvidence entries. They are
not accepted from model memory or unverified model output.

## Validation Rules

- A source snapshot must remain inside the dataset root and its SHA-256 must
  equal LegalDocument.content_hash.
- Each article SHA-256 over UTF-8 content must equal LegalArticle.content_hash.
- Article.document_id must resolve to its exact LegalDocument.
- Vector IDs, documents, and metadata must cover the verified article universe
  exactly, without unknown, missing, or duplicate article IDs.
- Vector metadata must exactly match the article and document for identity,
  version, status, effective date, source URL, content hash, and document hash.
- Retriever results, L# evidence, and LC# citations must preserve the same
  trusted identity and version metadata.
- A mismatch raises LegalProvenanceError with only content-independent issue
  metadata and code PROVENANCE_MISMATCH or HASH_MISMATCH.

## Hash Verification

Document hashes are recomputed from source snapshot bytes. Article and stored
vector document hashes are recomputed from UTF-8 article content. A mismatch
blocks staging build and publish before a production collection operation.

A read-only audit of the existing local collections found:

- Documents: 3
- Verified articles: 16
- legal_laws vectors: 16
- legal_laws_staging vectors: 16
- Provenance result: PASS

## Version Isolation

A citation bound to article version 1.0 remains version 1.0. Validating that
citation against a simulated version 1.1 record fails rather than silently
upgrading the old citation.

## Citation Reproducibility

Building a citation twice from the same L# evidence yields identical law name,
article number, version, source URL, and content hash. A citation with an
unknown article or evidence ID is rejected.

## Test Results

Dedicated tests cover:

1. Article to vector, retriever, L# evidence, and LC# citation.
2. Complete vector-store coverage.
3. Unchanged snapshot hashes.
4. Modified snapshot rejection before staging writes.
5. Version isolation.
6. Citation reproducibility.
7. Invalid unbacked citation rejection.
8. Content-independent error reporting.

- P2.4.4 provenance tests: 8 passed.
- Legal Knowledge regression: 68 passed.
- Full AI Service regression: 407 passed, 23 subtests passed.
- P1 legal evaluation: 6 cases, all positive metrics 1.0, unsupported rate 0.0.

## Security Audit

Provenance issues contain only codes, object types, object IDs, and generic
messages. They do not contain user IDs, credentials, tokens, contract content,
prompts, model output, legal article text, or source snapshot text.

No user or contract data is added to legal vector metadata. The contract
collection remains isolated and untouched.

## Limitations

- Provenance validation proves internal consistency with the checked-in source
  snapshots; it does not independently certify the issuing authority's website.
- Publication remains an explicit local operation and is not automatically run.
- Retrieval ranking, legal reasoning quality, and UI presentation are outside
  P2.4.4 scope.
