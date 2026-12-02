"""Monitoring dashboard and fairness view, computed from the database on request."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import governance, settings_svc
from .metrics import (MIN_POSITIVES, QUALITY_FIELDS, WINDOW_HOURS, Baseline, calibration, clean, is_missing, judge,
                      model_measures, rolling_trend, wilson)
from .models import Encounter, FaultInjection, Outcome, Prediction, Review, SettingsVersion, SimState, Site, Unit
from .scoring.reasons import FIELD_LABELS, display_value

PRED_COLS = ["pred_id", "prob_no", "prob_lt30", "prob_gt30", "pred", "band", "shown", "latency_ms",
             "settings_version"]


@dataclass
class Ctx:
    ref: governance.ReferenceData
    baseline: Baseline
    settings: dict
    settings_version: int
    now: int
    run: int
    weight: float
    targets: dict
    load_test: dict | None = None

    @classmethod
    def build(cls, db: Session, app_state) -> "Ctx":
        sv = settings_svc.get_active(db)
        state = db.get(SimState, 1)
        return cls(ref=app_state.reference, baseline=app_state.baseline, settings=sv.data, settings_version=sv.id,
                   now=state.hour, run=state.run_number, weight=float(sv.data["decision_weights"][1]),
                   targets=governance.approved_targets(db, sv.data),
                   load_test=getattr(app_state, "load_test", None))


def encounter_frame(db: Session, run: int, site_id: int | None = None) -> pd.DataFrame:
    q = (select(Encounter.id, Encounter.site_id, Encounter.unit_id, Encounter.discharge_hour, Encounter.inputs,
                Encounter.unseen, Prediction.id, Prediction.prob_no, Prediction.prob_lt30, Prediction.prob_gt30,
                Prediction.weighted_class, Prediction.band, Prediction.shown, Prediction.latency_ms,
                Prediction.settings_version, Outcome.label, Outcome.arrived_hour)
         .outerjoin(Prediction, Prediction.encounter_id == Encounter.id)
         .outerjoin(Outcome, Outcome.encounter_id == Encounter.id)
         .where(Encounter.run_number == run))
    if site_id is not None:
        q = q.where(Encounter.site_id == site_id)
    rows = db.execute(q).all()
    cols = ["enc_id", "site_id", "unit_id", "discharge_hour", "inputs", "unseen"] + PRED_COLS + ["label", "arrived_hour"]
    df = pd.DataFrame(rows, columns=cols)
    if df.empty:
        return df
    inputs = pd.DataFrame(list(df.pop("inputs")))
    df = pd.concat([df.reset_index(drop=True), inputs.reset_index(drop=True)], axis=1)
    df["scored"] = df["pred_id"].notna()
    df["unseen_n"] = df["unseen"].map(lambda u: len(u) if isinstance(u, list) else 0)
    return df


def review_frame(db: Session, run: int, site_id: int | None = None) -> pd.DataFrame:
    q = (select(Review.id, Review.decision, Review.disagree_reason, Review.follow_up_type, Review.follow_up_done_hour,
                Review.created_hour, Review.simulated, Prediction.scored_hour, Prediction.band, Encounter.site_id,
                Review.removed_hour)
         .join(Prediction, Review.prediction_id == Prediction.id)
         .join(Encounter, Prediction.encounter_id == Encounter.id)
         .where(Encounter.run_number == run))
    if site_id is not None:
        q = q.where(Encounter.site_id == site_id)
    return pd.DataFrame(db.execute(q).all(), columns=["review_id", "decision", "disagree_reason", "follow_up_type",
                                                      "follow_up_done_hour", "created_hour", "simulated",
                                                      "scored_hour", "band", "site_id", "removed_hour"])


def _measure(key, label, value, ci, original, approved_text, baseline, status, fmt, note=None):
    return {"key": key, "label": label, "value": value, "ci": list(ci) if ci else None,
            "original_target": original, "approved_target": approved_text, "baseline": baseline,
            "change": None if value is None or baseline is None else value - baseline,
            "status": status, "format": fmt, "note": note}


def _outage_hours(db: Session, run: int, site_id: int | None, h0: int, h1: int) -> int:
    q = select(FaultInjection).where(FaultInjection.run_number == run, FaultInjection.kind == "feed_outage")
    if site_id is not None:
        q = q.where(FaultInjection.site_id == site_id)
    hours = set()
    for f in db.scalars(q):
        end = f.end_hour if f.end_hour is not None else h1
        hours.update(range(max(f.start_hour, h0), min(end, h1)))
    return len(hours)


def monitoring(db: Session, ctx: Ctx, site_id: int | None, window: str, summary_only: bool = False) -> dict:
    rules, t = ctx.settings["rules"], ctx.targets
    now = ctx.now
    df = encounter_frame(db, ctx.run, site_id)
    base = ctx.ref.at_weight(ctx.weight)
    lo_hour = now - WINDOW_HOURS if window == "rolling" else -1
    out: dict = {"site_id": site_id, "window": window, "as_of_hour": now, "targets": t,
                 "settings_version": ctx.settings_version, "weight": ctx.weight, "summary_only": summary_only,
                 "is_standin": ctx.ref.is_standin}

    arrived = df[df["label"].notna() & df["scored"]] if not df.empty else df
    if window == "rolling" and not arrived.empty:
        arrived = arrived[arrived["arrived_hour"] > lo_hour]
    mm = model_measures(arrived.assign(label=arrived["label"].astype(int)) if not arrived.empty else arrived)
    out["n_outcomes"], out["enough"] = mm["n"], mm.get("enough", False)

    def gated(status):
        return status if mm.get("enough") else "na"

    approved = t["set"] == "revised"
    model = [
        _measure("recall", "Recall, early readmission", mm.get("recall"), mm.get("recall_ci"), "At least 80%",
                 f"At least {t['recall_min']:.0%}", base["recall_lt30"],
                 gated(judge(mm.get("recall"), mm.get("recall_ci"), minimum=t["recall_min"])), "pct"),
        _measure("precision", "Precision, early readmission", mm.get("precision"), mm.get("precision_ci"), "None set", "None set",
                 base["precision_lt30"], "na" if not mm.get("enough") else "info", "pct"),
        _measure("auc", "ROC-AUC, early readmission", mm.get("auc"), mm.get("auc_ci"), "At least 0.75", f"At least {t['auc_min']:.2f}",
                 base["auc_lt30"], gated(judge(mm.get("auc"), mm.get("auc_ci"), minimum=t["auc_min"])), "num"),
        _measure("macro_f1", "Macro F1", mm.get("macro_f1"), None, "None set", "None set", base["macro_f1"],
                 "na" if not mm.get("enough") else "info", "num"),
    ]
    if approved:
        model.append(_measure("lift", "Lift over chance", mm.get("lift"), mm.get("lift_ci"), "None",
                              f"At least {t['lift_min']}", base["lift"],
                              gated(judge(mm.get("lift"), mm.get("lift_ci"), minimum=t["lift_min"])), "x"))
    # Performance drift: AUROC drop from the validated baseline (Lab 10)
    auc = mm.get("auc")
    drop = None if auc is None else base["auc_lt30"] - auc
    drift_status = "na" if not mm.get("enough") else ("red" if drop >= rules["auroc_drop_trigger"] else "green")
    model.append(_measure("auc_drop", "ROC-AUC drop from test-set baseline", drop, None, "Below 0.03",
                          "Below 0.03", 0.0, drift_status, "num",
                          note="A drop of 0.03 or more triggers action"))
    out["model"] = model
    if not summary_only:
        out["confusion"] = mm.get("confusion")
        out["missed"] = {"as_gt30": mm.get("missed_as_gt30"), "as_no": mm.get("missed_as_no"),
                         "positives": mm.get("positives")}
        out["trend"] = rolling_trend(df[df["label"].notna() & df["scored"]], now) if not df.empty else []
        out["weight_changes"] = [{"version": v.id, "hour": v.created_hour, "weight": v.data["decision_weights"][1],
                                  "reason": v.reason}
                                 for v in db.scalars(select(SettingsVersion).order_by(SettingsVersion.id))
                                 if "decision_weights" in (v.changes or {}) or "rollback_to" in (v.changes or {})]

    # Calibration (reported against the 0.8 to 1.2 rule)
    if not arrived.empty:
        cal = calibration((arrived["label"].astype(int) == 1).astype(int).to_numpy(), arrived["prob_lt30"].to_numpy())
    else:
        cal = calibration(np.array([]), np.array([]))
    lo, hi = ctx.settings["targets"]["original"]["calibration_slope_range"]
    slope = cal["slope"]
    cal["status"] = "na" if slope is None or not mm.get("enough") else ("green" if lo <= slope <= hi else "amber")
    cal["rule"] = f"Slope {lo} to {hi}" + (" (reported only under CR-001)" if approved else "")
    cal["baseline_slope"] = ctx.ref.calibration["slope"]
    if summary_only:
        cal.pop("bins", None)
    out["calibration"] = cal

    # Data quality and drift use discharges in the window, whether or not outcomes have arrived
    recent = df[df["discharge_hour"] > lo_hour] if not df.empty else df
    out.update(_quality_and_drift(recent, ctx, rules, summary_only))
    out["system"] = _system(db, ctx, recent, site_id, lo_hour, rules, summary_only)
    out["clinical"] = _clinical(db, ctx, df, site_id, lo_hour, rules, base)
    n_elig = len(recent)
    n_scored = int(recent["scored"].sum()) if n_elig else 0
    pct = n_scored / n_elig * 100 if n_elig else None
    out["coverage"] = {"eligible": n_elig, "scored": n_scored, "pct": pct,
                       "target": rules["silent_coverage_min_pct"],
                       "status": "na" if pct is None else ("green" if pct >= rules["silent_coverage_min_pct"]
                                                           else "amber" if pct >= 95 else "red")}
    return clean(out)


def _quality_and_drift(recent: pd.DataFrame, ctx: Ctx, rules: dict, summary_only: bool) -> dict:
    fields, worst = [], "green"
    rank = {"green": 0, "amber": 1, "red": 2}
    for f in QUALITY_FIELDS:
        if recent.empty or f not in recent:
            continue
        pct = float(is_missing(recent[f]).mean() * 100)
        base = ctx.baseline.missing_pct.get(f, 0.0)
        rise = pct - base
        status = "red" if rise > rules["missing_inputs_rise_alert_points"] else (
            "amber" if pct > rules["missing_inputs_max_pct"] else "green")
        if rank[status] > rank[worst]:
            worst = status
        fields.append({"field": f, "label": FIELD_LABELS.get(f, f), "missing_pct": pct, "baseline_pct": base,
                       "rise_points": rise, "status": status})
    unseen = float((recent["unseen_n"] > 0).mean() * 100) if not recent.empty else None
    overall = float(np.mean([x["missing_pct"] for x in fields])) if fields else None
    dq = {"fields": [] if summary_only else fields, "unseen_pct": unseen, "average_missing_pct": overall,
          "status": "na" if recent.empty else worst,
          "rule": f"At or below {rules['missing_inputs_max_pct']}% (amber above). A rise of more than "
                  f"{rules['missing_inputs_rise_alert_points']} points over the training baseline is red."}
    drift = []
    for f in rules["psi_key_predictors"]:
        value = ctx.baseline.psi(f, recent[f]) if not recent.empty and f in recent else None
        small = len(recent) < 100
        status = "na" if value is None or small else (
            "red" if value > rules["psi_max"] else "amber" if value > 0.1 else "green")
        drift.append({"field": f, "label": FIELD_LABELS.get(f, f), "psi": value, "status": status,
                      "n": len(recent)})
    return {"data_quality": dq, "drift": drift,
            "drift_rule": f"PSI above {rules['psi_max']} on any key predictor is red. 0.1 to {rules['psi_max']} is amber."}


def _system(db: Session, ctx: Ctx, recent: pd.DataFrame, site_id, lo_hour, rules, summary_only) -> dict:
    lat = recent["latency_ms"].dropna().to_numpy() if not recent.empty else np.array([])
    p95 = float(np.percentile(lat, 95)) if len(lat) else None
    limit_ms = rules["response_time_p95_seconds"] * 1000
    h0 = max(0, lo_hour)
    span = max(1, ctx.now - h0)
    out_h = _outage_hours(db, ctx.run, site_id, h0, ctx.now)
    units = db.scalars(select(Unit) if site_id is None else select(Unit).where(Unit.site_id == site_id)).all()
    active_faults = db.scalars(select(FaultInjection).where(
        FaultInjection.run_number == ctx.run, FaultInjection.start_hour <= ctx.now)).all()
    feeds = []
    for u in units:
        outage = [f for f in active_faults if f.site_id == u.site_id and f.kind == "feed_outage"
                  and (f.end_hour is None or f.end_hour > ctx.now)]
        hours_down = max((ctx.now - f.start_hour for f in outage), default=0)
        status = "red" if outage and hours_down > rules["feed_failure_high_hours"] else (
            "amber" if outage else ("green" if u.feed_active else "off"))
        feeds.append({"unit_id": u.id, "unit": u.name, "site_id": u.site_id, "feed_active": u.feed_active,
                      "outage": bool(outage), "hours_down": hours_down, "status": status})
    return {
        "latency_p95_ms": p95, "limit_ms": limit_ms,
        "latency_status": "na" if p95 is None else ("green" if p95 <= limit_ms else "red"),
        "uptime_pct": (1 - out_h / span) * 100, "outage_hours": out_h,
        "feeds": feeds if not summary_only else [],
        "feed_status": max((f["status"] for f in feeds if f["status"] != "off"),
                           key=lambda s: {"green": 0, "amber": 1, "red": 2}[s], default="na"),
        "load_test": ctx.load_test,
    }


def _clinical(db: Session, ctx: Ctx, df: pd.DataFrame, site_id, lo_hour, rules, base) -> dict:
    rv = review_frame(db, ctx.run, site_id)
    days = max(1, (ctx.now - max(0, lo_hour)) / 24)
    shown = df[(df["shown"] == True) & (df["discharge_hour"] > lo_hour)] if not df.empty else df  # noqa: E712
    flags = int((shown["band"] == "High").sum()) if not shown.empty else 0
    rv_w = rv[rv["created_hour"] > lo_hour] if not rv.empty else rv
    n_rev = len(rv_w)
    disagree = int((rv_w["decision"] == "disagree").sum()) if n_rev else 0
    override = disagree / n_rev * 100 if n_rev else None
    # previous window, to spot a change in override rate
    prev = rv[(rv["created_hour"] > lo_hour - WINDOW_HOURS) & (rv["created_hour"] <= lo_hour)] if not rv.empty else rv
    prev_rate = (prev["decision"] == "disagree").mean() * 100 if len(prev) >= 20 else None
    change = None if override is None or prev_rate is None else override - prev_rate
    agree = 100 - override if override is not None else None
    fu = rv_w[rv_w["follow_up_type"].notna() & (rv_w["created_hour"] <= ctx.now - 48)
              & rv_w["removed_hour"].isna()] if n_rev else rv_w
    # Simulated calls carry the hour they will be made, so only count calls made by now
    fu_done = float((fu["follow_up_done_hour"] <= ctx.now).mean() * 100) if len(fu) else None
    reviewed_flags = int((rv_w["band"] == "High").sum()) if n_rev else 0
    pct_shown_flagged = float((shown["band"] == "High").mean() * 100) if len(shown) else None
    tol = rules.get("alert_volume_tolerance_points", 5)
    expected = (base["pct_flagged"] - tol, base["pct_flagged"] + tol)
    reasons = rv_w[rv_w["decision"] == "disagree"]["disagree_reason"].value_counts().to_dict() if n_rev else {}
    delay = (rv_w["created_hour"] - rv_w["scored_hour"]).median() if n_rev else None
    over_reliance = rules.get("over_reliance_agree_pct", 95)
    return {
        "flags_per_day": flags / days if len(shown) else None, "shown": len(shown), "reviews": n_rev,
        "simulated_reviews": int(rv_w["simulated"].sum()) if n_rev else 0,
        "override_rate": override, "override_change_points": change,
        "override_status": "na" if override is None else (
            "amber" if change is not None and abs(change) > rules["override_rate_change_points"] else "green"),
        "agreement_rate": agree,
        "agreement_status": "na" if agree is None else ("amber" if agree > over_reliance else "green"),
        "over_reliance_rule": f"Agreement above {over_reliance}% is a warning sign of over-reliance",
        "review_coverage_pct": reviewed_flags / flags * 100 if flags else None,
        "follow_up_completion_pct": fu_done,
        "alert_volume_pct": pct_shown_flagged, "expected_range": list(expected),
        "alert_volume_status": "na" if pct_shown_flagged is None or len(shown) < 50 else (
            "green" if expected[0] <= pct_shown_flagged <= expected[1] else "amber"),
        "disagree_reasons": reasons, "median_hours_to_review": None if delay is None or pd.isna(delay) else float(delay),
    }


# ---- fairness (brief module H) ------------------------------------------------------------------
GROUP_FIELDS = {"age": "Age band", "gender": "Sex", "race": "Race (as recorded)"}


def fairness(db: Session, ctx: Ctx, site_id: int | None, window: str, frame: pd.DataFrame | None = None) -> dict:
    rules = ctx.settings["rules"]
    min_size = int(rules["min_group_size"])
    df = encounter_frame(db, ctx.run, site_id) if frame is None else frame
    out = {"site_id": site_id, "window": window, "min_group_size": min_size, "groups": [],
           "rule": (f"Gaps of {rules['fairness_flag_gap_points']} points or more below overall recall are flagged. "
                    f"{rules['fairness_pilot_red_gap_points']} or more is red."), "n_outcomes": 0}
    if df.empty:
        return out
    arrived = df[df["label"].notna() & df["scored"]].copy()
    if window == "rolling":
        arrived = arrived[arrived["arrived_hour"] > ctx.now - WINDOW_HOURS]
    out["n_outcomes"] = len(arrived)
    if arrived.empty:
        return out
    y = arrived["label"].astype(int).to_numpy() == 1
    flagged = arrived["pred"].astype(int).to_numpy() == 1
    p = arrived["prob_lt30"].to_numpy()
    overall = flagged[y].mean() if y.sum() else None
    out["overall"] = {"recall": overall, "positives": int(y.sum()), "n": len(arrived),
                      "calibration_ratio": float(p.mean() / y.mean()) if y.mean() else None}
    for col, label in GROUP_FIELDS.items():
        rows = []
        values = arrived[col].astype(str).to_numpy()
        for v in sorted(set(values)):
            m = values == v
            pos = int((y & m).sum())
            tp = int((y & m & flagged).sum())
            rec = tp / pos if pos else None
            gap = None if rec is None or overall is None else (rec - overall) * 100
            if pos < min_size:
                status = "too_small"
            elif gap <= -rules["fairness_pilot_red_gap_points"]:
                status = "red"
            elif gap <= -rules["fairness_flag_gap_points"]:
                status = "amber"
            else:
                status = "green"
            ratio = float(p[m].mean() / y[m].mean()) if y[m].mean() else None
            rows.append({"value": v, "label": display_value(col, v), "n": int(m.sum()), "positives": pos,
                         "recall": rec, "flag_rate": float(flagged[m].mean()) if m.sum() else None,
                         "recall_ci": wilson(tp, pos), "gap_points": gap, "status": status,
                         "calibration_ratio": ratio})
        out["groups"].append({"field": col, "label": label, "rows": rows})
    return clean(out)


def headline(db: Session, ctx: Ctx, site_id: int) -> dict:
    """Summary numbers for the global rollout view. No patient-level data."""
    m = monitoring(db, ctx, site_id, "cumulative", summary_only=True)
    recent = monitoring(db, ctx, site_id, "rolling", summary_only=True)  # drift and data quality: last 30 days
    by = {x["key"]: x for x in m["model"]}
    psi_red = [d["label"] for d in recent["drift"] if d["status"] == "red"]
    psi_amber = [d["label"] for d in recent["drift"] if d["status"] == "amber"]
    m["data_quality"], m["drift"] = recent["data_quality"], recent["drift"]
    return {"n_outcomes": m["n_outcomes"], "enough": m["enough"],
            "recall": by["recall"]["value"], "recall_status": by["recall"]["status"],
            "auc": by["auc"]["value"], "auc_status": by["auc"]["status"],
            "coverage_pct": m["coverage"]["pct"], "coverage_status": m["coverage"]["status"],
            "data_quality_status": m["data_quality"]["status"], "drift_red": psi_red, "drift_amber": psi_amber,
            "drift_status": "red" if psi_red else "amber" if psi_amber else (
                "na" if all(d["status"] == "na" for d in m["drift"]) else "green"),
            "feed_status": m["system"]["feed_status"], "latency_status": m["system"]["latency_status"]}


def site_name(db: Session, site_id: int | None) -> str:
    if site_id is None:
        return "All sites"
    s = db.get(Site, site_id)
    return s.name if s else "Unknown site"


MIN_POS = MIN_POSITIVES
