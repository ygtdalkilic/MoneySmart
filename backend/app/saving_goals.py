from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.amounts import check_amount, reject_exponent
from app.database import get_db
from app.security import CurrentUser


# All routes in this file will start with /saving-goals.
# Every route requires a signed-in user and only ever touches that user's
# goals: the user comes from the login token, never from the request.
router = APIRouter(
    prefix="/saving-goals",
    tags=["Saving Goals"],
)


GoalStatus = Literal["ACTIVE", "PAUSED", "ACHIEVED", "CANCELLED"]


def _tidy_name(value: str | None):
    if value is None:
        return None
    # "  Trip " is saved as "Trip", so the same name can't get past the
    # one-name-per-user rule with an extra space, and a name of only spaces
    # is refused instead of showing as an empty card.
    name = " ".join(value.split())
    if not name:
        raise ValueError("name cannot be blank")
    return name


def _blank_note_is_none(value: str | None):
    return None if value is None else (value.strip() or None)


# A goal row plus its progress, from the savings_goal_progress view.
# remaining_amount never goes below zero: someone who saved $900 toward a
# $500 goal has nothing left to save, not "-$400 remaining". saved_amount
# still shows the full $900.
GOAL_WITH_PROGRESS = """
    SELECT
        g.*,
        p.saved_amount,
        GREATEST(p.remaining_amount, 0) AS remaining_amount,
        p.progress_percent
    FROM savings_goals g
    JOIN savings_goal_progress p
        ON p.goal_id = g.id
"""


# Filters by owner as well as id, so another user's goal is "not found".
def _fetch_goal(db: Session, goal_id: UUID, user_id: UUID):
    return db.execute(
        text(GOAL_WITH_PROGRESS + " WHERE g.id = :goal_id AND g.user_id = :user_id"),
        {
            "goal_id": goal_id,
            "user_id": user_id
        },
    ).mappings().first()


def _not_found():
    return HTTPException(
        status_code=404,
        detail="Saving goal not found"
    )


# Turns a constraint violation into a message the user can act on.
def _integrity_error(exc: IntegrityError, fallback: str) -> HTTPException:
    constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)

    if constraint == "savings_goals_no_duplicate_name":
        return HTTPException(
            status_code=409,
            detail="You already have a saving goal with this name. Edit that one instead."
        )

    return HTTPException(
        status_code=400,
        detail=fallback
    )


class SavingGoalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    target_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)

    _no_exponent = field_validator('target_amount', mode='before')(reject_exponent)
    _amount_in_range = field_validator('target_amount')(check_amount)
    target_date: date
    note: str | None = Field(default=None, max_length=255)

    _name = field_validator("name")(_tidy_name)
    _note = field_validator("note")(_blank_note_is_none)

    @field_validator("target_date")
    @classmethod
    def validate_target_date(cls, value: date):
        if value <= date.today():
            raise ValueError("Target date must be in the future")
        return value


class SavingGoalUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    target_amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)

    _no_exponent = field_validator('target_amount', mode='before')(reject_exponent)
    _amount_in_range = field_validator('target_amount')(check_amount)
    target_date: date | None = None
    status: GoalStatus | None = None
    note: str | None = Field(default=None, max_length=255)

    _name = field_validator("name")(_tidy_name)
    _note = field_validator("note")(_blank_note_is_none)

    # If target date is being changed, it must still be in the future
    @field_validator("target_date")
    @classmethod
    def validate_target_date(cls, value: date | None):
        if value is not None and value <= date.today():
            raise ValueError("Target date must be in the future")
        return value


# CREATE
# Adds a new saving goal to the savings_goals table
@router.post("", status_code=status.HTTP_201_CREATED)
def create_goal(
    goal: SavingGoalCreate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    try:
        goal_id = db.execute(
            text("""
                INSERT INTO savings_goals
                    (
                        user_id,
                        name,
                        target_amount,
                        target_date,
                        note
                    )
                VALUES
                    (
                        :user_id,
                        :name,
                        :target_amount,
                        :target_date,
                        :note
                    )
                RETURNING id
            """),
            {**goal.model_dump(), "user_id": user["id"]},
        ).scalar_one()

        # Read back with its progress, so a new goal has the same shape as
        # every other goal the API returns.
        result = _fetch_goal(db, goal_id, user["id"])

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not create saving goal") from exc


# READ ALL
# Gets all of the user's saving goals, each with its progress
@router.get("")
def get_goals(
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    return db.execute(
        text(GOAL_WITH_PROGRESS + " WHERE g.user_id = :user_id ORDER BY g.created_at DESC"),
        {
            "user_id": user["id"]
        },
    ).mappings().all()


# READ ONE
# Gets one specific saving goal and its progress
@router.get("/{goal_id}")
def get_goal(
    goal_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = _fetch_goal(db, goal_id, user["id"])

    if result is None:
        raise _not_found()

    return result


# UPDATE
# Updates only the fields that were supplied
@router.patch("/{goal_id}")
def update_goal(
    goal_id: UUID,
    goal: SavingGoalUpdate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    changes = goal.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=400,
            detail="No fields supplied for update"
        )

    # Only note can be cleared; every other column is NOT NULL.
    cleared = [
        field for field, value in changes.items()
        if value is None and field != "note"
    ]

    if cleared:
        raise HTTPException(
            status_code=400,
            detail=f"{', '.join(cleared)} cannot be null"
        )

    existing = _fetch_goal(db, goal_id, user["id"])

    if existing is None:
        raise _not_found()

    # "Achieved" is a fact about the money, not a label (MS-115). A goal can
    # only be marked achieved once the full target has been saved, measured
    # against the target as it will be after this update.
    if changes.get("status") == "ACHIEVED":
        target = changes.get("target_amount", existing["target_amount"])

        if existing["saved_amount"] < target:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This goal is not fully saved yet: "
                    f"${existing['saved_amount']:,.2f} of ${target:,.2f}"
                ),
            )

    set_clause = ", ".join(
        f"{field} = :{field}"
        for field in changes
    )

    # The table requires achieved_at to be set exactly when status is
    # ACHIEVED. Stamp it on the way in (keeping any existing timestamp) and
    # clear it when the goal moves to any other status.
    if "status" in changes:
        set_clause += """,
            achieved_at = CASE
                WHEN :status = 'ACHIEVED' THEN COALESCE(achieved_at, now())
                ELSE NULL
            END"""

    changes["goal_id"] = goal_id
    changes["user_id"] = user["id"]

    try:
        db.execute(
            text(f"""
                UPDATE savings_goals
                SET {set_clause}
                WHERE id = :goal_id
                  AND user_id = :user_id
            """),
            changes,
        )

        # Read back with its progress: the same shape as GET.
        result = _fetch_goal(db, goal_id, user["id"])

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not update saving goal") from exc


# DELETE
# Removes a saving goal
@router.delete(
    "/{goal_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_goal(
    goal_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
            DELETE FROM savings_goals
            WHERE id = :goal_id
              AND user_id = :user_id
            RETURNING id
        """),
        {
            "goal_id": goal_id,
            "user_id": user["id"]
        },
    ).first()

    if result is None:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Saving goal not found"
        )

    db.commit()