"""Brief Section 14 acceptance criteria 2 to 10, plus the rules in plan Section 10."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.models import AuditLog, ChangeRecord, ChecklistItem, Incident, Prediction, Unit

from .appfixtures import make_app, sign_in


@pytest.fixture()
def app(artifacts_dir, tmp_path):
    return make_app(artifacts_dir, tmp_path)


@pytest.fixture()
def client(app):
    return TestClient(app)


def _actions(app) -> set[str]:
    with app.state.session_factory() as db:
        return {a for (a,) in db.execute(select(AuditLog.action))}


def _pilot_unit(app) -> Unit:
    with app.state.session_factory() as db:
        return db.scalars(select(Unit).where(Unit.site_id == 1)).first()


def _go_live(client):
    """Live pilot starting point, then one more day with the simulated clinician off so flags wait for staff."""
    sign_in(client, "mlops")
    r = client.post("/api/sim/scenarios/live")
    assert r.status_code == 200, r.text
    assert client.post("/api/admin/simulation", json={"auto_reviewer_enabled": False,
                                                       "reason": "Staff review by hand"}).status_code == 200
    day = r.json()["state"]["day"]
    assert client.post("/api/sim/jump", json={"day": day + 1}).status_code == 200


def _first_flag(client) -> dict:
    rows = client.get("/api/worklist", params={"days": 14}).json()["rows"]
    flagged = [r for r in rows if r["visible"] and r["band"] == "High" and r["review_status"] == "not_reviewed"]
    if not flagged:
        flagged = [r for r in rows if r["visible"] and r["review_status"] == "not_reviewed"]
    assert flagged, "expected an unreviewed visible score"
    return flagged[0]


# ---- 2. Silent mode hides scores and still logs them --------------------------------------------
def test_silent_mode_hides_scores(app, client):
    sign_in(client, "mlops")
    client.post("/api/sim/jump", json={"day": 3})
    sign_in(client, "nurse1")
    wl = client.get("/api/worklist", params={"days": 4}).json()
    assert wl["unit"]["mode"] == "silent" and wl["rows"]
    assert all(r["band"] is None and r["score"] is None and r["top_reason"] is None for r in wl["rows"])
    assert all(r["scored"] for r in wl["rows"])
    detail = client.get(f"/api/patients/{wl['rows'][0]['id']}").json()
    assert detail["visible"] is False and "band" not in detail and "shap" not in detail
    r = client.post(f"/api/patients/{wl['rows'][0]['id']}/review", json={"decision": "no_follow_up"})
    assert r.status_code == 409
    with app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Prediction)) == len(wl["rows"])
        assert db.scalar(select(func.count()).select_from(Prediction).where(Prediction.shown.is_(True))) == 0
    assert "patient.view" in _actions(app)


# ---- 3. Monitoring uses only arrived outcomes ---------------------------------------------------
def test_monitoring_counts_only_arrived_outcomes(client):
    sign_in(client, "mlops")
    client.post("/api/sim/jump", json={"day": 20})
    m = client.get("/api/monitoring", params={"site_id": 1, "window": "cumulative"}).json()
    assert m["n_outcomes"] == 0 and m["enough"] is False
    assert all(x["status"] == "na" for x in m["model"])
    client.post("/api/sim/jump", json={"day": 36})
    m = client.get("/api/monitoring", params={"site_id": 1, "window": "cumulative"}).json()
    summary = client.get("/api/sim/summary").json()["sites"][0]
    assert m["n_outcomes"] == summary["outcomes"] > 0


# ---- 4. Disagreeing needs a reason, and the override rate shows ---------------------------------
def test_disagree_needs_reason_and_override_rate_shows(client):
    _go_live(client)
    sign_in(client, "nurse1")
    row = _first_flag(client)
    url = f"/api/patients/{row['id']}/review"
    assert client.post(url, json={"decision": "disagree"}).status_code == 422
    assert client.post(url, json={"decision": "disagree", "disagree_reason": "Other"}).status_code == 422
    assert client.post(url, json={"decision": "follow_up"}).status_code == 422
    ok = client.post(url, json={"decision": "disagree", "disagree_reason": "Patient already has a plan"})
    assert ok.status_code == 200
    assert client.post(url, json={"decision": "no_follow_up"}).status_code == 409
    sign_in(client, "clinlead")
    clinical = client.get("/api/monitoring", params={"window": "cumulative"}).json()["clinical"]
    assert clinical["override_rate"] is not None and clinical["reviews"] > 0


def test_admin_views_clinical_screens_read_only(client):
    _go_live(client)
    sign_in(client, "admin")
    row = _first_flag(client)
    detail = client.get(f"/api/patients/{row['id']}").json()
    assert detail["visible"] and detail["can_review"] is False
    assert client.post(f"/api/patients/{row['id']}/review", json={"decision": "no_follow_up"}).status_code == 403


# ---- 5. A Critical concern prompts a pause, and the pause is logged -----------------------------
def test_critical_concern_pauses_unit(app, client):
    _go_live(client)
    sign_in(client, "mlops")
    client.post("/api/sim/play")
    sign_in(client, "nurse1")
    r = client.post("/api/concerns", json={"category": "safety", "description": "Score shown for the wrong patient"})
    body = r.json()
    assert body["suggested_severity"] == "Critical" and body["incident_id"]
    assert app.state.engine.state()["playing"] is False  # the clock stops so the 1-hour clock is fair
    sign_in(client, "clinlead")
    inc = next(i for i in client.get("/api/incidents").json()["incidents"] if i["id"] == body["incident_id"])
    assert inc["pause_required"] and inc["paused_hour"] is None and inc["severity"] == "Critical"
    unit = _pilot_unit(app)
    assert client.post(f"/api/units/{unit.id}/pause", json={"reason": ""}).status_code == 422
    assert client.post(f"/api/units/{unit.id}/pause", json={"reason": "Critical safety concern"}).status_code == 200
    inc = next(i for i in client.get("/api/incidents").json()["incidents"] if i["id"] == body["incident_id"])
    assert inc["pause_within_hour"] is True
    sign_in(client, "nurse1")
    wl = client.get("/api/worklist", params={"days": 14}).json()
    assert wl["unit"]["mode"] == "paused" and wl["unit"]["pause_reason"] == "Critical safety concern"
    assert not any(r["visible"] for r in wl["rows"])
    assert {"concern.report", "incident.open", "unit.pause"} <= _actions(app)


def test_concern_triage_flow(client):
    sign_in(client, "physician")
    cid = client.post("/api/concerns", json={"category": "usability", "description": "Filter resets"}).json()["id"]
    sign_in(client, "nurse1")
    assert client.post(f"/api/concerns/{cid}/triage", json={"severity": "Low"}).status_code == 403
    sign_in(client, "clinlead")
    assert client.post(f"/api/concerns/{cid}/answer", json={"response": "Fixed"}).status_code == 409
    assert client.post(f"/api/concerns/{cid}/triage", json={"severity": "Low"}).status_code == 200
    assert client.post(f"/api/concerns/{cid}/answer", json={"response": "Fix planned"}).status_code == 200
    c = next(x for x in client.get("/api/concerns").json() if x["id"] == cid)
    assert c["status"] == "answered" and c["triage_met"] and c["answer_met"]


# ---- 6. The validation gate fails honestly ------------------------------------------------------
def test_gate_fails_against_original_targets(client):
    sign_in(client, "datasci")
    g = client.get("/api/gate").json()
    assert g["result"] == "fail" and g["headline"] == "FAIL against original targets."
    by = {m["key"]: m for m in g["measures"]}
    assert by["recall_lt30"]["met_original"] is False and by["auc_lt30"]["met_original"] is False
    assert by["recall_lt30"]["value"] > 0 and by["auc_lt30"]["value"] > 0


def test_change_record_approval_rules(client):
    sign_in(client, "datasci")
    cr = client.get("/api/change-records").json()[0]
    assert cr["code"] == "CR-001" and cr["status"] == "draft"
    url = f"/api/change-records/{cr['id']}"
    sign_in(client, "admin")
    assert client.post(f"{url}/raise", json={}).status_code == 403
    sign_in(client, "datasci")
    assert client.post(f"{url}/raise", json={}).status_code == 200
    assert client.post(f"{url}/review", json={}).status_code == 403  # data scientist cannot review
    sign_in(client, "sponsor")
    assert client.post(f"{url}/approve", json={}).status_code == 409  # not reviewed yet
    sign_in(client, "clinlead")
    assert client.post(f"{url}/review", json={"comment": "Evidence checked"}).status_code == 200
    sign_in(client, "sponsor")
    assert client.post(f"{url}/approve", json={}).status_code == 200
    g = client.get("/api/gate").json()
    assert g["cr_approved"] and "Original targets not met" in g["headline"]
    assert g["headline"].startswith("PASS against revised targets") == g["revised_pass"]


# ---- 7. Drift alerts fire -----------------------------------------------------------------------
def test_drift_injection_turns_measures_red(app, client):
    sign_in(client, "admin")
    client.post("/api/rollout/sites/2", json={"feed_active": True, "reason": "Start silent run"})
    client.post("/api/sim/jump", json={"day": 2})
    assert client.post("/api/sim/faults", json={"site_id": 2, "kind": "missing_rise", "rate": 0.5}).status_code == 200
    client.post("/api/sim/faults", json={"site_id": 2, "kind": "population_shift"})
    client.post("/api/sim/jump", json={"day": 12})
    m = client.get("/api/monitoring", params={"site_id": 2, "window": "rolling"}).json()
    assert m["data_quality"]["status"] == "red"
    assert any(d["status"] == "red" for d in m["drift"])
    with app.state.session_factory() as db:
        kinds = {i.kind for i in db.scalars(select(Incident).where(Incident.site_id == 2))}
    assert "data_quality" in kinds


def test_feed_outage_opens_high_incident(app, client):
    sign_in(client, "mlops")
    client.post("/api/sim/jump", json={"day": 1})
    client.post("/api/sim/faults", json={"site_id": 1, "kind": "feed_outage", "hours": 30})
    client.post("/api/sim/jump", json={"day": 3})
    m = client.get("/api/monitoring", params={"site_id": 1, "window": "cumulative"}).json()
    assert m["coverage"]["pct"] < 99
    with app.state.session_factory() as db:
        inc = db.scalars(select(Incident).where(Incident.kind == "feed_failure")).first()
    assert inc is not None and inc.severity == "High"


# ---- 8. Go-live is blocked by the checklist -----------------------------------------------------
def test_go_live_blocked_by_checklist(app, client):
    unit = _pilot_unit(app)
    sign_in(client, "clinlead")
    r = client.post(f"/api/units/{unit.id}/mode", json={"mode": "live", "reason": "Ready"})
    assert r.status_code == 409 and "checklist" in r.json()["detail"].lower() or "check" in r.json()["detail"]
    items = {i["key"]: i for i in client.get("/api/rollout").json()["sites"][0]["checklist"]}
    # validation cannot be signed while the gate fails
    assert client.post(f"/api/rollout/checklist/{items['validation']['id']}/sign",
                       json={"evidence": "Report"}).status_code == 409
    # the wrong role cannot sign
    assert client.post(f"/api/rollout/checklist/{items['privacy']['id']}/sign",
                       json={"evidence": "PIA"}).status_code == 403
    sign_in(client, "privacy")
    assert client.post(f"/api/rollout/checklist/{items['privacy']['id']}/sign",
                       json={"evidence": "PIA on file"}).status_code == 200
    with app.state.session_factory() as db:
        for item in db.scalars(select(ChecklistItem).where(ChecklistItem.site_id == 1)):
            item.signed_hour = 0
        db.commit()
    sign_in(client, "clinlead")
    assert client.post(f"/api/units/{unit.id}/mode", json={"mode": "live", "reason": "All signed"}).status_code == 200


# ---- 9. Audit log is complete -------------------------------------------------------------------
def test_audit_log_covers_module_k_actions(app, client):
    _go_live(client)
    sign_in(client, "nurse1")
    row = _first_flag(client)
    client.get(f"/api/patients/{row['id']}")
    client.post(f"/api/patients/{row['id']}/review", json={"decision": "no_follow_up"})
    sign_in(client, "admin")
    client.post("/api/admin/threshold", json={"weight": 1.3, "reason": "Test"})
    client.get("/api/admin/reports/usage", params={"format": "csv"})
    client.post(f"/api/units/{_pilot_unit(app).id}/pause", json={"reason": "Test pause"})
    need = {"score.view", "review.record", "unit.mode", "unit.pause", "threshold.change", "report.export",
            "worklist.view", "auth.login"}
    assert need <= _actions(app)
    sign_in(client, "privacy")
    assert client.get("/api/audit", params={"format": "csv"}).text.startswith("id,real_time")


# ---- 10. No real identifiers, and no screen implies the score decides care ----------------------
def test_no_real_identifiers(app, client):
    _go_live(client)
    sign_in(client, "nurse1")
    wl = client.get("/api/worklist", params={"days": 3}).json()
    holdout = app.state.holdout
    real_ids = {str(x) for x in holdout.ids["encounter_id"]} | {str(x) for x in holdout.ids["patient_nbr"]}
    text = client.get(f"/api/patients/{wl['rows'][0]['id']}").text + str(wl)
    assert not any(rid in text for rid in list(real_ids)[:500])
    assert "encounter_id" not in text and "patient_nbr" not in text
    detail = client.get(f"/api/patients/{wl['rows'][0]['id']}").json()
    assert detail["advisory"] == "Advisory only. Clinical judgement decides."
    assert "normal discharge care" in detail["flag_note"]


# ---- threshold, rollback and rules --------------------------------------------------------------
def test_threshold_change_applies_to_new_discharges_only(app, client):
    sign_in(client, "admin")
    client.post("/api/sim/jump", json={"day": 2})
    with app.state.session_factory() as db:
        before = {p.id: p.band for p in db.scalars(select(Prediction))}
    assert client.post("/api/admin/threshold", json={"weight": 1.6, "reason": ""}).status_code == 422
    r = client.post("/api/admin/threshold", json={"weight": 1.6, "reason": "Explore", "approval_ref": "MRC-9"})
    assert r.status_code == 200
    client.post("/api/sim/jump", json={"day": 4})
    with app.state.session_factory() as db:
        after = {p.id: (p.band, p.settings_version) for p in db.scalars(select(Prediction))}
    assert all(after[k][0] == v for k, v in before.items())
    assert any(sv == r.json()["version"] for _b, sv in after.values())
    hist = client.get("/api/admin/threshold").json()["history"]
    first = hist[-1]["version"]
    rb = client.post("/api/admin/settings/rollback", json={"version": first, "reason": "Back to 1.15"})
    assert rb.status_code == 200 and rb.json()["weight"] == 1.15


def test_only_admin_changes_threshold_route(client):
    for user in ("clinlead", "datasci", "mlops", "sponsor"):
        sign_in(client, user)
        assert client.post("/api/admin/threshold", json={"weight": 1.3, "reason": "x y z"}).status_code == 403


def test_targets_cannot_be_edited_as_rules(client):
    sign_in(client, "admin")
    r = client.post("/api/admin/rules", json={"changes": {"recall_lt30_min": 0.4}, "reason": "Try"})
    assert r.status_code == 422 and "change record" in r.json()["detail"]
    assert client.post("/api/admin/rules", json={"changes": {"psi_max": 0.2}, "reason": "Tighter"}).status_code == 200


def test_scenarios_load(client):
    sign_in(client, "mlops")
    names = [s["key"] for s in client.get("/api/sim/scenarios").json()]
    assert names == ["day0", "day45", "live", "drift"]
    assert client.post("/api/sim/scenarios/day45").json()["state"]["day"] == 45
    sign_in(client, "datasci")
    assert client.get("/api/change-records").json()[0]["status"] == "draft"


def test_training_quiz(client):
    sign_in(client, "nurse2")
    quiz = client.get("/api/training/quiz").json()
    assert len(quiz["questions"]) == 10
    from app.training import QUESTIONS
    answers = {i: a for i, (_q, _o, a, _e) in enumerate(QUESTIONS)}
    res = client.post("/api/training/submit", json={"answers": answers, "confidence_pct": 85}).json()
    assert res["passed"] and res["quiz_pct"] == 100
    low = client.post("/api/training/submit", json={"answers": answers, "confidence_pct": 50}).json()
    assert low["passed"] is False
