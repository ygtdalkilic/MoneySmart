-- MoneySmart - Database Schema (Phase 1: core tables)
-- Target: PostgreSQL 13 or later (Neon runs a supported version)
--
-- FOR A LOCAL COPY ONLY. This file starts by dropping every table, so it is
-- never run on the live (Neon) database. The live database changes only
-- through the numbered files in docs/database/changes/ (see README.md there).
-- When you add one, make the same change in this file too, and add its
-- number to the CHANGE LOG section at the end.
--
-- Scope: the four tables the core application needs in order to work.
--   users, transactions, budgets, savings_goals
-- plus bills (recurring payments), added later by change 003.
--
-- Deliberately NOT included yet, with reasons in schema-proposal.md:
--   notifications, currency, language, password reset tokens, MFA
--
-- Conventions used throughout:
--   * snake_case names, plural table names
--   * money is NUMERIC(12,2), never a floating-point type
--   * timestamps are TIMESTAMPTZ (timezone-aware)
--   * fixed value sets use a CHECK constraint on a TEXT column
--
-- Run order matters: transactions references savings_goals, so that
-- table must exist first.


-- =====================================================================
-- RESET
-- ---------------------------------------------------------------------
-- WARNING: this deletes all data in these tables.
-- Safe during development. Never run against a database holding real data.
-- CASCADE also drops anything depending on these tables (foreign keys).
-- =====================================================================

DROP TABLE IF EXISTS bills          CASCADE;
DROP TABLE IF EXISTS transactions   CASCADE;
DROP TABLE IF EXISTS savings_goals  CASCADE;
DROP TABLE IF EXISTS budgets        CASCADE;
DROP TABLE IF EXISTS users          CASCADE;
DROP TABLE IF EXISTS schema_changes CASCADE;
DROP FUNCTION IF EXISTS set_updated_at() CASCADE;


-- =====================================================================
-- SHARED HELPER: keep updated_at accurate
-- ---------------------------------------------------------------------
-- Every table below has an updated_at column. Without help, that column
-- would only ever hold the value set when the row was created, because a
-- DEFAULT only applies on INSERT.
--
-- This function sets updated_at to the current time, and each table has a
-- trigger that runs it automatically before any UPDATE. The database keeps
-- the column correct on its own, so application code cannot forget to.
-- One function is shared by all four tables rather than repeating it.
-- =====================================================================

CREATE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- =====================================================================
-- users
-- ---------------------------------------------------------------------
-- One row per person with an account. Owns every other record.
-- =====================================================================

CREATE TABLE users (
    id              UUID         PRIMARY KEY DEFAULT gen_random_uuid(),

    -- Email is the login identity, so it must be unique.
    -- CITEXT would give case-insensitive matching, but it needs an
    -- extension; instead the application lowercases email before saving.
    email           TEXT         NOT NULL UNIQUE,

    -- Only ever the output of a hashing function, never a real password.
    password_hash   TEXT         NOT NULL,

    -- Optional friendly name shown in the interface. Sign-up asks only for
    -- email and password, so this can be filled in later.
    display_name    TEXT,

    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),

    -- Rejects obviously invalid input at the database level. Deliberately a
    -- loose check: full email validation belongs in the application, and
    -- strict patterns reject valid unusual addresses.
    CONSTRAINT users_email_has_at_sign CHECK (position('@' IN email) > 1)
);

CREATE TRIGGER users_set_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();


-- =====================================================================
-- budgets
-- ---------------------------------------------------------------------
-- A spending limit for one category over one period.
--
-- A budget holds no money. It is a rule that expenses get measured
-- against: any expense in the same category, dated inside the period,
-- counts toward it automatically. There is no link column on
-- transactions, so the user never has to attach an expense to a budget
-- by hand.
-- =====================================================================

CREATE TABLE budgets (
    id                      UUID          PRIMARY KEY DEFAULT gen_random_uuid(),

    -- ON DELETE CASCADE: deleting an account removes its budgets too.
    -- Without it, the database would refuse to delete a user who has any,
    -- and a "delete my data" request could not be honoured.
    user_id                 UUID          NOT NULL
                                          REFERENCES users(id) ON DELETE CASCADE,

    -- Matched against transactions.category. Free text for now; a fixed
    -- category list is an open question for the team.
    category                TEXT          NOT NULL,

    amount                  NUMERIC(12,2) NOT NULL,

    -- An explicit start and end date, rather than the single start date in
    -- the requirements document. An end date is required to answer "which
    -- budget applies to this expense" and to prevent duplicate budgets for
    -- the same month.
    period_start            DATE          NOT NULL,
    period_end              DATE          NOT NULL,

    -- Percentage of the limit that triggers the first warning.
    -- Stored as a whole number: 80 means 80%.
    alert_threshold_percent SMALLINT      NOT NULL DEFAULT 80,

    note                    TEXT,

    created_at              TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT budgets_amount_positive
        CHECK (amount > 0),
    CONSTRAINT budgets_threshold_in_range
        CHECK (alert_threshold_percent BETWEEN 1 AND 100),
    CONSTRAINT budgets_period_valid
        CHECK (period_end >= period_start),

    -- A budget covers one whole calendar month, never a free range of dates
    -- (change 002). Free ranges let two budgets for the same category
    -- overlap, because the uniqueness rule below only looks at period_start:
    -- both then counted as current, their limits were added together on
    -- screen, and one expense was measured against each of them.
    CONSTRAINT budgets_period_is_whole_month
        CHECK (
            EXTRACT(DAY FROM period_start) = 1
            AND period_end = (period_start + INTERVAL '1 month - 1 day')::date
        ),

    -- One budget per category per month per user: period_start is always the
    -- first of a month (see the rule above), so this is exactly that. Kept in
    -- the database rather than trusting application code to check first.
    CONSTRAINT budgets_no_duplicate_category_per_period
        UNIQUE (user_id, category, period_start)
);

CREATE TRIGGER budgets_set_updated_at
    BEFORE UPDATE ON budgets
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Supports "show me this user's budgets", the query the dashboard runs.
CREATE INDEX budgets_user_period_idx
    ON budgets (user_id, period_start DESC);


-- =====================================================================
-- savings_goals
-- ---------------------------------------------------------------------
-- A target amount plus a deadline.
--
-- Progress is NOT stored. It is calculated by summing the transactions
-- linked to the goal. Storing a percentage as well would create two
-- sources of truth that can disagree, and the stored one would go stale
-- whenever a contribution was edited or deleted.
-- =====================================================================

CREATE TABLE savings_goals (
    id             UUID          PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id        UUID          NOT NULL
                                 REFERENCES users(id) ON DELETE CASCADE,

    -- Called "purpose" in the requirements document. Renamed to "name"
    -- because it is displayed as a label, e.g. "Emergency Fund".
    name           TEXT          NOT NULL,

    target_amount  NUMERIC(12,2) NOT NULL,
    target_date    DATE          NOT NULL,

    -- Fixed value set enforced with a CHECK constraint on a TEXT column.
    -- A custom enum type would also work, but adding a value to one later
    -- requires a special ALTER TYPE command, whereas this is an ordinary
    -- constraint change.
    status         TEXT          NOT NULL DEFAULT 'ACTIVE',

    note           TEXT,

    -- Set when status becomes 'ACHIEVED'; NULL at every other time.
    achieved_at    TIMESTAMPTZ,

    created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT savings_goals_target_positive
        CHECK (target_amount > 0),
    CONSTRAINT savings_goals_status_valid
        CHECK (status IN ('ACTIVE', 'PAUSED', 'ACHIEVED', 'CANCELLED')),

    -- Keeps status and achieved_at consistent: a goal is marked achieved
    -- if and only if it has an achieved timestamp. This prevents the
    -- contradictory states that are otherwise easy to create by accident.
    CONSTRAINT savings_goals_achieved_at_matches_status
        CHECK (
            (status = 'ACHIEVED' AND achieved_at IS NOT NULL)
            OR
            (status <> 'ACHIEVED' AND achieved_at IS NULL)
        ),

    CONSTRAINT savings_goals_no_duplicate_name
        UNIQUE (user_id, name)
);

CREATE TRIGGER savings_goals_set_updated_at
    BEFORE UPDATE ON savings_goals
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE INDEX savings_goals_user_status_idx
    ON savings_goals (user_id, status);


-- =====================================================================
-- bills (change 003, MS-097)
-- ---------------------------------------------------------------------
-- A recurring payment such as rent, a phone plan or a subscription.
--
-- A bill is a rule, not a list of future transactions. "Mark paid" in the
-- app records one ordinary transaction and moves next_due_on forward one
-- period. Nothing runs on a timer, so nothing can be recorded twice by
-- itself. Whether a bill is overdue or due soon is worked out when it is
-- read (app/bills.py), never stored, so it can never go stale.
-- =====================================================================

CREATE TABLE bills (
    id                 UUID          PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id            UUID          NOT NULL
                                     REFERENCES users(id) ON DELETE CASCADE,

    name               TEXT          NOT NULL,

    -- Usually EXPENSE; INCOME is allowed for something like a salary.
    type               TEXT          NOT NULL DEFAULT 'EXPENSE',

    amount             NUMERIC(12,2) NOT NULL,
    category           TEXT          NOT NULL,
    frequency          TEXT          NOT NULL,
    next_due_on        DATE          NOT NULL,

    -- How many days before next_due_on the bill counts as "due soon".
    remind_days_before SMALLINT      NOT NULL DEFAULT 3,

    -- Only a label for now: the bank pays it, the user still ticks it off.
    autopay            BOOLEAN       NOT NULL DEFAULT FALSE,

    -- FALSE means paused: kept, but never due.
    active             BOOLEAN       NOT NULL DEFAULT TRUE,

    -- Paying the bill links its transaction to this goal. Deleting the goal
    -- keeps the bill; it just stops being linked.
    savings_goal_id    UUID          REFERENCES savings_goals(id) ON DELETE SET NULL,

    note               TEXT,

    created_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT bills_amount_positive
        CHECK (amount > 0),
    CONSTRAINT bills_type_valid
        CHECK (type IN ('INCOME', 'EXPENSE')),
    CONSTRAINT bills_frequency_valid
        CHECK (frequency IN ('WEEKLY', 'MONTHLY', 'YEARLY')),
    CONSTRAINT bills_remind_in_range
        CHECK (remind_days_before BETWEEN 0 AND 30),
    CONSTRAINT bills_no_duplicate_name
        UNIQUE (user_id, name)
);

CREATE TRIGGER bills_set_updated_at
    BEFORE UPDATE ON bills
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE INDEX bills_user_due_idx
    ON bills (user_id, active, next_due_on);


-- =====================================================================
-- transactions
-- ---------------------------------------------------------------------
-- One movement of money. The atomic fact of the application: budget
-- spending and goal progress are both calculated from these rows.
-- =====================================================================

CREATE TABLE transactions (
    id              UUID          PRIMARY KEY DEFAULT gen_random_uuid(),

    user_id         UUID          NOT NULL
                                  REFERENCES users(id) ON DELETE CASCADE,

    type            TEXT          NOT NULL,

    -- Always stored as a positive number. The type column says which
    -- direction the money moved. Storing expenses as negatives instead
    -- would mean every SUM needed to know the sign convention, and a
    -- wrong sign would silently corrupt totals.
    amount          NUMERIC(12,2) NOT NULL,

    category        TEXT          NOT NULL,

    -- The date the money actually moved, which is not necessarily the date
    -- the row was created. Named occurred_on to keep that distinction
    -- clear, since created_at also exists.
    occurred_on     DATE          NOT NULL,

    note            TEXT,
    payment_method  TEXT,

    -- Set when the user deliberately allocates this transaction to a goal.
    -- ON DELETE SET NULL: deleting a goal must not delete the user's
    -- financial records, so the transaction survives and simply becomes
    -- unallocated.
    savings_goal_id UUID          REFERENCES savings_goals(id) ON DELETE SET NULL,

    -- Set when this row was recorded by pressing "Mark paid" on a bill
    -- (change 004). Lets the bill show its last payment and undo it.
    -- Deleting the bill keeps the transaction.
    bill_id         UUID          REFERENCES bills(id) ON DELETE SET NULL,

    -- The due date that payment covered. Undoing the payment puts the bill
    -- back on exactly this date.
    bill_due_on     DATE,

    -- One id shared by every row saved by one file upload (change 004), so
    -- a wrong file can be taken back in one step. NULL for typed rows.
    import_batch    UUID,

    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT transactions_amount_positive
        CHECK (amount > 0),
    CONSTRAINT transactions_type_valid
        CHECK (type IN ('INCOME', 'EXPENSE')),

    -- Money put toward a goal is saving, not spending, so it is always filed
    -- under Savings (change 004). Without this a Dining expense linked to a
    -- goal counted against the Dining budget and as money saved.
    CONSTRAINT transactions_goal_means_savings
        CHECK (savings_goal_id IS NULL OR category = 'Savings')
);

CREATE TRIGGER transactions_set_updated_at
    BEFORE UPDATE ON transactions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- The most important index in the schema. Nearly every screen asks for
-- "this user's transactions, most recent first", and the transaction
-- history page defaults to the last 30 days. Without this, Postgres would
-- scan every row in the table to answer that.
CREATE INDEX transactions_user_date_idx
    ON transactions (user_id, occurred_on DESC);

-- Supports matching expenses to budgets, which is done by category.
CREATE INDEX transactions_user_category_date_idx
    ON transactions (user_id, category, occurred_on);

-- Supports summing contributions for a goal's progress.
-- Partial index: only rows actually linked to a goal are indexed, since
-- most transactions are not, which keeps the index small.
CREATE INDEX transactions_savings_goal_idx
    ON transactions (savings_goal_id)
    WHERE savings_goal_id IS NOT NULL;

-- A bill's payments, newest first (change 004).
CREATE INDEX transactions_bill_idx
    ON transactions (bill_id, occurred_on DESC)
    WHERE bill_id IS NOT NULL;

-- The rows of one file upload, for undoing it (change 004).
CREATE INDEX transactions_import_batch_idx
    ON transactions (import_batch)
    WHERE import_batch IS NOT NULL;


-- =====================================================================
-- HELPER VIEWS
-- ---------------------------------------------------------------------
-- Two calculations the application needs constantly. Defining them once
-- here means every screen gets the same numbers, instead of each part of
-- the code writing its own version of the same SUM.
-- =====================================================================

-- Budget progress: how much has been spent against each budget.
-- Joins expenses to budgets on matching category and a date inside the
-- period. LEFT JOIN so a budget with no spending yet still appears, with
-- a spent total of zero.
CREATE VIEW budget_progress AS
SELECT
    b.id                          AS budget_id,
    b.user_id,
    b.category,
    b.amount                      AS budget_amount,
    b.period_start,
    b.period_end,
    b.alert_threshold_percent,
    COALESCE(SUM(t.amount), 0)    AS spent_amount,
    b.amount - COALESCE(SUM(t.amount), 0) AS remaining_amount,
    ROUND(
        COALESCE(SUM(t.amount), 0) * 100.0 / b.amount,
        1
    )                             AS spent_percent
FROM budgets b
LEFT JOIN transactions t
       ON t.user_id     = b.user_id
      AND t.category    = b.category
      AND t.type        = 'EXPENSE'
      AND t.occurred_on BETWEEN b.period_start AND b.period_end
GROUP BY b.id;


-- Savings goal progress: how much has been contributed toward each goal.
CREATE VIEW savings_goal_progress AS
SELECT
    g.id                       AS goal_id,
    g.user_id,
    g.name,
    g.target_amount,
    g.target_date,
    g.status,
    COALESCE(SUM(t.amount), 0) AS saved_amount,
    g.target_amount - COALESCE(SUM(t.amount), 0) AS remaining_amount,
    ROUND(
        LEAST(COALESCE(SUM(t.amount), 0) * 100.0 / g.target_amount, 100.0),
        1
    )                          AS progress_percent
FROM savings_goals g
LEFT JOIN transactions t
       ON t.savings_goal_id = g.id
GROUP BY g.id;


-- =====================================================================
-- CHANGE LOG
-- ---------------------------------------------------------------------
-- Which numbered change files (docs/database/changes/) a database has run.
-- This file already contains everything those files do, so a database
-- built from it records them all as done, and
-- backend/scripts/apply_db_changes.py finds nothing left to apply.
-- Same table as 001_record_applied_changes.sql.
-- =====================================================================

CREATE TABLE schema_changes (
    number      INTEGER      PRIMARY KEY,
    name        TEXT         NOT NULL,
    applied_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

INSERT INTO schema_changes (number, name) VALUES
    (1, '001_record_applied_changes.sql'),
    (2, '002_budgets_cover_whole_months.sql'),
    (3, '003_bills.sql'),
    (4, '004_transaction_links.sql');
