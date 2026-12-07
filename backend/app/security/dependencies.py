from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models import User, UserRole, UserSession, utc_now
from app.security.sessions import SESSION_COOKIE_NAME, hash_session_token


def optional_current_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> User | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None

    return db.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_hash == hash_session_token(token),
            UserSession.expires_at > utc_now(),
            User.status.in_(("guest", "active")),
        )
    )


def current_user(
    user: Annotated[User | None, Depends(optional_current_user)],
) -> User:
    if user is None:
        raise AppError(401, "unauthenticated", "Authentication is required.")
    return user


def require_role(
    role: Literal["student", "guide", "admin"],
) -> Callable[..., User]:
    def dependency(
        user: Annotated[User, Depends(current_user)],
        db: Annotated[Session, Depends(get_db)],
    ) -> User:
        has_role = db.scalar(
            select(UserRole.user_id).where(
                UserRole.user_id == user.id,
                UserRole.role == role,
            )
        )
        if has_role is None:
            raise AppError(403, "forbidden", "You do not have permission.")
        return user

    return dependency


def require_registered(user: Annotated[User, Depends(current_user)]) -> User:
    if user.status != "active":
        raise AppError(
            403, "registration_required", "A registered account is required."
        )
    return user
