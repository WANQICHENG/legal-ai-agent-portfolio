package com.legalaiagent.backend.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.ReviewConfigurationRequest;
import com.legalaiagent.backend.dto.ReviewTypeSelectionRequest;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.exception.GlobalExceptionHandler;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.CurrentUserService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.http.HttpStatus;
import java.util.List;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ReviewTypeControllerTest {
    private final CurrentUserService users = mock(CurrentUserService.class);
    private final AiServiceClient ai = mock(AiServiceClient.class);
    private final Authentication auth = mock(Authentication.class);
    private final ReviewTypeController controller = new ReviewTypeController(users, ai);
    private MockMvc mvc;

    @BeforeEach
    void setup() {
        mvc = MockMvcBuilders.standaloneSetup(controller)
                .setControllerAdvice(new GlobalExceptionHandler()).build();
        when(users.requireUserId(auth)).thenReturn(42L);
    }

    @Test
    void getCatalogUsesAuthenticatedProxy() throws Exception {
        JsonNode result = new ObjectMapper().readTree("[{\"review_type_id\":\"nda_review\"}]");
        when(ai.get("/agent/skill/review-types", 42L, JsonNode.class)).thenReturn(result);
        mvc.perform(get("/api/review-types").principal(auth))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data[0].review_type_id").value("nda_review"));
    }

    @Test
    void canonicalSelectionCanUseUnchangedUploadDto() throws Exception {
        var config = new ReviewConfigurationRequest("nda_review", "comprehensive", List.of(), List.of());
        when(ai.post("/agent/skill/review-types/nda_review/selection", 42L,
                Map.of("review_mode", "risk_scan", "focus_dimensions", List.of()),
                ReviewConfigurationRequest.class)).thenReturn(config);
        mvc.perform(post("/api/review-types/nda_review/selection").principal(auth)
                        .contentType(MediaType.APPLICATION_JSON).content("{\"reviewMode\":\"risk_scan\"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.reviewMode").value("comprehensive"));
    }

    @Test
    void unknownTypeRejectionIsSanitized() throws Exception {
        when(ai.post(eq("/agent/skill/review-types/unknown/selection"), eq(42L), any(),
                eq(ReviewConfigurationRequest.class)))
                .thenThrow(new HttpClientErrorException(HttpStatus.BAD_REQUEST));
        mvc.perform(post("/api/review-types/unknown/selection").principal(auth)
                        .contentType(MediaType.APPLICATION_JSON).content("{\"reviewMode\":\"comprehensive\"}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void invalidPathNeverReachesAi() {
        assertThrows(BusinessException.class, () -> controller.select("../chat",
                new ReviewTypeSelectionRequest("comprehensive", List.of()), auth));
        verifyNoInteractions(ai);
    }

    @Test
    void malformedRequestFailsBeforeAi() throws Exception {
        mvc.perform(post("/api/review-types/nda_review/selection").principal(auth)
                        .contentType(MediaType.APPLICATION_JSON).content("{\"reviewMode\":\"\"}"))
                .andExpect(status().isBadRequest());
        mvc.perform(post("/api/review-types/nda_review/selection").principal(auth)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"reviewMode\":\"clause_focused\",\"focusDimensions\":[null]}"))
                .andExpect(status().isBadRequest());
        verifyNoInteractions(ai);
    }

    @Test
    void unavailableCatalogFailsClosed() throws Exception {
        mvc.perform(get("/api/review-types").principal(auth)).andExpect(status().isBadGateway());
    }
}
