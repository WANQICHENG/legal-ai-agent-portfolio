package com.legalaiagent.backend.dto;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import java.util.List;

public record CreateConversationRequest(
        Long documentId,
        Long taskId,
        @NotBlank @Size(max = 100) String skillId,
        @NotBlank @Size(max = 32) String skillVersion,
        @NotBlank @Size(max = 64) String reviewMode,
        @Size(max = 20) List<@NotBlank @Size(max = 100) String> focusDimensions,
        @Size(max = 8) List<@NotBlank @Size(max = 500) String> customTopics) {

    public CreateConversationRequest {
        skillId = normalize(skillId);
        skillVersion = normalize(skillVersion);
        reviewMode = normalize(reviewMode);
        focusDimensions = focusDimensions == null ? List.of() : List.copyOf(focusDimensions);
        customTopics = customTopics == null ? List.of() : List.copyOf(customTopics);
    }

    private static String normalize(String value) {
        return value == null ? null : value.trim();
    }
}
