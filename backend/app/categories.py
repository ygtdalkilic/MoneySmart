"""The fixed category list, and the rules for cleaning and checking a category.

Categories come from this list only (MS-052): the forms offer it as dropdowns,
the API refuses anything else, and an import saves a category it doesn't know
as "Other". A budget counts the expenses whose category is exactly the same
text (see the budget_progress view in docs/database/schema.sql), so a fixed
list means budgets and transactions always match.

Keep this list the same as frontend/src/categories.js, which the dropdowns
show. tests/test_categories.py fails if the two drift apart.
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
    "Subscriptions",
    "Insurance",
    "Education",
    "Travel",
    "Personal care",
]

INCOME_CATEGORIES = ["Salary", "Freelance", "Gift", "Refund"]

# Money put toward a savings goal.
SAVINGS_CATEGORY = "Savings"

# Anything that fits none of the others, for income and expenses alike.
OTHER_CATEGORY = "Other"

# Which categories each type of transaction can have.
CATEGORIES_FOR_TYPE = {
    "EXPENSE": [*EXPENSE_CATEGORIES, SAVINGS_CATEGORY, OTHER_CATEGORY],
    "INCOME": [*INCOME_CATEGORIES, OTHER_CATEGORY],
}

# Budgets limit spending. Savings is left out so that money put toward a
# goal never counts as spending against a budget.
BUDGET_CATEGORIES = [*EXPENSE_CATEGORIES, OTHER_CATEGORY]

ALL_CATEGORIES = [
    *EXPENSE_CATEGORIES,
    SAVINGS_CATEGORY,
    *INCOME_CATEGORIES,
    OTHER_CATEGORY,
]

# "dining" -> "Dining", for every name on the list.
_STANDARD_SPELLING = {name.lower(): name for name in ALL_CATEGORIES}


def clean_category(value: str) -> str:
    """Trims the name, turns any run of spaces inside it into one space, and
    uses the list's spelling when the name is on the list, ignoring case, so
    " dining " becomes "Dining". A name that is not on the list comes back
    tidied but otherwise as typed; check_category and imported_category decide
    what happens to it.
    """
    cleaned = " ".join(value.split())
    return _STANDARD_SPELLING.get(cleaned.lower(), cleaned)


def check_category(value: str, allowed: list[str]) -> str:
    """For the forms and the API: the list's spelling of the name, or a
    ValueError that names the choices. Use as a Pydantic validator."""
    name = clean_category(value)

    if not name:
        raise ValueError("category cannot be blank")

    if name not in allowed:
        raise ValueError(f"category must be one of: {', '.join(allowed)}")

    return name


def category_fits_type(category: str, type_: str) -> bool:
    return category in CATEGORIES_FOR_TYPE.get(type_, [])


def imported_category(value: str, type_: str) -> str:
    """For imports: a name on the list for this type of transaction keeps the
    list's spelling; anything else, such as "Coffee", or "Salary" on an
    expense, is saved as Other."""
    name = clean_category(value)

    if category_fits_type(name, type_):
        return name

    return OTHER_CATEGORY
