"""The model's results on the held-out test set at a given weight.

Owner ruling, 1 Dec 2026: the app has two roles, the discharge nurse and the system administrator. The
go-live checklist was removed with the other roles. Owner ruling, 2 Dec 2026: the app shows no project
targets. It reports the results and compares live outcomes with the test-set baseline.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .metrics import calibration, wilson
from .scoring.reference import metrics_for

# ---- held-out results ----------------------------------------------------------------------------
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


def results(ref: ReferenceData, settings_data: dict, weight: float) -> dict:
    """The main measures on the full held-out test set at one decision weight."""
    m = ref.at_weight(weight)
    nb = settings_data["notebook_test_results"]
    cv_gap = None if ref.is_standin else abs(m["macro_f1"] - nb["cv_macro_f1"])
    rows = [
        {"key": "auc_lt30", "measure": "ROC-AUC, early readmission", "value": m["auc_lt30"], "format": "num"},
        {"key": "recall_lt30", "measure": "Recall, early readmission", "value": m["recall_lt30"], "format": "pct"},
        {"key": "precision_lt30", "measure": "Precision, early readmission", "value": m["precision_lt30"], "format": "pct"},
        {"key": "pct_flagged", "measure": "Share flagged", "value": m["pct_flagged"] / 100, "format": "pct"},
        {"key": "lift", "measure": "Lift over chance", "value": m["lift"], "format": "x"},
        {"key": "stability", "measure": "Test vs cross-validation Macro F1 gap", "value": cv_gap, "format": "num",
         "note": "Not available for the current model build" if cv_gap is None else None},
        {"key": "calibration_slope", "measure": "Calibration slope", "value": ref.calibration["slope"], "format": "num"},
        {"key": "fairness", "measure": "Largest recall gap below overall", "value": m["fairness_max_gap"]["gap_points"],
         "format": "pts", "note": m["fairness_max_gap"]["group"]},
    ]
    return {"weight": weight, "measures": rows, "n": m["n"], "is_standin": ref.is_standin}


def wilson_pct(k: int, n: int):
    ci = wilson(k, n)
    return None if ci is None else (ci[0] * 100, ci[1] * 100)
