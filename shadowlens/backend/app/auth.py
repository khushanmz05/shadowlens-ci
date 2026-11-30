"""Authentication: password hashing, sessions and the login guard (issue #54).

- Passwords are hashed with scrypt (Python standard library), salted per user,
  and compared in constant time. Plain passwords are never stored or logged.
- A successful login creates a random session token. The browser keeps it in
  an HTTP-only, SameSite=Lax cookie; the database only stores its SHA-256
  hash, so a leaked database does not expose live sessions.
- `require_user` runs on every API route except PUBLIC_PATHS and returns 401
  when there is no valid session. Authorisation (who may see what) is #18.
- A request with `Authorization: Bearer <key>` is authenticated with an
  organisation API key instead (#60, see api_keys.py).
"""
import base64
import datetime
import hashlib
import hmac
import os
import secrets
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from . import api_keys, db

SESSION_COOKIE = "shadowlens_session"
PUBLIC_PATHS = {
    "/api/health", "/api/auth/login", "/api/auth/logout",
    # Invitation links work before the invitee has an account (#57).
    "/api/invitations/lookup", "/api/invitations/register",
}

# scrypt cost parameters (~16 MB memory per hash); stored with each hash so
# they can be raised later without invalidating existing passwords.
_SCRYPT_N, _SCRYPT_R, _SCRYPT_P = 2**14, 8, 1
MIN_PASSWORD_LENGTH = 10


def _positive_int_env(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        return default
    return value if value > 0 else default


SESSION_HOURS = _positive_int_env("SHADOWLENS_SESSION_HOURS", 12)
# Set to true when served over HTTPS so the cookie is never sent in clear text.
COOKIE_SECURE = os.environ.get("SHADOWLENS_COOKIE_SECURE", "false").lower() in ("1", "true", "yes")

MAX_FAILED_LOGINS = 5
FAILED_LOGIN_WINDOW_SECONDS = 15 * 60


# --- passwords -------------------------------------------------------------

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P
    )
    encode = lambda raw: base64.b64encode(raw).decode("ascii")
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${encode(salt)}${encode(digest)}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algorithm, n, r, p, salt, expected = stored.split("$")
        if algorithm != "scrypt":
            return False
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=base64.b64decode(salt),
            n=int(n), r=int(r), p=int(p),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, base64.b64decode(expected))


# Hash compared against when the email is unknown, so a login attempt takes
# the same time whether or not the account exists.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def check_password_strength(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")


# --- sessions --------------------------------------------------------------

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def create_session(user_id: int) -> tuple[str, datetime.datetime]:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(
        hours=SESSION_HOURS
    )
    db.create_session(_token_hash(token), user_id, expires_at)
    return token, expires_at


def user_for_token(token: str | None) -> dict | None:
    if not token:
        return None
    return db.get_session_user(_token_hash(token), datetime.datetime.now(datetime.timezone.utc))


def end_session(token: str | None) -> None:
    if token:
        db.delete_session(_token_hash(token))


# --- failed-login throttling -----------------------------------------------

_failed_logins: dict[str, deque] = defaultdict(deque)


def _throttle_key(email: str, client_ip: str) -> str:
    return f"{email.strip().lower()}|{client_ip}"


def _recent_failures(key: str) -> deque:
    attempts = _failed_logins[key]
    cutoff = time.monotonic() - FAILED_LOGIN_WINDOW_SECONDS
    while attempts and attempts[0] < cutoff:
        attempts.popleft()
    return attempts


def is_throttled(email: str, client_ip: str) -> bool:
    return len(_recent_failures(_throttle_key(email, client_ip))) >= MAX_FAILED_LOGINS


def record_failure(email: str, client_ip: str) -> None:
    _recent_failures(_throttle_key(email, client_ip)).append(time.monotonic())


def clear_failures(email: str, client_ip: str) -> None:
    _failed_logins.pop(_throttle_key(email, client_ip), None)


def authenticate(email: str, password: str) -> dict | None:
    """Return the user for valid credentials, else None (same cost either way)."""
    user = db.get_user_credentials(email)
    stored = user["password_hash"] if user else None
    valid = verify_password(password, stored or _DUMMY_HASH)
    if not user or not stored or not valid:
        return None
    return db.get_user_profile(user["id"])


# --- request guard ---------------------------------------------------------

def require_user(request: Request) -> dict | None:
    """App-wide dependency: 401 unless the request carries a valid session."""
    if request.url.path in PUBLIC_PATHS:
        return None
    authorization = request.headers.get("Authorization")
    if api_keys.bearer_key(authorization) is not None:
        # An API key (#60): the session cookie is ignored, and only the
        # routes and scopes the key allows are open.
        route = request.scope.get("route")
        user = api_keys.authenticate(authorization, request.method, getattr(route, "path", None))
        request.state.user = user
        return user
    user = user_for_token(request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise HTTPException(401, "Not signed in")
    request.state.user = user
    return user
