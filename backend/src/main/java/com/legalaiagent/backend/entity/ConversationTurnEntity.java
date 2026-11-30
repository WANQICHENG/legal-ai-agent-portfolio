package com.legalaiagent.backend.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("conversation_turns")
public class ConversationTurnEntity {
    @TableId(value = "turn_id", type = IdType.INPUT)
    private String turnId;
    @TableField("conversation_id")
    private String conversationId;
    @TableField("sequence_number")
    private Integer sequenceNumber;
    private String role;
    private String message;
    @TableField("agent_run_id")
    private String agentRunId;
    @TableField("response_reference")
    private String responseReference;
    private String status;
    @TableField("created_at")
    private LocalDateTime createdAt;
}
