package com.legalaiagent.backend.dto;

import com.fasterxml.jackson.annotation.JsonProperty;

public record AiDocumentUploadResponse(
        @JsonProperty("document_id") String documentId,
        String filename,
        int chunks) {
}
