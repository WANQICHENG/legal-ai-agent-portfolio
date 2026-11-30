package com.legalaiagent.backend.finding;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.exception.BusinessException;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.util.List;

@Component
@RequiredArgsConstructor
public class FindingMemoryBuilder {
    private static final TypeReference<List<String>> STRING_LIST = new TypeReference<>() { };

    private final FindingRepository findingRepository;
    private final ObjectMapper objectMapper;

    public FindingMemoryContext build(String conversationId) {
        return new FindingMemoryContext(
                findingRepository.listVerified(conversationId).stream()
                        .map(this::toMemoryItem)
                        .toList());
    }

    private FindingMemoryItem toMemoryItem(FindingLedgerEntity finding) {
        return new FindingMemoryItem(
                finding.getFindingId(),
                finding.getRiskCategory(),
                finding.getSeverity(),
                finding.getStatus(),
                readList(finding.getEvidenceIds()),
                readList(finding.getLegalCitationIds()));
    }

    private List<String> readList(String value) {
        try {
            return objectMapper.readValue(value, STRING_LIST);
        } catch (JsonProcessingException exception) {
            throw new BusinessException(500, "Finding references are invalid");
        }
    }
}
