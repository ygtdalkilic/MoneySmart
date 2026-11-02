"""MS-090: numbered database change files, so the live database is never wiped.

Finished when "changes to the database are small numbered files (001, 002, ...)
that only add or change things. schema.sql is used for the local copy only."

The checks on the change files run against the real folder, so a bad file
fails here before anyone runs it on Neon. The tests that apply changes do it
in a throwaway schema in the local test database, never in its own tables.
"""

import re
import uuid
from pathlib import Path

import psycopg
import pytest

from scripts import apply_db_changes as changes
from tests.conftest import TEST_DATABASE_URL

SCHEMA_SQL = changes.CHANGES_DIR.parent / "schema.sql"


# --- The real change files -------------------------------------------------


def test_the_change_files_pass_every_check():
    files = changes.change_files()

    assert [number for number, _ in files] == list(range(1, len(files) + 1))
    assert files[0][1].name == "001_record_applied_changes.sql"


def test_schema_sql_records_exactly_the_change_files():
    # schema.sql contains every change, so a copy built from it must record
    # them all, or apply_db_changes would try to run them again.
    recorded = re.findall(r"\((\d+), '(\d{3}_[a-z0-9_]+\.sql)'\)", SCHEMA_SQL.read_text(encoding="utf-8"))

    assert [(int(number), name) for number, name in recorded] == [
        (number, path.name) for number, path in changes.change_files()
    ]


def test_the_local_test_database_has_every_change():
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        pending = changes.pending_changes(conn, changes.change_files())

    assert pending == [], (
        "the local test database is older than schema.sql: rebuild it from "
        "docs/database/schema.sql and seed-data.sql"
    )


# --- The checks on a change file --------------------------------------------


def write_files(folder: Path, files: dict[str, str]) -> Path:
    for name, sql in files.items():
        (folder / name).write_text(sql, encoding="utf-8")
    return folder


@pytest.mark.parametrize(
    ("files", "complaint"),
    [
        ({"1_add.sql": "SELECT 1;"}, "name it like"),
        ({"001_Add Column.sql": "SELECT 1;"}, "name it like"),
        ({"001_a.sql": "SELECT 1;", "003_c.sql": "SELECT 1;"}, "no gaps or repeats"),
        ({"002_b.sql": "SELECT 1;"}, "no gaps or repeats"),
        ({"001_a.sql": "DROP TABLE budgets;"}, "drops or empties"),
        ({"001_a.sql": "drop   schema public cascade;"}, "drops or empties"),
        ({"001_a.sql": "TRUNCATE transactions;"}, "drops or empties"),
        ({"001_a.sql": "BEGIN;\nSELECT 1;\nCOMMIT;"}, "BEGIN/COMMIT/ROLLBACK"),
    ],
    ids=[
        "number not 3 digits", "spaces and capitals", "gap", "not starting at 001",
        "drop table", "drop schema", "truncate", "own transaction",
    ],
)
def test_a_change_file_that_breaks_a_rule_is_refused(tmp_path, files, complaint):
    with pytest.raises(changes.ChangeError, match=complaint):
        changes.change_files(write_files(tmp_path, files))


def test_comments_and_function_bodies_are_not_mistaken_for_breaking_a_rule(tmp_path):
    folder = write_files(tmp_path, {
        "001_function.sql": (
            "-- Never DROP TABLE here, and no TRUNCATE either.\n"
            "/* COMMIT; is not needed */\n"
            "CREATE FUNCTION f() RETURNS int AS $$\n"
            "BEGIN\n"
            "    RETURN 1;\n"
            "END;\n"
            "$$ LANGUAGE plpgsql;\n"
        ),
    })

    assert len(changes.change_files(folder)) == 1


# --- Applying changes ---------------------------------------------------------


@pytest.fixture
def scratch_db():
    """A connection whose tables all live in a new, empty schema, dropped after."""
    schema = f"test_changes_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {schema}")
        conn.execute(f"SET search_path TO {schema}")
        try:
            yield conn
        finally:
            conn.execute(f"DROP SCHEMA {schema} CASCADE")


def with_real_001(folder: Path, **more: str) -> list:
    first = changes.CHANGES_DIR / "001_record_applied_changes.sql"
    write_files(folder, {first.name: first.read_text(encoding="utf-8"), **more})
    return changes.change_files(folder)


def test_a_new_database_runs_every_change_once(tmp_path, scratch_db):
    files = with_real_001(
        tmp_path,
        **{"002_add_table.sql": "CREATE TABLE notes (id int);\nINSERT INTO notes VALUES (1);"},
    )

    assert changes.pending_changes(scratch_db, files) == files

    changes.apply_changes(scratch_db, files)

    assert sorted(changes.applied_changes(scratch_db)) == [1, 2]
    assert scratch_db.execute("SELECT count(*) FROM notes").fetchone()[0] == 1
    # Running again finds nothing to do, so nothing runs twice.
    assert changes.pending_changes(scratch_db, files) == []


def test_a_failing_change_saves_nothing_and_is_not_recorded(tmp_path, scratch_db):
    files = with_real_001(
        tmp_path,
        **{"002_half_works.sql": "CREATE TABLE notes (id int);\nSELECT * FROM no_such_table;"},
    )

    with pytest.raises(psycopg.Error):
        changes.apply_changes(scratch_db, files)

    # 001 ran and is kept; nothing of 002 is: not its table, not its number.
    assert sorted(changes.applied_changes(scratch_db)) == [1]
    assert scratch_db.execute("SELECT to_regclass('notes')").fetchone()[0] is None


def test_a_database_ahead_of_this_repo_is_refused(tmp_path, scratch_db):
    files = with_real_001(tmp_path)
    changes.apply_changes(scratch_db, files)
    scratch_db.execute("INSERT INTO schema_changes (number, name) VALUES (2, '002_from_a_newer_branch.sql')")

    with pytest.raises(changes.ChangeError, match="Pull first"):
        changes.pending_changes(scratch_db, files)
