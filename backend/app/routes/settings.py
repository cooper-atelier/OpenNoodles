from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from supabase import create_client

from app.auth import UserProfile, get_current_user_profile
from app.config import settings

router = APIRouter()

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


def _mask_api_key(key: str) -> str:
    """Mask an API key, showing only the last 4 characters."""
    if not key:
        return ""
    if len(key) <= 4:
        return "****"
    return "****" + key[-4:]


def get_global_settings() -> dict:
    """Load global settings from DB, merged with .env defaults.

    Returns a dict with keys: llm_base_url, llm_api_key, llm_model,
    embedding_base_url, embedding_api_key, embedding_model, embedding_dimension.
    """
    defaults = {
        "llm_base_url": settings.llm_base_url,
        "llm_api_key": settings.llm_api_key,
        "llm_model": settings.llm_model,
        "embedding_base_url": settings.embedding_base_url,
        "embedding_api_key": settings.embedding_api_key,
        "embedding_model": settings.embedding_model,
        "embedding_dimension": settings.embedding_dimension,
    }

    result = (
        _supabase.table("global_settings")
        .select("*")
        .execute()
    )

    if not result.data:
        return defaults

    row = result.data[0]
    # DB values override defaults when not None/empty
    for key in defaults:
        val = row.get(key)
        if val is not None and val != "":
            defaults[key] = val

    return defaults


class SettingsResponse(BaseModel):
    llm_base_url: str
    llm_model: str
    llm_api_key_set: bool
    llm_api_key_masked: str
    embedding_base_url: str
    embedding_model: str
    embedding_api_key_set: bool
    embedding_api_key_masked: str
    embedding_dimension: int
    is_admin: bool


class SettingsUpdate(BaseModel):
    llm_base_url: Optional[str] = None
    llm_model: Optional[str] = None
    llm_api_key: Optional[str] = None
    embedding_base_url: Optional[str] = None
    embedding_model: Optional[str] = None
    embedding_api_key: Optional[str] = None
    embedding_dimension: Optional[int] = None


def _mask_url(url: str) -> str:
    """Mask a URL, showing only the scheme and host."""
    if not url:
        return ""
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.hostname}/****"
    except Exception:
        return "****"


def _build_response(merged: dict, is_admin: bool) -> SettingsResponse:
    return SettingsResponse(
        llm_base_url=merged["llm_base_url"] if is_admin else _mask_url(merged["llm_base_url"]),
        llm_model=merged["llm_model"],
        llm_api_key_set=bool(merged["llm_api_key"]),
        llm_api_key_masked=_mask_api_key(merged["llm_api_key"]),
        embedding_base_url=merged["embedding_base_url"] if is_admin else _mask_url(merged["embedding_base_url"]),
        embedding_model=merged["embedding_model"],
        embedding_api_key_set=bool(merged["embedding_api_key"]),
        embedding_api_key_masked=_mask_api_key(merged["embedding_api_key"]),
        embedding_dimension=merged["embedding_dimension"],
        is_admin=is_admin,
    )


@router.get("/settings", response_model=SettingsResponse)
async def get_settings(profile: UserProfile = Depends(get_current_user_profile)):
    merged = get_global_settings()
    return _build_response(merged, profile.is_admin)


@router.patch("/settings", response_model=SettingsResponse)
async def update_settings(
    body: SettingsUpdate,
    profile: UserProfile = Depends(get_current_user_profile),
):
    if not profile.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")

    # Build the row to upsert (only non-None fields)
    update_data: dict = {}
    for field in ("llm_base_url", "llm_model", "llm_api_key",
                  "embedding_base_url", "embedding_model", "embedding_api_key",
                  "embedding_dimension"):
        val = getattr(body, field)
        if val is not None:
            update_data[field] = val

    if update_data:
        # Check if a row exists
        existing = _supabase.table("global_settings").select("id").execute()
        if existing.data:
            _supabase.table("global_settings").update(
                update_data
            ).eq("id", existing.data[0]["id"]).execute()
        else:
            _supabase.table("global_settings").insert(update_data).execute()

    merged = get_global_settings()
    return _build_response(merged, profile.is_admin)


@router.get("/profile")
async def get_profile(profile: UserProfile = Depends(get_current_user_profile)):
    return {
        "user_id": profile.user_id,
        "email": profile.email,
        "is_admin": profile.is_admin,
    }
