package com.legalaiagent.backend.approval;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.legalaiagent.backend.entity.ApprovalDecisionEntity;
import com.legalaiagent.backend.entity.ApprovalRequestEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.ApprovalDecisionMapper;
import com.legalaiagent.backend.mapper.ApprovalRequestMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Repository;

import java.time.LocalDateTime;

@Repository
@RequiredArgsConstructor
public class ApprovalRepository {
    private final ApprovalRequestMapper requestMapper;
    private final ApprovalDecisionMapper decisionMapper;

    public ApprovalRequestEntity create(ApprovalRequestEntity request) {
        requestMapper.insert(request);
        return request;
    }

    public ApprovalRequestEntity getOwned(String approvalId, Long userId) {
        ApprovalRequestEntity request = requestMapper.selectOwned(approvalId, userId);
        if (request == null) {
            throw new BusinessException(404, "Approval not found");
        }
        return request;
    }

    public ApprovalRequestEntity findPending(String conversationId) {
        return requestMapper.selectOne(
                new LambdaQueryWrapper<ApprovalRequestEntity>()
                        .eq(ApprovalRequestEntity::getConversationId, conversationId)
                        .eq(ApprovalRequestEntity::getStatus, ApprovalStatus.PENDING.name())
                        .orderByAsc(ApprovalRequestEntity::getCreatedAt)
                        .last("LIMIT 1"));
    }

    public ApprovalRequestEntity findApprovedAwaitingContinuation(String conversationId) {
        return requestMapper.selectOne(
                new LambdaQueryWrapper<ApprovalRequestEntity>()
                        .eq(ApprovalRequestEntity::getConversationId, conversationId)
                        .eq(ApprovalRequestEntity::getStatus, ApprovalStatus.APPROVED.name())
                        .isNull(ApprovalRequestEntity::getContinuationAgentRunId)
                        .orderByAsc(ApprovalRequestEntity::getDecidedAt)
                        .last("LIMIT 1"));
    }

    public void claimContinuation(
            ApprovalRequestEntity request,
            String continuationAgentRunId) {
        int updated = requestMapper.update(
                null,
                new LambdaUpdateWrapper<ApprovalRequestEntity>()
                        .eq(ApprovalRequestEntity::getApprovalId, request.getApprovalId())
                        .eq(ApprovalRequestEntity::getStatus, ApprovalStatus.APPROVED.name())
                        .eq(ApprovalRequestEntity::getLockVersion, request.getLockVersion())
                        .isNull(ApprovalRequestEntity::getContinuationAgentRunId)
                        .set(ApprovalRequestEntity::getContinuationAgentRunId, continuationAgentRunId)
                        .set(ApprovalRequestEntity::getLockVersion, request.getLockVersion() + 1));
        if (updated != 1) {
            throw new BusinessException(409, "Approval continuation conflict");
        }
        request.setContinuationAgentRunId(continuationAgentRunId);
        request.setLockVersion(request.getLockVersion() + 1);
    }

    public void transition(
            ApprovalRequestEntity request,
            ApprovalStatus current,
            ApprovalStatus target,
            LocalDateTime transitionTime) {
        if (!current.canTransitionTo(target)) {
            throw new BusinessException(409, "Invalid Approval status transition");
        }
        LambdaUpdateWrapper<ApprovalRequestEntity> update =
                new LambdaUpdateWrapper<ApprovalRequestEntity>()
                        .eq(ApprovalRequestEntity::getApprovalId, request.getApprovalId())
                        .eq(ApprovalRequestEntity::getStatus, current.name())
                        .eq(ApprovalRequestEntity::getLockVersion, request.getLockVersion())
                        .set(ApprovalRequestEntity::getStatus, target.name())
                        .set(ApprovalRequestEntity::getLockVersion, request.getLockVersion() + 1);
        if (target.isTerminal()) {
            update.set(ApprovalRequestEntity::getDecidedAt, transitionTime);
        }
        int updated = requestMapper.update(null, update);
        if (updated != 1) {
            throw new BusinessException(409, "Approval state conflict");
        }
        request.setStatus(target.name());
        request.setLockVersion(request.getLockVersion() + 1);
        if (target.isTerminal()) {
            request.setDecidedAt(transitionTime);
        }
    }

    public ApprovalDecisionEntity createDecision(ApprovalDecisionEntity decision) {
        decisionMapper.insert(decision);
        return decision;
    }
}
