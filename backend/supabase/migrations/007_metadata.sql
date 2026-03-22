-- Add metadata JSONB column to documents
ALTER TABLE documents ADD COLUMN IF NOT EXISTS metadata jsonb DEFAULT '{}';

-- GIN index for JSONB containment queries (@>)
CREATE INDEX IF NOT EXISTS idx_documents_metadata ON documents USING gin (metadata);

-- Drop the old 4-param match_chunks to avoid PostgREST overload ambiguity
DROP FUNCTION IF EXISTS match_chunks(vector, uuid, int, float);

-- Replace match_chunks to accept optional filter_document_ids
CREATE OR REPLACE FUNCTION match_chunks(
    query_embedding vector(1536),
    match_user_id uuid,
    match_count int DEFAULT 10,
    match_threshold float DEFAULT 0.7,
    filter_document_ids uuid[] DEFAULT NULL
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
      AND (filter_document_ids IS NULL OR c.document_id = ANY(filter_document_ids))
    ORDER BY c.embedding <=> query_embedding
    LIMIT match_count;
$$;
