package com.legalaiagent.backend.dto;

import com.legalaiagent.backend.approval.ApprovalRequestedAction;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateApprovalRequest(
        @NotBlank @Size(max = 36) String turnId,
        @Size(max = 36) String findingId,
        @NotBlank @Size(max = 36) String agentRunId,
        @NotNull ApprovalRequestedAction requestedAction) {
}
