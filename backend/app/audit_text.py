"""Plain sentences for the audit log, so an entry reads as what happened rather than as a code."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth.permissions import role_label
from .models import AuditLog, Encounter, Site, Unit, User

# Filter groups on the Audit log screen: key, label, action prefixes
GROUPS = [
    ("signin", "Sign-in and sign-out", ("auth.",)),
    ("records", "Patient records viewed", ("worklist.view", "patient.view", "score.view")),
    ("reviews", "Reviews and follow-up calls", ("review.", "follow_up.", "discharge.")),
    ("concerns", "Concerns and incidents", ("concern.", "incident.")),
    ("units", "Units and score display", ("unit.", "site.", "feed.")),
    ("settings", "Model and settings changes", ("threshold.", "settings.", "rules.", "clinical_options.",
                                                "data.settings")),
    ("reports", "Reports and exports", ("report.", "audit.")),
    ("users", "User accounts", ("user.",)),
    ("data", "Data tab", ("sim.", "fault.", "scenario.", "load_test.")),
]
GROUP_PREFIXES = {key: prefixes for key, _label, prefixes in GROUPS}

DECISIONS = {"follow_up": "arrange follow-up", "no_follow_up": "no extra follow-up", "disagree": "disagree with score"}
MODES = {"live": "on", "silent": "hidden", "paused": "paused"}
FAULTS = {"feed_outage": "a feed outage", "missing_rise": "a rise in missing values",
          "population_shift": "a population shift", "slow_scoring": "slow scoring"}


def _num(target: str) -> int | None:
    tail = (target or "").rsplit(" ", 1)[-1]
    return int(tail) if tail.isdigit() else None


class Lookup:
    """Names for users, units, sites and patients, read once per request."""

    def __init__(self, db: Session, entries: list[AuditLog]):
        self.users = {u.username: u.display_name for u in db.scalars(select(User))}
        self.sites = {s.id: s.name for s in db.scalars(select(Site))}
        self.units = {u.id: (u.name, u.site_id) for u in db.scalars(select(Unit))}
        mrns = {e.target.split(" ", 1)[1] for e in entries if (e.target or "").startswith("patient ")}
        self.patients = {}
        if mrns:
            for mrn, name in db.execute(select(Encounter.fake_mrn, Encounter.fake_name)
                                        .where(Encounter.fake_mrn.in_(mrns))):
                self.patients[mrn] = name

    def person(self, username: str) -> str:
        if username == "system":
            return "System"
        return self.users.get(username, username)

    def unit(self, target: str) -> str:
        unit = self.units.get(_num(target))
        return f"{unit[0]}, {self.sites.get(unit[1], '')}".rstrip(", ") if unit else "the unit"

    def site(self, target_or_id) -> str:
        sid = target_or_id if isinstance(target_or_id, int) else _num(target_or_id)
        return self.sites.get(sid, "the site")

    def patient(self, target: str) -> str:
        mrn = (target or "").split(" ", 1)[-1]
        return self.patients.get(mrn, "a patient")


def _reason(d: dict) -> str:
    reason = (d.get("reason") or d.get("note") or "").strip()
    return f". Reason: {reason}" if reason else ""


def describe(e: AuditLog, look: Lookup) -> str:
    a, d, t = e.action, e.detail or {}, e.target or ""
    if a == "auth.login":
        return "Signed in"
    if a == "auth.logout":
        return "Signed out"
    if a == "worklist.view":
        return f"Opened the discharge overview for {look.unit(t)}"
    if a == "patient.view":
        return f"Opened the patient summary for {look.patient(t)}"
    if a == "score.view":
        band = d.get("band")
        return f"Saw the {band} risk band for {look.patient(t)}" if band else f"Saw the score for {look.patient(t)}"
    if a == "review.record":
        text = f"Reviewed {look.patient(t)}: {DECISIONS.get(d.get('decision'), 'review saved')}"
        if d.get("disagree_reason"):
            text += f" ({d['disagree_reason']})"
        if d.get("follow_up_type"):
            text += f", {d['follow_up_type']}"
        return text
    if a == "discharge.manual":
        return f"Entered a discharge by hand for {look.patient(t)}"
    if a == "review.update":
        return f"Updated the review for {look.patient(t)}"
    if a == "follow_up.attempt":
        outcome = {"no_answer": "no answer", "left_message": "left a message",
                   "wrong_number": "number not working"}.get(d.get("outcome"), "not reached")
        return f"Logged a call to {look.patient(t)}: {outcome}"
    if a == "follow_up.complete":
        return f"Reached {look.patient(t)} and closed the follow-up call"
    if a == "follow_up.remove":
        return f"Took {look.patient(t)} off the follow-up plan{_reason(d)}"
    if a == "concern.report":
        from .clinical_routes import CATEGORIES
        return f"Reported a concern: {CATEGORIES.get(d.get('category'), 'other')}"
    if a == "concern.triage":
        return f"Triaged concern {_num(t)} as {d.get('severity', 'set')}"
    if a == "concern.answer":
        return f"Answered concern {_num(t)}"
    if a == "incident.open":
        where = f" at {look.site(d['site_id'])}" if d.get("site_id") else ""
        return f"Opened a {d.get('severity', '')} incident{where}: {d.get('title', '')}".replace("  ", " ")
    if a == "unit.mode":
        return f"Turned scores {MODES.get(d.get('to'), d.get('to'))} on {look.unit(t)}{_reason(d)}"
    if a == "unit.pause":
        return f"Paused scores on {look.unit(t)}{_reason(d)}"
    if a == "unit.resume":
        return f"Resumed scores on {look.unit(t)}{_reason(d)}"
    if a == "unit.capacity":
        return f"Set follow-up capacity on {look.unit(t)} to {d.get('to')} calls a day{_reason(d)}"
    if a == "site.update":
        verb = "Started" if d.get("feed_active") else "Stopped"
        return f"{verb} the discharge feed at {look.site(t)}{_reason(d)}"
    if a == "feed.exhausted":
        return f"The discharge feed for {look.unit(t)} has no more patients to send"
    if a == "threshold.change":
        text = f"Changed the decision weight from {d.get('from')} to {d.get('to')}"
        if d.get("approval_ref"):
            text += f" under {d['approval_ref']}"
        return text + _reason(d)
    if a == "settings.rollback":
        return f"Went back to settings version {d.get('to_version')}{_reason(d)}"
    if a == "settings.reset_defaults":
        return f"Reset all settings to the project defaults{_reason(d)}"
    if a == "rules.change":
        return f"Changed the targets and rules{_reason(d)}"
    if a == "clinical_options.change":
        return f"Changed the follow-up types and disagreement reasons{_reason(d)}"
    if a == "data.settings":
        return f"Changed the covering nurse settings{_reason(d)}"
    if a in ("report.performance", "report.usage"):
        return f"Opened the {'performance' if a == 'report.performance' else 'usage'} report"
    if a == "report.export":
        return "Exported a report as CSV"
    if a == "audit.export":
        return f"Exported the audit log ({d.get('rows', 0)} entries)"
    if a == "user.create":
        return f"Added {look.person(t)} as {role_label(d.get('role', ''))}"
    if a == "user.reset_password":
        return f"Reset the password for {look.person(t)}"
    if a == "user.update":
        before, after = d.get("before", {}), d.get("after", {})
        parts = []
        if before.get("role") != after.get("role"):
            parts.append(f"role to {role_label(after.get('role', ''))}")
        if before.get("active") != after.get("active"):
            parts.append("account switched on" if after.get("active") else "account switched off")
        if before.get("site_id") != after.get("site_id"):
            parts.append(f"site to {look.site(after.get('site_id') or 0)}")
        return f"Updated {look.person(t)}" + (f": {', '.join(parts)}" if parts else "") + _reason(d)
    if a == "sim.play":
        return "Started the hospital clock"
    if a == "sim.pause":
        return "Stopped the hospital clock" + (" for a Critical concern" if "critical" in t else "")
    if a == "sim.speed":
        return f"Set the clock to {d.get('hours_per_second')} hours per second"
    if a == "sim.jump":
        return f"Moved the hospital clock ahead to {t}"
    if a == "sim.reset":
        return "Cleared all patients, scores, reviews and outcomes"
    if a == "scenario.load":
        return f"Loaded the saved point {d.get('title', t)}"
    if a == "fault.inject":
        return f"Started a test of {FAULTS.get(d.get('kind'), 'a site fault')} at {look.site(t)}"
    if a == "fault.end":
        return f"Ended the test of {FAULTS.get(d.get('kind'), 'a site fault')}"
    if a == "load_test.run":
        return "Ran a load test on the scoring service"
    return "Recorded an action"


def who(e: AuditLog, look: Lookup) -> str:
    return look.person(e.username)


def role_text(role: str) -> str:
    return "System" if role == "system" else role_label(role)
