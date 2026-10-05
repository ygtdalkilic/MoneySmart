"""Proves the test setup itself works: the app starts, and it is talking to the
local database. If this fails, every other result in the suite is meaningless."""


def test_health_db_reports_ok(client):
    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
