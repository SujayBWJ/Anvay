from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import AppError
from app.models import User, UserRole
from app.schemas import LoginRequest, Me, RegisterRequest
from app.security.dependencies import current_user, optional_current_user
from app.security.passwords import hash_password, verify_password
from app.security.rate_limit import enforce_login_limit
from app.security.sessions import (
    SESSION_COOKIE_NAME,
    clear_session_cookie,
    create_session,
    revoke_session,
    set_session_cookie,
)

router = APIRouter()


def _me_response(user: User, db: Session) -> Me:
    roles = list(
        db.scalars(
            select(UserRole.role)
            .where(UserRole.user_id == user.id)
            .order_by(UserRole.role)
        )
    )
    return Me(
        id=user.id,
        display_name=user.display_name,
        email=user.email,
        status=user.status,
        roles=roles,
    )


def _email_conflict() -> AppError:
    return AppError(409, "email_exists", "An account with this email already exists.")


@router.post("/auth/guest", response_model=Me)
def create_guest(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> Me:
    revoke_session(db, request.cookies.get(SESSION_COOKIE_NAME))
    user = User(display_name="Guest", status="guest")
    db.add(user)
    db.flush()
    token = create_session(db, user.id)
    db.commit()

    set_session_cookie(response, request, token)
    return _me_response(user, db)


@router.post("/auth/register", response_model=Me)
def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    user: Annotated[User | None, Depends(optional_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Me:
    if user is not None and user.status != "guest":
        raise AppError(
            409, "account_active", "This session already belongs to an account."
        )

    settings = get_settings()
    required_domain = settings.COLLEGE_EMAIL_DOMAIN.strip().lstrip("@").casefold()
    if required_domain and body.email.rpartition("@")[2] != required_domain:
        raise AppError(
            400,
            "invalid_email_domain",
            "Use an email address from the configured college domain.",
        )

    existing_user_id = db.scalar(
        select(User.id).where(func.lower(User.email) == body.email)
    )
    if existing_user_id is not None and (user is None or existing_user_id != user.id):
        raise _email_conflict()

    if user is None:
        user = User(
            display_name=body.display_name,
            email=body.email,
            password_hash=hash_password(body.password),
            status="active",
        )
        db.add(user)
        db.flush()
    else:
        user.display_name = body.display_name
        user.email = body.email
        user.password_hash = hash_password(body.password)
        user.status = "active"
        db.execute(delete(UserRole).where(UserRole.user_id == user.id))

    db.add(UserRole(user_id=user.id, role="student"))
    revoke_session(db, request.cookies.get(SESSION_COOKIE_NAME))
    token = create_session(db, user.id)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if db.scalar(select(User.id).where(func.lower(User.email) == body.email)):
            raise _email_conflict() from error
        raise

    set_session_cookie(response, request, token)
    return _me_response(user, db)


@router.post("/auth/login", response_model=Me)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> Me:
    enforce_login_limit(request, body.email)
    user = db.scalar(select(User).where(func.lower(User.email) == body.email))
    password_hash = (
        user.password_hash if user is not None and user.status == "active" else None
    )
    password_matches = verify_password(password_hash, body.password)
    if user is None or user.status != "active" or not password_matches:
        raise AppError(
            401,
            "invalid_credentials",
            "Email or password is incorrect",
        )

    revoke_session(db, request.cookies.get(SESSION_COOKIE_NAME))
    token = create_session(db, user.id)
    db.commit()
    set_session_cookie(response, request, token)
    return _me_response(user, db)


@router.post("/auth/logout", status_code=204, response_class=Response)
def logout(
    request: Request,
    _user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    revoke_session(db, request.cookies.get(SESSION_COOKIE_NAME))
    db.commit()
    response = Response(status_code=204)
    clear_session_cookie(response, request)
    return response


@router.get("/me", response_model=Me)
def get_me(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Me:
    return _me_response(user, db)
