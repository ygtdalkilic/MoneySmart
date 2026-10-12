"""The shared category list and the one rule for cleaning a category name.

A budget counts the expenses whose category is exactly the same text (see the
budget_progress view in docs/database/schema.sql), so budgets and transactions
are both cleaned with clean_category before they are saved. That way
" Dining ", "dining" and "DINING" are all stored as "Dining" and match.

Keep this list the same as frontend/src/categories.js, which the forms offer.
"""

EXPENSE_CATEGORIES = [
    "Groceries",
    "Dining",
    "Transport",
    "Entertainment",
    "Utilities",
    "Rent",
    "Shopping",
    "Health",
]

INCOME_CATEGORIES = ["Salary", "Freelance", "Gift", "Refund"]

# Money put toward a savings goal.
SAVINGS_CATEGORY = "Savings"

# "dining" -> "Dining", for every name on the list.
_STANDARD_SPELLING = {
    name.lower(): name
    for name in [*EXPENSE_CATEGORIES, *INCOME_CATEGORIES, SAVINGS_CATEGORY]
}


def clean_category(value: str) -> str:
    """Trims the name, turns any run of spaces inside it into one space, and
    uses the list's spelling when the name is on the list, ignoring case.

    A name that is not on the list keeps the letters it was typed with, so
    "coffee" and "Coffee" are still two categories until the fixed list
    (MS-052) replaces free text.
    """
    cleaned = " ".join(value.split())
    return _STANDARD_SPELLING.get(cleaned.lower(), cleaned)
