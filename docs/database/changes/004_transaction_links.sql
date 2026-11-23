-- 004: a transaction remembers where it came from, and saving is always
-- filed under Savings (MS-116, MS-117, MS-129).
--
-- Four things, all on the transactions table:
--
--   bill_id       which bill this payment was for. Lets a bill show its last
--                 payment and lets "Mark paid" be undone. Deleting the bill
--                 keeps the transaction; it just stops being linked.
--
--   bill_due_on   the due date that payment covered. Undoing the payment puts
--                 the bill back on exactly this date, with no date arithmetic.
--
--   import_batch  one id shared by every row saved by one file upload, so a
--                 wrong file can be taken back in one step.
--
--   A transaction linked to a savings goal must have the category Savings.
--   Before this, a Dining expense could be linked to a goal: it then counted
--   against the Dining budget AND as money saved, the same dollars twice.

ALTER TABLE transactions
    ADD COLUMN IF NOT EXISTS bill_id UUID REFERENCES bills(id) ON DELETE SET NULL;

ALTER TABLE transactions
    ADD COLUMN IF NOT EXISTS bill_due_on DATE;

ALTER TABLE transactions
    ADD COLUMN IF NOT EXISTS import_batch UUID;

-- Rows saved before the rule existed: a row linked to a goal is saving, so it
-- is filed under Savings. Nothing is deleted and no amount changes.
UPDATE transactions
SET category = 'Savings'
WHERE savings_goal_id IS NOT NULL
  AND category <> 'Savings';

-- ADD CONSTRAINT has no IF NOT EXISTS, so it is guarded by hand to keep this
-- file harmless if it is ever run twice.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'transactions_goal_means_savings'
    ) THEN
        ALTER TABLE transactions
            ADD CONSTRAINT transactions_goal_means_savings
            CHECK (savings_goal_id IS NULL OR category = 'Savings');
    END IF;
END
$$;

-- Partial indexes: most transactions have neither link, so only the rows
-- that do are indexed, which keeps both small.
CREATE INDEX IF NOT EXISTS transactions_bill_idx
    ON transactions (bill_id, occurred_on DESC)
    WHERE bill_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS transactions_import_batch_idx
    ON transactions (import_batch)
    WHERE import_batch IS NOT NULL;
