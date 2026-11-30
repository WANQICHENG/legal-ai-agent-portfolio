package com.legalaiagent.backend.finding;

import java.util.List;

public record VerifiedFindingResult(List<VerifiedFindingItem> findings) {
    public VerifiedFindingResult {
        findings = List.copyOf(findings);
    }
}
