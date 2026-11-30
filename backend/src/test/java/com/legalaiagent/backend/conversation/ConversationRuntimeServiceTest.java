package com.legalaiagent.backend.conversation;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.approval.ApprovalGate;
import com.legalaiagent.backend.approval.ApprovalRuntimeContext;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
import com.legalaiagent.backend.dto.ConversationMessageResponse;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.entity.ConversationTurnRole;
import com.legalaiagent.backend.entity.ConversationTurnStatus;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.finding.FindingMemoryBuilder;
import com.legalaiagent.backend.finding.FindingMemoryContext;
import com.legalaiagent.backend.finding.FindingService;
import com.legalaiagent.backend.finding.VerifiedFindingResult;
import com.legalaiagent.backend.finding.VerifiedReportFindingAdapter;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.ConversationRuntimeService;
import com.legalaiagent.backend.service.ConversationService;
import com.legalaiagent.backend.service.DocumentService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ConversationRuntimeServiceTest {
    @Mock
    private ConversationService conversationService;
    @Mock
    private DocumentService documentService;
    @Mock
    private AiServiceClient aiServiceClient;
    @Mock
    private FindingMemoryBuilder findingMemoryBuilder;
    @Mock
    private FindingService findingService;
    @Mock
    private ApprovalGate approvalGate;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void messageBindsUserAssistantAndVerifiedResultToSingleAgentRun() throws Exception {
        ConversationEntity conversation = conversation();
        ConversationContext context = new ConversationContext(
                conversation, List.of(), List.of());
        when(conversationService.restoreContext("conversation-1", 42L))
                .thenReturn(context);
        when(findingMemoryBuilder.build("conversation-1"))
                .thenReturn(FindingMemoryContext.EMPTY);
        when(approvalGate.prepareExecution(eq("conversation-1"), any()))
                .thenReturn(ApprovalRuntimeContext.approved(
                        "approval-1", "FURTHER_ANALYSIS"));
        when(documentService.findOwned(7L, 42L)).thenReturn(document());
        when(conversationService.appendTurn(
                eq("conversation-1"),
                eq(42L),
                eq(ConversationTurnRole.USER),
                eq("请复核付款条款"),
                any(),
                eq(null),
                eq(ConversationTurnStatus.RUNNING)))
                .thenAnswer(invocation -> turn(
                        "user-turn",
                        1,
                        "USER",
                        invocation.getArgument(4),
                        null,
                        "RUNNING"));
        when(findingService.persistVerifiedResult(
                eq("conversation-1"),
                eq(42L),
                any(),
                any(),
                any(),
                any()))
                .thenAnswer(invocation -> turn(
                        "assistant-turn",
                        2,
                        "ASSISTANT",
                        invocation.getArgument(3),
                        invocation.getArgument(4),
                        "COMPLETED"));
        AiSkillChatResponse aiResponse = new AiSkillChatResponse(
                "commercial-legal.review",
                objectMapper.readTree(
                        "{\"summary\":\"verified\",\"risk_level\":\"unknown\","
                                + "\"issues\":[],\"recommendations\":[],\"sources\":[]}"),
                List.of());
        when(aiServiceClient.post(
                eq("/agent/conversation/chat"),
                eq(42L),
                any(),
                eq(AiSkillChatResponse.class)))
                .thenReturn(aiResponse);

        ConversationMessageResponse response = runtime().sendMessage(
                "conversation-1", 42L, "请复核付款条款");

        assertEquals(
                response.userTurn().agentRunId(),
                response.assistantTurn().agentRunId());
        assertEquals(
                "agent-run:" + response.userTurn().agentRunId(),
                response.assistantTurn().responseReference());
        assertEquals("COMPLETED", response.userTurn().status());
        verify(conversationService).updateTurnStatus(
                "user-turn",
                response.userTurn().agentRunId(),
                ConversationTurnStatus.COMPLETED);

        ArgumentCaptor<Object> requestCaptor = ArgumentCaptor.forClass(Object.class);
        verify(aiServiceClient).post(
                eq("/agent/conversation/chat"),
                eq(42L),
                requestCaptor.capture(),
                eq(AiSkillChatResponse.class));
        ConversationAgentRequest request = (ConversationAgentRequest) requestCaptor.getValue();
        assertEquals(response.userTurn().agentRunId(), request.agentRunId());
        assertEquals("service_agreement_review", request.skillId());
        assertEquals(FindingMemoryContext.EMPTY, request.findingMemory());
        assertEquals("APPROVED", request.approval().status());
        assertEquals("approval-1", request.approval().approvalId());

        ArgumentCaptor<VerifiedFindingResult> resultCaptor =
                ArgumentCaptor.forClass(VerifiedFindingResult.class);
        verify(findingService).persistVerifiedResult(
                eq("conversation-1"),
                eq(42L),
                any(),
                eq(response.userTurn().agentRunId()),
                eq(response.assistantTurn().responseReference()),
                resultCaptor.capture());
        assertEquals(List.of(), resultCaptor.getValue().findings());
    }

    @Test
    void pendingApprovalBlocksBeforeAgentRunOrTurnCreation() {
        ConversationEntity conversation = conversation();
        when(conversationService.restoreContext("conversation-1", 42L))
                .thenReturn(new ConversationContext(conversation, List.of(), List.of()));
        when(findingMemoryBuilder.build("conversation-1"))
                .thenReturn(FindingMemoryContext.EMPTY);
        when(documentService.findOwned(7L, 42L)).thenReturn(document());
        doThrow(new BusinessException(409, "WAITING_APPROVAL:approval-1"))
                .when(approvalGate).prepareExecution(eq("conversation-1"), any());

        BusinessException error = assertThrows(
                BusinessException.class,
                () -> runtime().sendMessage("conversation-1", 42L, "继续"));

        assertEquals("WAITING_APPROVAL:approval-1", error.getMessage());
        verify(conversationService, never()).appendTurn(
                any(), any(), any(), any(), any(), any(), any());
        verifyNoInteractions(aiServiceClient);
    }

    private ConversationRuntimeService runtime() {
        return new ConversationRuntimeService(
                conversationService,
                documentService,
                aiServiceClient,
                new ConversationRuntimeAdapter(objectMapper),
                findingMemoryBuilder,
                findingService,
                new VerifiedReportFindingAdapter(),
                approvalGate,
                objectMapper,
                org.mockito.Mockito.mock(com.legalaiagent.backend.conversation.FollowUpContextBuilder.class));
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
        return conversation;
    }

    private static DocumentEntity document() {
        DocumentEntity document = new DocumentEntity();
        document.setId(7L);
        document.setUserId(42L);
        document.setDocumentId("owned-vector-document");
        return document;
    }

    private static ConversationTurnEntity turn(
            String id,
            int sequence,
            String role,
            String runId,
            String responseReference,
            String status) {
        ConversationTurnEntity turn = new ConversationTurnEntity();
        turn.setTurnId(id);
        turn.setConversationId("conversation-1");
        turn.setSequenceNumber(sequence);
        turn.setRole(role);
        turn.setMessage("bounded message");
        turn.setAgentRunId(runId);
        turn.setResponseReference(responseReference);
        turn.setStatus(status);
        return turn;
    }
}
