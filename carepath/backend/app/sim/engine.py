"""The simulated hospital: a clock in hours, daily discharges, live scoring, outcomes at day 30.

Hour 0 is the first hour of Day 0, the first day of the silent run (Week 17 of the project plan).
"""

from __future__ import annotations

import threading
from collections import defaultdict

import numpy as np
import pandas as pd
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .. import incidents, settings_svc
from ..dates import into_window
from ..audit import log_action
from ..clinical_context import SUGGESTED_PRIORITY
from ..models import (AuditLog, Concern, Encounter, Explanation, FaultInjection, Incident, Outcome, PoolRow,
                      Prediction, Review, SimState, Site, Unit)
from .names import covering_nurse, fake_identity
from .notes import CHILD_AGES, covering_note, fit_follow_up, ward_rows
from .pools import build_pools

TOP_EXPLANATIONS = 10
SILENT_RUN_START_WEEK = 17
FAULT_KINDS = {
    "feed_outage": "Feed outage: discharges are not sent to the scoring service",
    "missing_rise": "Rise in missing values: diagnosis, admission source and discharge fields arrive as not recorded",
    "population_shift": "Population shift: older patients and more transfers to other care",
    "slow_scoring": "Slow scoring service: each score takes longer to return",
}
SHIFT_AGES = {"[70-80)", "[80-90)", "[90-100)"}
MISSING_FIELDS = {"diag_1_category": "Missing", "diag_2_category": "Missing", "diag_3_category": "Missing",
                  "admission_source": "Unknown", "discharge_disposition": "Unknown"}


def _py(value):
    return value.item() if isinstance(value, np.generic) else value


class SimulationEngine:
    def __init__(self, session_factory, scorer, holdout):
        self.session_factory = session_factory
        self.scorer = scorer
        self.holdout = holdout
        self.baseline = None  # set by the app, used for automatic drift alerts
        self.lock = threading.RLock()
        # The latest hour the clock may reach, set by the app to the present moment. None means no limit.
        self.limit_hour = None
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
        # Adult wards: patients under 20 are left out of the feed. Adult rows coded as a newborn admission
        # (a quirk in the source data) are taken out after the shuffle, so every other patient keeps its place.
        adults = [i for i, a in enumerate(self.holdout.features["age"]) if a not in CHILD_AGES]
        ward = set(ward_rows(self.holdout.features))
        pools = build_pools(len(self.holdout), seed, sizes, keep=adults)
        pools = {site: [r for r in rows if r in ward] for site, rows in pools.items()}
        for site_id, rows in pools.items():
            db.add_all(PoolRow(site_id=site_id, source_row=r, position=i) for i, r in enumerate(rows))
        db.commit()

    def reset(self, seed: int | None = None, user=None) -> None:
        """Clear simulation data. Users, settings history, governance records and the audit log are kept."""
        with self.lock, self.session_factory() as db:
            state = self._state(db)
            new_seed = state.seed if seed is None else int(seed)
            for table in (Review, Explanation, Outcome, Prediction, Concern, Incident, FaultInjection,
                          Encounter, PoolRow):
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

    # ---- faults ---------------------------------------------------------------------------
    @staticmethod
    def _active_faults(db: Session, run: int, hour: int) -> list[FaultInjection]:
        return [f for f in db.scalars(select(FaultInjection).where(FaultInjection.run_number == run,
                                                                    FaultInjection.start_hour <= hour))
                if f.end_hour is None or f.end_hour > hour]

    def inject(self, site_id: int, kind: str, hours: int | None, params: dict, user=None) -> FaultInjection:
        if kind not in FAULT_KINDS:
            raise ValueError(f"Unknown fault: {kind}")
        with self.lock, self.session_factory() as db:
            state = self._state(db)
            fault = FaultInjection(run_number=state.run_number, site_id=site_id, kind=kind, start_hour=state.hour,
                                   end_hour=state.hour + int(hours) if hours else None, params=params or {})
            db.add(fault)
            db.flush()
            log_action(db, user, "fault.inject", f"site {site_id}",
                       {"kind": kind, "hours": hours, "params": params, "fault": fault.id}, commit=False)
            db.commit()
            db.refresh(fault)
            return fault

    def end_fault(self, fault_id: int, user=None) -> None:
        with self.lock, self.session_factory() as db:
            fault = db.get(FaultInjection, fault_id)
            if fault is None:
                raise ValueError("No such fault")
            hour = self._state(db).hour
            if fault.end_hour is None or fault.end_hour > hour:
                fault.end_hour = max(hour, fault.start_hour)
                fault.ended_by_user = True
            log_action(db, user, "fault.end", f"fault {fault_id}", {"kind": fault.kind}, commit=False)
            db.commit()

    # ---- running the clock ----------------------------------------------------------------
    def tick(self) -> dict | None:
        """One step of the background loop. Does nothing unless the clock is playing."""
        with self.lock:
            with self.session_factory() as db:
                state = self._state(db)
                if not state.playing:
                    return None
                speed, hour = state.speed, state.hour
                limit = self.limit_hour() if self.limit_hour else None
                if limit is not None and hour + speed >= limit:
                    # The clock stops at the present, so no screen shows a date that has not happened yet
                    state.playing = False
                    db.commit()
                    speed = limit - hour
            return self.advance(speed) if speed > 0 else None

    def jump_to_day(self, day: int) -> dict:
        with self.lock:
            current = self.state()["hour"]
            target = int(day) * 24
            if target <= current:
                raise ValueError("The clock only moves forward. Use reset to start again.")
            return self.advance(target - current)

    def advance(self, hours: int) -> dict:
        """Move the clock forward. Fault windows are honoured hour by hour where they start or end."""
        if hours <= 0:
            raise ValueError("hours must be positive")
        with self.lock:
            totals = {"discharges": 0, "outcomes": 0, "reviews": 0, "unscored": 0}
            with self.session_factory() as db:
                state = self._state(db)
                h0, end = state.hour, state.hour + int(hours)
                cuts = sorted({h for f in db.scalars(select(FaultInjection).where(
                    FaultInjection.run_number == state.run_number))
                    for h in (f.start_hour, f.end_hour) if h is not None and h0 < h < end})
            start = h0
            for stop in cuts + [end]:
                part = self._advance_window(start, stop)
                for k in totals:
                    totals[k] += part.get(k, 0)
                self._automatic_alerts(start, stop)
                start = stop
            totals.update({"from_hour": h0, "to_hour": end})
            return totals

    def _advance_window(self, h0: int, h1: int) -> dict:
        with self.session_factory() as db:
            state = self._state(db)
            sv = settings_svc.get_active(db)
            cfg = sv.data["simulation"]
            faults = self._active_faults(db, state.run_number, h0)
            counts = {"discharges": 0, "outcomes": 0, "reviews": 0, "unscored": 0}
            new = self._discharges(db, state, h0, h1, cfg, faults)
            counts["discharges"] = len(new)
            down = {f.site_id for f in faults if f.kind == "feed_outage"}
            to_score = [e for e in new if e.site_id not in down]
            counts["unscored"] = len(new) - len(to_score)
            if to_score:
                self._score(db, to_score, sv, faults)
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

    def _take_rows(self, db: Session, site_id: int, n: int, shifted: bool) -> list[PoolRow]:
        q = select(PoolRow).where(PoolRow.site_id == site_id, PoolRow.used.is_(False)).order_by(PoolRow.position)
        if not shifted:
            return db.scalars(q.limit(n)).all()
        rows = db.scalars(q).all()
        feats = self.holdout.features
        def matches(r):
            rec = feats.iloc[r.source_row]
            return str(rec["age"]) in SHIFT_AGES or rec["discharge_disposition"] == "Transferred to Other Care"
        first = [r for r in rows if matches(r)]
        rest = [r for r in rows if not matches(r)]
        # About 4 in 5 discharges come from the older or transferred group while the shift lasts
        out, i, j = [], 0, 0
        for k in range(n):
            if k % 5 != 4 and i < len(first):
                out.append(first[i])
                i += 1
            elif j < len(rest):
                out.append(rest[j])
                j += 1
            elif i < len(first):
                out.append(first[i])
                i += 1
            else:
                break
        return out

    def _discharges(self, db: Session, state: SimState, h0: int, h1: int, cfg: dict,
                    faults: list[FaultInjection]) -> list[Encounter]:
        per_day = int(cfg["discharges_per_unit_per_day"])
        window = tuple(cfg["discharge_hours"])
        sites = {s.id: s for s in db.scalars(select(Site))}
        shifted = {f.site_id for f in faults if f.kind == "population_shift"}
        missing = {f.site_id: float(f.params.get("rate", 0.35)) for f in faults if f.kind == "missing_rise"}
        created: list[Encounter] = []
        for unit in db.scalars(select(Unit).order_by(Unit.id)):
            if not unit.feed_active:
                continue
            due = [h for day in range((h0 + 1) // 24, h1 // 24 + 1)
                   for h in self._schedule(state.seed, state.run_number, unit.id, day, per_day, window)
                   if h0 < h <= h1]
            if not due:
                continue
            rows = self._take_rows(db, unit.site_id, len(due), unit.site_id in shifted)
            for hour, pool_row in zip(due, rows):
                pool_row.used = True
                site = sites[unit.site_id]
                name, mrn = fake_identity(state.seed, pool_row.source_row, site.code)
                record = {k: _py(v) for k, v in self.holdout.features.iloc[pool_row.source_row].items()}
                if unit.site_id in missing:
                    rng = np.random.default_rng([state.seed, state.run_number, pool_row.source_row, 7])
                    for field, token in MISSING_FIELDS.items():
                        if rng.random() < missing[unit.site_id]:
                            record[field] = token
                enc = Encounter(run_number=state.run_number, site_id=unit.site_id, unit_id=unit.id,
                                source_row=pool_row.source_row, fake_name=name, fake_mrn=mrn,
                                discharge_hour=hour, inputs=record)
                db.add(enc)
                created.append(enc)
            if len(rows) < len(due):
                unit.feed_active = False
                log_action(db, None, "feed.exhausted", f"unit {unit.id}",
                           {"site": sites[unit.site_id].name, "hour": due[len(rows)]}, commit=False)
        db.flush()
        return created

    def _score(self, db: Session, encounters: list[Encounter], sv, faults: list[FaultInjection]) -> None:
        from ..scoring.encode import unseen_fields

        raw = pd.DataFrame([e.inputs for e in encounters])[list(self.scorer.bundle.raw_columns)]
        weights = settings_svc.decision_weights(sv)
        results = self.scorer.score(raw, weights)
        unseen = unseen_fields(self.scorer.bundle, raw)
        per_record_ms = results[0].latency_ms / len(results)
        slow = {f.site_id: float(f.params.get("seconds", 12)) for f in faults if f.kind == "slow_scoring"}
        modes = {u.id: u.mode for u in db.scalars(select(Unit))}
        version = self.scorer.bundle.model_version
        for enc, res, miss in zip(encounters, results, unseen):
            enc.unseen = miss
            latency = per_record_ms
            if enc.site_id in slow:
                jitter = np.random.default_rng([enc.id, 11]).uniform(0.7, 1.3)
                latency += slow[enc.site_id] * 1000 * jitter
            pred = Prediction(encounter_id=enc.id, model_version=version, settings_version=sv.id,
                              prob_no=res.prob_no, prob_lt30=res.prob_lt30, prob_gt30=res.prob_gt30,
                              weighted_class=res.weighted_class, band=res.band, latency_ms=latency,
                              shown=modes[enc.unit_id] == "live", scored_hour=enc.discharge_hour)
            db.add(pred)
            db.flush()
            db.add_all(Explanation(prediction_id=pred.id, field=c.field, value=c.value,
                                   shap_lt30=c.shap_lt30, rank=i + 1)
                       for i, c in enumerate(res.contributions[:TOP_EXPLANATIONS]))

    def _outcomes(self, db: Session, h0: int, h1: int, delay: int) -> int:
        # Discharges entered by hand (source_row -1) have no known outcome, so none is made up
        due = db.scalars(select(Encounter).where(Encounter.discharge_hour > h0 - delay,
                                                 Encounter.discharge_hour <= h1 - delay,
                                                 Encounter.source_row >= 0)).all()
        for enc in due:
            db.add(Outcome(encounter_id=enc.id, label=self.holdout.label(enc.source_row),
                           arrived_hour=enc.discharge_hour + delay))
        return len(due)

    def _auto_review(self, db: Session, state: SimState, h1: int, sv) -> int:
        cfg = sv.data["simulation"]["auto_reviewer"]
        clinical = sv.data["clinical"]
        delay, agree_rate = int(cfg["delay_hours"]), float(cfg["agree_rate"])
        reviewed = select(Review.prediction_id)
        live_units = select(Unit.id).where(Unit.mode == "live")
        pending = db.scalars(select(Prediction).join(Encounter, Prediction.encounter_id == Encounter.id)
                             .where(Prediction.shown.is_(True), Prediction.scored_hour + delay <= h1,
                                    Encounter.unit_id.in_(live_units), Prediction.id.not_in(reviewed))).all()
        count = 0
        for pred in pending:
            # The covering nurse works the day shift: reviews fall between 07:00 and 19:00
            at = into_window(pred.scored_hour + delay, 7, 19)
            if at > h1:
                continue
            count += 1
            rng = np.random.default_rng([state.seed, state.run_number, pred.encounter_id])
            enc_inputs = db.get(Encounter, pred.encounter_id).inputs or {}
            agrees = rng.random() < agree_rate
            done = None
            if agrees and pred.band == "High":
                # Drawn from the full list so the later draws stay the same, then made to fit the record
                ftype = fit_follow_up(str(rng.choice(clinical["follow_up_types"])), clinical["follow_up_types"], enc_inputs)
                decision, reason = "follow_up", None
                # Most calls are made within two days, the rest up to five days late, in office hours
                late = rng.random() >= 0.9
                done = into_window(at + int(rng.integers(49, 120) if late else rng.integers(12, 48)), 8, 18)
            elif agrees:
                decision, ftype, reason = "no_follow_up", None, None
            else:
                decision, ftype, reason = "disagree", None, str(rng.choice(clinical["disagree_reasons"]))
            note = covering_note(enc_inputs, rng) if reason == "Other" else None
            db.add(Review(prediction_id=pred.id, user_id=None, role="simulated", decision=decision,
                          follow_up_type=ftype, disagree_reason=reason, simulated=True, note=note,
                          follow_up_done_hour=done, created_hour=at,
                          priority=SUGGESTED_PRIORITY[pred.band],
                          assigned_to="Care coordinator team" if decision == "follow_up" else None))
            # The covering nurse's review goes in the audit log like any other review
            enc = db.get(Encounter, pred.encounter_id)
            db.add(AuditLog(user_id=None, username=covering_nurse(pred.encounter_id), role="nurse",
                            action="review.record", target=f"patient {enc.fake_mrn}",
                            detail={"decision": decision, "follow_up_type": ftype, "disagree_reason": reason,
                                    "band": pred.band, "encounter": enc.id},
                            sim_hour=at, run_number=state.run_number))
        return count

    # ---- automatic alerts -----------------------------------------------------------------
    def _automatic_alerts(self, h0: int, h1: int) -> None:
        """Open incidents for a feed down over 4 hours, and once a day for data drift or missing data."""
        with self.session_factory() as db:
            state = self._state(db)
            rules = settings_svc.get_active(db).data["rules"]
            limit = int(rules["feed_failure_high_hours"])
            for f in self._active_faults(db, state.run_number, h1 - 1 if h1 > 0 else 0):
                if f.kind == "feed_outage" and h1 - f.start_hour > limit and not incidents.has_open(
                        db, state.run_number, f.site_id, "feed_failure"):
                    incidents.open_incident(db, severity="High", source="monitoring", kind="feed_failure",
                                            title=f"Feed failure over {limit} hours", site_id=f.site_id,
                                            description="Discharges are not reaching the scoring service. "
                                                        "Fallback: normal discharge care without scores.",
                                            commit=False)
            if self.baseline is not None and h0 // 24 != h1 // 24:
                self._drift_alerts(db, state, rules)
            db.commit()

    def _drift_alerts(self, db: Session, state: SimState, rules: dict) -> None:
        from ..metrics import QUALITY_FIELDS, is_missing
        from ..scoring.reasons import FIELD_LABELS
        def names(fields):
            return ", ".join(FIELD_LABELS.get(f, f) for f in fields)

        since = state.hour - 720
        for site in db.scalars(select(Site)):
            encs = db.scalars(select(Encounter.inputs).where(Encounter.site_id == site.id,
                                                             Encounter.run_number == state.run_number,
                                                             Encounter.discharge_hour > since)).all()
            if len(encs) < 100:
                continue
            frame = pd.DataFrame(list(encs))
            red = [f for f in rules["psi_key_predictors"]
                   if (v := self.baseline.psi(f, frame[f])) is not None and v > rules["psi_max"]]
            if red and not incidents.has_open(db, state.run_number, site.id, "data_drift"):
                incidents.open_incident(db, severity="Medium", source="monitoring", kind="data_drift",
                                        title="Data drift on key predictors", site_id=site.id,
                                        description="These inputs now look different from the training data: " + names(red)
                                                    + ". Scores may be less reliable until this is checked.", commit=False)
            rises = [f for f in QUALITY_FIELDS if f in frame and
                     is_missing(frame[f]).mean() * 100 - self.baseline.missing_pct.get(f, 0)
                     > rules["missing_inputs_rise_alert_points"]]
            if rises and not incidents.has_open(db, state.run_number, site.id, "data_quality"):
                incidents.open_incident(db, severity="Medium", source="monitoring", kind="data_quality",
                                        title="Rise in missing inputs", site_id=site.id,
                                        description="More records than usual arrive without: " + names(rises)
                                                    + ". Check the feed from the hospital record system.", commit=False)

    # ---- summary --------------------------------------------------------------------------
    def summary(self) -> list[dict]:
        with self.session_factory() as db:
            run = self._state(db).run_number

            def per_site(stmt):
                return defaultdict(int, {k: v for k, v in db.execute(stmt)})
            discharges = per_site(select(Encounter.site_id, func.count()).where(Encounter.run_number == run)
                                  .group_by(Encounter.site_id))
            shown = per_site(select(Encounter.site_id, func.count()).join(Prediction)
                             .where(Prediction.shown.is_(True)).group_by(Encounter.site_id))
            scored = per_site(select(Encounter.site_id, func.count()).join(Prediction).group_by(Encounter.site_id))
            outcomes = per_site(select(Encounter.site_id, func.count()).join(Outcome).group_by(Encounter.site_id))
            left = per_site(select(PoolRow.site_id, func.count()).where(PoolRow.used.is_(False))
                            .group_by(PoolRow.site_id))
            units = {u.site_id: u for u in db.scalars(select(Unit))}
            return [{
                "site_id": s.id, "site": s.name, "country": s.country, "region": s.region,
                "phase": s.phase, "unit": units[s.id].name, "unit_id": units[s.id].id, "mode": units[s.id].mode,
                "feed_active": units[s.id].feed_active, "discharges": discharges[s.id],
                "scored": scored[s.id], "shown": shown[s.id], "outcomes": outcomes[s.id],
                "rows_left": left[s.id],
            } for s in db.scalars(select(Site).order_by(Site.id))]
