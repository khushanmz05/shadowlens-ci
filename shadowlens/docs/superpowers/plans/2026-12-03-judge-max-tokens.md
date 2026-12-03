# #87: The LLM judge asks for a bounded answer

Found while re-running the evaluation for #53. The LLM judge (the fallback when Jev fails) sends no `max_tokens`, so OpenRouter reserves the model's default (16,384 tokens for gpt-4o-mini) and refuses the request with 402 when the account's credits can't cover that reservation. The answer is a small JSON object (about 60 tokens), so the fallback fails for a reason that has nothing to do with the request.

## Global constraints
- Branch `87-judge-max-tokens` from main at 37d4bb6 (#86 merged).
- TDD; the HTTP call is mocked, no test calls OpenRouter.
- No frontend change.
- Commit locally; push only after you have tested.

## Decisions
1. The judge request sets `max_tokens`, default 300: five times the expected answer, so a verbose `notes` sentence still fits. `SHADOWLENS_JUDGE_MAX_TOKENS` changes it (minimum 100).
2. If the answer is cut by the limit (`finish_reason: "length"`), the judge raises a clear error ("answer cut at N tokens") instead of a JSON parse error, so the fallback reason says what happened.
3. Jev's request is unchanged (the Decisions API has no token budget).
4. Docs: README classifier section (the setting, and why).

## Tests (TDD), in `tests/test_classify_chunks.py` or a new `tests/test_judge.py`
- The judge request carries `max_tokens` 300 by default and the environment value when set; invalid or too small values fall back.
- A cut answer (`finish_reason: "length"`) raises `ClassificationError` naming the limit.
- A normal answer still parses as before.
- The whole suite stays green (497 today).

## Verify
- pytest.
- One real judge call on a short synthetic transcript ("User: hi / AI: hello") to confirm OpenRouter accepts the request now (1 paid call, a few tokens).

## Left for later
- Telling admins in the app when the classifier fails for lack of credits.
