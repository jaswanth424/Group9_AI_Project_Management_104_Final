"""Score the whole held-out file once: parity check with the notebook and the threshold trade-off."""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)

TRADEOFF_WEIGHTS = [float(w) for w in np.round(np.arange(1.0, 2.01, 0.05), 2)]


@dataclass(frozen=True)
class ReferenceMetrics:
    n: int
    recall_lt30: float
    precision_lt30: float
    f1_lt30: float
    auc_lt30: float
    macro_auc: float
    macro_f1: float
    balanced_accuracy: float
    accuracy: float
    pct_flagged: float
    prevalence_lt30: float
    lift: float
    confusion: list[list[int]]

    def as_dict(self) -> dict:
        return asdict(self)


def metrics_for(y: np.ndarray, proba: np.ndarray, pred: np.ndarray) -> ReferenceMetrics:
    recall = recall_score(y, pred, labels=[0, 1, 2], average=None, zero_division=0)
    precision = precision_score(y, pred, labels=[0, 1, 2], average=None, zero_division=0)
    f1 = f1_score(y, pred, labels=[0, 1, 2], average=None, zero_division=0)
    prevalence = float((y == 1).mean())
    return ReferenceMetrics(
        n=int(len(y)),
        recall_lt30=float(recall[1]),
        precision_lt30=float(precision[1]),
        f1_lt30=float(f1[1]),
        auc_lt30=float(roc_auc_score(y == 1, proba[:, 1])),
        macro_auc=float(roc_auc_score(y, proba, multi_class="ovr", average="macro")),
        macro_f1=float(f1_score(y, pred, average="macro", zero_division=0)),
        balanced_accuracy=float(balanced_accuracy_score(y, pred)),
        accuracy=float(accuracy_score(y, pred)),
        pct_flagged=float((pred == 1).mean() * 100),
        prevalence_lt30=prevalence,
        lift=float(precision[1] / prevalence) if prevalence else 0.0,
        confusion=confusion_matrix(y, pred, labels=[0, 1, 2]).tolist(),
    )


def run_reference(scorer, holdout, weights: tuple[float, float, float]) -> ReferenceMetrics:
    proba = scorer.predict_proba(holdout.features)
    pred = scorer.classify(proba, weights)
    return metrics_for(holdout.labels, proba, pred)


def tradeoff_curve(proba: np.ndarray, y: np.ndarray, weights: list[float] = TRADEOFF_WEIGHTS) -> list[dict]:
    points = []
    for w in weights:
        pred = (proba * np.array([1.0, w, 1.0])).argmax(axis=1)
        points.append({
            "weight": float(w),
            "recall_lt30": float(recall_score(y == 1, pred == 1, zero_division=0)),
            "precision_lt30": float(precision_score(y == 1, pred == 1, zero_division=0)),
            "pct_flagged": float((pred == 1).mean() * 100),
        })
    return points
