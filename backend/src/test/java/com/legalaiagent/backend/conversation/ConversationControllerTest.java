package com.legalaiagent.backend.conversation;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.controller.ConversationController;
import com.legalaiagent.backend.dto.ConversationMessageRequest;
import com.legalaiagent.backend.dto.CreateConversationRequest;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.service.ConversationRuntimeService;
import com.legalaiagent.backend.service.ConversationService;
import com.legalaiagent.backend.service.CurrentUserService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.core.Authentication;

import java.time.LocalDateTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ConversationControllerTest {
    @Mock
    private CurrentUserService currentUserService;
    @Mock
    private ConversationService conversationService;
    @Mock
    private ConversationRuntimeService conversationRuntimeService;
    @Mock
    private Authentication authentication;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void createAndGetAreAlwaysScopedToAuthenticatedOwner() {
        CreateConversationRequest request = new CreateConversationRequest(
                7L,
                null,
                "service_agreement_review",
                "v1.0",
                "clause_focused",
                List.of("payment"),
                List.of());
        ConversationEntity conversation = conversation();
        when(currentUserService.requireUserId(authentication)).thenReturn(42L);
        when(conversationService.create(42L, request)).thenReturn(conversation);
        when(conversationService.get("conversation-1", 42L)).thenReturn(conversation);

        var created = controller().create(request, authentication);
        var restored = controller().get("conversation-1", authentication);

        assertEquals("conversation-1", created.data().conversationId());
        assertEquals(List.of("payment"), restored.data().focusDimensions());
        assertEquals(0, restored.data().customTopicCount());
        verify(conversationService).create(42L, request);
        verify(conversationService).get("conversation-1", 42L);
    }

    @Test
    void messageHistoryIsReturnedInDatabaseSequenceOrder() {
        when(currentUserService.requireUserId(authentication)).thenReturn(42L);
        ConversationTurnEntity first = turn(1, "USER");
        ConversationTurnEntity second = turn(2, "ASSISTANT");
        when(conversationService.listTurns("conversation-1", 42L))
                .thenReturn(List.of(first, second));

        var response = controller().listMessages("conversation-1", authentication);

        assertEquals(List.of(1, 2), response.data().stream()
                .map(item -> item.sequenceNumber())
                .toList());
    }

    @Test
    void sendDelegatesOnlyCurrentMessageAndAuthenticatedIdentity() {
        when(currentUserService.requireUserId(authentication)).thenReturn(42L);

        controller().sendMessage(
                "conversation-1",
                new ConversationMessageRequest("  请复核付款条款  "),
                authentication);

        verify(conversationRuntimeService).sendMessage(
                "conversation-1", 42L, "请复核付款条款");
    }

    private ConversationController controller() {
        return new ConversationController(
                currentUserService,
                conversationService,
                conversationRuntimeService,
                objectMapper);
    }

    private static ConversationEntity conversation() {
        ConversationEntity conversation = new ConversationEntity();
        conversation.setConversationId("conversation-1");
        conversation.setUserId(42L);
        conversation.setDocumentId(7L);
        conversation.setSkillId("service_agreement_review");
        conversation.setSkillVersion("v1.0");
        conversation.setReviewMode("clause_focused");
        conversation.setFocusDimensions("[\"payment\"]");
        conversation.setCustomTopics("[]");
        conversation.setStatus("ACTIVE");
        conversation.setCreatedAt(LocalDateTime.of(2026, 9, 2, 10, 0));
        conversation.setUpdatedAt(LocalDateTime.of(2026, 9, 2, 10, 0));
        return conversation;
    }

    private static ConversationTurnEntity turn(int sequence, String role) {
        ConversationTurnEntity turn = new ConversationTurnEntity();
        turn.setTurnId("turn-" + sequence);
        turn.setConversationId("conversation-1");
        turn.setSequenceNumber(sequence);
        turn.setRole(role);
        turn.setMessage("bounded message");
        turn.setStatus("COMPLETED");
        return turn;
    }
}
