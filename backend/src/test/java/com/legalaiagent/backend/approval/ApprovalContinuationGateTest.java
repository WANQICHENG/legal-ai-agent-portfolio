package com.legalaiagent.backend.approval;

import com.legalaiagent.backend.entity.ApprovalRequestEntity;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ApprovalContinuationGateTest {
    @Mock
    private ApprovalRepository repository;

    @Test
    void approvedRequestBindsExactlyOneFreshContinuationRun() {
        ApprovalRequestEntity approved = new ApprovalRequestEntity();
        approved.setApprovalId("approval-1");
        approved.setRequestedAction("FURTHER_ANALYSIS");
        approved.setLockVersion(2);
        when(repository.findApprovedAwaitingContinuation("conversation-1"))
                .thenReturn(approved)
                .thenReturn(null);
        ApprovalGate gate = new ApprovalGate(repository);

        ApprovalRuntimeContext first = gate.prepareExecution(
                "conversation-1", "fresh-run-1");
        ApprovalRuntimeContext replay = gate.prepareExecution(
                "conversation-1", "fresh-run-2");

        assertEquals("APPROVED", first.status());
        assertEquals("approval-1", first.approvalId());
        assertEquals("FURTHER_ANALYSIS", first.requestedAction());
        assertEquals("NONE", replay.status());
        assertNull(replay.approvalId());
        verify(repository, times(1)).claimContinuation(approved, "fresh-run-1");
    }
}
