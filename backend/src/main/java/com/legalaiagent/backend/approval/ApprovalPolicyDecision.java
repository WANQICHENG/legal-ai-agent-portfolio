package com.legalaiagent.backend.approval;

public record ApprovalPolicyDecision(
        ApprovalType approvalType,
        ApprovalRequestedAction requestedAction) {
}
