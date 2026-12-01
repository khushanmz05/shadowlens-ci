"""Issue #61: the example ingestion client (scripts/ingest_example.py)."""
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ingest_example.py"
spec = importlib.util.spec_from_file_location("ingest_example", SCRIPT)
example = importlib.util.module_from_spec(spec)
spec.loader.exec_module(example)


class Calls(list):
    """The requests the script tried to send, and the answer to give."""


@pytest.fixture
def sent(monkeypatch):
    calls = Calls()
    answer = {"value": (201, {"id": 7, "level": "cleared", "duplicate": False})}

    def fake_send(url, key, payload, timeout):
        calls.append((url, key, payload))
        return answer["value"]

    monkeypatch.setattr(example, "send", fake_send)
    calls.answer = answer
    return calls


def test_dry_run_prints_the_sample_and_sends_nothing(sent, capsys, monkeypatch):
    monkeypatch.delenv("SHADOWLENS_API_KEY", raising=False)
    assert example.main(["--dry-run"]) == 0
    assert json.loads(capsys.readouterr().out)["external_id"] == "example-0001"
    assert sent == []


def test_no_key_means_nothing_is_sent(sent, capsys, monkeypatch):
    monkeypatch.delenv("SHADOWLENS_API_KEY", raising=False)
    assert example.main([]) == 2
    assert "SHADOWLENS_API_KEY" in capsys.readouterr().err
    assert sent == []


def test_sends_the_key_from_the_environment_and_reports(sent, capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("SHADOWLENS_API_KEY", "sl_live_example")
    payload = tmp_path / "payload.json"
    payload.write_text(json.dumps({"messages": [{"role": "user", "content": "hi"}]}))
    assert example.main([str(payload), "--url", "http://shadowlens.test/api/v1/ingest/transcripts"]) == 0
    assert sent == [("http://shadowlens.test/api/v1/ingest/transcripts", "sl_live_example", {"messages": [{"role": "user", "content": "hi"}]})]
    out = capsys.readouterr().out
    assert "transcript 7" in out and "sl_live_example" not in out


@pytest.mark.parametrize("answer, code, words", [
    ((200, {"id": 7, "duplicate": True, "external_id": "example-0001"}), 0, "Already received"),
    ((422, {"detail": "messages.0.role: Field required"}), 1, "Refused (422)"),
    ((429, {"detail": "Too many requests"}), 1, "Retry later"),
])
def test_answers_are_reported(sent, capsys, monkeypatch, answer, code, words):
    monkeypatch.setenv("SHADOWLENS_API_KEY", "sl_live_example")
    sent.answer["value"] = answer
    assert example.main([]) == code
    captured = capsys.readouterr()
    assert words in captured.out + captured.err


def test_an_unreadable_payload_file_is_reported(sent, capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("SHADOWLENS_API_KEY", "sl_live_example")
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    assert example.main([str(bad)]) == 2
    assert sent == []


@pytest.mark.parametrize("error", [ConnectionResetError("reset"), ValueError("not JSON")])
def test_network_and_garbled_answers_exit_cleanly(monkeypatch, capsys, error):
    monkeypatch.setenv("SHADOWLENS_API_KEY", "sl_live_example")

    def broken(url, key, payload, timeout):
        raise error

    monkeypatch.setattr(example, "send", broken)
    assert example.main([]) == 2
    assert "sl_live_example" not in capsys.readouterr().err
