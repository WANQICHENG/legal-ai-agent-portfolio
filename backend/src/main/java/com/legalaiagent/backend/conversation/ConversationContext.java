package com.legalaiagent.backend.conversation;

import com.legalaiagent.backend.finding.FindingMemoryContext;

import com.legalaiagent.backend.entity.ConversationEntity;
import com.legalaiagent.backend.entity.ConversationTurnEntity;

import java.util.List;

public record ConversationContext(
        ConversationEntity conversation,
        List<ConversationTurnEntity> recentTurns,
        List<String> verifiedFindingReferences,
        FindingMemoryContext findingMemoryContext) {

    public ConversationContext(
            ConversationEntity conversation,
            List<ConversationTurnEntity> recentTurns,
            List<String> verifiedFindingReferences) {
        this(conversation, recentTurns, verifiedFindingReferences, FindingMemoryContext.EMPTY);
    }

    public ConversationContext {
        recentTurns = List.copyOf(recentTurns);
        verifiedFindingReferences = List.copyOf(verifiedFindingReferences);
        findingMemoryContext = findingMemoryContext == null
                ? FindingMemoryContext.EMPTY
                : findingMemoryContext;
    }
}
