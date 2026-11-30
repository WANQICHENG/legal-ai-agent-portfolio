package com.legalaiagent.backend.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.AgentChatRequest;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentService;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.core.Authentication;
import org.springframework.web.client.RestClientException;

import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class AgentControllerTest {
    @Mock
    private CurrentUserService currentUserService;
    @Mock
    private DocumentService documentService;
    @Mock
    private AiServiceClient aiServiceClient;
    @Mock
    private Authentication authentication;

    private final ObjectMapper objectMapper = new ObjectMapper();
    private final Validator validator = Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void ownerRequestUsesTrustedDocumentScopeFixedSkillAndFixedTopK() throws Exception {
        DocumentEntity document = ownedDocument(7L, 42L, "vector-doc-7");
        when(currentUserService.requireUserId(authentication)).thenReturn(42L);
        when(documentService.findOwned(7L, 42L)).thenReturn(document);
        AiSkillChatResponse aiResponse = new AiSkillChatResponse(
                "commercial-legal.review",
                objectMapper.readTree("{\"summary\":\"ok\",\"risk_level\":\"unknown\",\"issues\":[],\"recommendations\":[],\"sources\":[]}"),
                List.of());
        when(aiServiceClient.post(
                eq("/agent/skill/chat"),
                eq(42L),
                any(),
                eq(AiSkillChatResponse.class)))
                .thenReturn(aiResponse);

        var response = controller().ask(
                7L,
                new AgentChatRequest("  请审查付款条款  "),
                authentication);

        assertEquals(aiResponse, response.data());
        ArgumentCaptor<Object> requestCaptor = ArgumentCaptor.forClass(Object.class);
        verify(aiServiceClient).post(
                eq("/agent/skill/chat"),
                eq(42L),
                requestCaptor.capture(),
                eq(AiSkillChatResponse.class));
        Map<?, ?> internal = (Map<?, ?>) requestCaptor.getValue();
        assertEquals("commercial-legal.review", internal.get("skill"));
        assertEquals("请审查付款条款", internal.get("question"));
        assertEquals(5, internal.get("top_k"));
        assertEquals(
                "vector-doc-7",
                ((Map<?, ?>) internal.get("context")).get("document_id"));
        assertFalse(internal.containsKey("user_id"));
    }

    @Test
    void browserPayloadHasNoFieldThatCanOverrideTrustedScope() {
        assertEquals(1, AgentChatRequest.class.getRecordComponents().length);
        assertEquals(
                "question",
                AgentChatRequest.class.getRecordComponents()[0].getName());
    }

    @Test
    void blankAndOversizedQuestionsAreRejectedWithoutSilentTruncation() {
        AgentChatRequest blank = new AgentChatRequest("   ");
        AgentChatRequest oversized = new AgentChatRequest("问".repeat(8001));

        Set<ConstraintViolation<AgentChatRequest>> blankViolations = validator.validate(blank);
        Set<ConstraintViolation<AgentChatRequest>> oversizedViolations = validator.validate(oversized);
        assertFalse(blankViolations.isEmpty());
        assertFalse(oversizedViolations.isEmpty());
        assertEquals(8001, oversized.question().length());
    }

    @Test
    void unauthorizedDocumentIsRejectedBeforeCallingAiService() {
        when(currentUserService.requireUserId(authentication)).thenReturn(42L);
        when(documentService.findOwned(99L, 42L)).thenReturn(null);

        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> controller().ask(
                        99L,
                        new AgentChatRequest("审查合同"),
                        authentication));

        assertEquals(404, exception.getCode());
        assertEquals("Document not found", exception.getMessage());
        verify(aiServiceClient, never()).post(any(), any(), any(), any());
    }

    @Test
    void aiFailureMapsToSafe502WithoutLeakingInternalDetails() {
        when(currentUserService.requireUserId(authentication)).thenReturn(42L);
        when(documentService.findOwned(7L, 42L))
                .thenReturn(ownedDocument(7L, 42L, "vector-doc-7"));
        when(aiServiceClient.post(
                eq("/agent/skill/chat"),
                eq(42L),
                any(),
                eq(AiSkillChatResponse.class)))
                .thenThrow(new RestClientException(
                        "DeepSeek raw output at http://internal:8000 token=secret"));

        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> controller().ask(
                        7L,
                        new AgentChatRequest("审查合同"),
                        authentication));

        assertEquals(502, exception.getCode());
        assertEquals("Agent service is temporarily unavailable", exception.getMessage());
        assertFalse(exception.getMessage().contains("DeepSeek"));
        assertFalse(exception.getMessage().contains("secret"));
    }

    @Test
    void emptyAiResponseMapsToSafe502() {
        when(currentUserService.requireUserId(authentication)).thenReturn(42L);
        when(documentService.findOwned(7L, 42L))
                .thenReturn(ownedDocument(7L, 42L, "vector-doc-7"));
        when(aiServiceClient.post(
                eq("/agent/skill/chat"),
                eq(42L),
                any(),
                eq(AiSkillChatResponse.class)))
                .thenReturn(null);

        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> controller().ask(
                        7L,
                        new AgentChatRequest("审查合同"),
                        authentication));

        assertEquals(502, exception.getCode());
        assertTrue(exception.getMessage().contains("invalid response"));
    }

    private AgentController controller() {
        return new AgentController(currentUserService, documentService, aiServiceClient);
    }

    private static DocumentEntity ownedDocument(
            Long id,
            Long userId,
            String vectorDocumentId) {
        DocumentEntity document = new DocumentEntity();
        document.setId(id);
        document.setUserId(userId);
        document.setDocumentId(vectorDocumentId);
        document.setFilename("contract.pdf");
        return document;
    }
}
