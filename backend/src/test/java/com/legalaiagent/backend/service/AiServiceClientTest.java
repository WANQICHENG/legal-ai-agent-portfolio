package com.legalaiagent.backend.service;

import com.legalaiagent.backend.dto.AiDocumentUploadResponse;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

import java.util.Map;

import static org.hamcrest.Matchers.containsString;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.client.ExpectedCount.once;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.content;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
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
    void uploadDocumentWritesCompleteMultipartRequest() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        AiServiceClient client = new AiServiceClient(
                builder,
                "http://localhost:8000",
                "internal-test-token");

        server.expect(once(), requestTo("http://localhost:8000/documents/upload"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header(AiServiceClient.SERVICE_TOKEN_HEADER, "internal-test-token"))
                .andExpect(header(AiServiceClient.USER_ID_HEADER, "42"))
                .andExpect(request -> {
                    String rawContentType = request.getHeaders().getFirst(HttpHeaders.CONTENT_TYPE);
                    assertNotNull(rawContentType);
                    MediaType contentType = MediaType.parseMediaType(rawContentType);
                    assertTrue(contentType.isCompatibleWith(MediaType.MULTIPART_FORM_DATA));
                    assertNotNull(contentType.getParameter("boundary"));
                })
                .andExpect(content().string(containsString("name=\"file\"")))
                .andExpect(content().string(containsString("filename=\"contract.pdf\"")))
                .andExpect(content().string(containsString("name=\"document_id\"")))
                .andExpect(content().string(containsString("backend-document-17")))
                .andExpect(content().string(containsString("contract-file-bytes")))
                .andRespond(withSuccess(
                        "{\"document_id\":\"backend-document-17\",\"filename\":\"contract.pdf\",\"chunks\":3}",
                        MediaType.APPLICATION_JSON));

        AiDocumentUploadResponse response = client.uploadDocument(
                42L,
                "backend-document-17",
                "contract.pdf",
                "contract-file-bytes".getBytes());

        assertEquals("backend-document-17", response.documentId());
        assertEquals("contract.pdf", response.filename());
        assertEquals(3, response.chunks());
        server.verify();
    }

    @Test
    void deleteDocumentUsesScopedPathAndInternalIdentityHeaders() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server = MockRestServiceServer.bindTo(builder).build();
        AiServiceClient client = new AiServiceClient(
                builder,
                "http://localhost:8000",
                "internal-test-token");
        server.expect(once(), requestTo("http://localhost:8000/documents/vector-document-17"))
                .andExpect(method(HttpMethod.DELETE))
                .andExpect(header(AiServiceClient.SERVICE_TOKEN_HEADER, "internal-test-token"))
                .andExpect(header(AiServiceClient.USER_ID_HEADER, "42"))
                .andRespond(withSuccess());

        client.deleteDocument(42L, "vector-document-17");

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
