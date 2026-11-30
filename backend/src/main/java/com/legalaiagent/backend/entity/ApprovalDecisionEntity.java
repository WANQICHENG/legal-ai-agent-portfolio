package com.legalaiagent.backend.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("approval_decisions")
public class ApprovalDecisionEntity {
    @TableId(value = "decision_id", type = IdType.INPUT)
    private String decisionId;
    @TableField("approval_id")
    private String approvalId;
    @TableField("actor_id")
    private Long actorId;
    private String decision;
    private String comment;
    @TableField("created_at")
    private LocalDateTime createdAt;
}
