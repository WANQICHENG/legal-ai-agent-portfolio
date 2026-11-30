package com.legalaiagent.backend.finding;

import com.fasterxml.jackson.annotation.JsonProperty;

import java.util.List;

public record FindingMemoryContext(
        @JsonProperty("verified_findings") List<FindingMemoryItem> verifiedFindings) {
    public static final FindingMemoryContext EMPTY = new FindingMemoryContext(List.of());

    public FindingMemoryContext {
        verifiedFindings = List.copyOf(verifiedFindings);
    }
}
