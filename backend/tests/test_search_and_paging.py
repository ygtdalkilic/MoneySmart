"""MS-100: search the transaction list, and load it one page at a time.

GET /transactions takes q (text in the note or category), limit (default 50,
more than 200 is lowered to 200) and offset. The export takes q too, but
never pages: the file always holds every matching row.

Each test uses a fresh account, so the seeded data cannot change the result.
"""

import csv
import io
from datetime import date, timedelta

import pytest


def add(client, headers, **overrides):
    fields = {
        "type": "EXPENSE",
        "amount": "10.00",
        "category": "Dining",
        "occurred_on": str(date.today()),
    }
    fields.update(overrides)
    response = client.post("/transactions", headers=headers, json=fields)

    assert response.status_code == 201, response.text

    return response.json()


def listed(client, headers, **params):
    response = client.get("/transactions", headers=headers, params=params)

    assert response.status_code == 200, response.text

    return response.json()


def notes(rows):
    return sorted(row["note"] or "" for row in rows)


@pytest.fixture
def searchable(client, signed_in):
    today = date.today()
    add(client, signed_in, category="Transport", note="Uber to work")
    add(client, signed_in, category="Transport", note="UBER home late")
    add(client, signed_in, category="Dining", note="Coffee",
        occurred_on=str(today - timedelta(days=3)))
    add(client, signed_in, category="Groceries", note=None)
    add(client, signed_in, type="INCOME", category="Salary", amount="2000",
        note="Pay from uber eats job", occurred_on=str(today - timedelta(days=10)))
    return signed_in


# ---------- search ----------

def test_search_finds_the_note_ignoring_capitals(client, searchable):
    assert notes(listed(client, searchable, q="uber")) == [
        "Pay from uber eats job",
        "UBER home late",
        "Uber to work",
    ]


def test_search_finds_the_category_too(client, searchable):
    # The groceries row has no note at all; the category still matches.
    rows = listed(client, searchable, q="grocer")

    assert [row["category"] for row in rows] == ["Groceries"]


def test_search_combines_with_the_other_filters(client, searchable):
    assert notes(listed(client, searchable, q="uber", type="EXPENSE")) == [
        "UBER home late",
        "Uber to work",
    ]
    assert notes(listed(client, searchable, q="uber", category="Salary")) == [
        "Pay from uber eats job",
    ]
    since = str(date.today() - timedelta(days=5))
    assert notes(listed(client, searchable, q="uber", start_date=since)) == [
        "UBER home late",
        "Uber to work",
    ]


def test_a_search_that_matches_nothing_gives_an_empty_list(client, searchable):
    assert listed(client, searchable, q="netflix") == []


def test_a_blank_search_is_the_same_as_no_search(client, searchable):
    assert len(listed(client, searchable, q="   ")) == 5


def test_percent_and_underscore_are_searched_as_plain_text(client, signed_in):
    add(client, signed_in, note="50% off sale")
    add(client, signed_in, note="500 dollars")
    add(client, signed_in, note="file_name")
    add(client, signed_in, note="filename")

    # Without escaping, "50%" would also match "500 dollars", and "_" would
    # match any one character, so "file_name" would also match "filename".
    assert notes(listed(client, signed_in, q="50%")) == ["50% off sale"]
    assert notes(listed(client, signed_in, q="file_name")) == ["file_name"]


def test_a_search_that_looks_like_sql_is_just_text(client, searchable):
    assert listed(client, searchable, q="' OR 1=1 --") == []


def test_a_very_long_search_is_refused(client, signed_in):
    response = client.get("/transactions", headers=signed_in, params={"q": "x" * 101})

    assert response.status_code == 422


def test_search_never_shows_another_users_transactions(client, signed_in, second_user):
    add(client, signed_in, category="Transport", note="Uber mine")
    add(client, second_user, category="Transport", note="Uber theirs")

    assert notes(listed(client, signed_in, q="uber")) == ["Uber mine"]
    assert notes(listed(client, second_user, q="uber")) == ["Uber theirs"]


# ---------- paging ----------

@pytest.fixture
def seven(client, signed_in):
    """Seven expenses, one per day, so the newest-first order is known:
    note "day 0" is today, "day 6" is six days ago."""
    for days_ago in range(7):
        add(client, signed_in, note=f"day {days_ago}",
            occurred_on=str(date.today() - timedelta(days=days_ago)))
    return signed_in


def in_order(rows):
    return [row["note"] for row in rows]


def test_limit_and_offset_walk_through_the_list_without_gaps(client, seven):
    first = listed(client, seven, limit=3)
    second = listed(client, seven, limit=3, offset=3)
    last = listed(client, seven, limit=3, offset=6)

    assert in_order(first) == ["day 0", "day 1", "day 2"]
    assert in_order(second) == ["day 3", "day 4", "day 5"]
    # A page shorter than the limit is how the screen knows it was the last.
    assert in_order(last) == ["day 6"]


def test_an_offset_past_the_end_gives_an_empty_list(client, seven):
    assert listed(client, seven, limit=3, offset=7) == []
    assert listed(client, seven, offset=1000) == []
    assert listed(client, seven, offset=1_000_000) == []


def test_paging_follows_the_search(client, seven):
    # Newest of all, so it would push every page along if the search let it in.
    add(client, seven, note="Lunch")

    assert in_order(listed(client, seven, q="day", limit=2, offset=5)) == [
        "day 5",
        "day 6",
    ]


def test_rows_on_the_same_day_are_not_repeated_or_lost_across_pages(client, signed_in):
    # Same date for all, so only the tie-breakers keep the order stable.
    for n in range(10):
        add(client, signed_in, note=f"same day {n}")

    pages = [listed(client, signed_in, limit=3, offset=start) for start in range(0, 10, 3)]
    ids = [row["id"] for page in pages for row in page]

    assert len(ids) == 10
    assert len(set(ids)) == 10
    assert ids == [row["id"] for row in listed(client, signed_in)]


def test_the_default_page_is_50_rows(client, signed_in):
    for n in range(51):
        add(client, signed_in, note=f"row {n}")

    assert len(listed(client, signed_in)) == 50
    assert len(listed(client, signed_in, offset=50)) == 1


def test_a_limit_above_200_is_lowered_to_200(client, signed_in):
    # Saved in one go through import, which is much faster than 201 POSTs.
    lines = ["date,type,category,amount,note"] + [
        f"{date.today()},EXPENSE,Dining,1.00,bulk {n}" for n in range(201)
    ]
    response = client.post(
        "/transactions/import",
        headers=signed_in,
        files={"file": ("bulk.csv", "\n".join(lines).encode(), "text/csv")},
    )
    assert response.status_code == 200, response.text
    assert response.json()["saved"] == 201

    assert len(listed(client, signed_in, limit=1000)) == 200
    assert len(listed(client, signed_in, limit=200, offset=200)) == 1


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": -5},
        {"limit": "ten"},
        {"offset": -1},
        {"offset": "abc"},
        # Too big for the database: this was a 500 before.
        {"offset": "99999999999999999999"},
        {"offset": 1_000_001},
    ],
    ids=["limit zero", "negative limit", "limit not a number",
         "negative offset", "offset not a number", "offset too big for the database",
         "offset over a million"],
)
def test_bad_paging_values_are_refused(client, signed_in, params):
    response = client.get("/transactions", headers=signed_in, params=params)

    assert response.status_code == 422


def test_paging_never_shows_another_users_transactions(client, signed_in, second_user):
    for n in range(3):
        add(client, signed_in, note=f"mine {n}")
        add(client, second_user, note=f"theirs {n}")

    everything = [
        row["note"]
        for start in range(0, 6, 2)
        for row in listed(client, signed_in, limit=2, offset=start)
    ]

    assert sorted(everything) == ["mine 0", "mine 1", "mine 2"]


# ---------- export ----------

def exported_notes(client, headers, **params):
    response = client.get("/transactions/export", headers=headers, params=params)

    assert response.status_code == 200, response.text

    body = response.content.decode("utf-8-sig")
    return [row["note"] for row in csv.DictReader(io.StringIO(body))]


def test_export_with_a_search_holds_the_same_rows_as_the_list(client, searchable):
    on_screen = [row["note"] or "" for row in listed(client, searchable, q="uber")]

    assert exported_notes(client, searchable, q="uber") == on_screen
    assert len(on_screen) == 3


def test_export_ignores_paging_and_holds_every_row(client, seven):
    every_note = [f"day {n}" for n in range(7)]

    assert exported_notes(client, seven) == every_note
    # limit and offset are not export parameters, so they change nothing.
    assert exported_notes(client, seven, limit=2, offset=3) == every_note


def test_export_search_never_includes_another_users_rows(client, signed_in, second_user):
    add(client, signed_in, note="Uber mine")
    add(client, second_user, note="Uber theirs")

    assert exported_notes(client, signed_in, q="uber") == ["Uber mine"]
