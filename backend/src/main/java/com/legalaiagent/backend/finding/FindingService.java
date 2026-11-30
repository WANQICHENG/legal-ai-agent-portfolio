package com.legalaiagent.backend.finding;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.entity.ConversationTurnRole;
import com.legalaiagent.backend.entity.ConversationTurnStatus;
import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.entity.FindingStatus;
import com.legalaiagent.backend.entity.FindingVerificationStatus;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.ConversationService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.List;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class FindingService {
    private final FindingRepository findingRepository;
    private final ConversationService conversationService;
    private final ObjectMapper objectMapper;

    @Transactional
    public ConversationTurnEntity persistVerifiedResult(
            String conversationId,
            Long userId,
            String finalAssistantMessage,
            String agentRunId,
            String responseReference,
            VerifiedFindingResult result) {
        ConversationTurnEntity assistantTurn = conversationService.appendTurn(
                conversationId,
                userId,
                ConversationTurnRole.ASSISTANT,
                finalAssistantMessage,
                agentRunId,
                responseReference,
                ConversationTurnStatus.COMPLETED);
        for (VerifiedFindingItem item : result.findings()) {
            findingRepository.create(newFinding(
                    conversationId,
                    assistantTurn.getTurnId(),
                    agentRunId,
                    item));
        }
        return assistantTurn;
    }

    public List<FindingLedgerEntity> listVerified(
            String conversationId,
            Long userId) {
        conversationService.get(conversationId, userId);
        return findingRepository.listVerified(conversationId);
    }

    public FindingLedgerEntity updateStatus(
            String findingId,
            String conversationId,
            Long userId,
            FindingStatus target) {
        conversationService.get(conversationId, userId);
        FindingLedgerEntity finding = findingRepository.get(findingId, conversationId);
        FindingStatus current = FindingStatus.valueOf(finding.getStatus());
        if (!current.canTransitionTo(target)) {
            throw new BusinessException(409, "Invalid Finding status transition");
        }
        findingRepository.updateStatus(findingId, conversationId, current, target);
        finding.setStatus(target.name());
        return finding;
    }

    public String summary(FindingLedgerEntity finding) {
        return finding.getRiskCategory()
                + " (" + finding.getSeverity() + ") [" + finding.getStatus() + "]";
    }

    private FindingLedgerEntity newFinding(
            String conversationId,
            String sourceTurnId,
            String agentRunId,
            VerifiedFindingItem item) {
        LocalDateTime now = LocalDateTime.now();
        FindingLedgerEntity finding = new FindingLedgerEntity();
        finding.setFindingId(UUID.randomUUID().toString());
        finding.setConversationId(conversationId);
        finding.setSourceTurnId(sourceTurnId);
        finding.setAgentRunId(agentRunId);
        finding.setRiskCategory(item.riskCategory());
        finding.setSeverity(item.severity());
        finding.setTitle(item.title());
        finding.setStatus(FindingStatus.VERIFIED.name());
        finding.setEvidenceIds(writeList(item.evidenceReferences()));
        finding.setLegalCitationIds(writeList(item.legalCitationReferences()));
        finding.setVerificationStatus(FindingVerificationStatus.VERIFIED_REPORT.name());
        finding.setCreatedAt(now);
        finding.setUpdatedAt(now);
        return finding;
    }

    private String writeList(List<String> values) {
        try {
            return objectMapper.writeValueAsString(values);
        } catch (JsonProcessingException exception) {
            throw new BusinessException(500, "Unable to persist Finding references");
        }
    }
}
