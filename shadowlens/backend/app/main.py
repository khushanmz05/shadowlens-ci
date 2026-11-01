from pathlib import Path
from typing import Literal
from dotenv import load_dotenv
from . import db, classify, parsers, usage_metrics, trends

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from fastapi import FastAPI, UploadFile, File, HTTPException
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
    raw = await file.read()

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



@app.get("/api/transcripts")
def list_transcripts():
    return db.list_transcripts()

@app.get("/api/incidents")
def list_incidents():
    return db.list_incidents()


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
