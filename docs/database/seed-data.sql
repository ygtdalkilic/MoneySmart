-- MoneySmart - Sample data for development and testing
--
-- Run schema.sql first, then this file.
--
-- The numbers here are chosen deliberately, not randomly. They produce the
-- specific situations the application has to handle correctly:
--
--   * a budget well under its limit          (Groceries, September: 50%)
--   * a budget past its warning threshold    (Dining, September: 85%)
--   * a budget over its limit                (Transport, September: 110%)
--   * a budget with no spending at all       (Entertainment, September: 0%)
--   * expenses in categories with no budget  (Rent, Utilities)
--   * a savings goal in each of the four possible states
--   * a goal at exactly 100%                 (New Laptop)
--   * three months of history, with a spike in Dining during August
--   * two users, to confirm data never leaks between accounts
--   * the same goal name used by both users, which must be allowed
--
-- Amounts are in dollars. No currency column exists yet; a single currency
-- is assumed for now.


-- =====================================================================
-- RESET
-- ---------------------------------------------------------------------
-- Makes this file safe to re-run without duplicating rows.
-- Deleted in dependency order: children before parents.
-- =====================================================================

DELETE FROM transactions;
DELETE FROM savings_goals;
DELETE FROM budgets;
DELETE FROM users;


-- =====================================================================
-- USERS
-- ---------------------------------------------------------------------
-- IDs are hard-coded rather than generated, so the rows below can
-- reference them and so the data is identical every time it is loaded.
--
-- Both accounts log in with the password  Password123!
-- password_hash is its bcrypt hash, the same format POST /auth/register
-- stores. Demo data only: never reuse this password anywhere real.
-- =====================================================================

INSERT INTO users (id, email, password_hash, display_name, created_at) VALUES
    ('11111111-1111-4111-8111-111111111111',
     'alex.demo@example.com',
     '$2b$12$.4eE9MQZerS7eYKmifvE8eyr9/yN9Vj14216LsyWCL4LNf1TLkemC',
     'Alex Demo',
     '2026-07-01 09:00:00-04'),

    ('22222222-2222-4222-8222-222222222222',
     'priya.demo@example.com',
     '$2b$12$.4eE9MQZerS7eYKmifvE8eyr9/yN9Vj14216LsyWCL4LNf1TLkemC',
     'Priya Demo',
     '2026-08-15 14:30:00-04');


-- =====================================================================
-- SAVINGS GOALS
-- ---------------------------------------------------------------------
-- One goal in each status, so every state the application must render is
-- present in the test data.
--
-- Note that achieved_at is set only for the ACHIEVED goal. The schema
-- enforces this: a CHECK constraint rejects an achieved goal without a
-- timestamp, or a timestamp on a goal that is not achieved.
-- =====================================================================

INSERT INTO savings_goals
    (id, user_id, name, target_amount, target_date, status, note, achieved_at, created_at)
VALUES
    -- ACTIVE, partway there. Ends up at 30% once contributions are loaded.
    ('a1111111-0000-4000-8000-000000000001',
     '11111111-1111-4111-8111-111111111111',
     'Emergency Fund', 5000.00, '2027-06-30', 'ACTIVE',
     'Three months of expenses', NULL, '2026-07-01 09:15:00-04'),

    -- ACHIEVED, at exactly 100%. Tests that progress caps correctly.
    ('a1111111-0000-4000-8000-000000000002',
     '11111111-1111-4111-8111-111111111111',
     'New Laptop', 1200.00, '2026-09-01', 'ACHIEVED',
     'Replaced the old one', '2026-08-20 18:45:00-04', '2026-07-01 09:20:00-04'),

    -- PAUSED, with some money already contributed.
    ('a1111111-0000-4000-8000-000000000003',
     '11111111-1111-4111-8111-111111111111',
     'Vacation', 3000.00, '2027-05-01', 'PAUSED',
     'On hold until the car is sorted', NULL, '2026-07-10 11:00:00-04'),

    -- CANCELLED, with no contributions. Tests a goal at 0%.
    ('a1111111-0000-4000-8000-000000000004',
     '11111111-1111-4111-8111-111111111111',
     'Car Down Payment', 8000.00, '2027-12-31', 'CANCELLED',
     'Decided to keep the current car', NULL, '2026-07-12 16:20:00-04'),

    -- Second user, same goal name as Alex's.
    -- This MUST be allowed: the uniqueness rule is per user, not global.
    ('a2222222-0000-4000-8000-000000000001',
     '22222222-2222-4222-8222-222222222222',
     'Emergency Fund', 2000.00, '2027-03-31', 'ACTIVE',
     NULL, NULL, '2026-08-15 14:45:00-04');


-- =====================================================================
-- BUDGETS
-- ---------------------------------------------------------------------
-- September budgets drive the alert scenarios. August budgets exist so
-- there is a completed past period to compare against.
--
-- July deliberately has no budgets, which confirms that expenses do not
-- require a matching budget to be recorded.
-- =====================================================================

-- --- Alex, September 2026 (the current period) ---
INSERT INTO budgets
    (user_id, category, amount, period_start, period_end, alert_threshold_percent, note)
VALUES
    -- Ends up at 50%: comfortably under, no alert.
    ('11111111-1111-4111-8111-111111111111',
     'Groceries', 600.00, '2026-09-01', '2026-09-30', 80, NULL),

    -- Ends up at 85%: past the 80% threshold, so an "approaching limit"
    -- warning is due.
    ('11111111-1111-4111-8111-111111111111',
     'Dining', 200.00, '2026-09-01', '2026-09-30', 80,
     'Trying to cut back'),

    -- Ends up at 110%: over the limit, so an "exceeded limit" alert is due.
    ('11111111-1111-4111-8111-111111111111',
     'Transport', 150.00, '2026-09-01', '2026-09-30', 75, NULL),

    -- Ends up at 0%: no matching expenses at all. Confirms an unused budget
    -- still appears on the dashboard rather than vanishing.
    ('11111111-1111-4111-8111-111111111111',
     'Entertainment', 100.00, '2026-09-01', '2026-09-30', 80, NULL);

-- --- Alex, August 2026 (a completed period) ---
INSERT INTO budgets
    (user_id, category, amount, period_start, period_end, alert_threshold_percent, note)
VALUES
    -- 61% in August versus 50% in September.
    ('11111111-1111-4111-8111-111111111111',
     'Groceries', 600.00, '2026-08-01', '2026-08-31', 80, NULL),

    -- 118.5% in August. Overspent, and the source of the Dining spike.
    ('11111111-1111-4111-8111-111111111111',
     'Dining', 200.00, '2026-08-01', '2026-08-31', 80, NULL);

-- --- Priya, September 2026 ---
-- Same category and period as Alex's, which must not conflict: the
-- uniqueness rule includes user_id.
INSERT INTO budgets
    (user_id, category, amount, period_start, period_end, alert_threshold_percent, note)
VALUES
    ('22222222-2222-4222-8222-222222222222',
     'Groceries', 400.00, '2026-09-01', '2026-09-30', 90, NULL);


-- =====================================================================
-- TRANSACTIONS - July 2026
-- ---------------------------------------------------------------------
-- The earliest month, with no budgets. Provides a baseline for trend
-- comparison: Dining is low here, which makes August's jump a real spike.
-- =====================================================================

INSERT INTO transactions
    (user_id, type, amount, category, occurred_on, note, payment_method, savings_goal_id)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'INCOME',  3200.00, 'Salary',        '2026-07-01', 'Monthly pay',    'Direct Deposit', NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE', 1400.00, 'Rent',          '2026-07-01', NULL,             'Bank Transfer',  NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  128.00, 'Utilities',     '2026-07-05', 'Hydro',          'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   60.00, 'Transport',     '2026-07-02', 'Transit pass',   'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   88.00, 'Groceries',     '2026-07-06', NULL,             'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   94.50, 'Groceries',     '2026-07-13', NULL,             'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   79.25, 'Groceries',     '2026-07-21', NULL,             'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   85.75, 'Groceries',     '2026-07-28', NULL,             'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   40.00, 'Dining',        '2026-07-09', 'Lunch with team','Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   58.00, 'Dining',        '2026-07-23', NULL,             'Credit Card',    NULL),

    -- Savings contributions. Categorised as 'Savings' so they never match a
    -- spending budget, and linked to a goal so they count toward progress.
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  400.00, 'Savings',       '2026-07-05', 'Emergency fund', 'Bank Transfer',  'a1111111-0000-4000-8000-000000000001'),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  600.00, 'Savings',       '2026-07-20', 'Laptop fund',    'Bank Transfer',  'a1111111-0000-4000-8000-000000000002');


-- =====================================================================
-- TRANSACTIONS - August 2026
-- ---------------------------------------------------------------------
-- Dining jumps from $98 in July to $237 here. That is both more than 50%
-- above the previous level and more than $50 in absolute terms, which is
-- exactly what the requirements define as a spending "spike".
-- =====================================================================

INSERT INTO transactions
    (user_id, type, amount, category, occurred_on, note, payment_method, savings_goal_id)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'INCOME',  3200.00, 'Salary',     '2026-08-01', 'Monthly pay',       'Direct Deposit', NULL),
    ('11111111-1111-4111-8111-111111111111', 'INCOME',   600.00, 'Freelance',  '2026-08-22', 'Website project',   'e-Transfer',     NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE', 1400.00, 'Rent',       '2026-08-01', NULL,                'Bank Transfer',  NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  135.50, 'Utilities',  '2026-08-06', 'Hydro',             'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   60.00, 'Transport',  '2026-08-02', 'Transit pass',      'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   42.00, 'Transport',  '2026-08-16', 'Taxi',              'Credit Card',    NULL),

    -- Groceries: 95.60 + 88.20 + 102.40 + 79.80 = 366.00 of a 600 budget (61%)
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   95.60, 'Groceries',  '2026-08-04', NULL,                'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   88.20, 'Groceries',  '2026-08-11', NULL,                'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  102.40, 'Groceries',  '2026-08-18', 'Stocking up',       'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   79.80, 'Groceries',  '2026-08-25', NULL,                'Debit',          NULL),

    -- Dining: 62.00 + 48.25 + 71.50 + 55.25 = 237.00 of a 200 budget (118.5%)
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   62.00, 'Dining',     '2026-08-07', 'Birthday dinner',   'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   48.25, 'Dining',     '2026-08-14', NULL,                'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   71.50, 'Dining',     '2026-08-21', 'Restaurant',        'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   55.25, 'Dining',     '2026-08-28', NULL,                'Credit Card',    NULL),

    -- Savings. The laptop goal reaches its 1200 target with this payment.
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  300.00, 'Savings',    '2026-08-05', 'Emergency fund',    'Bank Transfer',  'a1111111-0000-4000-8000-000000000001'),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  600.00, 'Savings',    '2026-08-20', 'Laptop fund - done','Bank Transfer',  'a1111111-0000-4000-8000-000000000002'),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  400.00, 'Savings',    '2026-08-10', 'Vacation fund',     'Bank Transfer',  'a1111111-0000-4000-8000-000000000003');


-- =====================================================================
-- TRANSACTIONS - September 2026 (the current period)
-- ---------------------------------------------------------------------
-- These are the amounts that produce the budget alert scenarios.
-- =====================================================================

INSERT INTO transactions
    (user_id, type, amount, category, occurred_on, note, payment_method, savings_goal_id)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'INCOME',  3200.00, 'Salary',     '2026-09-01', 'Monthly pay',      'Direct Deposit', NULL),
    ('11111111-1111-4111-8111-111111111111', 'INCOME',   450.00, 'Freelance',  '2026-09-15', 'Logo design',      'e-Transfer',     NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE', 1400.00, 'Rent',       '2026-09-01', NULL,               'Bank Transfer',  NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  120.00, 'Utilities',  '2026-09-06', 'Hydro',            'Credit Card',    NULL),

    -- Groceries: 82.45 + 76.30 + 91.20 + 50.05 = 300.00 of 600 --> 50.0%
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   82.45, 'Groceries',  '2026-09-03', NULL,               'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   76.30, 'Groceries',  '2026-09-10', NULL,               'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   91.20, 'Groceries',  '2026-09-17', NULL,               'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   50.05, 'Groceries',  '2026-09-20', NULL,               'Debit',          NULL),

    -- Dining: 45.00 + 38.50 + 52.75 + 33.75 = 170.00 of 200 --> 85.0%
    -- Past the 80% threshold, so an "approaching limit" warning is due.
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   45.00, 'Dining',     '2026-09-05', NULL,               'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   38.50, 'Dining',     '2026-09-12', 'Takeout',          'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   52.75, 'Dining',     '2026-09-15', 'Dinner out',       'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   33.75, 'Dining',     '2026-09-19', NULL,               'Debit',          NULL),

    -- Transport: 60.00 + 45.00 + 35.00 + 25.00 = 165.00 of 150 --> 110.0%
    -- Over the limit, so an "exceeded limit" alert is due.
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   60.00, 'Transport',  '2026-09-02', 'Transit pass',     'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   45.00, 'Transport',  '2026-09-08', 'Rideshare',        'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   35.00, 'Transport',  '2026-09-14', 'Rideshare',        'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   25.00, 'Transport',  '2026-09-18', 'Parking',          'Debit',          NULL),

    -- No Entertainment expenses this month, on purpose: that budget stays
    -- at 0% and must still appear on the dashboard.

    -- Savings: brings Emergency Fund to 1500 of 5000 --> 30.0%
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  500.00, 'Savings',    '2026-09-02', 'Emergency fund',   'Bank Transfer',  'a1111111-0000-4000-8000-000000000001'),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  300.00, 'Savings',    '2026-09-16', 'Emergency fund',   'Bank Transfer',  'a1111111-0000-4000-8000-000000000001');


-- =====================================================================
-- TRANSACTIONS - Priya (second user)
-- ---------------------------------------------------------------------
-- A small set of rows, present so that every query can be checked for
-- correct filtering by user. Any query that returns these rows when asked
-- for Alex's data has an ownership bug.
-- =====================================================================

INSERT INTO transactions
    (user_id, type, amount, category, occurred_on, note, payment_method, savings_goal_id)
VALUES
    ('22222222-2222-4222-8222-222222222222', 'INCOME',  2800.00, 'Salary',     '2026-09-01', 'Monthly pay', 'Direct Deposit', NULL),
    ('22222222-2222-4222-8222-222222222222', 'EXPENSE',  120.00, 'Groceries',  '2026-09-04', NULL,          'Debit',          NULL),
    ('22222222-2222-4222-8222-222222222222', 'EXPENSE',   60.00, 'Dining',     '2026-09-11', NULL,          'Credit Card',    NULL);


-- =====================================================================
-- VERIFICATION
-- ---------------------------------------------------------------------
-- Run these after loading to confirm the data produced the intended
-- scenarios. Expected results are noted above each query.
-- =====================================================================

-- Row counts. Expected: 2 users, 5 goals, 7 budgets, 50 transactions.
SELECT 'users' AS table_name, COUNT(*) FROM users
UNION ALL SELECT 'savings_goals', COUNT(*) FROM savings_goals
UNION ALL SELECT 'budgets',       COUNT(*) FROM budgets
UNION ALL SELECT 'transactions',  COUNT(*) FROM transactions;

-- Budget alert scenarios for September.
-- Expected: Groceries 50.0, Dining 85.0, Transport 110.0, Entertainment 0.0
SELECT category, budget_amount, spent_amount, spent_percent, alert_threshold_percent,
       CASE
           WHEN spent_percent >= 100 THEN 'EXCEEDED LIMIT'
           WHEN spent_percent >= alert_threshold_percent THEN 'APPROACHING LIMIT'
           ELSE 'OK'
       END AS alert_state
FROM budget_progress
WHERE user_id     = '11111111-1111-4111-8111-111111111111'
  AND period_start = '2026-09-01'
ORDER BY spent_percent DESC;

-- Savings goal progress.
-- Expected: New Laptop 100.0 ACHIEVED, Emergency Fund 30.0 ACTIVE,
--           Vacation 13.3 PAUSED, Car Down Payment 0.0 CANCELLED
SELECT name, status, target_amount, saved_amount, progress_percent
FROM savings_goal_progress
WHERE user_id = '11111111-1111-4111-8111-111111111111'
ORDER BY progress_percent DESC;

-- Monthly Dining totals, to confirm the August spike.
-- Expected: July 98.00, August 237.00, September 170.00
SELECT to_char(occurred_on, 'YYYY-MM') AS month, SUM(amount) AS dining_total
FROM transactions
WHERE user_id = '11111111-1111-4111-8111-111111111111'
  AND category = 'Dining'
  AND type = 'EXPENSE'
GROUP BY 1
ORDER BY 1;

-- Income versus expenses per month.
SELECT to_char(occurred_on, 'YYYY-MM') AS month,
       SUM(CASE WHEN type = 'INCOME'  THEN amount ELSE 0 END) AS income,
       SUM(CASE WHEN type = 'EXPENSE' THEN amount ELSE 0 END) AS expenses
FROM transactions
WHERE user_id = '11111111-1111-4111-8111-111111111111'
GROUP BY 1
ORDER BY 1;

-- Data isolation check. Expected: Alex 47, Priya 3.
SELECT u.display_name, COUNT(t.id) AS transaction_count
FROM users u
LEFT JOIN transactions t ON t.user_id = u.id
GROUP BY u.display_name
ORDER BY u.display_name;
