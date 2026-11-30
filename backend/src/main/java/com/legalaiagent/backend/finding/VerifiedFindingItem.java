package com.legalaiagent.backend.finding;

import java.util.List;

public record VerifiedFindingItem(
        String riskCategory,
        String severity,
        String title,
        List<String> evidenceReferences,
        List<String> legalCitationReferences) {

    public VerifiedFindingItem {
        evidenceReferences = List.copyOf(evidenceReferences);
        legalCitationReferences = List.copyOf(legalCitationReferences);
    }
}
