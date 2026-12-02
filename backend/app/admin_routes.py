"""Admin console (plan Section 7.3): threshold, rules, units, simulation, clinical options, users, reports."""

from __future__ import annotations

import csv
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import governance, monitoring as mon, settings_svc
from .audit import log_action
from .auth.deps import get_db, require, require_any
from .auth.passwords import hash_password
from .auth.permissions import ROLE_LABELS, SITE_BOUND, Permission, Role, has, role_label
from .common import ctx, now, site_names
from .metrics import calibration, model_measures
from .models import AuditLog, Concern, SettingsVersion, Site, Unit, User
from .oversight_routes import whatif_point

P = Permission
router = APIRouter(prefix="/api/admin", tags=["admin"])
ACCOUNTS_FILE = Path(__file__).with_name("seed_accounts.json")
EDITABLE_RULES = {
    "response_time_p95_seconds", "missing_inputs_max_pct", "missing_inputs_rise_alert_points",
    "silent_coverage_min_pct", "silent_min_days", "fairness_flag_gap_points", "fairness_pilot_red_gap_points",
    "fairness_global_target_gap_points", "fairness_global_block_gap_points", "min_group_size",
    "auroc_drop_trigger", "psi_max", "feed_failure_high_hours", "override_rate_change_points",
    "privacy_pause_hours", "critical_response_hours", "concern_triage_business_days",
    "concern_answer_business_days", "training_quiz_min_pct", "training_confidence_min_pct",
    "training_coverage_min_pct", "alert_volume_tolerance_points", "over_reliance_agree_pct",
}


def _hour(db: Session) -> int:
    return now(db)[0]


def _new_version(db: Session, user: User, changes: dict, reason: str, approval_ref: str | None = None):
    try:
        v = settings_svc.create_version(db, user.id, changes, reason, approval_ref, sim_hour=_hour(db))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return v


# ---- decision threshold -------------------------------------------------------------------------
@router.get("/threshold")
def threshold(request: Request, weight: float | None = Query(None, ge=1.0, le=2.0), db: Session = Depends(get_db),
              _user: User = Depends(require(P.threshold_change))):
    c = ctx(db, request)
    preview = whatif_point(db, request, weight if weight is not None else c.weight)
    preview["current"] = whatif_point(db, request, c.weight)
    preview["gate_at_weight"] = governance.gate(db, c.ref, c.settings, preview["weight"])
    history = [{"version": v.id, "weight": v.data["decision_weights"][1], "reason": v.reason,
                "approval_ref": v.approval_ref, "hour": v.created_hour, "changes": v.changes,
                "by": (db.get(User, v.user_id).display_name if v.user_id else "System")}
               for v in db.scalars(select(SettingsVersion).order_by(SettingsVersion.id.desc()))]
    preview["history"] = history
    preview["bundle_weight"] = float(request.app.state.bundle.decision_weights[1])
    return preview


class ThresholdBody(BaseModel):
    weight: float = Field(ge=1.0, le=2.0)
    reason: str = Field(min_length=3, max_length=500)
    approval_ref: str | None = Field(default=None, max_length=120)


@router.post("/threshold")
def set_threshold(body: ThresholdBody, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(require(P.threshold_change))):
    c = ctx(db, request)
    w = round(body.weight, 2)
    if abs(w - c.weight) < 1e-9:
        raise HTTPException(409, "That is already the live weight.")
    point = whatif_point(db, request, w)
    v = _new_version(db, user, {"decision_weights": [1.0, w, 1.0]}, body.reason, body.approval_ref)
    log_action(db, user, "threshold.change", f"settings v{v.id}",
               {"from": c.weight, "to": w, "reason": body.reason, "approval_ref": body.approval_ref,
                "within_approved_targets": point["within_approved_targets"]})
    return {"version": v.id, "weight": w, "within_approved_targets": point["within_approved_targets"]}


class RollbackBody(BaseModel):
    version: int
    reason: str = Field(min_length=3, max_length=500)


@router.post("/settings/rollback")
def rollback(body: RollbackBody, db: Session = Depends(get_db),
             user: User = Depends(require_any(P.threshold_change, P.rules_edit))):
    try:
        v = settings_svc.restore_version(db, user.id, body.version, body.reason, sim_hour=_hour(db))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    log_action(db, user, "settings.rollback", f"settings v{v.id}",
               {"to_version": body.version, "weight": v.data["decision_weights"][1], "reason": body.reason})
    return {"version": v.id, "weight": v.data["decision_weights"][1]}


class ReasonBody(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


@router.post("/settings/reset-defaults")
def reset_defaults(body: ReasonBody, db: Session = Depends(get_db), user: User = Depends(require(P.rules_edit))):
    v = settings_svc.reset_to_defaults(db, user.id, body.reason, sim_hour=_hour(db))
    log_action(db, user, "settings.reset_defaults", f"settings v{v.id}", {"reason": body.reason})
    return {"version": v.id}


# ---- settings sections --------------------------------------------------------------------------
@router.get("/settings")
def current_settings(db: Session = Depends(get_db),
                     _user: User = Depends(require_any(P.rules_edit, P.sim_control, P.clinical_options_edit))):
    sv = settings_svc.get_active(db)
    return {"version": sv.id, "data": sv.data, "editable_rules": sorted(EDITABLE_RULES)}


class RulesBody(BaseModel):
    changes: dict[str, float]
    reason: str = Field(min_length=3, max_length=500)


@router.post("/rules")
def set_rules(body: RulesBody, db: Session = Depends(get_db), user: User = Depends(require(P.rules_edit))):
    bad = [k for k in body.changes if k not in EDITABLE_RULES]
    if bad:
        raise HTTPException(422, "These cannot be edited here: " + ", ".join(bad) +
                            ". Project targets change only through an approved change record.")
    if any(v < 0 for v in body.changes.values()):
        raise HTTPException(422, "Values cannot be negative.")
    v = _new_version(db, user, {"rules": body.changes}, body.reason)
    log_action(db, user, "rules.change", f"settings v{v.id}", {"changes": body.changes, "reason": body.reason})
    return {"version": v.id}


class SimSettingsBody(BaseModel):
    discharges_per_unit_per_day: int | None = Field(default=None, ge=1, le=60)
    auto_reviewer_enabled: bool | None = None
    agree_rate: float | None = Field(default=None, ge=0, le=1)
    delay_hours: int | None = Field(default=None, ge=1, le=72)
    reason: str = Field(min_length=3, max_length=500)


@router.post("/simulation")
def set_simulation(body: SimSettingsBody, db: Session = Depends(get_db), user: User = Depends(require(P.sim_control))):
    changes: dict = {}
    if body.discharges_per_unit_per_day is not None:
        changes["discharges_per_unit_per_day"] = body.discharges_per_unit_per_day
    auto = {k: v for k, v in (("enabled", body.auto_reviewer_enabled), ("agree_rate", body.agree_rate),
                              ("delay_hours", body.delay_hours)) if v is not None}
    if auto:
        changes["auto_reviewer"] = auto
    v = _new_version(db, user, {"simulation": changes}, body.reason) if changes else None
    if v is None:
        raise HTTPException(422, "No changes given.")
    log_action(db, user, "simulation.settings", f"settings v{v.id}", {"changes": changes, "reason": body.reason})
    return {"version": v.id}


class ClinicalBody(BaseModel):
    follow_up_types: list[str] = Field(min_length=1)
    disagree_reasons: list[str] = Field(min_length=1)
    reason: str = Field(min_length=3, max_length=500)


@router.post("/clinical-options")
def set_clinical(body: ClinicalBody, db: Session = Depends(get_db),
                 user: User = Depends(require(P.clinical_options_edit))):
    fu = [x.strip() for x in body.follow_up_types if x.strip()]
    dr = [x.strip() for x in body.disagree_reasons if x.strip()]
    if "Other" not in dr:
        dr.append("Other")
    v = _new_version(db, user, {"clinical": {"follow_up_types": fu, "disagree_reasons": dr}}, body.reason)
    log_action(db, user, "clinical_options.change", f"settings v{v.id}",
               {"follow_up_types": fu, "disagree_reasons": dr, "reason": body.reason})
    return {"version": v.id}


class UnitBody(BaseModel):
    follow_up_capacity: int | None = Field(default=None, ge=0, le=100)
    # Starts or stops the simulated discharge feed at a site (this used to be on the rollout page)
    feed_active: bool | None = None
    reason: str = Field(min_length=3, max_length=500)


@router.post("/units/{unit_id}")
def set_unit(unit_id: int, body: UnitBody, db: Session = Depends(get_db), user: User = Depends(require(P.sites_manage))):
    unit = db.get(Unit, unit_id)
    if unit is None:
        raise HTTPException(404, "No such unit")
    if body.follow_up_capacity is not None:
        old = unit.follow_up_capacity
        unit.follow_up_capacity = body.follow_up_capacity
        log_action(db, user, "unit.capacity", f"unit {unit_id}",
                   {"from": old, "to": body.follow_up_capacity, "reason": body.reason}, commit=False)
    if body.feed_active is not None and body.feed_active != unit.feed_active:
        unit.feed_active = body.feed_active
        log_action(db, user, "site.update", f"site {unit.site_id}",
                   {"feed_active": body.feed_active, "reason": body.reason}, commit=False)
    db.commit()
    return {"ok": True}


# ---- users and roles ----------------------------------------------------------------------------
def _user_dict(u: User, names: dict[int, str]) -> dict:
    return {"id": u.id, "username": u.username, "display_name": u.display_name, "role": u.role,
            "role_label": role_label(u.role), "site_id": u.site_id, "site": names.get(u.site_id),
            "active": u.active}


@router.get("/users")
def users(db: Session = Depends(get_db), _user: User = Depends(require(P.users_manage))):
    names = site_names(db)
    return {"users": [_user_dict(u, names) for u in db.scalars(select(User).order_by(User.id))],
            "roles": [{"role": r.value, "label": ROLE_LABELS[r], "site_bound": r in SITE_BOUND} for r in Role],
            "sites": [{"id": k, "name": v} for k, v in names.items()]}


class NewUserBody(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern=r"^[a-z0-9_.-]+$")
    display_name: str = Field(min_length=2, max_length=120)
    role: str
    site_id: int | None = None


def _check_role_site(db: Session, role: str, site_id: int | None) -> None:
    try:
        r = Role(role)
    except ValueError as exc:
        raise HTTPException(422, "Unknown role") from exc
    if r in SITE_BOUND and (site_id is None or db.get(Site, site_id) is None):
        raise HTTPException(422, f"A {ROLE_LABELS[r]} must belong to a site.")


def _demo_password() -> str:
    import os
    return os.environ.get("RSIM_DEMO_PASSWORD") or json.loads(ACCOUNTS_FILE.read_text())["demo_password"]


@router.post("/users")
def create_user(body: NewUserBody, db: Session = Depends(get_db), user: User = Depends(require(P.users_manage))):
    _check_role_site(db, body.role, body.site_id)
    if db.scalars(select(User).where(User.username == body.username)).first():
        raise HTTPException(409, "That username is taken.")
    u = User(username=body.username, display_name=body.display_name.strip(), role=body.role,
             site_id=body.site_id if Role(body.role) in SITE_BOUND else None,
             password_hash=hash_password(_demo_password()))
    db.add(u)
    db.flush()
    log_action(db, user, "user.create", u.username, {"role": u.role, "site_id": u.site_id}, commit=False)
    db.commit()
    return _user_dict(u, site_names(db))


class UpdateUserBody(BaseModel):
    role: str | None = None
    site_id: int | None = None
    active: bool | None = None
    display_name: str | None = Field(default=None, min_length=2, max_length=120)


@router.post("/users/{user_id}")
def update_user(user_id: int, body: UpdateUserBody, db: Session = Depends(get_db),
                user: User = Depends(require(P.users_manage))):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "No such user")
    role = body.role or u.role
    site_id = body.site_id if body.site_id is not None else u.site_id
    _check_role_site(db, role, site_id)
    if u.id == user.id and (body.active is False or (body.role and body.role != u.role)):
        raise HTTPException(409, "You cannot disable yourself or change your own role.")
    before = _user_dict(u, {})
    u.role, u.site_id = role, site_id if Role(role) in SITE_BOUND else None
    if body.active is not None:
        u.active = body.active
    if body.display_name:
        u.display_name = body.display_name.strip()
    log_action(db, user, "user.update", u.username,
               {"before": {k: before[k] for k in ("role", "site_id", "active")},
                "after": {"role": u.role, "site_id": u.site_id, "active": u.active}}, commit=False)
    db.commit()
    return _user_dict(u, site_names(db))


@router.post("/users/{user_id}/reset-password")
def reset_password(user_id: int, db: Session = Depends(get_db), user: User = Depends(require(P.users_manage))):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "No such user")
    u.password_hash = hash_password(_demo_password())
    log_action(db, user, "user.reset_password", u.username, commit=False)
    db.commit()
    return {"ok": True, "message": "Password reset to the demo password."}


# ---- reports ------------------------------------------------------------------------------------
def _csv(rows: list[dict], name: str) -> Response:
    buf = io.StringIO()
    if rows:
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})


def _period(db: Session, from_day: int | None, to_day: int | None) -> tuple[int, int]:
    hour = _hour(db)
    lo = 0 if from_day is None else from_day * 24
    hi = hour if to_day is None else min(hour, (to_day + 1) * 24 - 1)
    if hi < lo:
        raise HTTPException(422, "The end of the period is before its start.")
    return lo, hi


@router.get("/reports/performance")
def performance_report(request: Request, site_id: int | None = None, from_day: int | None = None,
                       to_day: int | None = None, format: str = "json", db: Session = Depends(get_db),
                       user: User = Depends(require(P.reports_performance))):
    c = ctx(db, request)
    lo, hi = _period(db, from_day, to_day)
    df = mon.encounter_frame(db, c.run, site_id)
    if not df.empty:
        df = df[(df["discharge_hour"] >= lo) & (df["discharge_hour"] <= hi)]
    arrived = df[df["label"].notna() & df["scored"]] if not df.empty else df
    mm = model_measures(arrived.assign(label=arrived["label"].astype(int)) if not arrived.empty else arrived)
    base = c.ref.at_weight(c.weight)
    t = c.targets
    full = has(user.role, P.reports_performance)
    rows = [
        {"measure": "<30 recall", "value": mm.get("recall"), "original_target": "At least 80%",
         "approved_target": f"At least {t['recall_min']:.0%}", "baseline": base["recall_lt30"]},
        {"measure": "<30 precision", "value": mm.get("precision"), "original_target": "None set",
         "approved_target": "None set", "baseline": base["precision_lt30"]},
        {"measure": "<30 ROC-AUC", "value": mm.get("auc"), "original_target": "At least 0.75",
         "approved_target": f"At least {t['auc_min']:.2f}", "baseline": base["auc_lt30"]},
        {"measure": "Share flagged (%)", "value": mm.get("pct_flagged"), "original_target": "Not agreed",
         "approved_target": f"At most {t['pct_flagged_max']}%" if t["pct_flagged_max"] else "Not agreed",
         "baseline": base["pct_flagged"]},
        {"measure": "Lift over chance", "value": mm.get("lift"), "original_target": "None",
         "approved_target": f"At least {t['lift_min']}" if t["lift_min"] else "None", "baseline": base["lift"]},
        {"measure": "Macro F1", "value": mm.get("macro_f1"), "original_target": "None", "approved_target": "None",
         "baseline": base["macro_f1"]},
    ]
    out = {"site": mon.site_name(db, site_id), "site_id": site_id, "from_hour": lo, "to_hour": hi,
           "n_discharges": len(df), "n_outcomes": mm["n"], "positives": mm["positives"], "enough": mm.get("enough"),
           "targets_label": t["label"], "measures": rows, "summary_only": not full,
           "wording": ("Original targets not met. " + ("Judged against revised targets (CR-001)."
                                                     if t["set"] == "revised" else "Revised targets not yet approved.")),
           "model_version": request.app.state.bundle.model_version, "weight": c.weight,
           "is_standin": c.ref.is_standin}
    if full:
        out["confusion"] = mm.get("confusion")
        y = (arrived["label"].astype(int) == 1).astype(int).to_numpy() if not arrived.empty else np.array([])
        cal = calibration(y, arrived["prob_lt30"].to_numpy() if not arrived.empty else np.array([]))
        out["calibration"] = {"slope": cal["slope"], "bins": cal["bins"]}
        out["fairness"] = mon.fairness(db, c, site_id, "cumulative", frame=df)["groups"] if not df.empty else []
        recent = df
        qd = mon._quality_and_drift(recent, c, c.settings["rules"], False) if not recent.empty else {
            "drift": [], "data_quality": {"fields": []}}
        out["drift"] = qd["drift"]
        out["data_quality"] = qd["data_quality"]
    log_action(db, user, "report.performance" if format != "csv" else "report.export",
               out["site"], {"from_hour": lo, "to_hour": hi, "format": format})
    if format == "csv":
        csv_rows = [{"section": "model", **r} for r in rows]
        for g in out.get("fairness", []):
            for r in g["rows"]:
                csv_rows.append({"section": f"fairness {g['field']}", "measure": r["value"], "value": r["recall"],
                                 "original_target": "", "approved_target": r["status"], "baseline": r["gap_points"]})
        for d in out.get("drift", []):
            csv_rows.append({"section": "drift PSI", "measure": d["field"], "value": d["psi"], "original_target": "",
                             "approved_target": d["status"], "baseline": ""})
        return _csv(csv_rows, "performance_report")
    return out


@router.get("/reports/usage")
def usage_report(request: Request, from_day: int | None = None, to_day: int | None = None, format: str = "json",
                 db: Session = Depends(get_db), user: User = Depends(require(P.reports_usage))):
    c = ctx(db, request)
    lo, hi = _period(db, from_day, to_day)
    logs = db.scalars(select(AuditLog).where(AuditLog.run_number == c.run, AuditLog.sim_hour >= lo,
                                             AuditLog.sim_hour <= hi)).all()
    by_role: dict[str, dict] = {}
    for a in logs:
        if a.role == "system":
            continue
        r = by_role.setdefault(a.role, {"role": a.role, "role_label": role_label(a.role),
                                        "sign_ins": 0, "users": set(), "actions": 0, "score_views": 0})
        r["actions"] += 1
        r["users"].add(a.user_id)
        if a.action == "auth.login":
            r["sign_ins"] += 1
        if a.action == "score.view":
            r["score_views"] += 1
    roles = [{**r, "active_users": len(r.pop("users"))} for r in by_role.values()]
    rv = mon.review_frame(db, c.run)
    if not rv.empty:
        rv = rv[(rv["created_hour"] >= lo) & (rv["created_hour"] <= hi)]
    per_day = []
    if not rv.empty:
        rv = rv.assign(day=rv["created_hour"] // 24)
        for day, g in rv.groupby("day"):
            per_day.append({"day": int(day), "reviews": len(g), "by_staff": int((~g["simulated"]).sum()),
                            "simulated": int(g["simulated"].sum()),
                            "disagree": int((g["decision"] == "disagree").sum())})
    delays = (rv["created_hour"] - rv["scored_hour"]).to_numpy() if not rv.empty else np.array([])
    fu = rv[rv["follow_up_type"].notna() & rv["removed_hour"].isna()] if not rv.empty else rv
    concerns = db.scalars(select(Concern).where(Concern.run_number == c.run, Concern.created_hour >= lo,
                                                Concern.created_hour <= hi)).all()
    cats: dict[str, dict] = {}
    for x in concerns:
        d = cats.setdefault(x.category, {"category": x.category, "count": 0, "triaged_on_time": 0, "answered_on_time": 0})
        d["count"] += 1
        d["triaged_on_time"] += int(x.triaged_hour is not None and x.triaged_hour <= x.created_hour + 24)
        d["answered_on_time"] += int(x.answered_hour is not None and x.answered_hour <= x.created_hour + 120)
    versions = db.scalars(select(SettingsVersion).where(SettingsVersion.created_hour >= lo,
                                                        SettingsVersion.created_hour <= hi,
                                                        SettingsVersion.id > 1)).all()
    out = {
        "from_hour": lo, "to_hour": hi, "roles": roles, "reviews_per_day": per_day,
        "reviews_total": len(rv), "reviews_by_staff": int((~rv["simulated"]).sum()) if not rv.empty else 0,
        "median_hours_to_review": float(np.median(delays)) if len(delays) else None,
        "p90_hours_to_review": float(np.percentile(delays, 90)) if len(delays) else None,
        "override_rate": float((rv["decision"] == "disagree").mean() * 100) if not rv.empty else None,
        "disagree_reasons": rv[rv["decision"] == "disagree"]["disagree_reason"].value_counts().to_dict()
        if not rv.empty else {},
        "follow_ups": len(fu), "follow_ups_done": int((fu["follow_up_done_hour"] <= c.now).sum()) if len(fu) else 0,
        "concerns": list(cats.values()),
        "settings_changes": [{"version": v.id, "reason": v.reason, "hour": v.created_hour, "changes": v.changes}
                             for v in versions],
        "summary_only": not has(user.role, P.reports_usage),
    }
    if out["summary_only"]:
        out["settings_changes"] = len(versions)
        out["reviews_per_day"] = []
    log_action(db, user, "report.usage" if format != "csv" else "report.export", "usage",
               {"from_hour": lo, "to_hour": hi, "format": format})
    if format == "csv":
        rows = [{"section": "role", "item": r["role_label"], "value": r["active_users"],
                 "extra": f"sign-ins {r['sign_ins']}, score views {r['score_views']}"} for r in roles]
        rows += [{"section": "reviews", "item": f"day {d['day']}", "value": d["reviews"],
                  "extra": f"staff {d['by_staff']}, simulated {d['simulated']}, disagree {d['disagree']}"}
                 for d in per_day]
        rows += [{"section": "disagree reason", "item": k, "value": v, "extra": ""}
                 for k, v in out["disagree_reasons"].items()]
        rows += [{"section": "concerns", "item": d["category"], "value": d["count"],
                  "extra": f"triaged on time {d['triaged_on_time']}, answered on time {d['answered_on_time']}"}
                 for d in out["concerns"]]
        return _csv(rows, "usage_report")
    return out


# ---- load test ----------------------------------------------------------------------------------
@router.post("/load-test")
def load_test(request: Request, db: Session = Depends(get_db), user: User = Depends(require(P.sim_control))):
    """50 scoring requests at once (Labs 5, 9, 10: 95% within 10 seconds with 50 users)."""
    scorer, holdout = request.app.state.scorer, request.app.state.holdout
    rules = settings_svc.get_active(db).data["rules"]
    users_n = int(rules["response_time_concurrent_users"])
    weights = settings_svc.decision_weights(settings_svc.get_active(db))
    rng = np.random.default_rng(int(time.time()))
    rows = rng.choice(len(holdout), users_n, replace=False)

    def one(r):
        t0 = time.perf_counter()
        scorer.score(holdout.rows([int(r)]), weights)
        return (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=users_n) as pool:
        times = list(pool.map(one, rows))
    total = (time.perf_counter() - t0) * 1000
    limit = rules["response_time_p95_seconds"] * 1000
    result = {"users": users_n, "p95_ms": float(np.percentile(times, 95)), "max_ms": float(max(times)),
              "mean_ms": float(np.mean(times)), "wall_ms": total, "limit_ms": limit,
              "passed": float(np.percentile(times, 95)) <= limit, "hour": _hour(db)}
    request.app.state.load_test = result
    log_action(db, user, "load_test.run", "scoring service", result)
    return result
