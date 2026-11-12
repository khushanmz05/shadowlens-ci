import os
import sys

BACKEND_DIR = os.path.join(os.path.dirname(__file__), "..", "backend")
sys.path.insert(0, os.path.abspath(BACKEND_DIR))
import pytest

FAKE_USER = {
    "id": 1,
    "email": "tester@example.com",
    "display_name": "Tester",
    "memberships": [],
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
        if req.url.path not in auth.PUBLIC_PATHS:
            req.state.user = FAKE_USER
        return FAKE_USER

    app.dependency_overrides[auth.require_user] = fake_require_user
    yield FAKE_USER
    app.dependency_overrides.pop(auth.require_user, None)
