CREATE TABLE IF NOT EXISTS approval_requests (
    approval_id CHAR(36) NOT NULL,
    conversation_id CHAR(36) NOT NULL,
    turn_id CHAR(36) NOT NULL,
    finding_id CHAR(36) NULL,
    agent_run_id CHAR(36) NOT NULL,
    approval_type VARCHAR(64) NOT NULL,
    requested_action VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    requested_by VARCHAR(64) NOT NULL,
    created_at DATETIME NOT NULL,
    expires_at DATETIME NOT NULL,
    decided_at DATETIME NULL,
    continuation_agent_run_id CHAR(36) NULL,
    lock_version INT NOT NULL DEFAULT 0,
    PRIMARY KEY (approval_id),
    KEY idx_approval_conversation_status (conversation_id, status, created_at),
    KEY idx_approval_finding (finding_id),
    KEY idx_approval_agent_run (agent_run_id),
    UNIQUE KEY uk_approval_continuation_run (continuation_agent_run_id),
    CONSTRAINT fk_approval_conversation
        FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_approval_turn
        FOREIGN KEY (turn_id) REFERENCES conversation_turns(turn_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_approval_finding
        FOREIGN KEY (finding_id) REFERENCES finding_ledger(finding_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS approval_decisions (
    decision_id CHAR(36) NOT NULL,
    approval_id CHAR(36) NOT NULL,
    actor_id BIGINT NOT NULL,
    decision VARCHAR(32) NOT NULL,
    comment VARCHAR(500) NULL,
    created_at DATETIME NOT NULL,
    PRIMARY KEY (decision_id),
    UNIQUE KEY uk_approval_decision (approval_id),
    KEY idx_approval_decision_actor (actor_id, created_at),
    CONSTRAINT fk_approval_decision_request
        FOREIGN KEY (approval_id) REFERENCES approval_requests(approval_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_approval_decision_actor
        FOREIGN KEY (actor_id) REFERENCES users(id)
);
