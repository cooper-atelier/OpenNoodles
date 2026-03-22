"""Shared fixtures for OpenNoodles backend tests.

CRITICAL: Environment variables must be set BEFORE any `app.*` imports because
several modules (auth, retrieval, ingestion, routes) create Supabase/OpenAI
clients at import time.
"""

import os

# ── Set dummy env vars BEFORE importing anything from `app` ──────────────────
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")
os.environ.setdefault("SUPABASE_SERVICE_KEY", "test-service-key")
os.environ.setdefault("LLM_BASE_URL", "http://localhost:1234/v1")
os.environ.setdefault("LLM_API_KEY", "test-llm-key")
os.environ.setdefault("EMBEDDING_BASE_URL", "http://localhost:1234/v1")
os.environ.setdefault("EMBEDDING_API_KEY", "test-embed-key")
os.environ.setdefault("LANGCHAIN_TRACING_V2", "false")
os.environ.setdefault("LANGCHAIN_API_KEY", "test-langsmith-key")

# ── Mock supabase.create_client globally so module-level calls don't hit a real server ──
from unittest.mock import MagicMock, patch

_mock_supabase_instance = MagicMock()
# documents.py calls _supabase.storage.get_bucket("documents") at import — mock it
_mock_supabase_instance.storage.get_bucket.return_value = MagicMock()

with patch("supabase.create_client", return_value=_mock_supabase_instance):
    from app.main import app  # noqa: E402
    from app.auth import get_current_user, get_current_user_profile, UserProfile  # noqa: E402
    from app.text_to_sql import validate_sql as _  # noqa: E402, F401
    from app.web_search import search_web as __  # noqa: E402, F401

# ── Now safe to import everything else ───────────────────────────────────────
import pytest
from httpx import ASGITransport, AsyncClient

TEST_USER_ID = "test-user-id-123"
TEST_ADMIN_EMAIL = "admin@test.com"
TEST_USER_EMAIL = "user@test.com"


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_supabase_response(data):
    """Create a mock Supabase response with .data attribute."""
    resp = MagicMock()
    resp.data = data
    return resp


def configure_table_chain(mock_sb, table_name, data):
    """Configure a mock Supabase table().select()...execute() chain to return data."""
    chain = MagicMock()
    chain.execute.return_value = make_supabase_response(data)
    # Make every chained method return the same chain
    for method in ("select", "insert", "update", "delete", "eq", "in_",
                   "order", "limit", "single", "contains"):
        getattr(chain, method).return_value = chain
    mock_sb.table.return_value = chain
    return chain


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture()
def mock_supabase():
    """Return a fresh MagicMock for Supabase client."""
    mock = MagicMock()
    mock.storage.get_bucket.return_value = MagicMock()
    return mock


@pytest.fixture()
def mock_openai_client():
    """Return a fresh MagicMock for OpenAI client."""
    return MagicMock()


@pytest.fixture()
def auth_override():
    """Override FastAPI's get_current_user to return a test user ID."""
    app.dependency_overrides[get_current_user] = lambda: TEST_USER_ID
    yield
    app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture()
def admin_profile_override():
    """Override get_current_user_profile to return an admin profile."""
    app.dependency_overrides[get_current_user_profile] = lambda: UserProfile(
        user_id=TEST_USER_ID, email=TEST_ADMIN_EMAIL, is_admin=True,
    )
    yield
    app.dependency_overrides.pop(get_current_user_profile, None)


@pytest.fixture()
def non_admin_profile_override():
    """Override get_current_user_profile to return a non-admin profile."""
    app.dependency_overrides[get_current_user_profile] = lambda: UserProfile(
        user_id=TEST_USER_ID, email=TEST_USER_EMAIL, is_admin=False,
    )
    yield
    app.dependency_overrides.pop(get_current_user_profile, None)


@pytest.fixture()
async def client(auth_override):
    """Async httpx test client with auth overridden."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture()
async def admin_client(admin_profile_override):
    """Async httpx test client with admin profile override."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture()
async def non_admin_client(non_admin_profile_override):
    """Async httpx test client with non-admin profile override."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture()
def sample_thread():
    return {
        "id": "thread-1",
        "user_id": TEST_USER_ID,
        "title": "Test Thread",
        "created_at": "2025-01-01T00:00:00Z",
        "updated_at": "2025-01-01T00:00:00Z",
    }


@pytest.fixture()
def sample_message():
    return {
        "id": "msg-1",
        "thread_id": "thread-1",
        "user_id": TEST_USER_ID,
        "role": "user",
        "content": "Hello",
        "created_at": "2025-01-01T00:00:00Z",
    }


@pytest.fixture()
def sample_document():
    return {
        "id": "doc-1",
        "user_id": TEST_USER_ID,
        "filename": "test.txt",
        "file_size": 100,
        "mime_type": "text/plain",
        "storage_path": f"{TEST_USER_ID}/abc.txt",
        "status": "queued",
        "chunk_count": 0,
        "created_at": "2025-01-01T00:00:00Z",
        "error_message": None,
        "metadata": None,
    }


@pytest.fixture()
def sample_chunks():
    return [
        {
            "id": "chunk-1",
            "document_id": "doc-1",
            "content": "Hello world",
            "chunk_index": 0,
            "embedding": [0.1] * 1536,
            "token_count": 3,
        },
        {
            "id": "chunk-2",
            "document_id": "doc-1",
            "content": "Goodbye world",
            "chunk_index": 1,
            "embedding": [0.2] * 1536,
            "token_count": 3,
        },
    ]
