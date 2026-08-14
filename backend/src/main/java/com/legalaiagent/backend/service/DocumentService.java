package com.legalaiagent.backend.service;

import com.legalaiagent.backend.entity.DocumentEntity;

import java.util.List;

public interface DocumentService {
    DocumentEntity create(Long userId, DocumentEntity document);

    List<DocumentEntity> list(Long userId);

    boolean delete(Long id, Long userId);

    void updateStatus(Long id, Long userId, String status);
}
