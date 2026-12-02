"""Saved demo starting points (plan Section 5.5), so a presentation does not have to wait on the clock.

Each one resets the simulation and the training results, then replays the steps through the same rules
the screens use. Steps are logged as the system, marked as a demo starting point.
"""

from __future__ import annotations

from sqlalchemy import select

from .. import governance, settings_svc
from ..audit import log_action
from ..models import Site, TrainingResult, Unit, User

SCENARIOS = [
    {"key": "day0", "title": "Day 0: silent pilot starts",
     "detail": "Fresh run. Cedar Valley Medicine 4B scores every discharge in silent mode. Nurses see their patients "
               "but no scores."},
    {"key": "day45", "title": "Day 45: outcomes arriving",
     "detail": "Six weeks of silent scoring. Outcomes for the first two weeks have arrived, so monitoring has data."},
    {"key": "live", "title": "Live pilot running (Day 60)",
     "detail": "Nurses trained and the unit live from Day 30. The simulated nurse reviewed earlier flags, so "
               "clinical-use measures fill in. Today's discharges wait for staff."},
    {"key": "drift", "title": "Drift incident at a second site (Day 100)",
     "detail": "As the live pilot, plus Maple Harbour General scoring in silent mode since Day 0. From Day 70 its "
               "patients are older with more transfers, and diagnosis fields often arrive missing. Drift alerts fire."},
]
NOTE = "Demo starting point"


def _restore_defaults(db, title: str) -> None:
    defaults = settings_svc.load_project_defaults()
    if settings_svc.get_active(db).data != defaults:
        settings_svc.reset_to_defaults(db, None, f"{NOTE}: {title}")


# Starting points stop at 14:00 so the day's discharges are on the worklist
MIDDAY = 14


def _clear_training(db) -> None:
    for row in db.scalars(select(TrainingResult)):
        db.delete(row)
    db.commit()


def _nurses_trained(db, site: Site, hour: int) -> None:
    for u in db.scalars(select(User).where(User.site_id == site.id, User.active.is_(True),
                                           User.role.in_(governance.CLINICAL_ROLES))):
        db.add(TrainingResult(user_id=u.id, quiz_pct=90.0, confidence_pct=85.0, passed=True,
                              answers={"note": NOTE}, created_hour=hour))
    db.commit()


def load(engine, key: str, user=None) -> dict:
    spec = next((s for s in SCENARIOS if s["key"] == key), None)
    if spec is None:
        raise ValueError(f"Unknown starting point: {key}")
    with engine.session_factory() as db:
        log_action(db, user, "scenario.load", key, {"title": spec["title"]})
        _restore_defaults(db, spec["title"])
        _clear_training(db)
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
        _nurses_trained(db, pilot, hour)
        unit.mode = "live"
        log_action(db, None, "unit.mode", f"unit {unit.id}", {"from": "silent", "to": "live", "reason": NOTE},
                   commit=False)
        db.commit()
        settings_svc.create_version(db, None, {"simulation": {"auto_reviewer": {"enabled": True}}},
                                    f"{NOTE}: the simulated nurse reviews flags", sim_hour=hour)
    if key == "live":
        engine.jump_to_day(60)
        # Today's discharges wait for staff: the simulated nurse stops at midnight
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
