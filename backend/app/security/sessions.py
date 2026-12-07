import secrets
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID

from fastapi import Request, Response
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import UserSession

SESSION_COOKIE_NAME = "anvay_session"
SESSION_DURATION = timedelta(days=7)


def hash_session_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def create_session(db: Session, user_id: UUID) -> str:
    now = datetime.now(UTC)
    db.execute(delete(UserSession).where(UserSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    db.add(
        UserSession(
            user_id=user_id,
            token_hash=hash_session_token(token),
            created_at=now,
            expires_at=now + SESSION_DURATION,
        )
    )
    return token


def revoke_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(
            delete(UserSession).where(
                UserSession.token_hash == hash_session_token(token)
            )
        )


def set_session_cookie(response: Response, request: Request, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=int(SESSION_DURATION.total_seconds()),
        httponly=True,
        secure=settings.ENVIRONMENT == "production" or request.url.scheme == "https",
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response, request: Request) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=settings.ENVIRONMENT == "production" or request.url.scheme == "https",
        samesite="lax",
        path="/",
    )
