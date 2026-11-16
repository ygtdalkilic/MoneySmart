-- MoneySmart - Sample data for development and testing
--
-- Run schema.sql first, then this file.
--
-- The numbers here are chosen deliberately, not randomly. They produce the
-- specific situations the application has to handle correctly:
--
--   * a budget well under its limit          (Groceries, this month: 50%)
--   * a budget past its warning threshold    (Dining, this month: 85%)
--   * a budget over its limit                (Transport, this month: 110%)
--   * a budget with no spending at all       (Entertainment, this month: 0%)
--   * expenses in categories with no budget  (Rent, Utilities)
--   * a savings goal in each of the four possible states
--   * a goal at exactly 100%                 (New Laptop)
--   * three months of history, with a spike in Dining last month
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

DELETE FROM bills;
DELETE FROM transactions;
DELETE FROM savings_goals;
DELETE FROM budgets;
DELETE FROM users;


-- =====================================================================
-- DATES
-- ---------------------------------------------------------------------
-- The dates below are worked out from the day this file is loaded, not
-- written down as fixed days. Fixed dates were the original design, and
-- they quietly broke the application a month later: every screen that
-- matters asks about *this* month, so once the calendar moved past the
-- newest seeded month, the dashboard was empty, the budget warnings list
-- had nothing in it, and the spending summary had no current month to
-- report. The data looked fine in the table and wrong on every screen.
--
--   seed_month_start(n)  the 1st of the month n months before this one
--   seed_month_end(n)    the last day of that month
--   seed_day(n, d)       day d of that month
--
-- A negative n means a month in the future, which the goal target dates
-- need.
--
-- seed_day never returns a date later than today. Expenses dated in the
-- future are refused by the API, and a demo that showed them would be
-- claiming the user had already spent money they have not. Loading this
-- file early in a month therefore stacks that month's rows onto the days
-- so far; the amounts are unchanged, so every budget percentage and every
-- total below still comes out exactly as described.
-- =====================================================================

CREATE OR REPLACE FUNCTION seed_month_start(months_back int)
RETURNS date LANGUAGE sql IMMUTABLE AS $$
    SELECT (date_trunc('month', CURRENT_DATE)
            - (months_back || ' months')::interval)::date;
$$;

CREATE OR REPLACE FUNCTION seed_month_end(months_back int)
RETURNS date LANGUAGE sql IMMUTABLE AS $$
    SELECT (seed_month_start(months_back) + interval '1 month - 1 day')::date;
$$;

CREATE OR REPLACE FUNCTION seed_day(months_back int, day_of_month int)
RETURNS date LANGUAGE sql IMMUTABLE AS $$
    SELECT LEAST(
        seed_month_start(months_back) + (day_of_month - 1),
        CURRENT_DATE
    );
$$;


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
     seed_day(2, 1)),

    ('22222222-2222-4222-8222-222222222222',
     'priya.demo@example.com',
     '$2b$12$.4eE9MQZerS7eYKmifvE8eyr9/yN9Vj14216LsyWCL4LNf1TLkemC',
     'Priya Demo',
     seed_day(1, 15));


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
     'Emergency Fund', 5000.00, seed_month_start(-9), 'ACTIVE',
     'Three months of expenses', NULL, seed_day(2, 1)),

    -- ACHIEVED, at exactly 100%. Tests that progress caps correctly.
    ('a1111111-0000-4000-8000-000000000002',
     '11111111-1111-4111-8111-111111111111',
     'New Laptop', 1200.00, seed_month_start(0), 'ACHIEVED',
     'Replaced the old one', seed_day(1, 20), seed_day(2, 1)),

    -- PAUSED, with some money already contributed.
    ('a1111111-0000-4000-8000-000000000003',
     '11111111-1111-4111-8111-111111111111',
     'Vacation', 3000.00, seed_month_start(-8), 'PAUSED',
     'On hold until the car is sorted', NULL, seed_day(2, 10)),

    -- CANCELLED, with no contributions. Tests a goal at 0%.
    ('a1111111-0000-4000-8000-000000000004',
     '11111111-1111-4111-8111-111111111111',
     'Car Down Payment', 8000.00, seed_month_start(-15), 'CANCELLED',
     'Decided to keep the current car', NULL, seed_day(2, 12)),

    -- Second user, same goal name as Alex's.
    -- This MUST be allowed: the uniqueness rule is per user, not global.
    ('a2222222-0000-4000-8000-000000000001',
     '22222222-2222-4222-8222-222222222222',
     'Emergency Fund', 2000.00, seed_month_start(-6), 'ACTIVE',
     NULL, NULL, seed_day(1, 15));


-- =====================================================================
-- BUDGETS
-- ---------------------------------------------------------------------
-- This month's budgets drive the alert scenarios. Last month's exist so
-- there is a completed past period to compare against.
--
-- Two months ago deliberately has no budgets, which confirms that expenses do not
-- require a matching budget to be recorded.
-- =====================================================================

-- --- Alex, this month (the current period) ---
INSERT INTO budgets
    (user_id, category, amount, period_start, period_end, alert_threshold_percent, note)
VALUES
    -- Ends up at 50%: comfortably under, no alert.
    ('11111111-1111-4111-8111-111111111111',
     'Groceries', 600.00, seed_month_start(0), seed_month_end(0), 80, NULL),

    -- Ends up at 85%: past the 80% threshold, so an "approaching limit"
    -- warning is due.
    ('11111111-1111-4111-8111-111111111111',
     'Dining', 200.00, seed_month_start(0), seed_month_end(0), 80,
     'Trying to cut back'),

    -- Ends up at 110%: over the limit, so an "exceeded limit" alert is due.
    ('11111111-1111-4111-8111-111111111111',
     'Transport', 150.00, seed_month_start(0), seed_month_end(0), 75, NULL),

    -- Ends up at 0%: no matching expenses at all. Confirms an unused budget
    -- still appears on the dashboard rather than vanishing.
    ('11111111-1111-4111-8111-111111111111',
     'Entertainment', 100.00, seed_month_start(0), seed_month_end(0), 80, NULL);

-- --- Alex, last month (a completed period) ---
INSERT INTO budgets
    (user_id, category, amount, period_start, period_end, alert_threshold_percent, note)
VALUES
    -- 61% last month versus 50% this month.
    ('11111111-1111-4111-8111-111111111111',
     'Groceries', 600.00, seed_month_start(1), seed_month_end(1), 80, NULL),

    -- 118.5% last month. Overspent, and the source of the Dining spike.
    ('11111111-1111-4111-8111-111111111111',
     'Dining', 200.00, seed_month_start(1), seed_month_end(1), 80, NULL);

-- --- Priya, this month ---
-- Same category and period as Alex's, which must not conflict: the
-- uniqueness rule includes user_id.
INSERT INTO budgets
    (user_id, category, amount, period_start, period_end, alert_threshold_percent, note)
VALUES
    ('22222222-2222-4222-8222-222222222222',
     'Groceries', 400.00, seed_month_start(0), seed_month_end(0), 90, NULL);


-- =====================================================================
-- TRANSACTIONS - two months ago
-- ---------------------------------------------------------------------
-- The earliest month, with no budgets. Provides a baseline for trend
-- comparison: Dining is low here, which makes last month's jump a real spike.
-- =====================================================================

INSERT INTO transactions
    (user_id, type, amount, category, occurred_on, note, payment_method, savings_goal_id)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'INCOME',  3200.00, 'Salary',        seed_day(2, 1), 'Monthly pay',    'Direct Deposit', NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE', 1400.00, 'Rent',          seed_day(2, 1), NULL,             'Bank Transfer',  NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  128.00, 'Utilities',     seed_day(2, 5), 'Hydro',          'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   60.00, 'Transport',     seed_day(2, 2), 'Transit pass',   'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   88.00, 'Groceries',     seed_day(2, 6), NULL,             'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   94.50, 'Groceries',     seed_day(2, 13), NULL,             'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   79.25, 'Groceries',     seed_day(2, 21), NULL,             'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   85.75, 'Groceries',     seed_day(2, 28), NULL,             'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   40.00, 'Dining',        seed_day(2, 9), 'Lunch with team','Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   58.00, 'Dining',        seed_day(2, 23), NULL,             'Credit Card',    NULL),

    -- Savings contributions. Categorised as 'Savings' so they never match a
    -- spending budget, and linked to a goal so they count toward progress.
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  400.00, 'Savings',       seed_day(2, 5), 'Emergency fund', 'Bank Transfer',  'a1111111-0000-4000-8000-000000000001'),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  600.00, 'Savings',       seed_day(2, 20), 'Laptop fund',    'Bank Transfer',  'a1111111-0000-4000-8000-000000000002');


-- =====================================================================
-- TRANSACTIONS - last month
-- ---------------------------------------------------------------------
-- Dining jumps from $98 two months ago to $237 here. That is both more than 50%
-- above the previous level and more than $50 in absolute terms, which is
-- exactly what the requirements define as a spending "spike".
-- =====================================================================

INSERT INTO transactions
    (user_id, type, amount, category, occurred_on, note, payment_method, savings_goal_id)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'INCOME',  3200.00, 'Salary',     seed_day(1, 1), 'Monthly pay',       'Direct Deposit', NULL),
    ('11111111-1111-4111-8111-111111111111', 'INCOME',   600.00, 'Freelance',  seed_day(1, 22), 'Website project',   'e-Transfer',     NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE', 1400.00, 'Rent',       seed_day(1, 1), NULL,                'Bank Transfer',  NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  135.50, 'Utilities',  seed_day(1, 6), 'Hydro',             'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   60.00, 'Transport',  seed_day(1, 2), 'Transit pass',      'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   42.00, 'Transport',  seed_day(1, 16), 'Taxi',              'Credit Card',    NULL),

    -- Groceries: 95.60 + 88.20 + 102.40 + 79.80 = 366.00 of a 600 budget (61%)
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   95.60, 'Groceries',  seed_day(1, 4), NULL,                'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   88.20, 'Groceries',  seed_day(1, 11), NULL,                'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  102.40, 'Groceries',  seed_day(1, 18), 'Stocking up',       'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   79.80, 'Groceries',  seed_day(1, 25), NULL,                'Debit',          NULL),

    -- Dining: 62.00 + 48.25 + 71.50 + 55.25 = 237.00 of a 200 budget (118.5%)
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   62.00, 'Dining',     seed_day(1, 7), 'Birthday dinner',   'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   48.25, 'Dining',     seed_day(1, 14), NULL,                'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   71.50, 'Dining',     seed_day(1, 21), 'Restaurant',        'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   55.25, 'Dining',     seed_day(1, 28), NULL,                'Credit Card',    NULL),

    -- Savings. The laptop goal reaches its 1200 target with this payment.
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  300.00, 'Savings',    seed_day(1, 5), 'Emergency fund',    'Bank Transfer',  'a1111111-0000-4000-8000-000000000001'),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  600.00, 'Savings',    seed_day(1, 20), 'Laptop fund - done','Bank Transfer',  'a1111111-0000-4000-8000-000000000002'),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  400.00, 'Savings',    seed_day(1, 10), 'Vacation fund',     'Bank Transfer',  'a1111111-0000-4000-8000-000000000003');


-- =====================================================================
-- TRANSACTIONS - this month (the current period)
-- ---------------------------------------------------------------------
-- These are the amounts that produce the budget alert scenarios.
-- =====================================================================

INSERT INTO transactions
    (user_id, type, amount, category, occurred_on, note, payment_method, savings_goal_id)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'INCOME',  3200.00, 'Salary',     seed_day(0, 1), 'Monthly pay',      'Direct Deposit', NULL),
    ('11111111-1111-4111-8111-111111111111', 'INCOME',   450.00, 'Freelance',  seed_day(0, 15), 'Logo design',      'e-Transfer',     NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE', 1400.00, 'Rent',       seed_day(0, 1), NULL,               'Bank Transfer',  NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  120.00, 'Utilities',  seed_day(0, 6), 'Hydro',            'Credit Card',    NULL),

    -- Groceries: 82.45 + 76.30 + 91.20 + 50.05 = 300.00 of 600 --> 50.0%
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   82.45, 'Groceries',  seed_day(0, 3), NULL,               'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   76.30, 'Groceries',  seed_day(0, 10), NULL,               'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   91.20, 'Groceries',  seed_day(0, 17), NULL,               'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   50.05, 'Groceries',  seed_day(0, 20), NULL,               'Debit',          NULL),

    -- Dining: 45.00 + 38.50 + 52.75 + 33.75 = 170.00 of 200 --> 85.0%
    -- Past the 80% threshold, so an "approaching limit" warning is due.
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   45.00, 'Dining',     seed_day(0, 5), NULL,               'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   38.50, 'Dining',     seed_day(0, 12), 'Takeout',          'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   52.75, 'Dining',     seed_day(0, 15), 'Dinner out',       'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   33.75, 'Dining',     seed_day(0, 19), NULL,               'Debit',          NULL),

    -- Transport: 60.00 + 45.00 + 35.00 + 25.00 = 165.00 of 150 --> 110.0%
    -- Over the limit, so an "exceeded limit" alert is due.
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   60.00, 'Transport',  seed_day(0, 2), 'Transit pass',     'Debit',          NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   45.00, 'Transport',  seed_day(0, 8), 'Rideshare',        'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   35.00, 'Transport',  seed_day(0, 14), 'Rideshare',        'Credit Card',    NULL),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',   25.00, 'Transport',  seed_day(0, 18), 'Parking',          'Debit',          NULL),

    -- No Entertainment expenses this month, on purpose: that budget stays
    -- at 0% and must still appear on the dashboard.

    -- Savings: brings Emergency Fund to 1500 of 5000 --> 30.0%
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  500.00, 'Savings',    seed_day(0, 2), 'Emergency fund',   'Bank Transfer',  'a1111111-0000-4000-8000-000000000001'),
    ('11111111-1111-4111-8111-111111111111', 'EXPENSE',  300.00, 'Savings',    seed_day(0, 16), 'Emergency fund',   'Bank Transfer',  'a1111111-0000-4000-8000-000000000001');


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
    ('22222222-2222-4222-8222-222222222222', 'INCOME',  2800.00, 'Salary',     seed_day(0, 1), 'Monthly pay', 'Direct Deposit', NULL),
    ('22222222-2222-4222-8222-222222222222', 'EXPENSE',  120.00, 'Groceries',  seed_day(0, 4), NULL,          'Debit',          NULL),
    ('22222222-2222-4222-8222-222222222222', 'EXPENSE',   60.00, 'Dining',     seed_day(0, 11), NULL,          'Credit Card',    NULL);


-- =====================================================================
-- BILLS (MS-097)
-- ---------------------------------------------------------------------
-- Due dates are counted from today, so the Bills page always has one of
-- each situation to show:
--   Netflix  due 2 days ago            -> OVERDUE
--   Gym      due in 3 days, warns 3    -> DUE_SOON
--   Phone    due in 12 days            -> UPCOMING
--   Rent     the 1st of next month     -> UPCOMING (DUE_SOON in the last
--                                         days of a month), paid by autopay
-- =====================================================================

INSERT INTO bills
    (user_id, name, type, amount, category, frequency, next_due_on,
     remind_days_before, autopay, note)
VALUES
    ('11111111-1111-4111-8111-111111111111', 'Rent',        'EXPENSE', 1400.00, 'Rent',          'MONTHLY', seed_month_start(-1), 3, TRUE,  'Paid automatically from chequing'),
    ('11111111-1111-4111-8111-111111111111', 'Phone plan',  'EXPENSE',   55.00, 'Utilities',     'MONTHLY', CURRENT_DATE + 12,    3, FALSE, NULL),
    ('11111111-1111-4111-8111-111111111111', 'Netflix',     'EXPENSE',   16.99, 'Entertainment', 'MONTHLY', CURRENT_DATE - 2,     3, FALSE, NULL),
    ('11111111-1111-4111-8111-111111111111', 'Gym',         'EXPENSE',   45.00, 'Health',        'MONTHLY', CURRENT_DATE + 3,     3, FALSE, NULL);


-- =====================================================================
-- VERIFICATION
-- ---------------------------------------------------------------------
-- Run these after loading to confirm the data produced the intended
-- scenarios. Expected results are noted above each query.
-- =====================================================================

-- Row counts. Expected: 2 users, 5 goals, 7 budgets, 50 transactions, 4 bills.
SELECT 'users' AS table_name, COUNT(*) FROM users
UNION ALL SELECT 'savings_goals', COUNT(*) FROM savings_goals
UNION ALL SELECT 'budgets',       COUNT(*) FROM budgets
UNION ALL SELECT 'transactions',  COUNT(*) FROM transactions
UNION ALL SELECT 'bills',         COUNT(*) FROM bills;

-- Budget alert scenarios for the current period.
-- Expected: Groceries 50.0, Dining 85.0, Transport 110.0, Entertainment 0.0
SELECT category, budget_amount, spent_amount, spent_percent, alert_threshold_percent,
       CASE
           WHEN spent_percent >= 100 THEN 'EXCEEDED LIMIT'
           WHEN spent_percent >= alert_threshold_percent THEN 'APPROACHING LIMIT'
           ELSE 'OK'
       END AS alert_state
FROM budget_progress
WHERE user_id     = '11111111-1111-4111-8111-111111111111'
  AND period_start = seed_day(0, 1)
ORDER BY spent_percent DESC;

-- Savings goal progress.
-- Expected: New Laptop 100.0 ACHIEVED, Emergency Fund 30.0 ACTIVE,
--           Vacation 13.3 PAUSED, Car Down Payment 0.0 CANCELLED
SELECT name, status, target_amount, saved_amount, progress_percent
FROM savings_goal_progress
WHERE user_id = '11111111-1111-4111-8111-111111111111'
ORDER BY progress_percent DESC;

-- Monthly Dining totals, to confirm last month's spike.
-- Expected: 98.00 two months ago, 237.00 last month, 170.00 this month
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


-- =====================================================================
-- CLEAN-UP (optional)
-- ---------------------------------------------------------------------
-- The three seed_* helpers above are left in place because the
-- verification queries use them. They are only used for loading sample
-- data; drop them once you are done checking:
--
--   DROP FUNCTION IF EXISTS seed_day(int, int);
--   DROP FUNCTION IF EXISTS seed_month_end(int);
--   DROP FUNCTION IF EXISTS seed_month_start(int);
-- =====================================================================
