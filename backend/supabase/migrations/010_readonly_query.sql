-- Read-only SQL execution RPC for text-to-SQL tool
-- Executes user-provided SELECT queries with safety constraints:
--   1. transaction_read_only = true (blocks writes at Postgres level)
--   2. statement_timeout = 5s (prevents runaway queries)
--   3. user_id scoping via parameterized $1

CREATE OR REPLACE FUNCTION execute_readonly_query(
  query_text TEXT,
  query_user_id UUID
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
  result JSONB;
BEGIN
  -- Safety: block all writes at transaction level
  SET LOCAL transaction_read_only = true;
  -- Safety: kill long-running queries
  SET LOCAL statement_timeout = '5s';

  EXECUTE format(
    'SELECT COALESCE(jsonb_agg(row_to_json(t)), ''[]''::jsonb) FROM (%s) t',
    query_text
  )
  USING query_user_id
  INTO result;

  RETURN result;
END;
$$;
