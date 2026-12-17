# Confidence Threshold Decision

## Decision
ShadowLens uses a three-tier system for the privacy_leak signal, based on
Jev's calibrated probability, rather than a single binary cutoff:

| Zone | Probability | Action |
|---|---|---|
| Auto-flag | >= 0.6 | Shown as a confirmed incident on the dashboard |
| Needs review | 0.15 - 0.6 | Queued for human review, not auto-decided |
| Auto-clear | < 0.15 | No action taken |

## Evidence

Threshold sweep against the 40-transcript hand-labeled gold set
(run 2026-09-28; `python scripts/investigate_run.py thresholds RUN_ID` gives the
same table from a stored run, without new calls):

| Threshold | Precision | Recall | F1 | Flagged |
|---|---|---|---|---|
| 0.3 | 66.7% | 85.7% | 75.0% | 9 |
| 0.4 | 75.0% | 85.7% | 80.0% | 8 |
| 0.5 | 85.7% | 85.7% | 85.7% | 7 |
| 0.6 | 100.0% | 85.7% | 92.3% | 6 |
| 0.7-0.9 | 100.0% | 85.7% | 92.3% | 6 |

The raw probability distribution shows a clear gap: 6 real leaks cluster
at 0.94-0.99, while everything else (including all false positives) sits
at 0.50 or below. This gap is what the 0.6 / 0.15 boundaries are built on,
not an arbitrary round number.

## Why not just pick 0.9 for maximum precision?
Thresholds from 0.6 to 0.9 perform identically on this gold set (same
precision, recall, and flagged count) -- there's no evidence 0.9 is any
safer than 0.6 here, and a lower threshold within that plateau is more
conservative against unseen data where the gap might not be as clean.

## Known limitation
One real privacy leak in the gold set (a lab-result transcript with a
patient's identifiable medical record) was scored at only 0.09 by Jev --
confidently wrong, not just under-confident. No threshold adjustment
catches this case; it would need to be caught by the "needs review" queue
via some other means (e.g. random sampling of auto-cleared transcripts),
or by improving the underlying classification itself. This is disclosed
here rather than hidden, since it's a genuine accuracy ceiling on the
current approach, not a tuning problem.

## What this means for the product
The "needs review" tier is the operationally important one: instead of
forcing a binary yes/no on every transcript, the admin dashboard should
surface a distinct queue for the 0.15-0.6 probability band, since that's
precisely where Jev's own confidence signals genuine ambiguity.