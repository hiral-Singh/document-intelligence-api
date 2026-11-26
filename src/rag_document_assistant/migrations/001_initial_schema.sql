CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT users_email_normalized_check
        CHECK (email = lower(btrim(email)))
);

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ
        NOT NULL DEFAULT CURRENT_TIMESTAMP;

DO $$
DECLARE
    conflicting_emails TEXT;
BEGIN
    SELECT string_agg(normalized_email, ', ' ORDER BY normalized_email)
    INTO conflicting_emails
    FROM (
        SELECT lower(btrim(email)) AS normalized_email
        FROM users
        GROUP BY lower(btrim(email))
        HAVING count(*) > 1
    ) AS conflicts;

    IF conflicting_emails IS NOT NULL THEN
        RAISE EXCEPTION USING
            MESSAGE = 'Cannot normalize legacy user emails because multiple users share a normalized email: ' || conflicting_emails,
            HINT = 'Resolve each conflicting account explicitly; no users were deleted or merged.';
    END IF;
END
$$;

UPDATE users
SET email = lower(btrim(email))
WHERE email IS DISTINCT FROM lower(btrim(email));

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'users_email_normalized_check'
          AND conrelid = 'public.users'::regclass
    ) THEN
        ALTER TABLE users
            ADD CONSTRAINT users_email_normalized_check
            CHECK (email = lower(btrim(email))) NOT VALID;
    END IF;
END
$$;

ALTER TABLE users
    VALIDATE CONSTRAINT users_email_normalized_check;

CREATE UNIQUE INDEX IF NOT EXISTS users_email_normalized_uidx
    ON users (lower(btrim(email)));

CREATE TABLE IF NOT EXISTS document_embeddings (
    langchain_id UUID PRIMARY KEY,
    content TEXT NOT NULL,
    embedding vector(384) NOT NULL,
    user_id TEXT NOT NULL,
    langchain_metadata JSON
);

ALTER TABLE document_embeddings
    ADD COLUMN IF NOT EXISTS user_id TEXT;

UPDATE document_embeddings
SET user_id = langchain_metadata->>'user_id'
WHERE user_id IS NULL
  AND langchain_metadata->>'user_id' IS NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'document_embeddings_user_id_required'
          AND conrelid = 'public.document_embeddings'::regclass
    ) THEN
        ALTER TABLE document_embeddings
            ADD CONSTRAINT document_embeddings_user_id_required
            CHECK (user_id IS NOT NULL) NOT VALID;
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS document_embeddings_user_id_idx
    ON document_embeddings (user_id);

CREATE INDEX IF NOT EXISTS document_embeddings_user_source_idx
    ON document_embeddings (user_id, ((langchain_metadata->>'source')));

CREATE INDEX IF NOT EXISTS document_embeddings_embedding_hnsw_idx
    ON document_embeddings
    USING hnsw (embedding vector_cosine_ops);
