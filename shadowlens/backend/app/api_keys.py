"""Organisation API keys (issue #60).

Other systems call the API with `Authorization: Bearer sl_live_…` instead of a
signed-in session (the ingestion endpoint itself is #61).

- A key is `sl_live_` plus 32 random bytes. It is shown once, when created;
  the database stores only its SHA-256 hash and a short visible prefix.
  Plain keys are never stored, logged or echoed in error messages.
- A key belongs to one organisation and carries scopes:
    transcripts:write  upload (single and bulk), the ingestion API (#61),
                       and read the upload limits
    transcripts:read   list transcripts and read one transcript's findings;
                       never the conversation text (like a manager, R3)
- A key may only call the routes in KEY_ROUTES. Every other route refuses it,
  so a route added later stays closed to keys until it is opened on purpose.
- Each key is rate limited (RATE_LIMIT_PER_MINUTE, in memory per process,
  like the login throttle: with several workers the limit applies per worker).
  A bulk upload counts as one request.
- Uploads through a key get the default retention preset (presets belong to
  users), and their uploader is shown as "API key <name>".
"""
import datetime
import hashlib
import math
import os
import secrets
import time
from collections import defaultdict, deque

from fastapi import HTTPException

from . import db

KEY_PREFIX = "sl_live_"
VISIBLE_RANDOM_CHARS = 6
MAX_NAME_LENGTH = 60
MAX_EXPIRY_DAYS = 365

READ = "transcripts:read"
WRITE = "transcripts:write"
SCOPES = (READ, WRITE)

# (method, route path) -> the scope it needs. Nothing else accepts a key.
KEY_ROUTES = {
    ("POST", "/api/transcripts"): WRITE,
    ("POST", "/api/transcripts/bulk"): WRITE,
    ("POST", "/api/v1/ingest/transcripts"): WRITE,
    ("GET", "/api/upload-limits"): WRITE,
    ("GET", "/api/transcripts"): READ,
    ("GET", "/api/transcripts/{transcript_id}"): READ,
}

LAST_USED_PRECISION_SECONDS = 60

INVALID_KEY = "Invalid or expired API key"
ROUTE_NOT_ALLOWED = "API keys can only upload and read transcripts"


def rate_limit_from_env() -> int:
    try:
        value = int(os.environ.get("SHADOWLENS_API_KEY_RATE_LIMIT", 60))
    except ValueError:
        return 60
    return value if value > 0 else 60


RATE_LIMIT_PER_MINUTE = rate_limit_from_env()


def now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


# --- keys ---------------------------------------------------------------------

def new_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def visible_prefix(key: str) -> str:
    return key[: len(KEY_PREFIX) + VISIBLE_RANDOM_CHARS]


def normalise_scopes(scopes: list[str]) -> list[str]:
    """Known scopes in a fixed order; ValueError for none or an unknown one."""
    unknown = sorted(set(scopes) - set(SCOPES))
    if unknown:
        raise ValueError(f"Unknown scope: {', '.join(unknown)}. Use {' or '.join(SCOPES)}")
    chosen = [scope for scope in SCOPES if scope in scopes]
    if not chosen:
        raise ValueError("Choose at least one scope")
    return chosen


def bearer_key(authorization: str | None) -> str | None:
    """A ShadowLens key from an Authorization header, else None.

    Only `Bearer sl_live_…` counts: a proxy, SSO gateway or HTTP Basic auth in
    front of the dashboard may send its own Authorization header, and that
    must leave cookie sign-in working.
    """
    scheme, _, value = (authorization or "").partition(" ")
    value = value.strip()
    if scheme.lower() != "bearer" or not value.startswith(KEY_PREFIX):
        return None
    return value


def principal(key: dict) -> dict:
    """The request's identity when it carries a key: the key's organisation,
    with a role that has no permissions of its own (see access.can)."""
    return {
        "id": None,
        "email": None,
        "display_name": f"API key {key['name']}",
        "memberships": [{"organisation_id": key["organisation_id"], "role": "api_key"}],
        "api_key": {"id": key["id"], "name": key["name"], "scopes": key["scopes"]},
    }


def authenticate(authorization: str | None, method: str, route_path: str | None) -> dict:
    """Check a key request: valid key, allowed route, scope, rate limit.

    Returns the principal; raises 401 / 403 / 429. The key itself never
    appears in a message.
    """
    key = bearer_key(authorization)
    found = db.find_active_api_key(key_hash(key), now()) if key else None
    if found is None:
        raise HTTPException(401, INVALID_KEY, headers={"WWW-Authenticate": "Bearer"})

    needed = KEY_ROUTES.get((method, route_path or ""))
    if needed is None:
        raise HTTPException(403, ROUTE_NOT_ALLOWED)
    if needed not in found["scopes"]:
        raise HTTPException(403, f"This API key does not have the {needed} scope")

    _check_rate_limit(found["id"])
    # At most one write a minute per key, so busy keys do not contend on SQLite.
    db.touch_api_key(found["id"], now(), not_since=now() - datetime.timedelta(seconds=LAST_USED_PRECISION_SECONDS))
    return principal(found)


# --- rate limit -----------------------------------------------------------------

_WINDOW_SECONDS = 60
_requests: dict[int, deque] = defaultdict(deque)


def reset_rate_limits() -> None:
    _requests.clear()


def _check_rate_limit(key_id: int) -> None:
    moment = time.monotonic()
    recent = _requests[key_id]
    while recent and recent[0] <= moment - _WINDOW_SECONDS:
        recent.popleft()
    if len(recent) >= RATE_LIMIT_PER_MINUTE:
        retry_after = max(1, math.ceil(recent[0] + _WINDOW_SECONDS - moment))
        raise HTTPException(
            429, f"Too many requests for this API key. Try again in {retry_after} s",
            headers={"Retry-After": str(retry_after)},
        )
    recent.append(moment)
