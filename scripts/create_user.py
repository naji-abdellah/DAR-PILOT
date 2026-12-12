"""Create an admin or agent account from the command line.

Self-registration through the API always creates a ``viewer`` (so nobody can
make themselves admin). Privileged accounts are created here instead, by
someone who already has access to the server and its database.

Usage (from the repo root):
    python scripts/create_user.py --role admin --username admin --email admin@example.com

The password is asked for at a hidden prompt. It is never accepted as a
command-line argument, because those end up in shell history and process lists.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

PRIVILEGED_ROLES = ("admin", "agent")


def create_user(username: str, email: str, password: str, role: str) -> dict:
    """Create a privileged user. Raises ValueError with a readable message."""
    # Imported here: backend.auth needs DARPILOT_SECRET_KEY at import time,
    # which main() loads from .env first.
    from backend import services
    from backend.database import init_db

    if role not in PRIVILEGED_ROLES:
        raise ValueError(f"role must be one of {PRIVILEGED_ROLES}")
    init_db()
    try:
        return services.register_user_account(
            username=username, email=email, password=password, role=role
        )
    except sqlite3.IntegrityError as exc:
        raise ValueError("username or email is already taken") from exc


def main(argv: list[str] | None = None) -> int:
    # Read DARPILOT_SECRET_KEY / DARPILOT_DB_PATH from .env (existing env wins).
    # Only when run as a script, so importing this module in tests never loads
    # a developer's real API keys.
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--role", choices=PRIVILEGED_ROLES, required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args(argv)

    password = getpass.getpass("Password (min 8 chars): ")
    if password != getpass.getpass("Repeat password: "):
        print("Passwords do not match.", file=sys.stderr)
        return 1

    try:
        user = create_user(args.username, args.email, password, args.role)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    db = os.environ.get("DARPILOT_DB_PATH", "darpilot.db")
    print(f"Created {user['role']} '{user['username']}' (id {user['id']}) in {db}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
