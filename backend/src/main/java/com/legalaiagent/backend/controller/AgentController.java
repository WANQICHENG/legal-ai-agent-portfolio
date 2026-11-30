package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.AgentChatRequest;
import com.legalaiagent.backend.dto.AiSkillChatResponse;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.core.Authentication;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClientException;

import java.util.Map;

@Slf4j
@RestController
@RequestMapping("/api/documents")
@RequiredArgsConstructor
public class AgentController {
    private static final String CONTRACT_REVIEW_SKILL = "commercial-legal.review";
    private static final int AGENT_TOP_K = 5;

    private final CurrentUserService currentUserService;
    private final DocumentService documentService;
    private final AiServiceClient aiServiceClient;

    @PostMapping("/{id}/agent")
    public ApiResponse<AiSkillChatResponse> ask(
            @PathVariable Long id,
            @Valid @RequestBody AgentChatRequest request,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        DocumentEntity document = documentService.findOwned(id, userId);
        if (document == null || !StringUtils.hasText(document.getDocumentId())) {
            throw new BusinessException(404, "Document not found");
        }

        Map<String, Object> internalRequest = Map.of(
                "skill", CONTRACT_REVIEW_SKILL,
                "question", request.question(),
                "top_k", AGENT_TOP_K,
                "context", Map.of("document_id", document.getDocumentId()));

        try {
            AiSkillChatResponse response = aiServiceClient.post(
                    "/agent/skill/chat",
                    userId,
                    internalRequest,
                    AiSkillChatResponse.class);
            if (response == null || response.analysis() == null) {
                throw new BusinessException(502, "Agent service returned an invalid response");
            }
            return ApiResponse.success(response);
        } catch (BusinessException exception) {
            throw exception;
        } catch (RestClientException exception) {
            log.warn("Agent service request failed (userId={}, documentId={})", userId, id);
            throw new BusinessException(502, "Agent service is temporarily unavailable");
        }
    }
}
