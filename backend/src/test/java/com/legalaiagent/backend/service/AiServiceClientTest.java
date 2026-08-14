package com.legalaiagent.backend.service;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.ExpectedCount.once;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

class AiServiceClientTest {
    @Test
    void postAddsServiceTokenAndAuthenticatedUserId() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        AiServiceClient client = new AiServiceClient(
                builder,
                "http://localhost:8000",
                "internal-test-token");
        server.expect(once(), requestTo("http://localhost:8000/rag/chat"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header(AiServiceClient.SERVICE_TOKEN_HEADER, "internal-test-token"))
                .andExpect(header(AiServiceClient.USER_ID_HEADER, "42"))
                .andRespond(withSuccess("{\"answer\":\"ok\"}", MediaType.APPLICATION_JSON));

        @SuppressWarnings("unchecked")
        Map<String, String> response = client.post(
                "/rag/chat",
                42L,
                Map.of("question", "合同风险"),
                Map.class);

        assertEquals("ok", response.get("answer"));
        server.verify();
    }

    @Test
    void userIdIsMandatoryForInternalCalls() {
        AiServiceClient client = new AiServiceClient(
                RestClient.builder(),
                "http://localhost:8000",
                "internal-test-token");

        assertThrows(IllegalArgumentException.class,
                () -> client.get("/documents", null, Object.class));
    }
}
