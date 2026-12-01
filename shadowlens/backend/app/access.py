"""Authorisation: organisation isolation and admin vs. manager roles (issue #18).

Authentication (#54) says who the user is; this module decides what they may
see and do. Every rule is checked in the backend.

Organisation isolation
    A user only sees transcripts, incidents, trends and reports of the
    organisations they are a member of. Anything else is reported as
    "not found", so the API never confirms that another organisation's
    transcript exists.

Roles (per organisation, from `organisation_memberships.role`)

    | Permission          | admin | manager |
    |---------------------|-------|---------|
    | read_findings       |  yes  |   yes   |  findings, incidents, trends, reports
    | upload              |  yes  |   yes   |
    | read_content        |  yes  |   no    |  raw conversation text
    | delete              |  yes  |   no    |  delete transcripts
    | manage_retention    |  yes  |   no    |  purge, per-user presets
    | manage_organisation |  yes  |   no    |  rename, delete, members (#55)
    | review              |  yes  |   no    |  give review verdicts (#69)

Managers see findings but not raw conversations, following
docs/legal_consent.md (R3). Finer-grained permissions and scoping managers to
their own team come in #59.

API keys (#60)
    A request with an organisation API key runs as that organisation with a
    role that grants nothing by itself: transcripts:read gives read_findings
    and transcripts:write gives upload (SCOPE_PERMISSIONS). Which routes a key
    may call at all is decided in api_keys.KEY_ROUTES.

Active organisation (#55)
    The dashboard sends the organisation the user is working in as the
    `X-Organisation-Id` header. When present, it must be one of the user's
    organisations (403 otherwise) and everything is scoped to it, uploads
    included. Without the header, a user sees all of their organisations.
"""
from fastapi import HTTPException, Request

READ_FINDINGS = "read_findings"
UPLOAD = "upload"
READ_CONTENT = "read_content"
DELETE = "delete"
MANAGE_RETENTION = "manage_retention"
MANAGE_ORGANISATION = "manage_organisation"
REVIEW = "review"

ALL_PERMISSIONS = (
    READ_FINDINGS, UPLOAD, READ_CONTENT, DELETE, MANAGE_RETENTION, MANAGE_ORGANISATION, REVIEW,
)
ROLE_PERMISSIONS = {
    "admin": set(ALL_PERMISSIONS),
    "manager": {READ_FINDINGS, UPLOAD},
}

ACTIVE_ORGANISATION_HEADER = "X-Organisation-Id"


def current_user(request: Request) -> dict:
    """The signed-in user set by auth.require_user, with the active
    organisation from the request header checked against their memberships."""
    user = dict(request.state.user)
    raw = request.headers.get(ACTIVE_ORGANISATION_HEADER)
    if raw is None or raw.strip() == "":
        # An API key always works in its own organisation (#60).
        key_organisation = [m["organisation_id"] for m in user.get("memberships", [])] if user.get("api_key") else []
        user["active_organisation_id"] = key_organisation[0] if key_organisation else None
        return user
    try:
        active = int(raw)
    except ValueError:
        raise HTTPException(400, f"{ACTIVE_ORGANISATION_HEADER} must be an organisation id")
    if active not in roles_by_organisation(user):
        raise HTTPException(403, "You are not a member of this organisation")
    user["active_organisation_id"] = active
    return user


def roles_by_organisation(user: dict) -> dict[int, str]:
    return {m["organisation_id"]: m["role"] for m in user.get("memberships", [])}


def visible_organisation_ids(user: dict) -> set[int]:
    """The active organisation if one was chosen, else all of the user's."""
    active = user.get("active_organisation_id")
    if active is not None:
        return {active}
    return set(roles_by_organisation(user))


# API keys (#60) get permissions from their scopes only, never from a role.
SCOPE_PERMISSIONS = {
    "transcripts:read": {READ_FINDINGS},
    "transcripts:write": {UPLOAD},
}


def can(user: dict, organisation_id: int | None, permission: str) -> bool:
    role = roles_by_organisation(user).get(organisation_id)
    key = user.get("api_key")
    if key is not None:
        return role is not None and any(
            permission in SCOPE_PERMISSIONS.get(scope, set()) for scope in key["scopes"]
        )
    return role is not None and permission in ROLE_PERMISSIONS.get(role, set())


def permissions_for(user: dict, organisation_id: int | None) -> dict[str, bool]:
    return {
        permission: can(user, organisation_id, permission)
        for permission in ALL_PERMISSIONS
    }


def is_admin_anywhere(user: dict) -> bool:
    return "admin" in roles_by_organisation(user).values()


def scope(records: list[dict], user: dict) -> list[dict]:
    """Keep only records belonging to the user's organisations."""
    allowed = visible_organisation_ids(user)
    return [record for record in records if record.get("organisation_id") in allowed]


def require_visible(record: dict | None, user: dict, what: str = "Transcript") -> dict:
    """404 when missing or outside the user's organisations (no existence leak)."""
    if record is None or record.get("organisation_id") not in visible_organisation_ids(user):
        raise HTTPException(404, f"{what} not found")
    return record


def require(user: dict, organisation_id: int | None, permission: str, message: str) -> None:
    if not can(user, organisation_id, permission):
        raise HTTPException(403, message)


def upload_organisation(user: dict, requested: int | None) -> int:
    """Pick the organisation an upload belongs to.

    Users in one organisation upload into it; users in several must choose,
    either with the form field or through the active organisation header.
    """
    if requested is None:
        requested = user.get("active_organisation_id")
    uploadable = sorted(
        organisation_id
        for organisation_id in visible_organisation_ids(user)
        if can(user, organisation_id, UPLOAD)
    )
    if not uploadable:
        raise HTTPException(403, "You are not a member of any organisation, so you cannot upload")
    if requested is None:
        if len(uploadable) > 1:
            raise HTTPException(400, "Choose the organisation to upload into")
        return uploadable[0]
    if requested not in uploadable:
        raise HTTPException(403, "You cannot upload into this organisation")
    return requested


def require_member(user: dict, organisation_id: int) -> str:
    """The user's role in the organisation; 404 if they are not a member, so
    other organisations' existence is never confirmed."""
    role = roles_by_organisation(user).get(organisation_id)
    if role is None:
        raise HTTPException(404, "Organisation not found")
    return role
