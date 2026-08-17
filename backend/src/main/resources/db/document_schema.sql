CREATE TABLE IF NOT EXISTS documents (
    id BIGINT NOT NULL AUTO_INCREMENT,
    user_id BIGINT NOT NULL,
    filename VARCHAR(255) NOT NULL,
    document_id VARCHAR(64) NOT NULL,
    storage_key VARCHAR(512) NULL,
    status VARCHAR(32) NOT NULL,
    created_at DATETIME NOT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uk_documents_document_id (document_id),
    KEY idx_documents_user_id_created_at (user_id, created_at),
    CONSTRAINT fk_documents_user FOREIGN KEY (user_id) REFERENCES users(id)
);
