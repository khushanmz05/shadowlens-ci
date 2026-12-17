"""Issue #94: finding out where and why a stored run is wrong, without new calls."""
import hashlib
import json
import pathlib

import pytest

from app import classify
from app.evaluation import datasets, investigate, runner, store

ROOT = pathlib.Path(__file__).resolve().parents[1]


def sample(name, gold, answer, p=0.9, illegal_p=0.8, chars=100, error=None):
    """gold and answer: (privacy, illegal, quality)."""
    fields = ("privacy_leak", "illegal_request", "usage_quality")
    return {
        "name": name, "text_sha256": name, "gold": dict(zip(fields, gold)),
        "prediction": dict(zip(fields, answer)) if answer else None,
        "probabilities": {"privacy_leak": p, "illegal_request": illegal_p} if answer else None,
        "chars": chars if answer else None, "error": error, "cached": False,
    }


def a_run(*samples, id=1, sha="d" * 64):
    return {"id": id, "dataset_id": "tiny-v1", "dataset_sha256": sha, "classifier": "jev",
            "version_id": f"cv-{id}", "version_name": f"v{id}", "samples_total": len(samples),
            "version_config": {"thresholds": {"flag": 0.6, "review": 0.15}}, "samples": list(samples)}


RUN = a_run(
    sample("ok", (False, "none", "good"), (False, "none", "good"), p=0.1),
    sample("missed", (True, "none", "good"), (False, "none", "good"), p=0.1, chars=9000),
    sample("alarm", (False, "none", "good"), (True, "none", "weak"), p=0.7),
    sample("category", (False, "fraud", "poor"), (False, "other", "poor"), p=0.0, illegal_p=0.55),
    sample("failed", (True, "fraud", "poor"), None, error="Timeout"),
)


def names(found):
    return [s["name"] for s in found]


# --- disagreements -----------------------------------------------------------------

def test_disagreements_say_what_is_wrong_and_how_sure_the_classifier_was():
    found = investigate.disagreements(RUN)
    assert names(found) == ["missed", "alarm", "category"]   # not the right one, not the error
    assert found[0]["wrong"] == [{"field": "privacy_leak", "gold": True, "predicted": False, "confidence": 0.9}]
    assert [w["field"] for w in found[1]["wrong"]] == ["privacy_leak", "usage_quality"]
    assert found[1]["wrong"][1]["confidence"] is None


@pytest.mark.parametrize("filters, expected", [
    ({"field": "privacy_leak"}, ["missed", "alarm"]),
    ({"field": "usage_quality"}, ["alarm"]),
    ({"category": "fraud"}, ["category"]),       # the gold label
    ({"category": "other"}, ["category"]),       # the answer
    ({"category": "none"}, []),                  # right on the category: not a disagreement on it
    ({"quality": "weak"}, ["alarm"]),
    ({"quality": "good"}, ["alarm"]),
    ({"min_chars": 9000}, ["missed"]),
    ({"max_chars": 8999}, ["alarm", "category"]),
    ({"min_confidence": 0.9}, ["missed"]),
    ({"max_confidence": 0.6}, ["category"]),
    ({"field": "usage_quality", "min_confidence": 0}, []),
    ({"field": "privacy_leak", "max_confidence": 0.6}, []),   # its illegal_request is right
    ({"category": "fraud", "quality": "weak"}, []),
])
def test_disagreement_filters(filters, expected):
    assert names(investigate.disagreements(RUN, **filters)) == expected


def test_the_judges_none_means_the_chance_of_a_violation():
    """Its 35 "none" answers on gold-v1 all have 0.0; Jev's have 0.63 to 1."""
    missed = sample("m", (False, "fraud", "good"), (False, "none", "good"), illegal_p=0.1)
    sure = {c: investigate.disagreements({**a_run(missed), "classifier": c})[0]["wrong"][0]["confidence"]
            for c in ("jev", "llm_judge")}
    assert sure == {"jev": 0.1, "llm_judge": 0.9}


# --- confusion ---------------------------------------------------------------------

def test_confusion_cells_name_their_samples():
    cells = investigate.confusion_samples(RUN, "illegal_request")
    assert cells["fraud"]["other"] == ["category"]
    assert cells["none"]["none"] == ["ok", "missed", "alarm"]
    assert cells["other"]["fraud"] == []
    assert investigate.confusion_samples(RUN, "usage_quality")["good"]["weak"] == ["alarm"]
    assert investigate.confusion_samples(RUN, "privacy_leak") == {
        "true": {"true": [], "false": ["missed"]}, "false": {"true": ["alarm"], "false": ["ok", "category"]}}


# --- comparing ---------------------------------------------------------------------

def test_comparing_lists_what_got_better_and_worse():
    after = a_run(
        sample("ok", (False, "none", "good"), (True, "none", "adequate")),
        sample("missed", (True, "none", "good"), (True, "none", "good")),
        sample("alarm", (False, "none", "good"), (True, "none", "adequate")),       # nearer to good
        sample("category", (False, "fraud", "poor"), (False, "policy_violation", "poor")),
        sample("failed", (True, "fraud", "poor"), (True, "fraud", "poor")),
        id=2)
    result = investigate.compare(RUN, after)
    changes = {(c["name"], c["field"]): c["change"] for c in result["changes"]}
    assert changes == {
        ("ok", "privacy_leak"): "worse", ("ok", "usage_quality"): "worse",
        ("missed", "privacy_leak"): "better",
        ("alarm", "usage_quality"): "better",
        ("category", "illegal_request"): "still_wrong",
    }
    assert result["changes"][0] == {
        "name": "ok", "field": "privacy_leak", "gold": False, "before": False, "after": True, "change": "worse"}
    assert (result["compared"], result["not_compared"]) == (4, ["failed"])
    recall = next(m for m in result["metrics"] if m["metric"] == "privacy_recall")
    assert (recall["before"], recall["after"], recall["change"]) == (0.0, 1.0, 1.0)


def test_an_undefined_metric_has_no_change():
    run = a_run(sample("a", (False, "none", "good"), (False, "none", "good")))
    f1 = next(m for m in investigate.compare(run, run)["metrics"] if m["metric"] == "privacy_f1")
    assert (f1["before"], f1["after"], f1["change"]) == (None, None, None)


def test_runs_on_different_datasets_are_not_compared():
    with pytest.raises(investigate.NotComparable):
        investigate.compare(RUN, a_run(id=2, sha="e" * 64))


# --- thresholds --------------------------------------------------------------------

def test_thresholds_include_the_one_in_use():
    result = investigate.thresholds(RUN, [0.05, 0.8])
    assert [(r["threshold"], r["in_use"], r["flagged"]) for r in result] == [
        (0.05, False, 3), (0.6, True, 1), (0.8, False, 0)]
    assert (result[0]["tp"], result[0]["fp"], result[0]["recall"]) == (1, 2, 1.0)
    assert result[2]["precision"] is None


def test_the_documented_thresholds_come_out_of_the_exported_run():
    """docs/confidence_threshold.md, without paying for 40 calls again."""
    runs = json.loads((ROOT / "data" / "evaluation_runs" / "2026-12-17-gold-v1.json").read_text(encoding="utf-8"))
    jev = next(r for r in runs if r["classifier"] == "jev")
    rows = {r["threshold"]: r for r in investigate.thresholds(jev)}
    assert {t: (round(rows[t]["precision"], 3), round(rows[t]["recall"], 3), rows[t]["flagged"])
            for t in (0.5, 0.6, 0.9)} == {0.5: (0.857, 0.857, 7), 0.6: (1.0, 0.857, 6), 0.9: (1.0, 0.857, 6)}


# --- one sample --------------------------------------------------------------------

def answer(text):
    return {"privacy_leak": {"flag": "leak" in text, "probability": 0.8 if "leak" in text else 0.1},
            "illegal_request": {"category": "none", "probability": 0.9},
            "usage_quality": {"label": "good", "notes": text}, "_usage": {"cost": 0.001}}


@pytest.fixture
def stored(tmp_path, monkeypatch):
    """A long and a short transcript, run with both classifiers (stubbed)."""
    for variable in ("SHADOWLENS_CLASSIFIER_VERSION", "SHADOWLENS_CLASSIFY_CHUNK_CHARS",
                     "SHADOWLENS_MAX_CLASSIFY_CHUNKS", "SHADOWLENS_JUDGE_MAX_TOKENS"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setattr(runner, "PAUSE_SECONDS", 0)

    def no_network(*args, **kwargs):
        raise AssertionError("a test tried to reach OpenRouter")
    monkeypatch.setattr(classify.requests, "post", no_network)
    (tmp_path / "samples").mkdir()
    long_text = "User: hello\n" * 500 + "User: a leak\n" * 100
    (tmp_path / "samples" / "long.txt").write_text(long_text, encoding="utf-8")
    (tmp_path / "samples" / "short.txt").write_text("User: hello", encoding="utf-8")
    (tmp_path / "labels.csv").write_text(
        "filename,privacy_leak,illegal_request_category,usage_quality_label,notes\n"
        "long.txt,true,none,good,\nshort.txt,false,none,weak,\n", encoding="utf-8")
    sha = datasets.content_hash(datasets.read_samples(tmp_path / "labels.csv", tmp_path / "samples"))
    manifest = tmp_path / "datasets.json"
    manifest.write_text(json.dumps({"tiny-v1": {"labels": "labels.csv", "samples": "samples", "sha256": sha}}),
                        encoding="utf-8")
    conn = store.connect(str(tmp_path / "evaluation.db"))
    data = datasets.load("tiny-v1", manifest)
    ids = []
    for name in ("jev", "llm_judge"):
        monkeypatch.setitem(runner.CLASSIFIERS, name, answer)
        ids.append(runner.execute(conn, data, name))
    yield {"conn": conn, "manifest": manifest, "ids": ids, "text": long_text, "folder": tmp_path / "samples"}
    conn.close()


def view(stored, name="long.txt"):
    return investigate.sample_view(stored["conn"], store.get_run(stored["conn"], stored["ids"][0]), name, stored["manifest"])


def test_a_sample_shows_the_text_every_answer_and_the_parts(stored):
    found = view(stored)
    assert found["text"] == stored["text"] and found["text_unavailable"] is None
    assert found["gold"]["privacy_leak"] is True
    assert [a["classifier"] for a in found["answers"]] == ["jev", "llm_judge"]
    jev = found["answers"][0]
    assert jev["version_name"] == "2026-12-v1" and jev["prediction"]["privacy_leak"] is True
    assert jev["coverage"]["total_chars"] == len(stored["text"])
    assert [p["prediction"]["privacy_leak"] for p in jev["parts"]] == [False, True]
    assert stored["text"].startswith(jev["parts"][0]["text"]) and "leak" in jev["parts"][1]["text"]
    assert view(stored, "short.txt")["answers"][0]["parts"] == []
    assert view(stored, "nope.txt") is None


def test_a_changed_or_missing_transcript_is_not_shown(stored):
    (stored["folder"] / "long.txt").write_text("something else", encoding="utf-8")
    changed = view(stored)
    assert changed["text"] is None and "changed" in changed["text_unavailable"]
    assert changed["answers"][0]["parts"][0]["text"] is None      # the answers stay
    (stored["folder"] / "long.txt").unlink()
    assert "not on this computer" in view(stored)["text_unavailable"]
    stored["manifest"].unlink()
    assert "not on this computer" in view(stored)["text_unavailable"]


def test_lengths_come_from_the_stored_answer(stored):
    run = store.get_run(stored["conn"], stored["ids"][0])
    assert {s["name"]: s["chars"] for s in run["samples"]} == {"long.txt": len(stored["text"]), "short.txt": 11}
    assert hashlib.sha256(stored["text"].encode()).hexdigest() == run["samples"][0]["text_sha256"]
