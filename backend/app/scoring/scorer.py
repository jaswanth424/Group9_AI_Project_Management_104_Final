"""Score encounters with the team's model: probabilities, weighted class, band and SHAP reasons."""

from __future__ import annotations

import time
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .artifacts import ModelBundle
from .encode import encode, field_map

# Weighted class -> risk band (brief Section 5.6)
BANDS = {1: "High", 2: "Moderate", 0: "Low"}
LT30 = 1

# The model was fitted on a plain array, as in the notebook, so this warning is expected
warnings.filterwarnings("ignore", message="X does not have valid feature names")


@dataclass(frozen=True)
class FieldContribution:
    field: str
    value: str
    shap_lt30: float  # model log-odds units for the <30 class, summed over the field's columns


@dataclass(frozen=True)
class ScoreResult:
    prob_no: float
    prob_lt30: float
    prob_gt30: float
    weighted_class: int
    band: str
    contributions: list[FieldContribution]  # all fields, largest absolute effect first
    bias_lt30: float
    latency_ms: float


class Scorer:
    def __init__(self, bundle: ModelBundle):
        self.bundle = bundle
        fmap = field_map(bundle)
        fields = list(bundle.raw_columns)
        self._fields = fields
        # columns x fields matrix that adds one-hot SHAP values back up to their field
        index = {f: i for i, f in enumerate(fields)}
        self._group = np.zeros((len(bundle.feature_columns), len(fields)))
        for j, col in enumerate(bundle.feature_columns):
            self._group[j, index[fmap[col]]] = 1.0

    def predict_proba(self, raw: pd.DataFrame) -> np.ndarray:
        return self.bundle.model.predict_proba(encode(self.bundle, raw))

    @staticmethod
    def classify(proba: np.ndarray, weights: tuple[float, float, float]) -> np.ndarray:
        return (proba * np.asarray(weights, dtype=float)).argmax(axis=1)

    def _contributions_lt30(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """LightGBM's built-in TreeSHAP. Output is one block per class of (features + bias)."""
        contrib = self.bundle.model.booster_.predict(x, pred_contrib=True)
        width = x.shape[1] + 1
        block = contrib[:, LT30 * width:(LT30 + 1) * width]
        return block[:, :-1] @ self._group, block[:, -1]

    def score(self, raw: pd.DataFrame, weights: tuple[float, float, float]) -> list[ScoreResult]:
        if len(raw) == 0:
            return []
        start = time.perf_counter()
        x = encode(self.bundle, raw)
        proba = self.bundle.model.predict_proba(x)
        classes = self.classify(proba, weights)
        by_field, bias = self._contributions_lt30(x)
        latency = (time.perf_counter() - start) * 1000
        values = raw[self._fields].astype(str).to_numpy()
        results = []
        for r in range(len(raw)):
            order = np.argsort(-np.abs(by_field[r]), kind="stable")
            contribs = [FieldContribution(self._fields[k], values[r, k], float(by_field[r, k]))
                        for k in order]
            results.append(ScoreResult(
                prob_no=float(proba[r, 0]), prob_lt30=float(proba[r, 1]), prob_gt30=float(proba[r, 2]),
                weighted_class=int(classes[r]), band=BANDS[int(classes[r])],
                contributions=contribs, bias_lt30=float(bias[r]), latency_ms=latency,
            ))
        return results
