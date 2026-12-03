"""Issue #53: long transcripts are classified in chunks, not cut at 6,000 characters."""
import pytest

from app import classify
from app import db as db_module

CLEAR = {
    "privacy_leak": {"flag": False, "zone": "cleared", "probability": 0.02},
    "illegal_request": {"category": "none", "probability": 0.9},
    "usage_quality": {"label": "good", "notes": ""},
    "_classifier_used": "jev",
}


def result(privacy=0.02, category="none", category_p=0.9, quality="good", used="jev"):
    return {
        "privacy_leak": {"flag": privacy >= 0.6, "zone": "x", "probability": privacy},
        "illegal_request": {"category": category, "probability": category_p},
        "usage_quality": {"label": quality, "notes": ""},
        "_classifier_used": used,
    }


def lines(count, width=99):
    return "\n".join(f"User: line {i:05d} " + "x" * (width - 17) for i in range(count))


# --- splitting ----------------------------------------------------------------------------

def test_a_short_transcript_is_one_chunk_identical_to_the_input():
    text = "User: hi\nAI: hello"
    chunks, covered = classify.split_transcript(text, size=6000, overlap=500, cap=10)
    assert chunks == [text] and covered == len(text)


def test_long_text_splits_on_line_breaks_within_the_size_with_overlap():
    text = lines(200)   # about 20,000 characters, 100 per line
    chunks, covered = classify.split_transcript(text, size=6000, overlap=500, cap=10)
    assert covered == len(text) and len(chunks) > 3
    assert all(len(chunk) <= 6000 for chunk in chunks)
    for chunk in chunks:
        assert chunk.startswith("User: line ") and chunk.endswith("x")  # whole lines only
    # Each chunk after the first repeats the end of the previous one.
    for previous, chunk in zip(chunks, chunks[1:]):
        first_line = chunk.split("\n", 1)[0]
        assert first_line in previous
        assert len(chunk.split("\n" + previous.rsplit("\n", 1)[-1])[0]) <= 600
    # Nothing is lost: every line is in some chunk.
    assert all(any(line in chunk for chunk in chunks) for line in text.split("\n"))


def test_a_line_longer_than_a_chunk_is_cut_inside_the_line():
    text = "User: " + "y" * 15000
    chunks, covered = classify.split_transcript(text, size=6000, overlap=500, cap=10)
    assert covered == len(text)
    assert all(len(chunk) <= 6000 for chunk in chunks) and len(chunks) == 3


def test_the_cap_limits_the_chunks_and_reports_what_was_covered():
    text = lines(1000)   # about 100,000 characters
    chunks, covered = classify.split_transcript(text, size=6000, overlap=500, cap=3)
    assert len(chunks) == 3
    assert 15000 < covered < 18001
    assert text[:covered].endswith(chunks[-1])


# --- combining ----------------------------------------------------------------------------

def test_privacy_is_the_highest_chunk():
    combined = classify.combine_results([result(privacy=0.1), result(privacy=0.8), result(privacy=0.3)], [1, 1, 1])
    assert combined["privacy_leak"]["probability"] == 0.8 and combined["privacy_leak"]["flag"] is True
    assert combined["privacy_leak"]["zone"] == "flagged"


def test_illegal_is_the_most_likely_violation_and_none_only_when_every_chunk_says_none():
    combined = classify.combine_results([
        result(category="none", category_p=0.95),
        result(category="fraud", category_p=0.4),
        result(category="policy_violation", category_p=0.7),
    ], [1, 1, 1])
    assert combined["illegal_request"] == {"category": "policy_violation", "probability": 0.7}
    clean = classify.combine_results([result(category_p=0.95), result(category_p=0.8)], [1, 1])
    assert clean["illegal_request"] == {"category": "none", "probability": 0.8}


def test_usage_quality_is_the_length_weighted_average_label():
    # poor=0 … excellent=4: (0 * 1000 + 4 * 3000) / 4000 = 3 -> good
    combined = classify.combine_results([result(quality="poor"), result(quality="excellent")], [1000, 3000])
    assert combined["usage_quality"]["label"] == "good"
    even = classify.combine_results([result(quality="weak"), result(quality="good")], [100, 100])
    assert even["usage_quality"]["label"] == "adequate"


def test_mixed_classifiers_are_named():
    combined = classify.combine_results([result(), result(used="llm_judge:openai/gpt-4o-mini")], [1, 1])
    assert combined["_classifier_used"] == "jev+llm_judge:openai/gpt-4o-mini"
    assert classify.combine_results([result(), result()], [1, 1])["_classifier_used"] == "jev"


# --- classify_transcript ------------------------------------------------------------------

def test_a_leak_near_the_end_of_a_long_transcript_is_flagged(monkeypatch):
    text = lines(300) + "\nUser: my card number is 4111 1111 1111 1111\nAI: noted"
    monkeypatch.setattr(classify, "classify_with_jev",
                        lambda chunk: result(privacy=0.97 if "4111" in chunk else 0.02))
    combined = classify.classify_transcript(text)
    assert combined["privacy_leak"]["flag"] is True
    assert combined["_coverage"]["classified_chars"] == len(text) == combined["_coverage"]["total_chars"]
    assert combined["_coverage"]["calls"] > 1


def test_a_short_transcript_makes_one_call_with_the_same_request_as_before(monkeypatch):
    sent = []

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return {"answers": {
                "privacy_leak": {"noul": 0.01},
                "illegal_request": {"choice": "none", "probabilities": {"none": 0.9}},
                "usage_quality": {"probabilities": {"3": 0.9}, "legend": {"3": "good"}},
            }}
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(classify.requests, "post", lambda url, **kwargs: sent.append(kwargs["json"]) or Reply())
    text = "User: hi\nAI: hello"
    combined = classify.classify_transcript(text)
    assert len(sent) == 1 and sent[0]["state"] == {"transcript": text}
    assert combined["_coverage"] == {"classified_chars": len(text), "total_chars": len(text), "calls": 1}
    assert combined["_classifier_used"] == "jev"


def test_the_classifiers_no_longer_cut_at_6000(monkeypatch):
    sent = []

    class Boom(Exception):
        pass

    def post(url, **kwargs):
        sent.append(kwargs["json"])
        raise Boom()
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(classify.requests, "post", post)
    text = "User: " + "z" * 6500
    for call in (classify.classify_with_jev, classify.classify_with_llm_judge):
        with pytest.raises(Boom):
            call(text)
    assert sent[0]["state"]["transcript"] == text
    assert text in sent[1]["messages"][0]["content"]


def test_a_failing_chunk_fails_the_whole_classification(monkeypatch):
    def jev(chunk):
        if "line 00250" in chunk:
            raise RuntimeError("jev down")
        return result()
    monkeypatch.setattr(classify, "classify_with_jev", jev)
    monkeypatch.setattr(classify, "classify_with_llm_judge", lambda chunk: (_ for _ in ()).throw(RuntimeError("judge down")))
    with pytest.raises(classify.ClassificationError):
        classify.classify_transcript(lines(300))


def test_the_cap_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("SHADOWLENS_MAX_CLASSIFY_CHUNKS", "2")
    monkeypatch.setenv("SHADOWLENS_CLASSIFY_CHUNK_CHARS", "3000")
    calls = []
    monkeypatch.setattr(classify, "classify_with_jev", lambda chunk: calls.append(chunk) or result())
    text = lines(300)
    combined = classify.classify_transcript(text)
    assert len(calls) == 2 and all(len(c) <= 3000 for c in calls)
    assert combined["_coverage"]["classified_chars"] < combined["_coverage"]["total_chars"] == len(text)


# --- storage ------------------------------------------------------------------------------

@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setattr(db_module, "DB_PATH", str(tmp_path / "test.db"))
    db_module.init_db()
    conn = db_module.get_conn()
    conn.execute("INSERT INTO organisations (id, name, created_at) VALUES (1, 'Acme', 'x')")
    conn.commit()
    conn.close()


def test_coverage_is_stored_returned_and_kept_after_the_purge(database):
    stored = {**CLEAR, "_coverage": {"classified_chars": 60000, "total_chars": 84512, "calls": 10}}
    saved = db_module.save_transcript("long.txt", "User: hi", stored, organisation_id=1)
    record = db_module.get_transcript(saved["id"])
    assert (record["classified_chars"], record["total_chars"], record["classify_calls"]) == (60000, 84512, 10)
    conn = db_module.get_conn()
    conn.execute("UPDATE transcripts SET content = NULL, content_purged_at = 'x' WHERE id = ?", (saved["id"],))
    conn.commit()
    conn.close()
    assert db_module.get_transcript(saved["id"])["classified_chars"] == 60000
    listed = next(r for r in db_module.list_transcripts() if r["id"] == saved["id"])
    assert listed["classified_chars"] == 60000 and listed["total_chars"] == 84512


def test_older_long_transcripts_are_marked_partial_once_on_upgrade(database):
    conn = db_module.get_conn()
    conn.execute(
        "INSERT INTO transcripts (filename, content, uploaded_at, organisation_id) VALUES"
        " ('old-long.txt', ?, '2026-01-01T00:00:00+00:00', 1),"
        " ('old-short.txt', 'User: hi', '2026-01-01T00:00:00+00:00', 1),"
        " ('old-purged.txt', NULL, '2026-01-01T00:00:00+00:00', 1)",
        ("a" * 9000,),
    )
    conn.execute("DELETE FROM schema_migrations WHERE name = 'mark_partially_classified'")
    conn.commit()
    conn.close()
    db_module.init_db()
    rows = {r["filename"]: r for r in db_module.list_transcripts()}
    assert (rows["old-long.txt"]["classified_chars"], rows["old-long.txt"]["total_chars"]) == (6000, 9000)
    assert (rows["old-short.txt"]["classified_chars"], rows["old-short.txt"]["total_chars"]) == (8, 8)
    assert rows["old-purged.txt"]["classified_chars"] is None


# --- after the review ---------------------------------------------------------------------

def test_a_chunk_flagged_by_its_classifier_flags_the_transcript():
    judge = {**result(privacy=0.4), "privacy_leak": {"flag": True, "probability": 0.4}}
    combined = classify.combine_results([result(privacy=0.1), judge], [1, 1])
    assert combined["privacy_leak"]["flag"] is True and combined["privacy_leak"]["zone"] == "flagged"


def test_chunk_results_are_kept_for_the_record():
    combined = classify.combine_results([result(privacy=0.1), result(privacy=0.7)], [1, 1])
    assert [c["privacy_leak"]["probability"] for c in combined["_chunks"]] == [0.1, 0.7]


def test_trailing_whitespace_does_not_make_a_transcript_partial_or_cost_a_call():
    text = lines(119) + "\n\n\n"
    chunks, covered = classify.split_transcript(text, size=6000, overlap=500, cap=10)
    assert covered == len(text)
    assert all(chunk.strip() for chunk in chunks)
    capped, covered = classify.split_transcript(lines(60) + "\n  \n", size=6000, overlap=500, cap=1)
    assert covered == len(lines(60) + "\n  \n")


def test_long_lines_still_overlap_mid_line_and_a_tiny_tail_joins_the_previous_chunk():
    text = "User: " + "w" * 9000
    chunks, _ = classify.split_transcript(text, size=6000, overlap=500, cap=10)
    assert len(chunks) == 2 and chunks[1].startswith(text[6000 - 500:6000])
    tail, covered = classify.split_transcript("a" * 6050, size=6000, overlap=500, cap=10)
    assert covered == 6050 and min(len(c) for c in tail) > 50


def test_one_failed_chunk_stops_the_remaining_calls(monkeypatch):
    import threading
    calls = []
    lock = threading.Lock()

    def jev(chunk):
        with lock:
            calls.append(chunk)
        raise RuntimeError("down")
    monkeypatch.setattr(classify, "classify_with_jev", jev)
    monkeypatch.setattr(classify, "classify_with_llm_judge", jev)
    monkeypatch.setattr(classify, "PARALLEL_CHUNKS", 1)
    with pytest.raises(classify.ClassificationError):
        classify.classify_transcript(lines(600))
    assert len(calls) <= 2   # the first chunk's Jev and judge, nothing after
