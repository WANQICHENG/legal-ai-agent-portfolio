package com.legalaiagent.backend.approval;

public record CreateApprovalCommand(
        String conversationId,
        String turnId,
        String findingId,
        String agentRunId,
        ApprovalRequestedAction requestedAction) {
}
