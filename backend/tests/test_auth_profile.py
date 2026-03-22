"""Tests for app.auth — UserProfile and get_current_user_profile logic."""

from unittest.mock import patch, MagicMock, AsyncMock

import pytest
from fastapi import HTTPException

from tests.conftest import TEST_USER_ID, make_supabase_response


def _make_mock_user(user_id=TEST_USER_ID, email="test@example.com"):
    """Create a mock Supabase user object."""
    user = MagicMock()
    user.id = user_id
    user.email = email
    return user


def _make_mock_request(token="valid-token"):
    """Create a mock FastAPI request with Authorization header."""
    request = MagicMock()
    request.headers = {"Authorization": f"Bearer {token}"}
    return request


class TestGetCurrentUserProfile:
    @patch("app.auth.settings")
    @patch("app.auth._supabase")
    async def test_returns_existing_profile(self, mock_sb, mock_settings):
        """Returns profile when it exists in the profiles table."""
        from app.auth import get_current_user_profile

        mock_settings.admin_email = ""
        mock_user = _make_mock_user()
        user_response = MagicMock()
        user_response.user = mock_user
        mock_sb.auth.get_user.return_value = user_response

        # Profile exists
        profile_chain = MagicMock()
        profile_chain.execute.return_value = make_supabase_response(
            [{"id": TEST_USER_ID, "email": "test@example.com", "is_admin": False}]
        )
        profile_chain.eq.return_value = profile_chain
        profile_chain.select.return_value = profile_chain
        mock_sb.table.return_value = profile_chain

        request = _make_mock_request()
        result = await get_current_user_profile(request)

        assert result.user_id == TEST_USER_ID
        assert result.email == "test@example.com"
        assert result.is_admin is False

    @patch("app.auth.settings")
    @patch("app.auth._supabase")
    async def test_creates_profile_when_missing(self, mock_sb, mock_settings):
        """Auto-creates profile row for pre-trigger users."""
        from app.auth import get_current_user_profile

        mock_settings.admin_email = ""
        mock_user = _make_mock_user()
        user_response = MagicMock()
        user_response.user = mock_user
        mock_sb.auth.get_user.return_value = user_response

        # First call: no profile (select returns empty)
        # Second call: insert returns the new row
        select_chain = MagicMock()
        select_chain.execute.return_value = make_supabase_response([])
        select_chain.eq.return_value = select_chain
        select_chain.select.return_value = select_chain

        insert_chain = MagicMock()
        insert_chain.execute.return_value = make_supabase_response(
            [{"id": TEST_USER_ID, "email": "test@example.com", "is_admin": False}]
        )
        insert_chain.insert.return_value = insert_chain

        # table() returns select_chain first, insert_chain second
        mock_sb.table.side_effect = [select_chain, insert_chain]

        request = _make_mock_request()
        result = await get_current_user_profile(request)

        assert result.user_id == TEST_USER_ID
        assert result.is_admin is False
        insert_chain.insert.assert_called_once()

    @patch("app.auth.settings")
    @patch("app.auth._supabase")
    async def test_promotes_to_admin_when_email_matches(self, mock_sb, mock_settings):
        """Promotes user to admin when email matches ADMIN_EMAIL."""
        from app.auth import get_current_user_profile

        mock_settings.admin_email = "admin@example.com"
        mock_user = _make_mock_user(email="admin@example.com")
        user_response = MagicMock()
        user_response.user = mock_user
        mock_sb.auth.get_user.return_value = user_response

        # Profile exists but not admin
        profile_chain = MagicMock()
        profile_chain.execute.return_value = make_supabase_response(
            [{"id": TEST_USER_ID, "email": "admin@example.com", "is_admin": False}]
        )
        profile_chain.eq.return_value = profile_chain
        profile_chain.select.return_value = profile_chain

        # Update chain for promotion
        update_chain = MagicMock()
        update_chain.execute.return_value = make_supabase_response([])
        update_chain.eq.return_value = update_chain
        update_chain.update.return_value = update_chain

        mock_sb.table.side_effect = [profile_chain, update_chain]

        request = _make_mock_request()
        result = await get_current_user_profile(request)

        assert result.is_admin is True
        update_chain.update.assert_called_once_with({"is_admin": True})

    @patch("app.auth.settings")
    @patch("app.auth._supabase")
    async def test_does_not_promote_non_matching_email(self, mock_sb, mock_settings):
        """Does NOT promote when email doesn't match ADMIN_EMAIL."""
        from app.auth import get_current_user_profile

        mock_settings.admin_email = "admin@example.com"
        mock_user = _make_mock_user(email="user@example.com")
        user_response = MagicMock()
        user_response.user = mock_user
        mock_sb.auth.get_user.return_value = user_response

        profile_chain = MagicMock()
        profile_chain.execute.return_value = make_supabase_response(
            [{"id": TEST_USER_ID, "email": "user@example.com", "is_admin": False}]
        )
        profile_chain.eq.return_value = profile_chain
        profile_chain.select.return_value = profile_chain
        mock_sb.table.return_value = profile_chain

        request = _make_mock_request()
        result = await get_current_user_profile(request)

        assert result.is_admin is False

    async def test_rejects_missing_auth_header(self):
        """Raises 401 when Authorization header is missing."""
        from app.auth import get_current_user_profile

        request = MagicMock()
        request.headers = {}

        with pytest.raises(HTTPException) as exc_info:
            await get_current_user_profile(request)
        assert exc_info.value.status_code == 401

    @patch("app.auth.settings")
    @patch("app.auth._supabase")
    async def test_promotes_admin_case_insensitive(self, mock_sb, mock_settings):
        """Promotes user to admin even when email casing differs from ADMIN_EMAIL."""
        from app.auth import get_current_user_profile

        mock_settings.admin_email = "Admin@Example.COM"
        mock_user = _make_mock_user(email="admin@example.com")
        user_response = MagicMock()
        user_response.user = mock_user
        mock_sb.auth.get_user.return_value = user_response

        profile_chain = MagicMock()
        profile_chain.execute.return_value = make_supabase_response(
            [{"id": TEST_USER_ID, "email": "admin@example.com", "is_admin": False}]
        )
        profile_chain.eq.return_value = profile_chain
        profile_chain.select.return_value = profile_chain

        update_chain = MagicMock()
        update_chain.execute.return_value = make_supabase_response([])
        update_chain.eq.return_value = update_chain
        update_chain.update.return_value = update_chain

        mock_sb.table.side_effect = [profile_chain, update_chain]

        request = _make_mock_request()
        result = await get_current_user_profile(request)

        assert result.is_admin is True
