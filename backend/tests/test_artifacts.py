import json

import joblib
import pytest

from app.scoring.artifacts import ArtifactError, check_versions, load_bundle


def test_load_bundle_roundtrip(bundle):
    assert len(bundle.feature_columns) == len(set(bundle.feature_columns))
    assert bundle.class_names == ["NO", "<30", ">30"]
    assert bundle.decision_weights == (1.0, 1.15, 1.0)
    assert bundle.is_standin is True
    assert len(bundle.raw_columns) == 32


def test_load_bundle_missing_file(tmp_path):
    with pytest.raises(ArtifactError, match="nothing_here.joblib"):
        load_bundle(tmp_path / "nothing_here.joblib")


def test_bundle_missing_key(tmp_path, artifacts_dir):
    data = joblib.load(artifacts_dir / "readmission_model_v1.joblib")
    del data["encoder"]
    path = tmp_path / "broken.joblib"
    joblib.dump(data, path)
    with pytest.raises(ArtifactError, match="encoder"):
        load_bundle(path)


def test_version_mismatch_refuses(tmp_path):
    path = tmp_path / "versions.json"
    path.write_text(json.dumps({"lightgbm": "9.9.9", "scikit-learn": "1.6.1"}))
    with pytest.raises(ArtifactError, match="lightgbm"):
        check_versions(path)


def test_versions_match_passes(artifacts_dir):
    check_versions(artifacts_dir / "versions.json")
    check_versions(None)


def test_real_bundle_defaults_not_standin(tmp_path, artifacts_dir):
    data = joblib.load(artifacts_dir / "readmission_model_v1.joblib")
    del data["is_standin"]
    path = tmp_path / "real.joblib"
    joblib.dump(data, path)
    assert load_bundle(path).is_standin is False
