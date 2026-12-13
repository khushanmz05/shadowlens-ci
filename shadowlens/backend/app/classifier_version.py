"""Classifier versions (issue #92).

A classifier version is everything that decides a transcript's findings: the
models, the prompt and question versions, the thresholds, the chunk settings
and the judge's token limit. Its id comes from that content, so the same
setup always gets the same id and any change gets a new one.

- Prompts live in `prompts/` as files. A new wording is a new file, never an
  edit: `prompts/HASHES.json` records each file's SHA-256 and a mismatch
  stops classification.
- Named configurations live in `classifier_versions.json`.
  SHADOWLENS_CLASSIFIER_VERSION picks one (default: the last).
- The chunk and token settings can still be overridden from the environment
  (#53, #87). An override gives a different id, and the name says so.

See docs/classifier_versions.md.
"""
import functools
import hashlib
import json
import os
import pathlib
from dataclasses import dataclass

PROMPTS_DIR = pathlib.Path(__file__).resolve().parent / "prompts"
REGISTRY_PATH = pathlib.Path(__file__).resolve().parent / "classifier_versions.json"

LEGACY_ID = "legacy"
LEGACY_NAME = "legacy (before versioning)"
LEGACY_CONFIG = {
    "note": (
        "Classified before versions were recorded (#92). Same prompts and models as 2026-12-v1, "
        "but before #53 the classifiers read only the first 6,000 characters in one call, "
        "and before #87 the judge had no token limit; which applied to each transcript is not known."
    ),
}

# (environment variable, place in the configuration, minimum)
OVERRIDES = (
    ("SHADOWLENS_CLASSIFY_CHUNK_CHARS", ("chunks", "chars"), 1000),
    ("SHADOWLENS_MAX_CLASSIFY_CHUNKS", ("chunks", "max"), 1),
    ("SHADOWLENS_JUDGE_MAX_TOKENS", ("judge", "max_tokens"), 100),
)


class VersionError(Exception):
    """The configuration cannot be trusted: unknown version or changed prompt."""


@dataclass(frozen=True)
class Version:
    id: str
    name: str
    config: dict
    judge_prompt: str
    jev_questions: dict


def config_id(config: dict) -> str:
    """'cv-' and 12 hex characters of the SHA-256 of the canonical JSON."""
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "cv-" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]


def _prompt_bytes(relative: str) -> bytes:
    path = PROMPTS_DIR / relative
    hashes = json.loads((PROMPTS_DIR / "HASHES.json").read_text(encoding="utf-8"))
    if relative not in hashes or not path.is_file():
        raise VersionError(f"Prompt {relative} is not a recorded prompt version")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != hashes[relative]:
        raise VersionError(
            f"Prompt {relative} no longer matches its recorded hash: never edit a prompt version, "
            "add a new one (see docs/classifier_versions.md)"
        )
    return data


def registry() -> dict:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


def _override(value: str | None, minimum: int) -> int | None:
    try:
        return max(minimum, int(value)) if value not in (None, "") else None
    except ValueError:
        return None


def active() -> Version:
    """The version classifications use now. Cached per environment, so the
    files are read and checked once, not for every transcript."""
    key = (str(PROMPTS_DIR), str(REGISTRY_PATH), os.environ.get("SHADOWLENS_CLASSIFIER_VERSION"),
           *(os.environ.get(variable) for variable, _, _ in OVERRIDES))
    return _build(key)


@functools.lru_cache(maxsize=16)
def _build(key: tuple) -> Version:
    versions = registry()
    name = key[2] or list(versions)[-1]
    if name not in versions:
        raise VersionError(
            f"SHADOWLENS_CLASSIFIER_VERSION={name!r} is not in classifier_versions.json "
            f"(known: {', '.join(versions)})"
        )
    entry = versions[name]
    judge_file = f"judge/{entry['judge']['prompt']}.txt"
    jev_file = f"jev/{entry['jev']['questions']}.json"
    judge_prompt = _prompt_bytes(judge_file).decode("utf-8")
    jev_bytes = _prompt_bytes(jev_file)

    config = {
        "jev": {
            "model": entry["jev"]["model"],
            "questions": entry["jev"]["questions"],
            "questions_sha256": hashlib.sha256(jev_bytes).hexdigest(),
        },
        "judge": {
            "model": entry["judge"]["model"],
            "prompt": entry["judge"]["prompt"],
            "prompt_sha256": hashlib.sha256(judge_prompt.encode("utf-8")).hexdigest(),
            "max_tokens": entry["judge"]["max_tokens"],
        },
        "thresholds": dict(entry["thresholds"]),
        "chunks": dict(entry["chunks"]),
    }
    overridden = False
    for (variable, (section, field), minimum), raw in zip(OVERRIDES, key[3:]):
        value = _override(raw, minimum)
        if value is not None and value != config[section][field]:
            config[section][field] = value
            overridden = True
    return Version(
        id=config_id(config),
        name=f"{name} + overrides" if overridden else name,
        config=config,
        judge_prompt=judge_prompt,
        jev_questions=json.loads(jev_bytes.decode("utf-8")),
    )


def check_at_start_up() -> Version:
    """Fail fast: an unknown version or an edited prompt stops the backend
    rather than classifying with something unexpected."""
    return active()
