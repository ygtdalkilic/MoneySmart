"""BR7: when a budget shows OK, WARNING or EXCEEDED.

WARNING starts at the budget's own alert threshold. EXCEEDED starts once the
whole limit is used, so spending exactly the limit is EXCEEDED, not WARNING.
Each case uses a fresh account, so the seeded data cannot change the result.
"""

from datetime import date, timedelta

import pytest

PASSWORD = "Password123!"


@pytest.mark.parametrize(
    ("spent", "expected"),
    [
        ("79.99", "OK"),
        ("80.00", "WARNING"),  # reaches the 80% threshold
        ("99.99", "WARNING"),
        ("100.00", "EXCEEDED"),  # exactly the limit
        ("100.01", "EXCEEDED"),
    ],
)
def test_budget_alert_status_at_each_spending_level(client, fresh_email, spent, expected):
    token = client.post(
        "/auth/register",
        json={"email": fresh_email, "password": PASSWORD},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    today = date.today()

    budget = client.post(
        "/budgets",
        headers=headers,
        json={
            "category": "Dining",
            "amount": "100.00",
            "period_start": str(today),
            "period_end": str(today + timedelta(days=30)),
            "alert_threshold_percent": 80,
        },
    )

    assert budget.status_code == 201

    expense = client.post(
        "/transactions",
        headers=headers,
        json={
            "type": "EXPENSE",
            "amount": spent,
            "category": "Dining",
            "occurred_on": str(today),
        },
    )

    assert expense.status_code == 201

    response = client.get(f"/budgets/{budget.json()['id']}", headers=headers)

    assert response.json()["alert_status"] == expected
