package com.legalaiagent.backend.approval;

import com.legalaiagent.backend.entity.ApprovalRequestEntity;
import com.legalaiagent.backend.exception.BusinessException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ApprovalGateTest {
    @Mock
    private ApprovalRepository repository;

    @Test
    void pendingApprovalBlocksBeforeAgentExecution() {
        ApprovalRequestEntity pending = new ApprovalRequestEntity();
        pending.setApprovalId("approval-1");
        when(repository.findPending("conversation-1")).thenReturn(pending);

        BusinessException error = assertThrows(
                BusinessException.class,
                () -> new ApprovalGate(repository).requireExecutable("conversation-1"));

        assertEquals(409, error.getCode());
        assertEquals("WAITING_APPROVAL:approval-1", error.getMessage());
    }

    @Test
    void conversationWithoutPendingApprovalMayExecute() {
        assertDoesNotThrow(
                () -> new ApprovalGate(repository).requireExecutable("conversation-1"));
    }
}
