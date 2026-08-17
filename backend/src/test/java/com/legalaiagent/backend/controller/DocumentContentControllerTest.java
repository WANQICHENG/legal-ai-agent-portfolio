package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.GlobalExceptionHandler;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentService;
import com.legalaiagent.backend.storage.LocalDocumentStorage;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.api.io.TempDir;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.startsWith;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@ExtendWith(MockitoExtension.class)
class DocumentContentControllerTest {

    private static final byte[] PDF_BYTES = "%PDF-1.7\nreal-contract-bytes".getBytes();

    @TempDir
    Path tempDirectory;

    @Mock
    private DocumentService documentService;
    @Mock
    private CurrentUserService currentUserService;
    @Mock
    private AnalysisTaskService analysisTaskService;
    @Mock
    private Authentication authentication;

    private LocalDocumentStorage documentStorage;
    private MockMvc mockMvc;

    @BeforeEach
    void setUp() {
        documentStorage = new LocalDocumentStorage(tempDirectory.toString());
        DocumentController controller = new DocumentController(
                documentService,
                currentUserService,
                analysisTaskService,
                documentStorage);
        mockMvc = MockMvcBuilders.standaloneSetup(controller)
                .setControllerAdvice(new GlobalExceptionHandler())
                .build();
    }

    @Test
    void ownerCanReadExactPdfBytesInline() throws Exception {
        String storageKey = documentStorage.store(
                100L,
                17L,
                "citation_v1_gold_contract.pdf",
                PDF_BYTES);
        DocumentEntity document = document(17L, 100L, storageKey);
        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.findOwned(17L, 100L)).thenReturn(document);

        mockMvc.perform(get("/api/documents/17/content").principal(authentication))
                .andExpect(status().isOk())
                .andExpect(content().contentType(MediaType.APPLICATION_PDF))
                .andExpect(header().string(HttpHeaders.CONTENT_DISPOSITION, startsWith("inline")))
                .andExpect(header().string(
                        HttpHeaders.CONTENT_DISPOSITION,
                        containsString("citation_v1_gold_contract.pdf")))
                .andExpect(content().bytes(PDF_BYTES));

        verify(documentService).findOwned(17L, 100L);
    }

    @Test
    void anotherUserCannotDiscoverOrReadDocument() throws Exception {
        when(currentUserService.requireUserId(authentication)).thenReturn(200L);
        when(documentService.findOwned(17L, 200L)).thenReturn(null);

        mockMvc.perform(get("/api/documents/17/content").principal(authentication))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("Document not found"));

        verify(documentService).findOwned(17L, 200L);
        verifyNoMoreInteractions(documentService);
    }

    @Test
    void nonexistentDocumentReturnsNotFound() throws Exception {
        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.findOwned(999L, 100L)).thenReturn(null);

        mockMvc.perform(get("/api/documents/999/content").principal(authentication))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("Document not found"));
    }

    @Test
    void legacyDocumentWithoutStorageKeyFailsSafely() throws Exception {
        DocumentEntity document = document(17L, 100L, null);
        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.findOwned(17L, 100L)).thenReturn(document);

        mockMvc.perform(get("/api/documents/17/content").principal(authentication))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("Original document unavailable"));
    }

    @Test
    void missingStorageFileFailsSafely() throws Exception {
        DocumentEntity document = document(
                17L,
                100L,
                "users/100/documents/17/original.pdf");
        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.findOwned(17L, 100L)).thenReturn(document);

        mockMvc.perform(get("/api/documents/17/content").principal(authentication))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("Original document unavailable"));
    }

    @Test
    void deleteRemovesOwnedDocumentAndOriginalFile() throws Exception {
        String storageKey = documentStorage.store(
                100L,
                17L,
                "contract.pdf",
                PDF_BYTES);
        DocumentEntity document = document(17L, 100L, storageKey);
        when(currentUserService.requireUserId(authentication)).thenReturn(100L);
        when(documentService.findOwned(17L, 100L)).thenReturn(document);
        when(documentService.delete(17L, 100L)).thenReturn(true);

        mockMvc.perform(delete("/api/documents/17").principal(authentication))
                .andExpect(status().isOk());

        verify(documentService).delete(17L, 100L);
        assert !Files.exists(tempDirectory.resolve(storageKey));
    }

    private static DocumentEntity document(Long id, Long userId, String storageKey) {
        DocumentEntity document = new DocumentEntity();
        document.setId(id);
        document.setUserId(userId);
        document.setFilename("citation_v1_gold_contract.pdf");
        document.setStorageKey(storageKey);
        return document;
    }
}
