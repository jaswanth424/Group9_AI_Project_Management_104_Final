"""Clinical side: worklist (A), patient detail (B), review (C), report a concern (D), modes (F), pause (J)."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import governance, settings_svc
from .audit import log_action
from .auth.deps import current_user, get_db, require, require_any
from .auth.permissions import SITE_BOUND, Permission, Role, has
from .common import now, resolve_site, site_names
from .incidents import SUGGESTED_SEVERITY, open_incident
from .models import Concern, Encounter, Explanation, Incident, Prediction, Review, Site, Unit, User
from .scoring.reasons import FIELD_GROUPS, FIELD_LABELS, display_value, reason_text

P = Permission
router = APIRouter(prefix="/api", tags=["clinical"])

FLAG_NOTE = ("A High band means the model ranks this patient among those at higher risk of readmission within "
             "30 days. The model misses about half of early readmissions, so no flag does not mean low risk. "
             "Patients without a flag still get normal discharge care.")
SILENT_TEXT = "Silent pilot: scores are being recorded but not shown."
SCORE_TOOLTIP = ("Relative score from 0 to 100. It ranks patients against each other. It is not the chance of "
                 "readmission, because the model's probabilities are not calibrated.")
BAND_TEXT = {"High": "Higher risk of readmission within 30 days.",
             "Moderate": "Readmission possible, but later than 30 days.",
             "Low": "No readmission predicted."}


def _visible(pred: Prediction | None, unit: Unit) -> bool:
    return bool(pred and pred.shown and unit.mode == "live")


def _review_status(review: Review | None) -> str:
    if review is None:
        return "not_reviewed"
    return "follow_up" if review.decision == "follow_up" else "reviewed"


def _top_reason(db: Session, pred_id: int) -> str | None:
    e = db.scalars(select(Explanation).where(Explanation.prediction_id == pred_id)
                   .order_by(Explanation.rank).limit(1)).first()
    return reason_text(e.field, e.value, e.shap_lt30) if e else None


def _unit_payload(unit: Unit, site: Site) -> dict:
    return {"id": unit.id, "name": unit.name, "mode": unit.mode, "site_id": site.id, "site": site.name,
            "follow_up_capacity": unit.follow_up_capacity, "pause_reason": unit.pause_reason,
            "paused_at_hour": unit.paused_at_hour, "feed_active": unit.feed_active}


@router.get("/worklist")
def worklist(request: Request, site_id: int | None = None, days: int = Query(1, ge=1, le=14),
             db: Session = Depends(get_db), user: User = Depends(require(P.worklist_view))):
    sid = resolve_site(db, user, site_id)
    site = db.get(Site, sid)
    unit = db.scalars(select(Unit).where(Unit.site_id == sid)).first()
    hour, run = now(db)
    first_day = hour // 24 - days + 1
    encs = db.scalars(select(Encounter).where(Encounter.unit_id == unit.id, Encounter.run_number == run,
                                              Encounter.discharge_hour >= first_day * 24,
                                              Encounter.discharge_hour <= hour)
                      .order_by(Encounter.discharge_hour.desc())).all()
    preds = {p.encounter_id: p for p in db.scalars(select(Prediction).where(
        Prediction.encounter_id.in_([e.id for e in encs])))}
    reviews = {r.prediction_id: r for r in db.scalars(select(Review).where(
        Review.prediction_id.in_([p.id for p in preds.values()])))}
    rows, flagged_today = [], 0
    for e in encs:
        pred = preds.get(e.id)
        vis = _visible(pred, unit)
        review = reviews.get(pred.id) if pred else None
        if vis and pred.band == "High" and e.discharge_hour // 24 == hour // 24:
            flagged_today += 1
        rows.append({
            "id": e.id, "name": e.fake_name, "mrn": e.fake_mrn, "discharge_hour": e.discharge_hour,
            "age": display_value("age", e.inputs.get("age", "")), "sex": e.inputs.get("gender"),
            "length_of_stay": e.inputs.get("time_in_hospital"),
            "disposition": display_value("discharge_disposition", e.inputs.get("discharge_disposition", "")),
            "scored": pred is not None, "visible": vis,
            "band": pred.band if vis else None,
            "score": round(pred.prob_lt30 * 100) if vis else None,
            "top_reason": _top_reason(db, pred.id) if vis else None,
            "review_status": _review_status(review) if vis else None,
        })
    # Log a worklist view at most every two minutes per user, so screen refreshes do not flood the log
    seen = getattr(request.app.state, "worklist_logged", None)
    if seen is None:
        seen = request.app.state.worklist_logged = {}
    key = (user.id, unit.id)
    if time.monotonic() - seen.get(key, 0) > 120:
        seen[key] = time.monotonic()
        log_action(db, user, "worklist.view", f"unit {unit.id}", {"mode": unit.mode, "rows": len(rows)})
    return {"unit": _unit_payload(unit, site), "hour": hour, "rows": rows, "flag_note": FLAG_NOTE,
            "silent_text": SILENT_TEXT, "score_tooltip": SCORE_TOOLTIP, "flagged_today": flagged_today,
            "over_capacity": flagged_today > unit.follow_up_capacity,
            "can_review": has(user.role, P.review_record)}


def _load_encounter(db: Session, user: User, encounter_id: int) -> tuple[Encounter, Unit]:
    enc = db.get(Encounter, encounter_id)
    if enc is None:
        raise HTTPException(404, "No such patient")
    if Role(user.role) in SITE_BOUND and enc.site_id != user.site_id:
        raise HTTPException(403, "You can only see your own site")
    return enc, db.get(Unit, enc.unit_id)


@router.get("/patients/{encounter_id}")
def patient(encounter_id: int, request: Request, db: Session = Depends(get_db),
            user: User = Depends(require(P.worklist_view))):
    enc, unit = _load_encounter(db, user, encounter_id)
    pred = db.scalars(select(Prediction).where(Prediction.encounter_id == enc.id)).first()
    vis = _visible(pred, unit)
    groups = [{"group": g, "fields": [{"field": f, "label": FIELD_LABELS[f],
                                        "value": display_value(f, enc.inputs.get(f, "")),
                                        "unseen": f in (enc.unseen or [])} for f in fields]}
              for g, fields in FIELD_GROUPS.items()]
    out = {"id": enc.id, "name": enc.fake_name, "mrn": enc.fake_mrn, "discharge_hour": enc.discharge_hour,
           "unit": _unit_payload(unit, db.get(Site, enc.site_id)), "groups": groups, "visible": vis,
           "scored": pred is not None, "advisory": "Advisory only. Clinical judgement decides.",
           "flag_note": FLAG_NOTE, "score_tooltip": SCORE_TOOLTIP, "silent_text": SILENT_TEXT,
           "reasons_note": "Factors behind this score. They show association, not cause.",
           "can_review": has(user.role, P.review_record) and vis}
    if vis:
        exps = db.scalars(select(Explanation).where(Explanation.prediction_id == pred.id)
                          .order_by(Explanation.rank)).all()
        out.update({
            "band": pred.band, "band_text": BAND_TEXT[pred.band], "score": round(pred.prob_lt30 * 100),
            "model_version": pred.model_version, "settings_version": pred.settings_version,
            "scored_hour": pred.scored_hour, "latency_ms": pred.latency_ms,
            "reasons": [{"text": reason_text(e.field, e.value, e.shap_lt30), "direction":
                         "up" if e.shap_lt30 > 0 else "down"} for e in exps[:3]],
            "shap": [{"field": e.field, "label": FIELD_LABELS.get(e.field, e.field),
                      "value": display_value(e.field, e.value), "shap": e.shap_lt30} for e in exps],
        })
        review = db.scalars(select(Review).where(Review.prediction_id == pred.id)).first()
        if review:
            who = db.get(User, review.user_id) if review.user_id else None
            out["review"] = {"id": review.id, "decision": review.decision, "follow_up_type": review.follow_up_type,
                             "disagree_reason": review.disagree_reason, "note": review.note,
                             "by": who.display_name if who else "Simulated clinician",
                             "role": review.role, "simulated": review.simulated, "hour": review.created_hour,
                             "follow_up_done_hour": review.follow_up_done_hour}
        log_action(db, user, "score.view", f"patient {enc.fake_mrn}", {"encounter": enc.id, "band": pred.band})
    else:
        log_action(db, user, "patient.view", f"patient {enc.fake_mrn}", {"encounter": enc.id, "mode": unit.mode})
    opts = settings_svc.get_active(db).data["clinical"]
    out["options"] = {"follow_up_types": opts["follow_up_types"], "disagree_reasons": opts["disagree_reasons"]}
    return out


class ReviewBody(BaseModel):
    decision: str
    follow_up_type: str | None = None
    disagree_reason: str | None = None
    note: str | None = Field(default=None, max_length=1000)


@router.post("/patients/{encounter_id}/review")
def record_review(encounter_id: int, body: ReviewBody, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require(P.review_record))):
    enc, unit = _load_encounter(db, user, encounter_id)
    pred = db.scalars(select(Prediction).where(Prediction.encounter_id == enc.id)).first()
    if not _visible(pred, unit):
        raise HTTPException(409, "Scores are not shown in silent or paused mode, so there is nothing to review.")
    if db.scalars(select(Review).where(Review.prediction_id == pred.id)).first():
        raise HTTPException(409, "This score has already been reviewed.")
    opts = settings_svc.get_active(db).data["clinical"]
    note = (body.note or "").strip() or None
    if body.decision == "follow_up":
        if body.follow_up_type not in opts["follow_up_types"]:
            raise HTTPException(422, "Choose a follow-up type.")
    elif body.decision == "disagree":
        if body.disagree_reason not in opts["disagree_reasons"]:
            raise HTTPException(422, "A reason is required to disagree with the score.")
        if body.disagree_reason == "Other" and not note:
            raise HTTPException(422, "Describe the reason when you choose Other.")
    elif body.decision != "no_follow_up":
        raise HTTPException(422, "Unknown decision.")
    hour, _ = now(db)
    review = Review(prediction_id=pred.id, user_id=user.id, role=user.role, decision=body.decision,
                    follow_up_type=body.follow_up_type if body.decision == "follow_up" else None,
                    disagree_reason=body.disagree_reason if body.decision == "disagree" else None,
                    note=note, simulated=False, created_hour=hour)
    db.add(review)
    db.flush()
    log_action(db, user, "review.record", f"patient {enc.fake_mrn}",
               {"decision": body.decision, "follow_up_type": review.follow_up_type,
                "disagree_reason": review.disagree_reason, "band": pred.band, "encounter": enc.id}, commit=False)
    db.commit()
    return {"id": review.id, "decision": review.decision}


@router.post("/reviews/{review_id}/follow-up-done")
def follow_up_done(review_id: int, db: Session = Depends(get_db), user: User = Depends(require(P.review_record))):
    review = db.get(Review, review_id)
    if review is None or review.decision != "follow_up":
        raise HTTPException(404, "No follow-up to complete")
    pred = db.get(Prediction, review.prediction_id)
    enc, _unit = _load_encounter(db, user, pred.encounter_id)
    if review.follow_up_done_hour is None:
        review.follow_up_done_hour = now(db)[0]
        log_action(db, user, "follow_up.complete", f"patient {enc.fake_mrn}", {"review": review.id}, commit=False)
        db.commit()
    return {"ok": True}


# ---- report a concern (module D) ----------------------------------------------------------------
CATEGORIES = {"safety": "Patient safety", "privacy": "Privacy", "data_error": "Data error",
              "usability": "Usability", "other": "Other"}


class ConcernBody(BaseModel):
    category: str
    description: str = Field(min_length=5, max_length=2000)
    encounter_id: int | None = None
    site_id: int | None = None


@router.post("/concerns")
def report_concern(body: ConcernBody, db: Session = Depends(get_db),
                   user: User = Depends(require(P.concern_report))):
    if body.category not in CATEGORIES:
        raise HTTPException(422, "Choose a category.")
    site_id = user.site_id or body.site_id
    if body.encounter_id is not None:
        enc, _ = _load_encounter(db, user, body.encounter_id)
        site_id = enc.site_id
    if site_id is None:
        site_id = db.scalars(select(Site).where(Site.is_pilot.is_(True))).first().id
    hour, run = now(db)
    suggested = SUGGESTED_SEVERITY[body.category]
    concern = Concern(run_number=run, user_id=user.id, username=user.username, role=user.role, site_id=site_id,
                      category=body.category, description=body.description.strip(), encounter_id=body.encounter_id,
                      suggested_severity=suggested, status="open", created_hour=hour)
    db.add(concern)
    db.flush()
    log_action(db, user, "concern.report", f"concern {concern.id}",
               {"category": body.category, "suggested_severity": suggested, "encounter": body.encounter_id},
               commit=False)
    incident = None
    if suggested == "Critical":
        incident = open_incident(db, severity="Critical", source="concern", kind=f"concern_{body.category}",
                                 title=f"Critical concern: {CATEGORIES[body.category]}",
                                 description=body.description.strip(), site_id=site_id, concern_id=concern.id,
                                 user=user, commit=False)
        concern.incident_id = incident.id
    db.commit()
    return {"id": concern.id, "suggested_severity": suggested, "incident_id": incident.id if incident else None,
            "message": ("Concern recorded. It was marked Critical, so an incident is open and the score display "
                        "must be paused within 1 hour.") if incident else
                       "Concern recorded. The clinical lead will triage it within 1 business day."}


def _concern_dict(c: Concern, names: dict[int, str], hour: int) -> dict:
    triage_due, answer_due = c.created_hour + 24, c.created_hour + 120
    return {"id": c.id, "category": c.category, "category_label": CATEGORIES.get(c.category, c.category),
            "description": c.description, "reported_by": c.username, "role": c.role,
            "site": names.get(c.site_id, ""), "site_id": c.site_id, "encounter_id": c.encounter_id,
            "suggested_severity": c.suggested_severity, "severity": c.severity, "status": c.status,
            "response": c.response, "created_hour": c.created_hour, "triaged_hour": c.triaged_hour,
            "answered_hour": c.answered_hour, "incident_id": c.incident_id,
            "triage_due_hour": triage_due, "answer_due_hour": answer_due,
            "triage_overdue": c.triaged_hour is None and hour > triage_due,
            "answer_overdue": c.answered_hour is None and hour > answer_due,
            "triage_met": None if c.triaged_hour is None else c.triaged_hour <= triage_due,
            "answer_met": None if c.answered_hour is None else c.answered_hour <= answer_due}


@router.get("/concerns/mine")
def my_concerns(db: Session = Depends(get_db), user: User = Depends(require(P.concern_report))):
    hour, run = now(db)
    names = site_names(db)
    return [_concern_dict(c, names, hour) for c in db.scalars(
        select(Concern).where(Concern.user_id == user.id, Concern.run_number == run).order_by(Concern.id.desc()))]


@router.get("/concerns")
def list_concerns(db: Session = Depends(get_db),
                  user: User = Depends(require_any(P.concerns_triage, P.incidents_view))):
    hour, run = now(db)
    q = select(Concern).where(Concern.run_number == run).order_by(Concern.id.desc())
    if Role(user.role) in SITE_BOUND:
        q = q.where(Concern.site_id == user.site_id)
    names = site_names(db)
    return [_concern_dict(c, names, hour) for c in db.scalars(q)]


class TriageBody(BaseModel):
    severity: str


@router.post("/concerns/{concern_id}/triage")
def triage(concern_id: int, body: TriageBody, db: Session = Depends(get_db),
           user: User = Depends(require(P.concerns_triage))):
    c = db.get(Concern, concern_id)
    if c is None or (Role(user.role) in SITE_BOUND and c.site_id != user.site_id):
        raise HTTPException(404, "No such concern")
    if body.severity not in ("Critical", "High", "Medium", "Low"):
        raise HTTPException(422, "Unknown severity")
    hour, _ = now(db)
    c.severity, c.status = body.severity, "triaged" if c.status == "open" else c.status
    c.triaged_hour = c.triaged_hour if c.triaged_hour is not None else hour
    if c.incident_id is None and body.severity in ("Critical", "High"):
        inc = open_incident(db, severity=body.severity, source="concern", kind=f"concern_{c.category}",
                            title=f"{body.severity} concern: {CATEGORIES[c.category]}", description=c.description,
                            site_id=c.site_id, concern_id=c.id, user=user, commit=False)
        c.incident_id = inc.id
    log_action(db, user, "concern.triage", f"concern {c.id}",
               {"severity": body.severity, "suggested": c.suggested_severity}, commit=False)
    db.commit()
    return {"ok": True, "incident_id": c.incident_id}


class AnswerBody(BaseModel):
    response: str = Field(min_length=3, max_length=2000)


@router.post("/concerns/{concern_id}/answer")
def answer(concern_id: int, body: AnswerBody, db: Session = Depends(get_db),
           user: User = Depends(require(P.concerns_triage))):
    c = db.get(Concern, concern_id)
    if c is None or (Role(user.role) in SITE_BOUND and c.site_id != user.site_id):
        raise HTTPException(404, "No such concern")
    if c.triaged_hour is None:
        raise HTTPException(409, "Triage the concern before answering it.")
    hour, _ = now(db)
    c.response, c.status, c.answered_hour = body.response.strip(), "answered", hour
    log_action(db, user, "concern.answer", f"concern {c.id}", {}, commit=False)
    db.commit()
    return {"ok": True}


# ---- unit modes and pause (modules F and J) -----------------------------------------------------
class ModeBody(BaseModel):
    mode: str
    reason: str = Field(min_length=3, max_length=500)


class PauseBody(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


def _unit_for_action(db: Session, user: User, unit_id: int) -> Unit:
    unit = db.get(Unit, unit_id)
    if unit is None:
        raise HTTPException(404, "No such unit")
    if Role(user.role) in SITE_BOUND and unit.site_id != user.site_id:
        raise HTTPException(403, "You can only change your own site")
    return unit


@router.post("/units/{unit_id}/mode")
def set_mode(unit_id: int, body: ModeBody, request: Request, db: Session = Depends(get_db),
             user: User = Depends(require(P.mode_switch))):
    unit = _unit_for_action(db, user, unit_id)
    if body.mode not in ("silent", "live"):
        raise HTTPException(422, "Mode must be silent or live. Use pause to suspend the display.")
    if unit.mode == "paused":
        raise HTTPException(409, "The display is paused. Resume it first.")
    if body.mode == "live" and unit.mode != "live":
        if not governance.checklist_complete(db, unit.site_id):
            raise HTTPException(409, "Go-live is blocked until every pre-go-live check is signed.")
    old = unit.mode
    unit.mode = body.mode
    log_action(db, user, "unit.mode", f"unit {unit.id}", {"from": old, "to": body.mode, "reason": body.reason},
               commit=False)
    db.commit()
    return {"id": unit.id, "mode": unit.mode}


@router.post("/units/{unit_id}/pause")
def pause_unit(unit_id: int, body: PauseBody, db: Session = Depends(get_db),
               user: User = Depends(require(P.scores_pause))):
    unit = _unit_for_action(db, user, unit_id)
    if unit.mode == "paused":
        raise HTTPException(409, "Already paused.")
    hour, run = now(db)
    unit.mode_before_pause, unit.mode = unit.mode, "paused"
    unit.pause_reason, unit.paused_at_hour = body.reason.strip(), hour
    linked = []
    for inc in db.scalars(select(Incident).where(Incident.run_number == run, Incident.pause_required.is_(True),
                                                 Incident.paused_hour.is_(None),
                                                 Incident.site_id == unit.site_id)):
        inc.paused_hour = hour
        if inc.responded_hour is None:
            inc.responded_hour, inc.status = hour, "responding"
        inc.notes = (inc.notes or []) + [{"hour": hour, "by": user.display_name,
                                          "text": f"Score display paused: {body.reason.strip()}"}]
        linked.append(inc.id)
    log_action(db, user, "unit.pause", f"unit {unit.id}",
               {"reason": body.reason.strip(), "incidents": linked, "previous_mode": unit.mode_before_pause},
               commit=False)
    db.commit()
    return {"id": unit.id, "mode": unit.mode, "incidents": linked}


@router.post("/units/{unit_id}/resume")
def resume_unit(unit_id: int, body: PauseBody, db: Session = Depends(get_db),
                user: User = Depends(require(P.scores_pause))):
    unit = _unit_for_action(db, user, unit_id)
    if unit.mode != "paused":
        raise HTTPException(409, "The display is not paused.")
    unit.mode = unit.mode_before_pause or "silent"
    log_action(db, user, "unit.resume", f"unit {unit.id}", {"reason": body.reason.strip(), "mode": unit.mode},
               commit=False)
    unit.pause_reason = unit.paused_at_hour = unit.mode_before_pause = None
    db.commit()
    return {"id": unit.id, "mode": unit.mode}


@router.get("/units")
def list_units(db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = select(Unit)
    if Role(user.role) in SITE_BOUND:
        q = q.where(Unit.site_id == user.site_id)
    sites = {s.id: s for s in db.scalars(select(Site))}
    return [_unit_payload(u, sites[u.site_id]) | {"is_pilot": sites[u.site_id].is_pilot,
                                                    "country": sites[u.site_id].country,
                                                    "phase": sites[u.site_id].phase}
            for u in db.scalars(q.order_by(Unit.id))]
