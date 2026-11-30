package com.legalaiagent.backend.dto;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record FollowUpMessageRequest(
        @NotBlank @Size(max = 8000) String message,
        @Min(0) @Max(9999) Integer findingIndex) {
    public FollowUpMessageRequest { if (message != null) message = message.trim(); }
}
