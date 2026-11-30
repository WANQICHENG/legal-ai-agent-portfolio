# Phase N4.2 — Legal Knowledge Vector Index and Retriever Foundation

## Scope

N4.2 adds an offline vector index and deterministic retrieval boundary for the N4.1 public legal article dataset. It does not connect legal retrieval to Agent Core, contract RAG, any Prompt or any API.

Implemented:

- Dedicated Chroma collection `legal_laws`.
- Separate default persistence path `./data/legal_chroma`.
- Idempotent `LegalArticle` indexing through Chroma `upsert`.
- Reuse of the existing injected LangChain `Embeddings` interface.
- Basic similarity retrieval with `category` and `status` filters.
- Registry-driven local index initialization script.
- In-memory, deterministic tests with fake embeddings.

Not implemented:

- Contract and law dual retrieval.
- Agent, Prompt or API integration.
- Legal Citation generation.
- Reranking or legal reasoning.
- External legal source synchronization.

## Isolation architecture

```text
Contract RAG                       Legal Knowledge RAG foundation
legal_documents                    legal_laws
configured contract Chroma path    ./data/legal_chroma
user/document metadata             public legal article metadata
```

`LegalVectorStore` fixes the collection name to `legal_laws`; callers cannot override it with `legal_documents`. Its default persistence directory is also separate from the contract Chroma directory.

Legal metadata contains only:

```text
article_id, law_name, article_number, category,
status, effective_date, source
```

It does not contain `user_id`, `document_id`, contract content, Prompt or model output.

## Index creation

From the AI Service directory:

```bash
source venv/bin/activate
python -m legal_knowledge.scripts.create_legal_index
```

The script reads the local Registry, loads and validates each dataset, reuses `app.rag.embeddings.get_embedding_model()`, and upserts by stable Article ID. Repeated runs update the same IDs instead of creating duplicates.

An isolated path can be provided without changing production embedding configuration:

```bash
LEGAL_VECTOR_DB_PATH=./data/legal_chroma \
python -m legal_knowledge.scripts.create_legal_index
```

## Trust boundary

The index currently contains only the N4.1 `sample_only` fixtures. A retrieved result is not automatically an authoritative legal citation. Full official-source verification, legal version tracking and Citation generation remain future work.
