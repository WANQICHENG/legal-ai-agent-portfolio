package com.legalaiagent.backend.service;

import com.legalaiagent.backend.conversation.ConversationContext;
import com.legalaiagent.backend.dto.CreateConversationRequest;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.entity.ConversationTurnRole;
import com.legalaiagent.backend.entity.ConversationTurnStatus;

import java.util.List;

public interface ConversationService {
    ConversationEntity create(Long userId, CreateConversationRequest request);

    ConversationEntity get(String conversationId, Long userId);

    ConversationTurnEntity appendTurn(
            String conversationId,
            Long userId,
            ConversationTurnRole role,
            String message,
            String agentRunId,
            String responseReference,
            ConversationTurnStatus status);

    List<ConversationTurnEntity> listTurns(String conversationId, Long userId);

    ConversationContext restoreContext(String conversationId, Long userId);

    void updateTurnStatus(String turnId, String agentRunId, ConversationTurnStatus status);

    ConversationEntity close(String conversationId, Long userId);
}
