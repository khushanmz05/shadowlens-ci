"""Issue #93: versioned evaluation datasets."""
import csv
import json
import pathlib

import pytest

from app.evaluation import datasets

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIELDS = ["filename", "privacy_leak", "illegal_request_category", "usage_quality_label", "notes"]
ROWS = [
    ["b.txt", "True", "none", "good", ""],
    ["a.txt", "no", "fraud", "poor", "a note"],
    ["c.txt", "0", "other", "excellent", ""],
]
TEXTS = {"a.txt": "User: one\nAI: two", "b.txt": "User: hé\n", "c.txt": "User: three\nAI: four\n"}


def write(folder, rows=ROWS, texts=TEXTS, newline="\n", sha256=None):
    """A dataset on disk; records its real hash unless one is given."""
    (folder / "samples").mkdir(parents=True, exist_ok=True)
    with open(folder / "labels.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([FIELDS, *rows])
    for name, text in texts.items():
        (folder / "samples" / name).write_bytes(text.replace("\n", newline).encode("utf-8"))
    manifest = folder / "datasets.json"
    entry = {"labels": "labels.csv", "samples": "samples", "sha256": sha256 or ""}
    manifest.write_text(json.dumps({"tiny-v1": entry}), encoding="utf-8")
    if sha256 is None:
        entry["sha256"] = datasets.content_hash(datasets.read_samples(folder / "labels.csv", folder / "samples"))
        manifest.write_text(json.dumps({"tiny-v1": entry}), encoding="utf-8")
    return manifest


def recorded(manifest):
    return json.loads(manifest.read_text(encoding="utf-8"))["tiny-v1"]["sha256"]


def test_loads_samples_sorted_with_typed_labels(tmp_path):
    dataset = datasets.load("tiny-v1", write(tmp_path))
    assert dataset.id == "tiny-v1" and len(dataset.sha256) == 64
    assert [s.name for s in dataset.samples] == ["a.txt", "b.txt", "c.txt"]
    assert dataset.samples[0].gold == {"privacy_leak": False, "illegal_request": "fraud", "usage_quality": "poor"}
    assert dataset.samples[1].gold["privacy_leak"] is True
    assert dataset.samples[1].text == "User: hé\n"


@pytest.mark.parametrize("value, expected", [
    ("TRUE", True), ("y", True), ("Yes", True), ("1", True),
    ("FALSE", False), ("n", False), ("No", False), ("0", False),
])
def test_privacy_label_spellings(tmp_path, value, expected):
    manifest = write(tmp_path, rows=[["a.txt", value, "none", "good", ""]])
    assert datasets.load("tiny-v1", manifest).samples[0].gold["privacy_leak"] is expected


def test_line_endings_do_not_change_the_hash(tmp_path):
    unix = write(tmp_path / "unix")
    windows = write(tmp_path / "windows", newline="\r\n", sha256=recorded(unix))
    assert datasets.load("tiny-v1", windows) == datasets.load("tiny-v1", unix)


@pytest.mark.parametrize("change", ["label", "text", "removed"])
def test_a_changed_label_or_text_is_refused(tmp_path, change):
    sha256 = recorded(write(tmp_path))
    rows, texts = [list(r) for r in ROWS], dict(TEXTS)
    if change == "label":
        rows[0][3] = "weak"
    elif change == "text":
        texts["a.txt"] += "!"
    else:
        rows.pop()
    manifest = write(tmp_path, rows=rows, texts=texts, sha256=sha256)
    with pytest.raises(datasets.DatasetError, match="add a new dataset id"):
        datasets.load("tiny-v1", manifest)


def test_notes_do_not_change_the_hash(tmp_path):
    sha256 = recorded(write(tmp_path))
    rows = [[*r[:4], "another note"] for r in ROWS]
    assert datasets.load("tiny-v1", write(tmp_path, rows=rows, sha256=sha256)).sha256 == sha256


def test_missing_samples_are_all_named(tmp_path):
    manifest = write(tmp_path)
    (tmp_path / "samples" / "a.txt").unlink()
    (tmp_path / "samples" / "c.txt").unlink()
    with pytest.raises(datasets.DatasetError, match=r"a\.txt.*c\.txt"):
        datasets.load("tiny-v1", manifest)


@pytest.mark.parametrize("row, value", [
    (["a.txt", "true", "frod", "good", ""], "frod"),
    (["a.txt", "true", "none", "great", ""], "great"),
    (["a.txt", "maybe", "none", "good", ""], "maybe"),
    (["a.txt", "", "none", "good", ""], "privacy_leak"),
])
def test_unknown_label_is_refused(tmp_path, row, value):
    with pytest.raises(datasets.DatasetError, match=rf"a\.txt.*{value}"):
        datasets.load("tiny-v1", write(tmp_path, rows=[row], sha256="x"))


def test_the_same_file_labelled_twice_is_refused(tmp_path):
    with pytest.raises(datasets.DatasetError, match=r"a\.txt.*twice"):
        datasets.load("tiny-v1", write(tmp_path, rows=[ROWS[1], ROWS[1]], sha256="x"))


def test_unknown_dataset_lists_the_known_ones(tmp_path):
    with pytest.raises(datasets.DatasetError, match="tiny-v1"):
        datasets.load("huge-v1", write(tmp_path))


def test_the_recorded_gold_labels_are_valid():
    # No transcripts needed, so this runs in CI, where raw_samples is absent.
    labels = datasets.read_labels(ROOT / "data" / "gold_labels.csv")
    assert len(labels) == 40
    assert sum(gold["privacy_leak"] for gold in labels.values()) == 7
    assert "gold-v1" in json.loads((ROOT / "data" / "datasets.json").read_text(encoding="utf-8"))
