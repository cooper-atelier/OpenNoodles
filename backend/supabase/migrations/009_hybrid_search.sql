-- 009_hybrid_search.sql
-- Add full-text search (tsvector) to chunks for hybrid retrieval

-- 1. Add fts column
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS fts tsvector;

-- 2. Backfill existing rows
UPDATE chunks SET fts = to_tsvector('english', content) WHERE fts IS NULL;

-- 3. GIN index for fast full-text search
CREATE INDEX IF NOT EXISTS idx_chunks_fts ON chunks USING GIN (fts);

-- 4. Trigger to auto-populate fts on INSERT/UPDATE
CREATE OR REPLACE FUNCTION chunks_fts_update() RETURNS trigger AS $$
BEGIN
  NEW.fts := to_tsvector('english', NEW.content);
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS chunks_fts_update ON chunks;
CREATE TRIGGER chunks_fts_update
  BEFORE INSERT OR UPDATE OF content ON chunks
  FOR EACH ROW
  EXECUTE FUNCTION chunks_fts_update();

-- 5. RPC for full-text search
CREATE OR REPLACE FUNCTION match_chunks_fts(
  query_text text,
  match_user_id uuid,
  match_count int DEFAULT 20,
  filter_document_ids uuid[] DEFAULT NULL
)
RETURNS TABLE (
  id uuid,
  document_id uuid,
  content text,
  chunk_index int,
  rank float
)
LANGUAGE sql STABLE
AS $$
  SELECT
    c.id,
    c.document_id,
    c.content,
    c.chunk_index,
    ts_rank_cd(c.fts, plainto_tsquery('english', query_text)) AS rank
  FROM chunks c
  JOIN documents d ON d.id = c.document_id
  WHERE d.user_id = match_user_id
    AND c.fts @@ plainto_tsquery('english', query_text)
    AND (filter_document_ids IS NULL OR c.document_id = ANY(filter_document_ids))
  ORDER BY rank DESC
  LIMIT match_count;
$$;
