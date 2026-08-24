# Phase N4.3 — Dual Retrieval Integration

## Scope

N4.3 connects the isolated Legal Knowledge Retriever to the existing Agent Core v2 contract-review runtime. It adds a bounded, fail-soft legal retrieval path while preserving the existing contract Retriever, public Agent API schemas and contract Evidence binding.

Implemented:

- Separate legal_evidence state alongside the existing contract evidence_pool.
- A LegalRetrievalNode that queries only the legal_laws collection through LegalRetriever.
- An internal Evidence merge adapter with explicit type=contract and type=legal contexts.
- A minimal Legal Evidence Context in the LegalReasoner structured-output prompt.
- Deterministic and semantic verification of model-selected legal Evidence IDs.
- Report-level legal citation metadata while preserving the existing contract Citation shape.
- Contract-only degradation when legal retrieval raises an error.

Not implemented:

- External or complete Chinese-law datasets.
- Legal reranking, version resolution or effective-date conflict handling.
- A new public API schema or frontend legal Citation UI.
- Legal Knowledge retrieval in the legacy Agent path.
- Automatic treatment of sample legal articles as authoritative legal advice.

## Runtime flow

    Planner
      -> Contract Evidence Collector (legal_documents, user + document scope)
      -> Legal Retrieval (legal_laws, category=contract, status=active)
      -> Evidence Merge
      -> LegalReasoner
      -> SemanticVerifier
      -> AgentReportAdapter

The contract and legal stores remain physically and logically separate. The legal node receives no user or contract document scope and cannot select the contract collection. Contract retrieval retains its existing user_id + document_id isolation.

## Evidence model

Internal contract evidence retains its trusted ContractEvidence metadata and an E# identifier. Legal retrieval results become immutable LegalEvidence values with an L# identifier.

The Reasoner may only:

- use E# identifiers for contract facts;
- use L# identifiers for legal propositions;
- mark a candidate as requiring legal evidence when it states a law, article or legal basis.

The Verifier rejects unknown legal IDs and does not finalize a legal proposition without supported legal evidence. Legal content remains internal; report-level legal citation sources contain article identity and provenance metadata, not the full article text.

## Failure behavior

Legal retrieval is fail-soft: an exception produces an empty legal evidence set and a count-only trace entry, then continues through the established contract-only path. It does not fall back to legal_documents, does not broaden contract scope, and does not change exception behavior in Planner, Reasoner or Verifier.

If a generated candidate makes a definite legal proposition without a verified L# reference, that candidate is marked as evidence-insufficient and is excluded from the final report. Ordinary contract-fact risks continue to use the existing contract Evidence rules.

## Security and compatibility

The integration does not change:

- public Agent request or response schemas;
- LegalRiskReport or ContractEvidence schemas;
- contract Retriever or contract vector collection behavior;
- Feature Flag defaults;
- frontend or backend behavior.

Trace and metrics contain counts, status and timing only. They do not record the user question, contract text, legal article content, Prompt, Evidence quote, model response or credentials.

## Known limitations

The bundled legal dataset is still sample_only and must not be treated as comprehensive or production-authoritative. Legal Citation is currently report-level metadata; dedicated UI display, official-source synchronization, article version conflict checks and legal retrieval quality evaluation remain future work.
