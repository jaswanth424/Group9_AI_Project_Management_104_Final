import pytest
from sqlalchemy import func, select

from app import settings_svc
from app.models import AuditLog, Encounter, Outcome, PoolRow, Prediction, Unit
from app.sim.names import fake_identity
from app.sim.pools import build_pools

from .appfixtures import make_app


@pytest.fixture()
def app(artifacts_dir, tmp_path):
    return make_app(artifacts_dir, tmp_path)


def _rows(app, stmt):
    with app.state.session_factory() as db:
        return db.execute(stmt).all()


def test_build_pools_disjoint_and_scaled():
    pools = build_pools(100, 1, {1: 80, 2: 40, 3: 40})
    rows = [r for p in pools.values() for r in p]
    assert len(rows) == len(set(rows)) <= 100
    assert len(pools[1]) == 50 and len(pools[2]) == 25
    assert build_pools(100, 1, {1: 10}) == build_pools(100, 1, {1: 10})


def test_fake_identity_stable():
    assert fake_identity(7, 12, "CV") == fake_identity(7, 12, "CV")
    name, mrn = fake_identity(7, 12, "CV")
    assert mrn.startswith("CV-") and len(mrn) == 10 and " " in name


def test_same_seed_same_run(artifacts_dir, tmp_path):
    runs = []
    for i in range(2):
        app = make_app(artifacts_dir, tmp_path / f"run{i}")
        app.state.engine.advance(24 * 10)
        runs.append(_rows(app, select(Encounter.source_row, Encounter.discharge_hour, Encounter.fake_name,
                                      Prediction.band, Prediction.prob_lt30)
                          .join(Prediction).order_by(Encounter.id)))
    assert runs[0] == runs[1] and len(runs[0]) > 0


def test_daily_volume_and_hours(app):
    app.state.engine.advance(24 * 3)
    hours = [h for (h,) in _rows(app, select(Encounter.discharge_hour))]
    assert len(hours) == 60  # 20 a day at the pilot unit only
    assert all(8 <= h % 24 <= 20 for h in hours)


def test_no_row_used_twice(app):
    app.state.engine.advance(24 * 20)
    rows = [r for (r,) in _rows(app, select(Encounter.source_row))]
    assert len(rows) == len(set(rows))


def test_outcome_arrives_at_720_hours(app):
    eng = app.state.engine
    eng.advance(24)
    first = min(h for (h,) in _rows(app, select(Encounter.discharge_hour)))
    eng.advance(first + 719 - 24)
    assert eng.state()["hour"] == first + 719
    got = _rows(app, select(Outcome.encounter_id).join(Encounter).where(Encounter.discharge_hour == first))
    assert got == []
    eng.advance(1)
    arrived = _rows(app, select(Outcome.arrived_hour).join(Encounter).where(Encounter.discharge_hour == first))
    assert arrived and all(a == first + 720 for (a,) in arrived)


def test_jump_outcomes_exact(app):
    app.state.engine.jump_to_day(45)
    now = app.state.engine.state()["hour"]
    pairs = _rows(app, select(Encounter.discharge_hour, Outcome.arrived_hour).join(Outcome))
    assert pairs
    assert all(a == d + 720 and a <= now for d, a in pairs)
    waiting = _rows(app, select(func.count()).select_from(Encounter)
                    .where(Encounter.discharge_hour + 720 <= now)
                    .where(Encounter.id.not_in(select(Outcome.encounter_id))))
    assert waiting[0][0] == 0


def test_jump_backwards_refused(app):
    app.state.engine.jump_to_day(3)
    with pytest.raises(ValueError):
        app.state.engine.jump_to_day(2)


def test_silent_mode_predictions_hidden(app):
    app.state.engine.advance(48)
    shown = {s for (s,) in _rows(app, select(Prediction.shown))}
    assert shown == {False}


def test_live_mode_predictions_shown(app):
    with app.state.session_factory() as db:
        db.scalars(select(Unit).where(Unit.feed_active.is_(True))).first().mode = "live"
        db.commit()
    app.state.engine.advance(48)
    assert {s for (s,) in _rows(app, select(Prediction.shown))} == {True}


def test_pool_exhaustion_stops_feed(app):
    with app.state.session_factory() as db:
        settings_svc.create_version(db, None, {"simulation": {"pool_sizes": {"pilot": 30, "rollout": 10}}},
                                    "Small pools for a test")
    app.state.engine.reset()
    app.state.engine.advance(24 * 3)
    assert _rows(app, select(func.count()).select_from(Encounter))[0][0] == 30
    assert _rows(app, select(func.count()).select_from(PoolRow).where(PoolRow.used.is_(False)))[0][0] == 30
    assert _rows(app, select(AuditLog.action).where(AuditLog.action == "feed.exhausted"))
    with app.state.session_factory() as db:
        assert not any(u.feed_active for u in db.scalars(select(Unit)))


def test_settings_version_recorded(app):
    eng = app.state.engine
    eng.advance(24)
    with app.state.session_factory() as db:
        settings_svc.create_version(db, None, {"decision_weights": [1.0, 2.0, 1.0]}, "Test weight")
    eng.advance(24)
    versions = _rows(app, select(Encounter.discharge_hour, Prediction.settings_version).join(Prediction))
    assert {v for h, v in versions if h < 24} == {1}
    assert {v for h, v in versions if h >= 24} == {2}


def test_unseen_categories_recorded(app):
    eng = app.state.engine
    eng.holdout.features.loc[eng.holdout.features.index, "admission_type"] = "Galactic"
    try:
        eng.advance(24)
        unseen = {tuple(u) for (u,) in _rows(app, select(Encounter.unseen))}
        assert unseen == {("admission_type",)}
    finally:
        eng.holdout.__init__(app.state.settings.holdout_path)


def test_auto_reviewer(app):
    with app.state.session_factory() as db:
        settings_svc.create_version(db, None, {"simulation": {"auto_reviewer": {"enabled": True}}}, "Test")
        db.scalars(select(Unit).where(Unit.feed_active.is_(True))).first().mode = "live"
        db.commit()
    counts = app.state.engine.advance(24 * 2)
    assert counts["reviews"] > 0


def test_engine_works_day_shift_hours(app):
    from app.models import Review
    with app.state.session_factory() as db:
        settings_svc.create_version(db, None, {"simulation": {"auto_reviewer": {"enabled": True}}}, "Test")
        db.scalars(select(Unit).where(Unit.feed_active.is_(True))).first().mode = "live"
        db.commit()
    app.state.engine.advance(24 * 10)
    clock = app.state.engine.state()["hour"]
    rows = _rows(app, select(Review.created_hour, Review.follow_up_done_hour).where(Review.simulated.is_(True)))
    assert rows
    assert all(7 <= c % 24 < 19 and c <= clock for c, _ in rows)
    assert all(8 <= d % 24 < 18 for _, d in rows if d is not None)


def test_pools_keep_only_listed_rows():
    pools = build_pools(100, 1, {1: 30, 2: 30}, keep=range(0, 100, 2))
    rows = [r for p in pools.values() for r in p]
    assert all(r % 2 == 0 for r in rows) and len(set(rows)) == len(rows) == 50


def test_no_children_on_the_adult_wards(app):
    from app.sim.engine import CHILD_AGES
    rows = [r for (r,) in _rows(app, select(PoolRow.source_row))]
    ages = set(app.state.engine.holdout.features.iloc[rows]["age"])
    assert rows and not ages & set(CHILD_AGES)
