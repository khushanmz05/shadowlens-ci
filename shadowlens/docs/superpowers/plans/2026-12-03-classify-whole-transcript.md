# #53: Classify the whole transcript

Issue #53 (Epic 2). Both classifiers cut the transcript to its first 6,000 characters (`classify.py`, `transcript[:6000]` in the Jev state and in the LLM judge prompt). Uploads can be 2 MB, so a privacy leak or an illegal request late in a long conversation is never seen, and the transcript still shows as "Clear" with nothing saying only part was checked. Usage metrics, meanwhile, cover the whole text.

## Global constraints
- Branch `53-classify-whole-transcript` from main at ee45bee (#85 merged).
- TDD. The classifiers' HTTP calls are mocked in every test; no test or Docker check calls OpenRouter.
- The frontend uses the impeccable skill and `DESIGN.md`.
- Docker check with a temporary account, organisation and transcripts, the classifier stubbed; all deleted afterwards.
- Commit locally; push only after you have tested.

## Decisions (the open ones are asked separately)
1. **Chunks.** A transcript longer than one chunk is split on line breaks (message boundaries), each chunk at most `SHADOWLENS_CLASSIFY_CHUNK_CHARS` characters (default 6,000, today's size). Each chunk after the first starts with the end of the previous one (up to 500 characters, on a line break), so a leak split across the boundary is still seen. A single line longer than a chunk is cut inside the line.
2. **Cap.** At most `SHADOWLENS_MAX_CLASSIFY_CHUNKS` chunks (default 10, so 60,000 characters). Anything past the cap is not classified and the transcript is marked partially analysed. Chunks are sent up to 4 at a time so a long transcript does not take 10 × the time.
3. **Combining the chunks:**
   - privacy leak: the highest probability of any chunk (flagged if any chunk is);
   - illegal request: the non-`none` category with the highest probability; `none` only if every chunk says none (its probability is the lowest `none` probability);
   - usage quality: see the question. Recommended: the chunks' labels averaged, weighted by chunk length, rounded to the nearest label. No extra call.
   - Each chunk keeps the Jev → LLM judge fallback. If chunks used different classifiers, `classifier_used` says so (`jev+llm_judge`). If any chunk fails with both, the upload fails as today (no half result).
4. **Short transcripts are unchanged:** one chunk, one call, the same request as today.
5. **What is stored** (new columns on `transcripts`, kept after the conversation is purged, since they describe the analysis not the text): `classified_chars`, `total_chars`, `classify_calls`.
6. **Older transcripts:** see the question. Recommended: no re-classification (it would cost calls on real data). Those longer than 6,000 characters whose content is still there get `classified_chars = 6000` and `total_chars` set on upgrade, so they show as partially analysed honestly. Already purged ones are left unknown.
7. **Shown:**
   - transcript page: "Partially analysed: the first 60,000 of 84,512 characters" when not everything was classified, and "Analysed in 3 parts" in the classifier details for long ones;
   - the per-transcript PDF and the findings report PDF say the same (the report counts how many transcripts were partially analysed);
   - the transcript list and filters do not change.
8. **Cost and accuracy:** see the question. `docs/classification.md` (or the README classifier section) documents calls per transcript (1 per chunk, ⌈length / ~5,500⌉ up to the cap). The gold set has 3 transcripts over 6,000 characters (the other 37 send exactly the same request as before); recommended: re-run the evaluation on those 3 with both classifiers (about 10 paid calls), and note the result in `docs/evaluation_report.md`.

## Tests (TDD), `tests/test_classify_chunks.py` (new)
- Splitting: short text is one chunk identical to the input; long text splits on line breaks within the size; overlap; an overlong line; the cap and what it leaves out.
- Combining: privacy max; illegal highest non-none, none only when all none; usage quality weighted; mixed classifiers named.
- A transcript with a privacy leak only near the end is flagged (classifier mocked to flag only the chunk containing it).
- A short transcript makes exactly one call with the same payload as before (`transcript` state and prompt unchanged).
- A failing chunk fails the whole classification.
- Storage: the three columns are saved, returned on the transcript, survive the purge; the upgrade fills older long transcripts once.
- Existing classifier, upload, ingest and report tests stay green (475 today).

## Tasks
1. `classify.py`: `split_transcript`, `combine_results`, `classify_transcript` over chunks with the cap and a small thread pool; the per-classifier functions no longer cut at 6,000.
2. `db.py`: the columns, the upgrade, saving and returning them.
3. `main.py`, `report_pdf.py`: coverage on the transcript and in both PDFs.
4. Frontend (impeccable): the partial-analysis notice on the transcript page; lib helper with node tests.
5. Docs: classifier section (chunks, cap, settings, cost), `docs/data_model.md`, evaluation note.
6. Verify: pytest, frontend tests, tsc, lint, contrast, detector; Docker with a stubbed classifier and a long transcript; screenshots desktop and phone; delete the temporary data.
7. Final review by a separate reviewer (opus), then commit.

## Amendments during the build
- The transcript page shows a "Characters analysed" fact (all, in how many parts, or the first N of M) and a notice when partial.
- The evaluation script classifies in chunks like the app (`classify_in_chunks`).
- Evaluation re-run (3 long gold transcripts): Jev gives the same answers in chunks as on the first 6,000 characters; the LLM judge could not run (OpenRouter 402, credits).
- After the review:
  - a chunk its classifier flagged flags the transcript, as it would alone;
  - uploads classify in a worker thread (as ingestion already did), and nginx waits up to 300 s;
  - one failed chunk cancels the chunks not started yet;
  - chunks overlap mid-line when a line is longer than the overlap; whitespace-only tails are neither a call nor "partial";
  - each chunk's answer is kept in `raw_result` (`_chunks`);
  - `docs/legal_consent.md` 6.1 says how much text goes to OpenRouter; the README cost formula is exact.

## Left for later
- Re-classifying older long transcripts on demand (an admin button), if wanted.
- Judging usage quality on a summary of the whole conversation instead of averaging chunks.
- Showing which part of a transcript a finding came from.
- An overall time limit per transcript, and `max_tokens` on the LLM judge (it fails with 402 when credits are low).
- A minimum probability before one part's illegal-request category overrides `none`.
