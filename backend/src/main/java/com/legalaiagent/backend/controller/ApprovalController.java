package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.approval.ApprovalDecisionType;
import com.legalaiagent.backend.approval.ApprovalService;
import com.legalaiagent.backend.approval.CreateApprovalCommand;
import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.ApprovalDecisionRequest;
import com.legalaiagent.backend.dto.ApprovalResponse;
import com.legalaiagent.backend.dto.CreateApprovalRequest;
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

@RestController
@RequestMapping("/api")
@RequiredArgsConstructor
public class ApprovalController {
    private final CurrentUserService currentUserService;
    private final ApprovalService approvalService;

    @PostMapping("/conversations/{conversationId}/approvals")
    public ApiResponse<ApprovalResponse> create(
            @PathVariable String conversationId,
            @Valid @RequestBody CreateApprovalRequest request,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(ApprovalResponse.from(approvalService.create(
                new CreateApprovalCommand(
                        conversationId,
                        request.turnId(),
                        request.findingId(),
                        request.agentRunId(),
                        request.requestedAction()),
                userId)));
    }

    @GetMapping("/approvals/{approvalId}")
    public ApiResponse<ApprovalResponse> get(
            @PathVariable String approvalId,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(ApprovalResponse.from(
                approvalService.get(approvalId, userId)));
    }

    @PostMapping("/approvals/{approvalId}/decision")
    public ApiResponse<ApprovalResponse> decide(
            @PathVariable String approvalId,
            @Valid @RequestBody ApprovalDecisionRequest request,
            Authentication authentication) {
        Long actorId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(ApprovalResponse.from(
                request.decision() == ApprovalDecisionType.APPROVE
                        ? approvalService.approve(approvalId, actorId, request.comment())
                        : approvalService.reject(approvalId, actorId, request.comment())));
    }
}
