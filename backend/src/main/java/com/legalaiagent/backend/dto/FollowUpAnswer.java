package com.legalaiagent.backend.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.JsonNode;
import java.util.List;

/** Only final public answer fields are persisted, never a provider envelope. */
public record FollowUpAnswer(
        @JsonProperty("response_type") String responseType,
        String answer,
        @JsonProperty("related_finding_id") String relatedFindingId,
        JsonNode discussion,
        @JsonProperty("contract_references") List<ContractReference> contractReferences,
        @JsonProperty("legal_citations") List<LegalCitation> legalCitations,
        String status) {
    public record ContractReference(
            @JsonProperty("document_id") String documentId, String filename, Integer page,
            @JsonProperty("chunk_index") Integer chunkIndex, String quote, String clause,
            @JsonProperty("evidence_id") String evidenceId,
            @JsonProperty("verification_status") String verificationStatus) { }
    public record LegalCitation(
            @JsonProperty("citation_id") String citationId,
            @JsonProperty("evidence_id") String evidenceId,
            @JsonProperty("article_id") String articleId,
            @JsonProperty("law_name") String lawName,
            @JsonProperty("article_number") String articleNumber,
            String status, @JsonProperty("effective_date") String effectiveDate,
            String source, String version,
            @JsonProperty("source_url") String sourceUrl,
            @JsonProperty("content_hash") String contentHash) { }
}
