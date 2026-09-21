# Database Schema Proposal — Phase 1 (core tables)

**Status:** proposal, for team review
**Date:** 2026-09-21
**Target:** PostgreSQL 13+ (Neon)
**Files:** [`schema.sql`](schema.sql) (structure), [`seed-data.sql`](seed-data.sql) (sample data)

---

## 1. Scope

This covers the four tables the application needs in order to function at all:

| Table | Purpose |
| --- | --- |
| `users` | One row per account. Owns everything else. |
| `transactions` | One movement of money. Income or expense. |
| `budgets` | A spending limit for one category over one period. |
| `savings_goals` | A target amount with a deadline. |

### Deliberately deferred

These were left out on purpose rather than overlooked. Each is either a later milestone or depends on decisions that have not been made yet.

| Deferred | Reason |
| --- | --- |
| `notifications` | Notifications are a later milestone. Designing the table now means guessing at requirements that will likely change once the alerting behaviour is actually built. The data needed to *generate* alerts already exists in `budgets.alert_threshold_percent`. |
| Currency | Multi-currency needs exchange rates, a base currency, and rate refresh timing — significant complexity for no current benefit. A single currency is assumed for now. Adding a `currency_code` column later is a small, non-breaking change. |
| Language | Interface translation is a presentation concern and does not need a table to begin with. |
| Password reset tokens | Needed when password reset is built, not before. |
| Multi-factor authentication | A later security milestone. |

The guiding principle was to build what the core screens need, keep it correct, and expand when each feature is actually implemented.

---

## 2. Entity relationship diagram

```mermaid
erDiagram
    users {
        uuid id PK
        text email UK
        text password_hash
        text display_name
        timestamptz created_at
        timestamptz updated_at
    }

    budgets {
        uuid id PK
        uuid user_id FK
        text category
        numeric amount
        date period_start
        date period_end
        smallint alert_threshold_percent
        text note
    }

    savings_goals {
        uuid id PK
        uuid user_id FK
        text name
        numeric target_amount
        date target_date
        text status
        timestamptz achieved_at
        text note
    }

    transactions {
        uuid id PK
        uuid user_id FK
        text type
        numeric amount
        text category
        date occurred_on
        text note
        text payment_method
        uuid savings_goal_id FK
    }

    users ||--o{ transactions : "owns"
    users ||--o{ budgets : "owns"
    users ||--o{ savings_goals : "owns"
    savings_goals ||--o{ transactions : "funded by"
```

Note there is **no** foreign key from `transactions` to `budgets`. That is explained in decision 3.4 below.

---

## 3. Key design decisions

### 3.1 Money is `NUMERIC(12,2)`, never a floating-point type

The data dictionary specifies `Double` for amounts. That is not safe for currency.

Floating-point types store numbers in binary, and many decimal values have no exact binary representation. `0.1 + 0.2` does not equal `0.3` in floating point. Over thousands of transactions those tiny errors accumulate, and a balance ends up off by fractions of a cent — which is unacceptable in a financial application and produces bug reports nobody can reproduce.

`NUMERIC` stores digits exactly. `NUMERIC(12,2)` means up to 12 digits total with exactly 2 after the decimal point, allowing values up to 9,999,999,999.99. It is slower to compute with than a float, which does not matter at all at this scale.

### 3.2 Fixed value sets use `CHECK` constraints, not custom types

`transactions.type` and `savings_goals.status` each have a fixed set of allowed values. Three options existed: a PostgreSQL `ENUM` type, a `CHECK` constraint on a text column, or a separate lookup table.

A `CHECK` constraint was chosen:

```sql
type TEXT NOT NULL CHECK (type IN ('INCOME', 'EXPENSE'))
```

It is a plain text column with a rule attached, which is easy to read and easy to change. A custom `ENUM` type works too, but adding a value later requires an `ALTER TYPE` command and removing one is awkward. A lookup table is the most flexible but requires a join every time a value is read, which is not worth it for a list of two items that will never change.

### 3.3 Amounts are always positive; `type` carries the direction

An expense of $50 is stored as `amount = 50.00, type = 'EXPENSE'`, not as `-50.00`.

The alternative — signed amounts — means every `SUM` in the codebase has to know the sign convention, and one wrong sign silently corrupts a total rather than producing a visible error. Keeping amounts positive makes `type` the single place the direction is expressed, and it lets the database enforce `CHECK (amount > 0)`, which catches bad input immediately.

### 3.4 Budgets match transactions by category, with no link column

This was the most significant open question in the source material, which describes both a `category` field on transactions and a separate budget reference, along with a rule about "spending in a budget category." Only one can be authoritative.

**Chosen approach: match on category and date.** A budget covers one category for one period. Any expense in that category, dated inside that period, counts toward it automatically. There is no `budget_id` column on `transactions`.

Reasoning:

- **Less work for the user.** They categorise a transaction once, which they must do anyway. Requiring them to also pick a budget is a second step for no added information.
- **No contradictory states possible.** With an explicit link, a transaction could be categorised "Dining" but attached to the "Transport" budget. That state cannot exist here.
- **Budgets can be created after the fact.** Setting up a Dining budget today immediately shows this month's existing Dining spending, rather than starting from zero.
- **Deleting a budget cannot affect transaction records.** There is no link to clean up.

The trade-off: spending is calculated rather than stored, so it is a `SUM` at read time instead of a lookup. The `transactions (user_id, category, occurred_on)` index exists for exactly this query, and the dataset size here makes the cost negligible.

### 3.5 Savings goals use an explicit link, unlike budgets

`transactions.savings_goal_id` **does** exist, which may look inconsistent with 3.4. The difference is real:

- A **budget** is a limit that spending is measured against. Whether an expense counts is an objective fact: the category and date decide it.
- A **goal contribution** is a deliberate act. Only the user knows that a particular $500 transfer was meant for the vacation fund rather than the emergency fund. Nothing about the transaction itself reveals that, so it has to be recorded.

Stated briefly: **budgets are automatic, goals are intentional.**

### 3.6 Progress is calculated, never stored

The data dictionary includes a stored `progress` percentage on savings goals. This schema omits it.

A stored percentage is a second copy of information already derivable from the contributions. The two can disagree — and they will, the first time a contribution is edited or deleted and the percentage is not recalculated. That class of bug is hard to notice and hard to trace.

Two views do the calculation instead, so every screen gets identical numbers rather than each part of the application writing its own version of the same `SUM`:

- `budget_progress` — amount spent, remaining, and percent for each budget
- `savings_goal_progress` — amount saved, remaining, and percent for each goal

### 3.7 Budgets have an explicit `period_end`

The source material gives budgets only a `startDate`, but the features describe monthly budgets and there is a rule against duplicate budgets "within the same month or cycle." Neither is expressible without knowing when a period ends.

Adding `period_end` makes both possible, and supports non-monthly periods later without a schema change. A constraint enforces `period_end >= period_start`.

### 3.8 UUID primary keys

IDs are UUIDs generated by `gen_random_uuid()`, matching the source material.

The practical benefit is that identifiers cannot be guessed. With sequential integers, a user who sees `/transactions/41` can try `/transactions/42` and discover whether someone else's record exists. Ownership still has to be checked on every request regardless, but unguessable IDs remove the ability to enumerate.

### 3.9 Table names are plural

`users`, not `user` — because `USER` is a reserved word in SQL. PostgreSQL would require it to be quoted as `"user"` everywhere, forever. Plural names avoid the problem, and are applied consistently to all four tables.

### 3.10 Timestamps are `TIMESTAMPTZ`

`TIMESTAMPTZ` stores a moment that is unambiguous regardless of timezone. Plain `TIMESTAMP` stores a wall-clock reading with no indication of where, which produces incorrect ordering across timezones and breaks around daylight-saving changes.

`occurred_on` is a `DATE` rather than a timestamp, because a transaction happens on a day; the exact second is not meaningful and would complicate date-range filtering.

### 3.11 `updated_at` is maintained by the database

A `DEFAULT now()` only applies when a row is inserted, so `updated_at` would otherwise never change. One small function handles it, and each table has a trigger that runs it before any update:

```sql
CREATE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
```

Doing this in the database rather than in application code means it cannot be forgotten at one of the many places rows get updated.

### 3.12 Deletion behaviour is explicit

- `transactions.user_id`, `budgets.user_id`, `savings_goals.user_id` use **`ON DELETE CASCADE`**. Deleting an account removes its data. Without this the database would refuse to delete a user who has any records, and a data-deletion request could not be honoured.
- `transactions.savings_goal_id` uses **`ON DELETE SET NULL`**. Deleting a goal must not delete the user's financial history. The transaction survives and simply becomes unallocated.

---

## 4. Indexes

| Index | Supports |
| --- | --- |
| `transactions (user_id, occurred_on DESC)` | "This user's transactions, newest first" — used by the dashboard and the transaction history page, which defaults to the last 30 days |
| `transactions (user_id, category, occurred_on)` | Matching expenses to budgets |
| `transactions (savings_goal_id)` *(partial)* | Summing contributions per goal. Partial, so only rows actually linked to a goal are indexed |
| `budgets (user_id, period_start DESC)` | Listing a user's budgets |
| `savings_goals (user_id, status)` | Listing goals, filtered by state |

Without the first index, every transaction list would require scanning the whole table. That is unnoticeable with sample data and increasingly slow with real data, which is why it is defined now rather than after a performance problem appears.

---

## 5. Constraints enforced by the database

Validation is also needed in the application for good error messages, but the database is the last line of defence and cannot be bypassed by a bug elsewhere.

| Constraint | Effect |
| --- | --- |
| `users.email UNIQUE` | No duplicate accounts |
| `users_email_has_at_sign` | Rejects obviously invalid email. Deliberately loose; strict patterns reject valid unusual addresses |
| `transactions_amount_positive` | No zero or negative amounts |
| `transactions_type_valid` | Only `INCOME` or `EXPENSE` |
| `budgets_amount_positive` | No zero or negative limits |
| `budgets_threshold_in_range` | Alert threshold between 1 and 100 |
| `budgets_period_valid` | Period cannot end before it starts |
| `budgets_no_duplicate_category_per_period` | One budget per category per period per user |
| `savings_goals_target_positive` | No zero or negative targets |
| `savings_goals_status_valid` | Only the four defined states |
| `savings_goals_achieved_at_matches_status` | A goal is achieved if and only if it has an achieved timestamp |
| `savings_goals_no_duplicate_name` | No two goals with the same name for one user |

Uniqueness constraints all include `user_id`, so two different users can each have a "Groceries" budget or an "Emergency Fund" goal.

### Not enforced in the database

`occurred_on` should not be far in the future. This is validated in the application rather than by a constraint, because a `CHECK` referring to the current date is not stable — it can fail when a database is restored or a row is updated later, since the meaning of "today" has changed.

---

## 6. Sample data

[`seed-data.sql`](seed-data.sql) loads two users and three months of history. The amounts are chosen to produce specific situations rather than being random, so the data is directly useful for building and testing screens.

| Scenario covered | Where |
| --- | --- |
| Budget well under its limit | Groceries, September — 50% |
| Budget past its warning threshold | Dining, September — 85%, threshold 80 |
| Budget over its limit | Transport, September — 110% |
| Budget with no spending at all | Entertainment, September — 0% |
| Expenses with no matching budget | Rent, Utilities |
| Goal at each of the four statuses | Active, Achieved, Paused, Cancelled |
| Goal at exactly 100% | New Laptop |
| Goal at 0% | Car Down Payment |
| A spending spike | Dining: $98 July, $237 August, $170 September |
| Two users, for isolation testing | Alex (47 transactions), Priya (3) |
| Same goal name under two users | "Emergency Fund" exists for both |
| Completed prior period | August budgets |

The file ends with verification queries and their expected results, so loading it confirms the schema behaves as described.

---

## 7. How to run

Against any PostgreSQL 13+ database, including a Neon branch:

```bash
psql "$DATABASE_URL" -f docs/database/schema.sql
psql "$DATABASE_URL" -f docs/database/seed-data.sql
```

Both files begin by clearing what they create, so they can be re-run repeatedly during development.

> `schema.sql` starts with `DROP TABLE IF EXISTS ... CASCADE`. That deletes all data in those tables. It is intended for development databases only.

---

## 8. Open questions for the team

Answers to these may change the schema. Flagged now rather than assumed.

1. **Should categories be a fixed list?** They are free text at the moment, which means "Dining" and "dining" would be treated as different categories and would not match a budget. A fixed list prevents that but requires deciding the list and whether users can add their own.

2. **Is the budget-to-transaction approach in 3.4 correct?** This is the decision most other code depends on. If the team wants explicit linking instead, it is better to change now than after endpoints are written.

3. **Should sign-up collect a username?** The source material marks `username` as required and unique, but the described sign-up flow asks only for email and password. This schema treats email as the login identity and `display_name` as optional. If a username is wanted, it needs to be collected at sign-up.

4. **Should savings contributions be transactions at all?** They are currently expenses with category `Savings` linked to a goal. That keeps everything in one table, but it means "total expenses" includes money moved to savings, which arguably is not spending. The alternative is a separate contributions table.

5. **How are budget periods created?** Do monthly budgets roll over automatically, or does the user create each month's budget manually?

6. **Should deleting a user really delete their data?** `ON DELETE CASCADE` does so immediately. Some systems keep anonymised records instead. Worth confirming against the privacy requirements.

7. **Migrations: tool or plain SQL?** These files are plain SQL, which is simple and readable. A tool such as Alembic tracks and orders changes over time. Worth deciding before the schema starts changing.

8. **Who applies schema changes to the shared database, and does each developer get their own Neon branch?** Per-developer branches avoid one person's experiment breaking everyone else's work.
