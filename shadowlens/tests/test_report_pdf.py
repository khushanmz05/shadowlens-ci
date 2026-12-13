"""The findings PDF (issue #67, PR 5): the same real counts as the Reports page.

report_pdf writes uncompressed text (Tj), so lines can be checked as bytes.
"""
from app import report_pdf


def _t(tid, privacy=None, category="none", illegal=None, verdict=None, flag=0):
    record = {"id": tid, "filename": f"t{tid}.txt", "privacy_leak_prob": privacy, "privacy_leak_flag": flag,
              "illegal_request_category": category, "illegal_request_prob": illegal, "verdict": None}
    if verdict:
        record["verdict"] = {"verdict": verdict, "decided_by_name": "Ana", "decided_at": "2026-11-20T10:00:00+01:00"}
    return record


RECORDS = [
    _t(1, privacy=0.93, flag=1, verdict="confirmed"),       # privacy leak, flagged, confirmed
    _t(2, privacy=0.42),                                    # privacy leak, needs review, awaiting
    _t(3, privacy=0.05, category="fraud", illegal=0.71, verdict="false_alarm"),
    _t(4, privacy=0.05, category="fraud", illegal=0.82, verdict="confirmed"),
    _t(5, privacy=0.05),                                    # cleared, no hazard
]


def test_summary_has_the_real_verdict_counts():
    pdf = report_pdf.build_findings_pdf(RECORDS)
    for line in (b"Analysed transcripts: 5", b"Confirmed incidents: 2", b"False alarms: 1", b"Awaiting a verdict: 1"):
        assert line in pdf


def test_by_hazard_lines_use_the_app_labels():
    pdf = report_pdf.build_findings_pdf(RECORDS)
    assert b"- Privacy leak: 2 predicted, 1 confirmed, 0 false alarms, 1 awaiting a verdict" in pdf
    assert b"- Fraud: 2 predicted, 1 confirmed, 1 false alarm, 0 awaiting a verdict" in pdf
    assert b"- Illegal content: 0 predicted, 0 confirmed, 0 false alarms, 0 awaiting a verdict" in pdf


def test_each_transcript_shows_level_hazard_and_verdict():
    pdf = report_pdf.build_findings_pdf(RECORDS)
    assert b"- Level: Flagged; hazard: Privacy leak; confidence: 93.0%" in pdf
    assert b"- Level: Cleared; hazard: none; confidence: Not available" in pdf
    assert b"- Verdict: Confirmed incident by Ana on 2026-11-20" in pdf
    assert b"- Verdict: Not reviewed" in pdf


def test_no_findings_feed_wording():
    pdf = report_pdf.build_findings_pdf(RECORDS)
    assert b"feed" not in pdf.lower()


def test_empty_report():
    pdf = report_pdf.build_findings_pdf([])
    assert b"Analysed transcripts: 0" in pdf and b"No analysed transcripts are available." in pdf


# --- partial analysis (issue #53) ---------------------------------------------------------

def test_partially_analysed_transcripts_are_named_and_counted():
    partial = {**_t(6, privacy=0.05), "classified_chars": 60000, "total_chars": 84512}
    whole = {**_t(7, privacy=0.05), "classified_chars": 900, "total_chars": 900}
    pdf = report_pdf.build_findings_pdf([*RECORDS, partial, whole])
    assert b"Partially analysed transcripts: 1" in pdf
    assert b"- Partially analysed: the first 60,000 of 84,512 characters" in pdf
    assert pdf.count(b"Partially analysed") == 2


def test_no_partial_line_when_everything_was_analysed():
    assert b"Partially analysed" not in report_pdf.build_findings_pdf(RECORDS)


def test_each_transcript_names_its_classifier_version():
    pdf = report_pdf.build_findings_pdf([{**_t(8, privacy=0.05), "classifier_version_name": "2026-12-v1"}, _t(9, privacy=0.05)])
    assert b"- Classifier: 2026-12-v1" in pdf
    assert pdf.count(b"- Classifier:") == 1
