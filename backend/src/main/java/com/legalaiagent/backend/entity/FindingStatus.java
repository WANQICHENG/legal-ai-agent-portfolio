package com.legalaiagent.backend.entity;

public enum FindingStatus {
    DISCOVERED,
    VERIFIED,
    CONFIRMED,
    SUPERSEDED,
    REJECTED;

    public boolean isReusable() {
        return this == VERIFIED || this == CONFIRMED;
    }

    public boolean canTransitionTo(FindingStatus target) {
        return switch (this) {
            case DISCOVERED -> target == VERIFIED || target == REJECTED;
            case VERIFIED -> target == CONFIRMED
                    || target == SUPERSEDED
                    || target == REJECTED;
            case CONFIRMED -> target == SUPERSEDED || target == REJECTED;
            case SUPERSEDED, REJECTED -> false;
        };
    }
}
