package com.legalaiagent.backend.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.mapper.ConversationMapper;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import java.time.LocalDateTime;
import java.util.List;

/** Read-only UI discovery. Does not create, restore, or execute conversations. */
@RestController
@RequiredArgsConstructor
public class TaskConversationQueryController {
    private final CurrentUserService currentUserService;
    private final AnalysisTaskService analysisTaskService;
    private final ConversationMapper conversationMapper;

    public record ConversationSummary(String conversationId, String status, LocalDateTime updatedAt) { }

    @GetMapping("/api/tasks/{taskId}/conversations")
    public ApiResponse<List<ConversationSummary>> list(@PathVariable Long taskId, Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        analysisTaskService.get(taskId, userId);
        var rows = conversationMapper.selectList(new LambdaQueryWrapper<ConversationEntity>()
                .select(ConversationEntity::getConversationId, ConversationEntity::getStatus, ConversationEntity::getUpdatedAt)
                .eq(ConversationEntity::getUserId, userId)
                .eq(ConversationEntity::getTaskId, taskId)
                .orderByDesc(ConversationEntity::getUpdatedAt)
                .last("LIMIT 20"));
        return ApiResponse.success(rows.stream().map(row -> new ConversationSummary(
                row.getConversationId(), row.getStatus(), row.getUpdatedAt())).toList());
    }
}
