from datetime import date, timedelta


def test_goal_progress_uses_contribution_amounts(client, signed_in):
    goal = client.post(
        "/saving-goals",
        headers=signed_in,
        json={
            "name": "Laptop",
            "target_amount": "1000.00",
            "target_date": str(date.today() + timedelta(days=90)),
        },
    )

    assert goal.status_code == 201
    goal = goal.json()

    contribution = client.post(
        "/transactions",
        headers=signed_in,
        json={
            "type": "EXPENSE",
            "amount": "250.00",
            "category": "Savings",
            "occurred_on": str(date.today()),
            "savings_goal_id": goal["id"],
        },
    )

    assert contribution.status_code == 201

    response = client.get(
        f"/saving-goals/{goal['id']}",
        headers=signed_in,
    )

    assert response.status_code == 200

    result = response.json()

    assert float(result["saved_amount"]) == 250.00
    assert float(result["remaining_amount"]) == 750.00
    assert float(result["progress_percent"]) == 25.00