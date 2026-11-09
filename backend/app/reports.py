from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import CurrentUser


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
        text("""
            SELECT
                COALESCE(
                    SUM(amount) FILTER (WHERE type = 'INCOME'),
                    0
                ) AS income,

                COALESCE(
                    SUM(amount) FILTER (WHERE type = 'EXPENSE'),
                    0
                ) AS spending,

                COALESCE(
                    SUM(
                        CASE
                            WHEN type = 'INCOME' THEN amount
                            ELSE -amount
                        END
                    ),
                    0
                ) AS net

            FROM transactions
            WHERE user_id = :user_id
              AND occurred_on >= :start_date
              AND occurred_on <= :end_date
        """),
        params,
    ).mappings().one()

    # Totals by category.
    categories = db.execute(
        text("""
            SELECT
                category,

                COALESCE(
                    SUM(amount) FILTER (WHERE type = 'INCOME'),
                    0
                ) AS income,

                COALESCE(
                    SUM(amount) FILTER (WHERE type = 'EXPENSE'),
                    0
                ) AS spending,

                COALESCE(
                    SUM(
                        CASE
                            WHEN type = 'INCOME' THEN amount
                            ELSE -amount
                        END
                    ),
                    0
                ) AS net

            FROM transactions
            WHERE user_id = :user_id
              AND occurred_on >= :start_date
              AND occurred_on <= :end_date

            GROUP BY category

            ORDER BY
                spending DESC,
                income DESC,
                category
        """),
        params,
    ).mappings().all()

    # Trend grouped in PostgreSQL rather than Python/React.
    period_sql = PERIOD_SQL[group_by]

    trend = db.execute(
        text(f"""
            SELECT
                {period_sql} AS period_start,

                COALESCE(
                    SUM(amount) FILTER (WHERE type = 'INCOME'),
                    0
                ) AS income,

                COALESCE(
                    SUM(amount) FILTER (WHERE type = 'EXPENSE'),
                    0
                ) AS spending,

                COALESCE(
                    SUM(
                        CASE
                            WHEN type = 'INCOME' THEN amount
                            ELSE -amount
                        END
                    ),
                    0
                ) AS net

            FROM transactions
            WHERE user_id = :user_id
              AND occurred_on >= :start_date
              AND occurred_on <= :end_date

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