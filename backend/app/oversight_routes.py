"""Oversight for the system administrator: monitoring (G), fairness (H), what-if numbers for the decision
weight (I), incidents (J) and settings history."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import monitoring as mon, settings_svc
from .audit import log_action
from .auth.deps import get_db, require, require_any
from .auth.permissions import SITE_BOUND, Permission, Role, has
from .common import ctx, now, site_names, site_or_all
from .incidents import SEVERITIES, incident_dict, open_incident
from .models import AuditLog, Incident, SettingsVersion, Unit, User
from .settings_text import change_lines

P = Permission
router = APIRouter(prefix="/api", tags=["oversight"])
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
               user: User = Depends(require(P.monitoring_full))):
    sid = site_or_all(db, user, site_id)
    out = mon.monitoring(db, ctx(db, request), sid, window, summary_only=False)
    out["site"] = mon.site_name(db, sid)
    return out


@router.get("/fairness")
def fairness(request: Request, site_id: int | None = None, window: str = Query("cumulative", pattern="^(rolling|cumulative)$"),
             db: Session = Depends(get_db),
             user: User = Depends(require(P.monitoring_full))):
    sid = site_or_all(db, user, site_id)
    out = mon.fairness(db, ctx(db, request), sid, window)
    out["site"] = mon.site_name(db, sid)
    out["summary_only"] = False
    return out


# ---- what-if numbers for the admin console's decision weight -----------------------------------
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
           _user: User = Depends(require(P.threshold_change))):
    c = ctx(db, request)
    curve = [{"weight": w, **{k: c.ref.at_weight(w)[k] for k in ("recall_lt30", "precision_lt30", "pct_flagged")}}
             for w in [round(1 + 0.05 * i, 2) for i in range(21)]]
    return {**whatif_point(db, request, weight), "curve": curve, "notebook_table": NOTEBOOK_TRADEOFF,
            "label": "Exploration only. Does not change the live model.", "is_standin": c.ref.is_standin}


def _user_name(db: Session, uid: int | None) -> str | None:
    u = db.get(User, uid) if uid else None
    return u.display_name if u else None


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



def _aware(t: datetime) -> datetime:
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


# ---- settings history ---------------------------------------------------------------------------
@router.get("/settings/history")
def settings_history(run: str | None = None, db: Session = Depends(get_db),
                     _user: User = Depends(require(P.settings_history_view))):
    rows = db.scalars(select(SettingsVersion).order_by(SettingsVersion.id.desc())).all()
    if run != "all":
        # Versions made since the current run started, plus the one in force
        started = db.scalars(select(AuditLog.real_time).where(AuditLog.action == "sim.reset")
                             .order_by(AuditLog.id.desc())).first()
        active = settings_svc.get_active(db).id
        if started is not None:
            rows = [v for v in rows if v.id == active or _aware(v.created_at) >= _aware(started)]
    every = {v.id: v.data for v in db.scalars(select(SettingsVersion))}
    return [{"version": v.id, "changes": v.changes, "lines": change_lines(v.changes, every.get(v.id - 1)),
             "reason": v.reason, "approval_ref": v.approval_ref,
             "by": _user_name(db, v.user_id) or "System", "hour": v.created_hour,
             "time": v.created_at.isoformat(), "weight": v.data["decision_weights"][1]} for v in rows]
