from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.money_rules import TOTAL_COLUMNS
from app.security import CurrentUser


# GET /reports: income, spending and saving for a range of dates, added up by
# the database. The dashboard and the Reports page both read their numbers
# from here, so the two can never disagree.
router = APIRouter(
    prefix="/reports",
    tags=["Reports"],
)


GroupBy = Literal["day", "week", "month"]


# These SQL fragments are chosen only from this fixed dictionary.
# No user text is inserted directly into SQL.
PERIOD_SQL = {
    "day": "occurred_on",
    "week": "date_trunc('week', occurred_on)::date",
    "month": "date_trunc('month', occurred_on)::date",
}

# Every query below reads the same rows: this user's, inside the dates.
IN_RANGE = """
    FROM transactions
    WHERE user_id = :user_id
      AND occurred_on >= :start_date
      AND occurred_on <= :end_date
"""


# What income, spending and saved mean is written once, in
# app/money_rules.py. Each row of the reply carries all four numbers:
#   income    money in
#   spending  expenses, without money put into savings
#   saved     money put into savings
#   net       income - spending - saved: what is left over
@router.get("")
def get_report(
    user: CurrentUser,
    start_date: date,
    end_date: date,
    group_by: GroupBy = "month",
    db: Session = Depends(get_db),
):
    if end_date < start_date:
        raise HTTPException(
            status_code=400,
            detail="end_date cannot be before start_date",
        )

    params = {
        "user_id": user["id"],
        "start_date": start_date,
        "end_date": end_date,
    }

    # Overall totals for the selected date range.
    totals = db.execute(
        text(f"SELECT {TOTAL_COLUMNS} {IN_RANGE}"),
        params,
    ).mappings().one()

    # Totals by category, biggest spending first.
    categories = db.execute(
        text(f"""
            SELECT category, {TOTAL_COLUMNS}
            {IN_RANGE}
            GROUP BY category
            ORDER BY spending DESC, saved DESC, income DESC, category
        """),
        params,
    ).mappings().all()

    # Trend grouped in PostgreSQL rather than Python/React.
    period_sql = PERIOD_SQL[group_by]

    trend = db.execute(
        text(f"""
            SELECT {period_sql} AS period_start, {TOTAL_COLUMNS}
            {IN_RANGE}
            GROUP BY {period_sql}
            ORDER BY period_start
        """),
        params,
    ).mappings().all()

    return {
        "start_date": start_date,
        "end_date": end_date,
        "group_by": group_by,
        "totals": totals,
        "categories": categories,
        "trend": trend,
    }
