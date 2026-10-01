// Suggested categories, shared by the budget and transaction forms.
//
// Suggestions only: the backend accepts any category. A budget counts the
// expenses whose category is exactly the same text, so offering the same
// spellings in both forms keeps "Dining" from becoming "dining" in one place.
export const EXPENSE_CATEGORIES = [
  'Groceries',
  'Dining',
  'Transport',
  'Entertainment',
  'Utilities',
  'Rent',
  'Shopping',
  'Health',
]

export const INCOME_CATEGORIES = ['Salary', 'Freelance', 'Gift', 'Refund']

// Category used for money put toward a savings goal. It has no budget, so a
// goal contribution never counts as spending against one.
export const SAVINGS_CATEGORY = 'Savings'
