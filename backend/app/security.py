from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import RowMapping, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db

ALGORITHM = "HS256"

# bcrypt only looks at the first 72 bytes of a password, so longer passwords
# are refused at sign-up instead of being silently cut short.
MAX_PASSWORD_BYTES = 72


# PASSWORDS
# bcrypt adds a random salt and is deliberately slow, so a leaked hash cannot
# be reversed quickly and two users with the same password get different hashes.
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        # Stored value is not a bcrypt hash, or the password is over 72 bytes.
        return False


# Checked when the email is unknown, so a wrong email takes as long as a wrong
# password and response times can't reveal which emails have accounts.
DUMMY_HASH = hash_password("not-a-real-password")


# TOKENS
# A JWT is the user id plus an expiry time, signed with JWT_SECRET. The server
# keeps no session: any token with a valid signature that has not expired is
# trusted, and changing a single character breaks the signature.
def create_access_token(user_id: UUID) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


# auto_error=False so a missing header reaches get_current_user, which answers
# 401 with a clear message instead of FastAPI's default 403.
_bearer = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


# Add `user: CurrentUser` to any endpoint to require a signed-in user.
# It reads "Authorization: Bearer <token>", checks the signature and expiry,
# and loads the user, so deleted accounts are refused even with a valid token.
def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> RowMapping:
    if credentials is None:
        raise _unauthorized("Not signed in")

    try:
        payload = jwt.decode(
            credentials.credentials,
            get_settings().jwt_secret,
            # Pinning the algorithm stops a forged token from choosing a weaker one.
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
        user_id = UUID(payload["sub"])
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Session expired. Please sign in again") from exc
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise _unauthorized("Invalid token") from exc

    # A database that cannot be reached is not the caller's fault, so it is a
    # 503 with a sentence they can read, not a bare 500. Every protected route
    # depends on this function, so handling it here covers the whole API.
    try:
        user = db.execute(
            text("""
                SELECT id, email, display_name, created_at
                FROM users
                WHERE id = :user_id
            """),
            {
                "user_id": user_id
            },
        ).mappings().first()
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MoneySmart is unavailable right now. Please try again in a moment.",
        ) from exc

    if user is None:
        raise _unauthorized("Account no longer exists")

    return user


CurrentUser = Annotated[RowMapping, Depends(get_current_user)]
