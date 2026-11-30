# Phase N4.1 — Legal Knowledge Base Foundation

## Scope

N4.1 establishes an offline, versioned foundation for public Chinese legal knowledge. It is deliberately separate from the production Agent, contract RAG, Retriever and Vector Store runtime.

Implemented:

- `LegalArticle` immutable data model.
- Explicit JSON Schema declarations for articles and datasets.
- Local Dataset Registry with traversal-safe JSON paths.
- Strict JSON Loader with no automatic repair.
- Article, Dataset and Registry validation.
- Three `sample_only` Civil Code contract examples.
- Offline unit tests.

Not implemented:

- Legal Vector Index.
- Legal Retriever.
- Agent or Prompt integration.
- External legal database synchronization.
- Automatic legal text download or validity updates.

## Dataset format

Each dataset is a JSON object containing `dataset_id`, `version`, `sample_only` and an `articles` array. Every article contains:

```text
id, law_name, article_number, title, content, category,
status, effective_date, source
```

Allowed statuses are `active`, `repealed` and `unknown`. Dates use `YYYY-MM-DD`. IDs must be unique within a dataset, text fields must be non-blank, and unsupported fields are rejected.

## Trust boundary

The included Civil Code records are small sample fixtures for Schema/Loader validation. They are not a complete legal corpus and must be checked against an authoritative current source before retrieval, legal analysis or product use.

No dataset may contain user contracts, production Document IDs, questions, Prompt content, model output, JWT, API keys, database credentials or internal service tokens.

## Local validation

```bash
cd ai-service
venv/bin/pytest -q tests/legal_knowledge
```

Validation is deterministic and offline. It does not call DeepSeek, the Agent, ChromaDB or any external legal source.
