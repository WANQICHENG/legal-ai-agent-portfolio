package com.legalaiagent.backend.approval;

import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.entity.FindingStatus;
import com.legalaiagent.backend.entity.FindingVerificationStatus;
import com.legalaiagent.backend.exception.BusinessException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ApprovalPolicyServiceTest {
    private final ApprovalPolicyService service = new ApprovalPolicyService();

    @Test
    void verifiedHighFindingRequiresHighRiskApproval() {
        ApprovalPolicyDecision decision = service.evaluate(
                ApprovalRequestedAction.CONFIRM_HIGH_RISK_FINDING,
                finding("HIGH"));

        assertEquals(ApprovalType.HIGH_RISK_CONFIRMATION, decision.approvalType());
    }

    @Test
    void lowerSeverityCannotForgeHighRiskApproval() {
        assertThrows(
                BusinessException.class,
                () -> service.evaluate(
                        ApprovalRequestedAction.CONFIRM_HIGH_RISK_FINDING,
                        finding("MEDIUM")));
    }

    @Test
    void releaseAndFurtherAnalysisUseTypedPolicies() {
        assertEquals(
                ApprovalType.REPORT_RELEASE,
                service.evaluate(ApprovalRequestedAction.RELEASE_REPORT, null)
                        .approvalType());
        assertEquals(
                ApprovalType.FURTHER_ANALYSIS_SCOPE,
                service.evaluate(ApprovalRequestedAction.FURTHER_ANALYSIS, null)
                        .approvalType());
    }

    private FindingLedgerEntity finding(String severity) {
        FindingLedgerEntity finding = new FindingLedgerEntity();
        finding.setFindingId("finding-1");
        finding.setSeverity(severity);
        finding.setStatus(FindingStatus.VERIFIED.name());
        finding.setVerificationStatus(FindingVerificationStatus.VERIFIED_REPORT.name());
        return finding;
    }
}
