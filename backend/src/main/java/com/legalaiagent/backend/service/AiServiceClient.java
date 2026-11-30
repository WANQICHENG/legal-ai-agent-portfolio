package com.legalaiagent.backend.service;

import com.legalaiagent.backend.dto.AiDocumentUploadResponse;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.MediaTypeFactory;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

@Service
public class AiServiceClient {

    public static final String SERVICE_TOKEN_HEADER = "X-Service-Token";
    public static final String USER_ID_HEADER = "X-User-Id";

    private final RestClient restClient;
    private final String serviceToken;

    public AiServiceClient(
            RestClient.Builder restClientBuilder,
            @Value("${ai.service.url}") String serviceUrl,
            @Value("${ai.service.token}") String serviceToken) {

        this.restClient = restClientBuilder
                .baseUrl(serviceUrl)
                .build();

        this.serviceToken = serviceToken;
    }

    public AiDocumentUploadResponse uploadDocument(
            Long userId,
            String documentId,
            String filename,
            byte[] content) {

        ByteArrayResource resource = new ByteArrayResource(content) {
            @Override
            public String getFilename() {
                return filename;
            }
        };

        HttpHeaders fileHeaders = new HttpHeaders();
        fileHeaders.setContentType(MediaTypeFactory.getMediaType(filename)
                .orElse(MediaType.APPLICATION_OCTET_STREAM));
        fileHeaders.setContentDisposition(ContentDisposition.formData()
                .name("file")
                .filename(filename)
                .build());

        MultiValueMap<String, Object> multipart = new LinkedMultiValueMap<>();
        multipart.add("file", new HttpEntity<>(resource, fileHeaders));
        multipart.add("document_id", documentId);

        return restClient.post()
                .uri("/documents/upload")
                .headers(headers -> applyInternalHeaders(headers, userId))
                .contentType(MediaType.MULTIPART_FORM_DATA)
                .body(multipart)
                .retrieve()
                .body(AiDocumentUploadResponse.class);
    }

    public <T> T post(
            String path,
            Long userId,
            Object requestBody,
            Class<T> responseType) {

        return restClient.post()
                .uri(path)
                .headers(headers -> applyInternalHeaders(headers, userId))
                .body(requestBody)
                .retrieve()
                .body(responseType);
    }

    public <T> T get(
            String path,
            Long userId,
            Class<T> responseType) {

        return restClient.get()
                .uri(path)
                .headers(headers -> applyInternalHeaders(headers, userId))
                .retrieve()
                .body(responseType);
    }

    public void deleteDocument(Long userId, String documentId) {
        restClient.delete()
                .uri(uriBuilder -> uriBuilder.pathSegment("documents", documentId).build())
                .headers(headers -> applyInternalHeaders(headers, userId))
                .retrieve()
                .toBodilessEntity();
    }

    public void delete(String path, Long userId) {
        restClient.delete()
                .uri(path)
                .headers(headers -> applyInternalHeaders(headers, userId))
                .retrieve()
                .toBodilessEntity();
    }

    private void applyInternalHeaders(HttpHeaders headers, Long userId) {
        if (userId == null) {
            throw new IllegalArgumentException(
                    "userId is required for AI Service calls");
        }

        headers.set(SERVICE_TOKEN_HEADER, serviceToken);
        headers.set(USER_ID_HEADER, userId.toString());
    }
}
