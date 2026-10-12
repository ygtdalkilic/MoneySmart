from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from backend/.env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str

    # Signs login tokens. Required on purpose: a default secret would let
    # anyone who reads this repo forge a token for any user.
    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = Field(default=60, gt=0)

    # Websites allowed to call this backend from the browser, comma-separated,
    # e.g. "https://moneysmart-web.onrender.com". Only needed when the frontend
    # is hosted at a different address from the backend. Locally the Vite dev
    # server forwards /api to the backend, so this stays empty.
    cors_origins: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        # A browser sends its origin without a trailing slash, so a pasted
        # "https://site.com/" would otherwise never match.
        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
