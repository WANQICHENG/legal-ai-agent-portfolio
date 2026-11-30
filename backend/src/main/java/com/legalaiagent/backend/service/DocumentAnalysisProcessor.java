package com.legalaiagent.backend.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.AiDocumentUploadResponse;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
import com.legalaiagent.backend.dto.ReviewConfigurationRequest;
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

    public void process(Long taskId, Long userId, Long databaseDocumentId,
                        String vectorDocumentId, String filename, byte[] content,
                        String skillName) {
        process(
                taskId,
                userId,
                databaseDocumentId,
                vectorDocumentId,
                filename,
                content,
                skillName,
                null);
    }

    @Async
    public void process(Long taskId, Long userId, Long databaseDocumentId,
                        String vectorDocumentId, String filename, byte[] content,
                        String skillName,
                        ReviewConfigurationRequest reviewConfiguration) {
        ReviewConfigurationRequest effectiveReview =
                reviewConfiguration == null
                        ? ReviewConfigurationRequest.generic()
                        : reviewConfiguration;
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
                            "context", Map.of("document_id", vectorDocumentId),
                            "skill_id", effectiveReview.skillId(),
                            "review_mode", effectiveReview.reviewMode(),
                            "focus_dimensions", effectiveReview.focusDimensions(),
                            "custom_topics", effectiveReview.customTopics()),
                    AiSkillChatResponse.class);
            if (response == null || response.analysis() == null) {
                throw new IllegalStateException("AI Service returned an empty analysis result");
            }
            analysisTaskService.markSuccess(
                    taskId, userId, serializeAnalysis(response, reviewConfiguration));
            documentService.updateStatus(databaseDocumentId, userId, "SUCCESS");
        } catch (Exception exception) {
            String message = exception.getMessage() == null
                    ? "Document analysis failed"
                    : exception.getMessage();
            analysisTaskService.markFailed(taskId, userId, message);
            documentService.updateStatus(databaseDocumentId, userId, "FAILED");
        }
    }

    private String serializeAnalysis(
            AiSkillChatResponse response,
            ReviewConfigurationRequest reviewConfiguration)
            throws JsonProcessingException {
        if (reviewConfiguration == null) {
            return objectMapper.writeValueAsString(response.analysis());
        }
        Map<String, Object> metadata = Map.of(
                "skill_id", reviewConfiguration.skillId(),
                "review_mode", reviewConfiguration.reviewMode(),
                "focus_dimensions", reviewConfiguration.focusDimensions(),
                "custom_topic_count", reviewConfiguration.customTopics().size());
        return objectMapper.writeValueAsString(Map.of(
                "analysis", response.analysis(),
                "sources", response.sources(),
                "review_configuration", metadata));
    }
}
