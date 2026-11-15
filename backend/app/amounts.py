"""Limits on the numbers and dates a user can type.

The database columns are NUMERIC(12,2) and DATE, which between them accept
$9,999,999,999.99 and the year 1000. Neither is a real amount or a real date
in a personal budgeting app: both are typos, and both make every total and
chart they appear in useless. These are the bounds the API applies on top.
"""

from datetime import date
from decimal import Decimal

# A hundred million dollars, to the cent. Comfortably past any real personal
# transaction while keeping the numbers inside what the screens can show
# without the layout falling apart.
MAX_AMOUNT = Decimal("99999999.99")

# Early enough for any record a person might still be entering, late enough
# that a mistyped year ("1000", "0202") is caught.
MIN_DATE = date(1900, 1, 1)


def check_amount(value: Decimal | None) -> Decimal | None:
    """Upper bound on money. The lower bound is Field(gt=0) at each use.

    None passes straight through: on an update it means "clear this field",
    and whether that is allowed is decided by the route, which answers 400
    with a message naming the field rather than a validation error.
    """
    if value is None:
        return None
    if value > MAX_AMOUNT:
        raise ValueError(f"Amount must be {MAX_AMOUNT:,} or less")
    return value


def reject_exponent(value):
    """Refuse "1e5" and friends, before Pydantic turns them into a number.

    Pydantic accepts scientific notation for a Decimal, so "1e5" was quietly
    stored as 100000.00. Nobody types that on purpose in a money field; it
    comes from a spreadsheet export or a fat-fingered paste, and silently
    multiplying someone's grocery bill by ten thousand is the worst way to
    find out.
    """
    if value is None:
        return None
    if isinstance(value, str) and ("e" in value.lower()):
        raise ValueError("Amount must be a plain number, for example 25.00")
    return value


def check_not_ancient(value: date | None) -> date | None:
    """Lower bound on dates. Future dates are refused where they are used,
    because what counts as "the future" differs per field: a transaction has
    already happened, a saving goal has not."""
    if value is None:
        return None
    if value < MIN_DATE:
        raise ValueError(f"Date must be on or after {MIN_DATE.isoformat()}")
    return value
