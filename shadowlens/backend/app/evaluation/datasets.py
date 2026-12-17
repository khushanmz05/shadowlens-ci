"""Evaluation datasets (issue #93).

A dataset is a labels file and a folder of transcripts, declared in
`data/datasets.json` with the SHA-256 of its content. Loading checks that
hash, so a run always says exactly what it was measured on: a changed label
or transcript needs a new dataset id.

The hash covers names, texts and labels, not the notes. Texts are read with
universal newlines, so a Windows and a Linux copy are the same dataset.
"""
import csv
import hashlib
import json
import pathlib
from collections.abc import Iterable
from dataclasses import dataclass

ILLEGAL_LABELS = ["none", "fraud", "illegal_content", "policy_violation", "other"]
QUALITY_LABELS = ["poor", "weak", "adequate", "good", "excellent"]
TRUE, FALSE = {"true", "y", "yes", "1"}, {"false", "n", "no", "0"}


class DatasetError(Exception):
    """The dataset is unknown, incomplete or not what was recorded."""


@dataclass(frozen=True)
class Sample:
    name: str
    text: str
    text_sha256: str
    gold: dict


@dataclass(frozen=True)
class Dataset:
    id: str
    sha256: str
    samples: tuple[Sample, ...]


def read_labels(path: pathlib.Path) -> dict[str, dict]:
    """File name -> gold labels, checked."""
    labels: dict[str, dict] = {}
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    except OSError as e:
        raise DatasetError(f"Labels file not readable: {path} ({e.strerror})")

    def label(row: dict, column: str, allowed) -> str:
        value = (row.get(column) or "").strip().lower()
        if value not in allowed:
            raise DatasetError(f"{row.get('filename')}: {column} is {value!r}, expected one of {', '.join(allowed)}")
        return value

    for row in rows:
        name = row.get("filename") or ""
        if name in labels:
            raise DatasetError(f"{name} is labelled twice in {path.name}")
        labels[name] = {
            "privacy_leak": label(row, "privacy_leak", sorted(TRUE | FALSE)) in TRUE,
            "illegal_request": label(row, "illegal_request_category", ILLEGAL_LABELS),
            "usage_quality": label(row, "usage_quality_label", QUALITY_LABELS),
        }
    return labels


def read_samples(labels_path: pathlib.Path, folder: pathlib.Path) -> list[Sample]:
    labels = read_labels(labels_path)
    missing = [name for name in sorted(labels) if not (folder / name).is_file()]
    if missing:
        raise DatasetError(f"{len(missing)} transcripts missing from {folder}: {', '.join(missing)}")
    samples = []
    for name in sorted(labels):
        text = (folder / name).read_text(encoding="utf-8")
        samples.append(Sample(name, text, hashlib.sha256(text.encode("utf-8")).hexdigest(), labels[name]))
    return samples


def content_hash(samples: Iterable[Sample]) -> str:
    content = sorted(([s.name, s.text_sha256, s.gold] for s in samples), key=lambda item: item[0])
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load(dataset_id: str, manifest: pathlib.Path) -> Dataset:
    try:
        known = json.loads(manifest.read_text(encoding="utf-8"))
    except OSError as e:
        raise DatasetError(f"Dataset list not readable: {manifest} ({e.strerror})")
    if dataset_id not in known:
        raise DatasetError(f"Unknown dataset {dataset_id!r} (known: {', '.join(known)})")
    entry = known[dataset_id]
    samples = read_samples(manifest.parent / entry["labels"], manifest.parent / entry["samples"])
    actual = content_hash(samples)
    if actual != entry["sha256"]:
        raise DatasetError(
            f"Dataset {dataset_id} no longer matches its recorded hash (now {actual}): "
            "never change a dataset in place, add a new dataset id (see docs/evaluation.md)"
        )
    return Dataset(dataset_id, actual, tuple(samples))
