"""Saved points (plan Section 5.5), so a presentation does not have to wait on the clock.

Each one resets the data, then replays the steps through the same rules
the screens use. Steps are logged as the system, marked as a saved point.
"""

from __future__ import annotations

from sqlalchemy import select

from .. import settings_svc
from ..audit import log_action
from ..models import Encounter, Prediction, Review, Site, Unit

SCENARIOS = [
    {"key": "day0", "title": "Pilot start (3 Oct)",
     "detail": "Medicine 4B at Cedar Valley starts scoring every adult with diabetes going home, with the scores hidden. Nurses see "
               "their patients but no scores."},
    {"key": "day45", "title": "First outcomes (17 Nov)",
     "detail": "Six weeks of scoring with the scores hidden. Outcomes for the first two weeks are in, so "
               "monitoring has data."},
    {"key": "live", "title": "Scores live on Medicine 4B (2 Dec)",
     "detail": "Scores on since 2 Nov. The covering nurses reviewed earlier patients. "
               "Today's discharges wait for the day shift."},
    {"key": "drift", "title": "Drift at Maple Harbour General (2 Dec)",
     "detail": "As scores live, plus Maple Harbour General scoring with the scores hidden since 3 Oct. From "
               "2 Nov its patients are older with more transfers, and diagnosis fields often arrive missing. "
               "Drift alerts open."},
]


def _restore_defaults(db, title: str) -> None:
    defaults = settings_svc.load_project_defaults()
    if settings_svc.get_active(db).data != defaults:
        settings_svc.reset_to_defaults(db, None, "Pilot settings as approved by the project team")


# Starting points stop at 14:00 so the day's discharges are on the worklist
MIDDAY = 14


def _assign_calls_to(engine, name: str, n: int) -> None:
    """Give the oldest open calls to one nurse, so her own list has work in it. She logs them herself.

    If fewer than n calls are still open, the most recently planned calls make up the number, so the
    starting point never leaves her list empty by chance."""
    with engine.session_factory() as db:
        hour, run = engine.state()["hour"], engine.state()["run_number"]
        planned = (select(Review).join(Prediction, Review.prediction_id == Prediction.id)
                   .join(Encounter, Prediction.encounter_id == Encounter.id)
                   .where(Encounter.run_number == run, Review.follow_up_type.is_not(None),
                          Review.removed_hour.is_(None)))
        calls = db.scalars(planned.where(Review.follow_up_done_hour > hour)
                           .order_by(Review.created_hour).limit(n)).all()
        if len(calls) < n:
            taken = [c.id for c in calls]
            calls += db.scalars(planned.where(Review.id.not_in(taken)).order_by(Review.created_hour.desc())
                                .limit(n - len(calls))).all()
        for review in calls:
            review.assigned_to, review.follow_up_done_hour = name, None
        db.commit()


def load(engine, key: str, user=None) -> dict:
    spec = next((s for s in SCENARIOS if s["key"] == key), None)
    if spec is None:
        raise ValueError(f"Unknown starting point: {key}")
    with engine.session_factory() as db:
        _restore_defaults(db, spec["title"])
    engine.reset(user=user)
    # Logged after the reset, so it sits in the run it starts
    with engine.session_factory() as db:
        log_action(db, user, "scenario.load", key, {"title": spec["title"]})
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
            log_action(db, user, "site.update", f"site {rollout.id}", {"feed_active": True, "reason": "Maple Harbour General joins with scores hidden"},
                       commit=False)
            db.commit()
    engine.jump_to_day(30)
    with engine.session_factory() as db:
        pilot = db.get(Site, pilot.id)
        unit = db.scalars(select(Unit).where(Unit.site_id == pilot.id)).first()
        hour = engine.state()["hour"]
        unit.mode = "live"
        log_action(db, None, "unit.mode", f"unit {unit.id}", {"from": "silent", "to": "live", "reason": "All Medicine 4B nurses briefed. Scores on as planned after 30 days hidden"},
                   commit=False)
        db.commit()
        settings_svc.create_version(db, None, {"simulation": {"auto_reviewer": {"enabled": True}}},
                                    "Covering nurses review discharges on Medicine 4B", sim_hour=hour)
    if key == "live":
        engine.jump_to_day(60)
        # The covering nurses finish the night's patients by 07:00. Today's discharges wait for the day shift.
        engine.advance(7)
        with engine.session_factory() as db:
            settings_svc.create_version(db, None, {"simulation": {"auto_reviewer": {"enabled": False}}},
                                        "Day shift nurses review today's discharges",
                                        sim_hour=engine.state()["hour"])
        engine.advance(MIDDAY - 7)
        _assign_calls_to(engine, "Priya Raman", 2)
        return spec
    # Maple Harbour's patients change from day 30, so by today it has 30 days of changed data
    with engine.session_factory() as db:
        site_id = db.scalars(select(Site).where(Site.code == "MH")).first().id
    engine.inject(site_id, "population_shift", None, {}, user=user)
    engine.inject(site_id, "missing_rise", None, {"rate": 0.35}, user=user)
    engine.jump_to_day(60)
    engine.advance(MIDDAY)
    return spec
