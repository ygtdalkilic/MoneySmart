from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.security import CurrentUser


router = APIRouter(
    prefix="/spending-summary",
    tags=["Spending Summary"],
)


@router.get("")
def get_spending_summary(
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    user_id = user["id"]

    result = db.execute(
        text("""
            SELECT
                COALESCE(
                    SUM(amount) FILTER (
                        WHERE type = 'EXPENSE'
                        AND occurred_on >= date_trunc('month', CURRENT_DATE)
                        AND occurred_on < date_trunc('month', CURRENT_DATE)
                            + interval '1 month'
                    ),
                    0
                ) AS current_month,

                COALESCE(
                    SUM(amount) FILTER (
                        WHERE type = 'EXPENSE'
                        AND occurred_on >= date_trunc('month', CURRENT_DATE)
                            - interval '1 month'
                        AND occurred_on < date_trunc('month', CURRENT_DATE)
                    ),
                    0
                ) AS previous_month

            FROM transactions
            WHERE user_id = :user_id
        """),
        {
            "user_id": user_id
        },
    ).mappings().one()

    current = float(result["current_month"])
    previous = float(result["previous_month"])

    # Not enough previous-month data for comparison
    if previous == 0:
        return {
            "available": False,
            "current_month": current,
            "previous_month": previous,
            "percent_change": None,
            "summary": None,
        }

    difference = current - previous
    percent_change = abs(difference / previous) * 100

    if difference > 0:
        message = (
            f"You spent {percent_change:.0f}% more this month "
            "than last month."
        )

    elif difference < 0:
        message = (
            f"You spent {percent_change:.0f}% less this month "
            "than last month."
        )

    else:
        message = "Your spending is about the same as last month."

    return {
        "available": True,
        "current_month": current,
        "previous_month": previous,
        "percent_change": round(percent_change, 1),
        "summary": message,
    }