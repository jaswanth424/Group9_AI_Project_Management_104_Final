"""The administrator's Overview: what needs attention, model health, units, today and recent activity."""

import pytest
from fastapi.testclient import TestClient

from .appfixtures import make_app, sign_in


@pytest.fixture(scope="module")
def client(artifacts_dir, tmp_path_factory):
    c = TestClient(make_app(artifacts_dir, tmp_path_factory.mktemp("overview")))
    sign_in(c, "admin")
    assert c.post("/api/sim/scenarios/live").status_code == 200
    return c


def test_admin_overview_summarises_the_system(client):
    sign_in(client, "admin")
    o = client.get("/api/overview").json()
    assert set(o) >= {"as_of_hour", "attention", "incidents", "units", "model", "today", "recent"}
    assert set(o["attention"]) == {"incidents_open", "critical_open", "concerns_waiting", "overdue_calls"}
    assert any(u["unit"] == "Medicine 4B" and u["mode"] == "live" for u in o["units"])
    labels = [m["label"] for m in o["model"]["measures"]]
    assert "Recall, early readmission" in labels
    assert o["today"]["discharges"] > 0 and o["today"]["reviews"] >= 0
    assert 0 < len(o["recent"]) <= 8 and all(r["text"] and r["who"] for r in o["recent"])


def test_overview_counts_a_new_concern(client):
    sign_in(client, "admin")
    before = client.get("/api/overview").json()["attention"]["concerns_waiting"]
    sign_in(client, "nurse1")
    client.post("/api/concerns", json={"category": "usability", "description": "Band colours hard to read"})
    sign_in(client, "admin")
    assert client.get("/api/overview").json()["attention"]["concerns_waiting"] == before + 1


def test_nurse_cannot_open_the_admin_overview(client):
    sign_in(client, "nurse1")
    assert client.get("/api/overview").status_code == 403
