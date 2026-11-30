package com.legalaiagent.backend.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("finding_ledger")
public class FindingLedgerEntity {
    @TableId(value = "finding_id", type = IdType.INPUT)
    private String findingId;
    @TableField("conversation_id")
    private String conversationId;
    @TableField("source_turn_id")
    private String sourceTurnId;
    @TableField("agent_run_id")
    private String agentRunId;
    @TableField("risk_category")
    private String riskCategory;
    private String severity;
    private String title;
    private String status;
    @TableField("evidence_ids")
    private String evidenceIds;
    @TableField("legal_citation_ids")
    private String legalCitationIds;
    @TableField("verification_status")
    private String verificationStatus;
    @TableField("created_at")
    private LocalDateTime createdAt;
    @TableField("updated_at")
    private LocalDateTime updatedAt;
}
