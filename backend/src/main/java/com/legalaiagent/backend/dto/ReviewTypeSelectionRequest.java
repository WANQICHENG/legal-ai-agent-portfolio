package com.legalaiagent.backend.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;

public record ReviewTypeSelectionRequest(
        @NotBlank @Size(max = 40) String reviewMode,
        @Size(max = 20) List<@NotBlank @Pattern(regexp = "[a-z][a-z0-9_]{0,99}") String> focusDimensions) {
    public ReviewTypeSelectionRequest {
        focusDimensions = focusDimensions == null ? List.of() : java.util.Collections.unmodifiableList(new java.util.ArrayList<>(focusDimensions));
    }
}
