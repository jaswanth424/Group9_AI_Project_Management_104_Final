"""Oversight and governance: monitoring (G), fairness (H), what-if (I), incidents (J), registry (L), rollout (M),
project analytics (N), target change records and settings history."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import governance, monitoring as mon
from .audit import log_action
from .auth.deps import get_db, require, require_any
from .auth.permissions import SITE_BOUND, Permission, Role, has
from .common import ctx, now, site_names, site_or_all
from .incidents import SEVERITIES, incident_dict, open_incident
from .models import (AuditLog, ChangeRecord, ChecklistItem, Concern, Encounter, Incident, Prediction, SettingsVersion,
                     Site, SiteReadiness, SiteStaff, Unit, User)

P = Permission
router = APIRouter(prefix="/api", tags=["oversight"])
LAB_EXTRACT = Path(__file__).with_name("lab_extract.json")
NOTEBOOK_TRADEOFF = [  # brief Section 5.4, out-of-fold results from the notebook
    {"weight": 1.00, "recall_lt30": 0.374, "precision_lt30": 0.207, "pct_flagged": 20.4},
    {"weight": 1.15, "recall_lt30": 0.471, "precision_lt30": 0.190, "pct_flagged": 28.1},
    {"weight": 1.30, "recall_lt30": 0.563, "precision_lt30": 0.178, "pct_flagged": 35.8},
    {"weight": 1.50, "recall_lt30": 0.665, "precision_lt30": 0.164, "pct_flagged": 45.9},
    {"weight": 1.70, "recall_lt30": 0.736, "precision_lt30": 0.153, "pct_flagged": 54.5},
    {"weight": 1.95, "recall_lt30": 0.805, "precision_lt30": 0.144, "pct_flagged": 63.3},
    {"weight": 2.00, "recall_lt30": 0.817, "precision_lt30": 0.143, "pct_flagged": 64.7},
]


# ---- monitoring and fairness --------------------------------------------------------------------
@router.get("/monitoring")
def monitoring(request: Request, site_id: int | None = None, window: str = Query("rolling", pattern="^(rolling|cumulative)$"),
               db: Session = Depends(get_db),
               user: User = Depends(require_any(P.monitoring_full, P.monitoring_summary))):
    sid = site_or_all(db, user, site_id)
    out = mon.monitoring(db, ctx(db, request), sid, window, summary_only=not has(user.role, P.monitoring_full))
    out["site"] = mon.site_name(db, sid)
    return out


@router.get("/fairness")
def fairness(request: Request, site_id: int | None = None, window: str = Query("cumulative", pattern="^(rolling|cumulative)$"),
             db: Session = Depends(get_db),
             user: User = Depends(require_any(P.monitoring_full, P.monitoring_summary))):
    sid = site_or_all(db, user, site_id)
    out = mon.fairness(db, ctx(db, request), sid, window)
    out["site"] = mon.site_name(db, sid)
    out["summary_only"] = not has(user.role, P.monitoring_full)
    return out


# ---- what-if explorer and validation gate --------------------------------------------------------
def _within(t: dict, m: dict) -> bool | None:
    if t["set"] != "revised":
        return None
    return (m["recall_lt30"] >= t["recall_min"] and m["pct_flagged"] <= t["pct_flagged_max"]
            and m["auc_lt30"] >= t["auc_min"] and m["lift"] >= t["lift_min"])


def whatif_point(db: Session, request: Request, weight: float) -> dict:
    c = ctx(db, request)
    m = c.ref.at_weight(weight)
    held_out = {k: m[k] for k in ("recall_lt30", "precision_lt30", "pct_flagged", "lift", "auc_lt30")}
    # Live recomputation on pilot outcomes that have arrived, using the stored probabilities
    df = mon.encounter_frame(db, c.run)
    live = None
    if not df.empty:
        arr = df[df["label"].notna() & df["scored"]]
        if len(arr) >= 50:
            import numpy as np
            proba = arr[["prob_no", "prob_lt30", "prob_gt30"]].to_numpy()
            pred = (proba * np.array([1.0, weight, 1.0])).argmax(axis=1)
            y = arr["label"].astype(int).to_numpy() == 1
            tp = int((y & (pred == 1)).sum())
            live = {"n": len(arr), "recall_lt30": tp / y.sum() if y.sum() else None,
                    "precision_lt30": tp / (pred == 1).sum() if (pred == 1).sum() else None,
                    "pct_flagged": float((pred == 1).mean() * 100)}
    return {"weight": weight, "held_out": held_out, "live": live, "targets": c.targets,
            "within_approved_targets": _within(c.targets, m), "current_weight": c.weight}


@router.get("/whatif")
def whatif(request: Request, weight: float = Query(1.15, ge=1.0, le=2.0), db: Session = Depends(get_db),
           _user: User = Depends(require_any(P.whatif_view, P.threshold_change))):
    c = ctx(db, request)
    curve = [{"weight": w, **{k: c.ref.at_weight(w)[k] for k in ("recall_lt30", "precision_lt30", "pct_flagged")}}
             for w in [round(1 + 0.05 * i, 2) for i in range(21)]]
    return {**whatif_point(db, request, weight), "curve": curve, "notebook_table": NOTEBOOK_TRADEOFF,
            "label": "Exploration only. Does not change the live model.", "is_standin": c.ref.is_standin}


@router.get("/gate")
def gate(request: Request, weight: float | None = None, db: Session = Depends(get_db),
         _user: User = Depends(require_any(P.registry_view, P.cr_view, P.rollout_view))):
    c = ctx(db, request)
    return governance.gate(db, c.ref, c.settings, weight if weight is not None else c.weight)


@router.get("/registry")
def registry(request: Request, db: Session = Depends(get_db), _user: User = Depends(require(P.registry_view))):
    c = ctx(db, request)
    bundle = request.app.state.bundle
    params = {k: v for k, v in bundle.model.get_params().items()
              if k in ("n_estimators", "learning_rate", "num_leaves", "min_child_samples", "subsample",
                       "colsample_bytree", "class_weight", "random_state")}
    first_scored = dict(db.execute(select(Encounter.site_id, func.min(Prediction.scored_hour))
                                   .join(Prediction, Prediction.encounter_id == Encounter.id)
                                   .where(Encounter.run_number == c.run).group_by(Encounter.site_id)).all())
    went_live = {}
    for a in db.scalars(select(AuditLog).where(AuditLog.action == "unit.mode", AuditLog.run_number == c.run)
                        .order_by(AuditLog.id)):
        if a.detail.get("to") == "live":
            went_live.setdefault(a.target, a.sim_hour)
    units = {u.site_id: u for u in db.scalars(select(Unit))}
    usage = [{"site": s.name, "model_version": bundle.model_version, "first_scored_hour": first_scored.get(s.id),
              "live_since_hour": went_live.get(f"unit {units[s.id].id}"), "mode": units[s.id].mode}
             for s in db.scalars(select(Site).order_by(Site.id))]
    nb = c.settings["notebook_test_results"]
    return {
        "model_version": bundle.model_version, "is_standin": bundle.is_standin,
        "algorithm": "LightGBM LGBMClassifier, three classes (NO, <30, >30)",
        "params": params, "n_features": len(bundle.feature_columns), "n_raw_fields": len(bundle.raw_columns),
        "decision_weights": c.settings["decision_weights"], "bundle_weights": list(bundle.decision_weights),
        "training_summary": {"train": 80039, "test": 20075, "test_classes": {"NO": 10589, "<30": 2305, ">30": 7181},
                             "split": "GroupShuffleSplit by patient, test size 0.2, seed 42",
                             "source": "Brief Section 5.3 (the team's notebook)"},
        "notebook_results": nb, "reference_run": c.ref.at_weight(float(bundle.decision_weights[1])),
        "gate": governance.gate(db, c.ref, c.settings, c.weight), "site_usage": usage,
    }


# ---- target change records ----------------------------------------------------------------------
def _user_name(db: Session, uid: int | None) -> str | None:
    u = db.get(User, uid) if uid else None
    return u.display_name if u else None


def _cr_dict(db: Session, cr: ChangeRecord, user: User) -> dict:
    return {
        "id": cr.id, "code": cr.code, "title": cr.title, "summary": cr.summary, "measures": cr.measures,
        "reasons": cr.reasons, "safeguards": cr.safeguards, "evidence": cr.evidence, "review_date": cr.review_date,
        "status": cr.status, "raised_by": _user_name(db, cr.raised_by), "reviewed_by": _user_name(db, cr.reviewed_by),
        "approved_by": _user_name(db, cr.approved_by), "raised_hour": cr.raised_hour,
        "reviewed_hour": cr.reviewed_hour, "approved_hour": cr.approved_hour, "comments": cr.comments or [],
        "can": {
            "raise": has(user.role, P.cr_raise) and cr.status in ("draft", "rejected"),
            "review": has(user.role, P.cr_review) and cr.status == "raised" and cr.raised_by != user.id,
            "approve": has(user.role, P.cr_approve) and cr.status == "reviewed"
                       and user.id not in (cr.raised_by, cr.reviewed_by),
            "reject": (has(user.role, P.cr_review) and cr.status == "raised" and cr.raised_by != user.id)
                      or (has(user.role, P.cr_approve) and cr.status == "reviewed"
                          and user.id not in (cr.raised_by, cr.reviewed_by)),
        },
    }


@router.get("/change-records")
def change_records(db: Session = Depends(get_db), user: User = Depends(require(P.cr_view))):
    return [_cr_dict(db, cr, user) for cr in db.scalars(select(ChangeRecord).order_by(ChangeRecord.id))]


class CrAction(BaseModel):
    comment: str | None = Field(default=None, max_length=2000)


def _cr_action(db: Session, cr_id: int, user: User, action: str, comment: str | None) -> dict:
    cr = db.get(ChangeRecord, cr_id)
    if cr is None:
        raise HTTPException(404, "No such change record")
    hour, _ = now(db)
    if action == "raise":
        if not has(user.role, P.cr_raise) or cr.status not in ("draft", "rejected"):
            raise HTTPException(403 if not has(user.role, P.cr_raise) else 409, "This record cannot be raised now.")
        cr.status, cr.raised_by, cr.raised_hour = "raised", user.id, hour
        cr.reviewed_by = cr.approved_by = cr.reviewed_hour = cr.approved_hour = None
    elif action == "review":
        if not has(user.role, P.cr_review):
            raise HTTPException(403, "Your role cannot review change records.")
        if cr.status != "raised":
            raise HTTPException(409, "Only a raised record can be reviewed.")
        if cr.raised_by == user.id:
            raise HTTPException(409, "Nobody can review a record they raised.")
        cr.status, cr.reviewed_by, cr.reviewed_hour = "reviewed", user.id, hour
    elif action == "approve":
        if not has(user.role, P.cr_approve):
            raise HTTPException(403, "Your role cannot approve change records.")
        if cr.status != "reviewed":
            raise HTTPException(409, "The record must be reviewed before approval.")
        if user.id in (cr.raised_by, cr.reviewed_by):
            raise HTTPException(409, "Nobody can approve a record they raised or reviewed.")
        cr.status, cr.approved_by, cr.approved_hour = "approved", user.id, hour
    elif action == "reject":
        allowed = (cr.status == "raised" and has(user.role, P.cr_review)) or (
            cr.status == "reviewed" and has(user.role, P.cr_approve))
        if not allowed or user.id in (cr.raised_by,):
            raise HTTPException(403, "You cannot reject this record now.")
        if not (comment or "").strip():
            raise HTTPException(422, "Give a reason for rejecting.")
        cr.status = "rejected"
    if comment and comment.strip():
        cr.comments = (cr.comments or []) + [{"hour": hour, "by": user.display_name, "role": user.role,
                                              "action": action, "text": comment.strip()}]
    log_action(db, user, f"cr.{action}", cr.code, {"status": cr.status, "comment": comment}, commit=False)
    db.commit()
    return _cr_dict(db, cr, user)


@router.post("/change-records/{cr_id}/{action}")
def cr_action(cr_id: int, action: str, body: CrAction, db: Session = Depends(get_db),
              user: User = Depends(require(P.cr_view))):
    if action not in ("raise", "review", "approve", "reject"):
        raise HTTPException(404, "Unknown action")
    return _cr_action(db, cr_id, user, action, body.comment)


# ---- incidents ----------------------------------------------------------------------------------
@router.get("/incidents")
def incidents(db: Session = Depends(get_db), user: User = Depends(require(P.incidents_view))):
    hour, run = now(db)
    q = select(Incident).where(Incident.run_number == run).order_by(Incident.id.desc())
    if Role(user.role) in SITE_BOUND:
        q = q.where(Incident.site_id == user.site_id)
    names = site_names(db)
    units = [{"id": u.id, "name": u.name, "site_id": u.site_id, "site": names[u.site_id], "mode": u.mode,
              "pause_reason": u.pause_reason, "paused_at_hour": u.paused_at_hour}
             for u in db.scalars(select(Unit).order_by(Unit.id))
             if Role(user.role) not in SITE_BOUND or u.site_id == user.site_id]
    return {"hour": hour, "incidents": [incident_dict(i, hour, names) for i in db.scalars(q)], "units": units,
            "can_manage": has(user.role, P.incidents_manage), "can_pause": has(user.role, P.scores_pause)}


class IncidentBody(BaseModel):
    severity: str
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=2000)
    site_id: int | None = None


@router.post("/incidents")
def create_incident(body: IncidentBody, db: Session = Depends(get_db),
                    user: User = Depends(require(P.incidents_manage))):
    if body.severity not in SEVERITIES:
        raise HTTPException(422, "Unknown severity")
    site_id = user.site_id if Role(user.role) in SITE_BOUND else body.site_id
    inc = open_incident(db, severity=body.severity, source="manual", kind="manual", title=body.title,
                        description=body.description, site_id=site_id, user=user)
    return {"id": inc.id}


class NoteBody(BaseModel):
    text: str = Field(min_length=2, max_length=2000)


def _incident_for(db: Session, user: User, incident_id: int) -> Incident:
    inc = db.get(Incident, incident_id)
    if inc is None or (Role(user.role) in SITE_BOUND and inc.site_id != user.site_id):
        raise HTTPException(404, "No such incident")
    return inc


@router.post("/incidents/{incident_id}/{action}")
def incident_action(incident_id: int, action: str, body: NoteBody, db: Session = Depends(get_db),
                    user: User = Depends(require(P.incidents_manage))):
    inc = _incident_for(db, user, incident_id)
    hour, _ = now(db)
    if action == "respond":
        if inc.responded_hour is None:
            inc.responded_hour = hour
        inc.status = "responding" if inc.status == "open" else inc.status
    elif action == "resolve":
        if inc.pause_required and inc.paused_hour is None:
            raise HTTPException(409, "A Critical incident needs the score display paused before it can be resolved.")
        inc.responded_hour = inc.responded_hour if inc.responded_hour is not None else hour
        inc.resolved_hour, inc.status = hour, "resolved"
    elif action != "note":
        raise HTTPException(404, "Unknown action")
    inc.notes = (inc.notes or []) + [{"hour": hour, "by": user.display_name, "action": action, "text": body.text}]
    log_action(db, user, f"incident.{action}", f"incident {inc.id}", {"text": body.text}, commit=False)
    db.commit()
    return {"ok": True}


# ---- global rollout -----------------------------------------------------------------------------
@router.get("/rollout")
def rollout(request: Request, db: Session = Depends(get_db), user: User = Depends(require(P.rollout_view))):
    c = ctx(db, request)
    cctx = {"settings": c.settings, "run": c.run, "gate": governance.gate(db, c.ref, c.settings, c.weight)}
    units = {u.site_id: u for u in db.scalars(select(Unit))}
    phases = json.loads(LAB_EXTRACT.read_text(encoding="utf-8")).get("lab10_phases", [])
    sites = []
    for s in db.scalars(select(Site).order_by(Site.id)):
        readiness = db.scalars(select(SiteReadiness).where(SiteReadiness.site_id == s.id)
                               .order_by(SiteReadiness.id)).all()
        items = governance.checklist(db, s.id, cctx)
        for i in items:
            role_ok = has(user.role, P.checklist_final) if i["key"] == "final" else (
                has(user.role, P.checklist_sign) and user.role == i["signer_role"])
            i["can_sign"] = role_ok and i["ready"] and not i["signed"]
        u = units[s.id]
        sites.append({
            "id": s.id, "name": s.name, "code": s.code, "country": s.country, "region": s.region,
            "phase": s.phase, "is_pilot": s.is_pilot, "unit": {"id": u.id, "name": u.name, "mode": u.mode,
                                                                "feed_active": u.feed_active},
            "readiness": [{"area": r.area, "rating": r.rating, "note": r.note} for r in readiness],
            "overall_rating": governance.overall_rating([r.rating for r in readiness]),
            "checklist": items, "checklist_complete": all(i["signed"] for i in items),
            "training": governance.training_status(db, s.id, c.settings["rules"]),
            "coverage": governance.site_coverage(db, s.id, c.run),
            "metrics": mon.headline(db, c, s.id),
        })
    return {"sites": sites, "phases": phases, "gate": cctx["gate"],
            "note": "Summary metrics only. Patient-level data stays at each site.",
            "ratings_note": "Readiness ratings for these fictional sites are simulated.",
            "can_manage_sites": has(user.role, P.sites_manage), "can_sim": has(user.role, P.sim_control)}


class SignBody(BaseModel):
    evidence: str = Field(min_length=3, max_length=2000)


@router.post("/rollout/checklist/{item_id}/sign")
def sign_item(item_id: int, body: SignBody, request: Request, db: Session = Depends(get_db),
              user: User = Depends(require_any(P.checklist_sign, P.checklist_final))):
    item = db.get(ChecklistItem, item_id)
    if item is None:
        raise HTTPException(404, "No such checklist item")
    info = governance.CHECK_INFO[item.key]
    if item.key == "final":
        if not has(user.role, P.checklist_final):
            raise HTTPException(403, "Only the Global Steering Committee (PM / sponsor) gives final approval.")
    elif user.role != info["signer_role"]:
        raise HTTPException(403, f"This check is signed by the {info['signer']}.")
    if item.signed_hour is not None:
        raise HTTPException(409, "Already signed.")
    c = ctx(db, request)
    ok, detail = governance.precondition(db, item.key, item.site_id, {
        "settings": c.settings, "run": c.run, "gate": governance.gate(db, c.ref, c.settings, c.weight)})
    if not ok:
        raise HTTPException(409, f"Cannot sign yet. {detail}")
    hour, _ = now(db)
    item.signed_by_user, item.signed_by_name, item.signed_hour = user.id, user.display_name, hour
    item.evidence = body.evidence.strip()
    log_action(db, user, "checklist.sign", f"site {item.site_id}",
               {"check": info["check"], "evidence": item.evidence}, commit=False)
    db.commit()
    return {"ok": True}


class ReadinessBody(BaseModel):
    area: str
    rating: str
    note: str = Field(default="", max_length=1000)
    reason: str = Field(min_length=3, max_length=500)


@router.post("/rollout/sites/{site_id}/readiness")
def set_readiness(site_id: int, body: ReadinessBody, db: Session = Depends(get_db),
                  user: User = Depends(require(P.sites_manage))):
    row = db.scalars(select(SiteReadiness).where(SiteReadiness.site_id == site_id,
                                                 SiteReadiness.area == body.area)).first()
    if row is None or body.rating not in governance.RATINGS:
        raise HTTPException(422, "Unknown area or rating")
    old = row.rating
    row.rating, row.note = body.rating, body.note.strip()
    log_action(db, user, "site.readiness", f"site {site_id}",
               {"area": body.area, "from": old, "to": body.rating, "reason": body.reason}, commit=False)
    db.commit()
    return {"ok": True}


class SiteBody(BaseModel):
    phase: int | None = Field(default=None, ge=0, le=4)
    feed_active: bool | None = None
    reason: str = Field(min_length=3, max_length=500)


@router.post("/rollout/sites/{site_id}")
def update_site(site_id: int, body: SiteBody, db: Session = Depends(get_db),
                user: User = Depends(require(P.sites_manage))):
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(404, "No such site")
    unit = db.scalars(select(Unit).where(Unit.site_id == site_id)).first()
    detail = {"reason": body.reason}
    if body.phase is not None:
        detail["phase"] = [site.phase, body.phase]
        site.phase = body.phase
    if body.feed_active is not None:
        detail["feed_active"] = [unit.feed_active, body.feed_active]
        unit.feed_active = body.feed_active
    log_action(db, user, "site.update", f"site {site_id}", detail, commit=False)
    db.commit()
    return {"ok": True}


class TrainedBody(BaseModel):
    trained: int = Field(ge=0)


@router.post("/rollout/sites/{site_id}/training")
def set_trained(site_id: int, body: TrainedBody, db: Session = Depends(get_db),
                user: User = Depends(require(P.sim_control))):
    staff = db.get(SiteStaff, site_id)
    site = db.get(Site, site_id)
    if staff is None or site is None:
        raise HTTPException(404, "No such site")
    if site.is_pilot:
        raise HTTPException(409, "At the pilot site, training comes from the app users' own quiz results.")
    staff.trained = min(body.trained, staff.pilot_users)
    log_action(db, user, "site.training", f"site {site_id}", {"trained": staff.trained, "simulated": True},
               commit=False)
    db.commit()
    return {"ok": True}


# ---- project analytics (module N, Lab 9) --------------------------------------------------------
@router.get("/analytics")
def analytics(request: Request, db: Session = Depends(get_db), _user: User = Depends(require(P.analytics_view))):
    data = json.loads(LAB_EXTRACT.read_text(encoding="utf-8"))
    c = ctx(db, request)
    pilot = db.scalars(select(Site).where(Site.is_pilot.is_(True))).first()
    m = mon.monitoring(db, c, pilot.id, "cumulative", summary_only=True)
    f = mon.fairness(db, c, pilot.id, "cumulative")
    by = {x["key"]: x for x in m["model"]}
    worst = [r for g in f["groups"] for r in g["rows"] if r["status"] in ("red", "amber")]
    hour, run = now(db)
    concerns = db.scalars(select(Concern).where(Concern.run_number == run)).all()
    late = [x for x in concerns if (x.triaged_hour or hour) > x.created_hour + 24]
    privacy = [i for i in db.scalars(select(Incident).where(Incident.run_number == run))
               if i.kind == "concern_privacy"]
    train = governance.training_status(db, pilot.id, c.settings["rules"])
    clin = m["clinical"]

    def fmt(v, kind="pct"):
        if v is None:
            return None
        return f"{v:.1%}" if kind == "pct" else f"{v:.3f}" if kind == "num" else f"{v:.1f}%"

    live = {
        "Recall and ROC-AUC": (f"Recall {fmt(by['recall']['value']) or 'n/a'}, AUC {fmt(by['auc']['value'], 'num') or 'n/a'}",
                               by["recall"]["status"] if by["recall"]["status"] != "na" else "na"),
        "Precision and alert volume": (f"Precision {fmt(by['precision']['value']) or 'n/a'}, "
                                       f"{fmt(clin['alert_volume_pct'], 'p') or 'n/a'} of shown discharges flagged",
                                       clin["alert_volume_status"]),
        "Gaps between patient groups": (f"{len(worst)} groups flagged" if f["n_outcomes"] else "No outcomes yet",
                                        "red" if any(r["status"] == "red" for r in worst) else
                                        "amber" if worst else ("green" if f["n_outcomes"] else "na")),
        "Data quality": (f"Average missing {fmt(m['data_quality']['average_missing_pct'], 'p') or 'n/a'}",
                         m["data_quality"]["status"]),
        "Response time": (f"p95 {m['system']['latency_p95_ms'] / 1000:.2f} s" if m["system"]["latency_p95_ms"]
                          is not None else "No scores yet", m["system"]["latency_status"]),
        "Access control and audit logs": (f"{db.scalar(select(func.count(AuditLog.id)))} actions logged", "green"),
        "User testing and training": (f"{train['trained']} of {train['total']} pilot users trained",
                                      "green" if train["pct"] >= 100 else "amber"),
        "Silent pilot coverage": (f"{fmt(m['coverage']['pct'], 'p') or 'n/a'} of discharges scored",
                                  m["coverage"]["status"]),
        "Privacy and security incidents": (f"{len(privacy)} privacy incidents", "red" if privacy else "green"),
        "Open concerns": (f"{sum(1 for x in concerns if x.status != 'answered')} open, {len(late)} triaged late",
                          "amber" if late else "green"),
        "Agreement with scores": (f"Agreement {fmt(clin['agreement_rate'], 'p') or 'n/a'}", clin["agreement_status"]),
    }
    for area in data["lab9_analytics_areas"]:
        for meas in area.get("measures", []):
            value, status = live.get(meas["measure"], (None, None))
            meas["live_value"], meas["live_status"] = value, status
    return {"checkpoints": data["lab9_checkpoints"], "areas": data["lab9_analytics_areas"],
            "traffic_light_rule": data.get("lab9_traffic_light_rule"), "milestones": data.get("lab9_figure2_milestones"),
            "source": "Lab 9 (project analytics). Live values come from the simulation where the app measures them.",
            "planning_note": "Lab 9 Figure 2 values are planning estimates or proposed targets, not achieved results."}


# ---- settings history ---------------------------------------------------------------------------
@router.get("/settings/history")
def settings_history(db: Session = Depends(get_db), _user: User = Depends(require(P.settings_history_view))):
    rows = db.scalars(select(SettingsVersion).order_by(SettingsVersion.id.desc())).all()
    return [{"version": v.id, "changes": v.changes, "reason": v.reason, "approval_ref": v.approval_ref,
             "by": _user_name(db, v.user_id) or "System", "hour": v.created_hour,
             "time": v.created_at.isoformat(), "weight": v.data["decision_weights"][1]} for v in rows]
