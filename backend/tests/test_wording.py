"""Text people read must not say simulation, demo, stand-in or fictional (owner ruling, 2 Dec 2026)."""

import re

import pytest
from fastapi.testclient import TestClient

from .appfixtures import make_app, sign_in

BANNED = re.compile(r"simulat|stand-in|standin|demo|fictional", re.I)


def _strings(value, path=""):
    """Every string value in a JSON response, with where it was found. Keys are not checked."""
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _strings(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _strings(v, f"{path}[{i}]")


def _bad(payload):
    return [(p, s) for p, s in _strings(payload) if BANNED.search(s)]


@pytest.fixture(scope="module")
def client(artifacts_dir, tmp_path_factory):
    app = make_app(artifacts_dir, tmp_path_factory.mktemp("wording"))
    c = TestClient(app)
    sign_in(c, "admin")
    assert c.post("/api/sim/scenarios/live").status_code == 200
    return c


ADMIN_PATHS = ["/api/meta/status", "/api/audit", "/api/settings/history", "/api/admin/reports/usage",
               "/api/admin/reports/performance", "/api/monitoring", "/api/sim/scenarios", "/api/admin/threshold",
               "/api/incidents", "/api/care-team"]
NURSE_PATHS = ["/api/meta/status", "/api/worklist", "/api/follow-ups", "/api/care-team"]


@pytest.mark.parametrize("path", ADMIN_PATHS)
def test_admin_screens_have_plain_wording(client, path):
    sign_in(client, "admin")
    r = client.get(path)
    assert r.status_code == 200, r.text
    assert _bad(r.json()) == []


@pytest.mark.parametrize("path", NURSE_PATHS)
def test_nurse_screens_have_plain_wording(client, path):
    sign_in(client, "nurse1")
    r = client.get(path)
    assert r.status_code == 200, r.text
    assert _bad(r.json()) == []


def test_patient_record_has_plain_wording(client):
    sign_in(client, "nurse1")
    plan = client.get("/api/follow-ups").json()
    reviewed = plan["open"][0]["patient"]["id"]
    worklist = client.get("/api/worklist").json()
    first = (worklist.get("rows") or worklist.get("patients"))[0]["id"]
    for pid in (reviewed, first):
        r = client.get(f"/api/patients/{pid}")
        assert r.status_code == 200
        assert _bad(r.json()) == []


def test_data_tab_has_plain_wording(client):
    sign_in(client, "admin")
    for path in ("/api/sim/summary", "/api/sim/faults", "/api/admin/settings"):
        r = client.get(path)
        assert r.status_code == 200, (path, r.text)
        assert _bad(r.json()) == [], path


def test_covering_nurse_change_reads_plainly_in_the_audit_log(client):
    sign_in(client, "admin")
    r = client.post("/api/admin/simulation", json={"agree_rate": 0.8, "reason": "Match the ward"})
    assert r.status_code == 200, r.text
    rows = client.get("/api/audit").json()
    assert _bad(rows) == []
    assert any(row["action"] == "data.settings" for row in rows)


def test_api_title_is_plain(client):
    assert client.get("/openapi.json").json()["info"]["title"] == "Readmission Risk"


def test_measure_names_say_what_they_measure(client):
    sign_in(client, "admin")
    names = [m["label"] for m in client.get("/api/monitoring").json()["model"]]
    names += [r["measure"] for r in client.get("/api/admin/reports/performance").json()["measures"]]
    assert not [n for n in names if n.startswith("<")]
    assert "Recall, early readmission" in names
