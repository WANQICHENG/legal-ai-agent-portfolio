package com.legalaiagent.backend.service.impl;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.legalaiagent.backend.entity.AnalysisTaskEntity;
import com.legalaiagent.backend.entity.AnalysisTaskStatus;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.AnalysisTaskMapper;
import com.legalaiagent.backend.service.AnalysisTaskService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class AnalysisTaskServiceImpl implements AnalysisTaskService {
    private final AnalysisTaskMapper analysisTaskMapper;

    @Override
    public AnalysisTaskEntity create(Long userId, Long documentId, String skillName) {
        LocalDateTime now = LocalDateTime.now();
        AnalysisTaskEntity task = new AnalysisTaskEntity();
        task.setUserId(userId);
        task.setDocumentId(documentId);
        task.setSkillName(skillName);
        task.setStatus(AnalysisTaskStatus.PENDING.name());
        task.setCreatedAt(now);
        task.setUpdatedAt(now);
        analysisTaskMapper.insert(task);
        return task;
    }

    @Override
    public AnalysisTaskEntity get(Long id, Long userId) {
        AnalysisTaskEntity task = analysisTaskMapper.selectById(id);
        if (task == null || !userId.equals(task.getUserId())) {
            throw new BusinessException(404, "Analysis task not found");
        }
        return task;
    }

    @Override
    public Map<Long, Long> findLatestTaskIds(Long userId, Collection<Long> documentIds) {
        if (documentIds == null || documentIds.isEmpty()) {
            return Map.of();
        }
        List<AnalysisTaskEntity> tasks = analysisTaskMapper.selectList(
                new QueryWrapper<AnalysisTaskEntity>()
                        .eq("user_id", userId)
                        .in("document_id", documentIds)
                        .orderByDesc("id"));
        Map<Long, Long> latestTaskIds = new LinkedHashMap<>();
        for (AnalysisTaskEntity task : tasks) {
            latestTaskIds.putIfAbsent(task.getDocumentId(), task.getId());
        }
        return latestTaskIds;
    }

    @Override
    public int deleteForDocument(Long userId, Long documentId) {
        return analysisTaskMapper.delete(new QueryWrapper<AnalysisTaskEntity>()
                .eq("user_id", userId)
                .eq("document_id", documentId));
    }

    @Override
    public void markProcessing(Long id, Long userId) {
        update(id, userId, AnalysisTaskStatus.PROCESSING, null);
    }

    @Override
    public void markSuccess(Long id, Long userId, String result) {
        update(id, userId, AnalysisTaskStatus.SUCCESS, result);
    }

    @Override
    public void markFailed(Long id, Long userId, String error) {
        update(id, userId, AnalysisTaskStatus.FAILED, error);
    }

    private void update(Long id, Long userId, AnalysisTaskStatus status, String result) {
        analysisTaskMapper.update(null, new LambdaUpdateWrapper<AnalysisTaskEntity>()
                .eq(AnalysisTaskEntity::getId, id)
                .eq(AnalysisTaskEntity::getUserId, userId)
                .set(AnalysisTaskEntity::getStatus, status.name())
                .set(AnalysisTaskEntity::getResult, result)
                .set(AnalysisTaskEntity::getUpdatedAt, LocalDateTime.now()));
    }
}
