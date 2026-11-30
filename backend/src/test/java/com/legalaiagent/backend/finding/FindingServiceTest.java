package com.legalaiagent.backend.finding;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.entity.FindingStatus;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.ConversationService;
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
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class FindingServiceTest {
    @Mock
    private FindingRepository repository;
    @Mock
    private ConversationService conversationService;

    @Test
    void verifiedResultCreatesVerifiedFindingBoundToTurnAndRun() {
        ConversationTurnEntity assistant = new ConversationTurnEntity();
        assistant.setTurnId("assistant-turn");
        when(conversationService.appendTurn(any(), any(), any(), any(), any(), any(), any()))
                .thenReturn(assistant);
        VerifiedFindingResult result = new VerifiedFindingResult(List.of(
                new VerifiedFindingItem(
                        "PAYMENT_RISK",
                        "high",
                        "付款条款",
                        List.of("doc-1#chunk=7#page=2"),
                        List.of("run-1:LC1"))));

        service().persistVerifiedResult(
                "conversation-a",
                42L,
                "final verified assistant response",
                "run-1",
                "agent-run:run-1",
                result);

        ArgumentCaptor<FindingLedgerEntity> findingCaptor =
                ArgumentCaptor.forClass(FindingLedgerEntity.class);
        verify(repository).create(findingCaptor.capture());
        FindingLedgerEntity finding = findingCaptor.getValue();
        assertEquals("conversation-a", finding.getConversationId());
        assertEquals("assistant-turn", finding.getSourceTurnId());
        assertEquals("run-1", finding.getAgentRunId());
        assertEquals("VERIFIED", finding.getStatus());
        assertEquals("VERIFIED_REPORT", finding.getVerificationStatus());
        assertEquals("[\"doc-1#chunk=7#page=2\"]", finding.getEvidenceIds());
        assertEquals("[\"run-1:LC1\"]", finding.getLegalCitationIds());
    }

    @Test
    void verifiedFindingCanBeConfirmedButCannotMoveBackwards() {
        when(conversationService.get("conversation-a", 42L))
                .thenReturn(new ConversationEntity());
        FindingLedgerEntity verified = finding("VERIFIED");
        when(repository.get("finding-1", "conversation-a"))
                .thenReturn(verified);

        FindingLedgerEntity confirmed = service().updateStatus(
                "finding-1",
                "conversation-a",
                42L,
                FindingStatus.CONFIRMED);

        assertEquals("CONFIRMED", confirmed.getStatus());
        verify(repository).updateStatus(
                "finding-1",
                "conversation-a",
                FindingStatus.VERIFIED,
                FindingStatus.CONFIRMED);

        when(repository.get("finding-1", "conversation-a"))
                .thenReturn(finding("CONFIRMED"));
        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> service().updateStatus(
                        "finding-1",
                        "conversation-a",
                        42L,
                        FindingStatus.VERIFIED));
        assertEquals(409, exception.getCode());
    }

    private FindingService service() {
        return new FindingService(
                repository,
                conversationService,
                new ObjectMapper());
    }

    private static FindingLedgerEntity finding(String status) {
        FindingLedgerEntity finding = new FindingLedgerEntity();
        finding.setFindingId("finding-1");
        finding.setConversationId("conversation-a");
        finding.setRiskCategory("PAYMENT_RISK");
        finding.setSeverity("high");
        finding.setStatus(status);
        return finding;
    }
}
