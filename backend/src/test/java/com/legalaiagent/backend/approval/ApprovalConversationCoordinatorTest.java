package com.legalaiagent.backend.approval;

import com.baomidou.mybatisplus.core.MybatisConfiguration;
import com.baomidou.mybatisplus.core.metadata.TableInfoHelper;
import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.finding.FindingRepository;
import com.legalaiagent.backend.mapper.ConversationMapper;
import com.legalaiagent.backend.mapper.ConversationTurnMapper;
import com.legalaiagent.backend.service.ConversationService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeAll;
import org.apache.ibatis.builder.MapperBuilderAssistant;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ApprovalConversationCoordinatorTest {
    @BeforeAll
    static void initializeTableMetadata() {
        TableInfoHelper.initTableInfo(
                new MapperBuilderAssistant(new MybatisConfiguration(), "approval-test"),
                ConversationEntity.class);
    }

    @Mock
    private ConversationService conversationService;
    @Mock
    private FindingRepository findingRepository;
    @Mock
    private ConversationMapper conversationMapper;
    @Mock
    private ConversationTurnMapper turnMapper;

    @Test
    void waitingTimelineContainsOnlySafeEventAndApprovalReference() {
        LocalDateTime now = LocalDateTime.of(2026, 9, 2, 12, 0);
        ConversationEntity conversation = new ConversationEntity();
        conversation.setNextSequenceNumber(3);
        when(conversationMapper.update(any(), any())).thenReturn(1);
        when(conversationMapper.selectOwnedForUpdate("conversation-1", 42L))
                .thenReturn(conversation);
        when(conversationMapper.advanceSequence(
                "conversation-1", 42L, 3, now)).thenReturn(1);

        coordinator().enterWaiting(
                "conversation-1", 42L, "approval-1", now);

        ArgumentCaptor<ConversationTurnEntity> event =
                ArgumentCaptor.forClass(ConversationTurnEntity.class);
        verify(turnMapper).insert(event.capture());
        assertEquals("SYSTEM_EVENT", event.getValue().getRole());
        assertEquals("APPROVAL_REQUESTED", event.getValue().getMessage());
        assertEquals("approval:approval-1", event.getValue().getResponseReference());
        assertNull(event.getValue().getAgentRunId());
    }

    private ApprovalConversationCoordinator coordinator() {
        return new ApprovalConversationCoordinator(
                conversationService,
                findingRepository,
                conversationMapper,
                turnMapper);
    }
}
