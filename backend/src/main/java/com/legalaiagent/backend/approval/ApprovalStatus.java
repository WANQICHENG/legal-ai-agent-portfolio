package com.legalaiagent.backend.approval;

import java.util.Set;

public enum ApprovalStatus {
    CREATED,
    PENDING,
    APPROVED,
    REJECTED,
    EXPIRED,
    CANCELLED;

    public boolean canTransitionTo(ApprovalStatus target) {
        return switch (this) {
            case CREATED -> target == PENDING || target == CANCELLED;
            case PENDING -> Set.of(APPROVED, REJECTED, EXPIRED, CANCELLED).contains(target);
            case APPROVED, REJECTED, EXPIRED, CANCELLED -> false;
        };
    }

    public boolean isTerminal() {
        return this == APPROVED
                || this == REJECTED
                || this == EXPIRED
                || this == CANCELLED;
    }
}
