"""Saved demo starting points (plan Section 5.5), so a presentation does not have to wait on the clock.

Each one resets the simulation and the governance records, then replays the steps through the same
rules the screens use. Steps are logged as the system, marked as a demo starting point.
"""

from __future__ import annotations

from sqlalchemy import select

from .. import governance, settings_svc
from ..audit import log_action
from ..models import ChangeRecord, ChecklistItem, Site, TrainingResult, Unit, User

SCENARIOS = [
    {"key": "day0", "title": "Day 0: silent pilot starts",
     "detail": "Fresh run. Cedar Valley Medicine 4B scores every discharge in silent mode. CR-001 is a draft, "
               "so the validation gate fails against the original targets."},
    {"key": "day45", "title": "Day 45: outcomes arriving",
     "detail": "Six weeks of silent scoring. Outcomes for the first two weeks have arrived, so monitoring has data. "
               "CR-001 is still a draft."},
    {"key": "live", "title": "CR-001 approved, live pilot running (Day 60)",
     "detail": "CR-001 raised, reviewed and approved. Training passed, checklist signed, unit live from Day 30. "
               "The simulated clinician reviews flags, so clinical-use measures fill in."},
    {"key": "drift", "title": "Drift incident at a rollout site (Day 100)",
     "detail": "As the live pilot, plus Maple Harbour General scoring in silent mode since Day 0. From Day 70 its "
               "patients are older with more transfers, and diagnosis fields often arrive missing. Drift alerts fire."},
]
NOTE = "Demo starting point"


def _user(db, username: str) -> User | None:
    return db.scalars(select(User).where(User.username == username)).first()


def _restore_defaults(db, title: str) -> None:
    defaults = settings_svc.load_project_defaults()
    if settings_svc.get_active(db).data != defaults:
        settings_svc.reset_to_defaults(db, None, f"{NOTE}: {title}")


# Starting points stop at 14:00 so the day's discharges are on the worklist
MIDDAY = 14


def _approve_cr(db, hour: int) -> None:
    cr = db.scalars(select(ChangeRecord).where(ChangeRecord.code == "CR-001")).first()
    ds, cl, sp = _user(db, "datasci"), _user(db, "clinlead"), _user(db, "sponsor")
    cr.status = "approved"
    cr.raised_by, cr.reviewed_by, cr.approved_by = (ds.id if ds else None, cl.id if cl else None,
                                                    sp.id if sp else None)
    cr.raised_hour, cr.reviewed_hour, cr.approved_hour = hour, hour, hour
    cr.comments = [{"hour": hour, "by": "System", "role": "system", "action": "note",
                    "text": f"{NOTE}: raised, reviewed and approved in one step."}]
    log_action(db, None, "cr.approve", "CR-001", {"status": "approved", "note": NOTE}, commit=False)
    db.commit()


def _pilot_ready(db, engine, site: Site, unit: Unit, hour: int, rules: dict) -> None:
    for u in db.scalars(select(User).where(User.site_id == site.id, User.active.is_(True),
                                           User.role.in_(governance.CLINICAL_ROLES))):
        db.add(TrainingResult(user_id=u.id, quiz_pct=90.0, confidence_pct=85.0, passed=True,
                              answers={"note": NOTE}, created_hour=hour))
    log_action(db, None, "unit.pause", f"unit {unit.id}", {"reason": f"{NOTE}: pause test"}, commit=False)
    log_action(db, None, "unit.resume", f"unit {unit.id}", {"reason": f"{NOTE}: pause test", "mode": unit.mode},
               commit=False)
    db.commit()
    signer = {"clinical_lead": _user(db, "clinlead"), "privacy_officer": _user(db, "privacy"),
              "mlops": _user(db, "mlops"), "data_scientist": _user(db, "datasci"), "pm_sponsor": _user(db, "sponsor")}
    for item in db.scalars(select(ChecklistItem).where(ChecklistItem.site_id == site.id)
                           .order_by(ChecklistItem.position)):
        info = governance.CHECK_INFO[item.key]
        who = signer.get(info["signer_role"])
        item.signed_by_user = who.id if who else None
        item.signed_by_name = f"{who.display_name if who else info['signer']} ({NOTE.lower()})"
        item.signed_hour, item.evidence = hour, f"{NOTE}: {info['evidence_needed']}"
        log_action(db, None, "checklist.sign", f"site {site.id}", {"check": info["check"], "note": NOTE},
                   commit=False)
    db.commit()


def load(engine, key: str, user=None) -> dict:
    spec = next((s for s in SCENARIOS if s["key"] == key), None)
    if spec is None:
        raise ValueError(f"Unknown starting point: {key}")
    with engine.session_factory() as db:
        log_action(db, user, "scenario.load", key, {"title": spec["title"]})
        _restore_defaults(db, spec["title"])
        governance.reset_governance(db)
    engine.reset(user=user)
    if key == "day0":
        return spec
    if key == "day45":
        engine.jump_to_day(45)
        engine.advance(MIDDAY)
        return spec

    with engine.session_factory() as db:
        pilot = db.scalars(select(Site).where(Site.is_pilot.is_(True))).first()
        rollout = db.scalars(select(Site).where(Site.code == "MH")).first()
        if key == "drift" and rollout:
            mh_unit = db.scalars(select(Unit).where(Unit.site_id == rollout.id)).first()
            mh_unit.feed_active = True
            rollout.phase = 2
            log_action(db, user, "site.update", f"site {rollout.id}", {"feed_active": True, "note": NOTE},
                       commit=False)
            db.commit()
    engine.jump_to_day(30)
    with engine.session_factory() as db:
        pilot = db.get(Site, pilot.id)
        unit = db.scalars(select(Unit).where(Unit.site_id == pilot.id)).first()
        hour = engine.state()["hour"]
        rules = settings_svc.get_active(db).data["rules"]
        _approve_cr(db, hour)
        _pilot_ready(db, engine, pilot, unit, hour, rules)
        unit.mode = "live"
        log_action(db, None, "unit.mode", f"unit {unit.id}", {"from": "silent", "to": "live", "reason": NOTE},
                   commit=False)
        db.commit()
        settings_svc.create_version(db, None, {"simulation": {"auto_reviewer": {"enabled": True}}},
                                    f"{NOTE}: simulated clinicians review flags", sim_hour=hour)
    if key == "live":
        engine.jump_to_day(60)
        # Today's discharges wait for staff: the simulated clinician stops at midnight
        with engine.session_factory() as db:
            settings_svc.create_version(db, None, {"simulation": {"auto_reviewer": {"enabled": False}}},
                                        f"{NOTE}: staff review today's discharges by hand",
                                        sim_hour=engine.state()["hour"])
        engine.advance(MIDDAY)
        return spec
    engine.jump_to_day(70)
    with engine.session_factory() as db:
        site_id = db.scalars(select(Site).where(Site.code == "MH")).first().id
    engine.inject(site_id, "population_shift", None, {}, user=user)
    engine.inject(site_id, "missing_rise", None, {"rate": 0.35}, user=user)
    engine.jump_to_day(100)
    engine.advance(MIDDAY)
    return spec
