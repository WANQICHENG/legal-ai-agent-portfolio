package com.legalaiagent.backend.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("conversations")
public class ConversationEntity {
    @TableId(value = "conversation_id", type = IdType.INPUT)
    private String conversationId;
    @TableField("user_id")
    private Long userId;
    @TableField("document_id")
    private Long documentId;
    @TableField("task_id")
    private Long taskId;
    @TableField("skill_id")
    private String skillId;
    @TableField("skill_version")
    private String skillVersion;
    @TableField("review_mode")
    private String reviewMode;
    @TableField("focus_dimensions")
    private String focusDimensions;
    @TableField("custom_topics")
    private String customTopics;
    private String status;
    @TableField("next_sequence_number")
    private Integer nextSequenceNumber;
    @TableField("created_at")
    private LocalDateTime createdAt;
    @TableField("updated_at")
    private LocalDateTime updatedAt;
}
