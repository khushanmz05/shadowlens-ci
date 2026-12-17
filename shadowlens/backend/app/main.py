import asyncio
import datetime
import json
import logging
import sqlite3
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv

# Load backend/.env before importing app modules: validation and retention
# read their settings from the environment at import time.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from fastapi import Depends, FastAPI, UploadFile, File, Form, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, ValidationError, field_validator, model_validator
from starlette.concurrency import run_in_threadpool

from . import (
    access, auth, db, classify, parsers, usage_metrics, trends, filters, validation,
    retention, report_pdf, invitations, api_keys, classifier_version,
)
from .evaluation import api as evaluation_api

# uvicorn.error is the logger uvicorn prints, so purge results show in the logs.
logger = logging.getLogger("uvicorn.error")

# Every route requires a signed-in user except auth.PUBLIC_PATHS (issue #54),
# so new endpoints are protected by default.
app = FastAPI(title="ShadowLens API", dependencies=[Depends(auth.require_user)])

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(evaluation_api.router)


@app.on_event("startup")
def startup():
    # An unknown SHADOWLENS_CLASSIFIER_VERSION or an edited prompt stops the
    # backend here rather than classifying with something unexpected (#92).
    version = classifier_version.check_at_start_up()
    logger.info("Classifier version %s (%s)", version.name, version.id)
    db.init_db()
    db.backfill_usage_metrics(
        usage_metrics.calculate_usage_metrics,
        # Detects from the stored text, which for an export is already flattened.
        parsers.parse_stored_entries,
    )


async def _retention_loop():
    """Apply the retention policy at startup, then every purge interval."""
    while True:
        try:
            started = retention.now()
            result = await asyncio.to_thread(db.purge_expired, started)
            logger.info("Retention purge: %s", result)
        except Exception:
            logger.exception("Retention purge failed")
        try:
            # The next run is this one plus the interval, shown on the
            # Organisation page (#58). Recorded even after a failed run.
            await asyncio.to_thread(db.record_scheduled_purge, started)
        except Exception:
            logger.exception("Could not record the purge time")
        await asyncio.sleep(retention.PURGE_INTERVAL_HOURS * 3600)


_retention_task: asyncio.Task | None = None


@app.on_event("startup")
async def start_retention_schedule():
    global _retention_task
    _retention_task = asyncio.create_task(_retention_loop())


@app.on_event("shutdown")
async def stop_retention_schedule():
    if _retention_task is not None:
        _retention_task.cancel()



async def _process_transcript_upload(
    file: UploadFile, organisation_id: int, user_id: int | None, api_key_id: int | None = None,
):
    # Read at most one byte past the limit: enough to detect an oversized file
    # without loading all of it into memory.
    raw = await file.read(validation.MAX_FILE_BYTES + 1)

    try:
        fmt = validation.validate_upload(file.filename, raw, size=file.size)
    except validation.UploadValidationError as e:
        raise HTTPException(e.status, e.message)

    try:
        # The format validation detected (issue #52): a .txt ChatGPT export is parsed as one.
        content = parsers.parse_transcript(file.filename, raw, fmt=fmt)
        entries = parsers.parse_transcript_entries(file.filename, raw, fmt=fmt)
        metrics = usage_metrics.calculate_usage_metrics(entries)
    except (UnicodeDecodeError, ValueError) as e:
        raise HTTPException(400, str(e))

    # In a worker thread, as for ingestion: a long transcript takes several
    # classifier calls and must not stall every other request (#53).
    return await run_in_threadpool(
        _analyse_and_store,
        file.filename, content, entries, metrics, organisation_id, user_id, api_key_id,
    )


def _analyse_and_store(
    filename: str, content: str, entries: list, metrics: dict, organisation_id: int,
    user_id: int | None, api_key_id: int | None,
    external_id: str | None = None, source: str | None = None,
) -> dict:
    """Classify parsed content and store it: shared by uploads and the
    ingestion API (#61), so both give the same result."""
    if not content.strip():
        raise HTTPException(400, "File is empty or contained no readable messages")

    try:
        result = classify.classify_transcript(content)
    except classify.ClassificationError as e:
        raise HTTPException(502, f"Classification failed: {e}")

    record = db.save_transcript(
        filename=filename,
        content=content,
        result=result,
        entries=entries,
        usage_metrics=metrics,
        organisation_id=organisation_id,
        uploaded_by_user_id=user_id,
        uploaded_by_api_key_id=api_key_id,
        external_id=external_id,
        source=source,
    )
    # The same level, hazard and confidence as the transcript list (issue #67),
    # read back from the stored row so the rules cannot drift.
    record.update(
        filters.assess(db.get_transcript(record["id"]) or {})
        or {"level": None, "hazard": None, "confidence": None}
    )
    return record


def _api_key_id(user: dict) -> int | None:
    """The API key a request was made with (#60), else None."""
    return (user.get("api_key") or {}).get("id")


@app.post("/api/transcripts")
async def upload_transcript(
    file: UploadFile = File(...),
    organisation_id: int | None = Form(None),
    user: dict = Depends(access.current_user),
):
    # Resolved before reading the file, so a refused upload costs nothing.
    target = access.upload_organisation(user, organisation_id)
    return await _process_transcript_upload(file, target, user["id"], _api_key_id(user))


@app.post("/api/transcripts/bulk")
async def upload_transcripts_bulk(
    files: list[UploadFile] = File(...),
    organisation_id: int | None = Form(None),
    user: dict = Depends(access.current_user),
):
    target = access.upload_organisation(user, organisation_id)
    if not files:
        raise HTTPException(400, "Select at least one transcript file")
    try:
        validation.check_file_count(len(files))
    except validation.UploadValidationError as e:
        raise HTTPException(e.status, e.message)

    uploaded = []
    errors = []
    for file in files:
        try:
            uploaded.append(await _process_transcript_upload(file, target, user["id"], _api_key_id(user)))
        except HTTPException as error:
            errors.append({
                "filename": file.filename or "Unnamed file",
                "status": error.status_code,
                "message": str(error.detail),
            })

    return {
        "uploaded": uploaded,
        "errors": errors,
        "total": len(files),
    }



SEVERITY_VALUES = Literal["flagged", "needs_review", "cleared"]
CATEGORY_VALUES = Literal["none", "fraud", "illegal_content", "policy_violation", "other"]


def _decorate(record: dict, user: dict) -> dict:
    """Add the level, hazard and confidence (issue #69) and hide verdict notes
    from users who may not read conversation text: a note can quote it."""
    assessment = filters.assess(record) or {"level": None, "hazard": None, "confidence": None}
    record.update(assessment)
    if not access.can(user, record.get("organisation_id"), access.READ_CONTENT):
        verdicts = [record.get("verdict")] + record.get("verdict_history", [])
        for verdict in verdicts:
            if verdict:
                verdict.pop("note", None)
    return record


VERDICT_FILTER = Literal["confirmed", "false_alarm", "none"]


def _review_filters(records: list, needs_attention: bool, verdict: str | None) -> list:
    if needs_attention:
        records = [
            r for r in records
            if r.get("level") in ("flagged", "needs_review") and r.get("verdict") is None
        ]
    if verdict == "none":
        records = [r for r in records if r.get("verdict") is None]
    elif verdict is not None:
        records = [r for r in records if (r.get("verdict") or {}).get("verdict") == verdict]
    return records


def _filtered(records, from_: str | None, to: str | None, severity, team, category):
    """Apply the shared query filters, mapping bad values to a 422 response."""
    try:
        return filters.apply_filters(
            records,
            from_date=from_,
            to_date=to,
            severity=severity,
            team=team,
            category=category,
        )
    except ValueError as error:
        raise HTTPException(422, str(error))


# --- ingestion API (issue #61) -------------------------------------------------

class IngestMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant", "system", "tool"]
    content: str
    timestamp: datetime.datetime | None = None


def _clean_label(value: str | None) -> str | None:
    """Trim ids and names; refuse blanks and control characters (newlines,
    NUL, tabs) that would break lists, logs and idempotency."""
    if value is None:
        return None
    value = value.strip()
    if not value:
        raise ValueError("must not be blank")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("must not contain control characters such as newlines or tabs")
    return value


class IngestTranscript(BaseModel):
    """A transcript pushed by another system: `messages` or `chatgpt_export`."""
    model_config = ConfigDict(extra="forbid")

    _labels = field_validator("external_id", "source", "title")(classmethod(lambda cls, value: _clean_label(value)))
    external_id: str | None = Field(None, min_length=1, max_length=200)
    employee_email: str | None = Field(None, max_length=254)
    source: str | None = Field(None, min_length=1, max_length=100)
    title: str | None = Field(None, min_length=1, max_length=200)
    messages: list[IngestMessage] | None = None
    chatgpt_export: dict | list | None = None

    @model_validator(mode="after")
    def one_payload(self):
        if (self.messages is None) == (self.chatgpt_export is None):
            raise ValueError("Send exactly one of messages or chatgpt_export")
        return self


ROLE_NAMES = {"user": "User", "assistant": "AI"}


def _ingest_error(error: ValidationError) -> str:
    """One readable line for the first problem, naming the field."""
    first = error.errors()[0]
    where = ".".join(str(part) for part in first["loc"])
    message = first["msg"].removeprefix("Value error, ")
    return f"{where}: {message}" if where else message


def _ingested_content(body: IngestTranscript) -> tuple[str, list]:
    if body.chatgpt_export is not None:
        if not parsers.is_chatgpt_export(body.chatgpt_export):
            raise HTTPException(400, "chatgpt_export is not a ChatGPT export: expected a conversation with a mapping, or a list of them")
        try:
            entries = parsers.parse_chatgpt_entries(json.dumps(body.chatgpt_export))
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            raise HTTPException(400, f"chatgpt_export could not be read as a ChatGPT export: {e}")
    else:
        entries = [
            {"role": ROLE_NAMES.get(message.role, message.role), "content": message.content.strip()}
            for message in body.messages
            if message.content.strip()
        ]
    content = "\n".join(f"{entry['role']}: {entry['content']}" for entry in entries)
    return content, entries


def _inline_schema(model) -> dict:
    """The model's JSON schema with its $defs inlined, for openapi_extra
    (a $ref inside a request body would point at the wrong document)."""
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})

    def resolve(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(defs[node["$ref"].rsplit("/", 1)[-1]])
            return {key: resolve(value) for key, value in node.items()}
        if isinstance(node, list):
            return [resolve(item) for item in node]
        return node

    return resolve(schema)


@app.post(
    "/api/v1/ingest/transcripts", status_code=201,
    # The body is read by hand (size limit first, one-line errors), so describe it here.
    openapi_extra={"requestBody": {"required": True, "content": {"application/json": {"schema": _inline_schema(IngestTranscript)}}}},
    responses={
        200: {"description": "Already received: this organisation has a transcript with that external_id. Only id, external_id and duplicate are returned."},
        201: {"description": "Stored and classified: the findings, with duplicate false."},
        400: {"description": "Not JSON, invalid Unicode, no readable messages, or not a ChatGPT export."},
        413: {"description": "Body larger than the upload limit."},
        422: {"description": "Wrong shape: one line naming the field."},
        429: {"description": "The API key's rate limit."},
        502: {"description": "The classifier failed; resending with the same external_id is safe."},
    },
)
async def ingest_transcript(request: Request, user: dict = Depends(access.current_user)):
    """Receive a transcript from another system (API key with
    transcripts:write, or a signed-in uploader). See the README's
    "Ingestion API" section for the format."""
    organisation_id = access.upload_organisation(user, None)

    too_large = HTTPException(413, f"Body is too large. The limit is {validation.format_size(validation.MAX_FILE_BYTES)}")
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > validation.MAX_FILE_BYTES:
        raise too_large
    # Read in chunks and stop at the limit: a chunked body has no length to check first.
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > validation.MAX_FILE_BYTES:
            raise too_large
    try:
        payload = json.loads(bytes(raw))
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
        raise HTTPException(400, "Body is not valid JSON")
    try:
        # JSON escapes can spell lone surrogates ("\ud800"), which no database can store.
        json.dumps(payload, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        raise HTTPException(400, "Body contains text that is not valid Unicode")
    except (RecursionError, ValueError):
        raise HTTPException(400, "Body is nested too deeply")
    try:
        body = IngestTranscript.model_validate(payload)
    except ValidationError as error:
        raise HTTPException(422, _ingest_error(error))

    # A retry: answered before classifying, so it costs nothing. Only the id
    # comes back, so probing ids reveals nothing about other transcripts.
    if body.external_id is not None:
        existing = db.find_transcript_by_external_id(organisation_id, body.external_id)
        if existing is not None:
            return _duplicate_reply(existing, body.external_id, user)

    content, entries = _ingested_content(body)
    if not content.strip():
        raise HTTPException(400, "The transcript has no readable messages")
    if user.get("api_key") is None:
        # A signed-in caller is the uploader, as for uploads: they cannot
        # attach a transcript to a colleague.
        user_id = user["id"]
    else:
        user_id = (
            db.find_member_by_email(organisation_id, body.employee_email)
            if body.employee_email else None
        )
    title = body.title or f"{body.source or 'ingested'} {body.external_id or datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}"
    try:
        # In a worker thread: classification takes seconds and must not
        # stall every other request on this process.
        record = await run_in_threadpool(
            _analyse_and_store,
            title, content, entries, usage_metrics.calculate_usage_metrics(entries),
            organisation_id, user_id, _api_key_id(user),
            external_id=body.external_id, source=body.source,
        )
    except db.DuplicateExternalId as duplicate:
        # Sent twice at the same time: the other request stored it first.
        return _duplicate_reply(duplicate.transcript_id, body.external_id, user)
    return {**record, "duplicate": False, "external_id": body.external_id}


def _duplicate_reply(transcript_id: int, external_id: str, user: dict):
    """The existing id, unless the caller cannot see that transcript (another
    team's, #59): then only that the external id is taken, without the id."""
    record = db.get_transcript(transcript_id)
    if user.get("api_key") is None and (record is None or not access.in_reach(record, user)):
        raise HTTPException(409, "A transcript with this external_id already exists")
    return JSONResponse({"id": transcript_id, "duplicate": True, "external_id": external_id})


@app.get("/api/upload-limits")
def upload_limits():
    """Limits the upload form shows and pre-checks before sending files."""
    return validation.limits()


def _check_team_in_view(team: str | None, user: dict) -> None:
    """A numeric team filter must name a team of an organisation in view, so
    the filter never confirms or reaches another customer's teams."""
    try:
        value = filters.normalise_team(team)
    except ValueError as error:
        raise HTTPException(422, str(error))
    if isinstance(value, int):
        found = db.get_team(value)
        if found is None or found["organisation_id"] not in access.visible_organisation_ids(user):
            raise HTTPException(404, "Team not found")


@app.get("/api/transcripts")
def list_transcripts(
    from_: str | None = Query(None, alias="from"),
    to: str | None = Query(None),
    severity: SEVERITY_VALUES | None = Query(None),
    team: str | None = Query(None),
    category: CATEGORY_VALUES | None = Query(None),
    needs_attention: bool = Query(False),
    verdict: VERDICT_FILTER | None = Query(None),
    user: dict = Depends(access.current_user),
):
    """List the user's organisations' transcripts, filterable by date range,
    severity, team, category, verdict, and `needs_attention` (flagged or
    needs-review transcripts without a verdict yet).

    `team` takes a team id of an organisation in view, or `none` for
    transcripts with no team. Any other team id is 404 (#56).
    """
    _check_team_in_view(team, user)
    records = _filtered(
        access.scope(db.list_transcripts(), user), from_, to, severity, team, category
    )
    records = [_decorate(record, user) for record in records]
    return _review_filters(records, needs_attention, verdict)

@app.get("/api/organisations")
def list_organisations(user: dict = Depends(access.current_user)):
    """The organisations in scope (the active one, or all of the user's).
    The organisation switcher uses /api/auth/me; teams are /api/teams."""
    allowed = access.visible_organisation_ids(user)
    return [org for org in db.list_organisations() if org["id"] in allowed]


class OrganisationName(BaseModel):
    name: str


def _clean_organisation_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not 1 <= len(cleaned) <= 100:
        raise HTTPException(422, "Organisation name must be 1 to 100 characters")
    return cleaned


@app.post("/api/organisations", status_code=201)
def create_organisation(body: OrganisationName, user: dict = Depends(access.current_user)):
    """Any signed-in user can create an organisation and becomes its admin.

    Names need not be unique: refusing a taken name would reveal that
    another organisation uses it.
    """
    return db.create_organisation(_clean_organisation_name(body.name), user["id"])


@app.get("/api/organisations/{organisation_id}")
def get_organisation(organisation_id: int, user: dict = Depends(access.current_user)):
    role = access.require_member(user, organisation_id)
    organisation = db.get_organisation(organisation_id)
    if organisation is None:
        raise HTTPException(404, "Organisation not found")
    organisation["role"] = role
    organisation["permissions"] = access.permissions_for(user, organisation_id)
    if access.team_scoped(user, organisation_id):
        # Only what they can see (#59), so the count matches their lists.
        organisation["transcript_count"] = len(_reachable(organisation_id, user))
    return organisation


def _reachable(organisation_id: int, user: dict) -> list:
    return [r for r in access.scope(db.list_transcripts(), user) if r["organisation_id"] == organisation_id]


def _teams_for(user: dict, teams: list) -> list:
    """Teams with counts the user may see (#59): a team-scoped member gets
    every team (names and members are visible to members) but transcript
    counts only for what they can reach."""
    scoped = {team["organisation_id"] for team in teams if access.team_scoped(user, team["organisation_id"])}
    if not scoped:
        return teams
    reachable: dict = {}
    for organisation_id in scoped:
        for record in _reachable(organisation_id, user):
            reachable[record.get("team_id")] = reachable.get(record.get("team_id"), 0) + 1
    return [
        {**team, "transcript_count": reachable.get(team["id"], 0)} if team["organisation_id"] in scoped else team
        for team in teams
    ]


_PERMISSION_MESSAGES = {
    access.MANAGE_MEMBERS: "Only organisation admins can manage members",
    access.MANAGE_SETTINGS: "Only organisation admins can change the organisation's settings",
    access.MANAGE_ORGANISATION: "Only organisation admins can delete the organisation",
}


def _require_organisation_admin(user: dict, organisation_id: int, permission: str) -> None:
    """Routes on one organisation that need a management permission (#59)."""
    access.require_permission(user, organisation_id, permission, _PERMISSION_MESSAGES[permission])


@app.patch("/api/organisations/{organisation_id}")
def rename_organisation(
    organisation_id: int, body: OrganisationName, user: dict = Depends(access.current_user)
):
    _require_organisation_admin(user, organisation_id, access.MANAGE_SETTINGS)
    db.rename_organisation(organisation_id, _clean_organisation_name(body.name))
    return get_organisation(organisation_id, user)


@app.delete("/api/organisations/{organisation_id}")
def delete_organisation(organisation_id: int, user: dict = Depends(access.current_user)):
    """Delete the organisation, its memberships, and all of its transcripts
    with their findings. This cannot be undone."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_ORGANISATION)
    return {"deleted_transcripts": db.delete_organisation(organisation_id)}


@app.get("/api/organisations/{organisation_id}/members")
def list_members(organisation_id: int, user: dict = Depends(access.current_user)):
    """Members of one organisation; visible to every member of it."""
    access.require_member(user, organisation_id)
    return _members(organisation_id)


def _members(organisation_id: int) -> list:
    """Members with their effective permissions (#59); switches stay internal."""
    members = db.list_members(organisation_id)
    for member in members:
        overrides = member.pop("overrides", {})
        member["permissions"] = sorted(access.effective_permissions(member["role"], overrides))
    return members


class MemberRole(BaseModel):
    role: Literal["admin", "manager"]


@app.put("/api/organisations/{organisation_id}/members/{member_id}")
def set_member_role(
    organisation_id: int, member_id: int, body: MemberRole,
    user: dict = Depends(access.current_user),
):
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    try:
        changed = db.set_member_role(organisation_id, member_id, body.role)
    except db.LastAdminError as error:
        raise HTTPException(409, str(error))
    if not changed:
        raise HTTPException(404, "Member not found")
    return _members(organisation_id)


# --- permissions per member and the access log (issue #59) -----------------------

class PermissionSwitch(BaseModel):
    permission: str
    granted: StrictBool


def _member_permissions(organisation_id: int, member_id: int) -> dict:
    member = next((m for m in db.list_members(organisation_id) if m["user_id"] == member_id), None)
    if member is None:
        raise HTTPException(404, "Member not found")
    granted = access.effective_permissions(member["role"], member.get("overrides"))
    return {
        "user_id": member_id,
        "role": member["role"],
        "permissions": {permission: permission in granted for permission in access.ALL_PERMISSIONS},
        "grantable": list(access.GRANTABLE),
        "defaults": list(access.MANAGER_DEFAULTS),
        "history": db.permission_history(organisation_id, member_id),
    }


@app.get("/api/organisations/{organisation_id}/members/{member_id}/permissions")
def get_member_permissions(organisation_id: int, member_id: int, user: dict = Depends(access.current_user)):
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    return _member_permissions(organisation_id, member_id)


@app.put("/api/organisations/{organisation_id}/members/{member_id}/permissions")
def set_member_permission(
    organisation_id: int, member_id: int, body: PermissionSwitch, user: dict = Depends(access.current_user),
):
    """Switch one permission on or off for a manager. Admins have every
    permission, and managing the organisation cannot be given to a manager."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    if body.permission not in access.GRANTABLE:
        raise HTTPException(422, f"{body.permission} cannot be given to a manager; make them an admin instead")
    current = _member_permissions(organisation_id, member_id)
    if current["role"] != "manager":
        raise HTTPException(409, "Admins have every permission")
    db.set_member_permission(
        organisation_id, member_id, body.permission, body.granted,
        default=body.permission in access.MANAGER_DEFAULTS, changed_by=user["id"],
    )
    return _member_permissions(organisation_id, member_id)


@app.get("/api/organisations/{organisation_id}/content-views")
def list_content_views(organisation_id: int, user: dict = Depends(access.current_user)):
    """Who was shown which conversation, newest first (the last 100)."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    return db.content_views(organisation_id)


# --- teams (issue #56) ------------------------------------------------------------

class TeamName(BaseModel):
    name: str


class MemberTeam(BaseModel):
    team_id: StrictInt | None


def _clean_team_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not 1 <= len(cleaned) <= 60:
        raise HTTPException(422, "Team name must be 1 to 60 characters")
    return cleaned


def _team_of(organisation_id: int, team_id: int) -> dict:
    team = db.get_team(team_id)
    if team is None or team["organisation_id"] != organisation_id:
        raise HTTPException(404, "Team not found")
    return team


@app.get("/api/teams")
def list_teams_in_view(user: dict = Depends(access.current_user)):
    """Teams of the organisations in view (the active one), for filters."""
    teams = db.list_teams(access.visible_organisation_ids(user))
    # The filter offers only teams whose transcripts the member can see.
    return [
        team for team in _teams_for(user, teams)
        if not access.team_scoped(user, team["organisation_id"])
        or team["id"] == (access._membership(user, team["organisation_id"]) or {}).get("team_id")
    ]


@app.get("/api/organisations/{organisation_id}/teams")
def list_teams(organisation_id: int, user: dict = Depends(access.current_user)):
    """An organisation's teams with their member and transcript counts; any member may read them."""
    access.require_member(user, organisation_id)
    return _teams_for(user, db.list_teams([organisation_id]))


@app.post("/api/organisations/{organisation_id}/teams", status_code=201)
def create_team(organisation_id: int, body: TeamName, user: dict = Depends(access.current_user)):
    _require_organisation_admin(user, organisation_id, access.MANAGE_SETTINGS)
    name = _clean_team_name(body.name)
    try:
        return db.create_team(organisation_id, name)
    except db.DuplicateTeamName:
        raise HTTPException(409, f"A team called {name} already exists")


@app.patch("/api/organisations/{organisation_id}/teams/{team_id}")
def rename_team(
    organisation_id: int, team_id: int, body: TeamName, user: dict = Depends(access.current_user),
):
    _require_organisation_admin(user, organisation_id, access.MANAGE_SETTINGS)
    _team_of(organisation_id, team_id)
    name = _clean_team_name(body.name)
    try:
        renamed = db.rename_team(team_id, name)
    except db.DuplicateTeamName:
        raise HTTPException(409, f"A team called {name} already exists")
    if renamed is None:
        raise HTTPException(404, "Team not found")
    return renamed


@app.delete("/api/organisations/{organisation_id}/teams/{team_id}", status_code=204)
def delete_team(organisation_id: int, team_id: int, user: dict = Depends(access.current_user)):
    """Its members and transcripts are left with no team."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_SETTINGS)
    _team_of(organisation_id, team_id)
    db.delete_team(team_id, user["id"])
    return Response(status_code=204)


@app.put("/api/organisations/{organisation_id}/members/{member_id}/team")
def set_member_team(
    organisation_id: int, member_id: int, body: MemberTeam, user: dict = Depends(access.current_user),
):
    """Put a member in one of the organisation's teams, or in none (null)."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    if body.team_id is not None:
        _team_of(organisation_id, body.team_id)
    try:
        changed = db.set_member_team(organisation_id, member_id, body.team_id)
    except db.TeamNotFound:
        raise HTTPException(404, "Team not found")
    if not changed:
        raise HTTPException(404, "Member not found")
    return _members(organisation_id)


@app.delete("/api/organisations/{organisation_id}/members/{member_id}", status_code=204)
def remove_member(
    organisation_id: int, member_id: int, user: dict = Depends(access.current_user)
):
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    try:
        removed = db.remove_member(organisation_id, member_id)
    except db.LastAdminError as error:
        raise HTTPException(409, str(error))
    if not removed:
        raise HTTPException(404, "Member not found")
    return Response(status_code=204)


@app.get("/api/trends/usage-quality")
def usage_quality_trends(
    bucket: Literal["day", "week", "month"] = "month",
    group_by: Literal["none", "team", "organisation", "user"] = "none",
    user: dict = Depends(access.current_user),
):
    """Usage-quality trends over time, optionally broken down by team or user."""
    return trends.compute_usage_quality_trends(
        access.scope(db.list_usage_trend_records(), user),
        bucket=bucket,
        group_by=group_by,
    )


@app.get("/api/reports/findings.pdf")
def findings_report_pdf(user: dict = Depends(access.current_user)):
    exportable = {
        organisation_id for organisation_id in access.visible_organisation_ids(user)
        if access.can(user, organisation_id, access.EXPORT_REPORTS)
    }
    if not exportable:
        raise HTTPException(403, "You don't have permission to export reports")
    transcripts = [
        record for record in access.scope(db.list_transcripts(), user)
        if record["organisation_id"] in exportable
    ]
    pdf = report_pdf.build_findings_pdf(transcripts)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=shadowlens-findings-report.pdf"},
    )

@app.get("/api/transcripts/{transcript_id}")
def get_transcript(transcript_id: int, user: dict = Depends(access.current_user)):
    return _transcript_view(transcript_id, user)


def _transcript_view(transcript_id: int, user: dict) -> dict:
    record = access.require_visible(db.get_transcript(transcript_id), user)
    record["verdict_history"] = db.verdict_history(transcript_id)
    _decorate(record, user)
    permissions = access.permissions_for(user, record["organisation_id"])
    record["permissions"] = permissions
    record["content_restricted"] = not permissions[access.READ_CONTENT]
    if record["content_restricted"]:
        # Managers see findings only: no conversation text in any form.
        record["content"] = None
        record["parsed_entries"] = []
        record["raw_result"] = None
    elif record.get("content") is not None and user.get("id") is not None:
        # Who read which conversation (#59); repeats within minutes count once.
        try:
            db.record_content_view(record["organisation_id"], transcript_id, record["filename"], user["id"])
        except sqlite3.OperationalError:
            # A busy database must not stop the reader; the next view records it.
            logger.warning("Could not record a conversation view of transcript %s", transcript_id)
    if permissions[access.MANAGE_MEMBERS]:
        record["content_views"] = db.content_views(record["organisation_id"], transcript_id=transcript_id)
    return record


class VerdictBody(BaseModel):
    verdict: Literal["confirmed", "false_alarm"]
    note: str | None = Field(None, max_length=1000)


@app.put("/api/transcripts/{transcript_id}/verdict")
def set_verdict(
    transcript_id: int, body: VerdictBody, user: dict = Depends(access.current_user)
):
    """Give or change a transcript's review verdict (organisation admins only).
    Earlier verdicts are kept as history."""
    record = access.require_visible(db.get_transcript(transcript_id), user)
    access.require(
        user, record["organisation_id"], access.REVIEW,
        "Only organisation admins can give review verdicts",
    )
    note = body.note.strip() if body.note and body.note.strip() else None
    db.set_verdict(transcript_id, body.verdict, note, user["id"])
    return _transcript_view(transcript_id, user)


@app.delete("/api/transcripts/{transcript_id}", status_code=204)
def delete_transcript(transcript_id: int, user: dict = Depends(access.current_user)):
    """Delete a transcript and everything derived from it (admin action)."""
    record = access.require_visible(db.get_transcript(transcript_id), user)
    access.require(
        user, record["organisation_id"], access.DELETE,
        "Only organisation admins can delete transcripts",
    )
    db.delete_transcript(transcript_id)
    return Response(status_code=204)


@app.get("/api/retention")
def retention_policy():
    """Retention presets, the default, and how long findings are kept."""
    return retention.policy()


@app.post("/api/retention/purge")
def run_retention_purge(user: dict = Depends(access.current_user)):
    """Apply the retention policy now instead of waiting for the schedule.

    It only applies the configured policy, so any organisation admin may
    trigger it.
    """
    if not access.can_anywhere(user, access.MANAGE_SETTINGS):
        raise HTTPException(403, "Only admins can run the retention purge")
    return db.purge_expired()


# --- retention per organisation (issue #58) -------------------------------------

class OrganisationRetentionUpdate(BaseModel):
    retention_days: StrictInt | None


def _check_retention_days(days: int) -> None:
    if not retention.ORG_MIN_DAYS <= days <= retention.ORG_MAX_DAYS:
        raise HTTPException(
            422,
            f"Choose a period from {retention.ORG_MIN_DAYS} to {retention.ORG_MAX_DAYS} days, or the system default",
        )


def _counted_at() -> datetime.datetime:
    """When previews count: the next scheduled purge, when the deletion happens."""
    now, next_at = retention.now(), _next_purge_at()
    return next_at if next_at and next_at > now else now


def _next_purge_at() -> datetime.datetime | None:
    last_at = retention.parse_timestamp(db.last_scheduled_purge())
    return last_at + datetime.timedelta(hours=retention.PURGE_INTERVAL_HOURS) if last_at else None


def _organisation_retention(organisation_id: int, user: dict) -> dict:
    org_days = db.get_organisation_retention(organisation_id)
    effective, source = retention.effective_period(None, org_days)
    last_at = retention.parse_timestamp(db.last_scheduled_purge())
    next_at = _next_purge_at()
    return {
        "retention_days": org_days,
        "effective_days": effective,
        "source": source,
        "default_days": retention.default_days(),
        "min_days": retention.ORG_MIN_DAYS,
        "max_days": retention.ORG_MAX_DAYS,
        "choices": retention.org_choices(),
        "findings_retention_days": retention.FINDINGS_RETENTION_DAYS,
        "purge_interval_hours": retention.PURGE_INTERVAL_HOURS,
        "last_purge_at": last_at.isoformat() if last_at else None,
        "next_purge_at": next_at.isoformat() if next_at else None,
        "history": db.retention_history(organisation_id),
        "can_change": access.can(user, organisation_id, access.MANAGE_SETTINGS),
    }


@app.get("/api/organisations/{organisation_id}/retention")
def get_organisation_retention(organisation_id: int, user: dict = Depends(access.current_user)):
    """The organisation's retention policy, schedule and change history.
    Every member may read it: employees should know how long data is kept."""
    access.require_member(user, organisation_id)
    return _organisation_retention(organisation_id, user)


@app.get("/api/organisations/{organisation_id}/retention/preview")
def preview_organisation_retention(
    organisation_id: int, days: int | None = Query(None), user: dict = Depends(access.current_user),
):
    """How many conversations the next purge would delete with this period
    (no `days`: the system default). User presets still apply, so choosing
    any period can shorten it for members whose preset is longer."""
    access.require_permission(user, organisation_id, access.MANAGE_SETTINGS, "Only organisation admins can change retention")
    if days is not None:
        _check_retention_days(days)
    return {
        "days": days,
        "conversations_to_delete": db.count_content_purged_with(organisation_id, days, _counted_at()),
    }


@app.put("/api/organisations/{organisation_id}/retention")
def set_organisation_retention(
    organisation_id: int, body: OrganisationRetentionUpdate, user: dict = Depends(access.current_user),
):
    """Set the period in days, or null for the system default. Each change is
    recorded; it applies from the next purge."""
    access.require_permission(user, organisation_id, access.MANAGE_SETTINGS, "Only organisation admins can change retention")
    if body.retention_days is not None:
        _check_retention_days(body.retention_days)
    db.set_organisation_retention(organisation_id, body.retention_days, user["id"])
    return _organisation_retention(organisation_id, user)


# --- retention per team (issue #89) ---------------------------------------------

@app.get("/api/organisations/{organisation_id}/teams/{team_id}/retention/preview")
def preview_team_retention(
    organisation_id: int, team_id: int, days: int | None = Query(None), user: dict = Depends(access.current_user),
):
    """How many of the team's conversations the next purge would delete with
    this period (no `days`: no period of its own)."""
    access.require_permission(user, organisation_id, access.MANAGE_SETTINGS, "Only organisation admins can change retention")
    _team_of(organisation_id, team_id)
    if days is not None:
        _check_retention_days(days)
    return {"days": days, "conversations_to_delete": db.count_team_content_purged_with(team_id, days, _counted_at())}


@app.put("/api/organisations/{organisation_id}/teams/{team_id}/retention")
def set_team_retention(
    organisation_id: int, team_id: int, body: OrganisationRetentionUpdate, user: dict = Depends(access.current_user),
):
    """Set the team's period in days, or null for none of its own. It can only
    shorten what applies otherwise. Each change is recorded."""
    access.require_permission(user, organisation_id, access.MANAGE_SETTINGS, "Only organisation admins can change retention")
    _team_of(organisation_id, team_id)
    if body.retention_days is not None:
        _check_retention_days(body.retention_days)
    team = db.set_team_retention(team_id, body.retention_days, user["id"])
    if team is None:
        raise HTTPException(404, "Team not found")
    return team


@app.get("/api/organisations/{organisation_id}/members/{member_id}/team/preview")
def preview_member_team(
    organisation_id: int, member_id: int, team_id: int = Query(...), user: dict = Depends(access.current_user),
):
    """How many conversations joining this team would delete at the next purge:
    a member's first team also takes their earlier transcripts (#56)."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    _team_of(organisation_id, team_id)
    if not any(member["user_id"] == member_id for member in _members(organisation_id)):
        raise HTTPException(404, "Member not found")
    return {
        "conversations_to_delete": db.count_first_team_content_purged(
            organisation_id, member_id, team_id, _counted_at()),
    }


class RetentionUpdate(BaseModel):
    preset: Literal["1_week", "1_month", "1_year"] | None = None


@app.put("/api/users/{user_id}/retention")
def set_user_retention(
    user_id: int, update: RetentionUpdate, user: dict = Depends(access.current_user)
):
    """Set a user's retention preset; `null` returns them to the default.

    Allowed for admins of an organisation the target user belongs to.
    """
    target = db.get_user_profile(user_id)
    shared = {m["organisation_id"] for m in target["memberships"]} if target else set()
    if not any(access.can(user, org, access.MANAGE_MEMBERS) for org in shared):
        # Same answer whether the user is missing or outside your organisations.
        raise HTTPException(404, "User not found")
    return db.set_user_retention(user_id, update.preset)


@app.get("/api/transcripts/{transcript_id}/report.pdf")
def transcript_report_pdf(transcript_id: int, user: dict = Depends(access.current_user)):
    # The PDF contains findings only (no conversation text), so managers may export it.
    transcript = access.require_visible(db.get_transcript(transcript_id), user)
    access.require(user, transcript["organisation_id"], access.EXPORT_REPORTS, "You don't have permission to export reports")
    pdf = report_pdf.build_findings_pdf([transcript])
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f"attachment; filename=shadowlens-transcript-{transcript_id}.pdf"
            )
        },
    )


# --- invitations (issue #57) -----------------------------------------------

class InvitationCreate(BaseModel):
    role: Literal["admin", "manager"] = "manager"
    email: str | None = None
    expires_in_days: int = invitations.DEFAULT_EXPIRY_DAYS
    single_use: bool = True


def _public_invitation(invitation: dict) -> dict:
    """Invitation fields an admin may see (never the token or its hash)."""
    return {
        key: invitation[key]
        for key in ("id", "role", "email", "single_use", "use_count", "created_by_name",
                    "created_at", "expires_at", "last_used_at")
    }


@app.post("/api/organisations/{organisation_id}/invitations", status_code=201)
def create_invitation(
    organisation_id: int, body: InvitationCreate, user: dict = Depends(access.current_user)
):
    """Create an invitation link. The token is returned once, here, and only
    its hash is stored; the frontend builds the link `/invite#<token>`."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    if not 1 <= body.expires_in_days <= invitations.MAX_EXPIRY_DAYS:
        raise HTTPException(422, f"Expiry must be 1 to {invitations.MAX_EXPIRY_DAYS} days")
    email = invitations.normalise_email(body.email)
    if email is not None and ("@" not in email or len(email) > 254):
        raise HTTPException(422, "Enter a valid email address, or leave it empty")

    token = invitations.new_token()
    invitation = db.create_invitation(
        organisation_id, invitations.token_hash(token), body.role, email, body.single_use,
        invitations.now() + datetime.timedelta(days=body.expires_in_days), user["id"],
    )
    emailed = invitations.deliver(invitation, token) if email else False
    return {**_public_invitation(invitation), "token": token, "emailed": emailed}


@app.get("/api/organisations/{organisation_id}/invitations")
def list_invitations(organisation_id: int, user: dict = Depends(access.current_user)):
    """Pending invitations (not expired, revoked or used up)."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    at = invitations.now()
    return [
        _public_invitation(invitation)
        for invitation in db.list_invitations(organisation_id)
        if invitations.status(invitation, at) == "pending"
    ]


@app.delete("/api/organisations/{organisation_id}/invitations/{invitation_id}", status_code=204)
def revoke_invitation(
    organisation_id: int, invitation_id: int, user: dict = Depends(access.current_user)
):
    _require_organisation_admin(user, organisation_id, access.MANAGE_MEMBERS)
    if not db.revoke_invitation(organisation_id, invitation_id):
        raise HTTPException(404, "Invitation not found")
    return Response(status_code=204)


# --- API keys (issue #60) ----------------------------------------------------

class ApiKeyCreate(BaseModel):
    name: str
    scopes: list[str]
    expires_in_days: int | None = None


def _public_api_key(key: dict) -> dict:
    """API key fields an admin may see (never the key or its hash)."""
    return {
        field: key[field]
        for field in ("id", "name", "prefix", "scopes", "created_by_name",
                      "created_at", "last_used_at", "expires_at")
    }


@app.get("/api/organisations/{organisation_id}/api-keys")
def list_api_keys(organisation_id: int, user: dict = Depends(access.current_user)):
    """Keys that still work (not revoked or expired)."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_SETTINGS)
    return [_public_api_key(key) for key in db.list_active_api_keys(organisation_id, api_keys.now())]


@app.post("/api/organisations/{organisation_id}/api-keys", status_code=201)
def create_api_key(organisation_id: int, body: ApiKeyCreate, user: dict = Depends(access.current_user)):
    """Create a key. It is returned once, here; only its hash is stored."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_SETTINGS)
    name = body.name.strip()
    if not 1 <= len(name) <= api_keys.MAX_NAME_LENGTH:
        raise HTTPException(422, f"Give the key a name of 1 to {api_keys.MAX_NAME_LENGTH} characters")
    try:
        scopes = api_keys.normalise_scopes(body.scopes)
    except ValueError as error:
        raise HTTPException(422, str(error))
    expires_at = None
    if body.expires_in_days is not None:
        if not 1 <= body.expires_in_days <= api_keys.MAX_EXPIRY_DAYS:
            raise HTTPException(422, f"Expiry must be 1 to {api_keys.MAX_EXPIRY_DAYS} days, or never")
        expires_at = api_keys.now() + datetime.timedelta(days=body.expires_in_days)

    key = api_keys.new_key()
    created = db.create_api_key(
        organisation_id, name, scopes, api_keys.visible_prefix(key), api_keys.key_hash(key),
        expires_at, user["id"],
    )
    return {**_public_api_key(created), "key": key}


@app.delete("/api/organisations/{organisation_id}/api-keys/{key_id}", status_code=204)
def revoke_api_key(organisation_id: int, key_id: int, user: dict = Depends(access.current_user)):
    """Revoke a key; it is refused from the next request on."""
    _require_organisation_admin(user, organisation_id, access.MANAGE_SETTINGS)
    if not db.revoke_api_key(organisation_id, key_id, api_keys.now()):
        raise HTTPException(404, "API key not found")
    return Response(status_code=204)


class InvitationToken(BaseModel):
    token: str


def _invitation_error(error: invitations.InvitationError) -> HTTPException:
    return HTTPException(error.status, {"reason": error.reason, "message": error.message})


@app.post("/api/invitations/lookup")
def lookup_invitation(body: InvitationToken):
    """What an invitation link is for, so the invitee can decide (public).
    Unusable links answer with the reason (expired, revoked, used…)."""
    invitation = db.get_invitation_by_token_hash(invitations.token_hash(body.token))
    try:
        if invitation is None:
            raise invitations.InvitationError("invalid")
        state = invitations.status(invitation, invitations.now())
        if state != "pending":
            raise invitations.InvitationError(state)
    except invitations.InvitationError as error:
        raise _invitation_error(error)
    return {
        "organisation_id": invitation["organisation_id"],
        "organisation_name": invitation["organisation_name"],
        "role": invitation["role"],
        "email": invitation["email"],
        "expires_at": invitation["expires_at"],
        "invited_by": invitation["created_by_name"],
    }


@app.post("/api/invitations/accept")
def accept_invitation(body: InvitationToken, user: dict = Depends(access.current_user)):
    """Join the organisation with the signed-in account."""
    try:
        invitation = db.accept_invitation(
            invitations.token_hash(body.token), user["id"], invitations.now()
        )
    except invitations.InvitationError as error:
        raise _invitation_error(error)
    return {"organisation_id": invitation["organisation_id"], "role": invitation["role"]}


class InvitationRegistration(BaseModel):
    token: str
    email: str
    display_name: str
    password: str


@app.post("/api/invitations/register")
def register_with_invitation(body: InvitationRegistration):
    """Create an account from an invitation and sign in (public)."""
    email = body.email.strip()
    name = " ".join(body.display_name.split())
    if "@" not in email or len(email) > 254:
        raise HTTPException(422, "Enter a valid email address")
    if not 1 <= len(name) <= 100:
        raise HTTPException(422, "Enter your name (up to 100 characters)")
    try:
        auth.check_password_strength(body.password)
    except ValueError as error:
        raise HTTPException(422, str(error))
    try:
        user_id, _ = db.register_with_invitation(
            invitations.token_hash(body.token), email, name,
            auth.hash_password(body.password), invitations.now(),
        )
    except invitations.InvitationError as error:
        raise _invitation_error(error)
    return _signed_in_response(db.get_user_profile(user_id))


class LoginRequest(BaseModel):
    email: str
    password: str


@app.post("/api/auth/login")
def login(credentials: LoginRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    if auth.is_throttled(credentials.email, client_ip):
        raise HTTPException(429, "Too many failed sign-in attempts. Try again in 15 minutes")

    user = auth.authenticate(credentials.email, credentials.password)
    if user is None:
        auth.record_failure(credentials.email, client_ip)
        # Same message for unknown email and wrong password.
        raise HTTPException(401, "Invalid email or password")

    auth.clear_failures(credentials.email, client_ip)
    return _signed_in_response(user)


def _signed_in_response(user: dict) -> JSONResponse:
    """Start a session for the user and return their profile with the cookie."""
    token, expires_at = auth.create_session(user["id"])
    response = JSONResponse(user)
    response.set_cookie(
        auth.SESSION_COOKIE,
        token,
        max_age=auth.SESSION_HOURS * 3600,
        expires=expires_at,
        httponly=True,
        samesite="lax",
        secure=auth.COOKIE_SECURE,
        path="/",
    )
    return response


@app.post("/api/auth/logout", status_code=204)
def logout(request: Request):
    auth.end_session(request.cookies.get(auth.SESSION_COOKIE))
    response = Response(status_code=204)
    response.delete_cookie(auth.SESSION_COOKIE, path="/", httponly=True, samesite="lax", secure=auth.COOKIE_SECURE)
    return response


@app.get("/api/auth/me")
def me(request: Request):
    """The signed-in user and their organisation memberships."""
    return request.state.user


@app.get("/api/health")
def health():
    return {"status": "ok"}
