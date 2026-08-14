package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.dto.DocumentUploadTaskResponse;
import com.legalaiagent.backend.entity.AnalysisTaskEntity;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentAnalysisProcessor;
import com.legalaiagent.backend.service.DocumentService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.core.Authentication;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DocumentUploadControllerTest {
    @Mock
    private CurrentUserService currentUserService;
    @Mock
    private DocumentService documentService;
    @Mock
    private AnalysisTaskService analysisTaskService;
    @Mock
    private DocumentAnalysisProcessor processor;
    @Mock
    private Authentication authentication;

    @Test
    void uploadCreatesOwnedDocumentAndPendingReviewTask() {
        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.create(eq(100L), any(DocumentEntity.class)))
                .thenAnswer(invocation -> {
                    DocumentEntity document = invocation.getArgument(1);
                    document.setId(5L);
                    return document;
                });
        AnalysisTaskEntity task = new AnalysisTaskEntity();
        task.setId(9L);
        task.setStatus("PENDING");
        when(analysisTaskService.create(100L, 5L, "commercial-legal.review"))
                .thenReturn(task);
        MockMultipartFile file = new MockMultipartFile(
                "file", "contract.txt", "text/plain", "合同违约责任".getBytes());

        var response = new DocumentUploadController(
                currentUserService, documentService, analysisTaskService, processor)
                .upload(file, "commercial-legal.review", authentication);

        DocumentUploadTaskResponse data = response.data();
        assertEquals(5L, data.documentId());
        assertEquals(9L, data.taskId());
        assertEquals("PENDING", data.status());
        assertNotNull(data.vectorDocumentId());
        ArgumentCaptor<DocumentEntity> document = ArgumentCaptor.forClass(DocumentEntity.class);
        verify(documentService).create(eq(100L), document.capture());
        assertEquals("contract.txt", document.getValue().getFilename());
        assertEquals("PENDING", document.getValue().getStatus());
        verify(processor).process(
                eq(9L), eq(100L), eq(5L), eq(data.vectorDocumentId()),
                eq("contract.txt"), any(byte[].class),
                eq("commercial-legal.review"));
    }
}
