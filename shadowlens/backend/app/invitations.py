"""Invitation links to join an organisation (issue #57).

- An admin creates an invitation with a role, an optional email restriction,
  an expiry (default 7 days) and single or multiple use.
- The link carries a random token in the URL fragment (`/invite#<token>`).
  Browsers never send the fragment to the server, so the token does not end
  up in nginx or uvicorn access logs; the API receives it in the request
  body only. The database stores only its SHA-256 hash.
- Email delivery is out of scope for now: the admin copies the link.
  `deliver()` is the hook to plug an email sender into later.
"""
import datetime
import hashlib
import logging
import os
import secrets

logger = logging.getLogger("uvicorn.error")

DEFAULT_EXPIRY_DAYS = 7
MAX_EXPIRY_DAYS = 30


class InvitationError(Exception):
    """Why an invitation cannot be used. `reason` maps to an HTTP answer."""

    MESSAGES = {
        "invalid": (404, "This invitation link is not valid. Check that you copied all of it."),
        "expired": (410, "This invitation has expired. Ask an organisation admin for a new link."),
        "revoked": (410, "This invitation was revoked. Ask an organisation admin for a new link."),
        "used": (410, "This invitation has already been used. Ask an organisation admin for a new link."),
        "email_mismatch": (403, "This invitation is for a different email address."),
        "already_member": (409, "You are already a member of this organisation."),
        "account_exists": (409, "An account with this email already exists. Sign in to accept the invitation."),
    }

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason
        self.status, self.message = self.MESSAGES[reason]


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.strip().encode("utf-8")).hexdigest()


def now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def normalise_email(email: str | None) -> str | None:
    if email is None:
        return None
    cleaned = email.strip().lower()
    return cleaned or None


def status(invitation: dict, at: datetime.datetime) -> str:
    """pending, revoked, used or expired."""
    if invitation["revoked_at"]:
        return "revoked"
    if invitation["single_use"] and invitation["use_count"] >= 1:
        return "used"
    if datetime.datetime.fromisoformat(invitation["expires_at"]) <= at:
        return "expired"
    return "pending"


def deliver(invitation: dict, token: str) -> bool:
    """Send the invitation by email. Not implemented yet: returns False so the
    admin is told to copy the link. Never log the token."""
    if os.environ.get("SHADOWLENS_INVITATION_EMAILS", "").lower() in ("1", "true", "yes"):
        logger.warning(
            "Invitation emails are enabled but no sender is configured (invitation %s)",
            invitation["id"],
        )
    return False
