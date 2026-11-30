package com.legalaiagent.backend.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.CurrentUserService;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/review-options")
@RequiredArgsConstructor
public class ReviewOptionsController {
    private final CurrentUserService currentUserService;
    private final AiServiceClient aiServiceClient;

    @GetMapping
    public ApiResponse<JsonNode> list(Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(aiServiceClient.get(
                "/agent/skill/review-options",
                userId,
                JsonNode.class));
    }
}
