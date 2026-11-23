import calendar
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.amounts import check_amount, check_not_ancient, reject_exponent
from app.categories import (
    ALL_CATEGORIES,
    CATEGORIES_FOR_TYPE,
    SAVINGS_CATEGORY,
    category_fits_type,
    check_category,
)
from app.database import get_db
from app.security import CurrentUser
from app.transactions import reject_nul


# All routes in this file will start with /bills.
# Every route requires a signed-in user and only ever touches that user's
# bills: the user comes from the login token, never from the request.
#
# A bill is a rule ("Netflix, $16.99, every month, next due on the 14th"),
# not a list of future transactions. Paying it records one ordinary
# transaction and moves next_due_on forward one period (MS-097).
router = APIRouter(
    prefix="/bills",
    tags=["Bills"],
)


BillType = Literal["INCOME", "EXPENSE"]
Frequency = Literal["WEEKLY", "MONTHLY", "YEARLY"]


def _tidy_name(value: str | None):
    if value is None:
        return None
    # "  Netflix " is saved as "Netflix", so the same name can't sneak past
    # the one-name-per-user rule with an extra space.
    name = " ".join(value.split())
    if not name:
        raise ValueError("name cannot be blank")
    return name


def _blank_note_is_none(value: str | None):
    return None if value is None else (value.strip() or None)


class BillCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: BillType = "EXPENSE"
    # Always positive; type says which direction the money moves.
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    category: str = Field(min_length=1, max_length=50)
    frequency: Frequency
    next_due_on: date
    remind_days_before: int = Field(default=3, ge=0, le=30)
    autopay: bool = False
    active: bool = True
    savings_goal_id: UUID | None = None
    note: str | None = Field(default=None, max_length=255)

    _no_exponent = field_validator("amount", mode="before")(reject_exponent)
    _amount_in_range = field_validator("amount")(check_amount)
    # A bill can already be overdue when it is added, so past dates are
    # fine; only a mistyped year ("0202") is refused.
    _date_in_range = field_validator("next_due_on")(check_not_ancient)
    _name = field_validator("name")(_tidy_name)
    _note = field_validator("note")(_blank_note_is_none)
    _no_nul = field_validator("name", "note")(reject_nul)

    # Only names on the fixed list; whether it suits the type is checked in
    # _check_rules. See app/categories.py.
    @field_validator("category")
    @classmethod
    def tidy_category(cls, value: str):
        return check_category(value, ALL_CATEGORIES)


class BillUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    type: BillType | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    frequency: Frequency | None = None
    next_due_on: date | None = None
    remind_days_before: int | None = Field(default=None, ge=0, le=30)
    autopay: bool | None = None
    active: bool | None = None
    savings_goal_id: UUID | None = None
    note: str | None = Field(default=None, max_length=255)

    _no_exponent = field_validator("amount", mode="before")(reject_exponent)
    _amount_in_range = field_validator("amount")(check_amount)
    _date_in_range = field_validator("next_due_on")(check_not_ancient)
    _name = field_validator("name")(_tidy_name)
    _note = field_validator("note")(_blank_note_is_none)
    _no_nul = field_validator("name", "note")(reject_nul)

    @field_validator("category")
    @classmethod
    def tidy_category(cls, value: str | None):
        if value is None:
            return value
        return check_category(value, ALL_CATEGORIES)


class BillPayment(BaseModel):
    # Both optional: by default the bill is paid today, for its own amount.
    paid_on: date | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)

    _no_exponent = field_validator("amount", mode="before")(reject_exponent)
    _amount_in_range = field_validator("amount")(check_amount)
    _date_in_range = field_validator("paid_on")(check_not_ancient)


def next_due_date(due: date, frequency: str) -> date:
    """The due date one period after `due`.

    WEEKLY   7 days later
    MONTHLY  the same day next month; a day the next month doesn't have
             becomes its last day (Jan 31 -> Feb 28, or Feb 29 in a leap year)
    YEARLY   the same day next year (Feb 29 -> Feb 28)

    Known limit, kept on purpose to stay simple: the bill stores only its
    next date, so after Jan 31 -> Feb 28 the following one is Mar 28, not
    Mar 31. The user can correct the date with Edit.
    """
    if frequency == "WEEKLY":
        return due + timedelta(days=7)

    if frequency == "MONTHLY":
        year = due.year + (due.month == 12)
        month = due.month % 12 + 1
    else:  # YEARLY
        year, month = due.year + 1, due.month

    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(due.day, last_day))


# A bill row plus where it stands on `today`:
#   PAUSED    active is false; never due while paused
#   OVERDUE   next_due_on is before today
#   DUE_SOON  due today or within the bill's own remind_days_before
#   UPCOMING  further away than that
# days_until_due is negative for an overdue bill. Worked out on every read,
# never stored, so it can never go stale.
#
# last_payment_* describe the newest transaction recorded by "Mark paid" for
# this bill (all three are null for a bill never paid). The screen shows
# "Last paid Nov 3" from them, and undoes that payment by deleting the
# transaction with last_payment_id (see DELETE in app/transactions.py).
BILL_WITH_STATUS = """
    SELECT
        b.*,
        last_payment.id          AS last_payment_id,
        last_payment.occurred_on AS last_paid_on,
        last_payment.amount      AS last_paid_amount,
        b.next_due_on - CAST(:today AS date) AS days_until_due,
        CASE
            WHEN NOT b.active THEN 'PAUSED'
            WHEN b.next_due_on < CAST(:today AS date) THEN 'OVERDUE'
            WHEN b.next_due_on <= CAST(:today AS date) + b.remind_days_before
                THEN 'DUE_SOON'
            ELSE 'UPCOMING'
        END AS status
    FROM bills b
    LEFT JOIN LATERAL (
        SELECT t.id, t.occurred_on, t.amount
        FROM transactions t
        WHERE t.bill_id = b.id
        ORDER BY t.bill_due_on DESC NULLS LAST, t.created_at DESC
        LIMIT 1
    ) AS last_payment ON TRUE
"""


# Filters by owner as well as id, so another user's bill is "not found".
def _fetch_bill(db: Session, bill_id: UUID, user_id: UUID, today: date | None = None):
    return db.execute(
        text(BILL_WITH_STATUS + " WHERE b.id = :bill_id AND b.user_id = :user_id"),
        {
            "bill_id": bill_id,
            "user_id": user_id,
            "today": today or date.today(),
        },
    ).mappings().first()


def _not_found():
    return HTTPException(
        status_code=404,
        detail="Bill not found"
    )


# Rules that need more than one field, or the database, to check. Used by
# both create and update, against the bill as it will be, so they can never
# disagree. They are the same rules a transaction has, because paying the
# bill turns it into one.
def _check_rules(db: Session, user_id: UUID, values: dict):
    if not category_fits_type(values["category"], values["type"]):
        raise HTTPException(
            status_code=400,
            detail=(
                f"{values['category']} is not an {values['type'].lower()} category. "
                f"Choose one of: {', '.join(CATEGORIES_FOR_TYPE[values['type']])}"
            ),
        )

    goal_id = values.get("savings_goal_id")

    if goal_id is None:
        return

    if values["type"] != "EXPENSE":
        raise HTTPException(
            status_code=400,
            detail="Only EXPENSE bills can be linked to a savings goal"
        )

    # The same rule as a transaction (MS-116): money put toward a goal is
    # saving, so the bill that records it uses the Savings category.
    if values["category"] != SAVINGS_CATEGORY:
        raise HTTPException(
            status_code=400,
            detail=(
                "A bill that pays into a saving goal must use the Savings "
                f"category, not {values['category']}"
            ),
        )

    # The foreign key only proves the goal exists, not that it is this
    # user's, so check that here.
    owned = db.execute(
        text("""
            SELECT 1
            FROM savings_goals
            WHERE id = :goal_id
              AND user_id = :user_id
        """),
        {
            "goal_id": goal_id,
            "user_id": user_id
        },
    ).first()

    if owned is None:
        raise HTTPException(
            status_code=404,
            detail="Savings goal not found"
        )


# Turns a constraint violation into a message the user can act on.
def _integrity_error(exc: IntegrityError, fallback: str) -> HTTPException:
    constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)

    if constraint == "bills_no_duplicate_name":
        return HTTPException(
            status_code=409,
            detail="You already have a bill with this name. Edit that one instead."
        )

    if constraint == "bills_savings_goal_id_fkey":
        return HTTPException(
            status_code=404,
            detail="Savings goal not found"
        )

    if constraint == "bills_remind_in_range":
        return HTTPException(
            status_code=400,
            detail="remind_days_before must be between 0 and 30"
        )

    return HTTPException(
        status_code=400,
        detail=fallback
    )


# CREATE
# Adds a new bill and returns it with its status
@router.post("", status_code=status.HTTP_201_CREATED)
def create_bill(
    bill: BillCreate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    values = bill.model_dump()

    _check_rules(db, user["id"], values)

    try:
        bill_id = db.execute(
            text("""
                INSERT INTO bills
                    (
                        user_id,
                        name,
                        type,
                        amount,
                        category,
                        frequency,
                        next_due_on,
                        remind_days_before,
                        autopay,
                        active,
                        savings_goal_id,
                        note
                    )
                VALUES
                    (
                        :user_id,
                        :name,
                        :type,
                        :amount,
                        :category,
                        :frequency,
                        :next_due_on,
                        :remind_days_before,
                        :autopay,
                        :active,
                        :savings_goal_id,
                        :note
                    )
                RETURNING id
            """),
            {**values, "user_id": user["id"]},
        ).scalar_one()

        result = _fetch_bill(db, bill_id, user["id"])

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not create bill") from exc


# READ ALL
# Gets the user's bills, soonest due first, each with its status.
# Optional filters:
#   status=overdue    only OVERDUE bills
#   status=due_soon   only DUE_SOON bills (a paused bill is never in here)
#   status=all        everything (the default)
#   today=YYYY-MM-DD  the day to measure from; the screen sends the
#                     browser's local date, otherwise the server's is used
@router.get("")
def get_bills(
    user: CurrentUser,
    status: Literal["overdue", "due_soon", "all"] = "all",
    today: date | None = None,
    db: Session = Depends(get_db),
):
    query = f"""
        SELECT *
        FROM ({BILL_WITH_STATUS} WHERE b.user_id = :user_id) AS bill
    """
    params = {
        "user_id": user["id"],
        "today": today or date.today(),
    }

    if status != "all":
        query += " WHERE status = :status"
        params["status"] = status.upper()

    query += " ORDER BY next_due_on, name"

    return db.execute(text(query), params).mappings().all()


# READ ONE
@router.get("/{bill_id}")
def get_bill(
    bill_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = _fetch_bill(db, bill_id, user["id"])

    if result is None:
        raise _not_found()

    return result


# UPDATE
# Updates only the fields that were supplied. Pausing is active=false,
# resuming is active=true.
@router.patch("/{bill_id}")
def update_bill(
    bill_id: UUID,
    bill: BillUpdate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    user_id = user["id"]

    changes = bill.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=400,
            detail="No fields supplied for update"
        )

    # note and savings_goal_id can be cleared by sending null; every other
    # column is NOT NULL.
    clearable = {"note", "savings_goal_id"}
    cleared = [
        field for field, value in changes.items()
        if value is None and field not in clearable
    ]

    if cleared:
        raise HTTPException(
            status_code=400,
            detail=f"{', '.join(cleared)} cannot be null"
        )

    existing = _fetch_bill(db, bill_id, user_id)

    if existing is None:
        raise _not_found()

    # Checked against the bill as it will look after the update, so changing
    # only the type of a Rent bill to INCOME is refused too.
    _check_rules(db, user_id, {**existing, **changes})

    set_clause = ", ".join(
        f"{field} = :{field}"
        for field in changes
    )

    changes["bill_id"] = bill_id
    changes["user_id"] = user_id

    try:
        db.execute(
            text(f"""
                UPDATE bills
                SET {set_clause}
                WHERE id = :bill_id
                  AND user_id = :user_id
            """),
            changes,
        )

        result = _fetch_bill(db, bill_id, user_id)

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not update bill") from exc


# DELETE
# Removes a bill. Transactions recorded by paying it are kept: they are
# money that really moved.
@router.delete(
    "/{bill_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_bill(
    bill_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
            DELETE FROM bills
            WHERE id = :bill_id
              AND user_id = :user_id
            RETURNING id
        """),
        {
            "bill_id": bill_id,
            "user_id": user["id"]
        },
    ).first()

    if result is None:
        db.rollback()

        raise _not_found()

    db.commit()


# Reads the bill for pay or skip and locks its row until the commit. Two
# clicks arriving at the same moment then run one after the other, each
# seeing the date the other one moved, instead of both reading the same
# old date.
def _bill_to_move(db: Session, bill_id: UUID, user_id: UUID):
    bill = db.execute(
        text("""
            SELECT *
            FROM bills
            WHERE id = :bill_id
              AND user_id = :user_id
            FOR UPDATE
        """),
        {
            "bill_id": bill_id,
            "user_id": user_id
        },
    ).mappings().first()

    if bill is None:
        db.rollback()
        raise _not_found()

    if not bill["active"]:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="This bill is paused. Resume it before paying or skipping it."
        )

    return bill


# How many periods one payment may move a bill forward. A weekly bill left
# alone for 20 years is about 1,040 weeks; anything beyond this is a typo in
# the date, and the loop below must always end.
MAX_PERIODS_MOVED = 1200


def _move_due_date(db: Session, bill, paid_on: date | None = None) -> None:
    # Python dates stop at 9999-12-31. A bill due in December 9999 (a typo,
    # but one the form accepts) has no next date, and used to crash with a
    # 500. Undo anything done so far and say what to fix instead.
    try:
        next_due_on = next_due_date(bill["next_due_on"], bill["frequency"])

        # Catching up (MS-117). A bill three months overdue, paid today, used
        # to move one month and stay overdue, so it took three presses and
        # three transactions to clear it. One payment now settles the bill up
        # to the day it was paid: the date keeps moving while it is still
        # before paid_on. Skip passes no paid_on and moves exactly one period.
        moved = 1
        while paid_on is not None and next_due_on < paid_on and moved < MAX_PERIODS_MOVED:
            next_due_on = next_due_date(next_due_on, bill["frequency"])
            moved += 1
    except (OverflowError, ValueError):
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="This bill's due date is too far in the future to move. Edit the date first."
        )

    db.execute(
        text("""
            UPDATE bills
            SET next_due_on = :next_due_on
            WHERE id = :bill_id
        """),
        {
            "next_due_on": next_due_on,
            "bill_id": bill["id"],
        },
    )


# PAY
# In one database transaction: records the payment as an ordinary
# transaction and moves the bill to its next due date after the day it was
# paid (one payment settles a bill that is several periods behind). Either both happen or
# neither does. Returns {bill, transaction}.
# The body is optional: paid_on defaults to today, amount to the bill's.
@router.post("/{bill_id}/pay")
def pay_bill(
    bill_id: UUID,
    user: CurrentUser,
    payment: BillPayment | None = None,
    db: Session = Depends(get_db),
):
    payment = payment or BillPayment()
    paid_on = payment.paid_on or date.today()

    # The same rule as any transaction: it records money that already moved.
    if paid_on > date.today():
        raise HTTPException(
            status_code=400,
            detail="paid_on cannot be in the future"
        )

    bill = _bill_to_move(db, bill_id, user["id"])

    try:
        transaction = db.execute(
            text("""
                INSERT INTO transactions
                    (
                        user_id,
                        type,
                        amount,
                        category,
                        occurred_on,
                        note,
                        savings_goal_id,
                        bill_id,
                        bill_due_on
                    )
                VALUES
                    (
                        :user_id,
                        :type,
                        :amount,
                        :category,
                        :occurred_on,
                        :note,
                        :savings_goal_id,
                        :bill_id,
                        :bill_due_on
                    )
                RETURNING *
            """),
            {
                "user_id": user["id"],
                "type": bill["type"],
                "amount": payment.amount or bill["amount"],
                "category": bill["category"],
                "occurred_on": paid_on,
                "note": f"Bill: {bill['name']}",
                "savings_goal_id": bill["savings_goal_id"],
                # Remembered so the bill can show its last payment, and so
                # deleting this transaction puts the bill back on this date.
                "bill_id": bill["id"],
                "bill_due_on": bill["next_due_on"],
            },
        ).mappings().one()

        _move_due_date(db, bill, paid_on)

        result = {
            "bill": _fetch_bill(db, bill_id, user["id"]),
            "transaction": transaction,
        }

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not pay bill") from exc


# SKIP
# Moves the bill to its next due date without recording any money, for a
# month the bill did not apply (a free month, a cancelled class).
@router.post("/{bill_id}/skip")
def skip_bill(
    bill_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    bill = _bill_to_move(db, bill_id, user["id"])

    _move_due_date(db, bill)

    result = _fetch_bill(db, bill_id, user["id"])

    db.commit()

    return result
