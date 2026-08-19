package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.DocumentResponse;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentService;
import com.legalaiagent.backend.storage.DocumentStorage;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.core.Authentication;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DocumentControllerTaskMappingTest {
    @Mock
    private DocumentService documentService;

    @Mock
    private CurrentUserService currentUserService;

    @Mock
    private AnalysisTaskService analysisTaskService;

    @Mock
    private DocumentStorage documentStorage;
    @Mock
    private AiServiceClient aiServiceClient;


    @Mock
    private Authentication authentication;

    @InjectMocks
    private DocumentController documentController;

    @Test
    void listIncludesTaskIdAndKeepsNullWhenDocumentHasNoTask() {
        DocumentEntity withTask = document(1L, 10L);
        DocumentEntity withoutTask = document(2L, 10L);

        when(currentUserService.requireUserId(authentication)).thenReturn(10L);
        when(documentService.list(10L)).thenReturn(List.of(withTask, withoutTask));
        when(analysisTaskService.findLatestTaskIds(10L, List.of(1L, 2L)))
                .thenReturn(Map.of(1L, 101L));

        ApiResponse<List<DocumentResponse>> response = documentController.list(authentication);

        assertEquals(101L, response.data().get(0).taskId());
        assertNull(response.data().get(1).taskId());
    }

    private static DocumentEntity document(Long id, Long userId) {
        DocumentEntity document = new DocumentEntity();
        document.setId(id);
        document.setUserId(userId);
        document.setFilename("contract-" + id + ".txt");
        return document;
    }
}
