"""Authentication API routes."""

from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel, Field

from api.auth import create_access_token
from config import settings
from tools.validation import validate_user_id

router = APIRouter(prefix="/api/auth", tags=["auth"])


class TokenRequest(BaseModel):
    userId: str = Field(..., min_length=1, max_length=64)


class TokenResponse(BaseModel):
    accessToken: str
    tokenType: str = "bearer"
    userId: str
    expiresInHours: int


@router.post("/token", response_model=TokenResponse)
def issue_token(
    body: TokenRequest,
    x_registration_key: str | None = Header(None, alias="X-Registration-Key"),
):
    """Issue a JWT for the given userId.

    When AUTH_REQUIRED=true, callers must provide X-Registration-Key matching
    REGISTRATION_KEY env var.
    """
    if settings.auth_required:
        if not settings.registration_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Token issuance is disabled (REGISTRATION_KEY not set)",
            )
        if x_registration_key != settings.registration_key:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid registration key",
            )

    user_id = validate_user_id(body.userId)
    token = create_access_token(user_id)
    return TokenResponse(
        accessToken=token,
        userId=user_id,
        expiresInHours=settings.jwt_expire_hours,
    )
