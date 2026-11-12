"""Create (or reset) an admin account from the command line (issue #54).

There is no invitation flow yet (#57), so this bootstraps the first user:

    cd backend && python -m app.create_admin --email admin@example.com --name "Admin"
    docker compose exec backend python -m app.create_admin --email admin@example.com

The password is asked for interactively (not echoed). For scripts, pipe it in
with --password-stdin. Running it again for an existing email resets that
user's password and signs them out everywhere.
"""
import argparse
import getpass
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from . import auth, db  # noqa: E402  (after load_dotenv, like main.py)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Create or reset a ShadowLens admin account")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", help="Display name")
    parser.add_argument(
        "--organisation",
        default=db.DEFAULT_ORGANISATION,
        help=f"Organisation the user administers (created if missing; default: {db.DEFAULT_ORGANISATION})",
    )
    parser.add_argument(
        "--password-stdin", action="store_true", help="Read the password from standard input"
    )
    args = parser.parse_args(argv)

    if "@" not in args.email:
        print("Error: --email must be an email address", file=sys.stderr)
        return 2

    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\n")
    else:
        password = getpass.getpass("Password: ")
        if getpass.getpass("Repeat password: ") != password:
            print("Error: passwords do not match", file=sys.stderr)
            return 2

    try:
        auth.check_password_strength(password)
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    db.init_db()
    user_id = db.upsert_user_with_password(args.email, args.name, auth.hash_password(password))
    db.ensure_admin_membership(user_id, args.organisation)
    print(f"Admin ready: {args.email} (user {user_id}), admin of '{args.organisation}'")
    return 0


if __name__ == "__main__":
    sys.exit(main())
