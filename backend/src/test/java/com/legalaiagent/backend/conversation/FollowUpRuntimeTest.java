package com.legalaiagent.backend.conversation;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.approval.*;
import com.legalaiagent.backend.dto.*;
import com.legalaiagent.backend.entity.*;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.finding.*;
import com.legalaiagent.backend.service.*;
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

class FollowUpRuntimeTest {
    final ObjectMapper mapper = new ObjectMapper();
    final ConversationService conversations = mock(ConversationService.class);
    final DocumentService documents = mock(DocumentService.class);
    final AiServiceClient ai = mock(AiServiceClient.class);
    final ApprovalGate gate = mock(ApprovalGate.class);
    final FollowUpContextBuilder builder = mock(FollowUpContextBuilder.class);
    final FindingService findings = mock(FindingService.class);
    final ConversationRuntimeService runtime = new ConversationRuntimeService(conversations, documents, ai,
            new ConversationRuntimeAdapter(mapper), mock(FindingMemoryBuilder.class), findings,
            new VerifiedReportFindingAdapter(), gate, mapper, builder);
    void prepare(List<ConversationTurnEntity> turns) {
        var c = new ConversationEntity(); c.setConversationId("c1"); c.setUserId(42L); c.setDocumentId(7L);
        c.setTaskId(47L); c.setStatus("ACTIVE"); c.setSkillId("saas_contract_review"); c.setSkillVersion("v1.0");
        c.setReviewMode("comprehensive"); c.setFocusDimensions("[]"); c.setCustomTopics("[]");
        when(conversations.restoreContext("c1",42L)).thenReturn(new ConversationContext(c,turns,List.of()));
        var d = new DocumentEntity(); d.setDocumentId("doc"); when(documents.findOwned(7L,42L)).thenReturn(d);
        when(builder.build(any(),eq(42L),eq("doc"),eq(2))).thenReturn(mapper.createObjectNode().putNull("discussion").set("recent_turns",mapper.createArrayNode()));
        when(gate.prepareExecution(eq("c1"),any())).thenReturn(ApprovalRuntimeContext.none());
        when(conversations.appendTurn(eq("c1"),eq(42L),any(),any(),any(),any(),any())).thenAnswer(inv -> {
            var t = new ConversationTurnEntity(); t.setTurnId(inv.getArgument(2)==ConversationTurnRole.USER ? "u" : "a");
            t.setConversationId("c1"); t.setRole(((ConversationTurnRole)inv.getArgument(2)).name());
            t.setSequenceNumber(inv.getArgument(2)==ConversationTurnRole.USER ? 1 : 2);
            t.setMessage(inv.getArgument(3)); t.setAgentRunId(inv.getArgument(4));
            t.setStatus(((ConversationTurnStatus)inv.getArgument(6)).name()); return t;
        });
    }
    @Test void persistsFinalAnswerOnlyWithoutNewVerifiedFindings() throws Exception {
        prepare(List.of());
        var answer = new FollowUpAnswer("follow_up_answer","自然语言回答",null,null,List.of(),List.of(),"COMPLETED");
        when(ai.post(eq("/agent/conversation/follow-up"),eq(42L),any(),eq(FollowUpAnswer.class))).thenReturn(answer);
        var result = runtime.sendFollowUp("c1",42L,new FollowUpMessageRequest("问题",2));
        assertEquals("COMPLETED",result.userTurn().status());
        assertEquals("follow_up_answer",mapper.readTree(result.assistantTurn().message()).path("response_type").asText());
        assertFalse(result.assistantTurn().message().contains("analysis"));
        verifyNoInteractions(findings);
        verify(gate).prepareExecution(eq("c1"),any());
    }
    @Test void approvalBlocksBeforeAppendOrModel() {
        prepare(List.of());
        when(gate.prepareExecution(eq("c1"),any())).thenThrow(new BusinessException(409,"WAITING_APPROVAL"));
        assertThrows(BusinessException.class,()->runtime.sendFollowUp("c1",42L,new FollowUpMessageRequest("问题",2)));
        verify(conversations,never()).appendTurn(any(),any(),any(),any(),any(),any(),any()); verifyNoInteractions(ai);
    }
    @Test void runningTurnBlocksDuplicateSubmission() {
        var running=new ConversationTurnEntity(); running.setStatus("RUNNING"); prepare(List.of(running));
        assertThrows(BusinessException.class,()->runtime.sendFollowUp("c1",42L,new FollowUpMessageRequest("问题",2)));
        verifyNoInteractions(ai);
    }
    @Test void wrongDocumentResponseFailsAndDoesNotPersistAssistant() {
        prepare(List.of());
        var ref = new FollowUpAnswer.ContractReference("foreign","other.pdf",1,0,"quote","clause","C1",null);
        when(ai.post(eq("/agent/conversation/follow-up"),eq(42L),any(),eq(FollowUpAnswer.class)))
                .thenReturn(new FollowUpAnswer("follow_up_answer","回答",null,null,List.of(ref),List.of(),"COMPLETED"));
        assertThrows(BusinessException.class,()->runtime.sendFollowUp("c1",42L,new FollowUpMessageRequest("问题",2)));
        verify(conversations).updateTurnStatus(eq("u"),any(),eq(ConversationTurnStatus.FAILED));
        verify(conversations,never()).appendTurn(any(),any(),eq(ConversationTurnRole.ASSISTANT),any(),any(),any(),any());
    }
    @Test void ownershipFailureStopsAllExternalWork() {
        when(conversations.restoreContext("c1",99L)).thenThrow(new BusinessException(404,"Not found"));
        assertThrows(BusinessException.class,()->runtime.sendFollowUp("c1",99L,new FollowUpMessageRequest("问题",2)));
        verifyNoInteractions(ai,documents,builder,gate);
    }
}
