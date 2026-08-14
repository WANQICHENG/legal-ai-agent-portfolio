package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.DocumentRequest;
import com.legalaiagent.backend.dto.DocumentResponse;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/documents")
@RequiredArgsConstructor
public class DocumentController {
    private final DocumentService documentService;
    private final CurrentUserService currentUserService;
    private final AnalysisTaskService analysisTaskService;

    @PostMapping
    public ApiResponse<DocumentResponse> create(
            @Valid @RequestBody DocumentRequest request, Authentication authentication) {
        DocumentEntity entity = new DocumentEntity();
        entity.setFilename(request.getFilename());
        entity.setDocumentId(request.getDocumentId());
        entity.setStatus(request.getStatus());
        return ApiResponse.success(DocumentResponse.from(documentService.create(
                currentUserService.requireUserId(authentication), entity)));
    }

    @GetMapping
    public ApiResponse<List<DocumentResponse>> list(Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        List<DocumentEntity> documents = documentService.list(userId);
        Map<Long, Long> taskIds = analysisTaskService.findLatestTaskIds(
                userId,
                documents.stream().map(DocumentEntity::getId).toList());
        return ApiResponse.success(documents.stream()
                .map(document -> DocumentResponse.from(
                        document,
                        taskIds.get(document.getId())))
                .toList());
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id, Authentication authentication) {
        if (!documentService.delete(id, currentUserService.requireUserId(authentication))) {
            throw new BusinessException(404, "Document not found");
        }
        return ApiResponse.success(null);
    }
}
