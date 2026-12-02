"""The system administrator's Overview: one summary of what needs attention today."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import monitoring as mon
from .audit_text import Lookup, describe, role_text, who
from .auth.deps import get_db, require
from .auth.permissions import Permission
from .common import ctx, site_names
from .models import AuditLog, Concern, Encounter, Incident, Prediction, Review, Unit, User

router = APIRouter(prefix="/api", tags=["overview"])

KEY_MEASURES = ("recall", "auc", "lift", "auc_drop")
# Routine entries that would crowd out the changes an administrator wants to see
QUIET = ("auth.", "worklist.view", "patient.view", "score.view", "report.", "audit.export", "review.record",
         "follow_up.attempt")
SEVERITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


def _statuses(value, counts: dict) -> None:
    """Count traffic lights anywhere in the monitoring payload."""
    if isinstance(value, dict):
        if "label" in value and value.get("status") in ("red", "amber", "green"):
            counts[value["status"]] += 1
        for v in value.values():
            _statuses(v, counts)
    elif isinstance(value, list):
        for v in value:
            _statuses(v, counts)


@router.get("/overview")
def overview(request: Request, db: Session = Depends(get_db),
             _user: User = Depends(require(Permission.monitoring_full))):
    c = ctx(db, request)
    hour, run, today = c.now, c.run, c.now // 24
    sites = site_names(db)

    incidents = db.scalars(select(Incident).where(Incident.run_number == run, Incident.status != "resolved")).all()
    incidents = sorted(incidents, key=lambda i: (SEVERITY_ORDER.get(i.severity, 9), -i.opened_hour))
    concerns_waiting = db.scalar(select(func.count()).select_from(Concern)
                                 .where(Concern.run_number == run, Concern.status == "open")) or 0
    overdue = db.scalar(select(func.count()).select_from(Review)
                        .join(Prediction, Review.prediction_id == Prediction.id)
                        .join(Encounter, Prediction.encounter_id == Encounter.id)
                        .where(Encounter.run_number == run, Review.follow_up_type.is_not(None),
                               Review.removed_hour.is_(None), Review.created_hour + 48 < hour,
                               (Review.follow_up_done_hour.is_(None)) | (Review.follow_up_done_hour > hour))) or 0

    units = [{"site": sites.get(u.site_id, ""), "unit": u.name, "mode": u.mode, "feed_active": u.feed_active,
              "pause_reason": u.pause_reason} for u in db.scalars(select(Unit).order_by(Unit.site_id, Unit.id))]

    m = mon.monitoring(db, c, None, "rolling", summary_only=False)
    counts = {"red": 0, "amber": 0, "green": 0}
    _statuses({k: v for k, v in m.items() if k != "targets"}, counts)
    measures = [{k: r[k] for k in ("key", "label", "value", "format", "status", "approved_target", "original_target")}
                for r in m["model"] if r["key"] in KEY_MEASURES]

    discharges = db.scalar(select(func.count()).select_from(Encounter)
                           .where(Encounter.run_number == run, Encounter.discharge_hour >= today * 24,
                                  Encounter.discharge_hour <= hour)) or 0
    rv = mon.review_frame(db, run)
    rv = rv[rv["created_hour"] // 24 == today] if not rv.empty else rv
    logs = db.scalars(select(AuditLog.action).where(AuditLog.run_number == run, AuditLog.sim_hour >= today * 24)).all()

    recent_rows = db.scalars(select(AuditLog).where(AuditLog.run_number == run,
                                                    ~or_(*[AuditLog.action.startswith(p) for p in QUIET]))
                             .order_by(AuditLog.id.desc()).limit(8)).all()
    look = Lookup(db, recent_rows)

    return {
        "as_of_hour": hour,
        "attention": {"incidents_open": len(incidents),
                      "critical_open": sum(i.severity == "Critical" for i in incidents),
                      "concerns_waiting": concerns_waiting, "overdue_calls": overdue},
        "incidents": [{"id": i.id, "severity": i.severity, "title": i.title, "site": sites.get(i.site_id, "All sites"),
                       "opened_hour": i.opened_hour, "pause_required": i.pause_required,
                       "paused": i.paused_hour is not None} for i in incidents[:4]],
        "units": units,
        "model": {"enough": m.get("enough", False), "n_outcomes": m.get("n_outcomes", 0), "measures": measures,
                  "counts": counts, "is_standin": c.ref.is_standin},
        "today": {"discharges": discharges, "reviews": len(rv),
                  "disagree": int((rv["decision"] == "disagree").sum()) if not rv.empty else 0,
                  "sign_ins": sum(a == "auth.login" for a in logs),
                  "score_views": sum(a == "score.view" for a in logs)},
        "recent": [{"hour": a.sim_hour, "who": who(a, look), "role_label": role_text(a.role),
                    "text": describe(a, look)} for a in recent_rows],
    }
