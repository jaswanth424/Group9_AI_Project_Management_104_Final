"""Monitoring maths (brief modules G and H). Only outcomes that have arrived are used for model measures."""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, roc_auc_score

warnings.filterwarnings("ignore", message="Unknown solver options")

MISSING_TOKENS ={"Unknown", "Missing", "?", "", "nan", "None"}
NUMERIC_FIELDS = {"time_in_hospital", "num_lab_procedures", "num_procedures", "num_medications",
                  "number_outpatient", "number_emergency", "number_inpatient", "number_diagnoses",
                  "n_drugs_prescribed", "n_drugs_changed"}
# Fields where the source data can say "not recorded"
QUALITY_FIELDS = ["race", "admission_type", "discharge_disposition", "admission_source",
                  "diag_1_category", "diag_2_category", "diag_3_category"]
WINDOW_HOURS = 720
MIN_OUTCOMES = 50
MIN_POSITIVES = 10


def clean(obj):
    """Turn numpy scalars and tuples into plain Python values so they can be sent as JSON."""
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        v = float(obj)
        return None if math.isnan(v) else v
    if isinstance(obj, float) and math.isnan(obj):
        return None
    return obj


# ---- small statistics ---------------------------------------------------------------------------
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n <= 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def auc_with_ci(y: np.ndarray, p: np.ndarray) -> tuple[float | None, tuple[float, float] | None]:
    """ROC AUC with the Hanley and McNeil (1982) standard error."""
    n1, n0 = int(y.sum()), int((1 - y).sum())
    if n1 == 0 or n0 == 0:
        return None, None
    a = float(roc_auc_score(y, p))
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    se = math.sqrt(max(0.0, (a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n0 - 1) * (q2 - a * a)) / (n1 * n0)))
    return a, (max(0.0, a - 1.96 * se), min(1.0, a + 1.96 * se))


def calibration(y: np.ndarray, p: np.ndarray, bins: int = 10) -> dict:
    """Reliability bins and the slope of a logistic fit of the outcome on logit(p)."""
    out: dict = {"bins": [], "slope": None, "intercept": None, "mean_predicted": None, "observed": None}
    if len(y) == 0:
        return out
    out["mean_predicted"], out["observed"] = float(p.mean()), float(y.mean())
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    for b in range(bins):
        m = idx == b
        if m.sum():
            out["bins"].append({"lo": float(edges[b]), "hi": float(edges[b + 1]), "n": int(m.sum()),
                                "mean_predicted": float(p[m].mean()), "observed": float(y[m].mean())})
    if 0 < y.sum() < len(y):
        x = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6))).reshape(-1, 1)
        fit = LogisticRegression(penalty=None, max_iter=1000).fit(x, y)
        out["slope"], out["intercept"] = float(fit.coef_[0, 0]), float(fit.intercept_[0])
    return out


def is_missing(series: pd.Series) -> pd.Series:
    return series.isna() | series.astype(str).isin(MISSING_TOKENS)


# ---- drift baseline -----------------------------------------------------------------------------
@dataclass
class Baseline:
    """Training-set distributions used for PSI and the missing-data comparison."""
    specs: dict[str, dict]
    missing_pct: dict[str, float]

    @classmethod
    def from_frame(cls, df: pd.DataFrame, fields: list[str]) -> "Baseline":
        specs = {}
        for f in fields:
            if f not in df.columns:
                continue
            col = df[f]
            if f in NUMERIC_FIELDS:
                values = pd.to_numeric(col, errors="coerce").dropna().to_numpy()
                edges = np.unique(np.quantile(values, np.linspace(0, 1, 11)))
                inner = edges[1:-1]
                counts = np.bincount(np.digitize(values, inner, right=True), minlength=len(inner) + 1)
                specs[f] = {"kind": "numeric", "edges": inner.tolist(), "expected": (counts / counts.sum()).tolist()}
            else:
                share = col.astype(str).value_counts(normalize=True)
                specs[f] = {"kind": "categorical", "categories": share.index.tolist(), "expected": share.tolist()}
        missing = {f: float(is_missing(df[f]).mean() * 100) for f in QUALITY_FIELDS if f in df.columns}
        return cls(specs=specs, missing_pct=missing)

    def psi(self, field: str, values: pd.Series) -> float | None:
        spec = self.specs.get(field)
        if spec is None or len(values) == 0:
            return None
        eps = 1e-4
        expected = np.asarray(spec["expected"], dtype=float)
        if spec["kind"] == "numeric":
            v = pd.to_numeric(values, errors="coerce").dropna().to_numpy()
            if len(v) == 0:
                return None
            counts = np.bincount(np.digitize(v, spec["edges"], right=True), minlength=len(expected))
            actual = counts / counts.sum()
        else:
            share = values.astype(str).value_counts(normalize=True)
            actual = np.array([share.get(c, 0.0) for c in spec["categories"]])
            other = 1 - actual.sum()  # categories never seen in training
            if other > eps:
                expected = np.append(expected, 0.0)
                actual = np.append(actual, other)
        e, a = np.clip(expected, eps, None), np.clip(actual, eps, None)
        return float(np.sum((a - e) * np.log(a / e)))


# ---- traffic lights -----------------------------------------------------------------------------
def judge(value: float | None, ci: tuple[float, float] | None, *, minimum: float | None = None,
          maximum: float | None = None) -> str:
    """Green on target. Amber when the value misses but its range still reaches the target.
    Red only when the whole range is outside (plan Section 4.1, small numbers)."""
    if value is None:
        return "na"
    lo, hi = ci if ci else (value, value)
    if minimum is not None:
        if value >= minimum:
            return "green"
        return "amber" if hi >= minimum else "red"
    if maximum is not None:
        if value <= maximum:
            return "green"
        return "amber" if lo <= maximum else "red"
    return "na"


# ---- model measures on a set of arrived outcomes ------------------------------------------------
def model_measures(df: pd.DataFrame) -> dict:
    """df needs label, pred, prob_no, prob_lt30, prob_gt30."""
    n = len(df)
    out = {"n": n, "positives": 0, "enough": False}
    if n == 0:
        return out
    y = df["label"].to_numpy().astype(int)
    pred = df["pred"].to_numpy().astype(int)
    p = df["prob_lt30"].to_numpy()
    pos, flagged = y == 1, pred == 1
    tp = int((pos & flagged).sum())
    out.update({
        "positives": int(pos.sum()),
        "flagged": int(flagged.sum()),
        "enough": n >= MIN_OUTCOMES and pos.sum() >= MIN_POSITIVES,
        "recall": tp / pos.sum() if pos.sum() else None,
        "recall_ci": wilson(tp, int(pos.sum())),
        "precision": tp / flagged.sum() if flagged.sum() else None,
        "precision_ci": wilson(tp, int(flagged.sum())),
        "pct_flagged": float(flagged.mean() * 100),
        "pct_flagged_ci": tuple(x * 100 for x in wilson(int(flagged.sum()), n)),
        "prevalence": float(pos.mean()),
        "macro_f1": float(f1_score(y, pred, labels=[0, 1, 2], average="macro", zero_division=0)),
        "confusion": [[int(((y == a) & (pred == b)).sum()) for b in range(3)] for a in range(3)],
        "missed_as_gt30": int((pos & (pred == 2)).sum()),
        "missed_as_no": int((pos & (pred == 0)).sum()),
    })
    out["auc"], out["auc_ci"] = auc_with_ci(pos.astype(int), p)
    prec, prev = out["precision"], out["prevalence"]
    out["lift"] = prec / prev if prec is not None and prev else None
    pci = out["precision_ci"]
    out["lift_ci"] = (pci[0] / prev, pci[1] / prev) if pci and prev else None
    return out


def rolling_trend(df: pd.DataFrame, now_hour: int, points: int = 90) -> list[dict]:
    """Rolling 30-day recall, precision, share flagged and AUC, one point per day."""
    if df.empty:
        return []
    arrived = df["arrived_hour"].to_numpy()
    last_day = now_hour // 24
    first_day = int(arrived.min() // 24)
    days = list(range(first_day, last_day + 1))
    step = max(1, math.ceil(len(days) / points))
    out = []
    for d in days[::step] + ([last_day] if (len(days) - 1) % step else []):
        end = min((d + 1) * 24 - 1, now_hour)
        m = (arrived > end - WINDOW_HOURS) & (arrived <= end)
        if m.sum() < 10:
            continue
        res = model_measures(df[m])
        out.append({"day": d, "n": res["n"], "recall": res.get("recall"), "precision": res.get("precision"),
                    "pct_flagged": res.get("pct_flagged"), "auc": res.get("auc")})
    return out
