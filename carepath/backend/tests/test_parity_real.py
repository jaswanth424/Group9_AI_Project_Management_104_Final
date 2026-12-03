"""Acceptance test 1: the app reproduces the notebook's held-out results.

Runs only when the team's exported bundle (not the development stand-in) is in backend/artifacts.
"""

from pathlib import Path

import joblib
import pytest

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"
MODEL = ARTIFACTS / "readmission_model_v1.joblib"


def _is_real() -> bool:
    return MODEL.exists() and not joblib.load(MODEL).get("is_standin", False)


@pytest.mark.skipif(not _is_real(), reason="team's exported model not present yet")
def test_parity_with_notebook():
    from app.holdout import HoldoutStore
    from app.scoring.artifacts import check_versions, load_bundle
    from app.scoring.reference import run_reference
    from app.scoring.scorer import Scorer

    check_versions(ARTIFACTS / "versions.json")
    bundle = load_bundle(MODEL)
    holdout = HoldoutStore(ARTIFACTS / "holdout_test_cleaned.csv")
    m = run_reference(Scorer(bundle), holdout, (1.0, 1.15, 1.0))
    assert m.n == 20075
    assert m.recall_lt30 == pytest.approx(0.489, abs=0.005)
    assert m.precision_lt30 == pytest.approx(0.193, abs=0.005)
    assert m.pct_flagged == pytest.approx(29.1, abs=0.5)
    assert m.auc_lt30 == pytest.approx(0.66, abs=0.01)
