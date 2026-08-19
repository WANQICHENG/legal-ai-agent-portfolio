package com.legalaiagent.backend.auth;

import com.legalaiagent.backend.config.SecurityConfig;
import com.legalaiagent.backend.controller.DocumentController;
import com.legalaiagent.backend.exception.GlobalExceptionHandler;
import com.legalaiagent.backend.service.AnalysisTaskService;
import com.legalaiagent.backend.service.AiServiceClient;
import com.legalaiagent.backend.service.CurrentUserService;
import com.legalaiagent.backend.service.DocumentService;
import com.legalaiagent.backend.storage.DocumentStorage;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = DocumentController.class, properties = {
        "security.jwt.secret=0123456789abcdef0123456789abcdef",
        "security.jwt.expiration-seconds=7200"
})
@Import({SecurityConfig.class, JwtAuthenticationFilter.class, JwtService.class,
        GlobalExceptionHandler.class})
class DocumentContentSecurityTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JwtService jwtService;

    @MockitoBean
    private DocumentService documentService;
    @MockitoBean
    private CurrentUserService currentUserService;
    @MockitoBean
    private AnalysisTaskService analysisTaskService;
    @MockitoBean
    private DocumentStorage documentStorage;
    @MockitoBean
    private AiServiceClient aiServiceClient;

    @Test
    void contentEndpointRejectsMissingJwt() throws Exception {
        mockMvc.perform(get("/api/documents/17/content"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.message").value("Unauthorized"));
    }

    @Test
    void deleteEndpointRejectsMissingJwt() throws Exception {
        mockMvc.perform(delete("/api/documents/17"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.message").value("Unauthorized"));
    }


    @Test
    void validJwtReachesOwnershipLookup() throws Exception {
        String token = jwtService.generateToken("alice");
        when(currentUserService.requireUserId(any())).thenReturn(100L);
        when(documentService.findOwned(17L, 100L)).thenReturn(null);

        mockMvc.perform(get("/api/documents/17/content")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.message").value("Document not found"));
    }
}
