package com.legalaiagent.backend.conversation;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.CreateConversationRequest;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.entity.ConversationTurnRole;
import com.legalaiagent.backend.entity.ConversationTurnStatus;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.ConversationMapper;
import com.legalaiagent.backend.mapper.ConversationTurnMapper;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.DocumentService;
import com.legalaiagent.backend.service.impl.ConversationServiceImpl;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ConversationServiceImplTest {
    @Mock
    private ConversationMapper conversationMapper;
    @Mock
    private ConversationTurnMapper conversationTurnMapper;
    @Mock
    private DocumentService documentService;
    @Mock
    private AnalysisTaskService analysisTaskService;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void createsOwnedConversationWithPinnedReviewMetadata() {
        when(documentService.findOwned(7L, 42L)).thenReturn(document(7L, 42L));
        CreateConversationRequest request = new CreateConversationRequest(
                7L,
                null,
                "service_agreement_review",
                "v1.0",
                "clause_focused",
                List.of("payment"),
                List.of());

        ConversationEntity created = service().create(42L, request);

        assertEquals(42L, created.getUserId());
        assertEquals(7L, created.getDocumentId());
        assertEquals("service_agreement_review", created.getSkillId());
        assertEquals("v1.0", created.getSkillVersion());
        assertEquals("clause_focused", created.getReviewMode());
        assertEquals("[\"payment\"]", created.getFocusDimensions());
        assertEquals("ACTIVE", created.getStatus());
        assertEquals(1, created.getNextSequenceNumber());
        verify(conversationMapper).insert(created);
    }

    @Test
    void appendTurnAllocatesLockedMonotonicSequence() {
        ConversationEntity locked = conversation("conversation-1", 42L);
        locked.setNextSequenceNumber(4);
        when(conversationMapper.selectOwnedForUpdate("conversation-1", 42L))
                .thenReturn(locked);
        when(conversationMapper.advanceSequence(
                any(), any(), any(), any())).thenReturn(1);

        ConversationTurnEntity turn = service().appendTurn(
                "conversation-1",
                42L,
                ConversationTurnRole.USER,
                "请复核付款条款",
                "run-1",
                null,
                ConversationTurnStatus.RUNNING);

        assertEquals(4, turn.getSequenceNumber());
        assertEquals("USER", turn.getRole());
        assertEquals("run-1", turn.getAgentRunId());
        verify(conversationMapper).advanceSequence(
                any(), any(), any(), any());
        verify(conversationTurnMapper).insert(turn);
    }

    @Test
    void appendTurnFailsClosedWhenAtomicSequenceAdvanceLosesRace() {
        ConversationEntity locked = conversation("conversation-1", 42L);
        locked.setNextSequenceNumber(4);
        when(conversationMapper.selectOwnedForUpdate("conversation-1", 42L))
                .thenReturn(locked);
        when(conversationMapper.advanceSequence(
                any(), any(), any(), any())).thenReturn(0);

        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> service().appendTurn(
                        "conversation-1",
                        42L,
                        ConversationTurnRole.USER,
                        "message",
                        "run-1",
                        null,
                        ConversationTurnStatus.RUNNING));

        assertEquals(409, exception.getCode());
        assertEquals("Conversation sequence conflict", exception.getMessage());
    }

    @Test
    void restoreContextReturnsBoundedTurnsAndOnlyVerifiedResponseReferences() {
        ConversationEntity conversation = conversation("conversation-1", 42L);
        when(conversationMapper.selectOne(any())).thenReturn(conversation);
        ConversationTurnEntity user = turn(1, "USER", "COMPLETED", null);
        ConversationTurnEntity assistant = turn(
                2, "ASSISTANT", "COMPLETED", "agent-run:verified");
        ConversationTurnEntity failed = turn(
                3, "ASSISTANT", "FAILED", "agent-run:failed");
        when(conversationTurnMapper.selectList(any()))
                .thenReturn(List.of(user, assistant, failed));

        ConversationContext restored = service().restoreContext("conversation-1", 42L);

        assertEquals(conversation, restored.conversation());
        assertEquals(3, restored.recentTurns().size());
        assertEquals(List.of("agent-run:verified"), restored.verifiedFindingReferences());
    }

    @Test
    void persistedEntitiesExposeNoHiddenRuntimeFields() {
        Set<String> fields = Set.of(
                "conversationId", "userId", "documentId", "taskId",
                "skillId", "skillVersion", "reviewMode", "focusDimensions",
                "customTopics", "status", "nextSequenceNumber", "createdAt",
                "updatedAt");
        Set<String> actualConversationFields = java.util.Arrays.stream(
                        ConversationEntity.class.getDeclaredFields())
                .map(java.lang.reflect.Field::getName)
                .collect(java.util.stream.Collectors.toSet());
        assertEquals(fields, actualConversationFields);

        Set<String> turnFields = java.util.Arrays.stream(
                        ConversationTurnEntity.class.getDeclaredFields())
                .map(java.lang.reflect.Field::getName)
                .collect(java.util.stream.Collectors.toSet());
        for (String forbidden : List.of(
                "prompt", "history", "chainOfThought", "hiddenReasoning",
                "rawLlmOutput", "providerResponse", "agentState")) {
            assertTrue(!turnFields.contains(forbidden));
            assertTrue(!actualConversationFields.contains(forbidden));
        }
    }

    private ConversationServiceImpl service() {
        return new ConversationServiceImpl(
                conversationMapper,
                conversationTurnMapper,
                documentService,
                analysisTaskService,
                objectMapper);
    }

    private static ConversationEntity conversation(String id, Long userId) {
        ConversationEntity conversation = new ConversationEntity();
        conversation.setConversationId(id);
        conversation.setUserId(userId);
        conversation.setStatus("ACTIVE");
        conversation.setNextSequenceNumber(1);
        conversation.setFocusDimensions("[]");
        conversation.setCustomTopics("[]");
        return conversation;
    }

    private static DocumentEntity document(Long id, Long userId) {
        DocumentEntity document = new DocumentEntity();
        document.setId(id);
        document.setUserId(userId);
        document.setDocumentId("vector-document");
        return document;
    }

    private static ConversationTurnEntity turn(
            int sequence,
            String role,
            String status,
            String responseReference) {
        ConversationTurnEntity turn = new ConversationTurnEntity();
        turn.setTurnId("turn-" + sequence);
        turn.setConversationId("conversation-1");
        turn.setSequenceNumber(sequence);
        turn.setRole(role);
        turn.setMessage("bounded final content");
        turn.setStatus(status);
        turn.setResponseReference(responseReference);
        return turn;
    }
}
