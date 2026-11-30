package com.legalaiagent.backend.controller;

import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.conditions.AbstractWrapper;
import com.baomidou.mybatisplus.core.conditions.Wrapper;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.ConversationMapper;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.CurrentUserService;
import org.apache.ibatis.builder.MapperBuilderAssistant;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.security.core.Authentication;
import java.time.LocalDateTime;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class TaskConversationQueryControllerTest {
    private final CurrentUserService users = mock(CurrentUserService.class);
    private final AnalysisTaskService tasks = mock(AnalysisTaskService.class);
    private final ConversationMapper mapper = mock(ConversationMapper.class);
    private final Authentication auth = mock(Authentication.class);
    private final TaskConversationQueryController controller = new TaskConversationQueryController(users, tasks, mapper);

    @BeforeEach
    void setup() {
        TableInfoHelper.initTableInfo(new MapperBuilderAssistant(new MybatisConfiguration(), "p52-test"), ConversationEntity.class);
        when(users.requireUserId(auth)).thenReturn(42L);
    }

    @Test
    void listIsOwnedBoundedAndContentFree() {
        var entity = new ConversationEntity();
        entity.setConversationId("synthetic-conversation");
        entity.setStatus("ACTIVE");
        entity.setUpdatedAt(LocalDateTime.of(2026, 1, 1, 0, 0));
        when(mapper.selectList(any())).thenReturn(List.of(entity));
        var result = controller.list(7L, auth);
        assertEquals(1, result.data().size());
        assertEquals("synthetic-conversation", result.data().getFirst().conversationId());
        verify(tasks).get(7L, 42L);
        ArgumentCaptor<Wrapper<ConversationEntity>> captor = ArgumentCaptor.forClass(Wrapper.class);
        verify(mapper).selectList(captor.capture());
        var wrapper = (AbstractWrapper<?, ?, ?>) captor.getValue();
        String sql = wrapper.getSqlSegment();
        assertTrue(sql.contains("user_id"));
        assertTrue(sql.contains("task_id"));
        assertTrue(sql.contains("LIMIT 20"));
        assertTrue(wrapper.getParamNameValuePairs().containsValue(42L));
        assertTrue(wrapper.getParamNameValuePairs().containsValue(7L));
        assertEquals(3, TaskConversationQueryController.ConversationSummary.class.getRecordComponents().length);
    }

    @Test
    void foreignTaskStopsBeforeConversationLookup() {
        when(tasks.get(9L, 42L)).thenThrow(new BusinessException(404, "Task not found"));
        assertThrows(BusinessException.class, () -> controller.list(9L, auth));
        verifyNoInteractions(mapper);
    }

    @Test
    void emptyListDoesNotCreateConversation() {
        when(mapper.selectList(any())).thenReturn(List.of());
        assertTrue(controller.list(7L, auth).data().isEmpty());
        verify(mapper).selectList(any());
        verifyNoMoreInteractions(mapper);
    }
}
