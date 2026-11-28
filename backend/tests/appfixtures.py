"""Helpers for tests that need the whole app."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import AppSettings
from app.main import create_app

ROLES_TO_USER = {
    "nurse": "nurse1", "physician": "physician", "case_manager": "casemanager",
    "clinical_lead": "clinlead", "data_scientist": "datasci", "mlops": "mlops",
    "privacy_officer": "privacy", "pm_sponsor": "sponsor", "sys_admin": "admin",
}


def make_app(artifacts_dir, tmp_path, **overrides):
    settings = AppSettings(artifacts_dir=artifacts_dir, db_url=f"sqlite:///{tmp_path / 'app.db'}",
                           start_runner=False, frontend_dist=tmp_path / "no-dist", **overrides)
    return create_app(settings)


def sign_in(client: TestClient, username: str) -> dict:
    client.cookies.clear()
    r = client.post("/api/auth/quick-signin", json={"username": username})
    assert r.status_code == 200, r.text
    return r.json()
