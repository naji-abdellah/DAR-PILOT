"""Tests for the setup scripts: scripts/create_user.py and data/generate_listings.py.

Run against a throwaway SQLite database (DARPILOT_DB_PATH). Importing the
scripts must not load .env, so a developer's real keys never reach tests.
"""

import importlib.util
import os
import sqlite3
import tempfile
from pathlib import Path

os.environ["DARPILOT_DB_PATH"] = tempfile.mkstemp(suffix=".db")[1]
os.environ["DARPILOT_SECRET_KEY"] = "test-secret-do-not-use-in-production"

import pytest  # noqa: E402

from backend import repositories  # noqa: E402
from backend.database import DB_PATH, init_db  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load(relative_path: str):
    spec = importlib.util.spec_from_file_location(
        Path(relative_path).stem, REPO_ROOT / relative_path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


create_user_script = _load("scripts/create_user.py")
generate_script = _load("data/generate_listings.py")


@pytest.fixture(autouse=True)
def clean_db():
    init_db()
    with sqlite3.connect(str(DB_PATH)) as conn:
        for table in ("visits", "leads", "rag_chunks", "listings", "audit_log", "users"):
            conn.execute(f"DELETE FROM {table}")
        conn.commit()
    yield


# ── create_user.py ───────────────────────────────────────────────────────


def test_create_user_creates_admin():
    user = create_user_script.create_user("boss", "boss@example.com", "longpassword", "admin")
    stored = repositories.get_user_by_username("boss")
    assert user["role"] == "admin"
    assert stored["role"] == "admin"
    # Password is stored hashed, never in clear text.
    assert stored["password_hash"] != "longpassword"


def test_create_user_refuses_viewer_role():
    """Viewers come from self-registration; this script is only for privileged roles."""
    with pytest.raises(ValueError):
        create_user_script.create_user("v", "v@example.com", "longpassword", "viewer")


def test_create_user_rejects_duplicate_username():
    create_user_script.create_user("agent1", "a1@example.com", "longpassword", "agent")
    with pytest.raises(ValueError, match="already taken"):
        create_user_script.create_user("agent1", "other@example.com", "longpassword", "agent")


def test_create_user_rejects_short_password():
    with pytest.raises(ValueError):
        create_user_script.create_user("a2", "a2@example.com", "short", "agent")


def test_create_user_cli_never_takes_password_argument():
    """The password must come from a hidden prompt, not argv (shell history)."""
    with pytest.raises(SystemExit):
        create_user_script.main(
            ["--role", "admin", "--username", "x", "--email", "x@example.com",
             "--password", "longpassword"]
        )


# ── generate_listings.py ─────────────────────────────────────────────────


def test_generate_listings_assigns_agents_round_robin():
    listings = generate_script.generate_listings(5, agent_ids=[7, 9])
    owners = [listing[-1] for listing in listings]
    assert owners == [7, 9, 7, 9, 7]


def test_populate_db_shares_listings_among_agents():
    a1 = create_user_script.create_user("ag1", "ag1@example.com", "longpassword", "agent")["id"]
    a2 = create_user_script.create_user("ag2", "ag2@example.com", "longpassword", "agent")["id"]

    assert generate_script.populate_db(10) == 10

    owners = [listing["agent_id"] for listing in repositories.get_all_listings()]
    assert owners.count(a1) == 5
    assert owners.count(a2) == 5


def test_populate_db_skips_when_listings_exist():
    generate_script.populate_db(3)
    assert generate_script.populate_db(3) == 0
    assert len(repositories.get_all_listings()) == 3
