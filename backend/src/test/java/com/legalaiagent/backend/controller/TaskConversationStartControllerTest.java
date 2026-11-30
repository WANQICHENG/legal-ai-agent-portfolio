package com.legalaiagent.backend.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.CreateConversationRequest;
import com.legalaiagent.backend.entity.AnalysisTaskEntity;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.core.Authentication;
import org.springframework.web.client.RestClientException;

import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class TaskConversationStartControllerTest {
    @Mock CurrentUserService users;
    @Mock AnalysisTaskService tasks;
    @Mock ConversationService conversations;
    @Mock AiServiceClient ai;
    @Mock Authentication auth;
    ObjectMapper mapper = new ObjectMapper();
    TaskConversationStartController controller;
    AnalysisTaskEntity task;
    @BeforeEach void setup() {
        controller = new TaskConversationStartController(users, tasks, conversations, ai, mapper);
        task = new AnalysisTaskEntity(); task.setId(7L); task.setDocumentId(3L); task.setStatus("SUCCESS");
        task.setResult("{\"review_configuration\":{\"skill_id\":\"saas_contract_review\",\"review_mode\":\"clause_focused\",\"focus_dimensions\":[\"payment\"],\"custom_topic_count\":0}}");
        when(users.requireUserId(auth)).thenReturn(42L);
    }
    void owned() { when(tasks.get(7L, 42L)).thenReturn(task); }
    @Test void usesOwnedTaskAndAuthoritativeVersionThenExistingCreateService() throws Exception {
        owned();
        when(ai.get("/agent/conversation/configuration", 42L, JsonNode.class)).thenReturn(mapper.readTree("{\"skill_version\":\"v-test\",\"skills\":[\"saas_contract_review\"],\"review_modes\":[\"clause_focused\"]}"));
        var request = new CreateConversationRequest(3L, 7L, "saas_contract_review", "v-test", "clause_focused", List.of("payment"), List.of());
        var created = new ConversationEntity(); created.setConversationId("new-conversation");
        when(conversations.create(42L, request)).thenReturn(created);
        assertEquals("new-conversation", controller.create(7L, auth).data().conversationId());
        verify(conversations).create(42L, request);
        verifyNoMoreInteractions(conversations);
    }
    @Test void rejectsUnownedTaskBeforeMetadataOrCreate() {
        when(tasks.get(7L, 42L)).thenThrow(new BusinessException(404, "Not found"));
        assertEquals(404, assertThrows(BusinessException.class, () -> controller.create(7L, auth)).getCode());
        verifyNoInteractions(ai, conversations);
    }
    @Test void rejectsIncompleteTask() {
        owned(); task.setStatus("PROCESSING");
        assertThrows(BusinessException.class, () -> controller.create(7L, auth));
        verifyNoInteractions(ai, conversations);
    }
    @Test void doesNotGuessMissingGenericOrCustomConfiguration() {
        owned();
        for (String value : List.of("{}", "bad-json", task.getResult().replace("saas_contract_review", "generic"), task.getResult().replace("clause_focused", "custom"), task.getResult().replace("count\":0", "count\":1"))) {
            task.setResult(value);
            assertThrows(BusinessException.class, () -> controller.create(7L, auth));
        }
        verifyNoInteractions(ai, conversations);
    }
    @Test void serviceUnavailableIsSanitizedWithoutCreate() {
        owned(); when(ai.get("/agent/conversation/configuration", 42L, JsonNode.class)).thenThrow(new RestClientException("RAW_PROVIDER_SENTINEL"));
        var error = assertThrows(BusinessException.class, () -> controller.create(7L, auth));
        assertEquals(503, error.getCode()); assertFalse(error.getMessage().contains("SENTINEL"));
        verifyNoInteractions(conversations);
    }
    @Test void missingVersionDoesNotCreateConversation() throws Exception {
        owned(); when(ai.get("/agent/conversation/configuration", 42L, JsonNode.class)).thenReturn(mapper.readTree("{}"));
        assertThrows(BusinessException.class, () -> controller.create(7L, auth));
        verifyNoInteractions(conversations);
    }
}
