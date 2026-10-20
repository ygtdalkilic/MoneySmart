import re
from collections.abc import Mapping

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import (
    DUMMY_HASH,
    MAX_PASSWORD_BYTES,
    CurrentUser,
    create_access_token,
    hash_password,
    verify_password,
)

# Register, log in, and "who am I". There is no logout endpoint: the server
# keeps no session, so logging out means the frontend discards its token.
router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
)


# Loose on purpose: one @ and a dot after it. Strict patterns reject real
# addresses; a confirmation email is the only true check.
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# Emails are stored lowercase so Alex@x.com and alex@x.com are one account.
def _normalize_email(value: str) -> str:
    return value.strip().lower()


class RegisterRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8)
    display_name: str | None = Field(default=None, max_length=100)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str):
        value = _normalize_email(value)
        if not EMAIL_RE.match(value):
            raise ValueError("Enter a valid email address")
        return value

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str):
        if len(value.encode()) > MAX_PASSWORD_BYTES:
            raise ValueError("Password is too long (72 bytes maximum)")
        return value

    @field_validator("display_name")
    @classmethod
    def blank_name_is_none(cls, value: str | None):
        if value is None:
            return None
        return value.strip() or None


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str):
        return _normalize_email(value)


class UpdateMeRequest(BaseModel):
    """What a signed-in user may change about themselves.

    Only the display name for now. Email is the login identity and changing
    it would need a confirmation step, and a password change needs the
    current password; neither belongs in this route.

    `display_name` is nullable on purpose: sending null clears it, and the
    interface then falls back to the email, exactly as it does for an account
    that never set one.
    """

    display_name: str | None = Field(default=None, max_length=100)

    # Same rule as sign-up: a name of only spaces is no name at all.
    @field_validator("display_name")
    @classmethod
    def blank_name_is_none(cls, value: str | None):
        if value is None:
            return None
        return value.strip() or None


USER_COLUMNS = "id, email, display_name, created_at"


# What register and login both return: a token for the Authorization header
# and the user it belongs to, so the frontend doesn't need a second request.
def _session(user: Mapping):
    return {
        "access_token": create_access_token(user["id"]),
        "token_type": "bearer",
        "user": user,
    }


def _invalid_credentials():
    # Same message for an unknown email and a wrong password, so the login
    # form can't be used to find out who has an account.
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect email or password",
    )


# REGISTER
# Creates an account and signs the new user in
@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest,
    db: Session = Depends(get_db),
):
    try:
        user = db.execute(
            text(f"""
                INSERT INTO users
                    (
                        email,
                        password_hash,
                        display_name
                    )
                VALUES
                    (
                        :email,
                        :password_hash,
                        :display_name
                    )
                RETURNING {USER_COLUMNS}
            """),
            {
                "email": body.email,
                "password_hash": hash_password(body.password),
                "display_name": body.display_name,
            },
        ).mappings().one()

        db.commit()

    except IntegrityError as exc:
        db.rollback()

        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)

        if constraint == "users_email_key":
            raise HTTPException(
                status_code=409,
                detail="An account with this email already exists"
            ) from exc

        raise HTTPException(
            status_code=400,
            detail="Could not create account"
        ) from exc

    return _session(user)


# LOGIN
# Checks email and password, returns a token
@router.post("/login")
def login(
    body: LoginRequest,
    db: Session = Depends(get_db),
):
    row = db.execute(
        text(f"""
            SELECT {USER_COLUMNS}, password_hash
            FROM users
            WHERE email = :email
        """),
        {
            "email": body.email
        },
    ).mappings().first()

    if row is None:
        verify_password(body.password, DUMMY_HASH)
        raise _invalid_credentials()

    if not verify_password(body.password, row["password_hash"]):
        raise _invalid_credentials()

    user = {key: value for key, value in row.items() if key != "password_hash"}

    return _session(user)


# ME
# Returns the signed-in user; the frontend uses it to check a stored token
@router.get("/me")
def me(user: CurrentUser):
    return user


# UPDATE ME
# Changes the signed-in user's own profile (MS-026). The row is found by the
# id in the token, never by one in the request, so this route cannot be aimed
# at another account.
@router.patch("/me")
def update_me(
    body: UpdateMeRequest,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    # model_fields_set separates "display_name was not sent" from
    # "display_name was sent as null", which means clear it. Without this,
    # an empty body would silently wipe the name.
    if "display_name" not in body.model_fields_set:
        raise HTTPException(
            status_code=400,
            detail="No fields supplied for update",
        )

    updated = db.execute(
        text(f"""
            UPDATE users
            SET display_name = :display_name
            WHERE id = :user_id
            RETURNING {USER_COLUMNS}
        """),
        {
            "display_name": body.display_name,
            "user_id": user["id"],
        },
    ).mappings().one()

    db.commit()

    return updated
