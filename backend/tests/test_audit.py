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


def test_audit_defaults_to_current_run(client):
    sign_in(client, "admin")
    client.post("/api/sim/scenarios/day0")
    run = client.get("/api/sim/state").json()["run_number"] if client.get("/api/sim/state").status_code == 200 \
        else client.get("/api/meta/status").json()["sim"]["run_number"]
    rows = client.get("/api/audit").json()
    assert rows and all(r["run_number"] == run for r in rows)
    every = client.get("/api/audit", params={"run": "all"}).json()
    assert any(r["run_number"] != run for r in every)
    history = client.get("/api/settings/history").json()
    assert history, "the version in force is always listed"


def test_saved_point_load_shows_in_current_run(client):
    sign_in(client, "admin")
    client.post("/api/sim/scenarios/day0")
    actions = [e["action"] for e in client.get("/api/audit").json()]
    assert "scenario.load" in actions


def test_audit_rejects_a_bad_run(client):
    sign_in(client, "admin")
    r = client.get("/api/audit", params={"run": "abc"})
    assert r.status_code == 400
    assert "run" in r.json()["detail"]
