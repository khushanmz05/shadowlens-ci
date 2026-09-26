# Architecture

```
 Admin uploads transcript (web UI)
            |
            v
   FastAPI backend (/api/transcripts)
            |
            v
   Classification engine (backend/app/classify.py)
       |
       |--> Jev (via OpenRouter, typesafe/jev-1.13)
       |      - Noul:   "contains sensitive/private data?"
       |      - Choice: "illegal request category?"
       |      - Score:  "usage quality rubric position?"
       |      fast + cheap, runs on every transcript
       |
       '--> LLM judge (via OpenRouter, e.g. gpt-4o-mini)
              used as: (a) fallback while Jev integration is unverified,
                        (b) accuracy baseline to compare Jev against
            |
            v
        SQLite (dev) -> Postgres (later)
            |
            v
   Admin dashboard (list + flagged-incidents view)
```

## Why two classifiers

Jev (TypeSafe's "System One" decision model) returns typed answers with
probabilities instead of generated text -- much faster and cheaper per
transcript than asking a full LLM to reason through the same three questions.
That matters once you're classifying transcripts at volume, not one at a time.

The LLM judge exists for two reasons:
1. It keeps the whole pipeline working even before the Jev integration above
   is confirmed to be wired correctly.
2. It gives you a second, independent classification to measure Jev's
   accuracy against -- useful evidence for your final report (see Epic 4 in
   the backlog).

## Known gaps (intentional, for now)

- No auth yet
- SQLite instead of Postgres
- No transcript-format parser beyond plain text
- Jev request shape is unverified against live docs

None of these block getting a working demo running this week -- they're
listed here so they don't get forgotten.
