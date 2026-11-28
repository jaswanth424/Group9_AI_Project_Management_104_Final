from __future__ import annotations

from pathlib import Path

import pytest

from devtools.make_standin import make_standin


@pytest.fixture(scope="session")
def artifacts_dir(tmp_path_factory) -> Path:
    """A small development stand-in bundle, built once per test session."""
    out = tmp_path_factory.mktemp("artifacts")
    make_standin(out, n_train=3000, n_holdout=2000, seed=42)
    return out


@pytest.fixture(scope="session")
def bundle(artifacts_dir):
    from app.scoring.artifacts import load_bundle
    return load_bundle(artifacts_dir / "readmission_model_v1.joblib")


@pytest.fixture(scope="session")
def holdout(artifacts_dir):
    from app.holdout import HoldoutStore
    return HoldoutStore(artifacts_dir / "holdout_test_cleaned.csv")
