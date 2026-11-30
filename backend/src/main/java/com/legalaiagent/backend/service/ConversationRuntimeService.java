package com.legalaiagent.backend.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.approval.ApprovalGate;
import com.legalaiagent.backend.approval.ApprovalRuntimeContext;
import com.legalaiagent.backend.conversation.ConversationAgentRequest;
import com.legalaiagent.backend.conversation.ConversationContext;
import com.legalaiagent.backend.conversation.ConversationRuntimeAdapter;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
import com.legalaiagent.backend.dto.ConversationMessageResponse;
import com.legalaiagent.backend.dto.ConversationTurnResponse;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.entity.ConversationTurnRole;
import com.legalaiagent.backend.entity.ConversationTurnStatus;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.finding.FindingMemoryBuilder;
import com.legalaiagent.backend.finding.FindingService;
import com.legalaiagent.backend.finding.VerifiedFindingResult;
import com.legalaiagent.backend.finding.VerifiedReportFindingAdapter;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import org.springframework.web.client.RestClientException;

import java.util.UUID;

@Slf4j
@Service
@RequiredArgsConstructor
public class ConversationRuntimeService {
    private final ConversationService conversationService;
    private final DocumentService documentService;
    private final AiServiceClient aiServiceClient;
    private final ConversationRuntimeAdapter runtimeAdapter;
    private final FindingMemoryBuilder findingMemoryBuilder;
    private final FindingService findingService;
    private final VerifiedReportFindingAdapter verifiedReportFindingAdapter;
    private final ApprovalGate approvalGate;
    private final ObjectMapper objectMapper;
    private final com.legalaiagent.backend.conversation.FollowUpContextBuilder followUpContextBuilder;
    private final java.util.Set<String> followUpInFlight = java.util.concurrent.ConcurrentHashMap.newKeySet();

    public ConversationMessageResponse sendMessage(
            String conversationId,
            Long userId,
            String message) {
        ConversationContext restored = conversationService.restoreContext(conversationId, userId);
        ConversationContext context = new ConversationContext(
                restored.conversation(),
                restored.recentTurns(),
                restored.verifiedFindingReferences(),
                findingMemoryBuilder.build(conversationId));
        Long documentId = context.conversation().getDocumentId();
        if (documentId == null) {
            throw new BusinessException(400, "Conversation requires a document before analysis");
        }
        DocumentEntity document = documentService.findOwned(documentId, userId);
        if (document == null || !StringUtils.hasText(document.getDocumentId())) {
            throw new BusinessException(404, "Document not found");
        }

        String agentRunId = UUID.randomUUID().toString();
        ApprovalRuntimeContext approval = approvalGate.prepareExecution(
                conversationId, agentRunId);
        ConversationTurnEntity userTurn = conversationService.appendTurn(
                conversationId,
                userId,
                ConversationTurnRole.USER,
                message,
                agentRunId,
                null,
                ConversationTurnStatus.RUNNING);
        try {
            ConversationAgentRequest request = runtimeAdapter.adapt(
                    context, message, agentRunId, document.getDocumentId(), approval);
            AiSkillChatResponse response = aiServiceClient.post(
                    "/agent/conversation/chat",
                    userId,
                    request,
                    AiSkillChatResponse.class);
            if (response == null || response.analysis() == null) {
                throw new BusinessException(502, "Agent service returned an invalid response");
            }
            String responseReference = "agent-run:" + agentRunId;
            VerifiedFindingResult verifiedFindings = verifiedReportFindingAdapter.adapt(
                    response, agentRunId);
            ConversationTurnEntity assistantTurn = findingService.persistVerifiedResult(
                    conversationId,
                    userId,
                    serializeFinalResponse(response),
                    agentRunId,
                    responseReference,
                    verifiedFindings);
            conversationService.updateTurnStatus(
                    userTurn.getTurnId(), agentRunId, ConversationTurnStatus.COMPLETED);
            userTurn.setStatus(ConversationTurnStatus.COMPLETED.name());
            return new ConversationMessageResponse(
                    ConversationTurnResponse.from(userTurn),
                    ConversationTurnResponse.from(assistantTurn),
                    response);
        } catch (BusinessException exception) {
            failTurn(userTurn, agentRunId);
            throw exception;
        } catch (RestClientException exception) {
            failTurn(userTurn, agentRunId);
            log.warn(
                    "Conversation Agent request failed (conversationId={}, runId={})",
                    conversationId,
                    agentRunId);
            throw new BusinessException(502, "Agent service is temporarily unavailable");
        }
    }

    public com.legalaiagent.backend.dto.FollowUpMessageResponse sendFollowUp(
            String conversationId, Long userId, com.legalaiagent.backend.dto.FollowUpMessageRequest input) {
        ConversationContext context = conversationService.restoreContext(conversationId, userId);
        if (!followUpInFlight.add(conversationId)) throw new BusinessException(409, "A conversation reply is already running");
        ConversationTurnEntity userTurn = null;
        String runId = UUID.randomUUID().toString();
        try {
            if (context.recentTurns().stream().anyMatch(t -> "RUNNING".equals(t.getStatus())))
                throw new BusinessException(409, "A conversation reply is already running");
            Long documentId = context.conversation().getDocumentId();
            if (documentId == null) throw new BusinessException(400, "Conversation requires a document");
            DocumentEntity document = documentService.findOwned(documentId, userId);
            if (document == null || !StringUtils.hasText(document.getDocumentId()))
                throw new BusinessException(404, "Document not found");
            var followUp = followUpContextBuilder.build(context, userId, document.getDocumentId(), input.findingIndex());
            ApprovalRuntimeContext approval = approvalGate.prepareExecution(conversationId, runId);
            userTurn = conversationService.appendTurn(conversationId, userId, ConversationTurnRole.USER,
                    input.message(), runId, null, ConversationTurnStatus.RUNNING);
            var request = objectMapper.valueToTree(runtimeAdapter.adapt(context, input.message(), runId,
                    document.getDocumentId(), approval));
            ((com.fasterxml.jackson.databind.node.ObjectNode) request).set("follow_up", followUp);
            var response = aiServiceClient.post("/agent/conversation/follow-up", userId, request,
                    com.legalaiagent.backend.dto.FollowUpAnswer.class);
            if (response == null || !"follow_up_answer".equals(response.responseType())
                    || !"COMPLETED".equals(response.status()) || !StringUtils.hasText(response.answer())
                    || response.answer().length() > 6400 || response.contractReferences() == null
                    || response.legalCitations() == null || response.contractReferences().size() > 6
                    || response.legalCitations().size() > 5
                    || response.contractReferences().stream().anyMatch(r -> !document.getDocumentId().equals(r.documentId()))) {
                throw new BusinessException(502, "Follow-up answer is unavailable");
            }
            String expectedFinding = followUp.path("discussion").path("finding_id").asText(null);
            if (!java.util.Objects.equals(expectedFinding, response.relatedFindingId()))
                throw new BusinessException(502, "Follow-up context mismatch");
            // Use the server-restored discussion, not returned model/provider metadata.
            response = new com.legalaiagent.backend.dto.FollowUpAnswer(response.responseType(), response.answer(),
                    expectedFinding, followUp.get("discussion"), response.contractReferences(),
                    response.legalCitations(), response.status());
            var assistant = conversationService.appendTurn(conversationId, userId, ConversationTurnRole.ASSISTANT,
                    objectMapper.writeValueAsString(response), runId, "follow-up:" + runId, ConversationTurnStatus.COMPLETED);
            conversationService.updateTurnStatus(userTurn.getTurnId(), runId, ConversationTurnStatus.COMPLETED);
            userTurn.setStatus("COMPLETED");
            return new com.legalaiagent.backend.dto.FollowUpMessageResponse(
                    ConversationTurnResponse.from(userTurn), ConversationTurnResponse.from(assistant), response);
        } catch (BusinessException e) {
            if (userTurn != null) failTurn(userTurn, runId);
            throw e;
        } catch (Exception e) {
            if (userTurn != null) failTurn(userTurn, runId);
            log.warn("Follow-up request failed (runId={}, exceptionClass={})", runId, e.getClass().getSimpleName());
            throw new BusinessException(502, "Follow-up service is temporarily unavailable");
        } finally { followUpInFlight.remove(conversationId); }
    }

    private String serializeFinalResponse(AiSkillChatResponse response) {
        try {
            return objectMapper.writeValueAsString(response);
        } catch (JsonProcessingException exception) {
            throw new BusinessException(500, "Unable to persist verified Agent response");
        }
    }

    private void failTurn(ConversationTurnEntity turn, String agentRunId) {
        conversationService.updateTurnStatus(
                turn.getTurnId(), agentRunId, ConversationTurnStatus.FAILED);
    }
}
