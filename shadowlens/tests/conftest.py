import os
import sys

BACKEND_DIR = os.path.join(os.path.dirname(__file__), "..", "backend")
sys.path.insert(0, os.path.abspath(BACKEND_DIR))
import pytest

TEST_ORG_NAME = "Test Org"
FAKE_USER = {
    "id": 1,
    "email": "tester@example.com",
    "display_name": "Tester",
    "memberships": [],
}


def ensure_test_org() -> int:
    """Id of the test organisation in the current test DB (created if needed)."""
    from app import db

    conn = db.get_conn()
    try:
        row = conn.execute(
            "SELECT id FROM organisations WHERE name = ?", (TEST_ORG_NAME,)
        ).fetchone()
        if row is None:
            row = (conn.execute(
                "INSERT INTO organisations (name, created_at) VALUES (?, 'x')",
                (TEST_ORG_NAME,),
            ).lastrowid,)
        conn.execute(
            "INSERT OR IGNORE INTO users (id, email, created_at) VALUES (?, ?, 'x')",
            (FAKE_USER["id"], FAKE_USER["email"]),
        )
        conn.commit()
        return row[0]
    finally:
        conn.close()


def _admin_of_every_organisation() -> dict:
    """The default test user: admin of the test org and every other org in the
    test DB, so pre-#18 tests keep their global view. Isolation and manager
    behaviour are tested with real users in test_access.py."""
    from app import db

    try:
        ensure_test_org()
    except Exception:
        return {**FAKE_USER, "memberships": []}  # test never called init_db
    return {
        **FAKE_USER,
        "memberships": [
            {"organisation_id": org["id"], "organisation_name": org["name"], "role": "admin"}
            for org in db.list_organisations()
        ],
    }


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "real_auth: run without the signed-in test user (exercise auth itself)"
    )


@pytest.fixture(autouse=True)
def signed_in_user(request):
    """Sign every API test in as FAKE_USER unless marked `real_auth` (issue #54)."""
    if request.node.get_closest_marker("real_auth"):
        yield None
        return

    from fastapi import Request

    from app import auth
    from app.main import app

    def fake_require_user(req: Request):
        if req.url.path in auth.PUBLIC_PATHS:
            return None
        req.state.user = _admin_of_every_organisation()
        return req.state.user

    app.dependency_overrides[auth.require_user] = fake_require_user
    yield FAKE_USER
    app.dependency_overrides.pop(auth.require_user, None)
