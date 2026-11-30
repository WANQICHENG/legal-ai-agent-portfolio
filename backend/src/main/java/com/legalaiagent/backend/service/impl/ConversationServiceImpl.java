package com.legalaiagent.backend.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.conversation.ConversationContext;
import com.legalaiagent.backend.dto.CreateConversationRequest;
import com.legalaiagent.backend.entity.AnalysisTaskEntity;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.entity.ConversationStatus;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.entity.ConversationTurnRole;
import com.legalaiagent.backend.entity.ConversationTurnStatus;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.ConversationMapper;
import com.legalaiagent.backend.mapper.ConversationTurnMapper;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.ConversationService;
import com.legalaiagent.backend.service.DocumentService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class ConversationServiceImpl implements ConversationService {
    private static final int CONTEXT_TURN_LIMIT = 20;

    private final ConversationMapper conversationMapper;
    private final ConversationTurnMapper conversationTurnMapper;
    private final DocumentService documentService;
    private final AnalysisTaskService analysisTaskService;
    private final ObjectMapper objectMapper;

    @Override
    public ConversationEntity create(Long userId, CreateConversationRequest request) {
        Long documentId = request.documentId();
        if (request.taskId() != null) {
            AnalysisTaskEntity task = analysisTaskService.get(request.taskId(), userId);
            if (documentId != null && !Objects.equals(documentId, task.getDocumentId())) {
                throw new BusinessException(400, "Task does not belong to the selected document");
            }
            documentId = task.getDocumentId();
        }
        if (documentId != null) {
            DocumentEntity document = documentService.findOwned(documentId, userId);
            if (document == null) {
                throw new BusinessException(404, "Document not found");
            }
        }

        LocalDateTime now = LocalDateTime.now();
        ConversationEntity conversation = new ConversationEntity();
        conversation.setConversationId(UUID.randomUUID().toString());
        conversation.setUserId(userId);
        conversation.setDocumentId(documentId);
        conversation.setTaskId(request.taskId());
        conversation.setSkillId(request.skillId());
        conversation.setSkillVersion(request.skillVersion());
        conversation.setReviewMode(request.reviewMode());
        conversation.setFocusDimensions(writeList(request.focusDimensions()));
        conversation.setCustomTopics(writeList(request.customTopics()));
        conversation.setStatus(ConversationStatus.ACTIVE.name());
        conversation.setNextSequenceNumber(1);
        conversation.setCreatedAt(now);
        conversation.setUpdatedAt(now);
        conversationMapper.insert(conversation);
        return conversation;
    }

    @Override
    public ConversationEntity get(String conversationId, Long userId) {
        ConversationEntity conversation = conversationMapper.selectOne(
                new LambdaQueryWrapper<ConversationEntity>()
                        .eq(ConversationEntity::getConversationId, conversationId)
                        .eq(ConversationEntity::getUserId, userId)
                        .last("LIMIT 1"));
        if (conversation == null) {
            throw new BusinessException(404, "Conversation not found");
        }
        return conversation;
    }

    @Override
    @Transactional
    public ConversationTurnEntity appendTurn(
            String conversationId,
            Long userId,
            ConversationTurnRole role,
            String message,
            String agentRunId,
            String responseReference,
            ConversationTurnStatus status) {
        ConversationEntity conversation = conversationMapper.selectOwnedForUpdate(
                conversationId, userId);
        if (conversation == null) {
            throw new BusinessException(404, "Conversation not found");
        }
        if (!ConversationStatus.ACTIVE.name().equals(conversation.getStatus())) {
            throw new BusinessException(409, "Conversation is not active");
        }
        Integer sequence = conversation.getNextSequenceNumber();
        LocalDateTime now = LocalDateTime.now();
        int advanced = conversationMapper.advanceSequence(
                conversationId, userId, sequence, now);
        if (advanced != 1) {
            throw new BusinessException(409, "Conversation sequence conflict");
        }

        ConversationTurnEntity turn = new ConversationTurnEntity();
        turn.setTurnId(UUID.randomUUID().toString());
        turn.setConversationId(conversationId);
        turn.setSequenceNumber(sequence);
        turn.setRole(role.name());
        turn.setMessage(message);
        turn.setAgentRunId(agentRunId);
        turn.setResponseReference(responseReference);
        turn.setStatus(status.name());
        turn.setCreatedAt(now);
        conversationTurnMapper.insert(turn);
        return turn;
    }

    @Override
    public List<ConversationTurnEntity> listTurns(String conversationId, Long userId) {
        get(conversationId, userId);
        return conversationTurnMapper.selectList(
                new LambdaQueryWrapper<ConversationTurnEntity>()
                        .eq(ConversationTurnEntity::getConversationId, conversationId)
                        .orderByAsc(ConversationTurnEntity::getSequenceNumber));
    }

    @Override
    public ConversationContext restoreContext(String conversationId, Long userId) {
        ConversationEntity conversation = get(conversationId, userId);
        List<ConversationTurnEntity> turns = listTurns(conversationId, userId);
        int fromIndex = Math.max(0, turns.size() - CONTEXT_TURN_LIMIT);
        List<ConversationTurnEntity> recentTurns = List.copyOf(turns.subList(fromIndex, turns.size()));
        List<String> verifiedReferences = recentTurns.stream()
                .filter(turn -> ConversationTurnRole.ASSISTANT.name().equals(turn.getRole()))
                .filter(turn -> ConversationTurnStatus.COMPLETED.name().equals(turn.getStatus()))
                .map(ConversationTurnEntity::getResponseReference)
                .filter(Objects::nonNull)
                .toList();
        return new ConversationContext(conversation, recentTurns, verifiedReferences);
    }

    @Override
    public void updateTurnStatus(
            String turnId,
            String agentRunId,
            ConversationTurnStatus status) {
        conversationTurnMapper.update(null,
                new LambdaUpdateWrapper<ConversationTurnEntity>()
                        .eq(ConversationTurnEntity::getTurnId, turnId)
                        .eq(ConversationTurnEntity::getAgentRunId, agentRunId)
                        .set(ConversationTurnEntity::getStatus, status.name()));
    }

    @Override
    public ConversationEntity close(String conversationId, Long userId) {
        ConversationEntity conversation = get(conversationId, userId);
        if (ConversationStatus.ARCHIVED.name().equals(conversation.getStatus())) {
            throw new BusinessException(409, "Archived conversation cannot be closed");
        }
        if (!ConversationStatus.COMPLETED.name().equals(conversation.getStatus())) {
            conversationMapper.update(null, new LambdaUpdateWrapper<ConversationEntity>()
                    .eq(ConversationEntity::getConversationId, conversationId)
                    .eq(ConversationEntity::getUserId, userId)
                    .set(ConversationEntity::getStatus, ConversationStatus.COMPLETED.name())
                    .set(ConversationEntity::getUpdatedAt, LocalDateTime.now()));
            conversation.setStatus(ConversationStatus.COMPLETED.name());
        }
        return conversation;
    }

    private String writeList(List<String> values) {
        try {
            return objectMapper.writeValueAsString(values);
        } catch (JsonProcessingException exception) {
            throw new BusinessException(400, "Invalid review configuration");
        }
    }
}
