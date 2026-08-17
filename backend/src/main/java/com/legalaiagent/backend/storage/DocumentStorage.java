package com.legalaiagent.backend.storage;

import org.springframework.core.io.Resource;

public interface DocumentStorage {

    String store(
            Long userId,
            Long documentId,
            String originalFilename,
            byte[] content);

    Resource load(String storageKey);

    void delete(String storageKey);
}
