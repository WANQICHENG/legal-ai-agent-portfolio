package com.legalaiagent.backend.dto;

import com.legalaiagent.backend.entity.ConversationTurnEntity;

import java.time.LocalDateTime;

public record ConversationTurnResponse(
        String turnId,
        String conversationId,
        int sequenceNumber,
        String role,
        String message,
        String agentRunId,
        String responseReference,
        String status,
        LocalDateTime createdAt) {

    public static ConversationTurnResponse from(ConversationTurnEntity turn) {
        return new ConversationTurnResponse(
                turn.getTurnId(),
                turn.getConversationId(),
                turn.getSequenceNumber(),
                turn.getRole(),
                turn.getMessage(),
                turn.getAgentRunId(),
                turn.getResponseReference(),
                turn.getStatus(),
                turn.getCreatedAt());
    }
}
