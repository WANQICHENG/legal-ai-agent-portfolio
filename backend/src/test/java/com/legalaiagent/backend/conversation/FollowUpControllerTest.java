package com.legalaiagent.backend.conversation;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.controller.ConversationController;
import com.legalaiagent.backend.dto.FollowUpMessageRequest;
import com.legalaiagent.backend.service.*;
import jakarta.validation.Validation;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.*;

class FollowUpControllerTest {
    @Test void followsAuthenticatedOwnerAndOnlyAcceptsMessageAndFindingSelection() {
        var user=mock(CurrentUserService.class); var auth=mock(Authentication.class);
        var runtime=mock(ConversationRuntimeService.class);
        when(user.requireUserId(auth)).thenReturn(42L);
        var controller=new ConversationController(user,mock(ConversationService.class),runtime,new ObjectMapper());
        var input=new FollowUpMessageRequest("  条款问题  ",2);
        controller.followUp("owned-conversation",input,auth);
        assertEquals("条款问题",input.message());
        verify(runtime).sendFollowUp("owned-conversation",42L,input);
    }
    @Test void rejectsEmptyOversizedAndInvalidFindingSelection() {
        try (var factory=Validation.buildDefaultValidatorFactory()) {
            var validator=factory.getValidator();
            assertFalse(validator.validate(new FollowUpMessageRequest(" ",0)).isEmpty());
            assertFalse(validator.validate(new FollowUpMessageRequest("a".repeat(8001),0)).isEmpty());
            assertFalse(validator.validate(new FollowUpMessageRequest("问题",-1)).isEmpty());
            assertFalse(validator.validate(new FollowUpMessageRequest("问题",10000)).isEmpty());
            assertTrue(validator.validate(new FollowUpMessageRequest("问题",null)).isEmpty());
        }
    }
}
