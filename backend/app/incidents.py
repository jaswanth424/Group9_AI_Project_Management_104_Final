"""Incidents, severity rules and response clocks (brief Section 7 issue severity, module J)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .audit import log_action
from .models import Incident, SimState, Unit

# Response time in simulated hours. One business day is counted as 24 simulated hours.
RESPONSE_HOURS = {"Critical": 1, "High": 24, "Medium": 24 * 14, "Low": 24 * 30}
RESPONSE_TEXT = {
    "Critical": "Within 1 hour. Suspend the affected score display, notify the clinical lead (and the privacy "
                "officer for privacy issues), investigate.",
    "High": "Within 1 business day. Activate the fallback process, root-cause analysis.",
    "Medium": "Within 2 weeks. Corrective plan approved by the Model Risk Committee.",
    "Low": "Next scheduled release. Logged in the product backlog.",
}
SEVERITIES = ["Critical", "High", "Medium", "Low"]
SUGGESTED_SEVERITY = {"safety": "Critical", "privacy": "Critical", "data_error": "High",
                      "usability": "Low", "other": "Medium"}
# The system administrator owns every incident (owner ruling, 1 Dec 2026)
OWNER = {"Critical": "sys_admin", "High": "sys_admin", "Medium": "sys_admin", "Low": "sys_admin"}


def open_incident(db: Session, *, severity: str, source: str, kind: str, title: str, description: str = "",
                  site_id: int | None = None, unit_id: int | None = None, concern_id: int | None = None,
                  owner_role: str | None = None, user=None, commit: bool = True) -> Incident:
    state = db.get(SimState, 1)
    if unit_id is None and site_id is not None:
        unit = db.scalars(select(Unit).where(Unit.site_id == site_id)).first()
        unit_id = unit.id if unit else None
    inc = Incident(run_number=state.run_number, site_id=site_id, unit_id=unit_id, severity=severity, source=source,
                   kind=kind, title=title, description=description, owner_role=owner_role or OWNER[severity],
                   opened_hour=state.hour, due_hour=state.hour + RESPONSE_HOURS[severity],
                   pause_required=severity == "Critical", concern_id=concern_id, notes=[])
    db.add(inc)
    db.flush()
    if severity == "Critical" and state.playing:
        # Stop the clock so the one-hour response can be timed fairly in a demo
        state.playing = False
        log_action(db, None, "sim.pause", "critical incident",
                   {"reason": "Clock stopped automatically when a Critical incident opened", "incident": inc.id},
                   commit=False)
    log_action(db, user, "incident.open", f"incident {inc.id}",
               {"severity": severity, "kind": kind, "title": title, "site_id": site_id}, commit=False)
    if commit:
        db.commit()
    return inc


def has_open(db: Session, run: int, site_id: int | None, kind: str) -> bool:
    return db.scalars(select(Incident).where(Incident.run_number == run, Incident.site_id == site_id,
                                             Incident.kind == kind, Incident.status != "resolved")).first() is not None


def incident_dict(inc: Incident, now: int, site_names: dict[int, str]) -> dict:
    responded = inc.responded_hour
    clock_end = responded if responded is not None else now
    pause_ok = None
    if inc.pause_required:
        pause_ok = inc.paused_hour is not None and inc.paused_hour - inc.opened_hour <= RESPONSE_HOURS["Critical"]
    return {
        "id": inc.id, "severity": inc.severity, "source": inc.source, "kind": inc.kind, "title": inc.title,
        "description": inc.description, "owner_role": inc.owner_role, "site_id": inc.site_id,
        "site": site_names.get(inc.site_id, "All sites") if inc.site_id else "All sites", "unit_id": inc.unit_id,
        "opened_hour": inc.opened_hour, "due_hour": inc.due_hour, "responded_hour": responded,
        "resolved_hour": inc.resolved_hour, "status": inc.status, "notes": inc.notes or [],
        "pause_required": inc.pause_required, "paused_hour": inc.paused_hour, "pause_within_hour": pause_ok,
        "hours_open": clock_end - inc.opened_hour, "overdue": responded is None and now > inc.due_hour,
        "met_response_time": None if responded is None else responded <= inc.due_hour,
        "response_rule": RESPONSE_TEXT[inc.severity], "concern_id": inc.concern_id,
    }
