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

Managers see findings but not raw conversations, following
docs/legal_consent.md (R3). Finer-grained permissions and scoping managers to
their own team come in #59.
"""
from fastapi import HTTPException, Request

READ_FINDINGS = "read_findings"
UPLOAD = "upload"
READ_CONTENT = "read_content"
DELETE = "delete"
MANAGE_RETENTION = "manage_retention"

ROLE_PERMISSIONS = {
    "admin": {READ_FINDINGS, UPLOAD, READ_CONTENT, DELETE, MANAGE_RETENTION},
    "manager": {READ_FINDINGS, UPLOAD},
}


def current_user(request: Request) -> dict:
    """The signed-in user set by auth.require_user."""
    return request.state.user


def roles_by_organisation(user: dict) -> dict[int, str]:
    return {m["organisation_id"]: m["role"] for m in user.get("memberships", [])}


def visible_organisation_ids(user: dict) -> set[int]:
    return set(roles_by_organisation(user))


def can(user: dict, organisation_id: int | None, permission: str) -> bool:
    role = roles_by_organisation(user).get(organisation_id)
    return role is not None and permission in ROLE_PERMISSIONS.get(role, set())


def permissions_for(user: dict, organisation_id: int | None) -> dict[str, bool]:
    return {
        permission: can(user, organisation_id, permission)
        for permission in (READ_FINDINGS, UPLOAD, READ_CONTENT, DELETE, MANAGE_RETENTION)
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

    Users in one organisation upload into it; users in several must choose.
    Organisation switching proper comes with #55.
    """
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
