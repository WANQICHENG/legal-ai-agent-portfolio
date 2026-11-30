package com.legalaiagent.backend.finding;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.entity.FindingStatus;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.FindingLedgerMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Repository;

import java.time.LocalDateTime;
import java.util.List;

@Repository
@RequiredArgsConstructor
public class FindingRepository {
    private final FindingLedgerMapper findingLedgerMapper;

    public FindingLedgerEntity create(FindingLedgerEntity finding) {
        findingLedgerMapper.insert(finding);
        return finding;
    }

    public FindingLedgerEntity get(String findingId, String conversationId) {
        FindingLedgerEntity finding = findingLedgerMapper.selectOne(
                new LambdaQueryWrapper<FindingLedgerEntity>()
                        .eq(FindingLedgerEntity::getFindingId, findingId)
                        .eq(FindingLedgerEntity::getConversationId, conversationId)
                        .last("LIMIT 1"));
        if (finding == null) {
            throw new BusinessException(404, "Finding not found");
        }
        return finding;
    }

    public List<FindingLedgerEntity> listByConversation(String conversationId) {
        return listVerified(conversationId);
    }

    public List<FindingLedgerEntity> listVerified(String conversationId) {
        return findingLedgerMapper.selectList(
                new QueryWrapper<FindingLedgerEntity>()
                        .eq("conversation_id", conversationId)
                        .in("status",
                                FindingStatus.VERIFIED.name(),
                                FindingStatus.CONFIRMED.name())
                        .orderByAsc("created_at")
                        .orderByAsc("finding_id"));
    }

    public void updateStatus(
            String findingId,
            String conversationId,
            FindingStatus current,
            FindingStatus target) {
        int updated = findingLedgerMapper.update(null,
                new LambdaUpdateWrapper<FindingLedgerEntity>()
                        .eq(FindingLedgerEntity::getFindingId, findingId)
                        .eq(FindingLedgerEntity::getConversationId, conversationId)
                        .eq(FindingLedgerEntity::getStatus, current.name())
                        .set(FindingLedgerEntity::getStatus, target.name())
                        .set(FindingLedgerEntity::getUpdatedAt, LocalDateTime.now()));
        if (updated != 1) {
            throw new BusinessException(409, "Finding status conflict");
        }
    }

    public void supersede(String findingId, String conversationId) {
        FindingLedgerEntity finding = get(findingId, conversationId);
        FindingStatus current = FindingStatus.valueOf(finding.getStatus());
        if (!current.canTransitionTo(FindingStatus.SUPERSEDED)) {
            throw new BusinessException(409, "Finding cannot be superseded");
        }
        updateStatus(
                findingId,
                conversationId,
                current,
                FindingStatus.SUPERSEDED);
    }
}
