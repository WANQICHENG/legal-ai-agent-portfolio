package com.legalaiagent.backend.conversation;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.entity.ConversationEntity;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class ConversationRuntimeAdapterTest {
    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void adapterUsesPinnedMetadataWithoutInjectingConversationHistory() throws Exception {
        ConversationEntity conversation = new ConversationEntity();
        conversation.setConversationId("21d5da92-20b1-4c20-a5c4-c9f913778202");
        conversation.setSkillId("service_agreement_review");
        conversation.setSkillVersion("v1.0");
        conversation.setReviewMode("clause_focused");
        conversation.setFocusDimensions("[\"payment\"]");
        conversation.setCustomTopics("[]");
        ConversationContext context = new ConversationContext(
                conversation,
                List.of(),
                List.of("agent-run:prior-verified"));

        ConversationAgentRequest request = new ConversationRuntimeAdapter(objectMapper)
                .adapt(
                        context,
                        "请复核付款条款",
                        "4b021bb0-32d1-40ad-baca-fb6177665093",
                        "owned-vector-document");

        assertEquals("service_agreement_review", request.skillId());
        assertEquals("v1.0", request.skillVersion());
        assertEquals(List.of("payment"), request.focusDimensions());
        assertEquals("owned-vector-document", request.context().get("document_id"));
        String serialized = objectMapper.writeValueAsString(request).toLowerCase();
        for (String forbidden : List.of(
                "history", "recent_turns", "verified_finding_references",
                "prompt", "chain_of_thought", "raw_llm_output", "agent_state")) {
            assertFalse(serialized.contains(forbidden));
        }
    }
}
