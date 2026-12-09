"""Lock the API to your own Telegram account when the app runs as a Telegram Mini App.

Settings come from environment variables or from a `telegram.env` file next to this script:
    TELEGRAM_BOT_TOKEN=123456:ABC...        (from @BotFather)
    ALLOWED_TELEGRAM_IDS=123456789          (your numeric Telegram user id; comma-separated for more)

If TELEGRAM_BOT_TOKEN is not set, Telegram mode is off and the app works as before (local only).
Requests that come straight from this computer (not through a tunnel) are always allowed.

Telegram signs the Mini App's `initData`; we check that signature as described in
https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
from pathlib import Path
from urllib.parse import parse_qsl

ENV_FILE = Path(__file__).resolve().parent / "telegram.env"
MAX_AGE_SECONDS = 24 * 3600
TUNNEL_HEADERS = ("cf-connecting-ip", "x-forwarded-for", "x-real-ip", "forwarded", "ngrok-trace-id")


def _load_env_file() -> None:
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file()
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
ALLOWED_IDS = {int(x) for x in os.environ.get("ALLOWED_TELEGRAM_IDS", "").replace(" ", "").split(",") if x}
ENABLED = bool(BOT_TOKEN)


def verify_init_data(init_data: str) -> dict | None:
    """Return the Telegram user dict if init_data is genuine, fresh and allowed, else None."""
    if not init_data or not BOT_TOKEN:
        return None
    fields = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = fields.pop("hash", "")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        return None
    if time.time() - int(fields.get("auth_date", "0")) > MAX_AGE_SECONDS:
        return None
    try:
        user = json.loads(fields.get("user", "{}"))
    except json.JSONDecodeError:
        return None
    if ALLOWED_IDS and user.get("id") not in ALLOWED_IDS:
        return None
    return user


def is_local_request(client_host: str | None, headers) -> bool:
    """True for requests made directly on this computer, not relayed through a tunnel."""
    if client_host not in ("127.0.0.1", "::1", "localhost"):
        return False
    return not any(h in headers for h in TUNNEL_HEADERS)
