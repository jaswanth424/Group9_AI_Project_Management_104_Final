import numpy as np
import pytest
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)

from app.scoring.reference import TRADEOFF_WEIGHTS, run_reference, tradeoff_curve
from app.scoring.scorer import Scorer


@pytest.fixture(scope="module")
def scorer(bundle):
    return Scorer(bundle)


def test_reference_metrics_match_sklearn(scorer, holdout):
    w = (1.0, 1.15, 1.0)
    m = run_reference(scorer, holdout, w)
    proba = scorer.predict_proba(holdout.features)
    y = holdout.labels
    pred = (proba * np.array(w)).argmax(axis=1)
    assert m.n == len(y)
    assert m.recall_lt30 == pytest.approx(recall_score(y, pred, labels=[1], average=None)[0])
    assert m.precision_lt30 == pytest.approx(precision_score(y, pred, labels=[1], average=None)[0])
    assert m.f1_lt30 == pytest.approx(f1_score(y, pred, labels=[1], average=None)[0])
    assert m.auc_lt30 == pytest.approx(roc_auc_score(y == 1, proba[:, 1]))
    assert m.macro_auc == pytest.approx(roc_auc_score(y, proba, multi_class="ovr", average="macro"))
    assert m.macro_f1 == pytest.approx(f1_score(y, pred, average="macro"))
    assert m.balanced_accuracy == pytest.approx(balanced_accuracy_score(y, pred))
    assert m.accuracy == pytest.approx(accuracy_score(y, pred))
    assert m.pct_flagged == pytest.approx((pred == 1).mean() * 100)
    assert m.prevalence_lt30 == pytest.approx((y == 1).mean())
    assert m.lift == pytest.approx(m.precision_lt30 / m.prevalence_lt30)
    assert m.confusion == confusion_matrix(y, pred, labels=[0, 1, 2]).tolist()


def test_tradeoff_curve_monotone(scorer, holdout):
    proba = scorer.predict_proba(holdout.features)
    curve = tradeoff_curve(proba, holdout.labels)
    assert [p["weight"] for p in curve] == TRADEOFF_WEIGHTS
    assert TRADEOFF_WEIGHTS[0] == 1.0 and TRADEOFF_WEIGHTS[-1] == 2.0 and 1.15 in TRADEOFF_WEIGHTS
    flagged = [p["pct_flagged"] for p in curve]
    assert flagged == sorted(flagged)
    assert set(curve[0]) == {"weight", "recall_lt30", "precision_lt30", "pct_flagged"}
