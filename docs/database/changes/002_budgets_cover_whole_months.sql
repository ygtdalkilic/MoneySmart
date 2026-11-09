-- 002: a budget covers one whole calendar month.
--
-- Why
-- ---
-- period_start and period_end were free dates, so nothing stopped two budgets
-- for the same category overlapping: "Dining, 1-30 November" and "Dining,
-- 20 October - 18 November" could both exist, because the uniqueness rule
-- only looks at period_start.
--
-- Both covered today, so every screen counted both as current. The budgeted
-- limit shown to the user was their total ($700 for a $200 budget), and one
-- $100 expense was measured against each of them. Reproduced before writing
-- this file.
--
-- Pinning a budget to a calendar month makes the overlap impossible, and the
-- existing budgets_no_duplicate_category_per_period rule then means exactly
-- one budget per category per month.
--
-- What this does
-- --------------
--   1. Sets aside any budget that would collide once periods are squared off
--      to whole months, keeping the most recently changed one of each set.
--   2. Squares the remaining periods off to whole months.
--   3. Adds the rule, so the database refuses anything else from now on.


-- 1. Rows that would collide ------------------------------------------------
-- Nothing is thrown away: the rows are copied here first, so the change can
-- be looked at (and undone by hand) after the fact.
CREATE TABLE IF NOT EXISTS budgets_replaced_by_month_rule (
    LIKE budgets,
    replaced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    reason      TEXT        NOT NULL
);

WITH ranked AS (
    SELECT
        id,
        ROW_NUMBER() OVER (
            PARTITION BY user_id, category, date_trunc('month', period_start)
            -- Keep the one the user touched last.
            ORDER BY updated_at DESC, created_at DESC, id
        ) AS rank_in_month
    FROM budgets
)
INSERT INTO budgets_replaced_by_month_rule
SELECT
    b.*,
    now(),
    'overlapping budget for the same category and month (change 002)'
FROM budgets b
JOIN ranked r ON r.id = b.id
WHERE r.rank_in_month > 1;

DELETE FROM budgets b
USING budgets_replaced_by_month_rule x
WHERE b.id = x.id;


-- 2. Square the remaining periods off to whole months ------------------------
UPDATE budgets
SET period_start = date_trunc('month', period_start)::date,
    period_end   = (date_trunc('month', period_start)
                    + INTERVAL '1 month - 1 day')::date
WHERE period_start <> date_trunc('month', period_start)::date
   OR period_end   <> (date_trunc('month', period_start)
                       + INTERVAL '1 month - 1 day')::date;


-- 3. The rule ----------------------------------------------------------------
-- ADD CONSTRAINT has no IF NOT EXISTS, so it is guarded by hand to keep this
-- file harmless if it is ever run twice.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'budgets_period_is_whole_month'
          AND conrelid = 'budgets'::regclass
    ) THEN
        ALTER TABLE budgets
            ADD CONSTRAINT budgets_period_is_whole_month
            CHECK (
                EXTRACT(DAY FROM period_start) = 1
                AND period_end = (period_start + INTERVAL '1 month - 1 day')::date
            );
    END IF;
END
$$;
