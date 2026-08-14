package com.legalaiagent.backend.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

@Data
public class DocumentRequest {
    @NotBlank
    @Size(max = 255)
    private String filename;
    @NotBlank
    @Size(max = 64)
    private String documentId;
    @NotBlank
    @Size(max = 32)
    private String status;
}
