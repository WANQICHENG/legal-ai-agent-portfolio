package com.legalaiagent.backend.finding;

import com.fasterxml.jackson.databind.JsonNode;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
import com.legalaiagent.backend.exception.BusinessException;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;

@Component
public class VerifiedReportFindingAdapter {
    public VerifiedFindingResult adapt(
            AiSkillChatResponse response,
            String agentRunId) {
        if (response == null || response.analysis() == null) {
            throw new BusinessException(502, "Verified Agent report is required");
        }
        JsonNode issues = response.analysis().path("issues");
        if (!issues.isArray()) {
            throw new BusinessException(502, "Verified Agent report issues are invalid");
        }
        List<VerifiedFindingItem> findings = new ArrayList<>();
        for (JsonNode issue : issues) {
            String category = requiredText(issue, "risk_category");
            String severity = requiredText(issue, "severity");
            String title = requiredText(issue, "clause");
            List<String> evidenceReferences = evidenceReferences(issue.path("evidence"));
            if (evidenceReferences.isEmpty()) {
                throw new BusinessException(502, "Verified finding has no evidence reference");
            }
            List<String> citationReferences = stringValues(
                    issue.path("legal_citation_ids")).stream()
                    .map(citationId -> agentRunId + ":" + citationId)
                    .toList();
            findings.add(new VerifiedFindingItem(
                    category,
                    severity,
                    title,
                    evidenceReferences,
                    citationReferences));
        }
        return new VerifiedFindingResult(findings);
    }

    private List<String> evidenceReferences(JsonNode evidence) {
        if (!evidence.isArray()) {
            return List.of();
        }
        LinkedHashSet<String> references = new LinkedHashSet<>();
        for (JsonNode item : evidence) {
            String documentId = requiredText(item, "document_id");
            if (!item.path("chunk_index").canConvertToInt()) {
                throw new BusinessException(502, "Verified evidence locator is invalid");
            }
            int chunkIndex = item.path("chunk_index").asInt();
            JsonNode page = item.path("page");
            String pageValue = page.isIntegralNumber()
                    ? Integer.toString(page.asInt())
                    : "none";
            references.add(
                    documentId + "#chunk=" + chunkIndex + "#page=" + pageValue);
        }
        return List.copyOf(references);
    }

    private List<String> stringValues(JsonNode values) {
        if (!values.isArray()) {
            return List.of();
        }
        List<String> result = new ArrayList<>();
        for (JsonNode value : values) {
            if (!value.isTextual() || !StringUtils.hasText(value.asText())) {
                throw new BusinessException(502, "Verified citation reference is invalid");
            }
            result.add(value.asText().trim());
        }
        return List.copyOf(result);
    }

    private String requiredText(JsonNode node, String field) {
        String value = node.path(field).asText("").trim();
        if (!StringUtils.hasText(value)) {
            throw new BusinessException(502, "Verified finding field is missing: " + field);
        }
        return value;
    }
}
