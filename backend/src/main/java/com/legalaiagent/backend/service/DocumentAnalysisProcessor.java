package com.legalaiagent.backend.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.AiDocumentUploadResponse;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.util.Map;

@Service
@RequiredArgsConstructor
public class DocumentAnalysisProcessor {
    private final AiServiceClient aiServiceClient;
    private final AnalysisTaskService analysisTaskService;
    private final DocumentService documentService;
    private final ObjectMapper objectMapper;

    @Async
    public void process(Long taskId, Long userId, Long databaseDocumentId,
                        String vectorDocumentId, String filename, byte[] content,
                        String skillName) {
        analysisTaskService.markProcessing(taskId, userId);
        documentService.updateStatus(databaseDocumentId, userId, "PROCESSING");
        try {
            AiDocumentUploadResponse upload = aiServiceClient.uploadDocument(
                    userId, vectorDocumentId, filename, content);
            if (upload == null || !vectorDocumentId.equals(upload.documentId())) {
                throw new IllegalStateException("AI Service returned an unexpected document id");
            }

            AiSkillChatResponse response = aiServiceClient.post(
                    "/agent/skill/chat",
                    userId,
                    Map.of(
                            "skill", skillName,
                            "question", "请审查刚上传的合同并生成结构化法律风险报告",
                            "top_k", 20,
                            "context", Map.of("document_id", vectorDocumentId)),
                    AiSkillChatResponse.class);
            if (response == null || response.analysis() == null) {
                throw new IllegalStateException("AI Service returned an empty analysis result");
            }
            analysisTaskService.markSuccess(
                    taskId, userId, serializeAnalysis(response));
            documentService.updateStatus(databaseDocumentId, userId, "SUCCESS");
        } catch (Exception exception) {
            String message = exception.getMessage() == null
                    ? "Document analysis failed"
                    : exception.getMessage();
            analysisTaskService.markFailed(taskId, userId, message);
            documentService.updateStatus(databaseDocumentId, userId, "FAILED");
        }
    }

    private String serializeAnalysis(AiSkillChatResponse response)
            throws JsonProcessingException {
        return objectMapper.writeValueAsString(response.analysis());
    }
}
