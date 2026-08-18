package com.legalaiagent.backend.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AgentChatRequest(
        @NotBlank(message = "question is required")
        @Size(max = 8000, message = "question must not exceed 8000 characters")
        String question) {

    public AgentChatRequest {
        if (question != null) {
            question = question.trim();
        }
    }
}
