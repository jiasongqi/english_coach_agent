"""FastAPI dependencies for auth and user context."""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, Header, HTTPException, status

from api.auth import AuthUser, decode_access_token, extract_bearer_token
from api.user_context import resolve_user_memory_path
from config import settings


def get_current_user(
    authorization: Optional[str] = Header(None),
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
) -> AuthUser:
    """Resolve the current user from JWT or dev-mode headers."""
    token = extract_bearer_token(authorization)

    if token:
        return decode_access_token(token)

    if settings.auth_required:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Dev mode: allow X-User-Id header or fall back to default
    user_id = x_user_id or settings.default_user_id
    from tools.validation import validate_user_id

    return AuthUser(user_id=validate_user_id(user_id))


def get_memory_path(user: AuthUser = Depends(get_current_user)) -> str:
    """Return the memory directory for the authenticated user."""
    return resolve_user_memory_path(user.user_id)
