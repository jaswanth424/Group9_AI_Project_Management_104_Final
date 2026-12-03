from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    return default if raw is None else raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class AppSettings:
    artifacts_dir: Path = field(default_factory=lambda: Path(os.environ.get(
        "RSIM_ARTIFACTS_DIR", BACKEND_DIR / "artifacts")))
    db_url: str = field(default_factory=lambda: os.environ.get(
        "RSIM_DB_URL", f"sqlite:///{BACKEND_DIR / 'data' / 'readmission_sim.db'}"))
    quick_signin: bool = field(default_factory=lambda: _flag("RSIM_QUICK_SIGNIN", False))
    cookie_secure: bool = field(default_factory=lambda: _flag("RSIM_COOKIE_SECURE", False))
    seed: int = field(default_factory=lambda: int(os.environ.get("RSIM_SEED", "42")))
    start_runner: bool = field(default_factory=lambda: _flag("RSIM_START_RUNNER", True))
    frontend_dist: Path = field(default_factory=lambda: Path(os.environ.get(
        "RSIM_FRONTEND_DIST", BACKEND_DIR.parent / "frontend" / "dist")))

    @property
    def model_path(self) -> Path:
        return self.artifacts_dir / "readmission_model_v1.joblib"

    @property
    def holdout_path(self) -> Path:
        return self.artifacts_dir / "holdout_test_cleaned.csv"

    @property
    def baseline_path(self) -> Path:
        return self.artifacts_dir / "train_baseline_cleaned.csv"

    @property
    def versions_path(self) -> Path:
        return self.artifacts_dir / "versions.json"
