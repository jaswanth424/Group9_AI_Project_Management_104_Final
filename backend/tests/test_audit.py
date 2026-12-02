import pytest
from fastapi.testclient import TestClient

from .appfixtures import make_app, sign_in


@pytest.fixture()
def client(artifacts_dir, tmp_path):
    return TestClient(make_app(artifacts_dir, tmp_path))


def test_login_and_logout_are_audited(client):
    sign_in(client, "nurse1")
    client.post("/api/auth/logout")
    sign_in(client, "admin")
    entries = client.get("/api/audit").json()
    actions = [(e["username"], e["action"]) for e in entries]
    assert ("nurse1", "auth.login") in actions
    assert ("nurse1", "auth.logout") in actions
    assert entries[0]["action"] == "auth.login" and entries[0]["username"] == "admin"


def test_audit_has_no_write_routes(client):
    sign_in(client, "admin")
    for method in ("PUT", "PATCH", "DELETE", "POST"):
        assert client.request(method, "/api/audit").status_code == 405


def test_audit_filters(client):
    sign_in(client, "admin")
    client.post("/api/sim/pause")
    only = client.get("/api/audit", params={"action": "sim.pause"}).json()
    assert only and all(e["action"] == "sim.pause" for e in only)
