from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
from . import db, classify, parsers, usage_metrics, trends, filters, validation

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.responses import Response
from fastapi.middleware.cors import CORSMiddleware

from . import db, classify, parsers, report_pdf

app = FastAPI(title="ShadowLens API")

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


@app.get("/api/health")
def health():
    return {"status": "ok"}
