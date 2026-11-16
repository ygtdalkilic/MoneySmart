import calendar
from contextlib import contextmanager
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.money_rules import IS_SPENDING
from app.security import CurrentUser


router = APIRouter(
    prefix="/spending-summary",
    tags=["Spending Summary"],
)


# MS-034: the summary is extra context on the dashboard, not something the
# rest of the page needs. When the database cannot be reached, say so in a
# sentence a person can read, with the 503 that /health/db already uses for
# the same situation. Letting the SQLAlchemy error escape would instead give
# a bare 500 and put a stack trace in the logs for a case we expect to happen
# (the free hosting tier puts the database to sleep).
UNAVAILABLE = (
    "The spending summary is unavailable right now. Please try again in a moment."
)

# The estimate sits in the same panel and fails for the same reason.
ESTIMATE_UNAVAILABLE = (
    "The spending estimate is unavailable right now. Please try again in a moment."
)


@contextmanager
def _unavailable_instead_of_crashing(detail: str = UNAVAILABLE):
    try:
        yield
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail=detail) from exc


@router.get("")
def get_spending_summary(
    user: CurrentUser,
    today: date | None = None,
    db: Session = Depends(get_db),
):
    user_id = user["id"]

    # today=YYYY-MM-DD is optional: the screen sends the browser's local date,
    # the same way GET /bills and GET /alerts do, so "this month" means the
    # same month on every card. Otherwise the server's date is used.
    this_month = _first_of_month(today or date.today())
    last_month = _first_of_month(this_month, 1)
    next_month = _first_of_month(this_month, -1)

    with _unavailable_instead_of_crashing():
        result = db.execute(
            text(f"""
                SELECT
                    COALESCE(
                        SUM(amount) FILTER (
                            WHERE occurred_on >= :this_month
                            AND occurred_on < :next_month
                        ),
                        0
                    ) AS current_month,

                    COALESCE(
                        SUM(amount) FILTER (
                            WHERE occurred_on >= :last_month
                            AND occurred_on < :this_month
                        ),
                        0
                    ) AS previous_month

                FROM transactions
                WHERE user_id = :user_id
                  AND {IS_SPENDING}
            """),
            {
                "user_id": user_id,
                "this_month": this_month,
                "last_month": last_month,
                "next_month": next_month,
            },
        ).mappings().one()

    # Postgres sums NUMERIC exactly and hands back a Decimal. Keep it a
    # Decimal for the arithmetic below, like the rest of the app: float cannot
    # hold most cent values exactly (202.10 is really 202.09999...), so the
    # percentage could round the wrong way. Only the reply turns into numbers.
    current = Decimal(result["current_month"])
    previous = Decimal(result["previous_month"])

    # Not enough previous-month data for comparison
    if previous == 0:
        return {
            "available": False,
            "current_month": float(current),
            "previous_month": float(previous),
            "percent_change": None,
            "summary": None,
        }

    difference = current - previous
    percent_change = (abs(difference / previous) * 100).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )

    # This month is only partly over, so "X% less than last month" would be
    # misleading (on day 3 almost everyone has "spent less"). Say what has
    # been spent so far, and what last month totalled, and let the reader compare.
    if current == 0:
        message = "No spending recorded yet this month."
    else:
        message = (
            f"So far this month you have spent ${current:,.2f}; "
            f"last month you spent ${previous:,.2f} in total."
        )

    return {
        "available": True,
        "current_month": float(current),
        "previous_month": float(previous),
        "percent_change": float(percent_change),
        "summary": message,
    }


# --- Next-month estimate ----------------------------------------------------

# How many full calendar months before this one the estimate looks at.
ESTIMATE_MONTHS = 3

# A month is a "sudden jump" over the one before it only when it is BOTH more
# than 50% higher AND more than $50 higher. Both are needed: $20 -> $45 is
# +125% but small money, and $1000 -> $1040 is a real amount but a tiny change.
JUMP_PERCENT = Decimal("50")
JUMP_DOLLARS = Decimal("50")

CENTS = Decimal("0.01")


def _first_of_month(day: date, months_back: int = 0) -> date:
    """The first day of the month `months_back` months before `day`'s month."""
    index = day.year * 12 + (day.month - 1) - months_back
    return date(index // 12, index % 12 + 1, 1)


def _month_key(month: date) -> str:
    return month.strftime("%Y-%m")


def _money(value: Decimal) -> str:
    return f"${value:,.2f}"


def _month_range_label(first: date, last: date) -> str:
    """"September", "July-September", or "November 2026-January 2027"."""
    if first == last:
        return f"{calendar.month_name[first.month]} {first.year}"
    if first.year == last.year:
        return f"{calendar.month_name[first.month]}-{calendar.month_name[last.month]}"
    return (
        f"{calendar.month_name[first.month]} {first.year}-"
        f"{calendar.month_name[last.month]} {last.year}"
    )


# Describes what the user spent; it never tells them what to do. The wording is
# tested so that stays true.
@router.get("/estimate")
def get_spending_estimate(
    user: CurrentUser,
    today: date | None = None,
    db: Session = Depends(get_db),
):
    user_id = user["id"]
    this_month = _first_of_month(today or date.today())

    with _unavailable_instead_of_crashing(ESTIMATE_UNAVAILABLE):
        first_transaction = db.execute(
            text("SELECT MIN(occurred_on) FROM transactions WHERE user_id = :user_id"),
            {"user_id": user_id},
        ).scalar()

    # The last 3 full months, oldest first, skipping any month before the
    # month of the user's first transaction: before that they had no records,
    # and counting those months as $0 would pull the average down. The month of
    # the first transaction does count; the reason text names the months used,
    # so the reader can see what the number is based on.
    first_month = (
        _first_of_month(first_transaction) if first_transaction is not None else None
    )
    months = [
        month
        for month in (
            _first_of_month(this_month, back)
            for back in range(ESTIMATE_MONTHS, 0, -1)
        )
        if first_month is not None and month >= first_month
    ]

    if not months:
        return {"available": False, "months": [], "categories": []}

    # Spending only: income and money put into savings are left out by the
    # shared rule in app/money_rules.py.
    with _unavailable_instead_of_crashing(ESTIMATE_UNAVAILABLE):
        rows = db.execute(
            text(f"""
                SELECT
                    category,
                    date_trunc('month', occurred_on)::date AS month,
                    SUM(amount) AS total
                FROM transactions
                WHERE user_id = :user_id
                  AND {IS_SPENDING}
                  AND occurred_on >= :window_start
                  AND occurred_on < :this_month
                GROUP BY category, date_trunc('month', occurred_on)
            """),
            {
                "user_id": user_id,
                "window_start": months[0],
                "this_month": this_month,
            },
        ).mappings().all()

    # category -> {month: total}. A month missing from the inner dict means
    # nothing was spent in that category that month, which counts as $0.
    spent: dict[str, dict[date, Decimal]] = {}
    for row in rows:
        spent.setdefault(row["category"], {})[row["month"]] = row["total"]

    last_month = months[-1]
    month_before = _first_of_month(last_month, 1)
    label = _month_range_label(months[0], months[-1])

    categories = []
    for category, by_month in spent.items():
        average = (sum(by_month.values()) / len(months)).quantize(
            CENTS, rounding=ROUND_HALF_UP
        )
        reason = f"About {_money(average)} next month, based on your average for {label}."

        jump = None
        before = by_month.get(month_before, Decimal(0))
        latest = by_month.get(last_month, Decimal(0))
        # A month with no spending in this category (before == 0) is not
        # compared: "up from $0" has no percentage and is not a sudden jump.
        if (
            month_before in months
            and before > 0
            and latest - before > JUMP_DOLLARS
            and (latest - before) / before * 100 > JUMP_PERCENT
        ):
            percent = round(float((latest - before) / before * 100), 1)
            jump = {
                "from_month": _month_key(month_before),
                "from": str(before.quantize(CENTS)),
                "to_month": _month_key(last_month),
                "to": str(latest.quantize(CENTS)),
                "percent": percent,
            }
            reason += (
                f" Up from {_money(before)} in {calendar.month_name[month_before.month]} "
                f"to {_money(latest)} in {calendar.month_name[last_month.month]}."
            )

        categories.append({
            "category": category,
            "estimate": str(average),
            "reason": reason,
            "jump": jump,
        })

    categories.sort(key=lambda c: Decimal(c["estimate"]), reverse=True)

    return {
        "available": True,
        "months": [_month_key(m) for m in months],
        "categories": categories,
    }
