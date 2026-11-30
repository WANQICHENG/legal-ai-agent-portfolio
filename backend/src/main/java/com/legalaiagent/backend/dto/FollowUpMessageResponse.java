package com.legalaiagent.backend.dto;

public record FollowUpMessageResponse(
        ConversationTurnResponse userTurn,
        ConversationTurnResponse assistantTurn,
        FollowUpAnswer response) { }
