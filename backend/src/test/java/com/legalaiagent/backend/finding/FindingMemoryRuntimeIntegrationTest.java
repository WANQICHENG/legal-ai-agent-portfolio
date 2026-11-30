package com.legalaiagent.backend.finding;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.conversation.ConversationAgentRequest;
import com.legalaiagent.backend.conversation.ConversationContext;
import com.legalaiagent.backend.conversation.ConversationRuntimeAdapter;
import com.legalaiagent.backend.entity.ConversationEntity;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class FindingMemoryRuntimeIntegrationTest {
    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void thirdVerifiedFindingReachesExecutionBoundaryAsStructuredMemoryOnly()
            throws Exception {
        ConversationEntity conversation = new ConversationEntity();
        conversation.setConversationId("21d5da92-20b1-4c20-a5c4-c9f913778202");
        conversation.setSkillId("service_agreement_review");
        conversation.setSkillVersion("v1.0");
        conversation.setReviewMode("clause_focused");
        conversation.setFocusDimensions("[\"payment\"]");
        conversation.setCustomTopics("[]");
        FindingMemoryContext memory = new FindingMemoryContext(List.of(
                memory("5e9888b7-c36c-427f-a2ed-78361abf56cf", "LIABILITY_RISK"),
                memory("69ae43a4-3b2b-469e-8c70-c563697d1ec8", "TERMINATION_RISK"),
                memory("76ab55d4-bba1-451c-9d25-acf721bafbc2", "PAYMENT_RISK")));
        ConversationContext context = new ConversationContext(
                conversation,
                List.of(),
                List.of(),
                memory);

        ConversationAgentRequest request = new ConversationRuntimeAdapter(objectMapper)
                .adapt(
                        context,
                        "继续分析第三个风险",
                        "4b021bb0-32d1-40ad-baca-fb6177665093",
                        "owned-vector-document");

        JsonNode serialized = objectMapper.valueToTree(request);
        JsonNode third = serialized.path("finding_memory")
                .path("verified_findings").get(2);
        assertEquals("PAYMENT_RISK", third.path("risk_category").asText());
        assertEquals("CONFIRMED", third.path("status").asText());
        assertEquals(
                "doc-1#chunk=3#page=4",
                third.path("evidence_references").get(0).asText());
        String payload = serialized.toString().toLowerCase();
        for (String forbidden : List.of(
                "reasoning", "explanation", "prompt", "raw_completion",
                "hidden_reasoning", "model_output", "agent_state", "history")) {
            assertFalse(payload.contains(forbidden));
        }
    }

    private static FindingMemoryItem memory(String findingId, String category) {
        return new FindingMemoryItem(
                findingId,
                category,
                "high",
                "CONFIRMED",
                List.of("doc-1#chunk=3#page=4"),
                List.of("run-1:LC1"));
    }
}
