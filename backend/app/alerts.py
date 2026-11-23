import calendar
from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.budgets import BUDGET_WITH_PROGRESS
from app.database import get_db
from app.money_rules import IS_INCOME, IS_SPENDING
from app.months import month_key, month_label
from app.security import CurrentUser


# GET /alerts: what needs the user's attention right now (MS-101).
#
# Alerts are worked out on every request from the user's budgets, bills,
# goals and this month's transactions. Nothing is stored and nothing runs on
# a timer, so an alert disappears by itself the moment its cause is fixed
# (the bill is paid, the goal is topped up).
#
# Every alert has the same shape:
#   key       stays the same for the same situation, so the browser can
#             remember which alerts the user dismissed (MS-102)
#   kind      one of the seven kinds below
#   severity  high, medium or low
#   title     one short line
#   detail    one sentence with the numbers
#   link      the page to open: /budgets, /bills, /goals, or /transactions
#             for overspending (where this month's spending is listed)
#
# kind                 when                                             severity
# BUDGET_OVER          a budget covering today is 100% used or more     high
# BUDGET_NEAR          at or past its own warning threshold, under 100% medium
# BILL_OVERDUE         an active bill due before today                  high
# BILL_DUE_SOON        an active bill due today or within its           medium
#                      remind_days_before
# OVERSPENDING         this month's spending (savings left out) is      high
#                      above this month's income, from the 7th on
# GOAL_DEADLINE_SOON   an active goal, target date within 30 days,      medium
#                      not yet 100% saved
# GOAL_BEHIND_PACE     an active goal more than 10 points behind the    low
#                      share of its time that has passed
router = APIRouter(
    prefix="/alerts",
    tags=["Alerts"],
)


SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

# Early in the month there is often no income yet (payday hasn't come), so
# "you spent more than you earned" would be a false alarm. Only say it from
# this day of the month on.
OVERSPENDING_FROM_DAY = 7

GOAL_DEADLINE_DAYS = 30

# A goal is behind when its saved percent plus this many points is still
# below the percent of its time that has passed.
GOAL_PACE_MARGIN = 10


def _money(value) -> str:
    return f"${Decimal(value):,.2f}"


def _date(day: date) -> str:
    """How a date is written in an alert: "Nov 15, 2026". Built from fixed
    month names, so it reads the same whatever language the server runs in."""
    return f"{calendar.month_abbr[day.month]} {day.day}, {day.year}"


def _days(count: int) -> str:
    return "1 day" if count == 1 else f"{count} days"


def _alert(key, kind, severity, title, detail, link):
    return {
        "key": key,
        "kind": kind,
        "severity": severity,
        "title": title,
        "detail": detail,
        "link": link,
    }


# --- Budgets ----------------------------------------------------------------

def _budget_alerts(db: Session, user_id, today: date):
    # The same numbers and the same EXCEEDED / WARNING rule as
    # GET /budgets/warnings, so the two can never disagree.
    rows = db.execute(
        text(f"""
            SELECT *
            FROM ({BUDGET_WITH_PROGRESS}
                  WHERE b.user_id = :user_id
                    AND :today BETWEEN b.period_start AND b.period_end
            ) AS budget
            WHERE alert_status <> 'OK'
            ORDER BY spent_percent DESC, category
        """),
        {"user_id": user_id, "today": today},
    ).mappings().all()

    alerts = []

    for b in rows:
        month = month_label(b["period_start"])

        if b["alert_status"] == "EXCEEDED":
            alerts.append(_alert(
                f"budget-over:{b['id']}",
                "BUDGET_OVER",
                "high",
                f"{b['category']} budget is used up",
                f"You have spent {_money(b['spent_amount'])} of your "
                f"{_money(b['amount'])} {b['category']} budget for {month} "
                f"({b['spent_percent']}%).",
                "/budgets",
            ))
        else:
            alerts.append(_alert(
                f"budget-near:{b['id']}",
                "BUDGET_NEAR",
                "medium",
                f"{b['category']} budget is almost used up",
                f"You have spent {_money(b['spent_amount'])} of your "
                f"{_money(b['amount'])} {b['category']} budget for {month} "
                f"({b['spent_percent']}%). {_money(b['remaining_amount'])} left.",
                "/budgets",
            ))

    return alerts


# --- Bills ------------------------------------------------------------------

def _bill_alerts(db: Session, user_id, today: date):
    # Paused bills are never due. Bills further away than their own reminder
    # window are not worth an alert yet.
    rows = db.execute(
        text("""
            SELECT id, name, amount, next_due_on,
                   next_due_on - CAST(:today AS date) AS days_until_due
            FROM bills
            WHERE user_id = :user_id
              AND active
              AND next_due_on <= CAST(:today AS date) + remind_days_before
            ORDER BY next_due_on, name
        """),
        {"user_id": user_id, "today": today},
    ).mappings().all()

    alerts = []

    for b in rows:
        days = b["days_until_due"]
        # The due date is part of the key: once the bill is paid and moves to
        # next month, its next reminder is a new alert, not a dismissed one.
        due = b["next_due_on"].isoformat()

        if days < 0:
            alerts.append(_alert(
                f"bill-overdue:{b['id']}:{due}",
                "BILL_OVERDUE",
                "high",
                f"{b['name']} is overdue",
                f"{b['name']} ({_money(b['amount'])}) was due on "
                f"{_date(b['next_due_on'])}, "
                f"{_days(-days)} ago.",
                "/bills",
            ))
        else:
            when = (
                "today" if days == 0
                else f"in {_days(days)}, on {_date(b['next_due_on'])}"
            )
            alerts.append(_alert(
                f"bill-due:{b['id']}:{due}",
                "BILL_DUE_SOON",
                "medium",
                f"{b['name']} is due {'today' if days == 0 else 'soon'}",
                f"{b['name']} ({_money(b['amount'])}) is due {when}.",
                "/bills",
            ))

    return alerts


# --- This month's totals ----------------------------------------------------

def _overspending_alerts(db: Session, user_id, today: date):
    if today.day < OVERSPENDING_FROM_DAY:
        return []

    month_start = today.replace(day=1)

    # Spending, not every expense: money put into savings is left out (see
    # app/money_rules.py). Someone who earns $1,000, spends $300 and saves
    # $900 is not overspending, and used to be told they were (MS-110).
    totals = db.execute(
        text(f"""
            SELECT
                COALESCE(SUM(amount) FILTER (WHERE {IS_SPENDING}), 0) AS spent,
                COALESCE(SUM(amount) FILTER (WHERE {IS_INCOME}), 0) AS earned
            FROM transactions
            WHERE user_id = :user_id
              AND occurred_on >= :month_start
              AND occurred_on <= :today
        """),
        {"user_id": user_id, "month_start": month_start, "today": today},
    ).mappings().one()

    if totals["spent"] <= totals["earned"]:
        return []

    month = month_label(today)

    return [_alert(
        f"overspending:{month_key(today)}",
        "OVERSPENDING",
        "high",
        "You are spending more than you earn",
        f"So far in {month} you have spent {_money(totals['spent'])} and "
        f"earned {_money(totals['earned'])}, "
        f"{_money(totals['spent'] - totals['earned'])} more out than in.",
        "/transactions",
    )]


# --- Savings goals ----------------------------------------------------------

def _percent_of_time_passed(started_on: date, target_date: date, today: date):
    """How much of the time from creating the goal to its target date has
    passed, from 0 to 100. Past the target date it stays at 100."""
    total_days = (target_date - started_on).days
    if total_days <= 0:
        return 100
    passed = (today - started_on).days * 100 / total_days
    return max(0, min(100, passed))


def _goal_alerts(db: Session, user_id, today: date):
    rows = db.execute(
        text("""
            SELECT
                g.id,
                g.name,
                g.target_amount,
                g.target_date,
                CAST(g.created_at AS date) AS started_on,
                p.saved_amount,
                p.progress_percent
            FROM savings_goals g
            JOIN savings_goal_progress p
                ON p.goal_id = g.id
            WHERE g.user_id = :user_id
              AND g.status = 'ACTIVE'
              AND p.progress_percent < 100
            ORDER BY g.target_date, g.name
        """),
        {"user_id": user_id},
    ).mappings().all()

    deadline_alerts = []
    pace_alerts = []

    for g in rows:
        target = g["target_date"]
        saved = f"{_money(g['saved_amount'])} of {_money(g['target_amount'])}"

        if today <= target <= today + timedelta(days=GOAL_DEADLINE_DAYS):
            days = (target - today).days
            when = "today" if days == 0 else f"in {_days(days)}"
            deadline_alerts.append(_alert(
                f"goal-deadline:{g['id']}",
                "GOAL_DEADLINE_SOON",
                "medium",
                f"{g['name']} target date is {when}",
                f"You have saved {saved} ({g['progress_percent']}%) and the "
                f"target date is {_date(target)}.",
                "/goals",
            ))

        time_passed = _percent_of_time_passed(g["started_on"], target, today)

        if g["progress_percent"] + GOAL_PACE_MARGIN < time_passed:
            pace_alerts.append(_alert(
                f"goal-behind:{g['id']}",
                "GOAL_BEHIND_PACE",
                "low",
                f"{g['name']} is behind schedule",
                f"{round(time_passed)}% of the time to {_date(target)} has "
                f"passed, but you have saved {saved} "
                f"({g['progress_percent']}%).",
                "/goals",
            ))

    return deadline_alerts + pace_alerts


# READ
# Every alert that applies to the signed-in user on `today`, most serious
# first. Within one severity they keep the order of the kinds above, and
# within one kind the most urgent comes first (soonest bill, fullest budget,
# nearest goal). An empty list means nothing needs attention.
#
# today=YYYY-MM-DD is optional: the screen sends the browser's local date,
# the same way GET /bills does; otherwise the server's date is used.
@router.get("")
def get_alerts(
    user: CurrentUser,
    today: date | None = None,
    db: Session = Depends(get_db),
):
    user_id = user["id"]
    today = today or date.today()

    alerts = (
        _budget_alerts(db, user_id, today)
        + _bill_alerts(db, user_id, today)
        + _overspending_alerts(db, user_id, today)
        + _goal_alerts(db, user_id, today)
    )

    # sorted() keeps the existing order for alerts of the same severity.
    return sorted(alerts, key=lambda alert: SEVERITY_ORDER[alert["severity"]])
