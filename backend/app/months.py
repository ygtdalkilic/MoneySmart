"""Calendar months, in one place.

A budget covers a calendar month, never an arbitrary range of dates. That is
how people think about budgets ("my November dining budget") and it is the
only shape the rest of the app can reason about: the dashboard, the warnings
list and the spending summary all ask "what about *this* month".

Allowing free date ranges produced a real bug. Nothing stopped a user creating
"Dining, 1-30 November" and "Dining, 20 October - 18 November": both covered
today, so both were counted as current, the budgeted limit on screen showed
their total, and a single expense was counted against both. Pinning a budget
to a month makes that impossible, because the one-budget-per-category-per-
period rule in the database then means one per category per month.
"""

import calendar
import re
from datetime import date

# "2026-11". Years are kept to four digits on purpose: a two-digit year is
# ambiguous, and a five-digit one is a typo rather than a date.
MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")

MONTH_FORMAT_HELP = "Month must look like 2026-11 (YYYY-MM)"


def month_key(day: date) -> str:
    """The month a date falls in: date(2026, 11, 9) -> "2026-11"."""
    return f"{day.year:04d}-{day.month:02d}"


def month_label(day: date) -> str:
    """How the month is written for a person: "November 2026"."""
    return f"{calendar.month_name[day.month]} {day.year}"


def parse_month(value: str) -> date:
    """"2026-11" -> date(2026, 11, 1). Raises ValueError on anything else."""
    match = MONTH_RE.match(value.strip())
    if not match:
        raise ValueError(MONTH_FORMAT_HELP)
    year, month = int(match.group(1)), int(match.group(2))
    return date(year, month, 1)


def month_end(first_of_month: date) -> date:
    """The last day of the month `first_of_month` starts."""
    last_day = calendar.monthrange(first_of_month.year, first_of_month.month)[1]
    return first_of_month.replace(day=last_day)


def month_bounds(value: str) -> tuple[date, date]:
    """"2026-11" -> (2026-11-01, 2026-11-30)."""
    start = parse_month(value)
    return start, month_end(start)


def is_whole_month(start: date, end: date) -> bool:
    """True when start..end is exactly one calendar month."""
    return start.day == 1 and end == month_end(start)
