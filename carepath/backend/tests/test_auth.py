import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth.deps import COOKIE
from app.config import AppSettings
from app.models import AuthSession, User
from app.seed import ACCOUNTS_FILE

from .appfixtures import make_app, sign_in

PASSWORD = json.loads(ACCOUNTS_FILE.read_text())["demo_password"]


@pytest.fixture()
def app(artifacts_dir, tmp_path):
    return make_app(artifacts_dir, tmp_path)


@pytest.fixture()
def client(app):
    return TestClient(app)


def test_login_success_sets_cookie(client):
    r = client.post("/api/auth/login", json={"username": "nurse1", "password": PASSWORD})
    assert r.status_code == 200
    assert COOKIE in r.cookies
    assert r.json()["role"] == "nurse"


def test_login_wrong_password_401(client):
    wrong = client.post("/api/auth/login", json={"username": "nurse1", "password": "nope"})
    unknown = client.post("/api/auth/login", json={"username": "ghost", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_me_lists_permissions(client):
    sign_in(client, "nurse1")
    me = client.get("/api/auth/me").json()
    assert "worklist.view" in me["permissions"]
    assert "threshold.change" not in me["permissions"]
    assert me["site_name"] == "Cedar Valley Hospital"


def test_bad_sessions_rejected(app, client):
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.clear()
    client.cookies.set(COOKIE, "made-up-token")
    assert client.get("/api/auth/me").status_code == 401

    sign_in(client, "nurse2")
    token = client.cookies.get(COOKIE)
    with app.state.session_factory() as db:
        db.get(AuthSession, token).expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    assert client.get("/api/auth/me").status_code == 401

    sign_in(client, "nurse2")
    with app.state.session_factory() as db:
        db.query(User).filter_by(username="nurse2").one().active = False
        db.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_logout_always_clears_the_cookie(client):
    # No session at all, and a session that already ended, both sign out cleanly
    assert client.post("/api/auth/logout").status_code == 200
    sign_in(client, "nurse1")
    token = client.cookies.get(COOKIE)
    assert client.post("/api/auth/logout").status_code == 200
    client.cookies.set(COOKIE, token)
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_switching_accounts_shows_the_new_account(client):
    sign_in(client, "nurse1")
    client.post("/api/auth/logout")
    sign_in(client, "admin")
    assert client.get("/api/auth/me").json()["username"] == "admin"


def test_only_the_admin_sees_the_about_page(client):
    from app.auth.permissions import ROLE_PERMISSIONS, Permission, Role
    for role, perms in ROLE_PERMISSIONS.items():
        assert (Permission.about_view in perms) == (role == Role.sys_admin), role


def test_logout_ends_session(client):
    sign_in(client, "nurse1")
    token = client.cookies.get(COOKIE)
    assert client.post("/api/auth/logout").status_code == 200
    client.cookies.clear()
    client.cookies.set(COOKIE, token)
    assert client.get("/api/auth/me").status_code == 401


def test_quick_signin_is_off_unless_switched_on(monkeypatch):
    monkeypatch.delenv("RSIM_QUICK_SIGNIN", raising=False)
    assert AppSettings().quick_signin is False


def test_quick_signin_off_404(artifacts_dir, tmp_path):
    client = TestClient(make_app(artifacts_dir, tmp_path, quick_signin=False))
    assert client.get("/api/auth/demo-accounts").status_code == 404
    assert client.post("/api/auth/quick-signin", json={"username": "admin"}).status_code == 404


def test_password_hash_not_plain(app):
    with app.state.session_factory() as db:
        user = db.query(User).filter_by(username="admin").one()
        assert PASSWORD not in user.password_hash
        assert user.password_hash.startswith("scrypt$")


def test_demo_accounts_cover_every_role(client):
    roles = {a["role"] for a in client.get("/api/auth/demo-accounts").json()}
    assert roles == {"nurse", "sys_admin"}


def test_old_roles_are_switched_off_on_start(artifacts_dir, tmp_path):
    first = make_app(artifacts_dir, tmp_path)
    with first.state.session_factory() as db:
        db.add(User(username="clinlead", display_name="Dr. Old Lead", role="clinical_lead", site_id=1,
                    password_hash="x"))
        db.commit()
    again = TestClient(make_app(artifacts_dir, tmp_path))
    with again.app.state.session_factory() as db:
        assert db.query(User).filter_by(username="clinlead").one().active is False
    names = {a["username"] for a in again.get("/api/auth/demo-accounts").json()}
    assert "clinlead" not in names
    sign_in(again, "admin")
    users = {u["username"]: u for u in again.get("/api/admin/users").json()["users"]}
    assert users["clinlead"]["role_label"] == "Clinical lead" and users["clinlead"]["active"] is False
