package com.legalaiagent.backend.dto;

public record ConversationMessageResponse(
        ConversationTurnResponse userTurn,
        ConversationTurnResponse assistantTurn,
        AiSkillChatResponse response) {
}
