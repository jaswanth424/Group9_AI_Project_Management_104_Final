"""Clinical side: worklist (A), patient detail (B), review (C), report a concern (D), modes (F), pause (J)."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from . import settings_svc
from .audit import log_action
from .auth.deps import current_user, get_db, require, require_any
from .auth.permissions import SITE_BOUND, Permission, Role, has
from .common import now, resolve_site, site_names
from .auth.permissions import ROLE_LABELS
from .clinical_context import PRIORITIES, SUGGESTED_PRIORITY, age_years, record_facts, to_confirm
from .incidents import SUGGESTED_SEVERITY, open_incident
from .models import Concern, Encounter, Explanation, Incident, Prediction, Review, Site, Unit, User
from .scoring.reasons import FIELD_GROUPS, FIELD_LABELS, display_value, reason_text
from .sim.names import covering_nurse, fake_context, initials

P = Permission
router = APIRouter(prefix="/api", tags=["clinical"])

FLAG_NOTE = ("A High band means the model ranks this patient among those at higher risk of readmission within "
             "30 days. The model misses about half of early readmissions, so no flag does not mean low risk. "
             "Patients without a flag still get normal discharge care.")
SILENT_TEXT = "Scores are hidden on this unit. Give every patient the usual discharge care."
SCORE_TOOLTIP = ("Relative score from 0 to 100. It ranks patients against each other. It is not the chance of "
                 "readmission, because the model's probabilities are not calibrated.")
BAND_TEXT = {"High": "Higher risk of readmission within 30 days.",
             "Moderate": "Readmission possible, but later than 30 days.",
             "Low": "No readmission predicted."}


def _visible(pred: Prediction | None, unit: Unit) -> bool:
    return bool(pred and pred.shown and unit.mode == "live")


def _review_status(review: Review | None, hour: int) -> str:
    if review is None:
        return "not_reviewed"
    if not review.on_plan or review.removed_hour is not None:
        return "reviewed"
    # A simulated call carries the hour it will be made, so it counts as done only once that hour has passed
    done = review.follow_up_done_hour is not None and review.follow_up_done_hour <= hour
    return "call_done" if done else "follow_up"


def _sex(inputs: dict) -> str:
    """Sex as recorded, or a plain note when the record has none."""
    value = display_value("gender", inputs.get("gender", ""))
    return "sex not recorded" if value == "Not recorded" else value


def _context(enc: Encounter, site: Site) -> dict:
    """Ward details for the worklist and the patient summary. Room and attending are made up."""
    inputs = enc.inputs
    return {"initials": initials(enc.fake_name), "age_years": age_years(inputs), "sex": _sex(inputs),
            **fake_context(enc.id, site.code),
            "diagnosis": display_value("diag_1_category", inputs.get("diag_1_category", "")),
            "destination": display_value("discharge_disposition", inputs.get("discharge_disposition", "")),
            "length_of_stay": inputs.get("time_in_hospital")}


def _who(db: Session, review: Review) -> str:
    if review.user_id:
        u = db.get(User, review.user_id)
        if u:
            return u.display_name
    pred = db.get(Prediction, review.prediction_id)
    return covering_nurse(pred.encounter_id if pred else review.id)


def _review_payload(db: Session, review: Review) -> dict:
    return {"id": review.id, "decision": review.decision, "follow_up_type": review.follow_up_type,
            "disagree_reason": review.disagree_reason, "note": review.note, "by": _who(db, review),
            "role": "nurse" if review.simulated else review.role, "simulated": review.simulated, "hour": review.created_hour,
            "follow_up_done_hour": review.follow_up_done_hour, "priority": review.priority,
            "assigned_to": review.assigned_to, "removed_hour": review.removed_hour,
            "removed_reason": review.removed_reason, "updated_hour": review.updated_hour,
            "on_plan": review.on_plan, "attempts": review.attempts or 0,
            "last_attempt_hour": review.last_attempt_hour, "last_attempt_outcome": review.last_attempt_outcome}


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
    today = hour // 24
    for e in encs:
        pred = preds.get(e.id)
        vis = _visible(pred, unit)
        review = reviews.get(pred.id) if pred else None
        if vis and pred.band == "High" and e.discharge_hour // 24 == today:
            flagged_today += 1
        ctx = _context(e, site)
        rows.append({
            "id": e.id, "name": e.fake_name, "mrn": e.fake_mrn, "discharge_hour": e.discharge_hour,
            "today": e.discharge_hour // 24 == today, "manual": e.source_row < 0,
            "age": ctx["age_years"], "sex": ctx["sex"], "initials": ctx["initials"], "room": ctx["room"],
            "length_of_stay": ctx["length_of_stay"], "disposition": ctx["destination"],
            "scored": pred is not None, "visible": vis,
            "band": pred.band if vis else None,
            "score": round(pred.prob_lt30 * 100) if vis else None,
            "top_reason": _top_reason(db, pred.id) if vis else None,
            "review_status": _review_status(review, hour) if vis else None,
            "priority": review.priority if vis and review else None,
            "suggested_priority": SUGGESTED_PRIORITY[pred.band] if vis else None,
        })
    planned_today = _planned_today(db, unit.id, run, today)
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
            "can_review": has(user.role, P.review_record),
            "can_edit_capacity": has(user.role, P.sites_manage),
            "planned_today": planned_today,
            "slots_left": max(unit.follow_up_capacity - planned_today, 0),
            "advisory": "Advisory only. Clinical judgement decides."}


def _plan_query(unit_id: int, run: int):
    return (select(Review).join(Prediction, Review.prediction_id == Prediction.id)
            .join(Encounter, Prediction.encounter_id == Encounter.id)
            .where(Encounter.unit_id == unit_id, Encounter.run_number == run, Review.follow_up_type.is_not(None)))


def _planned_today(db: Session, unit_id: int, run: int, day: int) -> int:
    """Follow-up calls planned today on this unit. Removed calls give their slot back."""
    q = _plan_query(unit_id, run).where(Review.removed_hour.is_(None), Review.created_hour >= day * 24,
                                        Review.created_hour < (day + 1) * 24)
    return len(db.scalars(q).all())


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
    site = db.get(Site, enc.site_id)
    out = {"id": enc.id, "name": enc.fake_name, "mrn": enc.fake_mrn, "discharge_hour": enc.discharge_hour,
           "manual": enc.source_row < 0,
           "unit": _unit_payload(unit, site), "groups": groups, "visible": vis,
           "context": _context(enc, site), "facts": record_facts(enc.inputs), "to_confirm": to_confirm(enc.inputs),
           "scored": pred is not None, "advisory": "Ranks patients for review. Not a chance of readmission.",
           "flag_note": FLAG_NOTE, "score_tooltip": SCORE_TOOLTIP, "silent_text": SILENT_TEXT,
           "reasons_note": "Factors behind this score. They show association, not cause.",
           "can_review": has(user.role, P.review_record) and vis}
    if vis:
        exps = db.scalars(select(Explanation).where(Explanation.prediction_id == pred.id)
                          .order_by(Explanation.rank)).all()
        out.update({
            "band": pred.band, "band_text": BAND_TEXT[pred.band], "score": round(pred.prob_lt30 * 100),
            "model_version": request.app.state.bundle.display_version if pred.model_version == request.app.state.bundle.model_version else pred.model_version, "settings_version": pred.settings_version,
            "scored_hour": pred.scored_hour, "latency_ms": pred.latency_ms,
            "reasons": [{"text": reason_text(e.field, e.value, e.shap_lt30), "direction":
                         "up" if e.shap_lt30 > 0 else "down"} for e in exps[:3]],
            "shap": [{"field": e.field, "label": FIELD_LABELS.get(e.field, e.field),
                      "value": display_value(e.field, e.value), "shap": e.shap_lt30} for e in exps],
        })
        out["suggested_priority"] = SUGGESTED_PRIORITY[pred.band]
        review = db.scalars(select(Review).where(Review.prediction_id == pred.id)).first()
        if review:
            out["review"] = _review_payload(db, review)
        log_action(db, user, "score.view", f"patient {enc.fake_mrn}", {"encounter": enc.id, "band": pred.band})
    else:
        log_action(db, user, "patient.view", f"patient {enc.fake_mrn}", {"encounter": enc.id, "mode": unit.mode})
    opts = settings_svc.get_active(db).data["clinical"]
    out["options"] = {"follow_up_types": opts["follow_up_types"], "disagree_reasons": opts["disagree_reasons"],
                      "priorities": PRIORITIES, "assignees": _assignees(db, enc.site_id)}
    return out


def _assignees(db: Session, site_id: int) -> list[str]:
    """People a follow-up call can be assigned to: the site's nurses, then the coordinator pool."""
    staff = db.scalars(select(User).where(User.site_id == site_id, User.active.is_(True),
                                          User.role == "nurse")
                       .order_by(User.role, User.display_name)).all()
    return [u.display_name for u in staff] + ["Care coordinator team"]


class ReviewBody(BaseModel):
    decision: str
    follow_up_type: str | None = None
    disagree_reason: str | None = None
    note: str | None = Field(default=None, max_length=1000)
    priority: str | None = None
    assigned_to: str | None = Field(default=None, max_length=120)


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
    # A clinician who disagrees may still arrange follow-up, for example when the score looks too low
    plan = body.decision == "follow_up" or (body.decision == "disagree" and bool(body.follow_up_type))
    if body.decision == "disagree":
        if body.disagree_reason not in opts["disagree_reasons"]:
            raise HTTPException(422, "A reason is required to disagree with the score.")
        if body.disagree_reason == "Other" and not note:
            raise HTTPException(422, "Describe the reason when you choose Other.")
    elif body.decision not in ("follow_up", "no_follow_up"):
        raise HTTPException(422, "Unknown decision.")
    if plan and body.follow_up_type not in opts["follow_up_types"]:
        raise HTTPException(422, "Choose a follow-up type.")
    if body.priority is not None and body.priority not in PRIORITIES:
        raise HTTPException(422, "Priority must be High, Medium or Standard.")
    priority = body.priority or SUGGESTED_PRIORITY[pred.band]
    assigned = None
    if plan:
        assigned = (body.assigned_to or "").strip() or user.display_name
        if assigned not in _assignees(db, enc.site_id) and assigned != user.display_name:
            raise HTTPException(422, "Assign the call to someone on the care team.")
    hour, _ = now(db)
    review = Review(prediction_id=pred.id, user_id=user.id, role=user.role, decision=body.decision,
                    follow_up_type=body.follow_up_type if plan else None,
                    disagree_reason=body.disagree_reason if body.decision == "disagree" else None,
                    note=note, simulated=False, created_hour=hour, priority=priority, assigned_to=assigned)
    db.add(review)
    db.flush()
    log_action(db, user, "review.record", f"patient {enc.fake_mrn}",
               {"decision": body.decision, "follow_up_type": review.follow_up_type,
                "disagree_reason": review.disagree_reason, "band": pred.band, "encounter": enc.id,
                "priority": priority, "suggested_priority": SUGGESTED_PRIORITY[pred.band],
                "assigned_to": assigned}, commit=False)
    db.commit()
    return {"id": review.id, "decision": review.decision}


@router.post("/reviews/{review_id}/follow-up-done")
def follow_up_done(review_id: int, db: Session = Depends(get_db), user: User = Depends(require(P.review_record))):
    review = db.get(Review, review_id)
    if review is None or not review.on_plan:
        raise HTTPException(404, "No follow-up to complete")
    pred = db.get(Prediction, review.prediction_id)
    enc, _unit = _load_encounter(db, user, pred.encounter_id)
    if review.removed_hour is not None:
        raise HTTPException(409, "This call was removed from the plan.")
    hour = now(db)[0]
    if review.follow_up_done_hour is None or review.follow_up_done_hour > hour:
        review.follow_up_done_hour = hour
        log_action(db, user, "follow_up.complete", f"patient {enc.fake_mrn}", {"review": review.id}, commit=False)
        db.commit()
    return {"ok": True}


ATTEMPT_OUTCOMES = {"no_answer": "No answer", "left_message": "Left a message", "wrong_number": "Number not working"}


class AttemptBody(BaseModel):
    outcome: str


@router.post("/reviews/{review_id}/attempt")
def call_attempt(review_id: int, body: AttemptBody, db: Session = Depends(get_db),
                 user: User = Depends(require(P.review_record))):
    """Log a call that did not reach the patient. The call stays open on the plan."""
    review, enc, _unit = _review_for_action(db, user, review_id)
    if not review.on_plan:
        raise HTTPException(404, "This review has no follow-up call.")
    hour = now(db)[0]
    if review.removed_hour is not None:
        raise HTTPException(409, "This call was removed from the plan.")
    if review.follow_up_done_hour is not None and review.follow_up_done_hour <= hour:
        raise HTTPException(409, "The call is already done.")
    if body.outcome not in ATTEMPT_OUTCOMES:
        raise HTTPException(422, "Choose what happened on the call.")
    review.attempts = (review.attempts or 0) + 1
    review.last_attempt_hour, review.last_attempt_outcome = hour, ATTEMPT_OUTCOMES[body.outcome]
    log_action(db, user, "follow_up.attempt", f"patient {enc.fake_mrn}",
               {"review": review.id, "outcome": body.outcome, "attempt": review.attempts}, commit=False)
    db.commit()
    return {"ok": True, "attempts": review.attempts}


def _review_for_action(db: Session, user: User, review_id: int) -> tuple[Review, Encounter, Unit]:
    review = db.get(Review, review_id)
    if review is None:
        raise HTTPException(404, "No such review")
    pred = db.get(Prediction, review.prediction_id)
    enc, unit = _load_encounter(db, user, pred.encounter_id)
    return review, enc, unit


class ReviewUpdate(BaseModel):
    priority: str | None = None
    note: str | None = Field(default=None, max_length=1000)
    follow_up_type: str | None = None
    assigned_to: str | None = Field(default=None, max_length=120)


@router.patch("/reviews/{review_id}")
def update_review(review_id: int, body: ReviewUpdate, db: Session = Depends(get_db),
                  user: User = Depends(require(P.review_record))):
    """Change the priority, note, follow-up type or assignee. The decision itself cannot be changed."""
    review, enc, _unit = _review_for_action(db, user, review_id)
    opts = settings_svc.get_active(db).data["clinical"]
    fields = ("priority", "note", "follow_up_type", "assigned_to")
    before = {k: getattr(review, k) for k in fields}
    if body.priority is not None:
        if body.priority not in PRIORITIES:
            raise HTTPException(422, "Priority must be High, Medium or Standard.")
        review.priority = body.priority
    if body.note is not None:
        if review.decision == "disagree" and review.disagree_reason == "Other" and not body.note.strip():
            raise HTTPException(422, "Describe the reason when you choose Other.")
        review.note = body.note.strip() or None
    if review.on_plan:
        if body.follow_up_type is not None:
            if body.follow_up_type not in opts["follow_up_types"]:
                raise HTTPException(422, "Choose a follow-up type.")
            review.follow_up_type = body.follow_up_type
        if body.assigned_to is not None:
            if body.assigned_to not in _assignees(db, enc.site_id):
                raise HTTPException(422, "Assign the call to someone on the care team.")
            review.assigned_to = body.assigned_to
    changed = {k: {"from": before[k], "to": getattr(review, k)} for k in fields if before[k] != getattr(review, k)}
    if changed:
        review.updated_hour = now(db)[0]
        log_action(db, user, "review.update", f"patient {enc.fake_mrn}", {"review": review.id, "changes": changed},
                   commit=False)
        db.commit()
    return {"ok": True, "changed": sorted(changed)}


class RemoveBody(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


@router.post("/reviews/{review_id}/remove-from-plan")
def remove_from_plan(review_id: int, body: RemoveBody, db: Session = Depends(get_db),
                     user: User = Depends(require(P.review_record))):
    review, enc, _unit = _review_for_action(db, user, review_id)
    if not review.on_plan:
        raise HTTPException(404, "This review has no follow-up call.")
    if review.follow_up_done_hour is not None and review.follow_up_done_hour <= now(db)[0]:
        raise HTTPException(409, "The call is already done.")
    if review.removed_hour is None:
        review.removed_hour, review.removed_reason = now(db)[0], body.reason.strip()
        log_action(db, user, "follow_up.remove", f"patient {enc.fake_mrn}",
                   {"review": review.id, "reason": review.removed_reason}, commit=False)
        db.commit()
    return {"ok": True}


@router.get("/follow-ups")
def follow_ups(site_id: int | None = None, db: Session = Depends(get_db),
               user: User = Depends(require(P.worklist_view))):
    """The follow-up plan for one unit: open calls, and calls done or removed in the last 7 days."""
    sid = resolve_site(db, user, site_id)
    site = db.get(Site, sid)
    unit = db.scalars(select(Unit).where(Unit.site_id == sid)).first()
    hour, run = now(db)
    q = (select(Review, Prediction, Encounter).join(Prediction, Review.prediction_id == Prediction.id)
         .join(Encounter, Prediction.encounter_id == Encounter.id)
         .where(Encounter.unit_id == unit.id, Encounter.run_number == run, Review.follow_up_type.is_not(None))
         .order_by(Review.created_hour.desc()))
    rank = {"High": 0, "Medium": 1, "Standard": 2}
    open_, closed, done_7d = [], [], 0
    for review, pred, enc in db.execute(q).all():
        # A simulated call is logged with the hour it will be made, so it stays open until then
        done = review.follow_up_done_hour is not None and review.follow_up_done_hour <= hour
        is_open = not done and review.removed_hour is None
        item = {"review": _review_payload(db, review),
                "patient": {"id": enc.id, "name": enc.fake_name, "mrn": enc.fake_mrn,
                            "discharge_hour": enc.discharge_hour, **_context(enc, site)},
                "band": pred.band, "score": round(pred.prob_lt30 * 100),
                "due_hour": review.created_hour + 48, "overdue": is_open and hour > review.created_hour + 48}
        if is_open:
            item["review"]["follow_up_done_hour"] = None
            open_.append(item)
        elif max(review.follow_up_done_hour or 0, review.removed_hour or 0) >= hour - 24 * 7:
            if not done:
                item["review"]["follow_up_done_hour"] = None
            elif review.removed_hour is None:
                done_7d += 1
            closed.append(item)
    open_.sort(key=lambda i: (rank.get(i["review"]["priority"] or "Standard", 3), i["review"]["hour"]))
    # Most recent first, so the list shows what changed lately
    closed.sort(key=lambda i: -max(i["review"]["follow_up_done_hour"] or 0, i["review"]["removed_hour"] or 0))
    planned_today = _planned_today(db, unit.id, run, hour // 24)
    return {"unit": _unit_payload(unit, site), "hour": hour, "open": open_, "closed": closed[:40],
            "closed_total": len(closed), "done_7d": done_7d,
            "planned_today": planned_today, "capacity": unit.follow_up_capacity,
            "slots_left": max(unit.follow_up_capacity - planned_today, 0),
            "can_edit": has(user.role, P.review_record), "assignees": _assignees(db, sid),
            "follow_up_types": settings_svc.get_active(db).data["clinical"]["follow_up_types"]}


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
                       "Concern recorded. The system administrator will triage it within 1 business day."}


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


@router.get("/care-team")
def care_team(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """Who works on the unit, open counts for the side menu, and the current shift."""
    sid = user.site_id or db.scalars(select(Site).where(Site.is_pilot.is_(True))).first().id
    site = db.get(Site, sid)
    unit = db.scalars(select(Unit).where(Unit.site_id == sid)).first()
    hour, run = now(db)
    staff = db.scalars(select(User).where(User.site_id == sid, User.active.is_(True),
                                          User.role == "nurse")
                       .order_by(User.role, User.display_name)).all()
    counts = {}
    if has(user.role, P.worklist_view):
        day = hour // 24
        # Reviews still to do today: shown scores with no review yet. Nothing to do while scores are hidden.
        counts["/worklist"] = 0
        if unit.mode == "live":
            reviewed = select(Review.prediction_id)
            counts["/worklist"] = len(db.scalars(
                select(Prediction.id).join(Encounter, Prediction.encounter_id == Encounter.id).where(
                    Encounter.unit_id == unit.id, Encounter.run_number == run, Prediction.shown.is_(True),
                    Encounter.discharge_hour >= day * 24, Encounter.discharge_hour <= hour,
                    Prediction.id.not_in(reviewed))).all())
        counts["/follow-ups"] = len(db.scalars(_plan_query(unit.id, run).where(
            or_(Review.follow_up_done_hour.is_(None), Review.follow_up_done_hour > hour),
            Review.removed_hour.is_(None))).all())
    if has(user.role, P.incidents_view):
        q = select(Incident.id).where(Incident.run_number == run, Incident.status != "resolved")
        if Role(user.role) in SITE_BOUND:
            q = q.where(Incident.site_id == sid)
        counts["/incidents"] = len(db.scalars(q).all())
    h = hour % 24
    return {"site": site.name, "unit": unit.name, "mode": unit.mode,
            "shift": "Day shift, 07:00 to 19:00" if 7 <= h < 19 else "Night shift, 19:00 to 07:00",
            "staff": [{"name": u.display_name, "initials": initials(u.display_name),
                       "role": ROLE_LABELS[Role(u.role)]} for u in staff],
            "counts": counts}
