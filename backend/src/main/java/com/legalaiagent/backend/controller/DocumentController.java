package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.DocumentRequest;
import com.legalaiagent.backend.dto.DocumentResponse;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentService;
import com.legalaiagent.backend.storage.DocumentStorage;
import com.legalaiagent.backend.storage.DocumentStorageException;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.MediaTypeFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;

@Slf4j
@RestController
@RequestMapping("/api/documents")
@RequiredArgsConstructor
public class DocumentController {
    private final DocumentService documentService;
    private final CurrentUserService currentUserService;
    private final AnalysisTaskService analysisTaskService;
    private final DocumentStorage documentStorage;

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

    @GetMapping("/{id}/content")
    public ResponseEntity<Resource> content(
            @PathVariable Long id,
            Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        DocumentEntity document = documentService.findOwned(id, userId);
        if (document == null) {
            throw new BusinessException(404, "Document not found");
        }
        if (!StringUtils.hasText(document.getStorageKey())) {
            throw new BusinessException(404, "Original document unavailable");
        }

        Resource resource;
        try {
            resource = documentStorage.load(document.getStorageKey());
        } catch (DocumentStorageException exception) {
            throw new BusinessException(404, "Original document unavailable");
        }

        MediaType contentType = MediaTypeFactory.getMediaType(document.getFilename())
                .orElse(MediaType.APPLICATION_OCTET_STREAM);
        ContentDisposition disposition = ContentDisposition.inline()
                .filename(document.getFilename(), StandardCharsets.UTF_8)
                .build();
        return ResponseEntity.ok()
                .contentType(contentType)
                .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
                .body(resource);
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id, Authentication authentication) {
        Long userId = currentUserService.requireUserId(authentication);
        DocumentEntity document = documentService.findOwned(id, userId);
        if (document == null || !documentService.delete(id, userId)) {
            throw new BusinessException(404, "Document not found");
        }
        if (StringUtils.hasText(document.getStorageKey())) {
            try {
                documentStorage.delete(document.getStorageKey());
            } catch (DocumentStorageException exception) {
                log.warn(
                        "Document row deleted but original file cleanup failed (documentId={})",
                        id);
            }
        }
        return ApiResponse.success(null);
    }
}
