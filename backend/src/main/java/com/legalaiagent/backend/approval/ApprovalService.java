package com.legalaiagent.backend.approval;

import com.legalaiagent.backend.entity.ApprovalDecisionEntity;
import com.legalaiagent.backend.entity.ApprovalRequestEntity;
import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.exception.BusinessException;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.time.LocalDateTime;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class ApprovalService {
    private static final long DEFAULT_EXPIRY_MINUTES = 30;

    private final ApprovalRepository repository;
    private final ApprovalPolicyService policyService;
    private final ApprovalConversationCoordinator conversationCoordinator;
    private final ApprovalClock clock;

    @Transactional
    public ApprovalRequestEntity create(CreateApprovalCommand command, Long userId) {
        conversationCoordinator.validateSource(
                command.conversationId(),
                userId,
                command.turnId(),
                command.agentRunId());
        if (repository.findPending(command.conversationId()) != null) {
            throw new BusinessException(409, "Conversation already has a pending Approval");
        }
        FindingLedgerEntity finding = null;
        if (StringUtils.hasText(command.findingId())) {
            finding = conversationCoordinator.findOwnedFinding(
                    command.conversationId(), userId, command.findingId());
        }
        ApprovalPolicyDecision policy = policyService.evaluate(
                command.requestedAction(), finding);
        if (policy.approvalType() == ApprovalType.HIGH_RISK_CONFIRMATION
                && finding == null) {
            throw new BusinessException(400, "High-risk Approval requires a Finding");
        }

        LocalDateTime now = clock.now();
        ApprovalRequestEntity request = new ApprovalRequestEntity();
        request.setApprovalId(UUID.randomUUID().toString());
        request.setConversationId(command.conversationId());
        request.setTurnId(command.turnId());
        request.setFindingId(finding == null ? null : finding.getFindingId());
        request.setAgentRunId(command.agentRunId());
        request.setApprovalType(policy.approvalType().name());
        request.setRequestedAction(policy.requestedAction().name());
        request.setStatus(ApprovalStatus.CREATED.name());
        request.setRequestedBy(ApprovalRequestedBy.SYSTEM_POLICY.name());
        request.setCreatedAt(now);
        request.setExpiresAt(now.plusMinutes(DEFAULT_EXPIRY_MINUTES));
        request.setLockVersion(0);
        repository.create(request);
        repository.transition(request, ApprovalStatus.CREATED, ApprovalStatus.PENDING, now);
        conversationCoordinator.enterWaiting(
                command.conversationId(), userId, request.getApprovalId(), now);
        return request;
    }

    public ApprovalRequestEntity get(String approvalId, Long userId) {
        return repository.getOwned(approvalId, userId);
    }

    @Transactional
    public ApprovalRequestEntity approve(
            String approvalId,
            Long actorId,
            String comment) {
        return decide(approvalId, actorId, ApprovalDecisionType.APPROVE, comment);
    }

    @Transactional
    public ApprovalRequestEntity reject(
            String approvalId,
            Long actorId,
            String comment) {
        return decide(approvalId, actorId, ApprovalDecisionType.REJECT, comment);
    }

    @Transactional
    public ApprovalRequestEntity expire(String approvalId, Long userId) {
        ApprovalRequestEntity request = repository.getOwned(approvalId, userId);
        requirePending(request);
        LocalDateTime now = clock.now();
        if (now.isBefore(request.getExpiresAt())) {
            throw new BusinessException(409, "Approval has not expired");
        }
        completeWithoutHumanDecision(request, userId, ApprovalStatus.EXPIRED, now);
        return request;
    }

    @Transactional
    public ApprovalRequestEntity cancel(String approvalId, Long userId) {
        ApprovalRequestEntity request = repository.getOwned(approvalId, userId);
        ApprovalStatus current = ApprovalStatus.valueOf(request.getStatus());
        LocalDateTime now = clock.now();
        if (current == ApprovalStatus.PENDING) {
            completeWithoutHumanDecision(request, userId, ApprovalStatus.CANCELLED, now);
        } else if (current == ApprovalStatus.CREATED) {
            repository.transition(request, current, ApprovalStatus.CANCELLED, now);
        } else {
            throw alreadyDecided();
        }
        return request;
    }

    private ApprovalRequestEntity decide(
            String approvalId,
            Long actorId,
            ApprovalDecisionType decision,
            String comment) {
        ApprovalRequestEntity request = repository.getOwned(approvalId, actorId);
        requirePending(request);
        LocalDateTime now = clock.now();
        if (!now.isBefore(request.getExpiresAt())) {
            completeWithoutHumanDecision(request, actorId, ApprovalStatus.EXPIRED, now);
            return request;
        }
        ApprovalStatus target = decision == ApprovalDecisionType.APPROVE
                ? ApprovalStatus.APPROVED
                : ApprovalStatus.REJECTED;
        repository.transition(request, ApprovalStatus.PENDING, target, now);
        repository.createDecision(newDecision(request, actorId, decision, comment, now));
        conversationCoordinator.leaveWaiting(
                request.getConversationId(), actorId, request.getApprovalId(), target, now);
        return request;
    }

    private void completeWithoutHumanDecision(
            ApprovalRequestEntity request,
            Long userId,
            ApprovalStatus target,
            LocalDateTime now) {
        repository.transition(request, ApprovalStatus.PENDING, target, now);
        conversationCoordinator.leaveWaiting(
                request.getConversationId(), userId, request.getApprovalId(), target, now);
    }

    private ApprovalDecisionEntity newDecision(
            ApprovalRequestEntity request,
            Long actorId,
            ApprovalDecisionType decision,
            String comment,
            LocalDateTime now) {
        ApprovalDecisionEntity entity = new ApprovalDecisionEntity();
        entity.setDecisionId(UUID.randomUUID().toString());
        entity.setApprovalId(request.getApprovalId());
        entity.setActorId(actorId);
        entity.setDecision(decision.name());
        entity.setComment(normalizeComment(comment));
        entity.setCreatedAt(now);
        return entity;
    }

    private String normalizeComment(String comment) {
        if (!StringUtils.hasText(comment)) {
            return null;
        }
        String normalized = comment.trim();
        if (normalized.length() > 500) {
            throw new BusinessException(400, "Approval comment is too long");
        }
        return normalized;
    }

    private void requirePending(ApprovalRequestEntity request) {
        if (!ApprovalStatus.PENDING.name().equals(request.getStatus())) {
            throw alreadyDecided();
        }
    }

    private BusinessException alreadyDecided() {
        return new BusinessException(409, "APPROVAL_ALREADY_DECIDED");
    }
}
