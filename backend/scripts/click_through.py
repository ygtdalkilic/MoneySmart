"""MS-050: walk the whole app the way a new user does, against any address.

    cd backend
    python scripts/click_through.py                              # local backend
    python scripts/click_through.py https://moneysmart-api.onrender.com

It signs up a brand-new account and then does, in order, everything the demo
shows: import a file, add and edit a transaction, set a budget and push it to a
warning, create a saving goal and contribute to it, add a bill and pay it, read
the spending summary
and the estimate, export a CSV, and confirm a second account cannot see any of
it. Every step prints PASS or FAIL with what came back, and one failure does
not stop the rest, so a single run lists every problem instead of only the
first - which is the point: "every step works or has a bug reported".

The account it creates is a throwaway (clickthrough-<random>@example.com) and
is left behind; there is no delete-account endpoint yet. On the hosted app that
means a few spare rows, which is why this is run against the Dev branch or
locally, not against production, unless you are deliberately checking the live
site before a demo.

Exits 0 when every step passed, 1 otherwise.
"""

import sys
import uuid
from datetime import date, timedelta

import httpx

DEFAULT_URL = "http://127.0.0.1:8000"
PASSWORD = "Password123!"

TODAY = date.today()
# The API refuses expenses dated in the future, so everything is today or
# earlier, and the budget period is this whole month.
MONTH_START = TODAY.replace(day=1)
NEXT_MONTH = (MONTH_START + timedelta(days=32)).replace(day=1)
MONTH_END = NEXT_MONTH - timedelta(days=1)


class Walkthrough:
    def __init__(self, base_url: str):
        self.base = base_url.rstrip("/")
        # A sleeping free Render service takes about a minute to wake up.
        self.http = httpx.Client(base_url=self.base, timeout=90.0)
        self.token = None
        self.results = []

    # --- plumbing ---------------------------------------------------------

    def headers(self, token=None):
        token = token or self.token
        return {"Authorization": f"Bearer {token}"} if token else {}

    def step(self, name, fn):
        """Runs one step, records the outcome, and never raises."""
        try:
            detail = fn()
        except AssertionError as exc:
            self.results.append((name, False, str(exc)))
            print(f"  FAIL  {name}\n          {exc}")
            return None
        except httpx.HTTPError as exc:
            self.results.append((name, False, f"could not reach the backend: {exc}"))
            print(f"  FAIL  {name}\n          could not reach the backend: {exc}")
            return None

        note = detail if isinstance(detail, str) else ""
        self.results.append((name, True, note))
        print(f"  PASS  {name}" + (f"  -  {note}" if note else ""))
        return detail

    def expect(self, response, status, what):
        assert response.status_code == status, (
            f"{what}: expected {status}, got {response.status_code} - "
            f"{response.text[:300]}"
        )
        return response

    # --- the walk ---------------------------------------------------------

    def run(self):
        print(f"\nClick-through against {self.base}\n")

        print("Signing up")
        email = f"clickthrough-{uuid.uuid4().hex[:10]}@example.com"
        self.step("the API answers", self.api_is_up)
        self.step("the database is reachable", self.database_is_up)
        self.step("a new account can sign up", lambda: self.sign_up(email))
        self.step("the token identifies the new user", lambda: self.whoami(email))
        self.step("a request without a token is refused", self.no_token_is_refused)
        self.step("the display name can be changed", self.change_display_name)

        print("\nTransactions")
        self.step("a CSV file imports", self.import_a_file)
        self.step("the imported rows are listed", self.imported_rows_are_listed)
        transaction = self.step("a transaction can be added by hand", self.add_transaction)
        if transaction:
            self.step("a transaction can be edited", lambda: self.edit_transaction(transaction))
            self.step("a transaction can be deleted", lambda: self.delete_transaction(transaction))
        self.step("the filtered list exports as CSV", self.export_csv)

        print("\nBudgets and warnings")
        budget = self.step("a budget can be set", self.add_budget)
        if budget:
            self.step("spending moves it past its threshold", lambda: self.push_to_warning(budget))
            self.step("it appears in the warnings list", lambda: self.appears_in_warnings(budget))

        print("\nSaving goals")
        goal = self.step("a saving goal can be created", self.add_goal)
        if goal:
            self.step("a contribution counts toward it", lambda: self.contribute(goal))

        print("\nBills")
        bill = self.step("a bill can be added", self.add_bill)
        if bill:
            self.step(
                "paying it records a transaction and moves the due date",
                lambda: self.pay_bill(bill),
            )

        print("\nSummary")
        self.step("the spending summary answers", self.spending_summary)
        self.step("the next-month estimate answers", self.spending_estimate)

        print("\nTwo-user safety")
        self.step("a second account sees none of this", self.second_user_is_separate)

        return self.report()

    # --- steps ------------------------------------------------------------

    def api_is_up(self):
        response = self.expect(self.http.get("/"), 200, "GET /")
        return response.json().get("message", "")

    def database_is_up(self):
        response = self.http.get("/health/db")
        assert response.status_code == 200, (
            f"GET /health/db answered {response.status_code}. A 503 means the "
            f"backend cannot reach the database - {response.text[:200]}"
        )
        return "connected"

    def sign_up(self, email):
        response = self.expect(
            self.http.post(
                "/auth/register",
                json={"email": email, "password": PASSWORD, "display_name": "Click Through"},
            ),
            201,
            "POST /auth/register",
        )
        body = response.json()
        assert body.get("access_token"), "register did not return an access_token"
        self.token = body["access_token"]
        return email

    def whoami(self, email):
        response = self.expect(
            self.http.get("/auth/me", headers=self.headers()), 200, "GET /auth/me"
        )
        assert response.json()["email"] == email, (
            f"/auth/me returned {response.json()['email']}, expected {email}"
        )
        return "the token is read back as the right user"

    def change_display_name(self):
        response = self.expect(
            self.http.patch(
                "/auth/me",
                headers=self.headers(),
                json={"display_name": "Renamed By Click Through"},
            ),
            200,
            "PATCH /auth/me",
        )
        assert response.json()["display_name"] == "Renamed By Click Through", (
            f"the new name did not stick: {response.json()['display_name']!r}"
        )
        # It has to survive a reread, not just come back in the reply.
        again = self.expect(
            self.http.get("/auth/me", headers=self.headers()), 200, "GET /auth/me"
        )
        assert again.json()["display_name"] == "Renamed By Click Through", (
            "the name was returned but not saved"
        )
        return "saved and read back"

    def no_token_is_refused(self):
        response = self.http.get("/transactions")
        assert response.status_code == 401, (
            f"GET /transactions without a token answered {response.status_code}, "
            f"expected 401. Signed-out visitors must not reach anyone's data."
        )
        return "401 as expected"

    def import_a_file(self):
        # Built here rather than read from docs/import-samples, so the dates
        # are always in this month no matter when this is run.
        rows = [
            "date,type,category,amount,payment_method,saving_goal,note",
            f"{MONTH_START},INCOME,Salary,2500.00,Bank Transfer,,Monthly pay",
            f"{self.day(2)},EXPENSE,Groceries,64.30,Debit,,Weekly shop",
            f"{self.day(3)},EXPENSE,Dining,18.40,Credit Card,,Lunch",
            f"{self.day(4)},EXPENSE,Transport,35.00,Credit Card,,Rideshare",
            f"{self.day(5)},EXPENSE,Utilities,82.15,Bank Transfer,,Electricity",
        ]
        csv = ("\n".join(rows) + "\n").encode()

        response = self.expect(
            self.http.post(
                "/transactions/import",
                headers=self.headers(),
                files={"file": ("click-through.csv", csv, "text/csv")},
            ),
            200,
            "POST /transactions/import",
        )
        body = response.json()
        assert body["saved"] == 5, (
            f"expected 5 rows saved, got {body['saved']} saved and "
            f"{body['rejected']} refused: {body.get('errors')}"
        )
        return f"{body['saved']} rows saved, {body['rejected']} refused"

    def imported_rows_are_listed(self):
        response = self.expect(
            self.http.get("/transactions", headers=self.headers()),
            200,
            "GET /transactions",
        )
        rows = response.json()
        assert len(rows) == 5, f"expected the 5 imported rows, got {len(rows)}"
        return f"{len(rows)} transactions"

    def add_transaction(self):
        response = self.expect(
            self.http.post(
                "/transactions",
                headers=self.headers(),
                json={
                    "type": "EXPENSE",
                    "amount": "12.50",
                    "category": "Dining",
                    "occurred_on": str(TODAY),
                    "note": "Added by the click-through",
                },
            ),
            201,
            "POST /transactions",
        )
        return response.json()

    def edit_transaction(self, transaction):
        response = self.expect(
            self.http.patch(
                f"/transactions/{transaction['id']}",
                headers=self.headers(),
                json={"amount": "15.75"},
            ),
            200,
            "PATCH /transactions/{id}",
        )
        assert float(response.json()["amount"]) == 15.75, (
            f"the edit did not stick: {response.json()['amount']}"
        )
        return "amount changed to $15.75"

    def delete_transaction(self, transaction):
        self.expect(
            self.http.delete(
                f"/transactions/{transaction['id']}", headers=self.headers()
            ),
            204,
            "DELETE /transactions/{id}",
        )
        gone = self.http.get(
            f"/transactions/{transaction['id']}", headers=self.headers()
        )
        assert gone.status_code == 404, (
            f"the deleted transaction still answers {gone.status_code}"
        )
        return "deleted, and gone afterwards"

    def export_csv(self):
        response = self.expect(
            self.http.get("/transactions/export", headers=self.headers()),
            200,
            "GET /transactions/export",
        )
        disposition = response.headers.get("content-disposition", "")
        assert "attachment" in disposition, (
            f"the export is missing its Content-Disposition header, so the "
            f"browser would show it instead of saving it: {disposition!r}"
        )
        lines = response.text.strip().splitlines()
        return f"{len(lines) - 1} rows plus a header"

    def add_budget(self):
        response = self.expect(
            self.http.post(
                "/budgets",
                headers=self.headers(),
                json={
                    "category": "Dining",
                    "amount": "100.00",
                    "period_start": str(MONTH_START),
                    "period_end": str(MONTH_END),
                    "alert_threshold_percent": 80,
                },
            ),
            201,
            "POST /budgets",
        )
        body = response.json()
        assert body["alert_status"] == "OK", (
            f"a new budget with $18.40 of $100 spent should be OK, "
            f"got {body['alert_status']}"
        )
        return body

    def push_to_warning(self, budget):
        # $18.40 was imported; $70 more makes $88.40 of $100, past 80%.
        self.expect(
            self.http.post(
                "/transactions",
                headers=self.headers(),
                json={
                    "type": "EXPENSE",
                    "amount": "70.00",
                    "category": "Dining",
                    "occurred_on": str(TODAY),
                },
            ),
            201,
            "POST /transactions (to cross the threshold)",
        )
        response = self.expect(
            self.http.get(f"/budgets/{budget['id']}", headers=self.headers()),
            200,
            "GET /budgets/{id}",
        )
        body = response.json()
        assert body["alert_status"] == "WARNING", (
            f"$88.40 of a $100 budget that warns at 80% should be WARNING, "
            f"got {body['alert_status']} at {body['spent_percent']}%"
        )
        return f"{body['spent_percent']}% used, status WARNING"

    def appears_in_warnings(self, budget):
        response = self.expect(
            self.http.get(
                "/budgets/warnings",
                headers=self.headers(),
                params={"active_on": str(TODAY)},
            ),
            200,
            "GET /budgets/warnings",
        )
        categories = [b["category"] for b in response.json()]
        assert "Dining" in categories, (
            f"the Dining budget is past its threshold but the warnings list "
            f"shows {categories}"
        )
        return f"{len(categories)} warning(s): {', '.join(categories)}"

    def add_goal(self):
        response = self.expect(
            self.http.post(
                "/saving-goals",
                headers=self.headers(),
                json={
                    "name": "Click-through goal",
                    "target_amount": "500.00",
                    "target_date": str(TODAY + timedelta(days=180)),
                },
            ),
            201,
            "POST /saving-goals",
        )
        return response.json()

    def contribute(self, goal):
        self.expect(
            self.http.post(
                "/transactions",
                headers=self.headers(),
                json={
                    "type": "EXPENSE",
                    "amount": "125.00",
                    "category": "Savings",
                    "occurred_on": str(TODAY),
                    "savings_goal_id": goal["id"],
                },
            ),
            201,
            "POST /transactions (a contribution)",
        )
        response = self.expect(
            self.http.get(f"/saving-goals/{goal['id']}", headers=self.headers()),
            200,
            "GET /saving-goals/{id}",
        )
        body = response.json()
        assert float(body["saved_amount"]) == 125.00, (
            f"the $125 contribution did not count: saved_amount is "
            f"{body['saved_amount']}"
        )
        return f"{body['progress_percent']}% of the $500 target"

    def add_bill(self):
        # Due yesterday, so it starts out overdue.
        response = self.expect(
            self.http.post(
                "/bills",
                headers=self.headers(),
                json={
                    "name": "Click-through phone plan",
                    "amount": "55.00",
                    "category": "Utilities",
                    "frequency": "MONTHLY",
                    "next_due_on": str(TODAY - timedelta(days=1)),
                },
            ),
            201,
            "POST /bills",
        )
        body = response.json()
        assert body["status"] == "OVERDUE", (
            f"a bill due yesterday should be OVERDUE, got {body['status']}"
        )
        return body

    def pay_bill(self, bill):
        response = self.expect(
            self.http.post(f"/bills/{bill['id']}/pay", headers=self.headers()),
            200,
            "POST /bills/{id}/pay",
        )
        body = response.json()
        assert body["bill"]["next_due_on"] > bill["next_due_on"], (
            f"the due date did not move: still {body['bill']['next_due_on']}"
        )
        transaction = self.expect(
            self.http.get(
                f"/transactions/{body['transaction']['id']}", headers=self.headers()
            ),
            200,
            "GET /transactions/{id} (the payment)",
        ).json()
        assert transaction["note"] == "Bill: Click-through phone plan", (
            f"the payment is not the bill's transaction: {transaction}"
        )
        return (
            f"saved as a transaction on {transaction['occurred_on']}, "
            f"next due {body['bill']['next_due_on']}"
        )

    def spending_summary(self):
        response = self.http.get("/spending-summary", headers=self.headers())
        assert response.status_code == 200, (
            f"GET /spending-summary answered {response.status_code}. A 503 "
            f"means the summary is down - {response.text[:200]}"
        )
        body = response.json()
        # A brand-new account has no previous month, so `available` is false
        # and the screen says "No summary yet". Both answers are correct here;
        # what matters is that it answers at all.
        if body["available"]:
            return body["summary"]
        return "no previous month to compare against yet (expected for a new account)"

    def spending_estimate(self):
        response = self.http.get("/spending-summary/estimate", headers=self.headers())
        assert response.status_code == 200, (
            f"GET /spending-summary/estimate answered {response.status_code} - "
            f"{response.text[:200]}"
        )
        body = response.json()
        if body["available"]:
            return f"{len(body['categories'])} categories estimated"
        return "not enough history yet (expected for a new account)"

    def second_user_is_separate(self):
        other = self.http.post(
            "/auth/register",
            json={
                "email": f"clickthrough-other-{uuid.uuid4().hex[:8]}@example.com",
                "password": PASSWORD,
            },
        )
        self.expect(other, 201, "POST /auth/register (second account)")
        other_token = other.json()["access_token"]

        for path in ["/transactions", "/budgets", "/saving-goals", "/budgets/warnings", "/bills"]:
            response = self.expect(
                self.http.get(path, headers=self.headers(other_token)),
                200,
                f"GET {path} as the second user",
            )
            assert response.json() == [], (
                f"the second account can see the first account's data at "
                f"{path}: {response.text[:200]}"
            )
        return "the second account sees nothing of the first's"

    # --- helpers ----------------------------------------------------------

    def day(self, day_of_month):
        """A day in this month that is not in the future."""
        return min(MONTH_START.replace(day=day_of_month), TODAY)

    def report(self):
        failed = [(name, note) for name, ok, note in self.results if not ok]
        passed = len(self.results) - len(failed)

        print(f"\n{'-' * 62}")
        print(f"{passed} of {len(self.results)} steps passed.")

        if failed:
            print("\nBugs to report:")
            for name, note in failed:
                print(f"  * {name}\n      {note}")
            print(
                "\nOpen an issue for each one, with the address this ran "
                "against and the text above."
            )
        else:
            print("The full click-through works end to end.")
        print(f"{'-' * 62}\n")

        return 1 if failed else 0


def main():
    base_url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_URL
    walkthrough = Walkthrough(base_url)
    try:
        raise SystemExit(walkthrough.run())
    finally:
        walkthrough.http.close()


if __name__ == "__main__":
    main()
