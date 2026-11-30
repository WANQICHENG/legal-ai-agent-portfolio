# Phase N4.4 — Legal Citation Generation and Evidence Binding

## Scope

N4.4 adds deterministic legal Citation generation and per-risk Evidence binding to the N4.3 dual-retrieval runtime. It does not change public Agent request/response models, LegalRiskReport, ContractEvidence, contract retrieval or collection behavior.

Implemented:

- Internal LegalCitation model with stable citation and legal Evidence IDs.
- Citation Builder that copies identity, status and provenance only from LegalEvidenceEntry.
- Fail-closed Citation Validator that compares every Citation field with retriever-owned evidence.
- Per-risk RiskEvidenceBinding with separate contract E IDs and legal L IDs.
- Verifier finalization that creates Citation and binding only after deterministic and semantic support checks.
- Report Adapter revalidation and safe report-level legal source serialization.
- Deterministic tests for builder, validator, binding, Verifier and legacy contract source compatibility.

## Trust flow

    LegalRetriever
      -> LegalEvidenceEntry (L#)
      -> LegalReasoner selects L# only
      -> SemanticVerifier confirms supported L#
      -> Citation Builder copies trusted metadata
      -> Citation Validator checks exact evidence match
      -> RiskEvidenceBinding associates E# and L#
      -> AgentReportAdapter revalidates and serializes source metadata

The LLM cannot provide citation_id, article_id, law_name, article_number, status, effective_date or source. Unknown IDs and mismatched article metadata fail closed.

## Internal models

LegalCitation contains:

- type
- citation_id
- evidence_id
- article_id
- law_name
- article_number
- status
- effective_date
- source

RiskEvidenceBinding contains:

- contract_citations: E identifiers
- legal_citations: L identifiers

Every finalized risk retains at least one validated contract Evidence item. A risk that makes an explicit legal proposition must also have a supported Legal Citation.

## Public report compatibility

LegalRiskReport and LegalRiskIssue remain unchanged. Contract sources retain all established fields and add the type=contract discriminator. Validated legal citations are added to the flexible report-level sources list as type=legal metadata.

Legal article content is not serialized into sources. The browser-facing risk issue still contains only the established ContractEvidence array.

## Security

Citation generation and validation do not log or persist contract text, legal article content, Prompt, user question, model output, credentials or tokens. Trace and metrics behavior is unchanged.

## Known limitations

The current legal corpus remains sample_only. Citation validity means exact binding to the retrieved local legal record; it does not establish that the local record is complete, currently effective or authoritative. Official-source synchronization, temporal conflict resolution, frontend legal Citation rendering and legal Citation evaluation metrics remain future work.
