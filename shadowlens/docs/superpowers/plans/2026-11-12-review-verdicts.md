# Review Verdicts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Admins record a verdict (Confirmed incident / False alarm) per transcript, levels count every hazard, and the API exposes what the redesigned pages need (needs-attention list, current verdict, hazard, confidence, uploader).

**Architecture:** Level logic stays a pure function in `backend/app/filters.py` (`assess`). Verdicts live in an append-only `transcript_verdicts` table in `db.py`; the current verdict is the newest row. `main.py` decorates list and detail records with the assessment and verdict, adds `PUT /api/transcripts/{id}/verdict` and a `needs_attention` filter. A minimal verdict UI in the current style goes on the transcript page.

**Tech Stack:** FastAPI, SQLite, pytest; React + TypeScript.

**Spec:** `shadowlens/docs/superpowers/specs/2026-11-12-review-verdicts-design.md` (and §6 of `2026-11-12-frontend-redesign-design.md` for the level rules).

## Global Constraints

- Thresholds: flagged ≥ 0.6, needs review ≥ 0.15, cleared below (`filters.FLAG_THRESHOLD`, `filters.REVIEW_THRESHOLD`).
- Hazards: `privacy_leak` and the illegal-request category values `fraud`, `illegal_content`, `policy_violation`, `other`. Category `none` never counts. Usage quality never sets a level.
- Worst level wins; on equal levels `privacy_leak` is shown first. `privacy_leak_flag == 1` forces privacy to flagged.
- Verdict values: `confirmed`, `false_alarm`. Note optional, at most 1000 characters, whitespace-only stored as `NULL`.
- Only admins of the transcript's organisation give verdicts: managers get 403, other organisations 404 (same message as a missing transcript).
- Managers never see verdict notes (they may quote the conversation); they see verdict, who and when.
- All commands run from `shadowlens/`: tests `.venv/bin/python -m pytest tests -q`; frontend check `cd frontend && npx tsc --noEmit -p tsconfig.app.json`.
- Branch: create the issue's branch with `gh issue develop <n> --checkout` from an up-to-date `main`. Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- Verdict on a transcript whose content was purged by retention: must still work (findings remain). → test in Task 3.
- Deleting a transcript or its organisation must delete its verdicts (no orphans). → test in Task 2.
- A verdict author whose account was later deleted: history keeps the verdict with `decided_by_name = None`. → test in Task 2.
- `needs_attention=true` combined with a date range and with the active-organisation header. → test in Task 3.
- A fraud-only transcript (privacy 0.05, fraud 0.91) must appear in Needs attention and in `severity=flagged` filters. → tests in Tasks 1 and 3.

---

### Task 0: Issue and branch

- [ ] **Step 1:** Create the GitHub issue "Review verdicts: confirm incidents or mark false alarms" (milestone Epic 5, labels `epic-5`, `enhancement`), body summarising the spec and linking it; note it is a prerequisite of #67.
- [ ] **Step 2:** `git checkout main && git pull && gh issue develop <new issue number> --checkout`.
- [ ] **Step 3:** Commit the approved docs on this branch: `PRODUCT.md`, `docs/superpowers/specs/*`, `docs/superpowers/plans/*`, `.impeccable/surfaces/frontend-src-app-tsx.md`, and the root `.gitignore` change (`.superpowers/`). Message: `docs: product context, verdicts and redesign specs and plans`.

### Task 1: Levels count every hazard

**Files:**
- Modify: `backend/app/filters.py` (add `assess`, make `severity_zone` delegate; update module docstring)
- Test: `tests/test_filters.py`

**Interfaces:**
- Produces: `assess(record: dict) -> dict | None` returning `{"level": "flagged"|"needs_review"|"cleared", "hazard": str | None, "confidence": float | None}`; `None` when neither privacy probability nor a counted illegal request is known. `hazard`/`confidence` are `None` when the level is `cleared`. `severity_zone(record) -> str | None` returns `assess(record)["level"]` (or `None`).

- [ ] **Step 1: Write the failing tests** (existing privacy-only tests stay unchanged and must keep passing)

```python
def test_assess_fraud_raises_level_without_privacy():
    a = filters.assess(_record(privacy_leak_prob=0.05, illegal_request_category="fraud", illegal_request_prob=0.91))
    assert a == {"level": "flagged", "hazard": "fraud", "confidence": 0.91}

def test_assess_illegal_needs_review():
    a = filters.assess(_record(privacy_leak_prob=0.05, illegal_request_category="other", illegal_request_prob=0.42))
    assert a == {"level": "needs_review", "hazard": "other", "confidence": 0.42}

def test_assess_category_none_never_counts():
    assert filters.assess(_record(privacy_leak_prob=0.05, illegal_request_category="none", illegal_request_prob=0.99))["level"] == "cleared"

def test_assess_worst_level_wins():
    a = filters.assess(_record(privacy_leak_prob=0.3, illegal_request_category="fraud", illegal_request_prob=0.8))
    assert (a["level"], a["hazard"]) == ("flagged", "fraud")

def test_assess_tie_shows_privacy_first():
    a = filters.assess(_record(privacy_leak_prob=0.7, illegal_request_category="fraud", illegal_request_prob=0.9))
    assert (a["hazard"], a["confidence"]) == ("privacy_leak", 0.7)

def test_assess_cleared_has_no_hazard():
    assert filters.assess(_record()) == {"level": "cleared", "hazard": None, "confidence": None}

def test_assess_unknown_privacy_uses_illegal_or_none():
    assert filters.assess(_record(privacy_leak_prob=None)) is None
    assert filters.assess(_record(privacy_leak_prob=None, illegal_request_category="fraud", illegal_request_prob=0.7))["level"] == "flagged"

def test_assess_illegal_without_probability_is_ignored():
    assert filters.assess(_record(illegal_request_category="fraud", illegal_request_prob=None))["level"] == "cleared"

def test_severity_filter_includes_fraud_only_transcripts():
    fraud = _record(id=2, illegal_request_category="fraud", illegal_request_prob=0.91)
    assert [r["id"] for r in filters.apply_filters([_record(), fraud], severity="flagged")] == [2]
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_filters.py -q`. Expected: the new tests FAIL (`assess` not defined).
- [ ] **Step 3:** Implement `assess` in `filters.py` per the Global Constraints. `privacy_leak_flag == 1` gives privacy level flagged with confidence `privacy_leak_prob`. Update the module docstring's severity bullet to describe the worst-hazard rule.
- [ ] **Step 4:** Run the full suite. Expected: all pass. Any existing test (filters, trends, API) that encoded privacy-only behaviour for a transcript with a counted illegal request is updated to the new rule, and the change is called out in the commit message.
- [ ] **Step 5:** Commit: `feat: levels count every hazard, not only privacy leaks`.

### Task 2: Verdict storage

**Files:**
- Modify: `backend/app/db.py` (table in `init_db`; new functions; extend `list_transcripts`, `list_incidents`, `get_transcript`)
- Test: `tests/test_verdicts.py` (new)

**Interfaces:**
- Produces:
  - Table `transcript_verdicts(id INTEGER PK AUTOINCREMENT, transcript_id INTEGER NOT NULL REFERENCES transcripts(id) ON DELETE CASCADE, verdict TEXT NOT NULL CHECK (verdict IN ('confirmed','false_alarm')), note TEXT, decided_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL, decided_at TEXT NOT NULL)`.
  - `db.set_verdict(transcript_id: int, verdict: str, note: str | None, user_id: int) -> dict` returns the stored verdict dict.
  - Verdict dict shape everywhere: `{"verdict": str, "note": str | None, "decided_by_user_id": int | None, "decided_by_name": str | None, "decided_at": str}` (`decided_by_name` = display name, else email).
  - `db.verdict_history(transcript_id: int) -> list[dict]` newest first (order by `id DESC`).
  - `list_transcripts()`, `list_incidents()` and `get_transcript()` records gain `verdict: dict | None` (newest row) and `uploaded_by_user_id`, `uploaded_by_name: str | None`.

- [ ] **Step 1: Write the failing tests** (fixture: temp `DB_PATH`, `init_db()`, one organisation, an admin user, two transcripts saved with `uploaded_by_user_id`)

```python
def test_set_verdict_and_current_is_latest(world):
    db.set_verdict(world["t1"], "false_alarm", None, world["admin"])
    db.set_verdict(world["t1"], "confirmed", "card number pasted", world["admin"])
    current = db.get_transcript(world["t1"])["verdict"]
    assert current["verdict"] == "confirmed" and current["note"] == "card number pasted"
    assert [v["verdict"] for v in db.verdict_history(world["t1"])] == ["confirmed", "false_alarm"]

def test_lists_carry_verdict_and_uploader(world):
    db.set_verdict(world["t1"], "confirmed", None, world["admin"])
    rows = {r["id"]: r for r in db.list_transcripts()}
    assert rows[world["t1"]]["verdict"]["verdict"] == "confirmed"
    assert rows[world["t2"]]["verdict"] is None
    assert rows[world["t1"]]["uploaded_by_name"] == "Admin"

def test_deleting_transcript_or_organisation_deletes_verdicts(world):
    db.set_verdict(world["t1"], "confirmed", None, world["admin"])
    db.delete_transcript(world["t1"])
    db.set_verdict(world["t2"], "confirmed", None, world["admin"])
    db.delete_organisation(world["org"])
    assert _count("SELECT COUNT(*) FROM transcript_verdicts") == 0

def test_deleted_author_keeps_history(world):
    db.set_verdict(world["t1"], "confirmed", None, world["admin"])
    _exec("DELETE FROM users WHERE id = ?", world["admin"])
    v = db.get_transcript(world["t1"])["verdict"]
    assert v["verdict"] == "confirmed" and v["decided_by_name"] is None

def test_content_purge_keeps_verdicts(world, monkeypatch):
    db.set_verdict(world["t1"], "confirmed", None, world["admin"])
    _backdate(world["t1"], days=40)  # past the 1-month default, before 365 days
    db.purge_expired()
    assert db.get_transcript(world["t1"])["verdict"]["verdict"] == "confirmed"
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_verdicts.py -q`. Expected: FAIL (`set_verdict` not defined).
- [ ] **Step 3:** Implement the table and functions in `db.py`. Current verdict per transcript via a correlated subquery on `MAX(id)`; join `users` for names. Keep one shared column list so the three record functions don't diverge.
- [ ] **Step 4:** Run the full suite. Expected: all pass.
- [ ] **Step 5:** Commit: `feat: store review verdicts with history`.

### Task 3: Verdict API and needs-attention list

**Files:**
- Modify: `backend/app/access.py` (new permission), `backend/app/main.py`, `backend/app/report_pdf.py`
- Test: `tests/test_verdicts.py` (API section, real accounts like `tests/test_access.py`), update `tests/test_access.py` (manager permissions dict gains `"review": False`)

**Interfaces:**
- Consumes: `filters.assess`, `db.set_verdict`, `db.verdict_history`, record fields from Task 2.
- Produces:
  - `access.REVIEW = "review"`, admin only, included in `ALL_PERMISSIONS` (so `permissions` on the detail gains `review`).
  - Every record from `GET /api/transcripts`, `GET /api/incidents` and `GET /api/transcripts/{id}` gains `level`, `hazard`, `confidence` (from `assess`, all `None` when unknown), `verdict`, `uploaded_by_name`. Detail also gains `verdict_history`.
  - `GET /api/transcripts?needs_attention=true`: only `level` in (`flagged`, `needs_review`) and `verdict is None`; combinable with existing filters and the organisation header.
  - `GET /api/transcripts?verdict=confirmed|false_alarm|none`.
  - `PUT /api/transcripts/{id}/verdict` body `{"verdict": "confirmed"|"false_alarm", "note": str | None}` → 200 with the detail record; 403 manager, 404 other organisation or missing, 422 bad value or note > 1000 chars.
  - For users without `read_content` (managers): `note` removed from `verdict` and every `verdict_history` entry.
  - Findings PDF: "Verified incidents: N" (current verdict `confirmed`) and per transcript "Verdict: Confirmed incident by <name> on <YYYY-MM-DD>" / "False alarm by …" / "Not reviewed".

- [ ] **Step 1: Write the failing API tests**

```python
def test_admin_gives_and_changes_verdict(api):
    admin = api.client("admin")
    r = admin.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "false_alarm"})
    assert r.status_code == 200 and r.json()["verdict"]["verdict"] == "false_alarm"
    admin.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed", "note": "real"})
    body = admin.get(f"/api/transcripts/{api.t1}").json()
    assert [v["verdict"] for v in body["verdict_history"]] == ["confirmed", "false_alarm"]

def test_manager_cannot_give_verdict_and_never_sees_notes(api):
    api.client("admin").put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed", "note": "IBAN DE89"})
    manager = api.client("manager")
    assert manager.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "false_alarm"}).status_code == 403
    body = manager.get(f"/api/transcripts/{api.t1}").json()
    assert body["verdict"]["verdict"] == "confirmed" and "IBAN" not in str(body)
    assert body["permissions"]["review"] is False

def test_other_organisation_gets_not_found(api):
    assert api.client("outsider").put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed"}).status_code == 404

@pytest.mark.parametrize("body", [{"verdict": "maybe"}, {"verdict": "confirmed", "note": "x" * 1001}])
def test_invalid_verdicts_rejected(api, body):
    assert api.client("admin").put(f"/api/transcripts/{api.t1}/verdict", json=body).status_code == 422

def test_needs_attention_lists_unreviewed_risky_including_fraud(api):
    # t1 privacy 0.97 flagged, t_fraud privacy 0.05 + fraud 0.91, t_clear cleared
    admin = api.client("admin")
    ids = lambda: {r["id"] for r in admin.get("/api/transcripts?needs_attention=true").json()}
    assert ids() == {api.t1, api.t_fraud}
    admin.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "false_alarm"})
    assert ids() == {api.t_fraud}
    row = admin.get("/api/transcripts?needs_attention=true").json()[0]
    assert (row["level"], row["hazard"], row["confidence"]) == ("flagged", "fraud", 0.91)

def test_needs_attention_combines_with_dates_and_active_organisation(api):
    admin = api.client("admin", organisation=api.org)
    assert admin.get("/api/transcripts?needs_attention=true&from=2000-01-01&to=2000-01-02").json() == []

def test_verdict_on_purged_transcript(api):
    api.purge_content(api.t1)
    assert api.client("admin").put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed"}).status_code == 200

def test_findings_pdf_counts_verified_incidents(api):
    admin = api.client("admin")
    admin.put(f"/api/transcripts/{api.t1}/verdict", json={"verdict": "confirmed"})
    pdf = admin.get("/api/reports/findings.pdf").content  # report_pdf writes uncompressed text (Tj)
    assert b"Verified incidents: 1" in pdf and b"Verified incidents: Not available" not in pdf
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_verdicts.py -q`. Expected: FAIL (404 on the PUT route).
- [ ] **Step 3:** Implement in `access.py`, `main.py` (a single `_decorate(record, user)` helper used by list, incidents and detail; `needs_attention: bool = False` and `verdict: Literal["confirmed","false_alarm","none"] | None` query params applied after `_filtered`), and `report_pdf.py`.
- [ ] **Step 4:** Run the full suite. Expected: all pass, including `test_every_non_public_route_requires_sign_in` (the new route returns 401 signed out).
- [ ] **Step 5:** Commit: `feat: verdict API, needs-attention list and verified incidents in reports`.

### Task 4: Minimal verdict UI (current style)

**Files:**
- Modify: `frontend/src/App.tsx` (transcript detail panel, a Verdict column in `transcriptColumns`), `frontend/src/pages/FindingsReport.tsx` ("Verified incidents" shows the real count), `frontend/src/App.css` (only the few classes needed)

**Interfaces:**
- Consumes: Task 3 API fields: `verdict`, `verdict_history`, `permissions.review`, `level`.

- [ ] **Step 1:** Transcript page: a "Review" panel above the findings. Admins (`permissions.review`) see "Confirm incident" and "False alarm" buttons and an optional note (max 1000); submitting PUTs and re-renders with the response. Everyone sees the current verdict as "Confirmed incident by <name> · <date>" (note shown when present) or "Awaiting review"; earlier verdicts listed beneath, newest first. A deleted author shows as "a former member".
- [ ] **Step 2:** Transcript tables: add a "Verdict" column (Confirmed / False alarm / Not reviewed). Findings report: "Verified incidents" = count of rows whose `verdict.verdict === 'confirmed'`.
- [ ] **Step 3:** Run `cd frontend && npx tsc --noEmit -p tsconfig.app.json`. Expected: no errors.
- [ ] **Step 4:** `docker compose up --build -d`; in the browser as admin: give a verdict, change it, see history; as a manager (temporary account via `create_admin` + role change on the Organisation page): verdict visible without note, no buttons. Delete temporary accounts afterwards.
- [ ] **Step 5:** Commit: `feat: give and show review verdicts on the transcript page`.

### Task 5: Docs and hand-off

- [ ] **Step 1:** README: API list gains the verdict route and the new query parameters; a short "Review verdicts" paragraph under "Organisations and roles" (admins only, history kept, managers see no notes); the role table gains "Give review verdicts | ✅ | ❌".
- [ ] **Step 2:** Run the full test suite; record the pass count.
- [ ] **Step 3:** Commit `docs: review verdicts`. Report to the user for a browser check; push and open the PR only after they confirm.
