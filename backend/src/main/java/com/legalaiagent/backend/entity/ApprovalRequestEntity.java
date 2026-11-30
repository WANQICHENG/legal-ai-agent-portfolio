package com.legalaiagent.backend.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("approval_requests")
public class ApprovalRequestEntity {
    @TableId(value = "approval_id", type = IdType.INPUT)
    private String approvalId;
    @TableField("conversation_id")
    private String conversationId;
    @TableField("turn_id")
    private String turnId;
    @TableField("finding_id")
    private String findingId;
    @TableField("agent_run_id")
    private String agentRunId;
    @TableField("approval_type")
    private String approvalType;
    @TableField("requested_action")
    private String requestedAction;
    private String status;
    @TableField("requested_by")
    private String requestedBy;
    @TableField("created_at")
    private LocalDateTime createdAt;
    @TableField("expires_at")
    private LocalDateTime expiresAt;
    @TableField("decided_at")
    private LocalDateTime decidedAt;
    @TableField("continuation_agent_run_id")
    private String continuationAgentRunId;
    @TableField("lock_version")
    private Integer lockVersion;
}
