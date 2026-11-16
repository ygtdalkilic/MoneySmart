"""What counts as income, spending and saving. One place, used everywhere.

A transaction is INCOME or EXPENSE. Money put toward a savings goal is stored
as an EXPENSE in the Savings category, because it leaves the user's spending
money. But it is not *spending*: someone who moves $900 into their emergency
fund has saved $900, not overspent by $900.

Before this file existed each screen decided for itself. The dashboard, the
reports and the overspending alert counted savings as spending; the estimate
and the budgets did not. So the same month showed different "spending"
figures, and saving more made the savings rate go down.

The rule, in SQL, for any query over the transactions table:

    income    type = 'INCOME'
    spending  an EXPENSE in any category except Savings
    saved     an EXPENSE in the Savings category

A row linked to a savings goal is always in the Savings category (the
transactions_goal_means_savings rule in the database), so "saved" covers
every goal contribution, plus savings the user did not tie to a goal.

    net = income - spending - saved    (what is left over, unassigned)
"""

from app.categories import SAVINGS_CATEGORY

# The category name is a constant from our own code, never user input, so it
# is safe to write into the SQL text.
IS_INCOME = "type = 'INCOME'"
IS_SPENDING = f"(type = 'EXPENSE' AND category <> '{SAVINGS_CATEGORY}')"
IS_SAVED = f"(type = 'EXPENSE' AND category = '{SAVINGS_CATEGORY}')"

# The four totals as SELECT columns. Use inside any query that reads from
# transactions, with whatever WHERE and GROUP BY the caller needs:
#
#     SELECT {TOTAL_COLUMNS} FROM transactions WHERE user_id = :user_id
TOTAL_COLUMNS = f"""
    COALESCE(SUM(amount) FILTER (WHERE {IS_INCOME}), 0)   AS income,
    COALESCE(SUM(amount) FILTER (WHERE {IS_SPENDING}), 0) AS spending,
    COALESCE(SUM(amount) FILTER (WHERE {IS_SAVED}), 0)    AS saved,
    COALESCE(SUM(CASE WHEN type = 'INCOME' THEN amount ELSE -amount END), 0) AS net
"""
