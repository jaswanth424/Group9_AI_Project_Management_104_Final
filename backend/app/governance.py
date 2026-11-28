"""Approved targets, the validation gate, target change records and the pre-go-live checklist."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .metrics import calibration, wilson
from .models import AuditLog, ChangeRecord, ChecklistItem, Encounter, Prediction, Site, SiteReadiness, SiteStaff, TrainingResult, Unit, User
from .scoring.reference import metrics_for

# ---- change record CR-001 (plan Section 4.1) ----------------------------------------------------
CR001 = {
    "code": "CR-001",
    "title": "Revise model performance targets to fit the validated model",
    "summary": ("The original targets describe a tool that catches most early readmissions. This model cannot do "
                "that at a workable alert volume. The revised targets describe a more modest tool: one that helps "
                "staff point limited follow-up time at a group of patients with a higher than average risk. "
                "Unflagged patients still get normal discharge care."),
    "measures": [
        {"key": "auc_lt30", "measure": "<30 ROC-AUC", "original": "At least 0.75", "revised": "At least 0.65"},
        {"key": "recall_lt30", "measure": "<30 recall", "original": "At least 80%", "revised": "At least 45%"},
        {"key": "pct_flagged", "measure": "Alert volume", "original": "Limit to be agreed with clinicians",
         "revised": "At most 30% of discharges flagged"},
        {"key": "lift", "measure": "Lift over chance (new)", "original": "None",
         "revised": "Flagged patients readmitted early at 1.5 times the overall rate or more"},
        {"key": "stability", "measure": "Stability (new)", "original": "None",
         "revised": "Test Macro F1 within 0.02 of cross-validation"},
        {"key": "calibration_slope", "measure": "Calibration slope", "original": "0.8 to 1.2 as a go-live condition",
         "revised": "Measured and reported. Not a go-live condition while the score is shown only as a relative score"},
        {"key": "fairness", "measure": "Fairness gaps", "original": "Under 5 points target, above 10 blocks go-live",
         "revised": "Unchanged"},
    ],
    "reasons": [
        "It is the best setup the team found. The notebook compares logistic regression, LightGBM and CatBoost, each "
        "with three ways of handling class imbalance, across three feature tiers. The chosen LightGBM model was then "
        "tuned with Optuna.",
        "The result is stable. Cross-validation and held-out test results agree (Macro F1 0.433 against 0.432).",
        "The original bar was high for this kind of problem. A systematic review of 26 readmission risk models "
        "(Kansagara and others, JAMA, 2011) found that most performed poorly.",
        "The model still adds something. Flagged patients are readmitted early at about 1.7 times the overall rate.",
        "The data has limits no tuning can fix: US data from 1999 to 2008, no social factors, and no record of "
        "readmissions to other hospitals.",
    ],
    "safeguards": [
        "Fairness rules are not loosened.",
        "The score stays advisory, and the worklist states plainly that the model misses about half of early readmissions.",
        "The revised targets are provisional and are reviewed at CP6 (Week 25) against real pilot outcomes.",
        "The drift rule still applies: an AUROC drop of 0.03 or more from baseline triggers action.",
    ],
    "evidence": ("Held-out test results (20,075 encounters, weight 1.15): <30 recall 0.489, precision 0.193, "
                 "<30 AUC 0.66, 29.1% flagged, lift 1.68. Cross-validation Macro F1 0.433 against test 0.432. "
                 "Source: Diabetes_ModelValidation notebook."),
    "review_date": "CP6, Week 25",
}

ORIGINAL = {"auc_min": 0.75, "recall_min": 0.80, "slope_range": (0.8, 1.2)}

# ---- checklist (brief module M, plan Section 6 signer mapping) ----------------------------------
CHECKLIST = [
    # key, check, evidence on file (Lab 10 Section 8.2), app role that signs, signer named in Lab 10
    ("readiness", "Readiness", "Regional readiness report rated Ready", "clinical_lead", "Site lead"),
    ("privacy", "Privacy and legal", "Privacy impact assessment, data-sharing agreement, legal and regulatory memo",
     "privacy_officer", "Chief Privacy Officer or equivalent"),
    ("technical", "Technical", "Integration, response time, security and rollback tests passed", "mlops",
     "Site IT and security team"),
    ("validation", "Model", "Validation report and fairness analysis meet the approved targets", "clinical_lead",
     "Model Risk Committee"),
    ("silent", "Silent mode", "At least 99% of eligible discharges scored, thresholds still met", "data_scientist",
     "Clinical data science lead"),
    ("training", "Training", "All first-unit users trained, quiz score of at least 80%, at least 80% feel "
     "confident using the score", "clinical_lead", "Site clinical lead"),
    ("support", "Support", "Super-users named, help desk and Report a concern button working, pause process tested",
     "clinical_lead", "Site lead"),
    ("final", "Final approval", "All checks above complete", "pm_sponsor", "Global Steering Committee"),
]
CHECK_INFO = {k: {"check": c, "evidence_needed": e, "signer_role": r, "signer": s} for k, c, e, r, s in CHECKLIST}

# Lab 10 Section 3.1 readiness areas. Lab 10 rates the whole hospital; the app keeps a note per area and
# derives the overall rating from them.
READINESS_AREAS = ["Data Availability and Quality", "Healthcare Systems", "Clinical Workflows",
                   "Language and Accessibility", "Privacy and Regulatory Requirements",
                   "Infrastructure and Resources", "Model Suitability and Fairness", "Stakeholder Readiness"]
RATINGS = ["Ready", "Needs Improvement", "Not Ready"]
_A = READINESS_AREAS

# Simulated starting ratings for the fictional sites. Labelled as simulated on screen.
SEED_READINESS = {
    "CV": {a: "Ready" for a in _A},
    "MH": {**{a: "Ready" for a in _A}, _A[2]: "Needs Improvement", _A[7]: "Needs Improvement"},
    "PR": {**{a: "Ready" for a in _A}, _A[1]: "Needs Improvement", _A[5]: "Needs Improvement",
           _A[6]: "Needs Improvement"},
    "KU": {**{a: "Needs Improvement" for a in _A}, _A[4]: "Not Ready", _A[0]: "Not Ready", _A[3]: "Ready"},
}


def overall_rating(ratings: list[str]) -> str:
    if not ratings or "Not Ready" in ratings:
        return "Not Ready"
    return "Ready" if all(r == "Ready" for r in ratings) else "Needs Improvement"
SEED_STAFF = {"CV": 15, "MH": 18, "PR": 12, "KU": 20}  # Lab 8: about 15 pilot users at the pilot site
CLINICAL_ROLES = {"nurse", "physician", "case_manager", "clinical_lead"}


def seed_governance(db: Session) -> None:
    if db.scalars(select(ChangeRecord)).first() is None:
        db.add(ChangeRecord(**CR001, status="draft", comments=[]))
    sites = db.scalars(select(Site)).all()
    if db.scalars(select(ChecklistItem)).first() is None:
        for s in sites:
            db.add_all(ChecklistItem(site_id=s.id, key=k, position=i) for i, (k, *_r) in enumerate(CHECKLIST))
    if db.scalars(select(SiteReadiness)).first() is None:
        for s in sites:
            ratings = SEED_READINESS.get(s.code, {a: "Needs Improvement" for a in READINESS_AREAS})
            db.add_all(SiteReadiness(site_id=s.id, area=a, rating=ratings[a]) for a in READINESS_AREAS)
    if db.scalars(select(SiteStaff)).first() is None:
        db.add_all(SiteStaff(site_id=s.id, pilot_users=SEED_STAFF.get(s.code, 15), trained=0) for s in sites)
    db.commit()


def reset_governance(db: Session) -> None:
    """Used by demo starting points: change records back to draft, checklists unsigned, training cleared."""
    for cr in db.scalars(select(ChangeRecord)):
        db.delete(cr)
    for t in (ChecklistItem, SiteReadiness, SiteStaff, TrainingResult):
        for row in db.scalars(select(t)):
            db.delete(row)
    db.commit()
    seed_governance(db)


# ---- approved targets ---------------------------------------------------------------------------
def approved_record(db: Session) -> ChangeRecord | None:
    return db.scalars(select(ChangeRecord).where(ChangeRecord.code == "CR-001",
                                                 ChangeRecord.status == "approved")).first()


def approved_targets(db: Session, settings_data: dict) -> dict:
    """The targets the traffic lights follow: revised ones once CR-001 is approved, else the original."""
    if approved_record(db):
        t = settings_data["targets"]["revised_cr001"]
        return {"set": "revised", "cr": "CR-001", "label": "Revised targets (CR-001)",
                "auc_min": t["auc_lt30_min"], "recall_min": t["recall_lt30_min"],
                "pct_flagged_max": t["pct_flagged_max"], "lift_min": t["lift_min"],
                "cv_gap_max": t["cv_macro_f1_gap_max"]}
    t = settings_data["targets"]["original"]
    return {"set": "original", "cr": None, "label": "Original targets",
            "auc_min": t["auc_lt30_min"], "recall_min": t["recall_lt30_min"],
            "pct_flagged_max": None, "lift_min": None, "cv_gap_max": None}


# ---- validation gate ----------------------------------------------------------------------------
class ReferenceData:
    """The full held-out file scored once: probabilities, labels and the fields used for fairness."""

    def __init__(self, proba: np.ndarray, labels: np.ndarray, features: pd.DataFrame, is_standin: bool):
        self.proba, self.labels, self.is_standin = proba, labels, is_standin
        self.groups = features[["age", "gender", "race"]].astype(str).reset_index(drop=True)
        self._cache: dict[float, dict] = {}
        self.calibration = calibration((labels == 1).astype(int), proba[:, 1])

    def at_weight(self, w: float) -> dict:
        w = round(float(w), 4)
        if w not in self._cache:
            pred = (self.proba * np.array([1.0, w, 1.0])).argmax(axis=1)
            m = metrics_for(self.labels, self.proba, pred).as_dict()
            m["fairness_max_gap"] = self._max_gap(pred)
            self._cache[w] = m
        return self._cache[w]

    def _max_gap(self, pred: np.ndarray, min_size: int = 50) -> dict:
        pos = self.labels == 1
        overall = (pred[pos] == 1).mean()
        worst = {"gap_points": 0.0, "group": None}
        for col in ("age", "gender", "race"):
            for value, idx in self.groups.groupby(col).groups.items():
                idx = np.asarray(idx)
                gp = pos[idx]
                if gp.sum() < min_size:
                    continue
                gap = (overall - (pred[idx][gp] == 1).mean()) * 100
                if gap > worst["gap_points"]:
                    worst = {"gap_points": float(gap), "group": f"{col} {value}"}
        return worst


def gate(db: Session, ref: ReferenceData, settings_data: dict, weight: float) -> dict:
    """Validation gate (brief Section 6, plan Section 4.1), judged on the full held-out test set."""
    m = ref.at_weight(weight)
    nb = settings_data["notebook_test_results"]
    rev = settings_data["targets"]["revised_cr001"]
    rules = settings_data["rules"]
    approved = approved_record(db) is not None
    slope = ref.calibration["slope"]
    cv_gap = None if ref.is_standin else abs(m["macro_f1"] - nb["cv_macro_f1"])
    gap = m["fairness_max_gap"]["gap_points"]
    rows = [
        {"key": "auc_lt30", "measure": "<30 ROC-AUC", "value": m["auc_lt30"], "format": "num",
         "original": "At least 0.75", "met_original": m["auc_lt30"] >= ORIGINAL["auc_min"],
         "revised": "At least 0.65", "met_revised": m["auc_lt30"] >= rev["auc_lt30_min"]},
        {"key": "recall_lt30", "measure": "<30 recall", "value": m["recall_lt30"], "format": "pct",
         "original": "At least 80%", "met_original": m["recall_lt30"] >= ORIGINAL["recall_min"],
         "revised": "At least 45%", "met_revised": m["recall_lt30"] >= rev["recall_lt30_min"]},
        {"key": "pct_flagged", "measure": "Alert volume (share flagged)", "value": m["pct_flagged"] / 100,
         "format": "pct", "original": "Limit not yet agreed", "met_original": None,
         "revised": "At most 30%", "met_revised": m["pct_flagged"] <= rev["pct_flagged_max"]},
        {"key": "lift", "measure": "Lift over chance", "value": m["lift"], "format": "x",
         "original": "None", "met_original": None,
         "revised": "At least 1.5", "met_revised": m["lift"] >= rev["lift_min"]},
        {"key": "stability", "measure": "Test vs cross-validation Macro F1 gap", "value": cv_gap, "format": "num",
         "original": "None", "met_original": None, "revised": "At most 0.02",
         "met_revised": None if cv_gap is None else cv_gap <= rev["cv_macro_f1_gap_max"],
         "note": "Not available for the stand-in model" if cv_gap is None else None},
        {"key": "calibration_slope", "measure": "Calibration slope", "value": slope, "format": "num",
         "original": "0.8 to 1.2", "met_original": slope is not None and 0.8 <= slope <= 1.2,
         "revised": "Reported only", "met_revised": None},
        {"key": "fairness", "measure": "Largest recall gap below overall (points)", "value": gap, "format": "pts",
         "original": "Above 10 blocks go-live", "met_original": gap <= rules["fairness_global_block_gap_points"],
         "revised": "Unchanged", "met_revised": gap <= rules["fairness_global_block_gap_points"],
         "note": m["fairness_max_gap"]["group"]},
    ]
    original_pass = all(r["met_original"] for r in rows if r["met_original"] is not None)
    revised_pass = all(r["met_revised"] for r in rows if r["met_revised"] is not None)
    if original_pass:
        headline, result = "PASS against original targets.", "pass"
    elif approved and revised_pass:
        headline, result = "PASS against revised targets (CR-001). Original targets not met.", "pass_revised"
    elif approved:
        headline, result = ("FAIL against revised targets (CR-001) at the current weight. Original targets not met. "
                            "Operating outside approved targets."), "fail"
    else:
        headline, result = "FAIL against original targets.", "fail"
    return {
        "weight": weight, "result": result, "headline": headline, "passes": result != "fail",
        "cr_approved": approved, "original_pass": original_pass, "revised_pass": revised_pass,
        "measures": rows, "n": m["n"], "is_standin": ref.is_standin,
        "note": None if approved else "Revised targets are proposed in CR-001 and not yet approved.",
    }


# ---- checklist preconditions --------------------------------------------------------------------
def site_coverage(db: Session, site_id: int, run: int) -> dict:
    """Silent-run coverage: share of discharges at the site that were scored."""
    encs = db.execute(select(Encounter.id, Encounter.discharge_hour).where(
        Encounter.site_id == site_id, Encounter.run_number == run)).all()
    n = len(encs)
    scored = db.scalar(select(func.count(Prediction.id)).join(Encounter, Prediction.encounter_id == Encounter.id)
                       .where(Encounter.site_id == site_id, Encounter.run_number == run)) or 0
    days = len({h // 24 for _, h in encs})
    return {"eligible": n, "scored": scored, "pct": (scored / n * 100) if n else None, "days": days}


def training_status(db: Session, site_id: int, rules: dict) -> dict:
    """Pilot site: the app's own clinical users must pass. Other sites: simulated staff counts."""
    site = db.get(Site, site_id)
    if site.is_pilot:
        users = db.scalars(select(User).where(User.site_id == site_id, User.active.is_(True),
                                              User.role.in_(CLINICAL_ROLES))).all()
        passed = 0
        rows = []
        for u in users:
            best = db.scalars(select(TrainingResult).where(TrainingResult.user_id == u.id)
                              .order_by(TrainingResult.id.desc())).first()
            ok = bool(best and best.passed)
            passed += ok
            rows.append({"user": u.display_name, "role": u.role, "passed": ok,
                         "quiz_pct": best.quiz_pct if best else None,
                         "confidence_pct": best.confidence_pct if best else None})
        total = len(users)
        return {"source": "app users", "total": total, "trained": passed,
                "pct": passed / total * 100 if total else 0.0, "users": rows}
    staff = db.get(SiteStaff, site_id)
    total = staff.pilot_users if staff else 0
    trained = staff.trained if staff else 0
    return {"source": "simulated staff", "total": total, "trained": trained,
            "pct": trained / total * 100 if total else 0.0, "users": []}


def pause_tested(db: Session, site_id: int) -> bool:
    unit_ids = [u.id for u in db.scalars(select(Unit).where(Unit.site_id == site_id))]
    return db.scalars(select(AuditLog).where(AuditLog.action == "unit.resume",
                                             AuditLog.target.in_([f"unit {u}" for u in unit_ids]))).first() is not None


def precondition(db: Session, key: str, site_id: int, ctx: dict) -> tuple[bool, str]:
    """Whether a checklist item can be signed yet, and why not."""
    rules = ctx["settings"]["rules"]
    if key == "readiness":
        rows = db.scalars(select(SiteReadiness).where(SiteReadiness.site_id == site_id)).all()
        overall = overall_rating([r.rating for r in rows])
        open_areas = [r.area for r in rows if r.rating != "Ready"]
        return (overall == "Ready", "Site rated Ready" if overall == "Ready"
                else f"Site rated {overall}. Open areas: " + ", ".join(open_areas))
    if key == "validation":
        g = ctx["gate"]
        return (g["passes"], g["headline"])
    if key == "silent":
        cov = site_coverage(db, site_id, ctx["run"])
        need_days = rules.get("silent_min_days", 28)
        ok = cov["pct"] is not None and cov["pct"] >= rules["silent_coverage_min_pct"] and cov["days"] >= need_days
        pct = "no discharges yet" if cov["pct"] is None else f"{cov['pct']:.1f}% scored over {cov['days']} days"
        return ok, f"Needs at least {rules['silent_coverage_min_pct']}% coverage over {need_days} days. Now: {pct}"
    if key == "training":
        t = training_status(db, site_id, rules)
        ok = t["total"] > 0 and t["pct"] >= rules["training_coverage_min_pct"]
        return ok, f"{t['trained']} of {t['total']} pilot users trained ({t['pct']:.0f}%). Target 100%."
    if key == "support":
        ok = pause_tested(db, site_id)
        return ok, "Pause and resume tested at this site" if ok else "Pause has not been tested at this site yet"
    if key == "final":
        others = db.scalars(select(ChecklistItem).where(ChecklistItem.site_id == site_id,
                                                        ChecklistItem.key != "final")).all()
        missing = [CHECK_INFO[i.key]["check"] for i in others if i.signed_hour is None]
        return (not missing, "All other checks signed" if not missing else f"{len(missing)} checks still open")
    return True, "Evidence required"


def checklist(db: Session, site_id: int, ctx: dict) -> list[dict]:
    items = db.scalars(select(ChecklistItem).where(ChecklistItem.site_id == site_id)
                       .order_by(ChecklistItem.position)).all()
    out = []
    for i in items:
        ok, detail = precondition(db, i.key, site_id, ctx)
        out.append({"id": i.id, "key": i.key, **CHECK_INFO[i.key], "signed": i.signed_hour is not None,
                    "signed_by": i.signed_by_name, "signed_hour": i.signed_hour, "evidence": i.evidence,
                    "ready": ok, "detail": detail})
    return out


def checklist_complete(db: Session, site_id: int) -> bool:
    items = db.scalars(select(ChecklistItem).where(ChecklistItem.site_id == site_id)).all()
    return bool(items) and all(i.signed_hour is not None for i in items)


def wilson_pct(k: int, n: int):
    ci = wilson(k, n)
    return None if ci is None else (ci[0] * 100, ci[1] * 100)
