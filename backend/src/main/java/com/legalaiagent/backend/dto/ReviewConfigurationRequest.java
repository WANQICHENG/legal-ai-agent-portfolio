package com.legalaiagent.backend.dto;

import java.util.List;

public record ReviewConfigurationRequest(
        String skillId,
        String reviewMode,
        List<String> focusDimensions,
        List<String> customTopics) {

    public ReviewConfigurationRequest {
        focusDimensions = focusDimensions == null ? List.of() : List.copyOf(focusDimensions);
        customTopics = customTopics == null ? List.of() : List.copyOf(customTopics);
    }

    public static ReviewConfigurationRequest generic() {
        return new ReviewConfigurationRequest(
                "generic", "comprehensive", List.of(), List.of());
    }
}
