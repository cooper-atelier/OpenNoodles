-- Migration 004: profiles table + global_settings (replaces user_settings)

-- ── profiles table ──────────────────────────────────────────────────────────
CREATE TABLE profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email TEXT NOT NULL,
    is_admin BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Authenticated users can read all profiles"
    ON profiles FOR SELECT
    TO authenticated
    USING (true);

CREATE POLICY "Users can update own profile"
    ON profiles FOR UPDATE
    TO authenticated
    USING (auth.uid() = id);

-- Auto-create profile on signup
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.profiles (id, email, is_admin)
    VALUES (NEW.id, NEW.email, FALSE);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW
    EXECUTE FUNCTION public.handle_new_user();

-- ── global_settings table (single-row) ──────────────────────────────────────
CREATE TABLE global_settings (
    id SERIAL PRIMARY KEY,
    llm_base_url TEXT,
    llm_api_key TEXT,
    llm_model TEXT,
    embedding_base_url TEXT,
    embedding_api_key TEXT,
    embedding_model TEXT,
    embedding_dimension INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Enforce single row
CREATE UNIQUE INDEX global_settings_singleton ON global_settings ((true));

-- Auto-update updated_at
CREATE OR REPLACE FUNCTION update_global_settings_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER set_global_settings_updated_at
    BEFORE UPDATE ON global_settings
    FOR EACH ROW
    EXECUTE FUNCTION update_global_settings_timestamp();

ALTER TABLE global_settings ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Authenticated users can read global settings"
    ON global_settings FOR SELECT
    TO authenticated
    USING (true);

-- ── Drop old user_settings table ────────────────────────────────────────────
DROP TABLE IF EXISTS user_settings;
