-- threads table
CREATE TABLE IF NOT EXISTS threads (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id),
    title text NOT NULL DEFAULT 'New Chat',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- messages table
CREATE TABLE IF NOT EXISTS messages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    thread_id uuid NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES auth.users(id),
    role text NOT NULL CHECK (role IN ('user', 'assistant')),
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_threads_user_id ON threads(user_id);
CREATE INDEX IF NOT EXISTS idx_messages_thread_id ON messages(thread_id);

-- RLS: threads
ALTER TABLE threads ENABLE ROW LEVEL SECURITY;

CREATE POLICY threads_select ON threads FOR SELECT USING (user_id = auth.uid());
CREATE POLICY threads_insert ON threads FOR INSERT WITH CHECK (user_id = auth.uid());
CREATE POLICY threads_update ON threads FOR UPDATE USING (user_id = auth.uid());
CREATE POLICY threads_delete ON threads FOR DELETE USING (user_id = auth.uid());

-- RLS: messages
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;

CREATE POLICY messages_select ON messages FOR SELECT USING (user_id = auth.uid());
CREATE POLICY messages_insert ON messages FOR INSERT WITH CHECK (user_id = auth.uid());
CREATE POLICY messages_update ON messages FOR UPDATE USING (user_id = auth.uid());
CREATE POLICY messages_delete ON messages FOR DELETE USING (user_id = auth.uid());
