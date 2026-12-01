# #61: Transcript collection integration (ingestion API)

Issue #61 (part of #47, Epic 5). Organisation API keys (#60, PR #81) let other systems call ShadowLens. This adds the endpoint they push transcripts to, so transcripts arrive without anyone exporting and uploading them by hand.

## Global constraints
- Branch `61-ingestion-api`, stacked on `60-api-keys` (PR #81, not merged yet). Once #81 merges, this branch's PR targets main.
- Backend and docs only; no frontend change. Ingested transcripts appear in the existing pages.
- TDD for every rule.
- No real classifier calls in checks: the tests mock it. The Docker check covers authentication, validation and duplicates without classifying.
- Temporary data is deleted afterwards. Commit locally; push only after you have tested.

## Decisions
1. **Endpoint:**
   - `POST /api/v1/ingest/transcripts` with a JSON body.
   - It accepts an API key with `transcripts:write`; the key's organisation is the target. It is added to the key allowlist.
   - It also accepts a signed-in user who may upload, into the active organisation, so it can be tried from a browser session.
   - It returns `201` for a new transcript and `200` for a duplicate (see 4).
2. **Payload.** Exactly one of `messages` or `chatgpt_export`:
   ```json
   {
     "external_id": "conv-2026-12-01-0042",
     "employee_email": "ana@acme.test",
     "source": "chatgpt-enterprise",
     "title": "Contract summary",
     "messages": [
       {"role": "user", "content": "Summarise this contract", "timestamp": "2026-12-01T09:14:00Z"},
       {"role": "assistant", "content": "Here is a summary…"}
     ]
   }
   ```
   - `role` is one of `user`, `assistant`, `system` or `tool`. `timestamp` is optional (ISO 8601).
   - `chatgpt_export` takes a ChatGPT export, a conversation or a list, and goes through the same parser as an uploaded export (#2, #52).
   - `external_id`: optional but recommended, at most 200 characters. `source`: optional, at most 100. `title`: optional, at most 200; it becomes the name shown in the transcript list, by default `<source or "ingested"> <external_id or time>`.
3. **The same pipeline as uploads.**
   - The messages become the same stored entries and "User: … / AI: …" text as an upload, then the same metrics, classifier, storage and level.
   - The upload route and this endpoint share one function for the analyse-and-store part, so they cannot drift.
   - **Errors are the same as uploads:**
     - body over the upload size limit: `413`;
     - body that is not JSON: `400`;
     - wrong shape, unknown role, both or neither of `messages`/`chatgpt_export`: `422`, with a one-line message naming the field;
     - no readable messages: `400`, the same text as uploads;
     - classifier failure: `502`.
4. **No duplicates (idempotency).**
   - New columns on `transcripts`: `external_id` and `source`. A unique index on (organisation, external_id) when an id is given.
   - The check runs **before** classification, so a retry costs nothing.
   - A resend with the same `external_id` returns the existing transcript, with `"duplicate": true` and status `200`, and changes nothing. The first version wins, which is the usual idempotency-key rule.
   - Two simultaneous sends are settled by the unique index: the loser gets the existing transcript back.
   - The same id in another organisation is a different transcript.
5. **Linking the employee.**
   - `employee_email` is matched, ignoring case, **only against members of the key's organisation**. A match links the transcript to that user: their name shows as uploader, and trends and retention per user apply. Otherwise it stays unlinked and shows "API key <name>".
   - No email is matched against other organisations' users. The endpoint never says whether an email has an account.
   - Teams (#56) don't exist yet, so there is no team field. It can come with #56.
   - An email that matches no member is **not stored** (decided with you): less personal data kept. A resend with the same `external_id` after the person joins still returns the first, unlinked transcript. Send it under a new id to link it.
6. **Response:** `id`, `duplicate`, `external_id`, `level`, `hazard`, `confidence`, and the classification fields an upload returns.
7. **OpenAPI and docs:**
   - The request and response models are pydantic, so FastAPI's schema describes them.
   - The README gets an "Ingestion API" section: the payload, the responses, the errors, a `curl` example, and where to read the schema (`http://localhost:8000/docs` or `/openapi.json` on the backend).
8. **Example client:** `scripts/ingest_example.py`.
   - Standard library only.
   - It reads the key from `SHADOWLENS_API_KEY`; it never takes it as an argument, so it stays out of shell history.
   - It sends a JSON file or a built-in sample, and prints the result. A `--dry-run` flag shows the payload without sending it.
9. **Research note:** `docs/ingestion_sources.md`, on which real sources could feed this endpoint next. At least these candidates:
   - enterprise compliance and export APIs of AI assistants;
   - Microsoft 365 Copilot through Purview;
   - an LLM gateway or proxy;
   - a browser extension.

   For each: effort, what it captures, and the privacy and consent implications (with reference to `docs/legal_consent.md`). Facts are checked against vendor documentation and linked.

## Amendments after the review
- Text that isn't valid Unicode (lone surrogates spelled as JSON escapes) is refused with 400 before classifying. Before, it crashed the database write after the paid classifier had run.
- The body is read in chunks and stopped at the size limit, so a chunked body without a length can't fill memory. This matters because port 8000 is reachable without nginx.
- A signed-in caller is the uploader, as for uploads, and `employee_email` is ignored for them. So nobody can attach a transcript to a colleague; only API keys use `employee_email`.
- Classification runs in a worker thread, so one ingest doesn't stall every other request on the process. Uploads still classify on the event loop, as before; that is left for later.
- `external_id`, `source` and `title` are trimmed. Blanks and control characters are refused.
- The OpenAPI description lists the 200 duplicate, 201, 400, 413, 422, 429 and 502 answers.
- The example script exits with code 2 on network resets and on a non-JSON answer, instead of a traceback.
- Documented:
  - timestamps are checked but not stored yet;
  - there is no team field until #56;
  - a deleted or purged transcript comes back if it is resent;
  - retention is the matched employee's preset or the default (the research note said "the organisation's", which was wrong).

## Tests (TDD), `tests/test_ingest.py`
- **Authentication and scope:**
  - no key: 401;
  - a read-only key: 403;
  - a write key works;
  - a key stores into its own organisation only;
  - a signed-in uploader works, and a manager may too (upload permission).
- **Payloads:**
  - `messages` become User/AI entries and the classifier text;
  - `chatgpt_export` gives the same result as uploading the export;
  - `system` and `tool` roles are kept as entries.
- **Validation:**
  - not JSON: 400;
  - too large: 413;
  - both or neither payload, an unknown role, a too-long id: 422 with a readable message;
  - empty messages or empty content: 400;
  - none of these calls the classifier.
- **Idempotency:**
  - a resend returns 200, `duplicate: true`, the same id, with no second classifier call and no second row;
  - the same id in another organisation creates its own;
  - a race on the unique index returns the existing one.
- **Linking:**
  - a member's email links the user, case-insensitively;
  - another organisation's user is not linked;
  - an unknown email is not linked.
- **In the dashboard:** the ingested transcript is in the organisation's list with its level, title and uploader.
- **Uploads unchanged:** the existing suite stays green (337 today).

## Tasks
1. `db.py`: the `external_id` and `source` columns and the unique index; find by external id; save with the new fields.
2. `main.py`: move the analyse-and-store part of uploads into one function; then the ingest models, the endpoint and the key allowlist entry.
3. `scripts/ingest_example.py`, README section, `docs/ingestion_sources.md` (web research).
4. Verify:
   - pytest;
   - Docker, with a temporary admin and key: a payload that fails validation, a read-only key, and a duplicate of a transcript seeded with an external id, all without classifying;
   - the example script's `--dry-run`;
   - delete the temporary data.
5. Final review by a separate reviewer (opus), then commit.

## Left for later
- A team field (with #56).
- Pulling from the sources in the research note (connectors).
- Long transcripts (#53).
- Showing `source` and `external_id` on the transcript page.
