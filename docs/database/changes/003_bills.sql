-- 003: bills, the user's recurring payments (MS-097).
--
-- A bill is a rule ("Netflix, $16.99, every month, next due on the 14th"),
-- not a list of future transactions. Pressing "Mark paid" in the app records
-- one ordinary transaction and moves next_due_on forward one period. Nothing
-- runs on a timer, so nothing can ever be recorded twice by itself.
--
-- Only adds things: one new table, its trigger and its index.

CREATE TABLE IF NOT EXISTS bills (
    id                 UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id            UUID          NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name               TEXT          NOT NULL,
    -- Usually EXPENSE; INCOME is allowed for something like a salary.
    type               TEXT          NOT NULL DEFAULT 'EXPENSE',
    amount             NUMERIC(12,2) NOT NULL,
    category           TEXT          NOT NULL,
    frequency          TEXT          NOT NULL,
    next_due_on        DATE          NOT NULL,
    remind_days_before SMALLINT      NOT NULL DEFAULT 3,
    autopay            BOOLEAN       NOT NULL DEFAULT FALSE,
    -- FALSE means paused: kept, but never due.
    active             BOOLEAN       NOT NULL DEFAULT TRUE,
    -- Deleting the goal keeps the bill; it just stops being linked.
    savings_goal_id    UUID          REFERENCES savings_goals(id) ON DELETE SET NULL,
    note               TEXT,
    created_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT bills_amount_positive   CHECK (amount > 0),
    CONSTRAINT bills_type_valid        CHECK (type IN ('INCOME', 'EXPENSE')),
    CONSTRAINT bills_frequency_valid   CHECK (frequency IN ('WEEKLY', 'MONTHLY', 'YEARLY')),
    CONSTRAINT bills_remind_in_range   CHECK (remind_days_before BETWEEN 0 AND 30),
    CONSTRAINT bills_no_duplicate_name UNIQUE (user_id, name)
);

-- CREATE TRIGGER has no IF NOT EXISTS, so it is guarded by hand to keep this
-- file harmless if it is ever run twice.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgname = 'bills_set_updated_at'
          AND tgrelid = 'bills'::regclass
    ) THEN
        CREATE TRIGGER bills_set_updated_at
            BEFORE UPDATE ON bills
            FOR EACH ROW EXECUTE FUNCTION set_updated_at();
    END IF;
END
$$;

-- Supports "this user's bills, soonest first", the query the Bills page runs.
CREATE INDEX IF NOT EXISTS bills_user_due_idx
    ON bills (user_id, active, next_due_on);
