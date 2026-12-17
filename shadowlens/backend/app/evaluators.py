"""Who may open the evaluation data (issue #94).

An evaluator works on ShadowLens itself. It is not an organisation permission,
so no organisation's admin can give it, only someone with access to the server:

    cd backend && python -m app.evaluators --add someone@example.com
    docker compose exec backend python -m app.evaluators --list

The account must exist already.
"""
import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from . import db  # noqa: E402  (after load_dotenv, like main.py)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Manage who can open the evaluation data")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--add", metavar="EMAIL")
    what.add_argument("--remove", metavar="EMAIL")
    what.add_argument("--list", action="store_true")
    args = parser.parse_args(argv)

    db.init_db()
    if args.list:
        print("\n".join(db.list_evaluators()) or "No evaluators")
        return 0
    email = args.add or args.remove
    if not db.set_evaluator(email, on=bool(args.add)):
        print(f"Error: no account with the email {email}", file=sys.stderr)
        return 2
    print(f"{email} {'is now' if args.add else 'is no longer'} an evaluator")
    return 0


if __name__ == "__main__":
    sys.exit(main())
