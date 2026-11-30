# #52: Detect ChatGPT JSON exports by content, not only by `.json` extension

Issue #52 (Epic 1, transcript ingestion). Today the format is chosen from the file name alone (`parsers.parse_transcript` and `parse_transcript_entries` check `filename.endswith(".json")`). A ChatGPT export saved as `.txt` is analysed as plain text:
- the raw JSON (keys, ids, metadata) goes to the classifier and is stored as the conversation;
- the parsed entries are one `unknown` entry;
- the usage metrics (human/AI share) are wrong.

## Global constraints
- Branch `52-detect-json-exports` from main at 84b6142. PR #79 (frontend) is still open and touches none of these files.
- Backend only. TDD: tests first for every rule.
- No real uploads in checks (the classifier is paid). Unit and API tests use the existing mocks.
- Commit locally; push only after you have tested it.

## Decisions
1. **One detector, in `parsers.py`:**
   - `is_chatgpt_export(data)` recognises the export shape: a conversation object, or a list of them. Each conversation is an object with a non-empty `mapping` of node objects, and at least one node holds a `message` with `author.role`.
   - `detect_format(filename, text)` returns `"json"` or `"text"`:
     - A `.json` name stays `"json"`, as today.
     - Any other file is `"json"` only when the **whole file** (after a BOM and spaces) parses as JSON **and** has the export shape.
   - So a plain-text transcript that quotes some JSON, or a `.txt` file that is valid JSON of another shape, stays text.
2. **Validation and parsing cannot disagree.**
   - `validation.validate_upload` returns `detect_format(...)`.
   - The upload route passes that format to the parsers through a new `fmt` argument.
   - The parsers only work it out themselves when no format is given (other callers keep working).
3. **The same result as a `.json` upload.** A detected export goes through the same `parse_chatgpt_entries`, so the stored conversation, the entries and the metrics are identical to uploading the file as `.json`.
4. **Startup backfill detects from the stored content, not the name.**
   - What is stored for an export is the flattened "User: … / AI: …" text, not the JSON. So the backfill must not trust the extension: re-parsing a `.json` record's flattened text as JSON fails today.
   - A new `parsers.parse_stored_entries(filename, raw)` parses as an export only when the stored text itself is an export, and as text otherwise. `main.py` gives it to `db.backfill_usage_metrics`.
   - A `.txt` export stored raw before this fix gets proper entries and metrics on the next start. Its stored text and its classification are not redone: re-classifying would call the paid classifier.
   - The local database has no such record today (0 of 44 stored transcripts start with `{` or `[`).
5. **No user-visible change in the Upload page.** The issue lists telling the user as optional. The file row already shows the result, and a label would need a frontend change and design pass. Left for later.

## Amendments after the review
- A `.txt` file counts as an export only if the export parser can also read it. One that only looks like an export stays text, as before. So the change adds no upload error, and the startup backfill cannot fail on an old row.
- In a list export, a conversation with no or an empty `mapping` is skipped, as the parser already does. It no longer turns the whole file back into raw text.
- A `.json` file nested too deeply to read is refused with 415 instead of a server error (this was already the case before #52).
- The retention test now gives the backfill the same parser as `startup()`.

## Tests (TDD)
- `tests/test_parsers.py`:
  - **Shape check:** `is_chatgpt_export` accepts a single conversation and a list. It rejects other JSON (a list of numbers, an object without `mapping`, an empty mapping, nodes without messages).
  - **`detect_format`:**
    - `.txt` export → `json` (also with a BOM and leading spaces);
    - `.txt` JSON of another shape → `text`;
    - text that contains a JSON snippet → `text`;
    - `.json` → `json`.
  - **Same result:** `parse_transcript` and `parse_transcript_entries` give identical output for the same export named `.txt` and `.json`.
  - **`fmt`:** an explicit format overrides the file name.
  - **Stored entries:** `parse_stored_entries` on flattened text from a `.json` record gives User/AI entries without raising; on a raw export stored as `.txt` it gives the export's entries.
- `tests/test_validation.py`: `validate_upload` returns `json` for a `.txt` export and `text` for `.txt` non-export JSON; `.json` errors are unchanged.
- An API test (existing upload test setup, classifier mocked): a `.txt` export is stored with User/AI entries and the same metrics as the `.json` upload.
- A backfill test: a record stored the old way (raw export as `.txt`, one `unknown` entry) gets proper entries after `backfill_usage_metrics`.
- The whole suite stays green (258 today).

## Tasks
1. Failing tests for the detector and the parsers, then `is_chatgpt_export`, `detect_format`, the `fmt` argument and `parse_stored_entries` in `parsers.py`.
2. Failing validation tests, then `validate_upload` returns the detected format.
3. `main.py`: pass the format from validation to both parsers; give `parse_stored_entries` to the backfill. API and backfill tests.
4. Verify: pytest, then in Docker the upload endpoint with the classifier mocked, using a temporary account and organisation that are deleted afterwards. A `.txt` export, a `.txt` non-export JSON, and an ordinary `.txt` and `.json` should all behave as described.
5. Final review by a separate reviewer, then commit.
