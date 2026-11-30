package com.legalaiagent.backend.approval;

import com.legalaiagent.backend.entity.ApprovalRequestEntity;
import com.legalaiagent.backend.exception.BusinessException;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
@RequiredArgsConstructor
public class ApprovalGate {
    private final ApprovalRepository repository;

    @Transactional
    public ApprovalRuntimeContext prepareExecution(
            String conversationId,
            String freshAgentRunId) {
        requireExecutable(conversationId);
        ApprovalRequestEntity approved =
                repository.findApprovedAwaitingContinuation(conversationId);
        if (approved == null) {
            return ApprovalRuntimeContext.none();
        }
        repository.claimContinuation(approved, freshAgentRunId);
        return ApprovalRuntimeContext.approved(
                approved.getApprovalId(), approved.getRequestedAction());
    }

    public void requireExecutable(String conversationId) {
        ApprovalRequestEntity pending = repository.findPending(conversationId);
        if (pending != null) {
            throw new BusinessException(
                    409,
                    "WAITING_APPROVAL:" + pending.getApprovalId());
        }
    }
}
