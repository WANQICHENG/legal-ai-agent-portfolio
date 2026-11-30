package com.legalaiagent.backend.approval;

import com.legalaiagent.backend.entity.ApprovalDecisionEntity;
import com.legalaiagent.backend.entity.ApprovalRequestEntity;
import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.exception.BusinessException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ApprovalServiceTest {
    private static final Long USER_ID = 42L;
    private static final LocalDateTime NOW = LocalDateTime.of(2026, 9, 2, 12, 0);

    @Mock
    private ApprovalRepository repository;
    @Mock
    private ApprovalPolicyService policyService;
    @Mock
    private ApprovalConversationCoordinator coordinator;
    @Mock
    private ApprovalClock clock;

    private ApprovalService service;

    @BeforeEach
    void setUp() {
        service = new ApprovalService(repository, policyService, coordinator, clock);
        lenient().when(clock.now()).thenReturn(NOW);
        lenient().doAnswer(invocation -> {
            ApprovalRequestEntity request = invocation.getArgument(0);
            ApprovalStatus target = invocation.getArgument(2);
            request.setStatus(target.name());
            request.setLockVersion(request.getLockVersion() + 1);
            if (target.isTerminal()) {
                request.setDecidedAt(invocation.getArgument(3));
            }
            return null;
        }).when(repository).transition(any(), any(), any(), any());
    }

    @Test
    void createTransitionsToPendingAndWritesWaitingEvent() {
        FindingLedgerEntity finding = new FindingLedgerEntity();
        finding.setFindingId("finding-1");
        when(coordinator.findOwnedFinding("conversation-1", USER_ID, "finding-1"))
                .thenReturn(finding);
        when(policyService.evaluate(
                ApprovalRequestedAction.CONFIRM_HIGH_RISK_FINDING,
                finding))
                .thenReturn(new ApprovalPolicyDecision(
                        ApprovalType.HIGH_RISK_CONFIRMATION,
                        ApprovalRequestedAction.CONFIRM_HIGH_RISK_FINDING));

        ApprovalRequestEntity created = service.create(command(), USER_ID);

        assertEquals(ApprovalStatus.PENDING.name(), created.getStatus());
        assertEquals(ApprovalRequestedBy.SYSTEM_POLICY.name(), created.getRequestedBy());
        assertEquals(NOW.plusMinutes(30), created.getExpiresAt());
        verify(coordinator).validateSource(
                "conversation-1", USER_ID, "turn-1", "agent-run-1");
        verify(coordinator).enterWaiting(
                eq("conversation-1"), eq(USER_ID), eq(created.getApprovalId()), eq(NOW));
    }

    @Test
    void approveCreatesOneDecisionAndReturnsConversationToActive() {
        ApprovalRequestEntity request = pending(NOW.plusMinutes(10));
        when(repository.getOwned("approval-1", USER_ID)).thenReturn(request);

        ApprovalRequestEntity result = service.approve(
                "approval-1", USER_ID, "business approval only");

        assertEquals(ApprovalStatus.APPROVED.name(), result.getStatus());
        ArgumentCaptor<ApprovalDecisionEntity> decision =
                ArgumentCaptor.forClass(ApprovalDecisionEntity.class);
        verify(repository).createDecision(decision.capture());
        assertEquals(ApprovalDecisionType.APPROVE.name(), decision.getValue().getDecision());
        assertEquals("business approval only", decision.getValue().getComment());
        verify(coordinator).leaveWaiting(
                "conversation-1", USER_ID, "approval-1", ApprovalStatus.APPROVED, NOW);
    }

    @Test
    void rejectStopsRequestedActionWithoutChangingFinding() {
        ApprovalRequestEntity request = pending(NOW.plusMinutes(10));
        request.setFindingId("finding-1");
        when(repository.getOwned("approval-1", USER_ID)).thenReturn(request);

        ApprovalRequestEntity result = service.reject("approval-1", USER_ID, null);

        assertEquals(ApprovalStatus.REJECTED.name(), result.getStatus());
        ArgumentCaptor<ApprovalDecisionEntity> decision =
                ArgumentCaptor.forClass(ApprovalDecisionEntity.class);
        verify(repository).createDecision(decision.capture());
        assertEquals(ApprovalDecisionType.REJECT.name(), decision.getValue().getDecision());
        assertNull(decision.getValue().getComment());
        verify(coordinator).leaveWaiting(
                "conversation-1", USER_ID, "approval-1", ApprovalStatus.REJECTED, NOW);
    }

    @Test
    void duplicateOrInvalidTerminalDecisionFailsDeterministically() {
        ApprovalRequestEntity request = pending(NOW.plusMinutes(10));
        request.setStatus(ApprovalStatus.APPROVED.name());
        when(repository.getOwned("approval-1", USER_ID)).thenReturn(request);

        BusinessException error = assertThrows(
                BusinessException.class,
                () -> service.reject("approval-1", USER_ID, null));

        assertEquals(409, error.getCode());
        assertEquals("APPROVAL_ALREADY_DECIDED", error.getMessage());
        verify(repository, never()).createDecision(any());
    }

    @Test
    void expiredRequestDoesNotCreateHumanDecisionOrContinue() {
        ApprovalRequestEntity request = pending(NOW.minusSeconds(1));
        when(repository.getOwned("approval-1", USER_ID)).thenReturn(request);

        ApprovalRequestEntity result = service.approve("approval-1", USER_ID, "late");

        assertEquals(ApprovalStatus.EXPIRED.name(), result.getStatus());
        verify(repository, never()).createDecision(any());
        verify(coordinator).leaveWaiting(
                "conversation-1", USER_ID, "approval-1", ApprovalStatus.EXPIRED, NOW);
    }

    @Test
    void explicitExpirationBeforeDeadlineFails() {
        ApprovalRequestEntity request = pending(NOW.plusMinutes(1));
        when(repository.getOwned("approval-1", USER_ID)).thenReturn(request);

        assertThrows(
                BusinessException.class,
                () -> service.expire("approval-1", USER_ID));
    }

    @Test
    void findingIsolationFailureStopsApprovalCreation() {
        when(coordinator.findOwnedFinding(
                "conversation-1", USER_ID, "finding-1"))
                .thenThrow(new BusinessException(404, "Finding not found"));

        assertThrows(BusinessException.class, () -> service.create(command(), USER_ID));
        verify(repository, never()).create(any());
    }

    private CreateApprovalCommand command() {
        return new CreateApprovalCommand(
                "conversation-1",
                "turn-1",
                "finding-1",
                "agent-run-1",
                ApprovalRequestedAction.CONFIRM_HIGH_RISK_FINDING);
    }

    private ApprovalRequestEntity pending(LocalDateTime expiresAt) {
        ApprovalRequestEntity request = new ApprovalRequestEntity();
        request.setApprovalId("approval-1");
        request.setConversationId("conversation-1");
        request.setStatus(ApprovalStatus.PENDING.name());
        request.setExpiresAt(expiresAt);
        request.setLockVersion(1);
        return request;
    }
}
