import asyncio
import logging
from pathlib import Path
from typing import Literal
from dotenv import load_dotenv

# Load backend/.env before importing app modules: validation and retention
# read their settings from the environment at import time.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from fastapi import Depends, FastAPI, UploadFile, File, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import (
    auth, db, classify, parsers, usage_metrics, trends, filters, validation,
    retention, report_pdf,
)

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


@app.on_event("startup")
def startup():
    db.init_db()
    db.backfill_usage_metrics(
        usage_metrics.calculate_usage_metrics,
        parsers.parse_transcript_entries,
    )


async def _retention_loop():
    """Apply the retention policy at startup, then every purge interval."""
    while True:
        try:
            result = await asyncio.to_thread(db.purge_expired)
            logger.info("Retention purge: %s", result)
        except Exception:
            logger.exception("Retention purge failed")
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



async def _process_transcript_upload(file: UploadFile):
    # Read at most one byte past the limit: enough to detect an oversized file
    # without loading all of it into memory.
    raw = await file.read(validation.MAX_FILE_BYTES + 1)

    try:
        validation.validate_upload(file.filename, raw, size=file.size)
    except validation.UploadValidationError as e:
        raise HTTPException(e.status, e.message)

    try:
        content = parsers.parse_transcript(file.filename, raw)
        entries = parsers.parse_transcript_entries(file.filename, raw)
        metrics = usage_metrics.calculate_usage_metrics(entries)
    except (UnicodeDecodeError, ValueError) as e:
        raise HTTPException(400, str(e))

    if not content.strip():
        raise HTTPException(400, "File is empty or contained no readable messages")

    try:
        result = classify.classify_transcript(content)
    except classify.ClassificationError as e:
        raise HTTPException(502, f"Classification failed: {e}")

    record = db.save_transcript(
        filename=file.filename,
        content=content,
        result=result,
        entries=entries,
        usage_metrics=metrics,
    )
    return record


@app.post("/api/transcripts")
async def upload_transcript(file: UploadFile = File(...)):
    return await _process_transcript_upload(file)


@app.post("/api/transcripts/bulk")
async def upload_transcripts_bulk(files: list[UploadFile] = File(...)):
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
            uploaded.append(await _process_transcript_upload(file))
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


@app.get("/api/upload-limits")
def upload_limits():
    """Limits the upload form shows and pre-checks before sending files."""
    return validation.limits()


@app.get("/api/transcripts")
def list_transcripts(
    from_: str | None = Query(None, alias="from"),
    to: str | None = Query(None),
    severity: SEVERITY_VALUES | None = Query(None),
    team: str | None = Query(None),
    category: CATEGORY_VALUES | None = Query(None),
):
    """List transcripts, filterable by date range, severity, team, category.

    `team` takes an organisation id, or `none` for transcripts not linked to
    any organisation.
    """
    return _filtered(
        db.list_transcripts(), from_, to, severity, team, category
    )

@app.get("/api/incidents")
def list_incidents(
    from_: str | None = Query(None, alias="from"),
    to: str | None = Query(None),
    severity: SEVERITY_VALUES | None = Query(None),
    team: str | None = Query(None),
    category: CATEGORY_VALUES | None = Query(None),
):
    """List incidents with the same filters.

    Note: incidents already sit at severity `flagged` or `needs_review` (the
    feed only contains privacy probabilities >= 0.15 or an illegal-request
    category), so `severity=cleared` matches nothing by construction.
    """
    return _filtered(
        db.list_incidents(), from_, to, severity, team, category
    )


@app.get("/api/organisations")
def list_organisations():
    """All known organisations, for the team filter dropdown."""
    return db.list_organisations()


@app.get("/api/trends/usage-quality")
def usage_quality_trends(
    bucket: Literal["day", "week", "month"] = "month",
    group_by: Literal["none", "team", "organisation", "user"] = "none",
):
    """Usage-quality trends over time, optionally broken down by team or user."""
    return trends.compute_usage_quality_trends(
        db.list_usage_trend_records(),
        bucket=bucket,
        group_by=group_by,
    )


@app.get("/api/reports/findings.pdf")
def findings_report_pdf():
    transcripts = db.list_transcripts()
    incidents = db.list_incidents()
    pdf = report_pdf.build_findings_pdf(transcripts, incidents)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=shadowlens-findings-report.pdf"},
    )

@app.get("/api/transcripts/{transcript_id}")
def get_transcript(transcript_id: int):
    record = db.get_transcript(transcript_id)
    if record is None:
        raise HTTPException(404, "Transcript not found")
    return record


@app.delete("/api/transcripts/{transcript_id}", status_code=204)
def delete_transcript(transcript_id: int):
    """Delete a transcript and everything derived from it (admin action)."""
    if not db.delete_transcript(transcript_id):
        raise HTTPException(404, "Transcript not found")
    return Response(status_code=204)


@app.get("/api/retention")
def retention_policy():
    """Retention presets, the default, and how long findings are kept."""
    return retention.policy()


@app.post("/api/retention/purge")
def run_retention_purge():
    """Apply the retention policy now instead of waiting for the schedule."""
    return db.purge_expired()


class RetentionUpdate(BaseModel):
    preset: Literal["1_week", "1_month", "1_year"] | None = None


@app.put("/api/users/{user_id}/retention")
def set_user_retention(user_id: int, update: RetentionUpdate):
    """Set a user's retention preset; `null` returns them to the default."""
    user = db.set_user_retention(user_id, update.preset)
    if user is None:
        raise HTTPException(404, "User not found")
    return user


@app.get("/api/transcripts/{transcript_id}/report.pdf")
def transcript_report_pdf(transcript_id: int):
    transcript = db.get_transcript(transcript_id)
    if transcript is None:
        raise HTTPException(404, "Transcript not found")

    incidents = [
        incident for incident in db.list_incidents()
        if incident.get("id") == transcript_id
    ]
    pdf = report_pdf.build_findings_pdf([transcript], incidents)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f"attachment; filename=shadowlens-transcript-{transcript_id}.pdf"
            )
        },
    )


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
