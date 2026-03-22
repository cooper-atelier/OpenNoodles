-- Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- documents table
CREATE TABLE documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id),
    filename text NOT NULL,
    file_size bigint NOT NULL,
    mime_type text NOT NULL,
    storage_path text NOT NULL,
    status text NOT NULL DEFAULT 'queued'
        CHECK (status IN ('queued', 'processing', 'complete', 'error')),
    error_message text,
    chunk_count int NOT NULL DEFAULT 0,
    content_hash text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_documents_user_id ON documents(user_id);

-- chunks table
CREATE TABLE chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES auth.users(id),
    content text NOT NULL,
    chunk_index int NOT NULL,
    embedding vector(1024),
    token_count int,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_chunks_document_id ON chunks(document_id);
CREATE INDEX idx_chunks_user_id ON chunks(user_id);
CREATE INDEX idx_chunks_embedding ON chunks
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- RLS: documents
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
CREATE POLICY documents_select ON documents FOR SELECT USING (user_id = auth.uid());
CREATE POLICY documents_insert ON documents FOR INSERT WITH CHECK (user_id = auth.uid());
CREATE POLICY documents_update ON documents FOR UPDATE USING (user_id = auth.uid());
CREATE POLICY documents_delete ON documents FOR DELETE USING (user_id = auth.uid());

-- RLS: chunks
ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
CREATE POLICY chunks_select ON chunks FOR SELECT USING (user_id = auth.uid());
CREATE POLICY chunks_insert ON chunks FOR INSERT WITH CHECK (user_id = auth.uid());
CREATE POLICY chunks_delete ON chunks FOR DELETE USING (user_id = auth.uid());

-- Vector similarity search function
CREATE OR REPLACE FUNCTION match_chunks(
    query_embedding vector(1536),
    match_user_id uuid,
    match_count int DEFAULT 10,
    match_threshold float DEFAULT 0.7
)
RETURNS TABLE (
    id uuid,
    document_id uuid,
    content text,
    chunk_index int,
    similarity float
)
LANGUAGE sql STABLE
AS $$
    SELECT
        c.id,
        c.document_id,
        c.content,
        c.chunk_index,
        1 - (c.embedding <=> query_embedding) AS similarity
    FROM chunks c
    WHERE c.user_id = match_user_id
      AND 1 - (c.embedding <=> query_embedding) > match_threshold
    ORDER BY c.embedding <=> query_embedding
    LIMIT match_count;
$$;
