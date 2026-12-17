"""Issue #94: scripts/investigate_run.py."""
import importlib.util
import pathlib

import pytest

from test_evaluation_investigate import stored  # noqa: F401

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("investigate_run", ROOT / "scripts" / "investigate_run.py")
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


@pytest.fixture
def run(stored, tmp_path, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setenv("SHADOWLENS_EVALUATION_DB_PATH", str(tmp_path / "evaluation.db"))
    monkeypatch.setattr(cli, "MANIFEST", stored["manifest"])

    def go(*argv):
        code = cli.main(list(argv))
        out = capsys.readouterr()
        return code, out.out + out.err
    return go


def test_every_command(run):
    assert run("disagreements", "1")[1].splitlines() == [
        "short.txt (11 characters): usage_quality good (gold: weak)", "1 of 2 samples"]
    assert "x gold weak, predicted good: 1  short.txt" in run("confusion", "1", "usage_quality")[1]
    assert "0.60 | 100.0% | 100.0% | 100.0% | 1  <- in use" in run("thresholds", "1")[1]
    code, text = run("compare", "1", "2")
    assert code == 0 and "2 samples compared" in text and "Better: 0" in text
    assert "quality_mean_distance | 1.00 | 1.00 | +0.00" in text
    code, text = run("sample", "1", "long.txt")
    assert code == 0 and "part 2: privacy_leak True (p=0.80)" in text and "User: a leak" in text


def test_unknown_run_or_sample_is_2(run):
    for argv in (("thresholds", "9"), ("compare", "1", "9"), ("sample", "1", "nope.txt")):
        assert run(*argv)[0] == 2
