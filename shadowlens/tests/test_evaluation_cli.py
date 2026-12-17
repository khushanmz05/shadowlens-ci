"""Issue #93: scripts/evaluate_classifiers.py and its reports."""
import importlib.util
import json
import pathlib

import pytest

from app import classify
from app.evaluation import datasets, runner, store

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("evaluate_classifiers", ROOT / "scripts" / "evaluate_classifiers.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)

MARKER = "zebra-crossing-4711"


def answer(text):
    return {
        "privacy_leak": {"flag": "leak" in text, "probability": 0.8 if "leak" in text else 0.1},
        "illegal_request": {"category": "none", "probability": 0.9},
        "usage_quality": {"label": "good", "notes": text},
        "_usage": {"cost": 0.001},
    }


@pytest.fixture
def calls(tmp_path, monkeypatch):
    """Two samples, stubbed classifiers, its own database. The script loads a
    developer's real .env, so the key is replaced and the network refused."""
    (tmp_path / "samples").mkdir()
    (tmp_path / "samples" / "a.txt").write_text(f"User: a leak {MARKER}", encoding="utf-8")
    (tmp_path / "samples" / "b.txt").write_text(f"User: hello {MARKER}", encoding="utf-8")
    (tmp_path / "labels.csv").write_text(
        "filename,privacy_leak,illegal_request_category,usage_quality_label,notes\n"
        "a.txt,true,none,good,\nb.txt,false,none,weak,\n", encoding="utf-8")
    sha256 = datasets.content_hash(datasets.read_samples(tmp_path / "labels.csv", tmp_path / "samples"))
    (tmp_path / "datasets.json").write_text(json.dumps(
        {"gold-v1": {"labels": "labels.csv", "samples": "samples", "sha256": sha256}}), encoding="utf-8")
    monkeypatch.setattr(cli, "MANIFEST", tmp_path / "datasets.json")
    monkeypatch.setenv("SHADOWLENS_EVALUATION_DB_PATH", str(tmp_path / "evaluation.db"))
    for variable in ("SHADOWLENS_CLASSIFIER_VERSION", "SHADOWLENS_CLASSIFY_CHUNK_CHARS",
                     "SHADOWLENS_MAX_CLASSIFY_CHUNKS", "SHADOWLENS_JUDGE_MAX_TOKENS"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "test-key")

    def no_network(*args, **kwargs):
        raise AssertionError("a test tried to reach OpenRouter")
    monkeypatch.setattr(classify.requests, "post", no_network)
    monkeypatch.setattr(runner, "PAUSE_SECONDS", 0)
    seen = []
    for name in ("jev", "llm_judge"):
        monkeypatch.setitem(runner.CLASSIFIERS, name, lambda text, name=name: seen.append(name) or answer(text))
    return seen


def stored_runs():
    conn = store.connect()
    try:
        return store.list_runs(conn)
    finally:
        conn.close()


def test_dry_run_calls_nothing_and_stores_nothing(calls, monkeypatch, capsys):
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "")
    assert cli.main(["--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "jev: 2 samples, 0 already answered, 2 calls to make, estimated cost unknown" in out
    assert "llm_judge: 2 samples" in out
    assert calls == [] and stored_runs() == []


def test_run_then_list_then_show(calls, capsys):
    assert cli.main([]) == 0
    out = capsys.readouterr().out
    assert calls == ["jev", "jev", "llm_judge", "llm_judge"]
    assert "Calls: 2" in out and "$0.0020" in out

    assert cli.main(["--list"]) == 0
    listed = capsys.readouterr().out.splitlines()
    assert len(listed) == 3 and "llm_judge" in listed[1] and "gold-v1" in listed[1] and "finished" in listed[1]

    assert cli.main(["--show", "1"]) == 0
    shown = capsys.readouterr().out
    assert "## Jev" in shown
    assert "a.txt: ok" in shown
    assert "b.txt: usage_quality good (gold: weak)" in shown
    assert len(calls) == 4


def test_one_classifier(calls):
    assert cli.main(["--classifier", "llm_judge"]) == 0
    assert calls == ["llm_judge", "llm_judge"]


def test_fully_cached_run_needs_no_api_key(calls, monkeypatch, capsys):
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "")
    assert cli.main([]) == 2
    assert "OPENROUTER_API_KEY" in capsys.readouterr().err
    assert stored_runs() == []
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "test-key")
    assert cli.main([]) == 0
    monkeypatch.setattr(classify, "OPENROUTER_API_KEY", "")
    assert cli.main([]) == 0
    assert len(calls) == 4


def test_report_is_only_written_when_asked(calls, tmp_path):
    published = ROOT / "docs" / "evaluation_report.md"
    before = published.read_bytes()
    assert cli.main([]) == 0
    assert published.read_bytes() == before
    report = tmp_path / "report.md"
    assert cli.main(["--report", str(report)]) == 0
    assert "## Jev" in report.read_text(encoding="utf-8") and "## LLM judge" in report.read_text(encoding="utf-8")


def test_report_names_dataset_and_version(calls, tmp_path):
    report = tmp_path / "report.md"
    cli.main(["--report", str(report)])
    text = report.read_text(encoding="utf-8")
    run = stored_runs()[0]
    for expected in ("gold-v1", run["dataset_sha256"][:12], "2026-12-v1", run["version_id"],
                     "Calls: 2", "$0.0020", "Accuracy: 100.0%", "Exact: 50.0%"):
        assert expected in text
    assert MARKER not in text


def test_a_report_from_reused_answers_still_says_what_they_cost(calls, capsys):
    cli.main(["--classifier", "jev"])
    assert "reused answers" not in capsys.readouterr().out
    cli.main(["--classifier", "jev"])
    out = capsys.readouterr().out
    assert "Calls: 0. Cost: $0.0000" in out
    assert "Including reused answers: 2 calls, $0.0020" in out


def test_export_has_every_sample_and_no_text(calls, tmp_path):
    export = tmp_path / "runs.json"
    assert cli.main(["--export", str(export)]) == 0
    text = export.read_text(encoding="utf-8")
    assert MARKER not in text
    runs = json.loads(text)
    assert [r["classifier"] for r in runs] == ["jev", "llm_judge"]
    assert runs[0]["dataset_id"] == "gold-v1" and runs[0]["version_config"]["judge"]["model"] == "openai/gpt-4o-mini"
    first = runs[0]["samples"][0]
    assert first["name"] == "a.txt" and first["gold"]["privacy_leak"] is True
    assert first["prediction"] == {"privacy_leak": True, "illegal_request": "none", "usage_quality": "good"}
    assert first["probabilities"] == {"privacy_leak": 0.8, "illegal_request": 0.9}

    again = tmp_path / "one.json"
    assert cli.main(["--show", "1", "--export", str(again)]) == 0
    assert json.loads(again.read_text(encoding="utf-8")) == runs[:1]


def test_an_unwritable_report_is_refused_before_paying(calls, tmp_path, capsys):
    assert cli.main(["--report", str(tmp_path / "nowhere" / "report.md")]) == 2
    assert "nowhere" in capsys.readouterr().err
    assert calls == []


def test_every_sample_failing_prints_na(calls, monkeypatch, capsys):
    def broken(text):
        raise classify.ClassificationError("odd answer")
    monkeypatch.setitem(runner.CLASSIFIERS, "jev", broken)
    assert cli.main(["--classifier", "jev"]) == 0
    out = capsys.readouterr().out
    assert "Scored 0 of 2 (2 errors)" in out
    assert "Accuracy: n/a" in out and "Cost: unknown" in out
    assert "a.txt: error: ClassificationError: odd answer" in out


def test_a_stopped_run_returns_1(calls, monkeypatch, capsys):
    def no_credit(text):
        response = classify.requests.Response()
        response.status_code = 402
        raise classify.requests.HTTPError("402 Payment Required", response=response)
    monkeypatch.setitem(runner.CLASSIFIERS, "jev", no_credit)
    assert cli.main(["--classifier", "jev"]) == 1
    out = capsys.readouterr().out
    assert "stopped" in out and "402" in out and "1 not tried" in out


def test_ctrl_c_returns_1_and_says_what_is_kept(calls, monkeypatch, capsys):
    def interrupted(text):
        raise KeyboardInterrupt
    monkeypatch.setitem(runner.CLASSIFIERS, "jev", interrupted)
    assert cli.main([]) == 1
    assert "kept" in capsys.readouterr().err
    assert calls == []


def test_missing_samples_return_2(calls, tmp_path, capsys):
    (tmp_path / "samples" / "b.txt").unlink()
    assert cli.main(["--dry-run"]) == 2
    assert "b.txt" in capsys.readouterr().err


@pytest.mark.parametrize("arguments, message", [
    (["--dataset", "huge-v1"], "gold-v1"),
    (["--show", "99"], "99"),
])
def test_unknown_names_return_2(calls, capsys, arguments, message):
    assert cli.main(arguments) == 2
    assert message in capsys.readouterr().err


def test_unknown_classifier_version_returns_2(calls, monkeypatch, capsys):
    monkeypatch.setenv("SHADOWLENS_CLASSIFIER_VERSION", "2099-v9")
    assert cli.main([]) == 2
    assert "2099-v9" in capsys.readouterr().err


def test_the_output_is_ascii(calls, monkeypatch, capsys):
    def broken(text):
        raise classify.ClassificationError("réponse → bizarre")
    monkeypatch.setitem(runner.CLASSIFIERS, "jev", broken)
    cli.main([])
    assert capsys.readouterr().out.isascii()
