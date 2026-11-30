package com.legalaiagent.backend.finding;

import com.baomidou.mybatisplus.core.conditions.AbstractWrapper;
import com.baomidou.mybatisplus.core.conditions.Wrapper;
import com.legalaiagent.backend.entity.FindingLedgerEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.mapper.FindingLedgerMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class FindingRepositoryTest {
    @Mock
    private FindingLedgerMapper mapper;

    @Test
    void defaultConversationQueryIncludesOnlyVerifiedAndConfirmedStatuses() {
        FindingLedgerEntity verified = finding("finding-1", "conversation-a", "VERIFIED");
        when(mapper.selectList(any())).thenReturn(List.of(verified));
        ArgumentCaptor<Wrapper<FindingLedgerEntity>> wrapperCaptor =
                ArgumentCaptor.forClass(Wrapper.class);

        List<FindingLedgerEntity> result = repository().listByConversation("conversation-a");

        assertEquals(List.of(verified), result);
        org.mockito.Mockito.verify(mapper).selectList(wrapperCaptor.capture());
        wrapperCaptor.getValue().getSqlSegment();
        Map<String, Object> parameters = ((AbstractWrapper<?, ?, ?>)
                wrapperCaptor.getValue()).getParamNameValuePairs();
        assertTrue(parameters.containsValue("conversation-a"));
        assertTrue(parameters.containsValue("VERIFIED"));
        assertTrue(parameters.containsValue("CONFIRMED"));
        assertTrue(!parameters.containsValue("DISCOVERED"));
        assertTrue(!parameters.containsValue("REJECTED"));
    }

    @Test
    void findingLookupIsScopedToConversation() {
        when(mapper.selectOne(any())).thenReturn(null);

        BusinessException exception = assertThrows(
                BusinessException.class,
                () -> repository().get("finding-a", "conversation-b"));

        assertEquals(404, exception.getCode());
        assertEquals("Finding not found", exception.getMessage());
    }

    private FindingRepository repository() {
        return new FindingRepository(mapper);
    }

    private static FindingLedgerEntity finding(
            String id,
            String conversationId,
            String status) {
        FindingLedgerEntity finding = new FindingLedgerEntity();
        finding.setFindingId(id);
        finding.setConversationId(conversationId);
        finding.setStatus(status);
        return finding;
    }
}
