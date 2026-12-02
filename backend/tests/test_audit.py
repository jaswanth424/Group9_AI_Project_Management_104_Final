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


def test_every_entry_reads_as_a_sentence(client):
    import re
    sign_in(client, "admin")
    client.post("/api/sim/scenarios/live")
    sign_in(client, "nurse1")
    row = next(r for r in client.get("/api/worklist").json()["rows"] if r["review_status"] == "not_reviewed")
    client.get(f"/api/patients/{row['id']}")
    client.post(f"/api/patients/{row['id']}/review", json={"decision": "no_follow_up"})
    sign_in(client, "admin")
    entries = client.get("/api/audit", params={"limit": 5000}).json()
    assert entries and all(e["text"] and e["who"] for e in entries)
    raw = [e["text"] for e in entries if re.search(r"\b[a-z]+[._][a-z_]+\b|[{}]|MRN", e["text"])]
    assert not raw, raw[:5]
    mine = [e for e in entries if e["username"] == "nurse1"]
    assert any(e["text"] == "Signed in" for e in mine)
    review = next(e for e in mine if e["action"] == "review.record")
    assert row["name"] in review["text"] and "no extra follow-up" in review["text"]
    assert review["who"] == "Priya Raman" and review["role_label"] == "Discharge nurse"


def test_audit_filters_by_group(client):
    sign_in(client, "admin")
    groups = client.get("/api/audit/groups").json()
    assert {"key": "signin", "label": "Sign-in and sign-out"} in groups
    entries = client.get("/api/audit", params={"group": "signin"}).json()
    assert entries and all(e["action"].startswith("auth.") for e in entries)


def test_audit_search_matches_the_sentence(client):
    sign_in(client, "admin")
    client.post("/api/sim/scenarios/day0")
    hits = client.get("/api/audit", params={"q": "saved point"}).json()
    assert hits and all("saved point" in e["text"].lower() for e in hits)


def test_covering_nurse_reviews_are_audited(client):
    sign_in(client, "admin")
    client.post("/api/sim/scenarios/live")
    entries = client.get("/api/audit", params={"group": "reviews", "limit": 5000}).json()
    covering = [e for e in entries if e["who"] in {"Grace Okafor", "Elif Demir", "Hannah Cho"}]
    assert len(covering) > 100
    assert all(e["role_label"] == "Discharge nurse" and e["text"].startswith("Reviewed ") for e in covering)
    from app.models import Review
    with client.app.state.session_factory() as db:
        notes = {r.note for r in db.query(Review).filter(Review.note.isnot(None))}
    assert "Reviewed by the covering nurse" not in notes
