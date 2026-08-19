package com.legalaiagent.backend.service;

import com.legalaiagent.backend.entity.AnalysisTaskEntity;

import java.util.Collection;
import java.util.Map;

public interface AnalysisTaskService {
    AnalysisTaskEntity create(Long userId, Long documentId, String skillName);

    AnalysisTaskEntity get(Long id, Long userId);

    Map<Long, Long> findLatestTaskIds(Long userId, Collection<Long> documentIds);

    int deleteForDocument(Long userId, Long documentId);

    void markProcessing(Long id, Long userId);

    void markSuccess(Long id, Long userId, String result);

    void markFailed(Long id, Long userId, String error);
}
