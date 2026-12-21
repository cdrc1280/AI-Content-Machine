"""Keys the owner puts in .env. They are only read here: never saved, returned or accepted from the browser."""

from enum import StrEnum

from app.shared.config import read_env
from app.shared.errors import StepFailed


class EnvKey(StrEnum):
    """Each value is the variable's name. compose.yaml passes the same names to the containers."""

    PEXELS_API_KEY = "PEXELS_API_KEY"
    PIXABAY_API_KEY = "PIXABAY_API_KEY"
    YOUTUBE_CLIENT_ID = "YOUTUBE_CLIENT_ID"
    YOUTUBE_CLIENT_SECRET = "YOUTUBE_CLIENT_SECRET"  # noqa: S105
    FACEBOOK_APP_ID = "FACEBOOK_APP_ID"
    FACEBOOK_APP_SECRET = "FACEBOOK_APP_SECRET"  # noqa: S105
    FACEBOOK_PAGE_ID = "FACEBOOK_PAGE_ID"
    TIKTOK_CLIENT_KEY = "TIKTOK_CLIENT_KEY"
    TIKTOK_CLIENT_SECRET = "TIKTOK_CLIENT_SECRET"  # noqa: S105
    TIKTOK_REDIRECT_URI = "TIKTOK_REDIRECT_URI"
    TELEGRAM_BOT_TOKEN = "TELEGRAM_BOT_TOKEN"  # noqa: S105


def get_key(name: EnvKey) -> str | None:
    return read_env(name) or None


def require_key(name: EnvKey) -> str:
    value = get_key(name)
    if not value:
        raise StepFailed(f"{name} is missing. Add it to .env, then run: docker compose up -d")
    return value


def keys_set() -> list[EnvKey]:
    return [name for name in EnvKey if get_key(name)]
