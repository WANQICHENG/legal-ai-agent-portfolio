package com.legalaiagent.backend.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.CurrentUserService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.core.Authentication;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReviewOptionsControllerTest {
    @Mock
    private CurrentUserService currentUserService;
    @Mock
    private AiServiceClient aiServiceClient;
    @Mock
    private Authentication authentication;

    @Test
    void optionsUseAuthenticatedInternalProxy() throws Exception {
        JsonNode options = new ObjectMapper().readTree(
                "{\"skills\":[],\"review_modes\":[]}");
        when(currentUserService.requireUserId(authentication)).thenReturn(42L);
        when(aiServiceClient.get(
                "/agent/skill/review-options", 42L, JsonNode.class))
                .thenReturn(options);

        var response = new ReviewOptionsController(
                currentUserService, aiServiceClient).list(authentication);

        assertEquals(options, response.data());
        verify(currentUserService).requireUserId(authentication);
        verify(aiServiceClient).get(
                "/agent/skill/review-options", 42L, JsonNode.class);
    }
}
