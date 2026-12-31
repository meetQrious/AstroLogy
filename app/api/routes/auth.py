from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _cookie_secure() -> bool:
    settings = get_settings()
    if settings.refresh_cookie_secure is not None:
        return settings.refresh_cookie_secure
    return settings.app_env.lower() == "production"


def _set_refresh_cookie(response: Response, raw_refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw_refresh_token,
        httponly=True,
        secure=_cookie_secure(),
        samesite=settings.refresh_cookie_samesite,  # type: ignore[arg-type]
        path="/api/auth",
        max_age=settings.refresh_token_expire_days * 86400,
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        httponly=True,
        secure=_cookie_secure(),
        samesite=settings.refresh_cookie_samesite,  # type: ignore[arg-type]
        path="/api/auth",
    )


def _token_response(access_token: str) -> TokenResponse:
    settings = get_settings()
    return TokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Register a new user, return an access token, and set the HttpOnly refresh cookie."""
    user = await auth_service.register_user(db, payload.email, payload.password)
    access_token, raw_refresh, _ = await auth_service.issue_token_pair(db, user.id)
    _set_refresh_cookie(response, raw_refresh)
    return _token_response(access_token)


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Authenticate an existing user, return an access token, and set the HttpOnly cookie."""
    access_token, raw_refresh = await auth_service.authenticate_user(
        db, payload.email, payload.password
    )
    _set_refresh_cookie(response, raw_refresh)
    return _token_response(access_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Rotate the refresh token (from HttpOnly cookie or optional body) for a new token pair."""
    settings = get_settings()
    raw_token = request.cookies.get(settings.refresh_cookie_name)
    if not raw_token and payload is not None:
        raw_token = payload.refresh_token

    try:
        access_token, new_raw_refresh = await auth_service.rotate_refresh_token(
            db, raw_token or ""
        )
    except HTTPException:
        _clear_refresh_cookie(response)
        raise

    _set_refresh_cookie(response, new_raw_refresh)
    return _token_response(access_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = Body(default=None),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Revoke the current refresh token session and clear the HttpOnly refresh cookie."""
    settings = get_settings()
    raw_token = request.cookies.get(settings.refresh_cookie_name)
    if not raw_token and payload is not None:
        raw_token = payload.refresh_token

    await auth_service.revoke_refresh_token(db, raw_token)
    _clear_refresh_cookie(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated user's profile."""
    return current_user
