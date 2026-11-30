package com.legalaiagent.backend.conversation;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.approval.ApprovalRuntimeContext;
import com.legalaiagent.backend.exception.BusinessException;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Map;

@Component
@RequiredArgsConstructor
public class ConversationRuntimeAdapter {
    private static final String CONTRACT_REVIEW_SKILL = "commercial-legal.review";
    private static final int AGENT_TOP_K = 5;
    private static final TypeReference<List<String>> STRING_LIST = new TypeReference<>() { };

    private final ObjectMapper objectMapper;

    public ConversationAgentRequest adapt(
            ConversationContext context,
            String message,
            String agentRunId,
            String vectorDocumentId) {
        return adapt(
                context,
                message,
                agentRunId,
                vectorDocumentId,
                ApprovalRuntimeContext.none());
    }

    public ConversationAgentRequest adapt(
            ConversationContext context,
            String message,
            String agentRunId,
            String vectorDocumentId,
            ApprovalRuntimeContext approval) {
        var conversation = context.conversation();
        return new ConversationAgentRequest(
                CONTRACT_REVIEW_SKILL,
                message,
                AGENT_TOP_K,
                Map.of("document_id", vectorDocumentId),
                conversation.getConversationId(),
                agentRunId,
                conversation.getSkillId(),
                conversation.getSkillVersion(),
                conversation.getReviewMode(),
                readList(conversation.getFocusDimensions()),
                readList(conversation.getCustomTopics()),
                context.findingMemoryContext(),
                approval);
    }

    private List<String> readList(String value) {
        try {
            return value == null ? List.of() : objectMapper.readValue(value, STRING_LIST);
        } catch (JsonProcessingException exception) {
            throw new BusinessException(500, "Conversation review configuration is invalid");
        }
    }
}
