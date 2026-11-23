import re
from collections.abc import Mapping

from fastapi import APIRouter, Depends, HTTPException, status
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
        return _checked_new_password(value)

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


def _checked_new_password(value: str) -> str:
    """The rules a new password must pass, shared by sign-up and by changing
    a password, so the two can never disagree."""
    if len(value.encode()) > MAX_PASSWORD_BYTES:
        raise ValueError("Password is too long (72 bytes maximum)")
    problem = password_problem(value)
    if problem:
        raise ValueError(problem)
    return value


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)

    _new_password = field_validator("new_password")(_checked_new_password)


class DeleteAccountRequest(BaseModel):
    # Asked for again, so a phone left unlocked is not enough to delete
    # everything.
    password: str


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
    # MS-091: counted per email (already lowercased), and checked before the
    # password, so while an email is locked even the right password waits.
    # Unknown emails are counted too, so a 429 never reveals that an account
    # exists. See app/rate_limit.py for why nothing else is in the key.
    attempt_key = body.email

    wait = rate_limit.seconds_until_allowed(attempt_key)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Try again in a minute.",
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


# REFRESH (MS-124)
# Swaps a still-valid token for a fresh one. A login lasts 60 minutes; without
# this, someone half way through typing their week's spending was sent to the
# sign-in page and lost the form. The screen calls this quietly when the token
# is close to running out.
#
# Deliberately simple: no separate refresh token and nothing stored. A token
# that has already expired is refused here like anywhere else (CurrentUser),
# so an abandoned session still ends an hour after its last use.
@router.post("/refresh")
def refresh(user: CurrentUser):
    return _session(user)


# Checks the signed-in user's own password, for the two actions that ask for
# it again. Wrong guesses are counted like sign-in attempts (MS-091), under a
# key of their own so they cannot lock the user out of signing in.
def _confirm_password(db: Session, user: Mapping, password: str) -> None:
    attempt_key = f"confirm:{user['id']}"

    wait = rate_limit.seconds_until_allowed(attempt_key)
    if wait:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Try again in a minute.",
            headers={"Retry-After": str(wait)},
        )

    password_hash = db.execute(
        text("SELECT password_hash FROM users WHERE id = :user_id"),
        {"user_id": user["id"]},
    ).scalar_one()

    if not verify_password(password, password_hash):
        rate_limit.record_failure(attempt_key)
        # 400, not 401: the frontend treats a 401 on a signed-in request as
        # "the session ended" and signs the user out, which a mistyped
        # password must not do.
        raise HTTPException(
            status_code=400,
            detail="That is not your current password",
        )

    rate_limit.clear(attempt_key)


# CHANGE PASSWORD (MS-092)
# Needs the current password, so a stolen token alone cannot take over the
# account. The new one passes the same checks as at sign-up.
@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordRequest,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    _confirm_password(db, user, body.current_password)

    if body.new_password == body.current_password:
        raise HTTPException(
            status_code=400,
            detail="The new password is the same as the current one",
        )

    db.execute(
        text("""
            UPDATE users
            SET password_hash = :password_hash
            WHERE id = :user_id
        """),
        {
            "password_hash": hash_password(body.new_password),
            "user_id": user["id"],
        },
    )

    db.commit()


# DELETE ACCOUNT (MS-093)
# Removes the user and everything they own. Transactions, budgets, goals and
# bills all reference users(id) with ON DELETE CASCADE, so the database
# removes them in the same step; there is no list of tables here to forget.
# It cannot be undone, so the password is asked for again.
@router.post("/delete-account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    body: DeleteAccountRequest,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    _confirm_password(db, user, body.password)

    # Change 002 copied some old budgets into a side table that has no link
    # to users, so the cascade does not reach it. It exists only on databases
    # that ran 002 with such rows, hence the check.
    has_side_table = db.execute(
        text("SELECT to_regclass('budgets_replaced_by_month_rule') IS NOT NULL")
    ).scalar_one()

    if has_side_table:
        db.execute(
            text("DELETE FROM budgets_replaced_by_month_rule WHERE user_id = :user_id"),
            {"user_id": user["id"]},
        )

    db.execute(
        text("DELETE FROM users WHERE id = :user_id"),
        {"user_id": user["id"]},
    )

    db.commit()
