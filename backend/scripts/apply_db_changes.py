"""MS-090: run the numbered database change files on a database.

    cd backend
    python scripts/apply_db_changes.py            # what has run, what hasn't
    python scripts/apply_db_changes.py --apply    # run the ones that haven't

Why
---
docs/database/schema.sql starts with DROP TABLE, so running it on the live
(Neon) database would wipe everyone's data. It builds a local copy only. The
live database changes only through the small numbered files in
docs/database/changes/ (001_..., 002_...), each of which only adds or changes
things. The steps are in docs/database/changes/README.md.

How it works
------------
The database keeps a schema_changes table with the number of every file it has
run (001 creates that table). This script compares it with the files, and with
--apply runs each missing file in number order. A file and its row in
schema_changes are saved in one transaction, so a file that fails changes
nothing and is not recorded, and the script stops there.

Which database
--------------
DATABASE_URL, from the environment or else backend/.env: the same database the
app uses. The script prints its host first. Without --apply the session is
read-only, so looking can never change anything.

Checks before anything runs
---------------------------
  - every file is named like 002_add_something.sql, numbered 001, 002, ...
    with no gaps or repeats;
  - no file drops or empties a table (DROP TABLE / SCHEMA / DATABASE,
    TRUNCATE), and none has its own BEGIN, COMMIT or ROLLBACK;
  - the database hasn't run a number that has no file here, which would mean
    this copy of the repo is behind: pull first.
"""

import argparse
import os
import re
import sys
from pathlib import Path

import psycopg
from dotenv import dotenv_values
from psycopg.conninfo import conninfo_to_dict

BACKEND_DIR = Path(__file__).resolve().parent.parent
CHANGES_DIR = BACKEND_DIR.parent / "docs" / "database" / "changes"

FILE_NAME = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")

# Looked for after comments are removed, so a comment may mention them.
DESTRUCTIVE = re.compile(r"\b(DROP\s+(TABLE|SCHEMA|DATABASE)|TRUNCATE)\b", re.IGNORECASE)
# The script wraps each file in its own transaction. "BEGIN;" is matched with
# its semicolon so that a function body's BEGIN ... END is still allowed.
OWN_TRANSACTION = re.compile(
    r"^\s*(BEGIN|COMMIT|ROLLBACK|START\s+TRANSACTION)\s*;", re.IGNORECASE | re.MULTILINE
)
COMMENTS = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)


class ChangeError(Exception):
    """A change file, or the database, is not in a state that is safe to apply."""


def fail(message: str) -> None:
    print(f"\nRefusing to run: {message}\n", file=sys.stderr)
    raise SystemExit(1)


def change_files(folder: Path = CHANGES_DIR) -> list[tuple[int, Path]]:
    """The change files in number order, after checking every one of them."""
    files = []
    for path in sorted(folder.glob("*.sql")):
        match = FILE_NAME.match(path.name)
        if not match:
            raise ChangeError(f"{path.name}: name it like 002_add_something.sql")
        files.append((int(match.group(1)), path))

    numbers = [number for number, _ in files]
    if numbers != list(range(1, len(numbers) + 1)):
        found = ", ".join(f"{number:03}" for number in numbers)
        raise ChangeError(f"change files must be numbered 001, 002, ... with no gaps or repeats (found {found})")

    for _, path in files:
        sql = COMMENTS.sub("", path.read_text(encoding="utf-8"))
        if DESTRUCTIVE.search(sql):
            raise ChangeError(f"{path.name} drops or empties something. Change files only add or change things.")
        if OWN_TRANSACTION.search(sql):
            raise ChangeError(f"{path.name} has its own BEGIN/COMMIT/ROLLBACK. Leave those out: each file already runs in one transaction.")

    return files


def applied_changes(conn: psycopg.Connection) -> dict[int, object]:
    """Number -> when it was applied, for every change this database has run."""
    if conn.execute("SELECT to_regclass('schema_changes') IS NULL").fetchone()[0]:
        return {}
    return dict(conn.execute("SELECT number, applied_at FROM schema_changes").fetchall())


def pending_changes(conn: psycopg.Connection, files: list[tuple[int, Path]]) -> list[tuple[int, Path]]:
    applied = applied_changes(conn)
    unknown = sorted(set(applied) - {number for number, _ in files})
    if unknown:
        numbers = ", ".join(f"{number:03}" for number in unknown)
        raise ChangeError(f"the database has run change(s) {numbers}, which this copy of the repo doesn't have. Pull first.")
    return [(number, path) for number, path in files if number not in applied]


def apply_changes(conn: psycopg.Connection, changes: list[tuple[int, Path]]) -> None:
    """Runs each file and records it, together, in its own transaction."""
    for number, path in changes:
        with conn.transaction():
            conn.execute(path.read_text(encoding="utf-8"))
            conn.execute(
                "INSERT INTO schema_changes (number, name) VALUES (%s, %s)",
                (number, path.name),
            )
        print(f"  applied   {path.name}")


def database_url() -> str:
    url = os.environ.get("DATABASE_URL") or dotenv_values(BACKEND_DIR / ".env").get("DATABASE_URL")
    if not url:
        fail("DATABASE_URL is not set, in the environment or in backend/.env.")
    return url.strip()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run the numbered database change files.")
    parser.add_argument("--apply", action="store_true", help="run the changes that haven't run yet")
    args = parser.parse_args(argv)

    try:
        files = change_files()
    except ChangeError as exc:
        fail(str(exc))

    url = database_url()
    print(f"Database: {conninfo_to_dict(url).get('host', '(local socket)')}")

    # Looking only: the server itself refuses any write in this session.
    options = None if args.apply else "-c default_transaction_read_only=on"

    with psycopg.connect(url, autocommit=True, options=options) as conn:
        try:
            applied = applied_changes(conn)
            pending = pending_changes(conn, files)
        except ChangeError as exc:
            fail(str(exc))

        for number, path in files:
            when = applied.get(number)
            status = f"applied {when:%Y-%m-%d}" if when else "not yet"
            print(f"  {path.name:45} {status}")

        if not pending:
            print("\nNothing to apply: this database has every change.")
            return

        if not args.apply:
            print(f"\n{len(pending)} change(s) to apply. Run again with --apply to apply them.")
            return

        print(f"\nApplying {len(pending)} change(s):")
        try:
            apply_changes(conn, pending)
        except psycopg.Error as exc:
            fail(f"a change failed and was rolled back, so nothing from it was saved:\n  {exc}")

        print("\nDone.")


if __name__ == "__main__":
    main()
