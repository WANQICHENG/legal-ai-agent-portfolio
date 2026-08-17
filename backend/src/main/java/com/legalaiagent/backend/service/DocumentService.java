package com.legalaiagent.backend.service;

import com.legalaiagent.backend.entity.DocumentEntity;

import java.util.List;

public interface DocumentService {
    DocumentEntity create(Long userId, DocumentEntity document);

    List<DocumentEntity> list(Long userId);

    DocumentEntity findOwned(Long id, Long userId);

    boolean delete(Long id, Long userId);

    void updateStatus(Long id, Long userId, String status);

    void updateStorageKey(Long id, Long userId, String storageKey);
}
