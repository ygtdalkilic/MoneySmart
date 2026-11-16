from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.amounts import check_amount, reject_exponent
from app.categories import BUDGET_CATEGORIES, check_category
from app.database import get_db
from app.money_rules import IS_SPENDING, TOTAL_COLUMNS
from app.months import (
    MONTH_FORMAT_HELP,
    is_whole_month,
    month_bounds,
    month_end,
    month_key,
    month_label,
    parse_month,
)
from app.security import CurrentUser


# All routes in this file will start with /budgets.
# Every route requires a signed-in user and only ever touches that user's
# budgets: the user comes from the login token, never from the request.
router = APIRouter(
    prefix="/budgets",
    tags=["Budgets"],
)


# A budget covers one calendar month. `month` ("2026-11") is the field the
# app sends; period_start and period_end are still accepted so older callers
# keep working, but only when they spell out exactly one whole month.
#
# This is what stops a budget being created for, say, 20 October to 18
# November. Two such budgets for one category both covered today, so the
# screen counted both as current, added their limits together, and measured
# the same expense against each of them.
MONTH_REQUIRED = 'A month is required: send month, for example "2026-11"'
MONTH_AND_PERIOD = (
    "Send either month, or period_start and period_end - not both"
)


def _whole_month_help(start: date, end: date) -> str:
    whole_start = start.replace(day=1)
    return (
        f"A budget covers one whole calendar month, but {start} to {end} does "
        f"not. For {month_label(start)} send month="
        f'"{month_key(start)}", or period_start={whole_start} and '
        f"period_end={month_end(whole_start)}."
    )


# How far from the current month a budget may be set, in months, either way.
# Five years is generous for planning ahead or filling in history, and still
# catches the typo this is here for: a budget for January 2056 would sit in
# the list for thirty years.
MAX_MONTHS_AWAY = 60


def _check_month_in_range(period_start: date) -> None:
    today = date.today()
    months_away = (period_start.year - today.year) * 12 + period_start.month - today.month

    if abs(months_away) > MAX_MONTHS_AWAY:
        raise HTTPException(
            status_code=400,
            detail=(
                f"{month_label(period_start)} is too far away. Choose a month "
                f"within {MAX_MONTHS_AWAY // 12} years of this one."
            ),
        )


class BudgetMonthFields(BaseModel):
    """The month handling shared by creating and updating a budget."""

    def _resolve_month(self, *, month_required: bool):
        has_period = self.period_start is not None or self.period_end is not None

        if self.month is not None:
            if has_period:
                raise ValueError(MONTH_AND_PERIOD)
            # month_bounds raises ValueError for anything that is not YYYY-MM.
            self.period_start, self.period_end = month_bounds(self.month)
            # Mark them as supplied, so an update writes the derived columns.
            self.__pydantic_fields_set__.update({"period_start", "period_end"})
            return self

        if self.period_start is not None and self.period_end is not None:
            if not is_whole_month(self.period_start, self.period_end):
                raise ValueError(_whole_month_help(self.period_start, self.period_end))
            return self

        if has_period:
            # One half of a period says nothing about which month is meant.
            raise ValueError(
                "period_start and period_end must be sent together, or send "
                'month instead, for example "2026-11"'
            )

        if month_required:
            raise ValueError(MONTH_REQUIRED)
        return self


class BudgetCreate(BudgetMonthFields):
    category: str = Field(min_length=1, max_length=50)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    month: str | None = Field(default=None, max_length=7, description=MONTH_FORMAT_HELP)
    period_start: date | None = None
    period_end: date | None = None
    alert_threshold_percent: int = Field(default=80, ge=1, le=100)
    note: str | None = Field(default=None, max_length=255)

    # Only spending categories from the fixed list; " dining " is saved as
    # "Dining", the same way transactions save it, so the budget counts them.
    # See app/categories.py.
    @field_validator("category")
    @classmethod
    def tidy_category(cls, value: str):
        return check_category(value, BUDGET_CATEGORIES)

    @field_validator("note")
    @classmethod
    def blank_note_is_none(cls, value: str | None):
        return None if value is None else (value.strip() or None)

    _no_exponent = field_validator("amount", mode="before")(reject_exponent)
    _amount_in_range = field_validator("amount")(check_amount)

    @model_validator(mode="after")
    def validate_period(self):
        return self._resolve_month(month_required=True)


class BudgetUpdate(BudgetMonthFields):
    category: str | None = Field(default=None, min_length=1, max_length=50)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    month: str | None = Field(default=None, max_length=7, description=MONTH_FORMAT_HELP)
    period_start: date | None = None
    period_end: date | None = None
    alert_threshold_percent: int | None = Field(default=None, ge=1, le=100)
    note: str | None = Field(default=None, max_length=255)

    @field_validator("category")
    @classmethod
    def tidy_category(cls, value: str | None):
        if value is None:
            return value
        return check_category(value, BUDGET_CATEGORIES)

    @field_validator("note")
    @classmethod
    def blank_note_is_none(cls, value: str | None):
        return None if value is None else (value.strip() or None)

    _no_exponent = field_validator("amount", mode="before")(reject_exponent)
    _amount_in_range = field_validator("amount")(check_amount)

    # A month is optional here: an update may change only the amount.
    @model_validator(mode="after")
    def validate_period(self):
        return self._resolve_month(month_required=False)


class BudgetCopy(BaseModel):
    """Which month to copy from and to, both "2026-11". Both may be left out:
    to_month defaults to this month, from_month to the month before it."""

    from_month: str | None = Field(default=None, max_length=7, description=MONTH_FORMAT_HELP)
    to_month: str | None = Field(default=None, max_length=7, description=MONTH_FORMAT_HELP)

    @field_validator("from_month", "to_month")
    @classmethod
    def month_shape(cls, value: str | None):
        if value is None:
            return value
        # parse_month raises ValueError (a 422) for anything not YYYY-MM.
        parse_month(value)
        return value.strip()


# Budget row plus its spending, taken from the budget_progress view.
# alert_status compares spending to the budget's own warning threshold:
#   OK        below the threshold
#   WARNING   at or past the threshold, still under the limit
#   EXCEEDED  spent the whole limit or more (BR7)
BUDGET_WITH_PROGRESS = """
    SELECT
        b.*,
        p.spent_amount,
        p.remaining_amount,
        p.spent_percent,
        CASE
            WHEN p.spent_amount >= b.amount THEN 'EXCEEDED'
            -- Compare exact amounts, not the rounded spent_percent, so
            -- 79.96% spent does not count as reaching an 80% threshold.
            WHEN p.spent_amount * 100 >= b.amount * b.alert_threshold_percent
                THEN 'WARNING'
            ELSE 'OK'
        END AS alert_status
    FROM budgets b
    JOIN budget_progress p
        ON p.budget_id = b.id
"""


# Every budget the API returns carries the month it covers, spelled both for
# machines ("2026-11") and for people ("November 2026"), so no screen has to
# work it out from the two dates.
def _with_month(row):
    if row is None:
        return None
    budget = dict(row)
    budget["month"] = month_key(budget["period_start"])
    budget["month_label"] = month_label(budget["period_start"])
    return budget


def _with_months(rows):
    return [_with_month(row) for row in rows]


# Filters by owner as well as id, so another user's budget is "not found".
def _fetch_budget(db: Session, budget_id: UUID, user_id: UUID):
    return _with_month(db.execute(
        text(BUDGET_WITH_PROGRESS + " WHERE b.id = :budget_id AND b.user_id = :user_id"),
        {
            "budget_id": budget_id,
            "user_id": user_id
        },
    ).mappings().first())


# Turns a constraint violation into a message the user can act on.
def _integrity_error(exc: IntegrityError, fallback: str) -> HTTPException:
    constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)

    if constraint == "budgets_no_duplicate_category_per_period":
        return HTTPException(
            status_code=409,
            detail=(
                "There is already a budget for this category in that month. "
                "Edit that one instead of adding a second."
            ),
        )

    if constraint == "budgets_period_is_whole_month":
        return HTTPException(
            status_code=400,
            detail="A budget must cover one whole calendar month",
        )

    if constraint == "budgets_period_valid":
        return HTTPException(
            status_code=400,
            detail="period_end cannot be before period_start"
        )

    return HTTPException(
        status_code=400,
        detail=fallback
    )


# CREATE
# Adds a new budget and returns it with its (initial) spending
@router.post("", status_code=status.HTTP_201_CREATED)
def create_budget(
    budget: BudgetCreate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    _check_month_in_range(budget.period_start)

    try:
        budget_id = db.execute(
            text("""
                INSERT INTO budgets
                    (
                        user_id,
                        category,
                        amount,
                        period_start,
                        period_end,
                        alert_threshold_percent,
                        note
                    )
                VALUES
                    (
                        :user_id,
                        :category,
                        :amount,
                        :period_start,
                        :period_end,
                        :alert_threshold_percent,
                        :note
                    )
                RETURNING id
            """),
            {
                **budget.model_dump(exclude={"month"}),
                "user_id": user["id"],
            },
        ).scalar_one()

        # Expenses already recorded in this category and period count
        # immediately, so read the new budget back through the view.
        result = _fetch_budget(db, budget_id, user["id"])

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not create budget") from exc


# READ ALL
# Gets the user's budgets with spent/remaining amounts, newest period first
# Optional active_on=YYYY-MM-DD limits it to budgets covering that date;
# optional month=YYYY-MM limits it to that month's budgets
@router.get("")
def get_budgets(
    user: CurrentUser,
    active_on: date | None = None,
    month: str | None = None,
    db: Session = Depends(get_db),
):
    query = BUDGET_WITH_PROGRESS + " WHERE b.user_id = :user_id"
    params = {
        "user_id": user["id"]
    }

    if month is not None:
        query += " AND b.period_start = :month_start"
        params["month_start"] = _month_or_400(month)

    if active_on is not None:
        query += " AND :active_on BETWEEN b.period_start AND b.period_end"
        params["active_on"] = active_on

    query += " ORDER BY b.period_start DESC, b.category"

    return _with_months(db.execute(text(query), params).mappings().all())


# "2026-11" -> date(2026, 11, 1), or a 400 that says what a month looks like.
def _month_or_400(value: str) -> date:
    try:
        return parse_month(value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=MONTH_FORMAT_HELP) from exc


# SUMMARY (MS-112)
# One month in numbers, for the top of the Budgets page and the dashboard:
#
#   limit, spent, remaining   added up over that month's budgets. remaining
#                             can be negative: over budget is shown, not hidden
#   over_count, near_count    how many budgets are EXCEEDED / WARNING
#   unbudgeted_spent          spending that month in categories that have no
#                             budget. Without this number "left in your
#                             budgets" hides everything outside them: rent
#                             with no budget simply did not exist.
#   income, spending, saved,  the whole month, by the shared rule in
#   net                       app/money_rules.py
#
# month=YYYY-MM defaults to the current month. Calculated in SQL, so the
# Budgets page and the dashboard show the same figures.
# Declared before /{budget_id} so "summary" isn't read as an id.
@router.get("/summary")
def get_budget_summary(
    user: CurrentUser,
    month: str | None = None,
    db: Session = Depends(get_db),
):
    start = _month_or_400(month) if month else date.today().replace(day=1)
    params = {
        "user_id": user["id"],
        "start": start,
        "end": month_end(start),
    }

    budgets = db.execute(
        text(f"""
            SELECT
                COUNT(*)                          AS budget_count,
                COALESCE(SUM(amount), 0)          AS "limit",
                COALESCE(SUM(spent_amount), 0)    AS spent,
                COALESCE(SUM(remaining_amount), 0) AS remaining,
                COUNT(*) FILTER (WHERE alert_status = 'EXCEEDED') AS over_count,
                COUNT(*) FILTER (WHERE alert_status = 'WARNING')  AS near_count
            FROM ({BUDGET_WITH_PROGRESS}
                  WHERE b.user_id = :user_id
                    AND b.period_start = :start
            ) AS budget
        """),
        params,
    ).mappings().one()

    month_totals = db.execute(
        text(f"""
            SELECT {TOTAL_COLUMNS}
            FROM transactions
            WHERE user_id = :user_id
              AND occurred_on BETWEEN :start AND :end
        """),
        params,
    ).mappings().one()

    unbudgeted = db.execute(
        text(f"""
            SELECT COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE user_id = :user_id
              AND occurred_on BETWEEN :start AND :end
              AND {IS_SPENDING}
              AND category NOT IN (
                  SELECT category
                  FROM budgets
                  WHERE user_id = :user_id
                    AND period_start = :start
              )
        """),
        params,
    ).scalar_one()

    return {
        "month": month_key(start),
        "month_label": month_label(start),
        **budgets,
        "unbudgeted_spent": unbudgeted,
        **month_totals,
    }


# WARNINGS
# The user's budgets that are nearly used up (WARNING: at or past the
# budget's own threshold, 80% unless the user changed it) or over
# (EXCEEDED: 100% or more), among budgets whose period covers active_on.
# active_on defaults to today; the screen can send the user's local date.
# Over-limit budgets come first, then the most used. An empty list means
# there is nothing to warn about.
# Declared before /{budget_id} so "warnings" isn't read as an id.
@router.get("/warnings")
def get_budget_warnings(
    user: CurrentUser,
    active_on: date | None = None,
    db: Session = Depends(get_db),
):
    return _with_months(db.execute(
        text(f"""
            SELECT *
            FROM ({BUDGET_WITH_PROGRESS}
                  WHERE b.user_id = :user_id
                    AND :active_on BETWEEN b.period_start AND b.period_end
            ) AS budget
            WHERE alert_status <> 'OK'
            ORDER BY
                CASE alert_status WHEN 'EXCEEDED' THEN 0 ELSE 1 END,
                spent_percent DESC,
                category
        """),
        {
            "user_id": user["id"],
            "active_on": active_on or date.today(),
        },
    ).mappings().all())


# COPY (MS-105)
# On the 1st of the month: one button, and this month gets the same budgets
# as last month. For every category budgeted in from_month that has no budget
# in to_month, a budget is created with the same limit and warning threshold.
# Categories that already have one are left alone and listed as skipped.
# Notes are not copied; they usually describe the month they were written in.
# 201 when anything was created, 200 when there was nothing to copy.
# Declared before /{budget_id}, like /warnings.
@router.post("/copy")
def copy_budgets(
    response: Response,
    user: CurrentUser,
    months: BudgetCopy | None = None,
    db: Session = Depends(get_db),
):
    months = months or BudgetCopy()

    to_start = (
        parse_month(months.to_month) if months.to_month else date.today().replace(day=1)
    )
    # The month before to_month: step back one day from its 1st.
    from_start = (
        parse_month(months.from_month)
        if months.from_month
        else (to_start - timedelta(days=1)).replace(day=1)
    )

    _check_month_in_range(to_start)

    if from_start == to_start:
        raise HTTPException(
            status_code=400,
            detail="Choose two different months to copy between",
        )

    params = {
        "user_id": user["id"],
        "from_start": from_start,
        "to_start": to_start,
        "to_end": month_end(to_start),
    }

    source = db.execute(
        text("""
            SELECT category
            FROM budgets
            WHERE user_id = :user_id
              AND period_start = :from_start
            ORDER BY category
        """),
        params,
    ).scalars().all()

    try:
        # One budget per category per month is a database rule, so a category
        # that already has one is skipped by the database itself, even if two
        # copies run at once (a double click).
        created_ids = db.execute(
            text("""
                INSERT INTO budgets
                    (
                        user_id,
                        category,
                        amount,
                        period_start,
                        period_end,
                        alert_threshold_percent
                    )
                SELECT
                    user_id,
                    category,
                    amount,
                    :to_start,
                    :to_end,
                    alert_threshold_percent
                FROM budgets
                WHERE user_id = :user_id
                  AND period_start = :from_start
                ON CONFLICT (user_id, category, period_start) DO NOTHING
                RETURNING id
            """),
            params,
        ).scalars().all()

        # Read them back through the view, so expenses already recorded this
        # month count straight away.
        created = _with_months(db.execute(
            text(
                BUDGET_WITH_PROGRESS
                + " WHERE b.user_id = :user_id AND b.id = ANY(:ids) ORDER BY b.category"
            ),
            {"user_id": user["id"], "ids": list(created_ids)},
        ).mappings().all()) if created_ids else []

        db.commit()

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not copy budgets") from exc

    copied = {budget["category"] for budget in created}

    response.status_code = (
        status.HTTP_201_CREATED if created else status.HTTP_200_OK
    )

    return {
        "from_month": month_key(from_start),
        "to_month": month_key(to_start),
        "created": created,
        "skipped": [category for category in source if category not in copied],
    }


# READ ONE
# Gets one specific budget and its spending
@router.get("/{budget_id}")
def get_budget(
    budget_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = _fetch_budget(db, budget_id, user["id"])

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Budget not found"
        )

    return result


# UPDATE
# Updates only the fields that were supplied
@router.patch("/{budget_id}")
def update_budget(
    budget_id: UUID,
    budget: BudgetUpdate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    # `month` is how the caller names the period; the columns are
    # period_start and period_end, which _resolve_month has already filled in.
    changes = budget.model_dump(exclude_unset=True, exclude={"month"})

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

    if changes.get("period_start") is not None:
        _check_month_in_range(changes["period_start"])

    set_clause = ", ".join(
        f"{field} = :{field}"
        for field in changes
    )

    changes["budget_id"] = budget_id
    changes["user_id"] = user["id"]

    try:
        updated = db.execute(
            text(f"""
                UPDATE budgets
                SET {set_clause}
                WHERE id = :budget_id
                  AND user_id = :user_id
                RETURNING id
            """),
            changes,
        ).first()

        if updated is None:
            db.rollback()

            raise HTTPException(
                status_code=404,
                detail="Budget not found"
            )

        # Category or period changes alter which expenses count, so
        # recompute spending from the view.
        result = _fetch_budget(db, budget_id, user["id"])

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not update budget") from exc


# DELETE
# Removes a budget. Expenses are unaffected: a budget only measures them.
@router.delete(
    "/{budget_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_budget(
    budget_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
            DELETE FROM budgets
            WHERE id = :budget_id
              AND user_id = :user_id
            RETURNING id
        """),
        {
            "budget_id": budget_id,
            "user_id": user["id"]
        },
    ).first()

    if result is None:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Budget not found"
        )

    db.commit()
