import csv
import io
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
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
    clean_category,
)
from app.database import get_db
from app.money_rules import TOTAL_COLUMNS
from app.security import CurrentUser


# All routes in this file will start with /transactions.
# Every route requires a signed-in user and only ever touches that user's
# transactions: the user comes from the login token, never from the request.
router = APIRouter(
    prefix="/transactions",
    tags=["Transactions"],
)


TransactionType = Literal["INCOME", "EXPENSE"]


# The database cannot store the NUL character (code 0, "\u0000" in JSON).
# Nobody can type one in the forms, but one sent to the API used to crash the
# request with a 500. Refusing it here gives a 422 that names the field.
# Also used by app/bills.py.
def reject_nul(value: str | None) -> str | None:
    if value is not None and "\x00" in value:
        raise ValueError("cannot contain the NUL character")
    return value


class TransactionCreate(BaseModel):
    type: TransactionType
    # Always positive; type says which direction the money moved.
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    category: str = Field(min_length=1, max_length=50)
    occurred_on: date

    _no_exponent = field_validator("amount", mode="before")(reject_exponent)
    _amount_in_range = field_validator("amount")(check_amount)
    _date_in_range = field_validator("occurred_on")(check_not_ancient)
    _no_nul = field_validator("note", "payment_method")(reject_nul)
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
    _no_nul = field_validator("note", "payment_method")(reject_nul)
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

    # Money put toward a goal is saving, not spending, so it is filed under
    # Savings. Otherwise a Dining expense linked to a goal would count against
    # the Dining budget and as money saved: the same dollars twice (MS-116).
    if values["category"] != SAVINGS_CATEGORY:
        raise HTTPException(
            status_code=400,
            detail=(
                "Money put toward a saving goal must use the Savings category, "
                f"not {values['category']}"
            ),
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

    if constraint == "transactions_goal_means_savings":
        return HTTPException(
            status_code=400,
            detail="Money put toward a saving goal must use the Savings category"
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


# How many rows one page of the list holds when the caller does not say,
# and the most it may ask for. A larger limit is lowered to MAX_PAGE_SIZE
# rather than refused, so a screen asking for "lots" still gets an answer.
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200

# The largest offset accepted. A huge number (99999999999999999999) is too
# big for the database's whole-number type and used to crash the query with a
# 500; now it is a 422 like any other bad paging value. A million rows is far
# more than one person's history.
MAX_OFFSET = 1_000_000


# In LIKE, % and _ are wildcards and \ is the escape character. A \ is put in
# front of each, so searching for "50%" finds the text "50%", not "50
# followed by anything".
def _like_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


# The WHERE part of the list query, and its values. Shared by READ ALL (one
# page), EXPORT (every row) and SUMMARY (the totals), so all three always
# answer the same question.
def _filters(
    user_id: UUID,
    type: str | None,
    start_date: date | None,
    end_date: date | None,
    category: str | None,
    q: str | None,
    savings_goal_id: UUID | None = None,
    bill_id: UUID | None = None,
):
    if start_date is not None and end_date is not None and end_date < start_date:
        raise HTTPException(
            status_code=400,
            detail="end_date cannot be before start_date"
        )

    # Same reason as reject_nul above: the database refuses the NUL
    # character even inside a search, which used to be a 500.
    for name, value in (("q", q), ("category", category)):
        if value is not None and "\x00" in value:
            raise HTTPException(
                status_code=400,
                detail=f"{name} cannot contain the NUL character"
            )

    where = "WHERE user_id = :user_id"
    params = {
        "user_id": user_id
    }

    # Each filter adds a condition only when it was supplied. Values are
    # always passed as parameters, never pasted into the SQL string.
    if type is not None:
        where += " AND type = :type"
        params["type"] = type

    if start_date is not None:
        where += " AND occurred_on >= :start_date"
        params["start_date"] = start_date

    if end_date is not None:
        where += " AND occurred_on <= :end_date"
        params["end_date"] = end_date

    # Cleaned like a saved category, so filtering by "dining" finds "Dining".
    if category is not None:
        where += " AND category = :category"
        params["category"] = clean_category(category)

    # The contributions to one goal, or the payments of one bill. Another
    # user's id simply matches nothing, because user_id is always filtered.
    if savings_goal_id is not None:
        where += " AND savings_goal_id = :savings_goal_id"
        params["savings_goal_id"] = savings_goal_id

    if bill_id is not None:
        where += " AND bill_id = :bill_id"
        params["bill_id"] = bill_id

    # Search: the text anywhere in the note or the category, ignoring
    # capitals (ILIKE). Blank or spaces-only means "no search". The search
    # text is a bound parameter; only the % around it is written in the SQL.
    # A row with no note can still match on its category: NULL ILIKE gives
    # NULL, and the OR then decides on the category alone.
    if q is not None and q.strip():
        where += (
            " AND (note ILIKE '%' || :q || '%' ESCAPE '\\'"
            " OR category ILIKE '%' || :q || '%' ESCAPE '\\')"
        )
        params["q"] = _like_escape(q.strip())

    return where, params


# Runs the list query: one page, or every matching row when limit is None.
def _find_transactions(
    db: Session,
    user_id: UUID,
    limit: int | None = None,
    offset: int = 0,
    **filters,
):
    where, params = _filters(user_id, **filters)

    # created_at breaks ties so rows on the same day keep a stable order.
    # id is the last tie-breaker: rows saved by one import share the same
    # created_at, and paging needs an order that never changes between
    # requests, or a row could show up on two pages or on none.
    query = (
        f"SELECT * FROM transactions {where}"
        " ORDER BY occurred_on DESC, created_at DESC, id DESC"
    )

    if limit is not None:
        query += " LIMIT :limit OFFSET :offset"
        params["limit"] = limit
        params["offset"] = offset

    return db.execute(text(query), params).mappings().all()


# READ ALL
# Gets the user's transactions, newest first, one page at a time.
# Optional filters:
#   type=INCOME or type=EXPENSE   (leave out for all)
#   start_date / end_date         (YYYY-MM-DD, both inclusive)
#   category                      (exact match, e.g. Dining)
#   q                             (text in the note or category, e.g. uber)
#   savings_goal_id / bill_id     (one goal's contributions, one bill's payments)
# Paging (MS-100):
#   limit   rows per page, default 50; more than 200 is lowered to 200
#   offset  rows to skip, default 0; the next page starts at offset + limit
# The reply is still a plain list. There is no total count: a page shorter
# than the limit means it was the last one.
@router.get("")
def get_transactions(
    user: CurrentUser,
    type: TransactionType | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    savings_goal_id: UUID | None = None,
    bill_id: UUID | None = None,
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1),
    offset: int = Query(default=0, ge=0, le=MAX_OFFSET),
    db: Session = Depends(get_db),
):
    return _find_transactions(
        db,
        user["id"],
        type=type,
        start_date=start_date,
        end_date=end_date,
        category=category,
        q=q,
        savings_goal_id=savings_goal_id,
        bill_id=bill_id,
        limit=min(limit, MAX_PAGE_SIZE),
        offset=offset,
    )


# SUMMARY (MS-113)
# How many transactions match the filters, and what they add up to. Takes
# the same filters as READ ALL and builds its WHERE through the same function,
# so the numbers above the list are true for the whole filter, not only for
# the rows the screen has loaded so far.
# What income, spending and saved mean is in app/money_rules.py.
# Declared before /{transaction_id} so "summary" isn't read as an id.
@router.get("/summary")
def get_transactions_summary(
    user: CurrentUser,
    type: TransactionType | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    savings_goal_id: UUID | None = None,
    bill_id: UUID | None = None,
    db: Session = Depends(get_db),
):
    where, params = _filters(
        user["id"],
        type=type,
        start_date=start_date,
        end_date=end_date,
        category=category,
        q=q,
        savings_goal_id=savings_goal_id,
        bill_id=bill_id,
    )

    return db.execute(
        text(f"SELECT COUNT(*) AS count, {TOTAL_COLUMNS} FROM transactions {where}"),
        params,
    ).mappings().one()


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
# (and search) as READ ALL and reads the rows through the same query, so the
# file holds the same transactions, in the same order, as the list on screen.
# It has no paging: the file always holds every matching row, including the
# ones the screen has not loaded yet with Load more.
# Declared before /{transaction_id} so "export" isn't read as an id.
@router.get("/export")
def export_transactions(
    user: CurrentUser,
    type: TransactionType | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
):
    rows = _find_transactions(
        db,
        user["id"],
        type=type,
        start_date=start_date,
        end_date=end_date,
        category=category,
        q=q,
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
#
# Undoing a bill payment (MS-117): a transaction recorded by "Mark paid"
# remembers its bill and the due date it covered. Deleting the bill's latest
# payment puts the bill back on that date, so a mistaken "Mark paid" is fully
# undone. Deleting an older payment leaves the bill alone.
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
            RETURNING id, bill_id, bill_due_on
        """),
        {
            "transaction_id": transaction_id,
            "user_id": user["id"]
        },
    ).mappings().first()

    if result is None:
        db.rollback()

        raise _not_found()

    if result["bill_id"] is not None and result["bill_due_on"] is not None:
        # Only when no later payment of this bill is left, and only ever
        # backwards: next_due_on > bill_due_on. Same transaction as the
        # delete, so both happen or neither does.
        db.execute(
            text("""
                UPDATE bills
                SET next_due_on = :bill_due_on
                WHERE id = :bill_id
                  AND user_id = :user_id
                  AND next_due_on > :bill_due_on
                  AND NOT EXISTS (
                      SELECT 1
                      FROM transactions
                      WHERE bill_id = :bill_id
                        AND bill_due_on > :bill_due_on
                  )
            """),
            {
                "bill_id": result["bill_id"],
                "bill_due_on": result["bill_due_on"],
                "user_id": user["id"],
            },
        )

    db.commit()
