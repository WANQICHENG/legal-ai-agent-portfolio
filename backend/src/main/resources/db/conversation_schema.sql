CREATE TABLE IF NOT EXISTS conversations (
    conversation_id CHAR(36) NOT NULL,
    user_id BIGINT NOT NULL,
    document_id BIGINT NULL,
    task_id BIGINT NULL,
    skill_id VARCHAR(100) NOT NULL,
    skill_version VARCHAR(32) NOT NULL,
    review_mode VARCHAR(64) NOT NULL,
    focus_dimensions TEXT NOT NULL,
    custom_topics TEXT NOT NULL,
    status VARCHAR(32) NOT NULL,
    next_sequence_number INT NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    PRIMARY KEY (conversation_id),
    KEY idx_conversations_user_status_updated (user_id, status, updated_at),
    KEY idx_conversations_user_document_updated (user_id, document_id, updated_at),
    KEY idx_conversations_task (task_id),
    CONSTRAINT fk_conversations_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_conversations_document FOREIGN KEY (document_id) REFERENCES documents(id),
    CONSTRAINT fk_conversations_task FOREIGN KEY (task_id) REFERENCES analysis_tasks(id)
);

CREATE TABLE IF NOT EXISTS conversation_turns (
    turn_id CHAR(36) NOT NULL,
    conversation_id CHAR(36) NOT NULL,
    sequence_number INT NOT NULL,
    role VARCHAR(32) NOT NULL,
    message LONGTEXT NOT NULL,
    agent_run_id CHAR(36) NULL,
    response_reference VARCHAR(160) NULL,
    status VARCHAR(32) NOT NULL,
    created_at DATETIME NOT NULL,
    PRIMARY KEY (turn_id),
    UNIQUE KEY uk_conversation_turn_sequence (conversation_id, sequence_number),
    KEY idx_conversation_turn_run (agent_run_id),
    KEY idx_conversation_turn_status (conversation_id, status, created_at),
    CONSTRAINT fk_conversation_turns_conversation
        FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id)
        ON DELETE CASCADE
);
