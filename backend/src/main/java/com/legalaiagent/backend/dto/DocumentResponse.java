package com.legalaiagent.backend.dto;

import com.legalaiagent.backend.entity.DocumentEntity;

import java.time.LocalDateTime;

public record DocumentResponse(
        Long id,
        Long userId,
        String filename,
        String documentId,
        String status,
        LocalDateTime createdAt,
        Long taskId) {
    public static DocumentResponse from(DocumentEntity entity) {
        return from(entity, null);
    }

    public static DocumentResponse from(DocumentEntity entity, Long taskId) {
        return new DocumentResponse(
                entity.getId(),
                entity.getUserId(),
                entity.getFilename(),
                entity.getDocumentId(),
                entity.getStatus(),
                entity.getCreatedAt(),
                taskId);
    }
}
