package com.legalaiagent.backend.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.ReviewConfigurationRequest;
import com.legalaiagent.backend.dto.ReviewTypeSelectionRequest;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.CurrentUserService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import java.util.Map;

@RestController
@RequestMapping("/api/review-types")
@RequiredArgsConstructor
public class ReviewTypeController {
    private final CurrentUserService currentUserService;
    private final AiServiceClient aiServiceClient;

    @GetMapping
    public ApiResponse<JsonNode> list(Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        try {
            JsonNode result = aiServiceClient.get("/agent/skill/review-types", userId, JsonNode.class);
            if (result == null || !result.isArray()) throw unavailable();
            return ApiResponse.success(result);
        } catch (RestClientException exception) {
            throw unavailable();
        }
    }

    @PostMapping("/{reviewTypeId}/selection")
    public ApiResponse<ReviewConfigurationRequest> select(
            @PathVariable String reviewTypeId,
            @Valid @RequestBody ReviewTypeSelectionRequest request,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        // Bound the path segment; semantic validation uses the AI Skill resolver.
        if (!reviewTypeId.matches("[a-z][a-z0-9_]{0,99}")) {
            throw new BusinessException(400, "Invalid review type");
        }
        try {
            ReviewConfigurationRequest result = aiServiceClient.post(
                    "/agent/skill/review-types/" + reviewTypeId + "/selection", userId,
                    Map.of("review_mode", request.reviewMode(), "focus_dimensions", request.focusDimensions()),
                    ReviewConfigurationRequest.class);
            if (result == null) throw unavailable();
            return ApiResponse.success(result);
        } catch (RestClientResponseException exception) {
            if (exception.getStatusCode().value() == 400 || exception.getStatusCode().value() == 422) {
                throw new BusinessException(400, "Invalid review type, mode, or focus dimensions");
            }
            throw unavailable();
        } catch (RestClientException exception) {
            throw unavailable();
        }
    }

    private BusinessException unavailable() {
        return new BusinessException(502, "Review configuration service unavailable");
    }
}
