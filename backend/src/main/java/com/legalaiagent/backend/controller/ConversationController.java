package com.legalaiagent.backend.controller;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.ConversationMessageRequest;
import com.legalaiagent.backend.dto.ConversationMessageResponse;
import com.legalaiagent.backend.dto.ConversationResponse;
import com.legalaiagent.backend.dto.ConversationTurnResponse;
import com.legalaiagent.backend.dto.CreateConversationRequest;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.ConversationRuntimeService;
import com.legalaiagent.backend.service.ConversationService;
import com.legalaiagent.backend.service.CurrentUserService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/conversations")
@RequiredArgsConstructor
public class ConversationController {
    private static final TypeReference<List<String>> STRING_LIST = new TypeReference<>() { };

    private final CurrentUserService currentUserService;
    private final ConversationService conversationService;
    private final ConversationRuntimeService conversationRuntimeService;
    private final ObjectMapper objectMapper;

    @PostMapping
    public ApiResponse<ConversationResponse> create(
            @Valid @RequestBody CreateConversationRequest request,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(toResponse(conversationService.create(userId, request)));
    }

    @GetMapping("/{id}")
    public ApiResponse<ConversationResponse> get(
            @PathVariable String id,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(toResponse(conversationService.get(id, userId)));
    }

    @PostMapping("/{id}/messages")
    public ApiResponse<ConversationMessageResponse> sendMessage(
            @PathVariable String id,
            @Valid @RequestBody ConversationMessageRequest request,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(conversationRuntimeService.sendMessage(
                id, userId, request.message()));
    }

    @PostMapping("/{id}/follow-up")
    public ApiResponse<com.legalaiagent.backend.dto.FollowUpMessageResponse> followUp(
            @PathVariable String id,
            @Valid @RequestBody com.legalaiagent.backend.dto.FollowUpMessageRequest request,
            Authentication authentication) {
        return ApiResponse.success(conversationRuntimeService.sendFollowUp(
                id, currentUserService.requireUserId(authentication), request));
    }

    @GetMapping("/{id}/messages")
    public ApiResponse<List<ConversationTurnResponse>> listMessages(
            @PathVariable String id,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(conversationService.listTurns(id, userId).stream()
                .map(ConversationTurnResponse::from)
                .toList());
    }

    @PostMapping("/{id}/close")
    public ApiResponse<ConversationResponse> close(
            @PathVariable String id,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(toResponse(conversationService.close(id, userId)));
    }

    private ConversationResponse toResponse(ConversationEntity conversation) {
        List<String> focusDimensions;
        int customTopicCount;
        try {
            focusDimensions = objectMapper.readValue(
                    conversation.getFocusDimensions(), STRING_LIST);
            customTopicCount = objectMapper.readValue(
                    conversation.getCustomTopics(), STRING_LIST).size();
        } catch (JsonProcessingException exception) {
            throw new BusinessException(500, "Conversation review configuration is invalid");
        }
        return new ConversationResponse(
                conversation.getConversationId(),
                conversation.getDocumentId(),
                conversation.getTaskId(),
                conversation.getSkillId(),
                conversation.getSkillVersion(),
                conversation.getReviewMode(),
                focusDimensions,
                customTopicCount,
                conversation.getStatus(),
                conversation.getCreatedAt(),
                conversation.getUpdatedAt());
    }
}
