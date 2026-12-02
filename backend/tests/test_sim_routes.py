import threading

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.models import AuditLog, Encounter, User

from .appfixtures import make_app, sign_in


@pytest.fixture()
def app(artifacts_dir, tmp_path):
    return make_app(artifacts_dir, tmp_path)


@pytest.fixture()
def client(app):
    return TestClient(app)


def _count(app, stmt):
    with app.state.session_factory() as db:
        return db.scalar(stmt)


def test_sim_controls_audited(app, client):
    sign_in(client, "admin")
    client.post("/api/sim/speed", json={"hours_per_second": 72})
    client.post("/api/sim/play")
    client.post("/api/sim/pause")
    r = client.post("/api/sim/jump", json={"day": 5})
    assert r.status_code == 200 and r.json()["state"]["day"] == 5
    actions = {a for (a,) in app.state.session_factory().execute(select(AuditLog.action))}
    assert {"sim.speed", "sim.play", "sim.pause", "sim.jump"} <= actions


def test_bad_speed_and_backward_jump(client):
    sign_in(client, "admin")
    assert client.post("/api/sim/speed", json={"hours_per_second": 5}).status_code == 422
    client.post("/api/sim/jump", json={"day": 2})
    assert client.post("/api/sim/jump", json={"day": 1}).status_code == 422


def test_nurse_cannot_control_sim(client):
    sign_in(client, "nurse1")
    for path in ("/api/sim/play", "/api/sim/reset", "/api/sim/pause"):
        assert client.post(path, json={}).status_code == 403


def test_reset_while_playing(app):
    engine = app.state.engine
    engine.set_speed(72)
    engine.set_playing(True)
    stop = threading.Event()

    def keep_ticking():
        while not stop.is_set():
            engine.tick()

    worker = threading.Thread(target=keep_ticking)
    worker.start()
    try:
        while engine.state()["hour"] < 72 * 3:
            pass
        engine.reset()
    finally:
        stop.set()
        worker.join()
    state = engine.state()
    assert state["hour"] == 0 and state["playing"] is False
    assert _count(app, select(func.count()).select_from(Encounter)) == 0


def test_reset_keeps_audit_and_users(app, client):
    sign_in(client, "admin")
    client.post("/api/sim/jump", json={"day": 3})
    users_before = _count(app, select(func.count()).select_from(User))
    audit_before = _count(app, select(func.count()).select_from(AuditLog))
    run_before = client.get("/api/sim/state").json()["run_number"]
    assert client.post("/api/sim/reset", json={"seed": 9}).status_code == 200
    state = client.get("/api/sim/state").json()
    assert state["run_number"] == run_before + 1 and state["seed"] == 9 and state["hour"] == 0
    assert _count(app, select(func.count()).select_from(User)) == users_before
    assert _count(app, select(func.count()).select_from(AuditLog)) > audit_before


def test_summary_counts(client):
    sign_in(client, "nurse1")
    assert client.get("/api/sim/summary").status_code == 403
    sign_in(client, "admin")
    client.post("/api/sim/jump", json={"day": 40})
    sites = client.get("/api/sim/summary").json()["sites"]
    pilot = next(s for s in sites if s["site"] == "Cedar Valley Hospital")
    assert pilot["discharges"] == pilot["scored"] > 0
    assert 0 < pilot["outcomes"] < pilot["discharges"]
    assert all(s["discharges"] == 0 for s in sites if s["site"] != "Cedar Valley Hospital")


def test_status_has_no_banner(client):
    sign_in(client, "nurse1")
    status = client.get("/api/meta/status").json()
    assert "banner" not in status and "standin_warning" not in status
    assert status["is_standin"] is True
    assert status["model_version"] == "readmit-lgbm-prerelease"
    assert status["unit"]["mode"] == "silent"


def test_skip_ahead_keeps_the_time_of_day(app, client):
    sign_in(client, "admin")
    app.state.engine.advance(14)
    r = client.post("/api/sim/jump", json={"days": 1})
    assert r.status_code == 200, r.text
    assert r.json()["state"]["hour"] == 24 + 14


def test_clock_stops_at_the_present(client, monkeypatch):
    sign_in(client, "admin")
    engine = client.app.state.engine
    monkeypatch.setattr(engine, "limit_hour", lambda: 5 * 24 + 10)
    r = client.post("/api/sim/jump", json={"day": 6})
    assert r.status_code == 422 and "today" in r.json()["detail"]
    assert client.post("/api/sim/jump", json={"day": 5}).status_code == 200
    client.post("/api/sim/speed", json={"hours_per_second": 72})
    client.post("/api/sim/play")
    engine.tick()
    state = engine.state()
    assert state["hour"] == 5 * 24 + 10 and state["playing"] is False


def test_saved_points_are_in_the_past(client):
    from app.dates import EPOCH
    assert EPOCH.isoformat() == "2026-08-17"
    sign_in(client, "admin")
    titles = [s["title"] for s in client.get("/api/sim/scenarios").json()]
    assert titles == ["Pilot start (17 Aug)", "First outcomes (1 Oct)", "Scores live on Medicine 4B (16 Oct)",
                      "Drift at Maple Harbour General (25 Nov)"]
