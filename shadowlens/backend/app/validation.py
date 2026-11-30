"""Upload validation: size limits and format detection (issue #4).

Runs before parsing and classification so oversized, binary or mislabelled
files are rejected cheaply with a clear status code:

- 400 empty file
- 413 file larger than the configured limit / too many files in one upload
- 415 unsupported extension, binary content, non-UTF-8 text, invalid JSON

Limits come from environment variables so deployments can tune them without
code changes. If you raise them, also raise `client_max_body_size` in
`frontend/nginx.conf`, which caps the whole request when running in Docker.
"""
import json
import os

from . import parsers

ALLOWED_EXTENSIONS = (".txt", ".json")

# Leading bytes of common non-text formats people upload by mistake.
BINARY_SIGNATURES = {
    b"%PDF": "a PDF document",
    b"PK\x03\x04": "a ZIP archive or Office document",
    b"\x89PNG": "a PNG image",
    b"\xff\xd8\xff": "a JPEG image",
    b"GIF8": "a GIF image",
    b"\x1f\x8b": "a gzip archive",
}


def _positive_int_env(name: str, default: int) -> int:
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        return default
    return value if value > 0 else default


MAX_FILE_BYTES = _positive_int_env("SHADOWLENS_MAX_FILE_MB", 2) * 1024 * 1024
MAX_BULK_FILES = _positive_int_env("SHADOWLENS_MAX_BULK_FILES", 50)


class UploadValidationError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def format_size(size: int) -> str:
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB".replace(".0 MB", " MB")
    if size >= 1024:
        return f"{size / 1024:.0f} KB"
    return f"{size} bytes"


def limits() -> dict:
    return {
        "max_file_bytes": MAX_FILE_BYTES,
        "max_bulk_files": MAX_BULK_FILES,
        "allowed_extensions": list(ALLOWED_EXTENSIONS),
    }


def check_file_count(count: int) -> None:
    if count > MAX_BULK_FILES:
        raise UploadValidationError(
            413,
            f"Too many files: {count} selected, the maximum is {MAX_BULK_FILES} per upload",
        )


def validate_upload(filename: str | None, raw: bytes, size: int | None = None) -> str:
    """Validate one uploaded file and return its detected format ("text" or "json").

    `raw` may be truncated to MAX_FILE_BYTES + 1 by the caller; `size` is the
    real upload size when known, used only for the error message.
    """
    name = (filename or "").strip()
    extension = os.path.splitext(name.lower())[1]

    if extension not in ALLOWED_EXTENSIONS:
        shown = f"'{extension}'" if extension else "files without an extension"
        raise UploadValidationError(
            415, f"Unsupported file type {shown}. Upload .txt or .json transcripts"
        )

    if len(raw) > MAX_FILE_BYTES:
        actual = size if size and size > MAX_FILE_BYTES else None
        detail = f" ({format_size(actual)})" if actual else ""
        raise UploadValidationError(
            413, f"File is too large{detail}. The limit is {format_size(MAX_FILE_BYTES)}"
        )

    if not raw.strip():
        raise UploadValidationError(400, "File is empty or contained no readable messages")

    for signature, label in BINARY_SIGNATURES.items():
        if raw.startswith(signature):
            raise UploadValidationError(
                415, f"File content looks like {label}, not a text transcript"
            )

    # NUL bytes never appear in UTF-8 text; they mean binary data or UTF-16.
    if b"\x00" in raw[:8192]:
        raise UploadValidationError(
            415, "File appears to be binary (or UTF-16), not a UTF-8 text transcript"
        )

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise UploadValidationError(
            415, "File is not UTF-8 encoded text. Re-save it as UTF-8 and try again"
        ) from None

    if extension == ".json":
        try:
            json.loads(text)
        except json.JSONDecodeError as error:
            raise UploadValidationError(
                415,
                f"File has a .json extension but is not valid JSON "
                f"(line {error.lineno}, column {error.colno})",
            ) from None
        except RecursionError:
            raise UploadValidationError(415, "File has a .json extension but is nested too deeply to read") from None
        return "json"

    # A ChatGPT export saved as .txt is still an export (issue #52). The same
    # check as the parsers, so validation and parsing cannot disagree.
    return parsers.detect_format(name, text)
