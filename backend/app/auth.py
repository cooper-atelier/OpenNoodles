from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel
from supabase import create_client

import logging

from app.config import settings

logger = logging.getLogger(__name__)

_supabase = create_client(settings.supabase_url, settings.supabase_service_key)


class UserProfile(BaseModel):
    user_id: str
    email: str
    is_admin: bool


async def get_current_user(request: Request) -> str:
    """Verify Supabase JWT and return user ID."""
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid token")

    token = auth_header.split(" ", 1)[1]
    try:
        user_response = _supabase.auth.get_user(token)
        if not user_response or not user_response.user:
            raise HTTPException(status_code=401, detail="Invalid token")
        return user_response.user.id
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Auth failed: {e}")


async def get_current_user_profile(request: Request) -> UserProfile:
    """Verify JWT and return full UserProfile with is_admin flag.

    - Fetches profile from `profiles` table
    - Auto-creates profile row if missing (pre-trigger users)
    - Promotes to admin if email matches ADMIN_EMAIL env var
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid token")

    token = auth_header.split(" ", 1)[1]
    try:
        user_response = _supabase.auth.get_user(token)
        if not user_response or not user_response.user:
            raise HTTPException(status_code=401, detail="Invalid token")
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Auth failed: {e}")

    user = user_response.user
    user_id = user.id
    email = user.email or ""

    # Fetch profile
    result = (
        _supabase.table("profiles")
        .select("*")
        .eq("id", user_id)
        .execute()
    )

    if result.data:
        profile = result.data[0]
    else:
        # Auto-create profile (pre-trigger user)
        insert_result = (
            _supabase.table("profiles")
            .insert({"id": user_id, "email": email, "is_admin": False})
            .execute()
        )
        profile = insert_result.data[0]

    is_admin = profile.get("is_admin", False)

    # Promote to admin if email matches ADMIN_EMAIL
    if settings.admin_email and email.lower() == settings.admin_email.lower() and not is_admin:
        logger.info(f"Promoting user {email} to admin (matches ADMIN_EMAIL)")
        try:
            _supabase.table("profiles").update(
                {"is_admin": True}
            ).eq("id", user_id).execute()
            is_admin = True
        except Exception as e:
            logger.error(f"Failed to promote user {email} to admin: {e}")
    elif settings.admin_email and email.lower() == settings.admin_email.lower() and is_admin:
        logger.debug(f"User {email} already admin, skipping promotion")
    elif settings.admin_email:
        logger.debug(f"User {email} does not match ADMIN_EMAIL ({settings.admin_email})")
    else:
        logger.debug("ADMIN_EMAIL not set, skipping admin check")

    return UserProfile(user_id=user_id, email=email, is_admin=is_admin)
