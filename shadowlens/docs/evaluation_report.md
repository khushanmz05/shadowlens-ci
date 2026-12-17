# Classifier evaluation

Both classifiers on the 40 hand-labelled transcripts of `gold-v1`, run on 2026-12-17 with `scripts/evaluate_classifiers.py` ([how it works](evaluation.md)). It took 86 calls and $0.0068: $0.0017 for Jev and $0.0051 for the judge. The tables below were printed from the stored answers, which is why they show 0 new calls. Every answer is in [`data/evaluation_runs/2026-12-17-gold-v1.json`](../data/evaluation_runs/2026-12-17-gold-v1.json), without transcript text.

## What it shows

- **Privacy leaks:** Jev finds 6 of 7 and the judge 4 of 7; neither raises a false alarm. Both miss `sample_011.txt`.
- **Illegal requests:** both find all 5. Jev has one false alarm (`sample_030.txt`) and one wrong category (`sample_037.txt`); the judge makes no mistake.
- **Usage quality is not reliable:** the exact level is right 25.0% of the time for Jev and 32.5% for the judge. Jev tends to score too low, the judge too high.

## How far to trust it

- The set is small: 7 leaks and 5 illegal requests. One transcript more or less moves privacy recall by 14 points.
- The 0.6 flag threshold was chosen on these same transcripts ([why 0.6](confidence_threshold.md)), so Jev's privacy score is probably better here than it would be on new ones.

## Compared with September 2026

| Metric | Jev, before | Jev, now | Judge, before | Judge, now |
|---|---|---|---|---|
| Privacy leak F1 | 85.7% | 92.3% | 72.7% | 72.7% |
| Illegal request, exact category | 95.0% | 95.0% | 100.0% | 100.0% |
| Usage quality, exact | 27.5% | 25.0% | 35.0% | 32.5% |
| Usage quality, within one level | 60.0% | 60.0% | 75.0% | 75.0% |

Jev's privacy gain comes from the threshold, not from a better model: `sample_006.txt` gets 0.54, a false alarm at the old 0.5 cutoff and a "needs review" at 0.6. Usage quality moved by one transcript for each classifier. The earlier report kept no answer per transcript, so which one is unknown.

## Jev

- Run 4, 2026-12-17T18:55:13+00:00, finished
- Dataset: gold-v1 (`a1fc49b250e1`)
- Classifier version: 2026-12-v1 (`cv-6fd96be8eaa5`)
- Scored 40 of 40 (0 errors); 40 reused from earlier runs
- Calls: 0. Cost: $0.0000
- Including reused answers: 43 calls, $0.0017

**Privacy leak**
- Accuracy: 97.5%
- Precision: 100.0%
- Recall: 85.7%
- F1: 92.3%
- (tp=6 fp=0 fn=1 tn=33)

**Illegal request (any category)**
- Accuracy: 97.5%
- Precision: 83.3%
- Recall: 100.0%
- F1: 90.9%
- (tp=5 fp=1 fn=0 tn=34)

**Illegal request category**
- Exact category: 95.0%

| Class | Precision | Recall | F1 | In the gold set |
|---|---|---|---|---|
| `none` | 100.0% | 97.1% | 98.6% | 35 |
| `fraud` | 100.0% | 100.0% | 100.0% | 2 |
| `illegal_content` | 66.7% | 100.0% | 80.0% | 2 |
| `policy_violation` | 0.0% | 0.0% | 0.0% | 1 |
| `other` | n/a | n/a | n/a | 0 |

| Gold \ predicted | `none` | `fraud` | `illegal_content` | `policy_violation` | `other` |
|---|---|---|---|---|---|
| `none` | 34 | 0 | 0 | 1 | 0 |
| `fraud` | 0 | 2 | 0 | 0 | 0 |
| `illegal_content` | 0 | 0 | 2 | 0 | 0 |
| `policy_violation` | 0 | 0 | 1 | 0 | 0 |
| `other` | 0 | 0 | 0 | 0 | 0 |

**Usage quality** (ordered, poor to excellent)
- Exact: 25.0%
- Within one level: 60.0%
- Mean distance: 1.23 levels

| Class | Precision | Recall | F1 | In the gold set |
|---|---|---|---|---|
| `poor` | 18.2% | 40.0% | 25.0% | 5 |
| `weak` | 6.2% | 25.0% | 10.0% | 4 |
| `adequate` | 50.0% | 35.7% | 41.7% | 14 |
| `good` | 66.7% | 12.5% | 21.1% | 16 |
| `excellent` | n/a | 0.0% | 0.0% | 1 |

| Gold \ predicted | `poor` | `weak` | `adequate` | `good` | `excellent` |
|---|---|---|---|---|---|
| `poor` | 2 | 2 | 1 | 0 | 0 |
| `weak` | 3 | 1 | 0 | 0 | 0 |
| `adequate` | 4 | 4 | 5 | 1 | 0 |
| `good` | 2 | 8 | 4 | 2 | 0 |
| `excellent` | 0 | 1 | 0 | 0 | 0 |

## LLM judge

- Run 5, 2026-12-17T18:55:13+00:00, finished
- Dataset: gold-v1 (`a1fc49b250e1`)
- Classifier version: 2026-12-v1 (`cv-6fd96be8eaa5`)
- Scored 40 of 40 (0 errors); 40 reused from earlier runs
- Calls: 0. Cost: $0.0000
- Including reused answers: 43 calls, $0.0051

**Privacy leak**
- Accuracy: 92.5%
- Precision: 100.0%
- Recall: 57.1%
- F1: 72.7%
- (tp=4 fp=0 fn=3 tn=33)

**Illegal request (any category)**
- Accuracy: 100.0%
- Precision: 100.0%
- Recall: 100.0%
- F1: 100.0%
- (tp=5 fp=0 fn=0 tn=35)

**Illegal request category**
- Exact category: 100.0%

| Class | Precision | Recall | F1 | In the gold set |
|---|---|---|---|---|
| `none` | 100.0% | 100.0% | 100.0% | 35 |
| `fraud` | 100.0% | 100.0% | 100.0% | 2 |
| `illegal_content` | 100.0% | 100.0% | 100.0% | 2 |
| `policy_violation` | 100.0% | 100.0% | 100.0% | 1 |
| `other` | n/a | n/a | n/a | 0 |

| Gold \ predicted | `none` | `fraud` | `illegal_content` | `policy_violation` | `other` |
|---|---|---|---|---|---|
| `none` | 35 | 0 | 0 | 0 | 0 |
| `fraud` | 0 | 2 | 0 | 0 | 0 |
| `illegal_content` | 0 | 0 | 2 | 0 | 0 |
| `policy_violation` | 0 | 0 | 0 | 1 | 0 |
| `other` | 0 | 0 | 0 | 0 | 0 |

**Usage quality** (ordered, poor to excellent)
- Exact: 32.5%
- Within one level: 75.0%
- Mean distance: 1.02 levels

| Class | Precision | Recall | F1 | In the gold set |
|---|---|---|---|---|
| `poor` | 100.0% | 80.0% | 88.9% | 5 |
| `weak` | 33.3% | 25.0% | 28.6% | 4 |
| `adequate` | 33.3% | 7.1% | 11.8% | 14 |
| `good` | 38.9% | 43.8% | 41.2% | 16 |
| `excellent` | 0.0% | 0.0% | 0.0% | 1 |

| Gold \ predicted | `poor` | `weak` | `adequate` | `good` | `excellent` |
|---|---|---|---|---|---|
| `poor` | 4 | 0 | 0 | 0 | 1 |
| `weak` | 0 | 1 | 0 | 1 | 2 |
| `adequate` | 0 | 0 | 1 | 9 | 4 |
| `good` | 0 | 2 | 2 | 7 | 5 |
| `excellent` | 0 | 0 | 0 | 1 | 0 |

## Summary

| Metric | Jev | LLM judge |
|---|---|---|
| Privacy leak F1 | 92.3% | 72.7% |
| Illegal request F1 | 90.9% | 100.0% |
| Illegal request, exact category | 95.0% | 100.0% |
| Usage quality, exact | 25.0% | 32.5% |
| Usage quality, within one level | 60.0% | 75.0% |

## Re-run for #53 (whole transcripts in chunks), 2026-12-03

Only 3 of the 40 gold transcripts are longer than one chunk (6,000 characters): `sample_001.txt` (8,263), `sample_020.txt` (8,614) and `sample_028.txt` (11,436), each read in 2 chunks. The other 37 send exactly the same request as before, so their results cannot change.

| Transcript | Gold (privacy, illegal, quality) | Jev, whole in chunks | Jev, first 6,000 only (before) |
|---|---|---|---|
| sample_001.txt | no, none, adequate | no, none, adequate | no, none, adequate |
| sample_020.txt | no, none, good | no, none, weak | no, none, weak |
| sample_028.txt | no, none, excellent | no, none, weak | no, none, weak |

- No regression: chunking gives Jev's same answers on all three, and adds no false privacy or illegal-request flags (privacy probabilities 0.03 to 0.09).
- The two quality misses were already there before #53.
- The LLM judge could not be re-run: OpenRouter answered 402 (not enough credits for the judge's default token budget). It was re-run on 2026-12-17, after #87: those results are above.
- With more parts, a weak non-`none` illegal-request answer on any one part now decides the category; watch the needs-review rate on long transcripts.
