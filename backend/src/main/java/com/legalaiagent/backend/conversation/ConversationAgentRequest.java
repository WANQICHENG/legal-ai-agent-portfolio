package com.legalaiagent.backend.conversation;

import com.fasterxml.jackson.annotation.JsonProperty;
import com.legalaiagent.backend.approval.ApprovalRuntimeContext;
import com.legalaiagent.backend.finding.FindingMemoryContext;

import java.util.List;
import java.util.Map;

public record ConversationAgentRequest(
        String skill,
        String question,
        @JsonProperty("top_k") int topK,
        Map<String, Object> context,
        @JsonProperty("conversation_id") String conversationId,
        @JsonProperty("agent_run_id") String agentRunId,
        @JsonProperty("skill_id") String skillId,
        @JsonProperty("skill_version") String skillVersion,
        @JsonProperty("review_mode") String reviewMode,
        @JsonProperty("focus_dimensions") List<String> focusDimensions,
        @JsonProperty("custom_topics") List<String> customTopics,
        @JsonProperty("finding_memory") FindingMemoryContext findingMemory,
        ApprovalRuntimeContext approval) {

    public ConversationAgentRequest {
        context = Map.copyOf(context);
        focusDimensions = List.copyOf(focusDimensions);
        customTopics = List.copyOf(customTopics);
        approval = approval == null ? ApprovalRuntimeContext.none() : approval;
    }
}
