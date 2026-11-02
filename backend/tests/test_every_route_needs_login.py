"""MS-041: every feature uses the real signed-in person.

Finished when "the 'always Alex' code is gone; every feature uses the real
logged-in person". The routes read the user from the login token
(CurrentUser in app/security.py), never from the request. These tests check
that for every route the app has, so a route added later that forgets the check
fails here without anyone having to list it.

The routes are read from the app's OpenAPI description, the same list /docs
shows. It is FastAPI's public description of the API, so this keeps working
when FastAPI changes how it stores routes internally.
"""

import uuid

import pytest

from app.main import app

# The only routes anyone may call without signing in.
PUBLIC = {
    ("GET", "/"),
    ("GET", "/health/db"),
    ("POST", "/auth/register"),
    ("POST", "/auth/login"),
}

SCHEMA = app.openapi()

ROUTES = [
    (method.upper(), path, operation)
    for path, operations in SCHEMA["paths"].items()
    for method, operation in operations.items()
]

PROTECTED = [route for route in ROUTES if route[:2] not in PUBLIC]


def route_id(route):
    return f"{route[0]} {route[1]}"


def test_the_public_list_only_names_routes_that_exist():
    assert PUBLIC <= {(method, path) for method, path, _ in ROUTES}


@pytest.mark.parametrize("route", PROTECTED, ids=route_id)
def test_the_route_refuses_a_request_without_a_login(client, route):
    method, path, operation = route
    # Any id will do: the login check runs before the row is looked up.
    path_ids = {
        param["name"]: uuid.uuid4()
        for param in operation.get("parameters", [])
        if param["in"] == "path"
    }

    response = client.request(method, path.format(**path_ids))

    assert response.status_code == 401, f"{method} {path} answered without a login"
    assert response.json()["detail"] == "Not signed in"


def _schema_fields(schema):
    """Property names of a body schema, following a $ref to its definition."""
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        schema = SCHEMA["components"]["schemas"][name]
    return set(schema.get("properties", {}))


def names_a_request_can_send(operation):
    """Every path, query, header, cookie and body field name the route reads."""
    names = {param["name"] for param in operation.get("parameters", [])}
    for content in operation.get("requestBody", {}).get("content", {}).values():
        names |= _schema_fields(content["schema"])
    return names


@pytest.mark.parametrize("route", ROUTES, ids=route_id)
def test_no_route_lets_the_request_say_who_the_user_is(route):
    assert "user_id" not in names_a_request_can_send(route[2])


def test_the_body_check_would_notice_a_user_id():
    # Guards the test above: it must look inside request bodies, or it would
    # pass for every route without checking anything.
    create = SCHEMA["paths"]["/transactions"]["post"]

    assert {"type", "amount", "category"} <= names_a_request_can_send(create)
