package com.legalaiagent.backend.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ConversationMessageRequest(
        @NotBlank(message = "message is required")
        @Size(max = 8000, message = "message must not exceed 8000 characters")
        String message) {

    public ConversationMessageRequest {
        if (message != null) {
            message = message.trim();
        }
    }
}
