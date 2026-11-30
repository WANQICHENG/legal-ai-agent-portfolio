package com.legalaiagent.backend.dto;

import com.legalaiagent.backend.entity.ApprovalRequestEntity;

import java.time.LocalDateTime;

public record ApprovalResponse(
        String approvalId,
        String conversationId,
        String turnId,
        String findingId,
        String agentRunId,
        String approvalType,
        String requestedAction,
        String status,
        String requestedBy,
        LocalDateTime createdAt,
        LocalDateTime expiresAt,
        LocalDateTime decidedAt) {

    public static ApprovalResponse from(ApprovalRequestEntity request) {
        return new ApprovalResponse(
                request.getApprovalId(),
                request.getConversationId(),
                request.getTurnId(),
                request.getFindingId(),
                request.getAgentRunId(),
                request.getApprovalType(),
                request.getRequestedAction(),
                request.getStatus(),
                request.getRequestedBy(),
                request.getCreatedAt(),
                request.getExpiresAt(),
                request.getDecidedAt());
    }
}
