"""The simulated hospital: a clock in hours, daily discharges, live scoring, outcomes at day 30.

Hour 0 is the first hour of Day 0, the first day of the silent run (Week 17 of the project plan).
"""

from __future__ import annotations

import threading
from collections import defaultdict

import numpy as np
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .. import settings_svc
from ..audit import log_action
from ..models import (Encounter, Explanation, Outcome, PoolRow, Prediction, Review, SimState, Site,
                      Unit)
from .names import fake_identity
from .pools import build_pools

TOP_EXPLANATIONS = 10
SILENT_RUN_START_WEEK = 17


def _py(value):
    return value.item() if isinstance(value, np.generic) else value


class SimulationEngine:
    def __init__(self, session_factory, scorer, holdout):
        self.session_factory = session_factory
        self.scorer = scorer
        self.holdout = holdout
        self.lock = threading.RLock()
        with self.session_factory() as db:
            if db.scalars(select(PoolRow).limit(1)).first() is None:
                self._build_pools(db, self._state(db).seed)

    # ---- state ----------------------------------------------------------------------------
    @staticmethod
    def _state(db: Session) -> SimState:
        return db.get(SimState, 1)

    def state(self) -> dict:
        with self.session_factory() as db:
            s = self._state(db)
            return {"hour": s.hour, "day": s.hour // 24, "hour_of_day": s.hour % 24,
                    "week": SILENT_RUN_START_WEEK + (s.hour // 24) // 7,
                    "playing": s.playing, "speed": s.speed, "seed": s.seed, "run_number": s.run_number}

    def set_playing(self, playing: bool) -> None:
        with self.lock, self.session_factory() as db:
            self._state(db).playing = playing
            db.commit()

    def set_speed(self, speed: int) -> None:
        with self.lock, self.session_factory() as db:
            self._state(db).speed = speed
            db.commit()

    # ---- pools and reset ------------------------------------------------------------------
    def _build_pools(self, db: Session, seed: int) -> None:
        sizes_cfg = settings_svc.get_active(db).data["simulation"]["pool_sizes"]
        sites = db.scalars(select(Site).order_by(Site.id)).all()
        sizes = {s.id: sizes_cfg["pilot"] if s.is_pilot else sizes_cfg["rollout"] for s in sites}
        pools = build_pools(len(self.holdout), seed, sizes)
        for site_id, rows in pools.items():
            db.add_all(PoolRow(site_id=site_id, source_row=r, position=i) for i, r in enumerate(rows))
        db.commit()

    def reset(self, seed: int | None = None, user=None) -> None:
        """Clear simulation data. Users, settings history and the audit log are kept."""
        with self.lock, self.session_factory() as db:
            state = self._state(db)
            new_seed = state.seed if seed is None else int(seed)
            for table in (Review, Explanation, Outcome, Prediction, Encounter, PoolRow):
                db.execute(delete(table))
            sites = {s.id: s for s in db.scalars(select(Site))}
            for unit in db.scalars(select(Unit)):
                unit.mode = "silent"
                unit.feed_active = sites[unit.site_id].is_pilot
                unit.pause_reason = None
                unit.paused_at_hour = None
                unit.mode_before_pause = None
            state.hour, state.playing, state.seed = 0, False, new_seed
            state.run_number += 1
            db.commit()
            self._build_pools(db, new_seed)
            log_action(db, user, "sim.reset", f"run {state.run_number}", {"seed": new_seed})

    # ---- running the clock ----------------------------------------------------------------
    def tick(self) -> dict | None:
        """One step of the background loop. Does nothing unless the clock is playing."""
        with self.lock:
            with self.session_factory() as db:
                state = self._state(db)
                if not state.playing:
                    return None
                speed = state.speed
            return self.advance(speed)

    def jump_to_day(self, day: int) -> dict:
        with self.lock:
            current = self.state()["hour"]
            target = int(day) * 24
            if target <= current:
                raise ValueError("The clock only moves forward. Use reset to start again.")
            return self.advance(target - current)

    def advance(self, hours: int) -> dict:
        if hours <= 0:
            raise ValueError("hours must be positive")
        with self.lock, self.session_factory() as db:
            state = self._state(db)
            h0, h1 = state.hour, state.hour + int(hours)
            sv = settings_svc.get_active(db)
            cfg = sv.data["simulation"]
            counts = {"from_hour": h0, "to_hour": h1, "discharges": 0, "outcomes": 0, "reviews": 0}

            new = self._discharges(db, state, h0, h1, cfg)
            counts["discharges"] = len(new)
            if new:
                self._score(db, new, sv)
            counts["outcomes"] = self._outcomes(db, h0, h1, cfg["outcome_delay_hours"])
            if cfg["auto_reviewer"]["enabled"]:
                counts["reviews"] = self._auto_review(db, state, h1, sv)
            state.hour = h1
            db.commit()
            return counts

    def _schedule(self, seed: int, run: int, unit_id: int, day: int, per_day: int,
                  window: tuple[int, int]) -> list[int]:
        rng = np.random.default_rng([seed, run, unit_id, day])
        lo, hi = window
        hours = np.sort(rng.integers(lo, hi + 1, per_day))
        return [day * 24 + int(h) for h in hours]

    def _discharges(self, db: Session, state: SimState, h0: int, h1: int, cfg: dict) -> list[Encounter]:
        per_day = int(cfg["discharges_per_unit_per_day"])
        window = tuple(cfg["discharge_hours"])
        sites = {s.id: s for s in db.scalars(select(Site))}
        created: list[Encounter] = []
        for unit in db.scalars(select(Unit).order_by(Unit.id)):
            if not unit.feed_active:
                continue
            due = [h for day in range((h0 + 1) // 24, h1 // 24 + 1)
                   for h in self._schedule(state.seed, state.run_number, unit.id, day, per_day, window)
                   if h0 < h <= h1]
            if not due:
                continue
            rows = db.scalars(select(PoolRow).where(PoolRow.site_id == unit.site_id, PoolRow.used.is_(False))
                              .order_by(PoolRow.position).limit(len(due))).all()
            for hour, pool_row in zip(due, rows):
                pool_row.used = True
                site = sites[unit.site_id]
                name, mrn = fake_identity(state.seed, pool_row.source_row, site.code)
                record = self.holdout.features.iloc[pool_row.source_row]
                enc = Encounter(run_number=state.run_number, site_id=unit.site_id, unit_id=unit.id,
                                source_row=pool_row.source_row, fake_name=name, fake_mrn=mrn,
                                discharge_hour=hour, inputs={k: _py(v) for k, v in record.items()})
                db.add(enc)
                created.append(enc)
            if len(rows) < len(due):
                unit.feed_active = False
                log_action(db, None, "feed.exhausted", f"unit {unit.id}",
                           {"site": sites[unit.site_id].name, "hour": due[len(rows)]}, commit=False)
        db.flush()
        return created

    def _score(self, db: Session, encounters: list[Encounter], sv) -> None:
        from ..scoring.encode import unseen_fields

        raw = self.holdout.rows(e.source_row for e in encounters)
        weights = settings_svc.decision_weights(sv)
        results = self.scorer.score(raw, weights)
        unseen = unseen_fields(self.scorer.bundle, raw)
        per_record_ms = results[0].latency_ms / len(results)
        modes = {u.id: u.mode for u in db.scalars(select(Unit))}
        version = self.scorer.bundle.model_version
        for enc, res, miss in zip(encounters, results, unseen):
            enc.unseen = miss
            pred = Prediction(encounter_id=enc.id, model_version=version, settings_version=sv.id,
                              prob_no=res.prob_no, prob_lt30=res.prob_lt30, prob_gt30=res.prob_gt30,
                              weighted_class=res.weighted_class, band=res.band, latency_ms=per_record_ms,
                              shown=modes[enc.unit_id] == "live", scored_hour=enc.discharge_hour)
            db.add(pred)
            db.flush()
            db.add_all(Explanation(prediction_id=pred.id, field=c.field, value=c.value,
                                   shap_lt30=c.shap_lt30, rank=i + 1)
                       for i, c in enumerate(res.contributions[:TOP_EXPLANATIONS]))

    def _outcomes(self, db: Session, h0: int, h1: int, delay: int) -> int:
        due = db.scalars(select(Encounter).where(Encounter.discharge_hour > h0 - delay,
                                                 Encounter.discharge_hour <= h1 - delay)).all()
        for enc in due:
            db.add(Outcome(encounter_id=enc.id, label=self.holdout.label(enc.source_row),
                           arrived_hour=enc.discharge_hour + delay))
        return len(due)

    def _auto_review(self, db: Session, state: SimState, h1: int, sv) -> int:
        cfg = sv.data["simulation"]["auto_reviewer"]
        clinical = sv.data["clinical"]
        delay, agree_rate = int(cfg["delay_hours"]), float(cfg["agree_rate"])
        reviewed = select(Review.prediction_id)
        pending = db.scalars(select(Prediction).where(Prediction.shown.is_(True),
                                                      Prediction.scored_hour + delay <= h1,
                                                      Prediction.id.not_in(reviewed))).all()
        for pred in pending:
            rng = np.random.default_rng([state.seed, state.run_number, pred.encounter_id])
            agrees = rng.random() < agree_rate
            if agrees and pred.band == "High":
                decision, ftype, reason = "follow_up", str(rng.choice(clinical["follow_up_types"])), None
            elif agrees:
                decision, ftype, reason = "no_follow_up", None, None
            else:
                decision, ftype, reason = "disagree", None, str(rng.choice(clinical["disagree_reasons"]))
            db.add(Review(prediction_id=pred.id, user_id=None, role="simulated", decision=decision,
                          follow_up_type=ftype, disagree_reason=reason, simulated=True,
                          note="Simulated clinician (auto-reviewer)" if reason == "Other" else None,
                          created_hour=pred.scored_hour + delay))
        return len(pending)

    # ---- summary --------------------------------------------------------------------------
    def summary(self) -> list[dict]:
        with self.session_factory() as db:
            def per_site(stmt):
                return defaultdict(int, {k: v for k, v in db.execute(stmt)})
            discharges = per_site(select(Encounter.site_id, func.count()).group_by(Encounter.site_id))
            shown = per_site(select(Encounter.site_id, func.count()).join(Prediction)
                             .where(Prediction.shown.is_(True)).group_by(Encounter.site_id))
            scored = per_site(select(Encounter.site_id, func.count()).join(Prediction).group_by(Encounter.site_id))
            outcomes = per_site(select(Encounter.site_id, func.count()).join(Outcome).group_by(Encounter.site_id))
            left = per_site(select(PoolRow.site_id, func.count()).where(PoolRow.used.is_(False))
                            .group_by(PoolRow.site_id))
            units = {u.site_id: u for u in db.scalars(select(Unit))}
            return [{
                "site_id": s.id, "site": s.name, "country": s.country, "region": s.region,
                "phase": s.phase, "unit": units[s.id].name, "mode": units[s.id].mode,
                "feed_active": units[s.id].feed_active, "discharges": discharges[s.id],
                "scored": scored[s.id], "shown": shown[s.id], "outcomes": outcomes[s.id],
                "rows_left": left[s.id],
            } for s in db.scalars(select(Site).order_by(Site.id))]
