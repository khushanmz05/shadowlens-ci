#!/usr/bin/env python3
"""Send one transcript to the ShadowLens ingestion API (issue #61).

An example client for systems that push transcripts automatically. Standard
library only.

    export SHADOWLENS_API_KEY        # set it without echoing: read -rs SHADOWLENS_API_KEY
    python3 scripts/ingest_example.py                       # a built-in sample
    python3 scripts/ingest_example.py payload.json          # your own payload
    python3 scripts/ingest_example.py --dry-run             # show the payload, send nothing

The key is read from the SHADOWLENS_API_KEY environment variable only, never
from the command line, so it stays out of shell history and process lists.
It needs the transcripts:write scope (Organisation page > API keys).

Sending the same external_id again is safe: ShadowLens answers 200 with
"duplicate": true and does not analyse it twice. That lets a sync job retry
or re-read an overlapping time window.

Exit codes: 0 sent (or duplicate), 1 refused by the API, 2 usage or network problem.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_URL = "http://localhost:5173/api/v1/ingest/transcripts"

SAMPLE = {
    "external_id": "example-0001",
    "source": "example-script",
    "title": "Example: drafting a client reminder",
    "employee_email": "ana@example.com",
    "messages": [
        {"role": "user", "content": "Can you help me write a polite reminder about an overdue invoice?",
         "timestamp": "2026-12-01T09:14:00Z"},
        {"role": "assistant", "content": "Of course. Here is a short, friendly reminder you can adapt.",
         "timestamp": "2026-12-01T09:14:05Z"},
    ],
}


def load_payload(path: str | None) -> dict:
    if path is None:
        return SAMPLE
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def send(url: str, key: str, payload: dict, timeout: float) -> tuple[int, dict]:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        try:
            body = json.loads(error.read() or b"{}")
        except json.JSONDecodeError:
            body = {"detail": error.reason}
        return error.code, body


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Send one transcript to the ShadowLens ingestion API.")
    parser.add_argument("payload", nargs="?", help="JSON file with the payload (default: a built-in sample)")
    parser.add_argument("--url", default=os.environ.get("SHADOWLENS_INGEST_URL", DEFAULT_URL),
                        help=f"ingestion endpoint (default: $SHADOWLENS_INGEST_URL or {DEFAULT_URL})")
    parser.add_argument("--timeout", type=float, default=120, help="seconds to wait; classification can take a while")
    parser.add_argument("--dry-run", action="store_true", help="print the payload and exit without sending")
    args = parser.parse_args(argv)

    try:
        payload = load_payload(args.payload)
    except (OSError, json.JSONDecodeError) as error:
        print(f"Could not read the payload: {error}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(json.dumps(payload, indent=2))
        return 0

    key = os.environ.get("SHADOWLENS_API_KEY", "").strip()
    if not key:
        print("Set SHADOWLENS_API_KEY to an API key with the transcripts:write scope.", file=sys.stderr)
        return 2

    try:
        status, body = send(args.url, key, payload, args.timeout)
    except OSError as error:  # URLError, timeouts, resets and dropped connections
        print(f"Could not reach {args.url}: {error}", file=sys.stderr)
        return 2
    except ValueError:  # a 2xx answer that is not JSON, for example a proxy page
        print(f"{args.url} did not answer like ShadowLens. Check the URL.", file=sys.stderr)
        return 2

    if status == 201:
        print(f"Stored as transcript {body['id']}: level {body.get('level') or 'not set'}.")
        return 0
    if status == 200 and body.get("duplicate"):
        print(f"Already received: transcript {body['id']} (external id {body.get('external_id')}). Nothing was sent twice.")
        return 0
    retry = " Retry later." if status in (429, 502, 503) else ""
    print(f"Refused ({status}): {body.get('detail', body)}{retry}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
