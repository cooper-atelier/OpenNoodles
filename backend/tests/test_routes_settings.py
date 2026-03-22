"""Tests for app.routes.settings — global settings with admin guard."""

from unittest.mock import patch, MagicMock

from tests.conftest import make_supabase_response


def _mock_table_chain(**overrides):
    """Create a mock chain for Supabase table operations."""
    chain = MagicMock()
    chain.execute.return_value = make_supabase_response(overrides.get("data", []))
    for method in ("select", "insert", "update", "delete", "upsert",
                   "eq", "in_", "order", "limit", "single"):
        getattr(chain, method).return_value = chain
    return chain


SAVED_ROW = {
    "id": 1,
    "llm_base_url": "https://custom.example.com/v1",
    "llm_api_key": "sk-custom-key-1234",
    "llm_model": "custom-model",
    "embedding_base_url": "https://embed.example.com/v1",
    "embedding_api_key": "sk-embed-key-5678",
    "embedding_model": "custom-embed",
    "embedding_dimension": 768,
}


class TestGetSettings:
    @patch("app.routes.settings._supabase")
    async def test_returns_env_defaults_when_no_saved_row(self, mock_sb, admin_client):
        """GET /api/settings with no saved row returns .env defaults."""
        chain = _mock_table_chain(data=[])
        mock_sb.table.return_value = chain

        resp = await admin_client.get("/api/settings")
        assert resp.status_code == 200
        data = resp.json()
        assert "llm_base_url" in data
        assert "llm_model" in data
        assert "llm_api_key_set" in data
        assert data["is_admin"] is True

    @patch("app.routes.settings._supabase")
    async def test_returns_saved_global_settings(self, mock_sb, admin_client):
        """GET /api/settings with a saved row returns global values."""
        chain = _mock_table_chain(data=[SAVED_ROW])
        mock_sb.table.return_value = chain

        resp = await admin_client.get("/api/settings")
        assert resp.status_code == 200
        data = resp.json()
        assert data["llm_base_url"] == "https://custom.example.com/v1"
        assert data["llm_model"] == "custom-model"
        assert data["embedding_model"] == "custom-embed"
        assert data["embedding_dimension"] == 768

    @patch("app.routes.settings._supabase")
    async def test_non_admin_can_read_settings(self, mock_sb, non_admin_client):
        """Non-admin users can read settings (GET succeeds)."""
        chain = _mock_table_chain(data=[])
        mock_sb.table.return_value = chain

        resp = await non_admin_client.get("/api/settings")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_admin"] is False

    @patch("app.routes.settings._supabase")
    async def test_api_key_masking(self, mock_sb, admin_client):
        """API keys should be masked, showing only last 4 chars."""
        chain = _mock_table_chain(data=[SAVED_ROW])
        mock_sb.table.return_value = chain

        resp = await admin_client.get("/api/settings")
        data = resp.json()
        assert data["llm_api_key_set"] is True
        assert data["llm_api_key_masked"] == "****1234"
        assert data["embedding_api_key_set"] is True
        assert data["embedding_api_key_masked"] == "****5678"


    @patch("app.routes.settings._supabase")
    async def test_non_admin_sees_masked_base_urls(self, mock_sb, non_admin_client):
        """Non-admin users should see masked base URLs, not full values."""
        chain = _mock_table_chain(data=[SAVED_ROW])
        mock_sb.table.return_value = chain

        resp = await non_admin_client.get("/api/settings")
        assert resp.status_code == 200
        data = resp.json()
        # Base URLs should be masked for non-admins
        assert data["llm_base_url"] == "https://custom.example.com/****"
        assert data["embedding_base_url"] == "https://embed.example.com/****"

    @patch("app.routes.settings._supabase")
    async def test_admin_sees_full_base_urls(self, mock_sb, admin_client):
        """Admin users should see full base URLs."""
        chain = _mock_table_chain(data=[SAVED_ROW])
        mock_sb.table.return_value = chain

        resp = await admin_client.get("/api/settings")
        assert resp.status_code == 200
        data = resp.json()
        assert data["llm_base_url"] == "https://custom.example.com/v1"
        assert data["embedding_base_url"] == "https://embed.example.com/v1"


class TestUpdateSettings:
    @patch("app.routes.settings._supabase")
    async def test_admin_can_update_settings(self, mock_sb, admin_client):
        """PATCH /api/settings succeeds for admin users."""
        chain = _mock_table_chain(data=[])
        mock_sb.table.return_value = chain

        resp = await admin_client.patch(
            "/api/settings",
            json={"llm_model": "gpt-4o-mini"},
        )
        assert resp.status_code == 200

    @patch("app.routes.settings._supabase")
    async def test_non_admin_cannot_update_settings(self, mock_sb, non_admin_client):
        """PATCH /api/settings returns 403 for non-admin users."""
        resp = await non_admin_client.patch(
            "/api/settings",
            json={"llm_model": "gpt-4o-mini"},
        )
        assert resp.status_code == 403
        assert resp.json()["detail"] == "Admin access required"

    @patch("app.routes.settings._supabase")
    async def test_update_existing_global_settings(self, mock_sb, admin_client):
        """PATCH with existing settings updates global_settings row."""
        chain = _mock_table_chain(data=[SAVED_ROW])
        mock_sb.table.return_value = chain

        resp = await admin_client.patch(
            "/api/settings",
            json={"llm_model": "updated-model", "embedding_dimension": 512},
        )
        assert resp.status_code == 200
        chain.update.assert_called()

    @patch("app.routes.settings._supabase")
    async def test_no_update_fields_skips_write(self, mock_sb, admin_client):
        """PATCH with empty body skips DB write."""
        chain = _mock_table_chain(data=[])
        mock_sb.table.return_value = chain

        resp = await admin_client.patch("/api/settings", json={})
        assert resp.status_code == 200
        chain.insert.assert_not_called()
        chain.update.assert_not_called()


class TestGetProfile:
    async def test_admin_profile(self, admin_client):
        """GET /api/profile returns admin profile."""
        resp = await admin_client.get("/api/profile")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_admin"] is True
        assert "user_id" in data
        assert "email" in data

    async def test_non_admin_profile(self, non_admin_client):
        """GET /api/profile returns non-admin profile."""
        resp = await non_admin_client.get("/api/profile")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_admin"] is False


class TestGetGlobalSettings:
    @patch("app.routes.settings._supabase")
    def test_returns_defaults_when_no_row(self, mock_sb):
        """get_global_settings returns .env defaults when no DB row."""
        from app.routes.settings import get_global_settings
        from app.config import settings

        chain = _mock_table_chain(data=[])
        mock_sb.table.return_value = chain

        result = get_global_settings()
        assert result["llm_base_url"] == settings.llm_base_url
        assert result["llm_model"] == settings.llm_model

    @patch("app.routes.settings._supabase")
    def test_db_values_override_defaults(self, mock_sb):
        """get_global_settings merges DB values over defaults."""
        from app.routes.settings import get_global_settings

        chain = _mock_table_chain(data=[SAVED_ROW])
        mock_sb.table.return_value = chain

        result = get_global_settings()
        assert result["llm_base_url"] == "https://custom.example.com/v1"
        assert result["llm_model"] == "custom-model"
        assert result["llm_api_key"] == "sk-custom-key-1234"


class TestMaskApiKey:
    def test_mask_normal_key(self):
        from app.routes.settings import _mask_api_key
        assert _mask_api_key("sk-abcdefgh1234") == "****1234"

    def test_mask_short_key(self):
        from app.routes.settings import _mask_api_key
        assert _mask_api_key("ab") == "****"

    def test_mask_empty_key(self):
        from app.routes.settings import _mask_api_key
        assert _mask_api_key("") == ""


class TestMaskUrl:
    def test_mask_normal_url(self):
        from app.routes.settings import _mask_url
        assert _mask_url("https://api.openai.com/v1") == "https://api.openai.com/****"

    def test_mask_url_with_port(self):
        from app.routes.settings import _mask_url
        assert _mask_url("http://localhost:1234/v1") == "http://localhost/****"

    def test_mask_empty_url(self):
        from app.routes.settings import _mask_url
        assert _mask_url("") == ""
