package com.legalaiagent.backend.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.AiDocumentUploadResponse;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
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
