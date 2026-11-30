package com.legalaiagent.backend.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.CreateConversationRequest;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.ConversationService;
import com.legalaiagent.backend.service.CurrentUserService;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClientException;

import java.util.ArrayList;
import java.util.List;

/** UI wiring only: recover owned task configuration, then use the existing create service. */
@RestController
@RequiredArgsConstructor
public class TaskConversationStartController {
    private final CurrentUserService currentUserService;
    private final AnalysisTaskService taskService;
    private final ConversationService conversationService;
    private final AiServiceClient aiServiceClient;
    private final ObjectMapper objectMapper;

    public record CreatedConversation(String conversationId) { }

    @PostMapping("/api/tasks/{taskId}/conversations")
    public ApiResponse<CreatedConversation> create(@PathVariable Long taskId, Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        var task = taskService.get(taskId, userId);
        if (!"SUCCESS".equals(task.getStatus())) {
            throw new BusinessException(409, "Complete the contract review before starting a conversation");
        }
        JsonNode configuration;
        try {
            configuration = objectMapper.readTree(task.getResult()).path("review_configuration");
        } catch (Exception exception) {
            throw unavailableConfiguration();
        }
        String skill = configuration.path("skill_id").asText("");
        String mode = configuration.path("review_mode").asText("");
        JsonNode count = configuration.path("custom_topic_count");
        if (skill.isBlank() || mode.isBlank() || "generic".equals(skill) || "custom".equals(mode)
                || !count.isIntegralNumber() || count.asInt(-1) != 0) {
            // The task stores a count, not the original custom topics. Never silently drop them.
            throw unavailableConfiguration();
        }
        JsonNode dimensions = configuration.path("focus_dimensions");
        if (!dimensions.isArray() || dimensions.size() > 20) throw unavailableConfiguration();
        List<String> focus = new ArrayList<>();
        for (JsonNode dimension : dimensions) {
            if (!dimension.isTextual() || dimension.asText().isBlank() || dimension.asText().length() > 100) {
                throw unavailableConfiguration();
            }
            focus.add(dimension.asText());
        }
        JsonNode metadata;
        try {
            metadata = aiServiceClient.get("/agent/conversation/configuration", userId, JsonNode.class);
        } catch (RestClientException exception) {
            throw new BusinessException(503, "Legal Agent service is temporarily unavailable");
        }
        if (metadata == null || !metadata.path("skill_version").isTextual()
                || metadata.path("skill_version").asText().isBlank()
                || metadata.path("skill_version").asText().length() > 32
                || !contains(metadata.path("skills"), skill) || !contains(metadata.path("review_modes"), mode)) {
            throw unavailableConfiguration();
        }
        var created = conversationService.create(userId, new CreateConversationRequest(
                task.getDocumentId(), taskId, skill, metadata.path("skill_version").asText(),
                mode, focus, List.of()));
        return ApiResponse.success(new CreatedConversation(created.getConversationId()));
    }

    private static boolean contains(JsonNode values, String expected) {
        if (!values.isArray()) return false;
        for (JsonNode value : values) if (value.isTextual() && expected.equals(value.asText())) return true;
        return false;
    }

    private static BusinessException unavailableConfiguration() {
        return new BusinessException(409, "Review configuration cannot be restored for a new conversation");
    }
}
