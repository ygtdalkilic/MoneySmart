from datetime import date
from decimal import Decimal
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


class SavingGoalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    target_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)

    _no_exponent = field_validator('target_amount', mode='before')(reject_exponent)
    _amount_in_range = field_validator('target_amount')(check_amount)
    target_date: date
    note: str | None = Field(default=None, max_length=255)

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
    status: str | None = None
    note: str | None = Field(default=None, max_length=255)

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
        result = db.execute(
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
                RETURNING *
            """),
            {**goal.model_dump(), "user_id": user["id"]},
        ).mappings().one()

        # Save the database change
        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail="Could not create saving goal"
        ) from exc


# READ ALL
# Gets all of the user's saving goals
# Also returns contribution/progress information
@router.get("")
def get_goals(
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
            SELECT
                g.*,
                p.saved_amount,
                p.remaining_amount,
                p.progress_percent
            FROM savings_goals g
            JOIN savings_goal_progress p
                ON p.goal_id = g.id
            WHERE g.user_id = :user_id
            ORDER BY g.created_at DESC
        """),
        {
            "user_id": user["id"]
        },
    ).mappings().all()

    return result


# READ ONE
# Gets one specific saving goal and its progress
@router.get("/{goal_id}")
def get_goal(
    goal_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
            SELECT
                g.*,
                p.saved_amount,
                p.remaining_amount,
                p.progress_percent
            FROM savings_goals g
            JOIN savings_goal_progress p
                ON p.goal_id = g.id
            WHERE g.id = :goal_id
              AND g.user_id = :user_id
        """),
        {
            "goal_id": goal_id,
            "user_id": user["id"]
        },
    ).mappings().first()

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Saving goal not found"
        )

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

    if "status" in changes:
        valid_statuses = {
            "ACTIVE",
            "PAUSED",
            "ACHIEVED",
            "CANCELLED",
        }

        if changes["status"] not in valid_statuses:
            raise HTTPException(
                status_code=400,
                detail="Invalid saving goal status"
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
        result = db.execute(
            text(f"""
                UPDATE savings_goals
                SET {set_clause}
                WHERE id = :goal_id
                  AND user_id = :user_id
                RETURNING *
            """),
            changes,
        ).mappings().first()

        if result is None:
            db.rollback()

            raise HTTPException(
                status_code=404,
                detail="Saving goal not found"
            )

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise HTTPException(
            status_code=400,
            detail="Could not update saving goal"
        ) from exc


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