package com.legalaiagent.backend.conversation;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.legalaiagent.backend.entity.AnalysisTaskEntity;
import com.legalaiagent.backend.entity.ConversationTurnEntity;
import com.legalaiagent.backend.exception.BusinessException;
import com.legalaiagent.backend.service.AnalysisTaskService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;

@Component
@RequiredArgsConstructor
public class FollowUpContextBuilder {
    private final AnalysisTaskService taskService;
    private final ObjectMapper mapper;

    public ObjectNode build(ConversationContext context, Long userId, String documentId, Integer requestedIndex) {
        var conversation = context.conversation();
        if (conversation.getTaskId() == null) throw new BusinessException(400, "Follow-up requires an owned review task");
        AnalysisTaskEntity task = taskService.get(conversation.getTaskId(), userId);
        if (!Objects.equals(task.getDocumentId(), conversation.getDocumentId()) || !"SUCCESS".equals(task.getStatus())) {
            throw new BusinessException(409, "Review task is unavailable");
        }
        List<ConversationTurnEntity> turns = context.recentTurns();
        Integer index = requestedIndex;
        if (index == null) {
            for (int i = turns.size() - 1; i >= 0; i--) {
                var answer = finalAnswer(turns.get(i));
                if (answer != null && answer.path("discussion").path("finding_index").canConvertToInt()) {
                    int restoredIndex = answer.path("discussion").path("finding_index").asInt();
                    if (findingId(task.getId(), restoredIndex).equals(answer.path("related_finding_id").asText())) {
                        index = restoredIndex;
                        break;
                    }
                }
            }
        }
        ObjectNode result = mapper.createObjectNode();
        String activeId = index == null ? null : findingId(task.getId(), index);
        if (index != null) {
            JsonNode root = parse(task.getResult());
            JsonNode report = root.has("analysis") ? root.get("analysis") : root;
            JsonNode issues = report.path("issues");
            if (!issues.isArray() || index < 0 || index >= issues.size()) throw new BusinessException(400, "Finding is not in this task");
            JsonNode issue = issues.get(index);
            ObjectNode discussion = result.putObject("discussion");
            discussion.put("finding_id", activeId).put("finding_index", index);
            discussion.put("clause", bounded(issue.path("clause").asText("当前风险事项"), 500));
            discussion.put("risk", bounded(issue.path("risk").asText(), 1200));
            discussion.put("risk_category", bounded(issue.path("risk_category").asText(), 100));
            discussion.put("severity", bounded(issue.path("severity").asText("unknown"), 32));
            var evidence = discussion.putArray("evidence");
            for (JsonNode item : issue.path("evidence")) {
                if (evidence.size() >= 8) break;
                if (!documentId.equals(item.path("document_id").asText())) continue;
                ObjectNode locator = evidence.addObject();
                locator.put("document_id", documentId).put("filename", bounded(item.path("filename").asText(), 500));
                if (item.path("page").isIntegralNumber() && item.path("page").asInt() > 0) locator.put("page", item.path("page").asInt());
                else locator.putNull("page");
                locator.put("chunk_index", item.path("chunk_index").asInt(0));
                locator.put("quote", bounded(item.path("quote").asText(), 4000));
            }
        } else result.putNull("discussion");
        // Keep complete, relevant user/assistant pairs only. Events, comments,
        // failed turns, legacy reports and other Finding discussions are excluded.
        List<Map<String, String>> recent = new ArrayList<>();
        int total = 0;
        for (int i = turns.size() - 1; i > 0 && recent.size() < 6; i--) {
            JsonNode answer = finalAnswer(turns.get(i));
            var user = turns.get(i - 1);
            if (answer == null || !"USER".equals(user.getRole()) || !"COMPLETED".equals(user.getStatus())) continue;
            String related = answer.path("related_finding_id").isTextual() ? answer.path("related_finding_id").asText() : null;
            if (!Objects.equals(activeId, related)) continue;
            String a = bounded(answer.path("answer").asText(), 2000);
            String q = bounded(user.getMessage(), 2000);
            if (a.isBlank() || q.isBlank() || total + a.length() + q.length() > 8000) break;
            recent.add(Map.of("role", "ASSISTANT", "content", a));
            recent.add(Map.of("role", "USER", "content", q));
            total += a.length() + q.length();
            i--;
        }
        Collections.reverse(recent);
        result.set("recent_turns", mapper.valueToTree(recent));
        return result;
    }

    private JsonNode finalAnswer(ConversationTurnEntity turn) {
        if (!"ASSISTANT".equals(turn.getRole()) || !"COMPLETED".equals(turn.getStatus())) return null;
        try {
            JsonNode value = mapper.readTree(turn.getMessage());
            return "follow_up_answer".equals(value.path("response_type").asText()) && value.path("answer").isTextual() ? value : null;
        } catch (Exception ignored) { return null; }
    }
    private JsonNode parse(String value) {
        try {
            JsonNode parsed = mapper.readTree(value);
            if (parsed == null || !parsed.isObject()) throw new IllegalArgumentException();
            return parsed;
        }
        catch (Exception e) { throw new BusinessException(409, "Owned report is unavailable"); }
    }
    private static String bounded(String value, int length) { return value == null ? "" : value.substring(0, Math.min(value.length(), length)); }
    private static String findingId(Long taskId, int index) { return "task:" + taskId + ":issue:" + index; }
}
