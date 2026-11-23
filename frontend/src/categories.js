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

// One colour per category, used wherever a category is drawn: the dots in the
// transaction list, the report charts and the budget ring. Dining is the same
// orange on every screen, so a colour can be recognised without reading the
// legend again. Chosen to stay readable on both the light and the dark theme.
const CATEGORY_COLORS = {
  Groceries: '#5fa55a',
  Dining: '#e56f43',
  Transport: '#4f8fe6',
  Entertainment: '#a26bd6',
  Utilities: '#d9a514',
  Rent: '#8a8f98',
  Shopping: '#e0569b',
  Health: '#2fb3a3',
  Subscriptions: '#7c6cf0',
  Insurance: '#b08968',
  Education: '#3aa0c9',
  Travel: '#f08c2e',
  'Personal care': '#d977b0',
  Savings: '#b8d635',
  Salary: '#50a060',
  Freelance: '#3bb08f',
  Gift: '#c98bdb',
  Refund: '#7fb7e8',
  Other: '#9a988e',
}

export function categoryColor(name) {
  return CATEGORY_COLORS[name] ?? CATEGORY_COLORS.Other
}

// How a transaction was paid. A fixed list, so "Debit", "debit" and
// "DEBIT CARD" cannot become three different values. A value that came in
// through an import and is not on the list is kept as it was typed.
export const PAYMENT_METHODS = ['Cash', 'Debit', 'Credit', 'Transfer', 'Other']
