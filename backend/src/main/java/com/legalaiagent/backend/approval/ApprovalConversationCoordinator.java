package com.legalaiagent.backend.approval;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.entity.ConversationStatus;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.entity.ConversationTurnRole;
import com.legalaiagent.backend.entity.ConversationTurnStatus;
import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.finding.FindingRepository;
import com.legalaiagent.backend.mapper.ConversationMapper;
import com.legalaiagent.backend.mapper.ConversationTurnMapper;
import com.legalaiagent.backend.service.ConversationService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.time.LocalDateTime;
import java.util.UUID;

@Component
@RequiredArgsConstructor
public class ApprovalConversationCoordinator {
    private final ConversationService conversationService;
    private final FindingRepository findingRepository;
    private final ConversationMapper conversationMapper;
    private final ConversationTurnMapper turnMapper;

    public void validateSource(
            String conversationId,
            Long userId,
            String turnId,
            String agentRunId) {
        conversationService.get(conversationId, userId);
        ConversationTurnEntity turn = turnMapper.selectOne(
                new LambdaQueryWrapper<ConversationTurnEntity>()
                        .eq(ConversationTurnEntity::getTurnId, turnId)
                        .eq(ConversationTurnEntity::getConversationId, conversationId)
                        .eq(ConversationTurnEntity::getAgentRunId, agentRunId)
                        .last("LIMIT 1"));
        if (turn == null) {
            throw new BusinessException(404, "Approval source Turn not found");
        }
    }

    public FindingLedgerEntity findOwnedFinding(
            String conversationId,
            Long userId,
            String findingId) {
        conversationService.get(conversationId, userId);
        return findingRepository.get(findingId, conversationId);
    }

    public void enterWaiting(
            String conversationId,
            Long userId,
            String approvalId,
            LocalDateTime now) {
        transitionConversation(
                conversationId,
                userId,
                ConversationStatus.ACTIVE,
                ConversationStatus.WAITING_APPROVAL,
                now);
        appendEvent(conversationId, userId, approvalId, "APPROVAL_REQUESTED", now);
    }

    public void leaveWaiting(
            String conversationId,
            Long userId,
            String approvalId,
            ApprovalStatus target,
            LocalDateTime now) {
        transitionConversation(
                conversationId,
                userId,
                ConversationStatus.WAITING_APPROVAL,
                ConversationStatus.ACTIVE,
                now);
        appendEvent(
                conversationId,
                userId,
                approvalId,
                "APPROVAL_" + target.name(),
                now);
    }

    private void transitionConversation(
            String conversationId,
            Long userId,
            ConversationStatus current,
            ConversationStatus target,
            LocalDateTime now) {
        int updated = conversationMapper.update(
                null,
                new LambdaUpdateWrapper<ConversationEntity>()
                        .eq(ConversationEntity::getConversationId, conversationId)
                        .eq(ConversationEntity::getUserId, userId)
                        .eq(ConversationEntity::getStatus, current.name())
                        .set(ConversationEntity::getStatus, target.name())
                        .set(ConversationEntity::getUpdatedAt, now));
        if (updated != 1) {
            throw new BusinessException(409, "Conversation Approval state conflict");
        }
    }

    private void appendEvent(
            String conversationId,
            Long userId,
            String approvalId,
            String eventCode,
            LocalDateTime now) {
        ConversationEntity conversation = conversationMapper.selectOwnedForUpdate(
                conversationId, userId);
        if (conversation == null) {
            throw new BusinessException(404, "Conversation not found");
        }
        Integer sequence = conversation.getNextSequenceNumber();
        if (conversationMapper.advanceSequence(
                conversationId, userId, sequence, now) != 1) {
            throw new BusinessException(409, "Conversation sequence conflict");
        }
        ConversationTurnEntity event = new ConversationTurnEntity();
        event.setTurnId(UUID.randomUUID().toString());
        event.setConversationId(conversationId);
        event.setSequenceNumber(sequence);
        event.setRole(ConversationTurnRole.SYSTEM_EVENT.name());
        event.setMessage(eventCode);
        event.setAgentRunId(null);
        event.setResponseReference("approval:" + approvalId);
        event.setStatus(ConversationTurnStatus.COMPLETED.name());
        event.setCreatedAt(now);
        turnMapper.insert(event);
    }
}
