package com.legalaiagent.backend.finding;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.entity.FindingLedgerEntity;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class FindingMemoryBuilderTest {
    @Mock
    private FindingRepository repository;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void memoryContainsOnlyAllowedVerifiedFields() throws Exception {
        FindingLedgerEntity finding = new FindingLedgerEntity();
        finding.setFindingId("76ab55d4-bba1-451c-9d25-acf721bafbc2");
        finding.setConversationId("conversation-a");
        finding.setRiskCategory("PAYMENT_RISK");
        finding.setSeverity("high");
        finding.setTitle("title must not enter memory");
        finding.setStatus("CONFIRMED");
        finding.setEvidenceIds("[\"doc-1#chunk=7#page=2\"]");
        finding.setLegalCitationIds("[\"run-1:LC1\"]");
        when(repository.listVerified("conversation-a"))
                .thenReturn(List.of(finding));

        FindingMemoryContext memory = new FindingMemoryBuilder(repository, objectMapper)
                .build("conversation-a");

        assertEquals(1, memory.verifiedFindings().size());
        FindingMemoryItem item = memory.verifiedFindings().getFirst();
        assertEquals("PAYMENT_RISK", item.riskCategory());
        assertEquals("CONFIRMED", item.status());
        String serialized = objectMapper.writeValueAsString(memory).toLowerCase();
        for (String forbidden : List.of(
                "title", "reasoning", "explanation", "prompt",
                "raw", "completion", "model_output", "agent_state")) {
            assertFalse(serialized.contains(forbidden));
        }
    }
}
