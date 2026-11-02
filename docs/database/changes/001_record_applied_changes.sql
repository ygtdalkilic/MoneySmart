-- 001: keep a list of the change files this database has run.
--
-- backend/scripts/apply_db_changes.py adds a row here for each file in the
-- same transaction as the file itself, so this table always says exactly
-- which changes a database has had. See README.md in this folder.
--
-- Before this file, the live (Neon) database matched docs/database/schema.sql
-- as of 2026-11-01: same tables, columns, constraints, indexes, views and
-- triggers (compared read-only).

CREATE TABLE IF NOT EXISTS schema_changes (
    -- The file's number: 1 for 001_record_applied_changes.sql.
    number      INTEGER      PRIMARY KEY,

    -- The file name, for people reading the table.
    name        TEXT         NOT NULL,

    applied_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);
