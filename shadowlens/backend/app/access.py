"""Authorisation: organisation isolation and admin vs. manager roles (issue #18).

Authentication (#54) says who the user is; this module decides what they may
see and do. Every rule is checked in the backend.

Organisation isolation
    A user only sees transcripts, incidents, trends and reports of the
    organisations they are a member of. Anything else is reported as
    "not found", so the API never confirms that another organisation's
    transcript exists.

Permissions (issue #59; the readable matrix is docs/permissions.md)
    Admins have every permission. Managers start with MANAGER_DEFAULTS, and
    an admin can switch the GRANTABLE ones on or off for one manager
    (`member_permissions`). Managing the organisation stays admin-only.

    read_findings        findings, levels, trends, Needs attention, Incidents
    export_reports       findings report and per-transcript PDFs
    upload               upload and bulk upload
    read_content         raw conversation text and verdict notes
    review               give review verdicts
    delete               delete transcripts
    all_teams            every team's transcripts, not only their own team's
    manage_members       roles, removing members, invitations, teams of
                         members, their permissions, the access log
    manage_settings      rename, teams, retention, API keys
    manage_organisation  delete the organisation

Team scope (#59)
    Without all_teams, a member sees the transcripts of their team plus the
    ones they uploaded themselves; anything else is "not found", as for
    another organisation. API keys work for the whole organisation.

ROUTE_PERMISSIONS
    Every /api route declares what it needs: a permission, "member" (any
    member of the organisation in the path), "signed_in", "public" or
    "evaluator" (#94). A test fails when a route is missing.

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
EXPORT_REPORTS = "export_reports"
UPLOAD = "upload"
READ_CONTENT = "read_content"
REVIEW = "review"
DELETE = "delete"
ALL_TEAMS = "all_teams"
MANAGE_MEMBERS = "manage_members"
MANAGE_SETTINGS = "manage_settings"
MANAGE_ORGANISATION = "manage_organisation"
# Not an organisation permission: a ShadowLens role (#94, app/evaluators.py).
EVALUATOR = "evaluator"

ALL_PERMISSIONS = (
    READ_FINDINGS, EXPORT_REPORTS, UPLOAD, READ_CONTENT, REVIEW, DELETE, ALL_TEAMS,
    MANAGE_MEMBERS, MANAGE_SETTINGS, MANAGE_ORGANISATION,
)
MANAGER_DEFAULTS = (READ_FINDINGS, EXPORT_REPORTS, UPLOAD)
# What an admin may switch on or off for one manager, in display order.
GRANTABLE = (READ_CONTENT, REVIEW, DELETE, EXPORT_REPORTS, UPLOAD, ALL_TEAMS)

ROLE_PERMISSIONS = {
    "admin": set(ALL_PERMISSIONS),
    "manager": set(MANAGER_DEFAULTS),
}


def effective_permissions(role: str | None, overrides: dict | None = None) -> set[str]:
    """A member's permissions: the role's, with a manager's switches applied."""
    if role == "admin":
        return set(ALL_PERMISSIONS)
    if role != "manager":
        return set()
    granted = set(MANAGER_DEFAULTS)
    for permission, on in (overrides or {}).items():
        if permission not in GRANTABLE:
            continue
        if on:
            granted.add(permission)
        else:
            granted.discard(permission)
    return granted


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


def _membership(user: dict, organisation_id: int | None) -> dict | None:
    for membership in user.get("memberships", []):
        if membership["organisation_id"] == organisation_id:
            return membership
    return None


def can(user: dict, organisation_id: int | None, permission: str) -> bool:
    membership = _membership(user, organisation_id)
    if membership is None:
        return False
    key = user.get("api_key")
    if key is not None:
        return any(permission in SCOPE_PERMISSIONS.get(scope, set()) for scope in key["scopes"])
    return permission in effective_permissions(membership.get("role"), membership.get("overrides"))


def permissions_for(user: dict, organisation_id: int | None) -> dict[str, bool]:
    return {
        permission: can(user, organisation_id, permission)
        for permission in ALL_PERMISSIONS
    }


def is_admin_anywhere(user: dict) -> bool:
    return "admin" in roles_by_organisation(user).values()


def in_reach(record: dict, user: dict) -> bool:
    """Whether the user may see this transcript record at all: one of the
    organisations in view and, without all_teams, their team's or their own."""
    organisation_id = record.get("organisation_id")
    if organisation_id not in visible_organisation_ids(user):
        return False
    # Every read route needs read_findings (ROUTE_PERMISSIONS); checked here
    # so the table stays true if it ever becomes switchable.
    if not can(user, organisation_id, READ_FINDINGS):
        return False
    if user.get("api_key") is not None or can(user, organisation_id, ALL_TEAMS):
        return True
    if user.get("id") is not None and record.get("uploaded_by_user_id") == user["id"]:
        return True
    team_id = (_membership(user, organisation_id) or {}).get("team_id")
    return team_id is not None and record.get("team_id") == team_id


def team_scoped(user: dict, organisation_id: int) -> bool:
    """True for a member limited to their team and their own uploads."""
    return user.get("api_key") is None and not can(user, organisation_id, ALL_TEAMS)


def scope(records: list[dict], user: dict) -> list[dict]:
    """Keep only the records the user may see (organisation and team scope)."""
    return [record for record in records if in_reach(record, user)]


def require_visible(record: dict | None, user: dict, what: str = "Transcript") -> dict:
    """404 when missing or out of reach (no existence leak)."""
    if record is None or not in_reach(record, user):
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
        if visible_organisation_ids(user):
            raise HTTPException(403, "You don't have permission to upload transcripts")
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


def require_permission(user: dict, organisation_id: int, permission: str, message: str) -> str:
    """For routes on one organisation: 404 for non-members, 403 without the permission."""
    role = require_member(user, organisation_id)
    require(user, organisation_id, permission, message)
    return role


def can_anywhere(user: dict, permission: str) -> bool:
    return any(can(user, m["organisation_id"], permission) for m in user.get("memberships", []))


ORG = "/api/organisations/{organisation_id}"
ROUTE_PERMISSIONS = {
    # transcripts
    ("POST", "/api/transcripts"): UPLOAD,
    ("POST", "/api/transcripts/bulk"): UPLOAD,
    ("POST", "/api/v1/ingest/transcripts"): UPLOAD,
    ("GET", "/api/upload-limits"): "signed_in",
    ("GET", "/api/transcripts"): READ_FINDINGS,
    ("GET", "/api/transcripts/{transcript_id}"): READ_FINDINGS,
    ("PUT", "/api/transcripts/{transcript_id}/verdict"): REVIEW,
    ("DELETE", "/api/transcripts/{transcript_id}"): DELETE,
    ("GET", "/api/transcripts/{transcript_id}/report.pdf"): EXPORT_REPORTS,
    ("GET", "/api/reports/findings.pdf"): EXPORT_REPORTS,
    ("GET", "/api/trends/usage-quality"): READ_FINDINGS,
    ("GET", "/api/teams"): "signed_in",
    # organisations
    ("GET", "/api/organisations"): "signed_in",
    ("POST", "/api/organisations"): "signed_in",
    ("GET", ORG): "member",
    ("PATCH", ORG): MANAGE_SETTINGS,
    ("DELETE", ORG): MANAGE_ORGANISATION,
    ("GET", ORG + "/members"): "member",
    ("PUT", ORG + "/members/{member_id}"): MANAGE_MEMBERS,
    ("DELETE", ORG + "/members/{member_id}"): MANAGE_MEMBERS,
    ("PUT", ORG + "/members/{member_id}/team"): MANAGE_MEMBERS,
    ("GET", ORG + "/members/{member_id}/team/preview"): MANAGE_MEMBERS,
    ("GET", ORG + "/members/{member_id}/permissions"): MANAGE_MEMBERS,
    ("PUT", ORG + "/members/{member_id}/permissions"): MANAGE_MEMBERS,
    ("GET", ORG + "/content-views"): MANAGE_MEMBERS,
    ("GET", ORG + "/teams"): "member",
    ("POST", ORG + "/teams"): MANAGE_SETTINGS,
    ("PATCH", ORG + "/teams/{team_id}"): MANAGE_SETTINGS,
    ("DELETE", ORG + "/teams/{team_id}"): MANAGE_SETTINGS,
    ("GET", ORG + "/teams/{team_id}/retention/preview"): MANAGE_SETTINGS,
    ("PUT", ORG + "/teams/{team_id}/retention"): MANAGE_SETTINGS,
    ("GET", ORG + "/retention"): "member",
    ("GET", ORG + "/retention/preview"): MANAGE_SETTINGS,
    ("PUT", ORG + "/retention"): MANAGE_SETTINGS,
    ("POST", ORG + "/invitations"): MANAGE_MEMBERS,
    ("GET", ORG + "/invitations"): MANAGE_MEMBERS,
    ("DELETE", ORG + "/invitations/{invitation_id}"): MANAGE_MEMBERS,
    ("GET", ORG + "/api-keys"): MANAGE_SETTINGS,
    ("POST", ORG + "/api-keys"): MANAGE_SETTINGS,
    ("DELETE", ORG + "/api-keys/{key_id}"): MANAGE_SETTINGS,
    # retention
    ("GET", "/api/retention"): "signed_in",
    ("POST", "/api/retention/purge"): MANAGE_SETTINGS,
    ("PUT", "/api/users/{user_id}/retention"): MANAGE_MEMBERS,
    # evaluation (#94)
    ("GET", "/api/evaluation/options"): EVALUATOR,
    ("GET", "/api/evaluation/plan"): EVALUATOR,
    ("GET", "/api/evaluation/runs"): EVALUATOR,
    ("POST", "/api/evaluation/runs"): EVALUATOR,
    ("GET", "/api/evaluation/runs/{run_id}"): EVALUATOR,
    ("GET", "/api/evaluation/runs/{run_id}/disagreements"): EVALUATOR,
    ("GET", "/api/evaluation/runs/{run_id}/confusion/{field}"): EVALUATOR,
    ("GET", "/api/evaluation/runs/{run_id}/thresholds"): EVALUATOR,
    ("GET", "/api/evaluation/runs/{run_id}/samples/{name}"): EVALUATOR,
    ("GET", "/api/evaluation/compare"): EVALUATOR,
    # invitations and sign-in
    ("POST", "/api/invitations/lookup"): "public",
    ("POST", "/api/invitations/accept"): "signed_in",
    ("POST", "/api/invitations/register"): "public",
    ("POST", "/api/auth/login"): "public",
    ("POST", "/api/auth/logout"): "public",
    ("GET", "/api/auth/me"): "signed_in",
    ("GET", "/api/health"): "public",
}
