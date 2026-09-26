# Backlog

How to use this: create one GitHub Issue per bullet below, label it with its
epic, and add it to a GitHub Project board with columns `Backlog / In Progress
/ Done`. Each epic below can also be a GitHub Milestone.

## Epic 1 — Transcript Ingestion
- [x] Upload endpoint (`POST /api/transcripts`) — done in scaffold
- [ ] Parser for ChatGPT JSON export format (currently only handles plain text)
- [ ] Bulk upload (multiple files at once)
- [ ] Basic file validation (size limits, format detection)

## Epic 2 — Classification Engine (the core POC)
- [x] OpenRouter integration + LLM-judge fallback — done in scaffold
- [ ] Confirm and fix the Jev request/response shape against current docs
- [ ] Structured JSON output validation (guard against malformed model output)
- [ ] Accuracy evaluation: label a sample of LMSYS-Chat-1M or WildChat
      conversations by hand, run both classifiers, compare precision/recall
- [ ] Decide and document the confidence threshold for auto-flag vs. human review

## Epic 3 — Admin Dashboard
- [ ] Replace the bare-bones frontend with a real UI (auth, styling)
- [ ] Flagged-incidents feed (sorted by severity/recency)
- [ ] Usage-quality trends view (per team/user, over time)
- [ ] Filters: date range, team, severity

## Epic 4 — Data & Evaluation
- [ ] Pull a labeled subset from LMSYS-Chat-1M / WildChat for testing
- [ ] Build a small hand-labeled "gold" set for privacy-leak and illegal-request
      categories (10-30 examples is enough to start)
- [ ] Precision/recall report: Jev vs. LLM-judge baseline
- [ ] Write up findings — this becomes a real section of your final report

## Epic 5 — Governance & Ethics
- [ ] Data retention policy for uploaded transcripts (how long, who can access)
- [ ] Access control: admin vs. manager roles
- [ ] Short write-up: legal/consent basis for reviewing employee AI transcripts
      (useful both for your final report and for anticipating tutor questions)

## Suggested order for the first few weeks
1. Get the scaffold running locally (Epic 1 partially done already)
2. Get an OpenRouter key, confirm the LLM-judge fallback actually returns
   sensible JSON on a real transcript
3. Investigate and fix the Jev call shape (Epic 2)
4. Pull ~20 labeled examples from a public dataset and manually check both
   classifiers against them (Epic 4) — this gives you your first real evidence
   for the tutor that the system works
5. Only then invest in the dashboard UI (Epic 3) — it's the least risky part
   technically, so it's fine to leave for last
