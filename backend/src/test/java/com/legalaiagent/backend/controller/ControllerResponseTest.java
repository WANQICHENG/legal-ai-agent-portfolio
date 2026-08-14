package com.legalaiagent.backend.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.legalaiagent.backend.dto.UserRequest;
import com.legalaiagent.backend.exception.GlobalExceptionHandler;
import com.legalaiagent.backend.service.UserService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import java.util.Optional;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class ControllerResponseTest {

    private final ObjectMapper objectMapper = new ObjectMapper();
    private UserService userService;
    private MockMvc testControllerMvc;
    private MockMvc userControllerMvc;

    @BeforeEach
    void setUp() {
        userService = mock(UserService.class);
        GlobalExceptionHandler exceptionHandler = new GlobalExceptionHandler();

        testControllerMvc = MockMvcBuilders.standaloneSetup(new TestController())
                .setControllerAdvice(exceptionHandler)
                .build();
        userControllerMvc = MockMvcBuilders.standaloneSetup(new UserController(userService))
                .setControllerAdvice(exceptionHandler)
                .build();
    }

    @Test
    void testEndpointUsesUnifiedSuccessResponse() throws Exception {
        testControllerMvc.perform(get("/api/test"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(200))
                .andExpect(jsonPath("$.message").value("success"))
                .andExpect(jsonPath("$.data.message").value("Legal AI Agent Backend Running"));
    }

    @Test
    void missingUserUsesUnifiedNotFoundResponse() throws Exception {
        when(userService.getUser(99L)).thenReturn(Optional.empty());

        userControllerMvc.perform(get("/api/users/99"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value(404))
                .andExpect(jsonPath("$.message").value("User not found"))
                .andExpect(jsonPath("$.data").doesNotExist());
    }

    @Test
    void invalidPathVariableUsesUnifiedBadRequestResponse() throws Exception {
        userControllerMvc.perform(get("/api/users/not-a-number"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(400))
                .andExpect(jsonPath("$.message").value("id: Invalid parameter value"))
                .andExpect(jsonPath("$.data").doesNotExist());
    }

    @Test
    void invalidUserRequestUsesUnifiedBadRequestResponse() throws Exception {
        UserRequest request = new UserRequest();
        request.setUsername("ab");
        request.setPassword("123");
        request.setEmail("not-an-email");

        userControllerMvc.perform(post("/api/users")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(request)))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(400))
                .andExpect(jsonPath("$.message").isNotEmpty())
                .andExpect(jsonPath("$.data").doesNotExist());
    }

    @Test
    void systemExceptionUsesUnifiedInternalErrorResponse() throws Exception {
        when(userService.createUser(any())).thenThrow(new IllegalStateException("database unavailable"));

        UserRequest request = new UserRequest();
        request.setUsername("test-user");
        request.setPassword("123456");
        request.setEmail("test@example.com");

        userControllerMvc.perform(post("/api/users")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(request)))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.code").value(500))
                .andExpect(jsonPath("$.message").value("Internal server error"))
                .andExpect(jsonPath("$.data").doesNotExist());
    }
}
