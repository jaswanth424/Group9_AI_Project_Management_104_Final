"""Versioned system settings. Every change is a new numbered version with a reason."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import SettingsVersion

DEFAULTS_FILE = Path(__file__).with_name("project_defaults.json")


def load_project_defaults() -> dict:
    return json.loads(DEFAULTS_FILE.read_text())


def _merge(base: dict, changes: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def get_active(db: Session) -> SettingsVersion:
    latest = db.scalars(select(SettingsVersion).order_by(SettingsVersion.id.desc()).limit(1)).first()
    if latest is None:
        latest = SettingsVersion(id=1, data=load_project_defaults(), changes={},
                                 reason="Project defaults (brief Section 7 and plan Section 4.1)")
        db.add(latest)
        db.commit()
    return latest


def create_version(db: Session, user_id: int | None, changes: dict, reason: str,
                   approval_ref: str | None = None, sim_hour: int = 0) -> SettingsVersion:
    if not reason or not reason.strip():
        raise ValueError("A reason is required for every settings change.")
    if not changes:
        raise ValueError("No changes given.")
    active = get_active(db)
    version = SettingsVersion(id=active.id + 1, data=_merge(active.data, changes), changes=changes,
                              reason=reason.strip(), approval_ref=(approval_ref or None),
                              user_id=user_id, created_hour=sim_hour)
    db.add(version)
    db.commit()
    return version


def restore_version(db: Session, user_id: int | None, version_id: int, reason: str,
                    sim_hour: int = 0) -> SettingsVersion:
    """Roll back: a new version whose settings equal an earlier one. History is never rewritten."""
    if not reason or not reason.strip():
        raise ValueError("A reason is required for every settings change.")
    old = db.get(SettingsVersion, version_id)
    if old is None:
        raise ValueError(f"No settings version {version_id}")
    active = get_active(db)
    version = SettingsVersion(id=active.id + 1, data=copy.deepcopy(old.data),
                              changes={"rollback_to": version_id}, reason=reason.strip(),
                              user_id=user_id, created_hour=sim_hour)
    db.add(version)
    db.commit()
    return version


def reset_to_defaults(db: Session, user_id: int | None, reason: str, sim_hour: int = 0) -> SettingsVersion:
    if not reason or not reason.strip():
        raise ValueError("A reason is required for every settings change.")
    active = get_active(db)
    version = SettingsVersion(id=active.id + 1, data=load_project_defaults(), changes={"reset_to_defaults": True},
                              reason=reason.strip(), user_id=user_id, created_hour=sim_hour)
    db.add(version)
    db.commit()
    return version


def decision_weights(sv: SettingsVersion) -> tuple[float, float, float]:
    w = sv.data["decision_weights"]
    return (float(w[0]), float(w[1]), float(w[2]))
