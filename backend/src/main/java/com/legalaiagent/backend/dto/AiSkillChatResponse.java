package com.legalaiagent.backend.dto;

import com.fasterxml.jackson.databind.JsonNode;

import java.util.List;
import java.util.Map;

public record AiSkillChatResponse(
        String skill,
        JsonNode analysis,
        List<Map<String, Object>> sources) {
}
