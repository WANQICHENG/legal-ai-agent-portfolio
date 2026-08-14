package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.DocumentUploadTaskResponse;
import com.legalaiagent.backend.entity.AnalysisTaskEntity;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentAnalysisProcessor;
import com.legalaiagent.backend.service.DocumentService;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.util.Set;
import java.util.UUID;

@RestController
@RequestMapping("/api/documents")
@RequiredArgsConstructor
public class DocumentUploadController {
    private static final String CONTRACT_REVIEW_SKILL = "commercial-legal.review";
    private static final Set<String> SUPPORTED_EXTENSIONS = Set.of(".pdf", ".txt");

    private final CurrentUserService currentUserService;
    private final DocumentService documentService;
    private final AnalysisTaskService analysisTaskService;
    private final DocumentAnalysisProcessor documentAnalysisProcessor;

    @PostMapping("/upload")
    public ApiResponse<DocumentUploadTaskResponse> upload(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "skill", defaultValue = CONTRACT_REVIEW_SKILL) String skillName,
            Authentication authentication) {
        validate(file, skillName);
        Long userId = currentUserService.requireUserId(authentication);
        String vectorDocumentId = UUID.randomUUID().toString();

        DocumentEntity document = new DocumentEntity();
        document.setFilename(file.getOriginalFilename());
        document.setDocumentId(vectorDocumentId);
        document.setStatus("PENDING");
        DocumentEntity savedDocument = documentService.create(userId, document);
        AnalysisTaskEntity task = analysisTaskService.create(userId, savedDocument.getId(), skillName);

        try {
            documentAnalysisProcessor.process(
                    task.getId(), userId, savedDocument.getId(), vectorDocumentId,
                    savedDocument.getFilename(), file.getBytes(), skillName);
        } catch (IOException exception) {
            analysisTaskService.markFailed(task.getId(), userId, "Unable to read uploaded file");
            documentService.updateStatus(savedDocument.getId(), userId, "FAILED");
            throw new BusinessException(400, "Unable to read uploaded file");
        }

        return ApiResponse.success(new DocumentUploadTaskResponse(
                savedDocument.getId(), vectorDocumentId, task.getId(), task.getStatus()));
    }

    private void validate(MultipartFile file, String skillName) {
        if (file.isEmpty() || file.getOriginalFilename() == null) {
            throw new BusinessException(400, "File is required");
        }
        String filename = file.getOriginalFilename().toLowerCase();
        if (SUPPORTED_EXTENSIONS.stream().noneMatch(filename::endsWith)) {
            throw new BusinessException(400, "Only .txt and .pdf files are supported");
        }
        if (!CONTRACT_REVIEW_SKILL.equals(skillName)) {
            throw new BusinessException(400, "Unsupported analysis skill");
        }
    }
}
