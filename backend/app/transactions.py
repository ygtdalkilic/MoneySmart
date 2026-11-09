import csv
import io
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.amounts import check_amount, check_not_ancient, reject_exponent
from app.categories import (
    ALL_CATEGORIES,
    CATEGORIES_FOR_TYPE,
    category_fits_type,
    check_category,
    clean_category,
)
from app.database import get_db
from app.security import CurrentUser


# All routes in this file will start with /transactions.
# Every route requires a signed-in user and only ever touches that user's
# transactions: the user comes from the login token, never from the request.
router = APIRouter(
    prefix="/transactions",
    tags=["Transactions"],
)


TransactionType = Literal["INCOME", "EXPENSE"]


class TransactionCreate(BaseModel):
    type: TransactionType
    # Always positive; type says which direction the money moved.
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    category: str = Field(min_length=1, max_length=50)
    occurred_on: date

    _no_exponent = field_validator("amount", mode="before")(reject_exponent)
    _amount_in_range = field_validator("amount")(check_amount)
    _date_in_range = field_validator("occurred_on")(check_not_ancient)
    note: str | None = Field(default=None, max_length=255)
    payment_method: str | None = Field(default=None, max_length=30)
    # Set only when this money was put toward a savings goal.
    savings_goal_id: UUID | None = None

    # Only names on the fixed list; " dining " is saved as "Dining". Whether
    # the category suits the type is checked in _check_rules.
    # See app/categories.py.
    @field_validator("category")
    @classmethod
    def tidy_category(cls, value: str):
        return check_category(value, ALL_CATEGORIES)


class TransactionUpdate(BaseModel):
    type: TransactionType | None = None
    amount: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    occurred_on: date | None = None

    _no_exponent = field_validator("amount", mode="before")(reject_exponent)
    _amount_in_range = field_validator("amount")(check_amount)
    _date_in_range = field_validator("occurred_on")(check_not_ancient)
    note: str | None = Field(default=None, max_length=255)
    payment_method: str | None = Field(default=None, max_length=30)
    savings_goal_id: UUID | None = None

    @field_validator("category")
    @classmethod
    def tidy_category(cls, value: str | None):
        if value is None:
            return value
        return check_category(value, ALL_CATEGORIES)


# Rules that need more than one field, or the database, to check.
# Used by both create and update so the two can never disagree.
def _check_rules(db: Session, user_id: UUID, values: dict):
    # A transaction records money that has already moved.
    if values["occurred_on"] > date.today():
        raise HTTPException(
            status_code=400,
            detail="occurred_on cannot be in the future"
        )

    # Checked against the row as it will be, so changing only the type of a
    # Dining expense to INCOME is refused too.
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

    # A contribution is money leaving the user's spending money, so it is
    # an EXPENSE. This keeps goal progress (a sum of linked rows) correct.
    if values["type"] != "EXPENSE":
        raise HTTPException(
            status_code=400,
            detail="Only EXPENSE transactions can be linked to a savings goal"
        )

    # The foreign key only proves the goal exists. It does not prove the
    # goal belongs to this user, so check that here.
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


# Every read, update and delete filters by both id and user_id, so one user
# can never see or change another user's transaction.
def _fetch_transaction(db: Session, transaction_id: UUID, user_id: UUID):
    return db.execute(
        text("""
            SELECT *
            FROM transactions
            WHERE id = :transaction_id
              AND user_id = :user_id
        """),
        {
            "transaction_id": transaction_id,
            "user_id": user_id
        },
    ).mappings().first()


def _not_found():
    return HTTPException(
        status_code=404,
        detail="Transaction not found"
    )


# Turns a constraint violation into a message the user can act on.
def _integrity_error(exc: IntegrityError, fallback: str) -> HTTPException:
    constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)

    if constraint == "transactions_user_id_fkey":
        return HTTPException(
            status_code=404,
            detail="User not found"
        )

    if constraint == "transactions_savings_goal_id_fkey":
        return HTTPException(
            status_code=404,
            detail="Savings goal not found"
        )

    if constraint == "transactions_amount_positive":
        return HTTPException(
            status_code=400,
            detail="amount must be greater than 0"
        )

    if constraint == "transactions_type_valid":
        return HTTPException(
            status_code=400,
            detail="type must be INCOME or EXPENSE"
        )

    return HTTPException(
        status_code=400,
        detail=fallback
    )


# CREATE
# Records a new income or expense
@router.post("", status_code=status.HTTP_201_CREATED)
def create_transaction(
    transaction: TransactionCreate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    values = {**transaction.model_dump(), "user_id": user["id"]}

    _check_rules(db, user["id"], values)

    try:
        result = db.execute(
            text("""
                INSERT INTO transactions
                    (
                        user_id,
                        type,
                        amount,
                        category,
                        occurred_on,
                        note,
                        payment_method,
                        savings_goal_id
                    )
                VALUES
                    (
                        :user_id,
                        :type,
                        :amount,
                        :category,
                        :occurred_on,
                        :note,
                        :payment_method,
                        :savings_goal_id
                    )
                RETURNING *
            """),
            values,
        ).mappings().one()

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not create transaction") from exc


# READ ALL
# Gets the user's transactions, newest first
# Optional filters:
#   type=INCOME or type=EXPENSE   (leave out for all)
#   start_date / end_date         (YYYY-MM-DD, both inclusive)
#   category                      (exact match, e.g. Dining)
@router.get("")
def get_transactions(
    user: CurrentUser,
    type: TransactionType | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
):
    if start_date is not None and end_date is not None and end_date < start_date:
        raise HTTPException(
            status_code=400,
            detail="end_date cannot be before start_date"
        )

    query = "SELECT * FROM transactions WHERE user_id = :user_id"
    params = {
        "user_id": user["id"]
    }

    # Each filter adds a condition only when it was supplied. Values are
    # always passed as parameters, never pasted into the SQL string.
    if type is not None:
        query += " AND type = :type"
        params["type"] = type

    if start_date is not None:
        query += " AND occurred_on >= :start_date"
        params["start_date"] = start_date

    if end_date is not None:
        query += " AND occurred_on <= :end_date"
        params["end_date"] = end_date

    # Cleaned like a saved category, so filtering by "dining" finds "Dining".
    if category is not None:
        query += " AND category = :category"
        params["category"] = clean_category(category)

    # created_at breaks ties so rows on the same day keep a stable order.
    query += " ORDER BY occurred_on DESC, created_at DESC"

    return db.execute(text(query), params).mappings().all()


EXPORT_COLUMNS = [
    "date",
    "type",
    "category",
    "amount",
    "payment_method",
    "saving_goal",
    "note",
]


# A spreadsheet runs a cell starting with one of these as a formula, so a
# note like "=HYPERLINK(...)" could do something when the file is opened.
# A leading ' makes the spreadsheet show it as plain text instead.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _csv_text(value: str | None) -> str:
    if not value:
        return ""
    if value.startswith(FORMULA_START):
        return "'" + value
    return value


# EXPORT
# Downloads the user's transactions as a CSV file. Takes the same filters
# as READ ALL and reads the rows through it, so the file always holds the
# same transactions, in the same order, as the list on screen.
# Declared before /{transaction_id} so "export" isn't read as an id.
@router.get("/export")
def export_transactions(
    user: CurrentUser,
    type: TransactionType | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
):
    rows = get_transactions(
        user=user,
        type=type,
        start_date=start_date,
        end_date=end_date,
        category=category,
        db=db,
    )

    # The list shows a goal's name, not its id.
    goal_names = dict(
        db.execute(
            text("""
                SELECT id, name
                FROM savings_goals
                WHERE user_id = :user_id
            """),
            {
                "user_id": user["id"]
            },
        ).all()
    )

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(EXPORT_COLUMNS)

    for row in rows:
        writer.writerow([
            row["occurred_on"].isoformat(),
            row["type"],
            _csv_text(row["category"]),
            # Always positive, like in the database; type gives the direction.
            f"{row['amount']:.2f}",
            _csv_text(row["payment_method"]),
            _csv_text(goal_names.get(row["savings_goal_id"])),
            _csv_text(row["note"]),
        ])

    filename = f"moneysmart-transactions-{date.today().isoformat()}.csv"

    # The byte order mark tells Excel the file is UTF-8, so accented
    # characters in notes don't come out garbled.
    return Response(
        content="﻿" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


# READ ONE
# Gets one specific transaction, only if it belongs to this user
@router.get("/{transaction_id}")
def get_transaction(
    transaction_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = _fetch_transaction(db, transaction_id, user["id"])

    if result is None:
        raise _not_found()

    return result


# UPDATE
# Updates only the fields that were supplied
@router.patch("/{transaction_id}")
def update_transaction(
    transaction_id: UUID,
    transaction: TransactionUpdate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    user_id = user["id"]

    changes = transaction.model_dump(exclude_unset=True)

    if not changes:
        raise HTTPException(
            status_code=400,
            detail="No fields supplied for update"
        )

    # note, payment_method and savings_goal_id can be cleared by sending
    # null; every other column is NOT NULL.
    clearable = {"note", "payment_method", "savings_goal_id"}
    cleared = [
        field for field, value in changes.items()
        if value is None and field not in clearable
    ]

    if cleared:
        raise HTTPException(
            status_code=400,
            detail=f"{', '.join(cleared)} cannot be null"
        )

    existing = _fetch_transaction(db, transaction_id, user_id)

    if existing is None:
        raise _not_found()

    # Check the rules against the row as it will look after the update,
    # e.g. changing type to INCOME on a goal contribution must be rejected.
    _check_rules(db, user_id, {**existing, **changes})

    set_clause = ", ".join(
        f"{field} = :{field}"
        for field in changes
    )

    changes["transaction_id"] = transaction_id
    changes["user_id"] = user_id

    try:
        result = db.execute(
            text(f"""
                UPDATE transactions
                SET {set_clause}
                WHERE id = :transaction_id
                  AND user_id = :user_id
                RETURNING *
            """),
            changes,
        ).mappings().one()

        db.commit()

        return result

    except IntegrityError as exc:
        db.rollback()

        raise _integrity_error(exc, "Could not update transaction") from exc


# DELETE
# Removes a transaction. Budgets and goal progress update on their own,
# because both are calculated from transactions by the database views.
@router.delete(
    "/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_transaction(
    transaction_id: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
            DELETE FROM transactions
            WHERE id = :transaction_id
              AND user_id = :user_id
            RETURNING id
        """),
        {
            "transaction_id": transaction_id,
            "user_id": user["id"]
        },
    ).first()

    if result is None:
        db.rollback()

        raise _not_found()

    db.commit()
