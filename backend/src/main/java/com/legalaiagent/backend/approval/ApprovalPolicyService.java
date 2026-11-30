package com.legalaiagent.backend.approval;

import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.entity.FindingStatus;
import com.legalaiagent.backend.entity.FindingVerificationStatus;
import com.legalaiagent.backend.exception.BusinessException;
import org.springframework.stereotype.Service;

@Service
public class ApprovalPolicyService {
    public ApprovalPolicyDecision evaluate(
            ApprovalRequestedAction action,
            FindingLedgerEntity finding) {
        return switch (action) {
            case CONFIRM_HIGH_RISK_FINDING -> highRiskPolicy(action, finding);
            case RELEASE_REPORT -> new ApprovalPolicyDecision(
                    ApprovalType.REPORT_RELEASE, action);
            case FURTHER_ANALYSIS -> new ApprovalPolicyDecision(
                    ApprovalType.FURTHER_ANALYSIS_SCOPE, action);
        };
    }

    private ApprovalPolicyDecision highRiskPolicy(
            ApprovalRequestedAction action,
            FindingLedgerEntity finding) {
        if (finding == null
                || !"HIGH".equalsIgnoreCase(finding.getSeverity())
                || !FindingStatus.VERIFIED.name().equals(finding.getStatus())
                || !FindingVerificationStatus.VERIFIED_REPORT.name()
                        .equals(finding.getVerificationStatus())) {
            throw new BusinessException(
                    409,
                    "Approval policy requires a verified HIGH Finding");
        }
        return new ApprovalPolicyDecision(
                ApprovalType.HIGH_RISK_CONFIRMATION,
                action);
    }
}
