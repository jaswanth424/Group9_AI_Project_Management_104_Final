"""Discharge context, clinician priority, the follow-up plan and the side menu counts."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text

from app.db import add_missing_columns
from app.models import AuditLog

from .appfixtures import make_app, sign_in
from .test_acceptance import _first_flag, _go_live


@pytest.fixture()
def app(artifacts_dir, tmp_path):
    return make_app(artifacts_dir, tmp_path)


@pytest.fixture()
def client(app):
    return TestClient(app)


def _actions(app, action):
    with app.state.session_factory() as db:
        return db.scalars(select(AuditLog).where(AuditLog.action == action)).all()


def test_worklist_and_patient_carry_context(client):
    _go_live(client)
    sign_in(client, "nurse1")
    wl = client.get("/api/worklist", params={"days": 2}).json()
    row = wl["rows"][0]
    assert row["initials"] and row["room"] and "today" in row
    assert {"planned_today", "slots_left", "can_edit_capacity"} <= set(wl)
    assert wl["can_edit_capacity"] is False
    p = client.get(f"/api/patients/{row['id']}").json()
    assert p["context"]["attending"].startswith("Dr. ")
    assert p["facts"] and all({"icon", "title", "detail"} <= set(f) for f in p["facts"])
    assert isinstance(p["to_confirm"], list)
    assert "Fictional" in p["fictional_note"]
    assert p["options"]["priorities"] == ["High", "Medium", "Standard"]
    assert "Care coordinator team" in p["options"]["assignees"]


def test_follow_up_goes_on_plan_and_can_be_updated_done_or_removed(app, client):
    _go_live(client)
    sign_in(client, "nurse1")
    row = _first_flag(client)
    url = f"/api/patients/{row['id']}/review"
    assert client.post(url, json={"decision": "follow_up", "follow_up_type": "Call within 48 hours",
                                  "priority": "Urgent"}).status_code == 422
    assert client.post(url, json={"decision": "follow_up", "follow_up_type": "Call within 48 hours",
                                  "assigned_to": "Someone else"}).status_code == 422
    before = client.get("/api/follow-ups").json()
    r = client.post(url, json={"decision": "follow_up", "follow_up_type": "Call within 48 hours",
                               "priority": "High", "assigned_to": "Tomas Lindqvist", "note": "Confirm transport"})
    assert r.status_code == 200, r.text
    plan = client.get("/api/follow-ups").json()
    mine = [i for i in plan["open"] if i["patient"]["id"] == row["id"]]
    assert mine and mine[0]["review"]["priority"] == "High" and mine[0]["review"]["assigned_to"] == "Tomas Lindqvist"
    assert plan["planned_today"] == before["planned_today"] + 1
    review_id = mine[0]["review"]["id"]

    # Update priority and assignee. The decision cannot be changed this way.
    r = client.patch(f"/api/reviews/{review_id}", json={"priority": "Medium", "assigned_to": "Priya Raman"})
    assert r.status_code == 200 and r.json()["changed"] == ["assigned_to", "priority"]
    assert client.patch(f"/api/reviews/{review_id}", json={"priority": "Low"}).status_code == 422
    assert _actions(app, "review.update")

    # Removing needs a reason and gives the slot back
    assert client.post(f"/api/reviews/{review_id}/remove-from-plan", json={"reason": ""}).status_code == 422
    assert client.post(f"/api/reviews/{review_id}/remove-from-plan",
                       json={"reason": "Family doctor already booked"}).status_code == 200
    plan = client.get("/api/follow-ups").json()
    assert not [i for i in plan["open"] if i["review"]["id"] == review_id]
    assert [i for i in plan["closed"] if i["review"]["id"] == review_id]
    assert plan["planned_today"] == before["planned_today"]
    assert client.post(f"/api/reviews/{review_id}/follow-up-done").status_code == 409
    assert _actions(app, "follow_up.remove")


def test_priority_defaults_from_band(client):
    _go_live(client)
    sign_in(client, "nurse1")
    row = _first_flag(client)
    client.post(f"/api/patients/{row['id']}/review", json={"decision": "no_follow_up"})
    p = client.get(f"/api/patients/{row['id']}").json()
    assert p["review"]["priority"] == p["suggested_priority"]


def test_other_roles_cannot_change_reviews(client):
    _go_live(client)
    sign_in(client, "nurse1")
    row = _first_flag(client)
    client.post(f"/api/patients/{row['id']}/review", json={"decision": "follow_up",
                                                           "follow_up_type": "Call within 48 hours"})
    rid = client.get(f"/api/patients/{row['id']}").json()["review"]["id"]
    sign_in(client, "admin")
    assert client.get("/api/follow-ups").status_code == 200
    assert client.patch(f"/api/reviews/{rid}", json={"priority": "High"}).status_code == 403
    assert client.post(f"/api/reviews/{rid}/remove-from-plan", json={"reason": "test"}).status_code == 403


def test_care_team_counts_follow_permissions(client):
    _go_live(client)
    sign_in(client, "nurse1")
    t = client.get("/api/care-team").json()
    assert t["site"] == "Cedar Valley Hospital" and t["shift"]
    assert {s["name"] for s in t["staff"]} == {"Priya Raman", "Tomas Lindqvist"}
    assert "/worklist" in t["counts"] and "/follow-ups" in t["counts"] and "/incidents" not in t["counts"]
    sign_in(client, "admin")
    assert "/incidents" in client.get("/api/care-team").json()["counts"]


def test_disagree_can_still_arrange_follow_up(client):
    _go_live(client)
    sign_in(client, "nurse1")
    row = _first_flag(client)
    url = f"/api/patients/{row['id']}/review"
    # The follow-up type is still checked when a disagreement arranges a call
    assert client.post(url, json={"decision": "disagree", "disagree_reason": "Clinical context not in data",
                                  "follow_up_type": "Not a type"}).status_code == 422
    r = client.post(url, json={"decision": "disagree", "disagree_reason": "Clinical context not in data",
                               "follow_up_type": "Medication review", "assigned_to": "Tomas Lindqvist"})
    assert r.status_code == 200, r.text
    p = client.get(f"/api/patients/{row['id']}").json()
    assert p["review"]["decision"] == "disagree" and p["review"]["on_plan"] is True
    plan = client.get("/api/follow-ups").json()
    assert [i for i in plan["open"] if i["patient"]["id"] == row["id"]]
    wl = client.get("/api/worklist", params={"days": 2}).json()
    assert [x for x in wl["rows"] if x["id"] == row["id"]][0]["review_status"] == "follow_up"


def test_disagree_without_follow_up_stays_off_the_plan(client):
    _go_live(client)
    sign_in(client, "nurse1")
    row = _first_flag(client)
    client.post(f"/api/patients/{row['id']}/review",
                json={"decision": "disagree", "disagree_reason": "Patient already has a plan"})
    p = client.get(f"/api/patients/{row['id']}").json()
    assert p["review"]["on_plan"] is False and p["review"]["assigned_to"] is None
    assert not [i for i in client.get("/api/follow-ups").json()["open"] if i["patient"]["id"] == row["id"]]


def test_call_attempt_keeps_call_open(app, client):
    _go_live(client)
    sign_in(client, "nurse1")
    row = _first_flag(client)
    client.post(f"/api/patients/{row['id']}/review", json={"decision": "follow_up",
                                                           "follow_up_type": "Call within 48 hours"})
    rid = client.get(f"/api/patients/{row['id']}").json()["review"]["id"]
    assert client.post(f"/api/reviews/{rid}/attempt", json={"outcome": "maybe"}).status_code == 422
    r = client.post(f"/api/reviews/{rid}/attempt", json={"outcome": "no_answer"})
    assert r.status_code == 200 and r.json()["attempts"] == 1
    client.post(f"/api/reviews/{rid}/attempt", json={"outcome": "left_message"})
    item = [i for i in client.get("/api/follow-ups").json()["open"] if i["review"]["id"] == rid][0]
    assert item["review"]["attempts"] == 2 and item["review"]["last_attempt_outcome"] == "Left a message"
    assert len(_actions(app, "follow_up.attempt")) == 2
    assert client.post(f"/api/reviews/{rid}/follow-up-done").status_code == 200
    assert client.post(f"/api/reviews/{rid}/attempt", json={"outcome": "no_answer"}).status_code == 409
    wl = client.get("/api/worklist", params={"days": 2}).json()
    assert [x for x in wl["rows"] if x["id"] == row["id"]][0]["review_status"] == "call_done"


def test_done_count_is_not_capped_by_the_list(client):
    _go_live(client)
    sign_in(client, "nurse1")
    plan = client.get("/api/follow-ups").json()
    shown_done = [i for i in plan["closed"] if i["review"]["follow_up_done_hour"] is not None]
    assert plan["done_7d"] >= len(shown_done)
    assert plan["closed_total"] >= len(plan["closed"])


def test_side_menu_counts_reviews_still_to_do(client):
    _go_live(client)
    sign_in(client, "nurse1")
    wl = client.get("/api/worklist").json()
    pending = [r for r in wl["rows"] if r["today"] and r["visible"] and r["review_status"] == "not_reviewed"]
    assert client.get("/api/care-team").json()["counts"]["/worklist"] == len(pending)
    if pending:
        client.post(f"/api/patients/{pending[0]['id']}/review", json={"decision": "no_follow_up"})
        assert client.get("/api/care-team").json()["counts"]["/worklist"] == len(pending) - 1


def test_destination_reads_plainly(client):
    from app.clinical_context import to_confirm
    from app.scoring.reasons import display_value
    assert display_value("discharge_disposition", "Unknown") == "Not recorded"
    assert display_value("discharge_disposition", "Home") == "Home"
    assert any("not recorded" in t for t in to_confirm({"discharge_disposition": "Unknown"}))


def test_old_database_gets_new_columns(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE reviews (id INTEGER PRIMARY KEY, prediction_id INTEGER, role VARCHAR(30), "
                          "decision VARCHAR(20), created_hour INTEGER)"))
    added = add_missing_columns(engine)
    assert {"reviews.priority", "reviews.assigned_to", "reviews.removed_hour", "reviews.attempts"} <= set(added)
    assert add_missing_columns(engine) == []


def test_simulated_calls_count_as_done_only_once_made(client):
    _go_live(client)
    sign_in(client, "nurse1")
    plan = client.get("/api/follow-ups").json()
    assert plan["open"] or plan["closed"]
    assert all(i["review"]["follow_up_done_hour"] is None for i in plan["open"])
    done = [i for i in plan["closed"] if i["review"]["follow_up_done_hour"] is not None]
    assert all(i["review"]["follow_up_done_hour"] <= plan["hour"] for i in done)
    assert client.get("/api/care-team").json()["counts"]["/follow-ups"] == len(plan["open"])
