package com.legalaiagent.backend.finding;

import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.List;

public record FindingMemoryItem(
        @JsonProperty("finding_id") String findingId,
        @JsonProperty("risk_category") String riskCategory,
        String severity,
        String status,
        @JsonProperty("evidence_references") List<String> evidenceReferences,
        @JsonProperty("legal_citation_references") List<String> legalCitationReferences) {

    public FindingMemoryItem {
        evidenceReferences = List.copyOf(evidenceReferences);
        legalCitationReferences = List.copyOf(legalCitationReferences);
    }
}
