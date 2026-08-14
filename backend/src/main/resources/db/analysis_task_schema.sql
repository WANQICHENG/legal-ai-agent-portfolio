CREATE TABLE IF NOT EXISTS analysis_tasks (
    id BIGINT NOT NULL AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    document_id BIGINT NOT NULL,
    skill_name VARCHAR(200) NOT NULL,
    status VARCHAR(32) NOT NULL,
    result LONGTEXT NULL,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    PRIMARY KEY (id),
    KEY idx_analysis_tasks_user_status (user_id, status),
    KEY idx_analysis_tasks_document (document_id),
    CONSTRAINT fk_analysis_tasks_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_analysis_tasks_document FOREIGN KEY (document_id) REFERENCES documents(id)
);
