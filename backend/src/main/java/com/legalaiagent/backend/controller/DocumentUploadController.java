package com.legalaiagent.backend.controller;

import com.legalaiagent.backend.common.ApiResponse;
import com.legalaiagent.backend.dto.DocumentUploadTaskResponse;
import com.legalaiagent.backend.dto.ReviewConfigurationRequest;
import com.legalaiagent.backend.entity.AnalysisTaskEntity;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentAnalysisProcessor;
import com.legalaiagent.backend.service.DocumentService;
import com.legalaiagent.backend.storage.DocumentStorage;
import com.legalaiagent.backend.storage.DocumentStorageException;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;
import java.util.UUID;

@Slf4j
@RestController
@RequestMapping("/api/documents")
@RequiredArgsConstructor
public class DocumentUploadController {
    private static final String CONTRACT_REVIEW_SKILL = "commercial-legal.review";
    private static final Set<String> SUPPORTED_EXTENSIONS = Set.of(".pdf", ".txt");
    private static final Set<String> SUPPORTED_SCENE_SKILLS = Set.of(
            "generic",
            "saas_contract_review",
            "nda_review",
            "service_agreement_review");
    private static final Set<String> SUPPORTED_REVIEW_MODES = Set.of(
            "comprehensive", "party_a", "party_b", "clause_focused", "custom");
    private static final Pattern IDENTIFIER = Pattern.compile(
            "^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$");

    private final CurrentUserService currentUserService;
    private final DocumentService documentService;
    private final AnalysisTaskService analysisTaskService;
    private final DocumentAnalysisProcessor documentAnalysisProcessor;
    private final DocumentStorage documentStorage;

    @PostMapping("/upload")
    public ApiResponse<DocumentUploadTaskResponse> upload(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "skill", defaultValue = CONTRACT_REVIEW_SKILL) String skillName,
            @RequestParam(value = "skillId", defaultValue = "generic") String skillId,
            @RequestParam(value = "reviewMode", defaultValue = "comprehensive") String reviewMode,
            @RequestParam(value = "focusDimensions", required = false)
            List<String> focusDimensions,
            @RequestParam(value = "customTopics", required = false)
            List<String> customTopics,
            Authentication authentication) {
        ReviewConfigurationRequest reviewConfiguration =
                new ReviewConfigurationRequest(
                        skillId, reviewMode, focusDimensions, customTopics);
        validate(file, skillName, reviewConfiguration);
        byte[] content = readContent(file);
        Long userId = currentUserService.requireUserId(authentication);
        String vectorDocumentId = UUID.randomUUID().toString();

        DocumentEntity document = new DocumentEntity();
        document.setFilename(file.getOriginalFilename());
        document.setDocumentId(vectorDocumentId);
        document.setStatus("PENDING");
        DocumentEntity savedDocument = documentService.create(userId, document);

        persistOriginalDocument(savedDocument, userId, content);

        AnalysisTaskEntity task = analysisTaskService.create(
                userId,
                savedDocument.getId(),
                skillName);
        documentAnalysisProcessor.process(
                task.getId(), userId, savedDocument.getId(), vectorDocumentId,
                savedDocument.getFilename(), content, skillName, reviewConfiguration);

        return ApiResponse.success(new DocumentUploadTaskResponse(
                savedDocument.getId(), vectorDocumentId, task.getId(), task.getStatus()));
    }

    public ApiResponse<DocumentUploadTaskResponse> upload(
            MultipartFile file,
            String skillName,
            Authentication authentication) {
        return upload(
                file,
                skillName,
                "generic",
                "comprehensive",
                List.of(),
                List.of(),
                authentication);
    }

    private byte[] readContent(MultipartFile file) {
        try {
            return file.getBytes();
        } catch (IOException exception) {
            throw new BusinessException(400, "Unable to read uploaded file");
        }
    }

    private void persistOriginalDocument(
            DocumentEntity document,
            Long userId,
            byte[] content) {
        String storageKey = null;
        try {
            storageKey = documentStorage.store(
                    userId,
                    document.getId(),
                    document.getFilename(),
                    content);
            documentService.updateStorageKey(document.getId(), userId, storageKey);
            document.setStorageKey(storageKey);
        } catch (RuntimeException exception) {
            compensateFailedStorage(document, userId, storageKey);
            throw new BusinessException(500, "Unable to store original document");
        }
    }

    private void compensateFailedStorage(
            DocumentEntity document,
            Long userId,
            String storageKey) {
        if (storageKey != null) {
            try {
                documentStorage.delete(storageKey);
            } catch (DocumentStorageException cleanupException) {
                log.warn(
                        "Failed to clean up unassociated original file (documentId={})",
                        document.getId());
            }
        }
        try {
            documentService.delete(document.getId(), userId);
        } catch (RuntimeException cleanupException) {
            log.warn(
                    "Failed to clean up document row after storage failure (documentId={})",
                    document.getId());
        }
    }

    private void validate(
            MultipartFile file,
            String skillName,
            ReviewConfigurationRequest reviewConfiguration) {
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
        validateReviewConfiguration(reviewConfiguration);
    }

    private void validateReviewConfiguration(
            ReviewConfigurationRequest configuration) {
        if (!SUPPORTED_SCENE_SKILLS.contains(configuration.skillId())) {
            throw new BusinessException(400, "Unsupported contract type");
        }
        if (!SUPPORTED_REVIEW_MODES.contains(configuration.reviewMode())) {
            throw new BusinessException(400, "Unsupported review mode");
        }
        if ("generic".equals(configuration.skillId())
                && (!"comprehensive".equals(configuration.reviewMode())
                || !configuration.focusDimensions().isEmpty()
                || !configuration.customTopics().isEmpty())) {
            throw new BusinessException(
                    400, "Generic review only supports comprehensive mode");
        }
        if ("clause_focused".equals(configuration.reviewMode())
                && configuration.focusDimensions().isEmpty()) {
            throw new BusinessException(
                    400, "At least one focus dimension is required");
        }
        if (!"clause_focused".equals(configuration.reviewMode())
                && !configuration.focusDimensions().isEmpty()) {
            throw new BusinessException(
                    400, "Focus dimensions are not allowed for this mode");
        }
        if (configuration.focusDimensions().size() > 20
                || configuration.focusDimensions().stream()
                .anyMatch(value -> value == null
                        || !IDENTIFIER.matcher(value).matches())) {
            throw new BusinessException(400, "Invalid focus dimension");
        }
        if ("custom".equals(configuration.reviewMode())
                && configuration.customTopics().isEmpty()) {
            throw new BusinessException(400, "Custom topics are required");
        }
        if (!"custom".equals(configuration.reviewMode())
                && !configuration.customTopics().isEmpty()) {
            throw new BusinessException(
                    400, "Custom topics are not allowed for this mode");
        }
        if (configuration.customTopics().size() > 8
                || configuration.customTopics().stream()
                .anyMatch(value -> value == null
                        || value.isBlank()
                        || value.length() > 120)
                || configuration.customTopics().stream()
                .mapToInt(String::length)
                .sum() > 600) {
            throw new BusinessException(400, "Invalid custom topics");
        }
    }
}
