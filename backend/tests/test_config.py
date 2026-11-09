"""MS-039: the hosted backend reads which websites may call it from CORS_ORIGINS."""

import pytest
from pydantic import ValidationError

from app.config import Settings


def settings_with(cors_origins):
    return Settings(
        database_url="postgresql://localhost/unused",
        jwt_secret="x" * 32,
        cors_origins=cors_origins,
        # Ignore backend/.env, so a developer's own file can't change the result.
        _env_file=None,
    )


@pytest.mark.parametrize(
    ("configured", "allowed"),
    [
        ("", []),
        ("https://moneysmart-web.onrender.com", ["https://moneysmart-web.onrender.com"]),
        # A pasted trailing slash would never match what the browser sends.
        ("https://moneysmart-web.onrender.com/", ["https://moneysmart-web.onrender.com"]),
        (
            " https://a.example.com , http://localhost:4173,",
            ["https://a.example.com", "http://localhost:4173"],
        ),
    ],
)
def test_cors_origins_are_read_as_a_clean_list(configured, allowed):
    assert settings_with(configured).cors_origin_list == allowed


# MS-063: CORS allows only our own site, so anything that would let other
# websites in, or that could never match a browser, stops the backend starting.
@pytest.mark.parametrize(
    "configured",
    [
        "*",
        "https://*.onrender.com",
        "https://moneysmart-web.onrender.com, *",
        "https://moneysmart-web.onrender.com/budgets",
        "moneysmart-web.onrender.com",
    ],
)
def test_cors_origins_refuse_anything_but_exact_websites(configured):
    with pytest.raises(ValidationError, match="is not a website address"):
        settings_with(configured)
