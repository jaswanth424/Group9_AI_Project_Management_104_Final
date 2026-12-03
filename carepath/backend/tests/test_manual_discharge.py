"""Entering a discharge by hand when the record feed is down."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import AuditLog, Encounter, Outcome

from .appfixtures import make_app, sign_in
from .test_acceptance import _go_live


@pytest.fixture()
def app(artifacts_dir, tmp_path):
    return make_app(artifacts_dir, tmp_path)


@pytest.fixture()
def client(app):
    return TestClient(app)


def _filled(form: dict) -> dict:
    return {f["field"]: f["default"] for g in form["groups"] for f in g["fields"]}


def test_form_lists_every_model_input_with_adult_ages(app, client):
    _go_live(client)
    sign_in(client, "nurse1")
    form = client.get("/api/manual-discharge/form").json()
    fields = {f["field"]: f for g in form["groups"] for f in g["fields"]}
    assert set(fields) == set(app.state.bundle.raw_columns)
    ages = [o["value"] for o in fields["age"]["options"]]
    assert "[0-10)" not in ages and "[10-20)" not in ages and "[70-80)" in ages
    assert "Newborn" not in [o["value"] for o in fields["admission_type"]["options"]]
    assert fields["time_in_hospital"]["kind"] == "number"
    assert all(o["label"] for o in fields["discharge_disposition"]["options"])
    assert form["unit"]["name"] == "Medicine 4B"


def test_entered_discharge_is_scored_and_joins_the_queue(app, client):
    _go_live(client)
    sign_in(client, "nurse1")
    inputs = _filled(client.get("/api/manual-discharge/form").json())
    inputs["number_inpatient"] = 3
    r = client.post("/api/manual-discharge", json={"name": "Test Patient", "mrn": "CV-1234567", "has_diabetes": True,
                                                    "inputs": inputs})
    assert r.status_code == 200, r.text
    new_id = r.json()["id"]
    rows = client.get("/api/worklist").json()["rows"]
    row = next(x for x in rows if x["id"] == new_id)
    assert row["manual"] is True and row["scored"] and row["band"] in ("High", "Moderate", "Low")
    assert row["review_status"] == "not_reviewed" and row["today"]
    assert client.get(f"/api/patients/{new_id}").json()["manual"] is True
    with app.state.session_factory() as db:
        log = db.scalars(select(AuditLog).where(AuditLog.action == "discharge.manual")).one()
    sign_in(client, "admin")
    entries = client.get("/api/audit", params={"q": "by hand"}).json()
    assert any("Entered a discharge by hand for Test Patient" in e["text"] for e in entries), entries
    assert log.detail["encounter"] == new_id


def test_bad_entries_are_refused(client):
    _go_live(client)
    sign_in(client, "nurse1")
    inputs = _filled(client.get("/api/manual-discharge/form").json())
    body = {"name": "Test Patient", "mrn": "CV-1234567", "has_diabetes": True}
    assert client.post("/api/manual-discharge", json={**body, "inputs": {**inputs, "age": "[0-10)"}}).status_code == 422
    assert client.post("/api/manual-discharge", json={**body, "inputs": {**inputs, "time_in_hospital": -1}}).status_code == 422
    missing = dict(inputs)
    missing.pop("insulin")
    assert client.post("/api/manual-discharge", json={**body, "inputs": missing}).status_code == 422
    assert client.post("/api/manual-discharge", json={"name": "", "mrn": "CV-1", "has_diabetes": True, "inputs": inputs}).status_code == 422
    sign_in(client, "admin")
    assert client.post("/api/manual-discharge", json={**body, "inputs": inputs}).status_code == 403


def test_hand_entries_get_no_made_up_outcome(app, client):
    _go_live(client)
    sign_in(client, "nurse1")
    inputs = _filled(client.get("/api/manual-discharge/form").json())
    new_id = client.post("/api/manual-discharge", json={"name": "Test Patient", "mrn": "CV-1234567",
                                                        "has_diabetes": True, "inputs": inputs}).json()["id"]
    sign_in(client, "admin")
    day = client.get("/api/sim/state").json()["day"]
    assert client.post("/api/sim/jump", json={"day": day + 32}).status_code == 200
    with app.state.session_factory() as db:
        assert db.get(Encounter, new_id).source_row == -1
        assert db.scalars(select(Outcome).where(Outcome.encounter_id == new_id)).first() is None


def test_only_patients_with_diabetes_can_be_entered(client):
    _go_live(client)
    sign_in(client, "nurse1")
    inputs = _filled(client.get("/api/manual-discharge/form").json())
    body = {"name": "Test Patient", "mrn": "CV-1234567", "inputs": inputs}
    for extra in ({}, {"has_diabetes": False}):
        r = client.post("/api/manual-discharge", json={**body, **extra})
        assert r.status_code == 422, (extra, r.text)
    r = client.post("/api/manual-discharge", json={**body, "has_diabetes": False})
    assert "diabetes" in r.json()["detail"]
    rows = client.get("/api/worklist").json()["rows"]
    assert not any(x.get("manual") for x in rows)
