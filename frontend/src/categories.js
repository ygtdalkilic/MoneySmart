// The fixed category list (MS-052). Every category field is a dropdown built
// from these lists, and the backend refuses any other name, so budgets and
// transactions always use the same spelling and a budget always counts its
// expenses.
//
// Must match backend/app/categories.py; a backend test fails if they differ.
export const EXPENSE_CATEGORIES = [
  'Groceries',
  'Dining',
  'Transport',
  'Entertainment',
  'Utilities',
  'Rent',
  'Shopping',
  'Health',
  'Subscriptions',
  'Insurance',
  'Education',
  'Travel',
  'Personal care',
]

export const INCOME_CATEGORIES = ['Salary', 'Freelance', 'Gift', 'Refund']

// Category used for money put toward a savings goal. It has no budget, so a
// goal contribution never counts as spending against one.
export const SAVINGS_CATEGORY = 'Savings'

// Anything that fits none of the others, for income and expenses alike. An
// imported category that isn't on the list is saved as this.
export const OTHER_CATEGORY = 'Other'

// What each type of transaction can be filed under.
export const CATEGORIES_FOR_TYPE = {
  EXPENSE: [...EXPENSE_CATEGORIES, SAVINGS_CATEGORY, OTHER_CATEGORY],
  INCOME: [...INCOME_CATEGORIES, OTHER_CATEGORY],
}

// Budgets limit spending, so they use the spending categories, without Savings.
export const BUDGET_CATEGORIES = [...EXPENSE_CATEGORIES, OTHER_CATEGORY]

export const ALL_CATEGORIES = [
  ...EXPENSE_CATEGORIES,
  SAVINGS_CATEGORY,
  ...INCOME_CATEGORIES,
  OTHER_CATEGORY,
]
