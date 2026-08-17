package com.legalaiagent.backend.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("documents")
public class DocumentEntity {
    @TableId(type = IdType.AUTO)
    private Long id;
    @TableField("user_id")
    private Long userId;
    private String filename;
    @TableField("document_id")
    private String documentId;
    @TableField("storage_key")
    private String storageKey;
    private String status;
    @TableField("created_at")
    private LocalDateTime createdAt;
}
