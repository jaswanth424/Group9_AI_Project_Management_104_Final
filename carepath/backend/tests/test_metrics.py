"""Monitoring maths checked against scikit-learn and hand-worked examples (plan Section 10)."""

import math

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score

from app.metrics import Baseline, calibration, judge, model_measures, wilson


@pytest.fixture()
def frame():
    rng = np.random.default_rng(3)
    n = 600
    proba = rng.dirichlet([3, 1, 2], n)
    label = np.array([rng.choice(3, p=p) for p in proba])
    pred = (proba * np.array([1, 1.15, 1])).argmax(axis=1)
    return pd.DataFrame({"label": label, "pred": pred, "prob_no": proba[:, 0], "prob_lt30": proba[:, 1],
                         "prob_gt30": proba[:, 2]})


def test_model_measures_match_sklearn(frame):
    m = model_measures(frame)
    y, pred = frame["label"].to_numpy(), frame["pred"].to_numpy()
    assert m["recall"] == pytest.approx(recall_score(y == 1, pred == 1))
    assert m["precision"] == pytest.approx(precision_score(y == 1, pred == 1))
    assert m["auc"] == pytest.approx(roc_auc_score(y == 1, frame["prob_lt30"]))
    assert m["macro_f1"] == pytest.approx(f1_score(y, pred, average="macro"))
    assert m["pct_flagged"] == pytest.approx((pred == 1).mean() * 100)
    assert m["lift"] == pytest.approx(m["precision"] / (y == 1).mean())
    assert sum(map(sum, m["confusion"])) == len(frame)
    assert m["missed_as_gt30"] + m["missed_as_no"] + m["confusion"][1][1] == (y == 1).sum()


def test_wilson_interval_hand_worked():
    lo, hi = wilson(50, 100)
    assert lo == pytest.approx(0.4038, abs=1e-3) and hi == pytest.approx(0.5962, abs=1e-3)
    assert wilson(0, 0) is None


def test_psi_hand_worked():
    base = Baseline.from_frame(pd.DataFrame({"gender": ["F"] * 50 + ["M"] * 50}), ["gender"])
    actual = pd.Series(["F"] * 70 + ["M"] * 30)
    expected = (0.7 - 0.5) * math.log(0.7 / 0.5) + (0.3 - 0.5) * math.log(0.3 / 0.5)
    assert base.psi("gender", actual) == pytest.approx(expected, rel=1e-3)
    assert base.psi("gender", pd.Series(["F"] * 50 + ["M"] * 50)) == pytest.approx(0, abs=1e-6)


def test_calibration_slope_near_one_when_calibrated():
    rng = np.random.default_rng(0)
    p = rng.uniform(0.02, 0.6, 20000)
    y = (rng.random(20000) < p).astype(int)
    cal = calibration(y, p)
    assert cal["slope"] == pytest.approx(1.0, abs=0.08)
    assert abs(sum(b["n"] for b in cal["bins"]) - 20000) == 0


def test_judge_uses_uncertainty_range():
    assert judge(0.5, (0.4, 0.6), minimum=0.45) == "green"
    assert judge(0.42, (0.35, 0.50), minimum=0.45) == "amber"
    assert judge(0.30, (0.25, 0.35), minimum=0.45) == "red"
    assert judge(32, (28, 36), maximum=30) == "amber"
    assert judge(None, None, minimum=0.1) == "na"
