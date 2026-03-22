-- Add sources JSONB column to messages for persisting citation data
ALTER TABLE messages ADD COLUMN IF NOT EXISTS sources jsonb DEFAULT NULL;
