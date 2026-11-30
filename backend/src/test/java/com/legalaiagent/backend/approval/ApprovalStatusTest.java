package com.legalaiagent.backend.approval;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ApprovalStatusTest {
    @Test
    void stateMachineAllowsOnlyForwardTransitions() {
        assertTrue(ApprovalStatus.CREATED.canTransitionTo(ApprovalStatus.PENDING));
        assertTrue(ApprovalStatus.PENDING.canTransitionTo(ApprovalStatus.APPROVED));
        assertTrue(ApprovalStatus.PENDING.canTransitionTo(ApprovalStatus.REJECTED));
        assertTrue(ApprovalStatus.PENDING.canTransitionTo(ApprovalStatus.EXPIRED));
        assertTrue(ApprovalStatus.PENDING.canTransitionTo(ApprovalStatus.CANCELLED));
        assertFalse(ApprovalStatus.APPROVED.canTransitionTo(ApprovalStatus.PENDING));
        assertFalse(ApprovalStatus.REJECTED.canTransitionTo(ApprovalStatus.APPROVED));
        assertFalse(ApprovalStatus.EXPIRED.canTransitionTo(ApprovalStatus.PENDING));
    }
}
