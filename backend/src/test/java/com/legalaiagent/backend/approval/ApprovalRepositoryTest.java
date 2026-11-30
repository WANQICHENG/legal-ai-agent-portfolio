package com.legalaiagent.backend.approval;

import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import com.legalaiagent.backend.entity.ApprovalRequestEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.ApprovalDecisionMapper;
import com.legalaiagent.backend.mapper.ApprovalRequestMapper;
import org.apache.ibatis.builder.MapperBuilderAssistant;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ApprovalRepositoryTest {
    @Mock
    private ApprovalRequestMapper requestMapper;
    @Mock
    private ApprovalDecisionMapper decisionMapper;

    @BeforeAll
    static void initializeTableMetadata() {
        TableInfoHelper.initTableInfo(
                new MapperBuilderAssistant(
                        new MybatisConfiguration(), "approval-repository-test"),
                ApprovalRequestEntity.class);
    }

    @Test
    void compareAndSetConflictFailsWithoutMutatingRequest() {
        ApprovalRequestEntity request = pending();
        when(requestMapper.update(any(), any())).thenReturn(0);

        BusinessException error = assertThrows(
                BusinessException.class,
                () -> repository().transition(
                        request,
                        ApprovalStatus.PENDING,
                        ApprovalStatus.APPROVED,
                        LocalDateTime.of(2026, 9, 2, 12, 0)));

        assertEquals(409, error.getCode());
        assertEquals("Approval state conflict", error.getMessage());
        assertEquals(ApprovalStatus.PENDING.name(), request.getStatus());
        assertEquals(1, request.getLockVersion());
    }

    @Test
    void illegalTerminalTransitionFailsBeforeDatabaseUpdate() {
        ApprovalRequestEntity request = pending();
        request.setStatus(ApprovalStatus.APPROVED.name());

        BusinessException error = assertThrows(
                BusinessException.class,
                () -> repository().transition(
                        request,
                        ApprovalStatus.APPROVED,
                        ApprovalStatus.PENDING,
                        LocalDateTime.of(2026, 9, 2, 12, 0)));

        assertEquals("Invalid Approval status transition", error.getMessage());
    }

    private ApprovalRepository repository() {
        return new ApprovalRepository(requestMapper, decisionMapper);
    }

    private ApprovalRequestEntity pending() {
        ApprovalRequestEntity request = new ApprovalRequestEntity();
        request.setApprovalId("approval-1");
        request.setStatus(ApprovalStatus.PENDING.name());
        request.setLockVersion(1);
        return request;
    }
}
