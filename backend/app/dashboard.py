from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


@router.get("")
def get_dashboard(
    user_id: UUID,
    month: date,
    db: Session = Depends(get_db),
):
    # First and last date of requested month are calculated by PostgreSQL.
    params = {
        "user_id": user_id,
        "month": month,
    }

    # Monthly income and expenses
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
                ) AS expenses
            FROM transactions
            WHERE user_id = :user_id
              AND occurred_on >= date_trunc('month', CAST(:month AS date))
              AND occurred_on < date_trunc(
                    'month',
                    CAST(:month AS date)
                  ) + interval '1 month'
        """),
        params,
    ).mappings().one()

    # Budget cards including spent / remaining / percentage
    budgets = db.execute(
        text("""
            SELECT *
            FROM budget_progress
            WHERE user_id = :user_id
              AND period_start <= :month
              AND period_end >= :month
            ORDER BY category
        """),
        params,
    ).mappings().all()

    # Saving goal snapshot
    goals = db.execute(
        text("""
            SELECT *
            FROM savings_goal_progress
            WHERE user_id = :user_id
            ORDER BY progress_percent DESC
        """),
        {"user_id": user_id},
    ).mappings().all()

    # Most recent transactions
    recent_transactions = db.execute(
        text("""
            SELECT *
            FROM transactions
            WHERE user_id = :user_id
            ORDER BY occurred_on DESC, created_at DESC
            LIMIT 5
        """),
        {"user_id": user_id},
    ).mappings().all()

    # Budget warnings / exceeded alerts
    alerts = db.execute(
        text("""
            SELECT
                category,
                spent_amount,
                budget_amount,
                spent_percent,
                alert_threshold_percent,
                CASE
                    WHEN spent_percent >= 100
                        THEN 'EXCEEDED'
                    WHEN spent_percent >= alert_threshold_percent
                        THEN 'WARNING'
                END AS alert_type
            FROM budget_progress
            WHERE user_id = :user_id
              AND period_start <= :month
              AND period_end >= :month
              AND spent_percent >= alert_threshold_percent
            ORDER BY spent_percent DESC
        """),
        params,
    ).mappings().all()

    return {
        "month": month,
        "income": totals["income"],
        "expenses": totals["expenses"],
        "balance": totals["income"] - totals["expenses"],
        "budgets": budgets,
        "goals": goals,
        "recent_transactions": recent_transactions,
        "alerts": alerts,
    }