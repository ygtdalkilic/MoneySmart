# Changing the live database (MS-090)

The live database on Neon holds real accounts. It is never rebuilt. It changes
only through the small numbered files in this folder, and each file **only adds
or changes things**.

| File | What it's for |
|------|---------------|
| `docs/database/schema.sql` | Building a **local copy** from scratch. It starts with `DROP TABLE`, so it is **never run on Neon**. |
| `docs/database/changes/NNN_*.sql` | Changing a database that already exists, **including Neon**, one numbered step at a time. |
| `backend/scripts/apply_db_changes.py` | Shows which steps a database has had, and runs the missing ones. |

Each database keeps a `schema_changes` table listing the numbers it has run, so
the script always knows what is left.

---

## Making a change

Say a feature needs a new column.

1. **Add the next numbered file** here, named like `002_add_goal_colour.sql`
   (three digits, then lowercase words). Write only the change:

   ```sql
   -- 002: goals can have a colour on the dashboard (MS-0xx).
   ALTER TABLE savings_goals ADD COLUMN IF NOT EXISTS colour TEXT;
   ```

   Rules (the script checks the first three and refuses to run otherwise):
   * Numbers go up by one: 001, 002, 003, ... with no gaps.
   * Never `DROP TABLE`, `DROP SCHEMA`, `DROP DATABASE` or `TRUNCATE`.
   * No `BEGIN;` / `COMMIT;`: the script already runs each file in one
     transaction, so a file that fails changes nothing.
   * Prefer `IF NOT EXISTS` / `IF EXISTS`, so a file is harmless if run twice.
   * Never edit a file after it has been merged; it may already have run on
     Neon. Fix things with a new file instead.
   * No `CREATE INDEX CONCURRENTLY` (it can't run inside a transaction).

2. **Make the same change in `schema.sql`**, so a fresh local copy has it too,
   and add the file's number to the `INSERT INTO schema_changes` list at the
   end of `schema.sql`. A test fails if that list and this folder disagree.

3. **Rebuild your local copy** (`schema.sql`, then `seed-data.sql`, as in the
   README's "Running the Tests") and run the tests.

4. **Try it on the Neon `Dev` branch** if it changes existing rows. Point
   `DATABASE_URL` at Dev for one command (Neon Console → Branches → Dev →
   Connect):

   ```powershell
   cd backend
   $env:DATABASE_URL = "postgresql://...dev-branch.../neondb?sslmode=require"   # Windows
   python scripts/apply_db_changes.py --apply
   Remove-Item Env:DATABASE_URL
   ```

5. **Open a pull request** with the code that needs the change and the change
   file together.

## Applying it to the live database

Once the pull request is merged, and **before** the new code is deployed (so the
code never runs against a database that lacks its column). One person does it;
say so in the team chat first.

```bash
cd backend
python scripts/apply_db_changes.py            # 1. look: lists every file, "applied" or "not yet"
python scripts/apply_db_changes.py --apply    # 2. run the "not yet" ones
python scripts/apply_db_changes.py            # 3. check: "Nothing to apply"
```

It uses the `DATABASE_URL` in `backend/.env`, which for the team is Neon's
`production` branch, and prints the database's host before doing anything.
Step 1 is read-only, so it is always safe to run.

If a file fails, the script stops and nothing from that file is saved. Fix it
with a new pull request (a corrected file under the same number is fine only
if it never ran anywhere; otherwise add the next number).

## First time on Neon

Neon was set up from `schema.sql` before this folder existed, and on
2026-11-01 its tables, columns, constraints, indexes, views and triggers still
matched `schema.sql` exactly (compared read-only). So the first `--apply` on
Neon runs only `001_record_applied_changes.sql`, which creates the
`schema_changes` table and touches nothing else.

## Local copies

A database built from `schema.sql` already has every change and records them
all, so the script says "Nothing to apply". If yours was built before this
folder existed, rebuild it from `schema.sql` and `seed-data.sql`.
