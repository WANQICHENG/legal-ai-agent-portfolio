package com.legalaiagent.backend.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.AiDocumentUploadResponse;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
import com.legalaiagent.backend.dto.ReviewConfigurationRequest;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DocumentAnalysisProcessorTest {
    @Mock
    private AiServiceClient aiServiceClient;
    @Mock
    private AnalysisTaskService analysisTaskService;
    @Mock
    private DocumentService documentService;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void successfulUploadAndReviewPersistLegalRiskReportAndDocumentScope() throws Exception {
        when(aiServiceClient.uploadDocument(100L, "vector-doc", "contract.txt", new byte[]{1, 2}))
                .thenReturn(new AiDocumentUploadResponse("vector-doc", "contract.txt", 3));
        AiSkillChatResponse response = new AiSkillChatResponse(
                "commercial-legal.review",
                objectMapper.readTree("{\"summary\":\"存在风险\",\"risk_level\":\"high\",\"issues\":[],\"recommendations\":[],\"sources\":[]}"),
                List.of());
        when(aiServiceClient.post(eq("/agent/skill/chat"), eq(100L), any(), eq(AiSkillChatResponse.class)))
                .thenReturn(response);

        new DocumentAnalysisProcessor(aiServiceClient, analysisTaskService, documentService, objectMapper)
                .process(9L, 100L, 5L, "vector-doc", "contract.txt",
                        new byte[]{1, 2}, "commercial-legal.review");

        InOrder taskOrder = inOrder(analysisTaskService);
        taskOrder.verify(analysisTaskService).markProcessing(9L, 100L);
        taskOrder.verify(analysisTaskService).markSuccess(
                9L, 100L,
                "{\"summary\":\"存在风险\",\"risk_level\":\"high\",\"issues\":[],\"recommendations\":[],\"sources\":[]}");
        verify(documentService).updateStatus(5L, 100L, "PROCESSING");
        verify(documentService).updateStatus(5L, 100L, "SUCCESS");

        ArgumentCaptor<Object> requestCaptor = ArgumentCaptor.forClass(Object.class);
        verify(aiServiceClient).post(
                eq("/agent/skill/chat"),
                eq(100L),
                requestCaptor.capture(),
                eq(AiSkillChatResponse.class));
        Map<?, ?> request = (Map<?, ?>) requestCaptor.getValue();
        Map<?, ?> context = (Map<?, ?>) request.get("context");
        assertEquals("vector-doc", context.get("document_id"));
    }

    @Test
    void professionalReviewRequestForwardsOnlyProductFieldsAndPersistsMetadata()
            throws Exception {
        when(aiServiceClient.uploadDocument(100L, "vector-doc", "contract.txt", new byte[]{1, 2}))
                .thenReturn(new AiDocumentUploadResponse("vector-doc", "contract.txt", 3));
        AiSkillChatResponse response = new AiSkillChatResponse(
                "commercial-legal.review",
                objectMapper.readTree("""
                        {"summary":"ok","risk_level":"unknown","issues":[],"recommendations":[],"sources":[]}
                        """),
                List.of());
        when(aiServiceClient.post(
                eq("/agent/skill/chat"), eq(100L), any(), eq(AiSkillChatResponse.class)))
                .thenReturn(response);
        ReviewConfigurationRequest review = new ReviewConfigurationRequest(
                "saas_contract_review", "party_a", List.of(), List.of());

        new DocumentAnalysisProcessor(
                aiServiceClient, analysisTaskService, documentService, objectMapper)
                .process(
                        9L, 100L, 5L, "vector-doc", "contract.txt",
                        new byte[]{1, 2}, "commercial-legal.review", review);

        ArgumentCaptor<Object> requestCaptor = ArgumentCaptor.forClass(Object.class);
        verify(aiServiceClient).post(
                eq("/agent/skill/chat"),
                eq(100L),
                requestCaptor.capture(),
                eq(AiSkillChatResponse.class));
        Map<?, ?> request = (Map<?, ?>) requestCaptor.getValue();
        assertEquals("saas_contract_review", request.get("skill_id"));
        assertEquals("party_a", request.get("review_mode"));
        assertEquals(List.of(), request.get("focus_dimensions"));
        assertEquals(List.of(), request.get("custom_topics"));
        assertEquals(
                "vector-doc",
                ((Map<?, ?>) request.get("context")).get("document_id"));
        org.junit.jupiter.api.Assertions.assertFalse(request.containsKey("user_id"));
        org.junit.jupiter.api.Assertions.assertFalse(request.containsKey("legal_scope"));
        org.junit.jupiter.api.Assertions.assertFalse(request.containsKey("risk_taxonomy"));

        ArgumentCaptor<String> resultCaptor = ArgumentCaptor.forClass(String.class);
        verify(analysisTaskService).markSuccess(
                eq(9L), eq(100L), resultCaptor.capture());
        String persisted = resultCaptor.getValue();
        org.junit.jupiter.api.Assertions.assertTrue(persisted.contains("analysis"));
        org.junit.jupiter.api.Assertions.assertTrue(
                persisted.contains("review_configuration"));
        org.junit.jupiter.api.Assertions.assertFalse(persisted.contains("custom_topics"));
    }

    @Test
    void aiFailureMarksTaskAndDocumentFailed() {
        when(aiServiceClient.uploadDocument(anyLong(), anyString(), anyString(), any()))
                .thenThrow(new IllegalStateException("AI unavailable"));

        new DocumentAnalysisProcessor(aiServiceClient, analysisTaskService, documentService, objectMapper)
                .process(9L, 100L, 5L, "vector-doc", "contract.txt",
                        new byte[]{1}, "commercial-legal.review");

        verify(analysisTaskService).markProcessing(9L, 100L);
        verify(analysisTaskService).markFailed(9L, 100L, "AI unavailable");
        verify(documentService).updateStatus(5L, 100L, "FAILED");
        verify(analysisTaskService, never()).markSuccess(anyLong(), anyLong(), anyString());
    }
}
