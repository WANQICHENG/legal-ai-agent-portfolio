package com.legalaiagent.backend.conversation;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.entity.*;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AnalysisTaskService;
import org.junit.jupiter.api.Test;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class FollowUpContextBuilderTest {
    private final ObjectMapper mapper = new ObjectMapper();
    private final AnalysisTaskService tasks = mock(AnalysisTaskService.class);
    private final FollowUpContextBuilder builder = new FollowUpContextBuilder(tasks, mapper);
    private final ConversationEntity conversation = new ConversationEntity();

    private ConversationContext context(List<ConversationTurnEntity> turns) {
        conversation.setConversationId("owned"); conversation.setTaskId(50L); conversation.setDocumentId(7L);
        var task = new AnalysisTaskEntity(); task.setId(50L); task.setDocumentId(7L); task.setStatus("SUCCESS");
        task.setResult("""
            {"analysis":{"issues":[{"clause":"责任限制","risk":"责任上限不足","risk_category":"liability","severity":"high",
            "evidence":[{"document_id":"doc","filename":"sample.pdf","page":2,"chunk_index":3,"quote":"原合同"},
            {"document_id":"foreign","filename":"other.pdf","page":1,"chunk_index":0,"quote":"排除"}]},
            {"clause":"付款","risk":"期限不清","risk_category":"payment","severity":"medium","evidence":[]}]}}
            """);
        when(tasks.get(50L, 42L)).thenReturn(task);
        return new ConversationContext(conversation, turns, List.of());
    }
    private ConversationTurnEntity turn(String role, String content) {
        var t = new ConversationTurnEntity(); t.setRole(role); t.setMessage(content); t.setStatus("COMPLETED"); return t;
    }
    private String answer(int index, String text) throws Exception {
        return mapper.writeValueAsString(Map.of("response_type", "follow_up_answer", "answer", text,
                "related_finding_id", "task:50:issue:" + index, "discussion", Map.of("finding_index", index)));
    }
    @Test void restoresOwnedFindingAndOnlySameDocumentEvidence() {
        var result = builder.build(context(List.of()), 42L, "doc", 0);
        assertEquals("task:50:issue:0", result.at("/discussion/finding_id").asText());
        assertEquals(1, result.at("/discussion/evidence").size());
        assertFalse(result.toString().contains("foreign"));
        verify(tasks).get(50L, 42L);
    }
    @Test void secondRoundRestoresFindingAndCompletedTranscript() throws Exception {
        var turns = List.of(turn("USER", "责任有什么问题？"), turn("ASSISTANT", answer(0, "上限过低")));
        var result = builder.build(context(turns), 42L, "doc", null);
        assertEquals(0, result.at("/discussion/finding_index").asInt());
        assertEquals("责任有什么问题？", result.at("/recent_turns/0/content").asText());
        assertEquals("上限过低", result.at("/recent_turns/1/content").asText());
    }
    @Test void switchingFindingExcludesOtherDiscussionEventsFailedAndReports() throws Exception {
        var failed = turn("ASSISTANT", answer(1, "FAILED_SECRET")); failed.setStatus("FAILED");
        var turns = List.of(turn("USER", "other question"), turn("ASSISTANT", answer(0, "OTHER_DISCUSSION")),
                turn("SYSTEM_EVENT", "APPROVAL_COMMENT"), turn("USER", "failed question"), failed,
                turn("USER", "legacy"), turn("ASSISTANT", "{\"analysis\":{\"summary\":\"LEGACY_REPORT\"}}"));
        var result = builder.build(context(turns), 42L, "doc", 1);
        assertTrue(result.path("recent_turns").isEmpty());
        assertFalse(result.toString().contains("SECRET"));
    }
    @Test void historyIsBoundedToSixMessagesAndEightThousandCharacters() throws Exception {
        var turns = new ArrayList<ConversationTurnEntity>();
        for (int i=0;i<10;i++) { turns.add(turn("USER", "问".repeat(2200))); turns.add(turn("ASSISTANT", answer(0, "答".repeat(2200)))); }
        var result = builder.build(context(turns), 42L, "doc", 0).path("recent_turns");
        assertTrue(result.size() <= 6);
        int total=0; for (var item: result) { int len=item.path("content").asText().length(); assertTrue(len<=2000); total+=len; }
        assertTrue(total<=8000);
    }
    @Test void unknownFindingAndTaskDocumentMismatchReject() {
        var ctx=context(List.of());
        assertThrows(BusinessException.class, () -> builder.build(ctx,42L,"doc",9));
        conversation.setDocumentId(99L);
        assertThrows(BusinessException.class, () -> builder.build(ctx,42L,"doc",0));
    }
}
