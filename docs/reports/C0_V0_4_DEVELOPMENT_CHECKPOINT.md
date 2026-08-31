# C0 v0.4 Development Checkpoint

## Git Baseline

- Branch: `feat/agent-mvp-v1`
- Previous HEAD: `b5c3d9178a48a4ebfe3419f9fa033169bf8eb1bb`
- Previous remote branch HEAD: `7472bf2` (`v0.3-mvp-release`)
- Existing tags: `v0.1-demo`, `v0.2-evaluation`, `v0.3-mvp-release`
- No branch switch, tag creation, force push, or history rewrite was performed.

## Repository Recovery

State was recovered from Git history, `README.md`, `PROJECT_CONTEXT.md`, all
existing `docs/reports` reports, production source, tests, Evaluation datasets,
Legal Knowledge data, and Legal Skill definitions. Documentation claims were
cross-checked against implementation and regression results.

## Change Inventory

There are no deleted files. Shared integration files are listed under their
primary category and may support more than one foundation.

### A. G0 Runtime Diagnostics

- Modified: `app/agent_core/nodes/planner.py`.
- Added: `planner_diagnostics.py` and
  `test_planner_validation_diagnostics.py`.
- Scope: bounded Planner structured-output and runtime-policy diagnostics that
  record only safe categories/counts. Prompt, contract content, raw LLM output,
  and credentials are excluded.

### B. P1 Evaluation

- Modified: `evaluation/scripts/run_evaluation.py`.
- Added: legal evaluation models/runners/benchmarks, dashboard schema, six-case
  legal dataset and baselines, legal-retrieval and legal-agent datasets,
  Evaluation tests, and four latest deterministic report files.
- Scope: `legal`, `legal-retrieval`, `legal-agent`, and `skill` offline modes.

### C. P2 Legal Knowledge / RAG / Citation

- Modified: Agent legal Citation/retrieval schemas and builders; Legal
  Knowledge models, schema, loader, validator, indexer, vector store, retriever,
  dataset registry/README, and their existing tests.
- Added: verified datasets, source snapshots, catalog, manifests, parser,
  ingestion, staged index builder, provenance validation, intent mapper,
  legal ranker, retrieval models, and P2 tests.
- Scope: 3 versioned documents, 16 verified selected articles, staged indexing,
  provenance, upgraded legal retrieval, and versioned Citation metadata.

### D. P3 Legal Skill Workflow

- Modified: `app/agent_core/runner.py` and shared Agent schemas.
- Added: three scene Skill definitions, JSON Schema, loader, Registry, Resolver,
  immutable workflow/runtime contexts, runtime adapter, trace context, and P3
  definition/resolver/runtime/scenario tests.
- Scope: safe versioned runtime metadata only. No professional scene-specific
  review behavior is implemented.

### E. Documentation / Reports

- Added: historical G0, P1, P2, and P3 reports plus this C0 report.
- Modified: `README.md` and `PROJECT_CONTEXT.md` only to state the recovered
  checkpoint truthfully and list unfinished work.

### F. Generated Artifacts

- Preserved: deterministic Evaluation JSON reports and the Legal Knowledge
  SUCCESS manifest because they are explicit checkpoint evidence.
- Excluded: local Contract/Legal Chroma databases, Frontend `dist`, Backend
  `target`, virtual environment content, Python bytecode, and pytest caches.
- Removed: only generated `__pycache__`, `*.pyc`, and `.pytest_cache` content
  outside the virtual environment.

### G. Unexpected / Unknown

- Added: none.
- Modified: none.
- Deleted: none.
- Unknown files: 0.

## Agent Core Audit

The actual graph is:

`Planner -> Skill Selection -> Contract Evidence -> Legal Retrieval -> Evidence Merge -> Skill Execution -> Legal Reasoner -> Verifier`

The Verifier may route back to Contract Evidence for one bounded retry when
trusted runtime budgets and retry queries allow it.

- Graph unexpected structural change: NO.
- Planner Prompt changed: NO.
- Reasoner Prompt changed: NO.
- Verifier weakened: NO.
- Retry behavior changed unexpectedly: NO.
- `AGENT_CORE_V2_ENABLED` default changed: NO; it remains `False`.
- Silent v2-to-Legacy fallback added: NO.
- Allowed changes: Planner diagnostics and optional
  `AgentExecutionContext`/safe Skill trace metadata.

## Contract RAG Audit

`app/rag/vector_store.py` still fixes the contract collection name to
`legal_documents`. Contract retrieval still requires `user_id` and supports the
required `document_id` scope; Citation metadata continues to originate from
retrieved PDF chunks. The Legal store accepts only `legal_laws` or
`legal_laws_staging`. Neither implementation queries or falls back to the
other domain's collection.

The read-only local SQLite audit found `legal_documents` only in the Contract
Chroma database, with 53 records, dimension 384, and keys including
`user_id`, `document_id`, `filename`, `page`, `chunk_index`, and `chunk_count`.
No Legal Knowledge metadata keys or collections were present there.

## Legal Knowledge Audit

The recovered implementation includes versioned `LegalDocument` and
`LegalArticle` models, schema and validation, Loader/Parser, ingestion,
staged index build/publish, isolated vector store, Retriever upgrade,
intent mapping/ranking, provenance verification, verified datasets,
snapshots, catalog, registry, and manifests.

The verified dataset contains exactly 3 documents and 16 selected articles:

- Civil Code contract provisions: 10 articles.
- Personal Information Protection Law: 3 articles.
- Data Security Law: 3 articles.

All three documents are version `1.0`, status `EFFECTIVE`, and bind an issuing
authority, promulgation/effective dates, official `cac.gov.cn` source URL,
local source snapshot, and SHA-256 document hash. Every article binds its
document ID, version, active status, source URL, and SHA-256 content hash.
Offline parser/validator and regression tests passed without changing data.

## Legal Vector Index Audit

The local index was inspected read-only with SQLite URI `mode=ro`.

- `legal_laws`: 16 records, dimension 384.
- `legal_laws_staging`: 16 records, dimension 384.
- Metadata keys: `article_id`, `article_number`, `category`, `content_hash`,
  `document_hash`, `document_id`, `document_number`, `effective_date`,
  `law_name`, `source`, `source_url`, `status`, and `version`.
- Latest manifest: SUCCESS; dataset `1.0`; 3 documents; 16 sources/vectors;
  embedding model `all-MiniLM-L6-v2`.
- `legal_documents` was not present in the Legal Chroma database.

## Provenance Audit

The implementation validates the chain:

`Source Snapshot -> LegalDocument -> LegalArticle -> Vector Metadata -> LegalRetriever Result -> LegalEvidence L# -> LegalCitation LC#`

Bindings cover `document_id`, `article_id`, `version`, article `content_hash`,
`document_hash`, and `source_url`. Citation construction copies retriever-owned
metadata and validation fails closed on mismatches. Legal full text is not
placed into report Citation metadata.

## Skill Workflow Audit

The recovered scene Skill path is:

`SkillDefinition -> SkillRegistry -> SkillResolver -> SkillWorkflowContext -> SkillRuntimeAdapter -> AgentExecutionContext -> AgentCoreRunner`

Active definitions:

- `saas_contract_review:v1.0` — ACTIVE.
- `nda_review:v1.0` — ACTIVE.
- `service_agreement_review:v1.0` — ACTIVE.

P3.6 proves baseline and metadata-injected Agent results are identical for all
three deterministic scenarios.

Professional scene-specific review behavior: NOT IMPLEMENTED YET.

## Evaluation Audit

Available CLI modes are `score`, `benchmark`, `skill`, `legal`,
`legal-retrieval`, and `legal-agent`.

- `legal`: 6 sample-only cases; risk precision/recall/F1, severity,
  Citation, Evidence coverage, unsupported claims, and consistency.
- `legal-retrieval`: 10 cases; article recall, law/version/source accuracy,
  and wrong-law rate.
- `legal-agent`: 4 sample-only cases; retrieval, authority, Citation
  provenance, grounding, unsupported claims, severity, and consistency.
- `skill`: 3 sample-only cases for deterministic payment/renewal/breach Skill
  selection, risk detection, and Evidence binding.

The bundled adapters replay deterministic synthetic observations. This
validates the deterministic evaluation pipeline, not production model
accuracy. No score, Gold Case, ranking rule, or dataset was modified to improve
the checkpoint result.

## G0 Historical Status

`G0_RUNTIME_EXECUTION.md` remains authoritative: `G0 STATUS: BLOCKED`.
Three controlled live Agent calls failed Planner structured-output validation;
trace/metric persistence and browser Citation interaction also remained
incomplete. The safe diagnostic addition does not rewrite that history.

Known runtime limitation remains recorded.

## Security Audit

- Changed/untracked source, datasets, reports, docs, and logs were scanned by
  filename-only secret matching for API keys, JWT/access/service tokens,
  Authorization headers, cookies, and passwords.
- Planner diagnostic and Skill runtime metadata paths were inspected for raw
  Prompt, contract, LLM output, and credential leakage.
- No `.env`, migration, SQL, local database, key, token, or credential file is
  part of the diff.

Secret Audit: CLEAN.

## AI Service Regression

- Initial exact `venv/bin/pytest -q` invocation did not collect tests because
  the host removed pytest's global-capture temporary file.
- Full rerun with capture disabled: `venv/bin/pytest -q -s`.
- Result: 462 passed, 23 subtests passed; 0 failures; 0 errors.

## Evaluation Regression

- `legal`: PASS, 6 cases. All positive deterministic metrics 1.0;
  unsupported claim rate 0.0.
- `legal-retrieval`: PASS, 10 cases. Article recall/law/version/source metrics
  1.0; wrong-law rate 0.2.
- `legal-agent`: PASS, 4 cases. Positive deterministic metrics 1.0;
  wrong-authority and unsupported-claim rates 0.0.
- `skill`: PASS, 3 cases. Selection/risk/Evidence metrics 1.0.

These are offline deterministic benchmark results, not real DeepSeek/runtime
benchmarks.

## Backend Regression

`mvn test`: PASS. 53 tests; 0 failures; 0 errors; 0 skipped.

## Frontend Regression

- `npm run type-check`: PASS.
- `npm run build`: PASS; 1,696 modules transformed.
- Existing Rollup annotation and Vite large-chunk warnings are non-failing.

## Known Limitations

- G0 Planner structured-output runtime limitation remains historically BLOCKED.
- The verified legal dataset is small and is not automatically updated.
- Scene Skills currently affect runtime metadata only, not professional
  scene-specific review behavior.
- Review Mode, multi-turn, minimum HITL, Evaluation Dashboard, and real task
  progress enhancement are not implemented.
- Evaluation baselines are deterministic fixtures, not live-provider quality
  measurements.

## Final Commit Scope

The checkpoint commit contains only recovered G0 diagnostics, P1 Evaluation,
P2 Legal Knowledge/RAG/Citation, P3 Skill workflow metadata, their tests and
reports, and minimal checkpoint documentation. It contains no P3.7 behavior,
Prompt change, Retriever ranking change, Graph change, Verifier-policy change,
feature-default change, migration, authentication feature, Review Mode,
multi-turn, HITL, or UI feature.

## Final Decision

All C0 architecture, regression, security, and repository gates passed.

**C0 STATUS: COMPLETE**
