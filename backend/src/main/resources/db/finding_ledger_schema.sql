CREATE TABLE IF NOT EXISTS finding_ledger (
    finding_id CHAR(36) NOT NULL,
    conversation_id CHAR(36) NOT NULL,
    source_turn_id CHAR(36) NOT NULL,
    agent_run_id CHAR(36) NOT NULL,
    risk_category VARCHAR(100) NOT NULL,
    severity VARCHAR(32) NOT NULL,
    title VARCHAR(255) NOT NULL,
    status VARCHAR(32) NOT NULL,
    evidence_ids TEXT NOT NULL,
    legal_citation_ids TEXT NOT NULL,
    verification_status VARCHAR(32) NOT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    PRIMARY KEY (finding_id),
    KEY idx_finding_conversation_status_category
        (conversation_id, status, risk_category),
    KEY idx_finding_source_turn (source_turn_id),
    KEY idx_finding_agent_run (agent_run_id),
    CONSTRAINT fk_finding_conversation
        FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_finding_source_turn
        FOREIGN KEY (source_turn_id) REFERENCES conversation_turns(turn_id)
        ON DELETE CASCADE
);
