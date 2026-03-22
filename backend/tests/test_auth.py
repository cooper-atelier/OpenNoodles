"""Tests for app.auth — JWT verification via Supabase."""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import HTTPException

from app.auth import get_current_user


@pytest.fixture()
def mock_auth_supabase():
    with patch("app.auth._supabase") as mock_sb:
        yield mock_sb


class TestGetCurrentUser:
    @pytest.mark.asyncio
    async def test_valid_token(self, mock_auth_supabase):
        mock_user = MagicMock()
        mock_user.user.id = "user-123"
        mock_auth_supabase.auth.get_user.return_value = mock_user

        request = MagicMock()
        request.headers.get.return_value = "Bearer valid-token"

        result = await get_current_user(request)
        assert result == "user-123"
        mock_auth_supabase.auth.get_user.assert_called_once_with("valid-token")

    @pytest.mark.asyncio
    async def test_missing_auth_header(self):
        request = MagicMock()
        request.headers.get.return_value = None

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(request)
        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_no_bearer_prefix(self):
        request = MagicMock()
        request.headers.get.return_value = "Token abc"

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(request)
        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_invalid_token_none_user(self, mock_auth_supabase):
        mock_response = MagicMock()
        mock_response.user = None
        mock_auth_supabase.auth.get_user.return_value = mock_response

        request = MagicMock()
        request.headers.get.return_value = "Bearer bad-token"

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(request)
        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_supabase_exception(self, mock_auth_supabase):
        mock_auth_supabase.auth.get_user.side_effect = Exception("network error")

        request = MagicMock()
        request.headers.get.return_value = "Bearer some-token"

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(request)
        assert exc_info.value.status_code == 401
        assert "Auth failed" in exc_info.value.detail

    @pytest.mark.asyncio
    @pytest.mark.parametrize("endpoint,method", [
        ("/api/threads", "GET"),
        ("/api/threads", "POST"),
        ("/api/documents", "GET"),
        ("/api/settings", "GET"),
    ])
    async def test_protected_endpoints_401_without_auth(self, endpoint, method):
        """All protected endpoints return 401 without valid auth."""
        from httpx import ASGITransport, AsyncClient
        from tests.conftest import app

        # Remove any auth override
        app.dependency_overrides.pop(get_current_user, None)
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            resp = await getattr(ac, method.lower())(endpoint)
            assert resp.status_code == 401
