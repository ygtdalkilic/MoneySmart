import re
from collections.abc import Mapping

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app import rate_limit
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


# Passwords are checked for being guessable, not for having a symbol in them.
# Composition rules ("one capital, one digit") push people toward Passw0rd!
# and buy very little; what actually helps is length and refusing the
# passwords that get tried first. This is the short list of those, which is
# what a script guessing against one account would start with.
COMMON_PASSWORDS = {
    "password", "password1", "password123", "passw0rd", "12345678",
    "123456789", "1234567890", "qwertyui", "qwerty123", "letmein",
    "welcome1", "iloveyou", "admin123", "abc12345", "football",
    "baseball", "sunshine", "princess", "trustno1", "dragon123",
    "monkey123", "moneysmart", "changeme",
}


def password_problem(password: str) -> str | None:
    """Why this password is refused, or None when it is fine."""
    lowered = password.lower()

    if lowered in COMMON_PASSWORDS:
        return "That password is one of the first a stranger would try"

    # "aaaaaaaa", "11111111".
    if len(set(password)) < 4:
        return "Use a password with more variety in it"

    # "12345678", "abcdefgh" and the same backwards.
    runs = sum(
        1
        for before, after in zip(lowered, lowered[1:])
        if ord(after) - ord(before) in (1, -1)
    )
    if runs >= len(password) - 2:
        return "Use a password that is not a simple run of characters"

    return None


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
        problem = password_problem(value)
        if problem:
            raise ValueError(problem)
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


def _caller(request: Request) -> str:
    """Who is asking, as well as we can tell.

    Behind Render the real address is in X-Forwarded-For; its first entry is
    the client. It can be spoofed, which is why the email is half the key:
    the worst a forged header achieves is a fresh counter for that one email,
    while a real attacker on one address still gets throttled per account.
    """
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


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
    request: Request,
    db: Session = Depends(get_db),
):
    # Counted per email and caller together, so one person guessing cannot
    # lock a stranger out of their own account by failing on their behalf.
    attempt_key = f"{body.email}|{_caller(request)}"

    wait = rate_limit.seconds_until_allowed(attempt_key)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Too many sign-in attempts. Please wait a few minutes and "
                "try again."
            ),
            headers={"Retry-After": str(wait)},
        )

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
        rate_limit.record_failure(attempt_key)
        raise _invalid_credentials()

    if not verify_password(body.password, row["password_hash"]):
        rate_limit.record_failure(attempt_key)
        raise _invalid_credentials()

    # A good password clears the slate, so an earlier mistyped one costs
    # nothing the next time they sign in.
    rate_limit.clear(attempt_key)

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
