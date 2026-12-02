"""The targets in force and the validation gate.

Owner ruling, 1 Dec 2026: the app has two roles, the discharge nurse and the system administrator. The
go-live checklist was removed with the other roles. Owner ruling, 2 Dec 2026: the app carries one set of
project targets and the model is judged against those alone.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from .metrics import calibration, wilson
from .scoring.reference import metrics_for

# ---- targets in force ---------------------------------------------------------------------------
def approved_targets(db: Session, settings_data: dict) -> dict:
    """The project targets the traffic lights follow."""
    t = settings_data["targets"]["project"]
    return {"label": t["label"], "auc_min": t["auc_lt30_min"], "recall_min": t["recall_lt30_min"],
            "pct_flagged_max": t["pct_flagged_max"], "lift_min": t["lift_min"],
            "cv_gap_max": t["cv_macro_f1_gap_max"], "slope_range": list(t["calibration_slope_range"])}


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
    t = settings_data["targets"]["project"]
    rules = settings_data["rules"]
    slope = ref.calibration["slope"]
    lo, hi = t["calibration_slope_range"]
    cv_gap = None if ref.is_standin else abs(m["macro_f1"] - nb["cv_macro_f1"])
    gap = m["fairness_max_gap"]["gap_points"]
    block = rules["fairness_global_block_gap_points"]
    rows = [
        {"key": "auc_lt30", "measure": "<30 ROC-AUC", "value": m["auc_lt30"], "format": "num",
         "target": f"At least {t['auc_lt30_min']:.2f}", "met": m["auc_lt30"] >= t["auc_lt30_min"]},
        {"key": "recall_lt30", "measure": "<30 recall", "value": m["recall_lt30"], "format": "pct",
         "target": f"At least {t['recall_lt30_min']:.0%}", "met": m["recall_lt30"] >= t["recall_lt30_min"]},
        {"key": "pct_flagged", "measure": "Alert volume (share flagged)", "value": m["pct_flagged"] / 100,
         "format": "pct", "target": f"At most {t['pct_flagged_max']:g}%", "met": m["pct_flagged"] <= t["pct_flagged_max"]},
        {"key": "lift", "measure": "Lift over chance", "value": m["lift"], "format": "x",
         "target": f"At least {t['lift_min']:g}", "met": m["lift"] >= t["lift_min"]},
        {"key": "stability", "measure": "Test vs cross-validation Macro F1 gap", "value": cv_gap, "format": "num",
         "target": f"At most {t['cv_macro_f1_gap_max']:g}",
         "met": None if cv_gap is None else cv_gap <= t["cv_macro_f1_gap_max"],
         "note": "Not available for the current model build" if cv_gap is None else None},
        {"key": "calibration_slope", "measure": "Calibration slope", "value": slope, "format": "num",
         "target": f"Reported only (guide {lo:g} to {hi:g})", "met": None},
        {"key": "fairness", "measure": "Largest recall gap below overall (points)", "value": gap, "format": "pts",
         "target": f"At most {block:g}", "met": gap <= block, "note": m["fairness_max_gap"]["group"]},
    ]
    passes = all(r["met"] for r in rows if r["met"] is not None)
    if passes:
        headline = "PASS against the project targets."
    else:
        headline = "FAIL against the project targets at this weight. Operating outside the project targets."
    return {
        "weight": weight, "result": "pass" if passes else "fail", "headline": headline, "passes": passes,
        "measures": rows, "n": m["n"], "is_standin": ref.is_standin, "note": None,
    }


def wilson_pct(k: int, n: int):
    ci = wilson(k, n)
    return None if ci is None else (ci[0] * 100, ci[1] * 100)
