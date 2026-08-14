package com.legalaiagent.backend.dto;

import com.legalaiagent.backend.entity.AnalysisTaskEntity;

public record AnalysisTaskResponse(Long id, String status, String progress, String result) {
    public static AnalysisTaskResponse from(AnalysisTaskEntity task) {
        String progress = switch (task.getStatus()) {
            case "PENDING" -> "0%";
            case "PROCESSING" -> "50%";
            case "SUCCESS", "FAILED" -> "100%";
            default -> "0%";
        };
        return new AnalysisTaskResponse(task.getId(), task.getStatus(), progress, task.getResult());
    }
}
