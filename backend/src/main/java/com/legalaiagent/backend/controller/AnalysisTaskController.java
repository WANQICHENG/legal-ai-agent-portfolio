package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.AnalysisTaskResponse;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tasks")
@RequiredArgsConstructor
public class AnalysisTaskController {
    private final AnalysisTaskService analysisTaskService;
    private final CurrentUserService currentUserService;

    @GetMapping("/{id}")
    public ApiResponse<AnalysisTaskResponse> get(@PathVariable Long id, Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        return ApiResponse.success(AnalysisTaskResponse.from(analysisTaskService.get(id, userId)));
    }
}
