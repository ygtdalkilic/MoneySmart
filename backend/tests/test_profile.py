"""MS-026: a signed-in user changing their own display name.

PATCH /auth/me is the only route that writes to the users table after
sign-up. It finds the row by the id in the token, so the tests below also
check the thing that would matter most if that ever changed: one account
cannot reach another's profile.
"""

import uuid

PASSWORD = "Password123!"


def register(client, email, display_name=None):
    body = {"email": email, "password": PASSWORD}
    if display_name is not None:
        body["display_name"] = display_name

    response = client.post("/auth/register", json=body)
    assert response.status_code == 201, response.text

    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def patch_me(client, headers, body):
    return client.patch("/auth/me", headers=headers, json=body)


def read_me(client, headers):
    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_a_user_can_set_a_display_name_they_never_had(client, fresh_email):
    """Sign-up asks only for email and password, so most accounts start
    without one."""
    headers = register(client, fresh_email)
    assert read_me(client, headers)["display_name"] is None

    response = patch_me(client, headers, {"display_name": "Abhinav"})

    assert response.status_code == 200, response.text
    assert response.json()["display_name"] == "Abhinav"
    assert read_me(client, headers)["display_name"] == "Abhinav"


def test_a_user_can_change_a_display_name_they_already_had(client, fresh_email):
    headers = register(client, fresh_email, display_name="Old Name")

    assert patch_me(client, headers, {"display_name": "New Name"}).status_code == 200
    assert read_me(client, headers)["display_name"] == "New Name"


def test_sending_null_clears_the_name(client, fresh_email):
    """The interface then falls back to the email, as it does for an account
    that never set a name."""
    headers = register(client, fresh_email, display_name="Temporary")

    response = patch_me(client, headers, {"display_name": None})

    assert response.status_code == 200, response.text
    assert response.json()["display_name"] is None


def test_a_name_of_only_spaces_is_no_name(client, fresh_email):
    """Same rule as sign-up, so " " cannot become a name that renders as a
    blank gap in the sidebar."""
    headers = register(client, fresh_email, display_name="Real Name")

    response = patch_me(client, headers, {"display_name": "   "})

    assert response.status_code == 200, response.text
    assert response.json()["display_name"] is None


def test_surrounding_spaces_are_trimmed(client, fresh_email):
    headers = register(client, fresh_email)

    response = patch_me(client, headers, {"display_name": "  Abhinav  "})

    assert response.json()["display_name"] == "Abhinav"


def test_an_empty_body_changes_nothing_rather_than_wiping_the_name(
    client, fresh_email
):
    """"display_name was not sent" and "display_name was sent as null" mean
    different things; only the second one clears it."""
    headers = register(client, fresh_email, display_name="Keep Me")

    response = patch_me(client, headers, {})

    assert response.status_code == 400
    assert response.json()["detail"] == "No fields supplied for update"
    assert read_me(client, headers)["display_name"] == "Keep Me"


def test_a_name_that_is_too_long_is_refused(client, fresh_email):
    """100 characters is the column's limit and sign-up's limit."""
    headers = register(client, fresh_email, display_name="Fine")

    response = patch_me(client, headers, {"display_name": "x" * 101})

    assert response.status_code == 422
    assert read_me(client, headers)["display_name"] == "Fine"


def test_the_email_cannot_be_changed_through_this_route(client, fresh_email):
    """Email is the login identity; changing it would need a confirmation
    step. An unknown field is ignored, so the address must be unchanged."""
    headers = register(client, fresh_email)

    response = patch_me(
        client,
        headers,
        {"display_name": "Abhinav", "email": "someone-else@example.com"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["email"] == fresh_email


def test_changing_a_name_does_not_touch_another_account(client, fresh_email):
    """The row is found by the id in the token, so there is no way to aim
    this route at someone else."""
    mine = register(client, fresh_email, display_name="Mine")
    theirs = register(
        client, f"test-{uuid.uuid4().hex[:12]}@example.com", display_name="Theirs"
    )

    assert patch_me(client, mine, {"display_name": "Changed"}).status_code == 200

    assert read_me(client, theirs)["display_name"] == "Theirs"


def test_changing_a_name_needs_a_signed_in_user(client):
    response = client.patch("/auth/me", json={"display_name": "Nobody"})

    assert response.status_code == 401
