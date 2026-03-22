-- 006_fix_cascade_and_admin.sql
-- Fix: add ON DELETE CASCADE to all auth.users FK references
-- Fix: add INSERT policy on profiles for service-role operations

-- ── threads.user_id ────────────────────────────────────────────────────────
ALTER TABLE threads DROP CONSTRAINT IF EXISTS threads_user_id_fkey;
ALTER TABLE threads
    ADD CONSTRAINT threads_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE;

-- ── messages.user_id ───────────────────────────────────────────────────────
ALTER TABLE messages DROP CONSTRAINT IF EXISTS messages_user_id_fkey;
ALTER TABLE messages
    ADD CONSTRAINT messages_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE;

-- ── documents.user_id ──────────────────────────────────────────────────────
ALTER TABLE documents DROP CONSTRAINT IF EXISTS documents_user_id_fkey;
ALTER TABLE documents
    ADD CONSTRAINT documents_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE;

-- ── chunks.user_id ─────────────────────────────────────────────────────────
ALTER TABLE chunks DROP CONSTRAINT IF EXISTS chunks_user_id_fkey;
ALTER TABLE chunks
    ADD CONSTRAINT chunks_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES auth.users(id) ON DELETE CASCADE;

-- ── Profiles: add INSERT policy (trigger uses SECURITY DEFINER, but ───────
-- the backend auto-create path needs this if service key goes through RLS)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE tablename = 'profiles' AND policyname = 'Service can insert profiles'
    ) THEN
        CREATE POLICY "Service can insert profiles"
            ON profiles FOR INSERT
            WITH CHECK (true);
    END IF;
END
$$;
