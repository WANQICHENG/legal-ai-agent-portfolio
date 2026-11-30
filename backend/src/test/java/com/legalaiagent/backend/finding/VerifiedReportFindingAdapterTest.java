package com.legalaiagent.backend.finding;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

class VerifiedReportFindingAdapterTest {
    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void extractsOnlyVerifiedFindingFieldsAndScopedReferences() throws Exception {
        String secretEvidenceQuote = "不得进入 Finding Ledger 的完整合同证据原文";
        AiSkillChatResponse response = new AiSkillChatResponse(
                "commercial-legal.review",
                objectMapper.readTree("""
                        {
                          "summary": "verified",
                          "risk_level": "high",
                          "issues": [{
                            "clause": "付款条款",
                            "risk": "reasoner explanation must not persist",
                            "severity": "high",
                            "evidence": [{
                              "document_id": "doc-1",
                              "filename": "contract.pdf",
                              "page": 2,
                              "chunk_index": 7,
                              "quote": "%s"
                            }],
                            "suggestion": "model recommendation must not enter memory",
                            "risk_category": "PAYMENT_RISK",
                            "requires_legal_evidence": true,
                            "legal_citation_ids": ["LC1"]
                          }],
                          "recommendations": [],
                          "sources": []
                        }
                        """.formatted(secretEvidenceQuote)),
                List.of());

        VerifiedFindingResult result = new VerifiedReportFindingAdapter()
                .adapt(response, "run-verified-1");

        assertEquals(1, result.findings().size());
        VerifiedFindingItem finding = result.findings().getFirst();
        assertEquals("PAYMENT_RISK", finding.riskCategory());
        assertEquals("high", finding.severity());
        assertEquals("付款条款", finding.title());
        assertEquals(List.of("doc-1#chunk=7#page=2"), finding.evidenceReferences());
        assertEquals(List.of("run-verified-1:LC1"), finding.legalCitationReferences());
        assertFalse(finding.toString().contains(secretEvidenceQuote));
        assertFalse(finding.toString().contains("reasoner explanation"));
        assertFalse(finding.toString().contains("model recommendation"));
    }
}
