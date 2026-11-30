package com.legalaiagent.backend.approval;

import com.fasterxml.jackson.annotation.JsonProperty;

public record ApprovalRuntimeContext(
        String status,
        @JsonProperty("approval_id") String approvalId,
        @JsonProperty("requested_action") String requestedAction) {

    public static ApprovalRuntimeContext none() {
        return new ApprovalRuntimeContext("NONE", null, null);
    }

    public static ApprovalRuntimeContext approved(
            String approvalId,
            String requestedAction) {
        return new ApprovalRuntimeContext(
                ApprovalStatus.APPROVED.name(),
                approvalId,
                requestedAction);
    }
}
