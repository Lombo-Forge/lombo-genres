"""Settings, read once from environment variables (see .env.example).

Every setting has a LOMBO_GENRES_ prefix so it never collides with another container's variables.
A bad value stops the app at start-up with a message that names the variable.
"""

from dataclasses import dataclass
from urllib.parse import urlparse

PREFIX = "LOMBO_GENRES_"
MODES = ("preview", "on", "off", "remove")


class ConfigError(Exception):
    """A setting is missing or invalid. The message says which one and what to do."""


@dataclass(frozen=True)
class Config:
    jellyfin_url: str
    jellyfin_api_key: str
    mode: str
    min_items: int
    max_genres: int
    max_new: int
    interval_seconds: int
    state_file: str
    webhook_url: str | None


def _mode(value: str) -> str:
    """preview | on | off | remove. true/false words are accepted for on/off; anything else is an error."""
    word = value.strip().lower() or "preview"
    word = {"1": "on", "true": "on", "yes": "on", "0": "off", "false": "off", "no": "off"}.get(word, word)
    if word not in MODES:
        raise ConfigError(f"{PREFIX}MODE must be one of preview, on, off, remove (got {value!r})")
    return word


def from_env(env: dict[str, str]) -> Config:
    def get(name: str, default: str = "") -> str:
        return (env.get(PREFIX + name) or default).strip()

    def whole(name: str, default: int, least: int) -> int:
        try:
            n = int(get(name, str(default)))
        except ValueError:
            raise ConfigError(f"{PREFIX}{name} must be a whole number") from None
        if n < least:
            raise ConfigError(f"{PREFIX}{name} must be at least {least}")
        return n

    url = get("JELLYFIN_URL").rstrip("/")
    if urlparse(url).scheme not in {"http", "https"} or not urlparse(url).netloc:
        raise ConfigError(f"{PREFIX}JELLYFIN_URL must be a full URL such as http://jellyfin:8096 (got {url!r})")

    key = get("JELLYFIN_API_KEY")
    if not key or key == "changeme":
        raise ConfigError(f"{PREFIX}JELLYFIN_API_KEY is not set. Create one in Jellyfin: Dashboard > API Keys.")

    webhook = get("WEBHOOK_URL") or None
    if webhook and urlparse(webhook).scheme not in {"http", "https"}:
        raise ConfigError(f"{PREFIX}WEBHOOK_URL must start with http:// or https:// (or be empty)")

    state_file = get("STATE_FILE", "/data/state.json")

    # Safe by default: preview changes nothing until the person sets MODE=on.
    return Config(
        url,
        key,
        _mode(get("MODE", "preview")),
        whole("MIN_ITEMS", 3, 1),
        whole("MAX", 40, 1),
        whole("MAX_NEW", 25, 1),
        whole("INTERVAL_SECONDS", 43200, 60),
        state_file,
        webhook,
    )
