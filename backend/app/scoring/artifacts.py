"""Load the exported model bundle (brief Section 5.5) and check library versions."""

from __future__ import annotations

import json
import warnings
from dataclasses import dataclass
from importlib.metadata import version as installed_version
from pathlib import Path
from typing import Any

import joblib

REQUIRED_KEYS = ["model", "encoder", "encode_cols", "raw_columns", "feature_columns",
                 "class_names", "decision_weights", "model_version"]

# The versions the team's model was trained with in Colab (brief Section 5.1)
PINNED = {"lightgbm": "4.6.0", "scikit-learn": "1.6.1"}
SOFT = ["numpy", "pandas"]


class ArtifactError(Exception):
    """The model files are missing, incomplete or were made with other library versions."""


@dataclass(frozen=True)
class ModelBundle:
    model: Any
    encoder: Any
    encode_cols: list[str]
    raw_columns: list[str]
    feature_columns: list[str]
    class_names: list[str]
    decision_weights: tuple[float, float, float]
    model_version: str

    @property
    def display_version(self) -> str:
        """The version people see. A build that is not the validated model shows as a pre-release."""
        return "readmit-lgbm-prerelease" if self.is_standin else self.model_version
    is_standin: bool


def load_bundle(path: Path) -> ModelBundle:
    path = Path(path)
    if not path.exists():
        raise ArtifactError(f"Model file not found: {path}. "
                            "Export it from Colab (brief Section 5.5) or run devtools.make_standin.")
    try:
        data = joblib.load(path)
    except Exception as exc:  # unreadable or made with incompatible libraries
        raise ArtifactError(f"Could not read {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ArtifactError(f"{path.name} does not hold the expected dictionary of model parts.")
    missing = [k for k in REQUIRED_KEYS if k not in data]
    if missing:
        raise ArtifactError(f"{path.name} is missing: {', '.join(missing)}")
    if list(data["class_names"]) != ["NO", "<30", ">30"]:
        raise ArtifactError(f"Unexpected class names in {path.name}: {data['class_names']}")
    if len(set(data["feature_columns"])) != len(data["feature_columns"]):
        raise ArtifactError(f"Duplicate feature columns in {path.name}")
    return ModelBundle(
        model=data["model"],
        encoder=data["encoder"],
        encode_cols=list(data["encode_cols"]),
        raw_columns=list(data["raw_columns"]),
        feature_columns=list(data["feature_columns"]),
        class_names=list(data["class_names"]),
        decision_weights=tuple(float(w) for w in data["decision_weights"]),
        model_version=str(data["model_version"]),
        is_standin=bool(data.get("is_standin", False)),
    )


def check_versions(versions_file: Path | None) -> None:
    """Refuse to run if LightGBM or scikit-learn differ from the versions that made the model."""
    expected = dict(PINNED)
    recorded: dict[str, str] = {}
    if versions_file is not None and Path(versions_file).exists():
        recorded = json.loads(Path(versions_file).read_text())
        for pkg in PINNED:
            if pkg in recorded:
                expected[pkg] = recorded[pkg]
    problems = []
    for pkg, want in expected.items():
        have = installed_version(pkg)
        if have != want:
            problems.append(f"{pkg} {have} is installed but the model was made with {want}")
    if problems:
        raise ArtifactError("Library versions do not match the model: " + "; ".join(problems))
    for pkg in SOFT:
        if pkg in recorded and installed_version(pkg) != recorded[pkg]:
            warnings.warn(f"{pkg} {installed_version(pkg)} differs from {recorded[pkg]} used at export",
                          stacklevel=2)
