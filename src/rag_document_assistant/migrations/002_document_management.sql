CREATE TABLE documents (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    user_id_text TEXT GENERATED ALWAYS AS (user_id::text) STORED,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    ingestion_status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT documents_file_type_check
        CHECK (file_type IN ('pdf', 'txt')),
    CONSTRAINT documents_ingestion_status_check
        CHECK (ingestion_status IN ('pending', 'completed')),
    CONSTRAINT documents_id_user_id_text_key
        UNIQUE (id, user_id_text)
);

CREATE INDEX documents_user_created_idx
    ON documents (user_id, created_at DESC, id DESC);

ALTER TABLE document_embeddings
    ADD COLUMN document_id UUID,
    ADD COLUMN chunk_index INTEGER;

ALTER TABLE document_embeddings
    ADD CONSTRAINT document_embeddings_document_chunk_pair_check
    CHECK (
        (document_id IS NULL AND chunk_index IS NULL)
        OR (document_id IS NOT NULL AND chunk_index IS NOT NULL)
    ) NOT VALID;

ALTER TABLE document_embeddings
    ADD CONSTRAINT document_embeddings_document_owner_fkey
    FOREIGN KEY (document_id, user_id)
    REFERENCES documents (id, user_id_text)
    ON DELETE CASCADE
    NOT VALID;

ALTER TABLE document_embeddings
    ADD CONSTRAINT document_embeddings_chunk_index_check
    CHECK (chunk_index IS NULL OR chunk_index >= 0)
    NOT VALID;

CREATE UNIQUE INDEX document_embeddings_document_chunk_uidx
    ON document_embeddings (document_id, chunk_index)
    WHERE document_id IS NOT NULL;

CREATE INDEX document_embeddings_user_document_idx
    ON document_embeddings (user_id, document_id)
    WHERE document_id IS NOT NULL;
