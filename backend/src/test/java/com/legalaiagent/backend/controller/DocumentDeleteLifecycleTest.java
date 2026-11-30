package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.GlobalExceptionHandler;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentService;
import com.legalaiagent.backend.storage.LocalDocumentStorage;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.security.core.Authentication;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.nio.file.Path;

import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class DocumentDeleteLifecycleTest {

    @TempDir
    Path tempDirectory;

    @Test
    void missingOriginalFileDoesNotFailOwnedDocumentDeletion() throws Exception {
        DocumentService documentService = mock(DocumentService.class);
        CurrentUserService currentUserService = mock(CurrentUserService.class);
        AnalysisTaskService analysisTaskService = mock(AnalysisTaskService.class);
        AiServiceClient aiServiceClient = mock(AiServiceClient.class);
        Authentication authentication = mock(Authentication.class);
        LocalDocumentStorage storage = new LocalDocumentStorage(tempDirectory.toString());
        DocumentEntity document = new DocumentEntity();
        document.setId(17L);
        document.setUserId(100L);
        document.setFilename("missing.pdf");
        document.setDocumentId("vector-17");
        document.setStorageKey("users/100/documents/17/original.pdf");

        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.findOwned(17L, 100L)).thenReturn(document);
        when(documentService.delete(17L, 100L)).thenReturn(true);
        MockMvc mockMvc = MockMvcBuilders.standaloneSetup(new DocumentController(
                        documentService,
                        currentUserService,
                        analysisTaskService,
                        aiServiceClient,
                        storage))
                .setControllerAdvice(new GlobalExceptionHandler())
                .build();

        mockMvc.perform(delete("/api/documents/17").principal(authentication))
                .andExpect(status().isOk());

        verify(documentService).delete(17L, 100L);
        verify(analysisTaskService).deleteForDocument(100L, 17L);
        verify(aiServiceClient).deleteDocument(100L, "vector-17");
    }
}
