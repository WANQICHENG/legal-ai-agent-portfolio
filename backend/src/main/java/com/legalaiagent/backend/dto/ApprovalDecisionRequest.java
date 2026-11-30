package com.legalaiagent.backend.dto;

import com.legalaiagent.backend.approval.ApprovalDecisionType;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record ApprovalDecisionRequest(
        @NotNull ApprovalDecisionType decision,
        @Size(max = 500) String comment) {
}
