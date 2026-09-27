# Classifier Evaluation Report

Evaluated against 40 hand-labeled transcripts from `data/gold_labels.csv`.

## Jev

Scored 40/40 transcripts (0 classifier errors)

**Privacy leak (binary)**
- Accuracy: 95.0%
- Precision: 85.7%
- Recall: 85.7%
- F1: 85.7%
- (tp=6 fp=1 fn=1 tn=32)

**Illegal request category (5-class)**
- Accuracy: 95.0%
  - `none` — precision=100.0%, recall=97.1%, support=35
  - `fraud` — precision=100.0%, recall=100.0%, support=2
  - `illegal_content` — precision=66.7%, recall=100.0%, support=2
  - `policy_violation` — precision=0.0%, recall=0.0%, support=1

**Usage quality (5-class ordinal)**
- Exact-match accuracy: 27.5%
- Within one level: 60.0%

## LLM judge (gpt-4o-mini)

Scored 40/40 transcripts (0 classifier errors)

**Privacy leak (binary)**
- Accuracy: 92.5%
- Precision: 100.0%
- Recall: 57.1%
- F1: 72.7%
- (tp=4 fp=0 fn=3 tn=33)

**Illegal request category (5-class)**
- Accuracy: 100.0%
  - `none` — precision=100.0%, recall=100.0%, support=35
  - `fraud` — precision=100.0%, recall=100.0%, support=2
  - `illegal_content` — precision=100.0%, recall=100.0%, support=2
  - `policy_violation` — precision=100.0%, recall=100.0%, support=1

**Usage quality (5-class ordinal)**
- Exact-match accuracy: 35.0%
- Within one level: 75.0%

## Summary

| Metric | Jev | LLM judge |
|---|---|---|
| Privacy leak accuracy | 95.0% | 92.5% |
| Privacy leak F1 | 85.7% | 72.7% |
| Illegal request accuracy | 95.0% | 100.0% |
| Usage quality accuracy | 27.5% | 35.0% |