from dotenv import load_dotenv
load_dotenv()  # must run before importing classify, which reads OPENROUTER_API_KEY at import time

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import db, classify, parsers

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


@app.post("/api/transcripts")
async def upload_transcript(file: UploadFile = File(...)):
    raw = await file.read()

    try:
        content = parsers.parse_transcript(file.filename, raw)
    except (UnicodeDecodeError, ValueError) as e:
        raise HTTPException(400, str(e))

    if not content.strip():
        raise HTTPException(400, "File is empty or contained no readable messages")

    try:
        result = classify.classify_transcript(content)
    except classify.ClassificationError as e:
        raise HTTPException(502, f"Classification failed: {e}")

    record = db.save_transcript(filename=file.filename, content=content, result=result)
    return record


@app.get("/api/transcripts")
def list_transcripts():
    return db.list_transcripts()


@app.get("/api/health")
def health():
    return {"status": "ok"}
