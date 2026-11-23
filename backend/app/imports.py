"""Import transactions from an uploaded CSV or Excel file (MS-027).

The reply format is written down in docs/api-examples.md.

How it works, in order:
  1. Read the file into rows (CSV or the first sheet of an .xlsx).
  2. Check the header. A bad header refuses the whole file.
  3. Check every row on its own. A bad row is recorded with its row number and
     the reason, and does not stop the others.
  4. Refuse rows that duplicate an existing transaction or an earlier row.
  5. Save all the good rows together, or none of them if the database objects.

Rows reuse the same rules as creating one transaction by hand
(TransactionCreate and _check_rules in app/transactions.py), so an imported
row can never be something the normal form would have refused.

One difference from the form (MS-052): a category that is not on the fixed
list for the row's type is saved as "Other" instead of refusing the row, and
the reply lists those rows under "changed", so nothing is renamed silently.

Libraries this file needs, both listed in requirements.txt:
  - openpyxl reads .xlsx files. CSV needs nothing: Python's csv module does it.
  - python-multipart lets FastAPI accept the uploaded file (UploadFile). It is
    never imported here; FastAPI loads it itself, and without it the whole
    backend fails to start, not just this route.
"""

import csv
import io
import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.categories import ALL_CATEGORIES, OTHER_CATEGORY, clean_category, imported_category
from app.database import get_db
from app.security import CurrentUser
from app.transactions import TransactionCreate, _check_rules


router = APIRouter(
    prefix="/transactions",
    tags=["Import"],
)

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000

# These match the columns the export writes, so an exported file can be
# imported again.
REQUIRED_COLUMNS = ["date", "type", "category", "amount"]
OPTIONAL_COLUMNS = ["payment_method", "saving_goal", "note"]

# A file downloaded from a bank does not look like our export (MS-130). It
# usually has just a date, a description and one signed amount:
#
#     Date,Description,Amount
#     11/03/2026,TIM HORTONS #123,-4.50
#
# Rather than making the user rebuild their statement by hand, such a file is
# read as it is:
#   - only date and amount are truly required;
#   - with no type column, a negative amount is an expense and a positive one
#     is income;
#   - with no category column, every row is saved as Other;
#   - a few other names for the same column are understood (below).
# Whatever was assumed is said in the reply's "notes", so nothing is silent.
ALWAYS_REQUIRED = ["date", "amount"]

# Other names for our columns, as banks write them. Only used when the file
# does not already have the column under our own name.
COLUMN_ALIASES = {
    "transaction date": "date",
    "posted date": "date",
    "description": "note",
    "details": "note",
    "memo": "note",
}

# Besides YYYY-MM-DD. A date like 03/04/2026 is read month first, the way
# Canadian and American banks export it; the reply says so.
OTHER_DATE_FORMATS = ["%m/%d/%Y", "%Y/%m/%d", "%d-%b-%Y", "%b %d, %Y"]

# The export puts a ' in front of text that a spreadsheet would run as a
# formula (see _csv_text in app/transactions.py). Undo that on the way back in.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")

DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _refuse(message: str) -> HTTPException:
    return HTTPException(status_code=400, detail=message)


# READING THE FILE
# Both readers give back the same thing: the header row, then the data rows,
# every cell as a trimmed string. The first data row is row 2, because the
# header is row 1, which is how a spreadsheet numbers it.


def _cell(value: Any) -> str:
    if value is None:
        return ""
    # Excel stores dates as real dates; turn them back into YYYY-MM-DD.
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    # A formula such as =10*1.13 is stored as the float 11.299999999999999,
    # although Excel shows 11.30, and the row was refused for having too many
    # decimals. Rounding to 9 places removes only that float noise: a real
    # third decimal (12.345) is kept, and still refused.
    if isinstance(value, float):
        value = round(value, 9)
    return str(value).strip()


def _read_csv(data: bytes) -> list[list[str]]:
    try:
        # utf-8-sig drops the byte order mark that Excel and the export add.
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise _refuse("The CSV must be saved as UTF-8.")

    # The database cannot store the NUL character (code 0), and one in any
    # cell used to crash the whole import with a 500. A text CSV never has
    # one; it is a sign the file is not really a CSV.
    if "\x00" in content:
        raise _refuse("The file contains a NUL character, so it is not a plain-text CSV.")

    # A quote (") that is opened but never closed makes the csv module read
    # everything after it, line breaks and later rows included, into one cell,
    # so the rest of the file would end up inside one note. A strict reader
    # stops there with "unexpected end of data"; refuse the file and name the
    # row, instead of saving a wrong note and silently losing the rows below.
    strict = csv.reader(io.StringIO(content), strict=True)
    rows_read = 0
    try:
        for _ in strict:
            rows_read += 1
    except csv.Error as exc:
        if "end of data" in str(exc):
            raise _refuse(
                f'Row {rows_read + 1} has a quote (") that is never closed, '
                "so the file could not be read. Nothing was imported."
            )
        # Any other quote oddity (like "Tim's" cafe) is read leniently, as before.

    try:
        return [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(content))]
    except csv.Error:
        raise _refuse("The file could not be read as CSV.")


def _read_xlsx(data: bytes) -> list[list[str]]:
    rows: list[list[str]] = []

    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheet = workbook.worksheets[0]

        for values in sheet.iter_rows(values_only=True):
            rows.append([_cell(value) for value in values])

            # Stop early: a sheet can claim a million formatted empty rows.
            if len(rows) > MAX_ROWS + 1:
                break
    except Exception:
        raise _refuse("The file could not be read as Excel.")

    return rows


def _read_rows(filename: str, data: bytes) -> list[list[str]]:
    name = filename.lower()

    if name.endswith(".csv"):
        return _read_csv(data)
    if name.endswith(".xlsx"):
        return _read_xlsx(data)

    raise _refuse("Only .csv and .xlsx files are accepted.")


# CHECKING ONE ROW


def _unescape(value: str) -> str:
    if len(value) > 1 and value[0] == "'" and value[1] in FORMULA_START:
        return value[1:]
    return value


# Pydantic's messages are written for programmers. These say the same thing in
# words a person fixing their spreadsheet can use. Anything not listed here
# still gets reported, with Pydantic's own wording.
FRIENDLY_REASONS = {
    "greater_than": "must be greater than 0",
    "decimal_parsing": "is not a number",
    "decimal_type": "is not a number",
    "finite_number": "is not a number",
    "decimal_max_places": "can have at most 2 decimals",
    "decimal_max_digits": "is too large",
    "decimal_whole_digits": "is too large",
    "literal_error": "must be INCOME or EXPENSE",
}


def _reason_from(error: ValidationError) -> str:
    first = error.errors()[0]
    field = str(first["loc"][-1]) if first["loc"] else "row"

    # The file's column is called "date"; occurred_on is only the database's
    # name for it, which the person fixing the file has never seen.
    if field == "occurred_on":
        field = "date"

    if first["type"] == "string_too_long":
        return f"{field}: is longer than {first['ctx']['max_length']} characters"

    reason = FRIENDLY_REASONS.get(first["type"])
    if reason is None:
        reason = first["msg"].removeprefix("Value error, ")

    return f"{field}: {reason}"


def _parse_date(value: str) -> date | None:
    """YYYY-MM-DD, or one of OTHER_DATE_FORMATS. None when it is neither."""
    if DATE_PATTERN.match(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None

    for date_format in OTHER_DATE_FORMATS:
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue

    return None


def _signed_amount(value: str) -> tuple[str, str]:
    """For a file with no type column: "-4.50" -> ("EXPENSE", "4.50") and
    "1,200.00" -> ("INCOME", "1200.00"). A currency sign, thousands commas
    and spaces are dropped. Anything that is still not a number is left for
    the normal amount check to refuse."""
    cleaned = value.replace("$", "").replace(",", "").replace(" ", "")

    if cleaned.startswith("-"):
        return "EXPENSE", cleaned[1:]

    return "INCOME", cleaned.lstrip("+")


def _check_row(
    cells: dict[str, str],
    goal_ids: dict[str, UUID],
    user_id: UUID,
    db: Session,
    required: list[str] = REQUIRED_COLUMNS,
) -> tuple[dict | None, str | None]:
    """Returns (values to save, None) for a good row or (None, reason).

    `required` lists the columns the file has that must be filled in. A file
    without a type or a category column (a bank's own export) has those
    worked out here instead."""
    for column in required:
        if not cells[column]:
            return None, f"{column}: is empty"

    occurred_on = _parse_date(cells["date"])
    if occurred_on is None:
        return None, "date: not a valid date, use YYYY-MM-DD"

    if "type" not in required:
        cells["type"], cells["amount"] = _signed_amount(cells["amount"])

    if "category" not in required:
        cells["category"] = OTHER_CATEGORY

    try:
        transaction = TransactionCreate(
            type=cells["type"].upper(),
            amount=cells["amount"],
            category=imported_category(_unescape(cells["category"]), cells["type"].upper()),
            occurred_on=occurred_on,
            note=_unescape(cells["note"]) or None,
            payment_method=_unescape(cells["payment_method"]) or None,
        )
    except ValidationError as exc:
        return None, _reason_from(exc)

    values = transaction.model_dump()

    goal_name = _unescape(cells["saving_goal"])
    if goal_name:
        # Goals are found by name, and only among this user's own goals.
        goal_id = goal_ids.get(goal_name.lower())
        if goal_id is None:
            return None, "saving_goal: no goal with this name"
        values["savings_goal_id"] = goal_id

    try:
        _check_rules(db, user_id, values)
    except HTTPException as exc:
        return None, str(exc.detail).replace("occurred_on", "date")

    return values, None


def _duplicate_key(values: dict) -> tuple:
    return (
        values["occurred_on"],
        values["type"],
        values["category"],
        Decimal(values["amount"]).quantize(Decimal("0.01")),
        values["note"] or "",
    )


# IMPORT
# Reads an uploaded CSV or Excel file and saves the good rows.
@router.post("/import")
def import_transactions(
    file: UploadFile,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    user_id = user["id"]

    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise _refuse("The file is larger than 2 MB.")
    if not data:
        raise _refuse("The file is empty.")

    rows = _read_rows(file.filename or "", data)

    # Only a file with no header at all counts as empty here; a header with
    # no rows under it is a valid, empty import.
    if not rows or not any(rows[0]):
        raise _refuse("The file is empty.")

    header = [name.lower() for name in rows[0]]

    # "Description" is read as our "note", and so on, unless the file already
    # has that column under our own name.
    for position, name in enumerate(header):
        alias = COLUMN_ALIASES.get(name)
        if alias is not None and alias not in header:
            header[position] = alias

    missing = [column for column in ALWAYS_REQUIRED if column not in header]
    if missing:
        raise _refuse(
            f"Missing column(s): {', '.join(missing)}. Expected: "
            f"{', '.join(REQUIRED_COLUMNS)} (and optionally "
            f"{', '.join(OPTIONAL_COLUMNS)}). A bank file with just date, "
            "description and amount also works."
        )

    # The columns this file has that every row must fill in, and what was
    # assumed for the ones it does not have.
    required = [column for column in REQUIRED_COLUMNS if column in header]
    notes: list[str] = []
    if "type" not in header:
        notes.append(
            "The file has no type column, so negative amounts were read as "
            "expenses and positive amounts as income."
        )
    if "category" not in header:
        notes.append(
            "The file has no category column, so every row was saved as Other. "
            "Edit a transaction to give it a category."
        )

    data_rows = rows[1:]
    if len(data_rows) > MAX_ROWS:
        raise _refuse(f"The file has more than {MAX_ROWS} rows.")

    goal_ids = {
        name.lower(): goal_id
        for goal_id, name in db.execute(
            text("SELECT id, name FROM savings_goals WHERE user_id = :user_id"),
            {"user_id": user_id},
        ).all()
    }

    good: list[tuple[int, dict]] = []
    errors: list[dict] = []
    # Row number -> the category as the file had it, for rows saved as Other.
    renamed: dict[int, str] = {}

    saw_other_date_format = False

    for row_number, raw in enumerate(data_rows, start=2):
        # A spreadsheet often has blank rows at the bottom; skip them quietly.
        if not any(raw):
            continue

        cells = {
            column: raw[header.index(column)] if header.index(column) < len(raw) else ""
            for column in REQUIRED_COLUMNS + OPTIONAL_COLUMNS
            if column in header
        }
        for column in REQUIRED_COLUMNS + OPTIONAL_COLUMNS:
            cells.setdefault(column, "")

        if cells["date"] and not DATE_PATTERN.match(cells["date"]):
            saw_other_date_format = True

        values, reason = _check_row(cells, goal_ids, user_id, db, required)

        if reason is None:
            good.append((row_number, values))
            typed = clean_category(_unescape(cells["category"]))
            if typed != values["category"]:
                renamed[row_number] = typed
        else:
            errors.append({"row": row_number, "reason": reason})

    # Duplicates: compared with what the user already has, then with the
    # rows above in this same file.
    existing_keys: set[tuple] = set()
    if good:
        existing = db.execute(
            text("""
                SELECT occurred_on, type, category, amount, COALESCE(note, '')
                FROM transactions
                WHERE user_id = :user_id
                  AND occurred_on BETWEEN :first_day AND :last_day
            """),
            {
                "user_id": user_id,
                "first_day": min(v["occurred_on"] for _, v in good),
                "last_day": max(v["occurred_on"] for _, v in good),
            },
        ).all()
        existing_keys = {
            (day, kind, category, Decimal(amount).quantize(Decimal("0.01")), note)
            for day, kind, category, amount, note in existing
        }

    # Every row saved by this upload shares one id, so the whole upload can be
    # taken back with DELETE /transactions/import/{batch} (MS-129).
    batch = uuid4()

    to_save: list[dict] = []
    changed: list[dict] = []
    seen_in_file: dict[tuple, int] = {}

    for row_number, values in good:
        key = _duplicate_key(values)

        if key in existing_keys:
            errors.append({
                "row": row_number,
                "reason": "duplicate of an existing transaction",
            })
        else:
            # Two rows in one file that look the same are both saved (MS-118):
            # two $3.35 bus fares on one day are two real purchases. Only a
            # match with a transaction already in the database is refused,
            # which is what stops the same file being imported twice. The
            # second row is listed under "changed" so it is not silent.
            if key in seen_in_file:
                changed.append({
                    "row": row_number,
                    "change": f"same as row {seen_in_file[key]} in this file, saved anyway",
                })
            else:
                seen_in_file[key] = row_number

            to_save.append({**values, "user_id": user_id, "import_batch": batch})

            if row_number in renamed:
                typed = renamed[row_number]
                why = (
                    f"is not an {values['type'].lower()} category"
                    if typed in ALL_CATEGORIES
                    else "is not on the category list"
                )
                changed.append({
                    "row": row_number,
                    "change": f'category "{typed}" {why}, saved as Other',
                })

    # One database transaction: every good row is saved, or none are.
    if to_save:
        try:
            db.execute(
                text("""
                    INSERT INTO transactions
                        (
                            user_id,
                            type,
                            amount,
                            category,
                            occurred_on,
                            note,
                            payment_method,
                            savings_goal_id,
                            import_batch
                        )
                    VALUES
                        (
                            :user_id,
                            :type,
                            :amount,
                            :category,
                            :occurred_on,
                            :note,
                            :payment_method,
                            :savings_goal_id,
                            :import_batch
                        )
                """),
                to_save,
            )
            db.commit()
        except IntegrityError:
            db.rollback()
            raise _refuse("The rows could not be saved, so nothing was imported.")

    errors.sort(key=lambda error: error["row"])
    changed.sort(key=lambda change: change["row"])

    if saw_other_date_format and to_save:
        notes.append(
            "Dates written like 03/04/2026 were read as month/day/year."
        )

    return {
        "saved": len(to_save),
        "rejected": len(errors),
        "errors": errors,
        "changed": changed,
        "notes": notes,
        # Null when nothing was saved: there is nothing to undo.
        "batch": batch if to_save else None,
    }


# UNDO AN IMPORT (MS-129)
# Removes every transaction one upload saved, in one step, so a wrong file
# does not have to be deleted row by row. Only rows that still carry the
# batch id and belong to this user are removed: another user's batch id, or
# one already undone, answers 404.
@router.delete("/import/{batch}")
def undo_import(
    batch: UUID,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    removed = db.execute(
        text("""
            DELETE FROM transactions
            WHERE user_id = :user_id
              AND import_batch = :batch
            RETURNING id
        """),
        {
            "user_id": user["id"],
            "batch": batch,
        },
    ).all()

    if not removed:
        db.rollback()
        raise HTTPException(status_code=404, detail="Import not found")

    db.commit()

    return {"removed": len(removed)}
