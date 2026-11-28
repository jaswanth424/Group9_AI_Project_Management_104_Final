import numpy as np
import pytest

from app.scoring.encode import encode
from app.scoring.scorer import BANDS, Scorer


@pytest.fixture(scope="module")
def scorer(bundle):
    return Scorer(bundle)


def test_score_matches_model_directly(scorer, bundle, holdout):
    raw = holdout.features.iloc[:200]
    expected = bundle.model.predict_proba(encode(bundle, raw))
    np.testing.assert_array_equal(scorer.predict_proba(raw), expected)


def test_bands_follow_weighted_class(scorer, holdout):
    raw = holdout.features.iloc[:200]
    results = scorer.score(raw, (1.0, 1.15, 1.0))
    proba = scorer.predict_proba(raw)
    classes = (proba * np.array([1.0, 1.15, 1.0])).argmax(axis=1)
    assert [r.weighted_class for r in results] == classes.tolist()
    assert [r.band for r in results] == [BANDS[c] for c in classes]
    assert BANDS == {1: "High", 2: "Moderate", 0: "Low"}


def test_weights_change_band(scorer, holdout):
    raw = holdout.features.iloc[:2000]
    proba = scorer.predict_proba(raw)
    # a row where <30 is not the top class, but would be with weight 2.0
    pick = np.where((proba.argmax(axis=1) != 1) & (proba[:, 1] * 2.0 > proba.max(axis=1)))[0][0]
    row = raw.iloc[[pick]]
    assert scorer.score(row, (1.0, 1.0, 1.0))[0].band != "High"
    assert scorer.score(row, (1.0, 2.0, 1.0))[0].band == "High"


def test_contributions_add_up(scorer, bundle, holdout):
    raw = holdout.features.iloc[:50]
    results = scorer.score(raw, (1.0, 1.15, 1.0))
    margin = bundle.model.predict(encode(bundle, raw), raw_score=True)[:, 1]
    for r, m in zip(results, margin):
        total = sum(c.shap_lt30 for c in r.contributions) + r.bias_lt30
        assert total == pytest.approx(m, abs=1e-6)


def test_contributions_grouped_by_field(scorer, bundle, holdout):
    r = scorer.score(holdout.features.iloc[:1], (1.0, 1.15, 1.0))[0]
    fields = [c.field for c in r.contributions]
    assert len(fields) == 32 and set(fields) == set(bundle.raw_columns)
    sizes = [abs(c.shap_lt30) for c in r.contributions]
    assert sizes == sorted(sizes, reverse=True)
    assert r.latency_ms >= 0
    assert r.prob_no + r.prob_lt30 + r.prob_gt30 == pytest.approx(1.0)


def test_empty_batch(scorer, holdout):
    assert scorer.score(holdout.features.iloc[:0], (1.0, 1.15, 1.0)) == []
