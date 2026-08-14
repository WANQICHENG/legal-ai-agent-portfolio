package com.legalaiagent.backend.dto;

public record DocumentUploadTaskResponse(Long documentId, String vectorDocumentId, Long taskId, String status) {
}
