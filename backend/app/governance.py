"""The targets in force and the validation gate.

Owner ruling, 1 Dec 2026: the app has two roles, the discharge nurse and the system administrator. The
target change record workflow and the go-live checklist were removed with the other roles. The revised
targets from CR-001 are the targets in force. The original targets stay on screen beside them.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from .metrics import calibration, wilson
from .models import Site, TrainingResult, User
from .scoring.reference import metrics_for

ORIGINAL = {"auc_min": 0.75, "recall_min": 0.80, "slope_range": (0.8, 1.2)}
# Staff whose training counts at the pilot site
CLINICAL_ROLES = {"nurse"}


# ---- targets in force ---------------------------------------------------------------------------
def approved_targets(db: Session, settings_data: dict) -> dict:
    """The targets the traffic lights follow: the revised ones from CR-001."""
    t = settings_data["targets"]["revised_cr001"]
    return {"set": "revised", "cr": "CR-001", "label": "Revised targets (CR-001)",
            "auc_min": t["auc_lt30_min"], "recall_min": t["recall_lt30_min"],
            "pct_flagged_max": t["pct_flagged_max"], "lift_min": t["lift_min"],
            "cv_gap_max": t["cv_macro_f1_gap_max"]}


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
         "note": "Not available for the current model build" if cv_gap is None else None},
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
    elif revised_pass:
        headline, result = "PASS against revised targets (CR-001). Original targets not met.", "pass_revised"
    else:
        headline, result = ("FAIL against revised targets (CR-001) at the current weight. Original targets not met. "
                            "Operating outside approved targets."), "fail"
    return {
        "weight": weight, "result": result, "headline": headline, "passes": result != "fail",
        "cr_approved": True, "original_pass": original_pass, "revised_pass": revised_pass,
        "measures": rows, "n": m["n"], "is_standin": ref.is_standin,
        "note": None,
    }


# ---- training ------------------------------------------------------------------------------------
def training_status(db: Session, site_id: int, rules: dict) -> dict:
    """The site's own nurses and whether each has passed the training check."""
    if db.get(Site, site_id) is None:
        return {"source": "app users", "total": 0, "trained": 0, "pct": 0.0, "users": []}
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


def wilson_pct(k: int, n: int):
    ci = wilson(k, n)
    return None if ci is None else (ci[0] * 100, ci[1] * 100)
