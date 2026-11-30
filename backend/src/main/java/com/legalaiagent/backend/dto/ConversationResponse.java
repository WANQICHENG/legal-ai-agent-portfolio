package com.legalaiagent.backend.dto;

import com.legalaiagent.backend.entity.ConversationEntity;

import java.time.LocalDateTime;
import java.util.List;

public record ConversationResponse(
        String conversationId,
        Long documentId,
        Long taskId,
        String skillId,
        String skillVersion,
        String reviewMode,
        List<String> focusDimensions,
        int customTopicCount,
        String status,
        LocalDateTime createdAt,
        LocalDateTime updatedAt) {
}
