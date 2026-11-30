package com.legalaiagent.backend.service.impl;

import com.baomidou.mybatisplus.core.conditions.AbstractWrapper;
import com.baomidou.mybatisplus.core.conditions.Wrapper;
import com.legalaiagent.backend.entity.AnalysisTaskEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.AnalysisTaskMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.ArgumentCaptor;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class AnalysisTaskServiceImplTest {
    @Mock
    private AnalysisTaskMapper analysisTaskMapper;

    @Test
    void ownerCanReadTask() {
        AnalysisTaskEntity task = task(7L, 100L, "SUCCESS");
        when(analysisTaskMapper.selectById(7L)).thenReturn(task);

        AnalysisTaskEntity result = new AnalysisTaskServiceImpl(analysisTaskMapper).get(7L, 100L);

        assertSame(task, result);
    }

    @Test
    void anotherUserCannotSeeTask() {
        when(analysisTaskMapper.selectById(7L)).thenReturn(task(7L, 100L, "SUCCESS"));

        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> new AnalysisTaskServiceImpl(analysisTaskMapper).get(7L, 200L));

        assertEquals(404, exception.getCode());
        assertEquals("Analysis task not found", exception.getMessage());
    }

    @Test
    void findsLatestTaskIdForEachDocument() {
        AnalysisTaskEntity latestForFirstDocument = task(12L, 100L, "SUCCESS");
        latestForFirstDocument.setDocumentId(5L);
        AnalysisTaskEntity taskForSecondDocument = task(11L, 100L, "PROCESSING");
        taskForSecondDocument.setDocumentId(6L);
        AnalysisTaskEntity olderForFirstDocument = task(10L, 100L, "FAILED");
        olderForFirstDocument.setDocumentId(5L);
        when(analysisTaskMapper.selectList(any()))
                .thenReturn(List.of(latestForFirstDocument, taskForSecondDocument, olderForFirstDocument));

        Map<Long, Long> result = new AnalysisTaskServiceImpl(analysisTaskMapper)
                .findLatestTaskIds(100L, List.of(5L, 6L));

        assertEquals(Map.of(5L, 12L, 6L, 11L), result);
    }

    @Test
    void deleteForDocumentRequiresAuthenticatedOwnerAndDocumentId() {
        when(analysisTaskMapper.delete(any(Wrapper.class))).thenReturn(2);

        int deleted = new AnalysisTaskServiceImpl(analysisTaskMapper)
                .deleteForDocument(100L, 17L);

        assertEquals(2, deleted);
        ArgumentCaptor<Wrapper<AnalysisTaskEntity>> wrapper =
                ArgumentCaptor.forClass(Wrapper.class);
        verify(analysisTaskMapper).delete(wrapper.capture());
        wrapper.getValue().getSqlSegment();
        Map<String, Object> parameters =
                ((AbstractWrapper<?, ?, ?>) wrapper.getValue()).getParamNameValuePairs();
        assertTrue(parameters.containsValue(100L));
        assertTrue(parameters.containsValue(17L));
    }

    private static AnalysisTaskEntity task(Long id, Long userId, String status) {
        AnalysisTaskEntity task = new AnalysisTaskEntity();
        task.setId(id);
        task.setUserId(userId);
        task.setStatus(status);
        return task;
    }
}
