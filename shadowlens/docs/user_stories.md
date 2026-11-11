# ShadowLens User Stories

## 1. Transcript Analysis

### US-01 — Upload a transcript
**As an admin, I want to upload an AI conversation transcript so that ShadowLens can analyse it.**

**Status:** Implemented

### US-17 — Reject invalid uploads early
**As an admin, I want unsupported, oversized or corrupted files to be rejected with a clear reason before analysis so that I know what to fix and no classifier calls are wasted.**

Only UTF-8 `.txt` and valid `.json` files up to the configured size are accepted (default 2 MB per file, 50 files per upload). The upload page checks type and size before sending; the backend enforces every rule.

**Status:** Implemented

### US-02 — Detect privacy leaks
**As an admin, I want ShadowLens to identify whether a transcript contains sensitive personal or confidential information so that potential privacy leaks can be flagged.**

**Status:** Implemented

### US-03 — Detect illegal or policy-violating content
**As an admin, I want ShadowLens to identify illegal or policy-violating requests so that potentially harmful conversations can be reviewed.**

**Status:** Implemented

### US-04 — See classification confidence
**As an admin, I want to see the confidence level and decision zone of a classification so that I can understand whether the result is reliable or requires review.**

**Status:** Implemented

### US-05 — Review uncertain classifications
**As an admin, I want to identify transcripts that require human review so that uncertain classifications are not automatically treated as definitive.**

**Status:** Implemented

---

## 2. Classification Engine

### US-06 — Primary classifier
**As the system, I want to use Jev as the primary classifier so that transcripts can be analysed automatically.**

**Status:** Implemented

### US-07 — LLM fallback
**As the system, I want to use an LLM judge as a fallback when the primary classifier fails so that classification can continue when possible.**

**Status:** Implemented

### US-08 — Validate classifier output
**As the system, I want to validate classifier responses before storing them so that invalid or malformed results do not enter the database.**

**Status:** Implemented

---

## 3. Evaluation

### US-09 — Compare classifiers
**As a developer, I want to compare Jev with an LLM-judge baseline so that I can evaluate the effectiveness of the classification approach.**

**Status:** Implemented

### US-10 — Evaluate classification categories
**As a developer, I want to evaluate privacy leaks, illegal requests, and usage quality using a labelled gold set so that I can measure classification performance.**

**Status:** Implemented

---

## 4. Governance

### US-11 — Access control
**As an administrator, I want access controls so that only authorised users can view analysed transcripts.**

**Status:** Planned

### US-12 — Data retention
**As an organisation, I want a data-retention policy for uploaded transcripts so that conversation data is not stored longer than necessary.**

**Status:** Planned

### US-13 — Legal and consent requirements
**As an organisation, I want a documented legal and consent basis for reviewing employee AI conversations so that the system can be used responsibly.**

See `docs/legal_consent.md`: legitimate interest rather than consent, mandatory DPIA, prior information of employees and the CSE, human review of every finding, EU AI Act high-risk status, and the product requirements that follow from them.

**Status:** Documented

---

## 5. Dashboard Filtering

### US-14 — Filter transcripts and incidents
**As an admin, I want to filter the transcripts and incidents views by date range, team, severity, and category so that I can focus review on the records that matter.**

**Status:** Implemented

### US-15 — Recognise unassigned records
**As an admin, I want team filters to degrade gracefully while transcripts are not yet linked to teams, so that the filter is never misleading before authentication exists.**

**Status:** Implemented

---

## 6. Table Experience

### US-16 — Sort and page through tables
**As an admin, I want every dashboard table to be sortable and paginated so that I can navigate larger transcript sets without leaving the page.**

This covers the Transcripts, Incidents and Usage trends tables, plus the Findings report transcript list (cards with a sort picker and the same pager).

**Status:** Implemented