-- 005_record_manager.sql
-- Add record manager columns and extend status constraint to include 'skipped'

-- New columns for tracking document re-uploads
ALTER TABLE documents ADD COLUMN IF NOT EXISTS previous_hash text;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS last_processed_at timestamptz;

-- Drop old status constraint and add updated one with 'skipped'
ALTER TABLE documents DROP CONSTRAINT IF EXISTS documents_status_check;
ALTER TABLE documents ADD CONSTRAINT documents_status_check
  CHECK (status IN ('queued', 'processing', 'complete', 'error', 'skipped'));
