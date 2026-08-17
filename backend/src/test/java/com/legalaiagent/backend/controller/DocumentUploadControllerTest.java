package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.dto.DocumentUploadTaskResponse;
import com.legalaiagent.backend.entity.AnalysisTaskEntity;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentAnalysisProcessor;
import com.legalaiagent.backend.service.DocumentService;
import com.legalaiagent.backend.storage.DocumentStorage;
import com.legalaiagent.backend.storage.DocumentStorageException;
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
    private DocumentStorage documentStorage;
    @Mock
    private Authentication authentication;

    @Test
    void uploadStoresOriginalAndCreatesOwnedPendingReviewTask() {
        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.create(eq(100L), any(DocumentEntity.class)))
                .thenAnswer(invocation -> {
                    DocumentEntity document = invocation.getArgument(1);
                    document.setId(5L);
                    return document;
                });
        when(documentStorage.store(
                eq(100L), eq(5L), eq("contract.txt"), any(byte[].class)))
                .thenReturn("users/100/documents/5/original.txt");
        AnalysisTaskEntity task = new AnalysisTaskEntity();
        task.setId(9L);
        task.setStatus("PENDING");
        when(analysisTaskService.create(100L, 5L, "commercial-legal.review"))
                .thenReturn(task);
        MockMultipartFile file = new MockMultipartFile(
                "file", "contract.txt", "text/plain", "合同违约责任".getBytes());

        var response = controller().upload(
                file,
                "commercial-legal.review",
                authentication);

        DocumentUploadTaskResponse data = response.data();
        assertEquals(5L, data.documentId());
        assertEquals(9L, data.taskId());
        assertEquals("PENDING", data.status());
        assertNotNull(data.vectorDocumentId());
        ArgumentCaptor<DocumentEntity> document = ArgumentCaptor.forClass(DocumentEntity.class);
        verify(documentService).create(eq(100L), document.capture());
        assertEquals("contract.txt", document.getValue().getFilename());
        assertEquals("PENDING", document.getValue().getStatus());
        assertEquals(
                "users/100/documents/5/original.txt",
                document.getValue().getStorageKey());
        verify(documentService).updateStorageKey(
                5L,
                100L,
                "users/100/documents/5/original.txt");
        verify(processor).process(
                eq(9L), eq(100L), eq(5L), eq(data.vectorDocumentId()),
                eq("contract.txt"), any(byte[].class),
                eq("commercial-legal.review"));
    }

    @Test
    void storageFailureDeletesDocumentRowAndDoesNotCreateTask() {
        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.create(eq(100L), any(DocumentEntity.class)))
                .thenAnswer(invocation -> {
                    DocumentEntity document = invocation.getArgument(1);
                    document.setId(5L);
                    return document;
                });
        when(documentStorage.store(anyLong(), anyLong(), anyString(), any()))
                .thenThrow(new DocumentStorageException("disk unavailable"));
        MockMultipartFile file = new MockMultipartFile(
                "file", "contract.pdf", "application/pdf", new byte[]{1, 2, 3});

        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> controller().upload(
                        file,
                        "commercial-legal.review",
                        authentication));

        assertEquals(500, exception.getCode());
        assertEquals("Unable to store original document", exception.getMessage());
        verify(documentService).delete(5L, 100L);
        verifyNoInteractions(analysisTaskService, processor);
    }

    @Test
    void storageKeyDatabaseFailureDeletesFileAndDocumentRow() {
        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.create(eq(100L), any(DocumentEntity.class)))
                .thenAnswer(invocation -> {
                    DocumentEntity document = invocation.getArgument(1);
                    document.setId(5L);
                    return document;
                });
        String storageKey = "users/100/documents/5/original.pdf";
        when(documentStorage.store(anyLong(), anyLong(), anyString(), any()))
                .thenReturn(storageKey);
        doThrow(new IllegalStateException("database update failed"))
                .when(documentService)
                .updateStorageKey(5L, 100L, storageKey);
        MockMultipartFile file = new MockMultipartFile(
                "file", "contract.pdf", "application/pdf", new byte[]{1, 2, 3});

        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> controller().upload(
                        file,
                        "commercial-legal.review",
                        authentication));

        assertEquals(500, exception.getCode());
        verify(documentStorage).delete(storageKey);
        verify(documentService).delete(5L, 100L);
        verifyNoInteractions(analysisTaskService, processor);
    }

    private DocumentUploadController controller() {
        return new DocumentUploadController(
                currentUserService,
                documentService,
                analysisTaskService,
                processor,
                documentStorage);
    }
}
