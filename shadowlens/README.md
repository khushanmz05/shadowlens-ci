# ShadowLens

An AI-usage audit platform. An admin uploads AI conversation transcripts; the
system classifies each one for private-data leakage, illegal/policy-violating
requests, and overall usage quality.

## Run it locally (Windows / PowerShell)

Open **PowerShell** (Start menu → type "PowerShell"). If `python` isn't
recognized, install it from [python.org](https://www.python.org/downloads/)
and make sure "Add python.exe to PATH" is checked during install.

```powershell
# 1. Backend
cd backend
python -m venv venv
venv\Scripts\Activate.ps1
```

If that activation line errors with "running scripts is disabled on this
system", run this once (in the same PowerShell window) and then try again:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

```powershell
pip install -r requirements.txt

Copy-Item ..\.env.example .env
notepad .env    # paste your OpenRouter key after OPENROUTER_API_KEY=, save, close

uvicorn app.main:app --reload --port 8000
```

Leave that window running. Open a **second** PowerShell window for the frontend:

```powershell
cd frontend
python -m http.server 5500
# open http://localhost:5500 in your browser
```

`.env` is loaded automatically by `python-dotenv` (see `app/main.py`) --
no `export`/`set` of environment variables needed.

### macOS / Linux (if you ever switch machines)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # then edit .env and paste your OpenRouter key
uvicorn app.main:app --reload --port 8000
```
```bash
cd frontend
python3 -m http.server 5500
```

Drop a `.txt` transcript onto the page. It uploads to the backend, gets
classified, and shows up in the table.

## What's already here vs. what's next

**Already working:**
- FastAPI backend with `/api/transcripts` (upload + list) and SQLite storage
- Classification module with two paths: Jev (primary) and a generative-LLM
  judge (fallback + comparison baseline) -- see `backend/app/classify.py`
- A bare-bones frontend to upload a file and see results in a table

**Not yet verified / next steps:**
- The exact Jev request shape in `classify_with_jev()` is a first draft --
  confirm it against OpenRouter's current Jev listing before trusting the
  output (see the comment at the top of `classify.py`)
- No real auth yet -- add before this touches real transcripts
- No Postgres yet -- `db.py` is SQLite on purpose, to keep week 1 simple

See `docs/backlog.md` for the full breakdown into epics/issues, and
`docs/architecture.md` for the system diagram.
