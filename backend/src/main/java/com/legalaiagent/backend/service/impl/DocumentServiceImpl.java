package com.legalaiagent.backend.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.legalaiagent.backend.entity.DocumentEntity;
import com.legalaiagent.backend.mapper.DocumentMapper;
import com.legalaiagent.backend.service.DocumentService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.List;

@Service
@RequiredArgsConstructor
public class DocumentServiceImpl implements DocumentService {
    private final DocumentMapper documentMapper;

    @Override
    public DocumentEntity create(Long userId, DocumentEntity document) {
        document.setId(null);
        document.setUserId(userId);
        document.setCreatedAt(LocalDateTime.now());
        documentMapper.insert(document);
        return document;
    }

    @Override
    public List<DocumentEntity> list(Long userId) {
        return documentMapper.selectList(new LambdaQueryWrapper<DocumentEntity>()
                .eq(DocumentEntity::getUserId, userId)
                .orderByDesc(DocumentEntity::getCreatedAt));
    }

    @Override
    public DocumentEntity findOwned(Long id, Long userId) {
        return documentMapper.selectOne(new LambdaQueryWrapper<DocumentEntity>()
                .eq(DocumentEntity::getId, id)
                .eq(DocumentEntity::getUserId, userId)
                .last("LIMIT 1"));
    }

    @Override
    public boolean delete(Long id, Long userId) {
        return documentMapper.delete(new LambdaQueryWrapper<DocumentEntity>()
                .eq(DocumentEntity::getId, id)
                .eq(DocumentEntity::getUserId, userId)) > 0;
    }

    @Override
    public void updateStatus(Long id, Long userId, String status) {
        documentMapper.update(null, new LambdaUpdateWrapper<DocumentEntity>()
                .eq(DocumentEntity::getId, id)
                .eq(DocumentEntity::getUserId, userId)
                .set(DocumentEntity::getStatus, status));
    }

    @Override
    public void updateStorageKey(Long id, Long userId, String storageKey) {
        int updated = documentMapper.update(null, new LambdaUpdateWrapper<DocumentEntity>()
                .eq(DocumentEntity::getId, id)
                .eq(DocumentEntity::getUserId, userId)
                .set(DocumentEntity::getStorageKey, storageKey));
        if (updated != 1) {
            throw new IllegalStateException("Unable to associate original document storage");
        }
    }
}
