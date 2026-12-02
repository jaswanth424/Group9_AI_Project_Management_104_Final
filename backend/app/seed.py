"""First-start data: sites, units and demo accounts."""

from __future__ import annotations

import json
import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth.passwords import hash_password
from .auth.permissions import Role
from .models import SimState, Site, Unit, User

ACCOUNTS_FILE = Path(__file__).with_name("seed_accounts.json")

SITES = [
    # name, code, country, region, phase, pilot, unit
    ("Cedar Valley Hospital", "CV", "Canada", "Ontario", 1, True, "Medicine 4B"),
    ("Maple Harbour General", "MH", "Canada", "Ontario", 0, False, "General Medicine 2"),
    ("Prairie Ridge Health Centre", "PR", "Canada", "Manitoba", 0, False, "Internal Medicine"),
    ("Kilbrennan University Hospital", "KU", "Ireland", "", 0, False, "Acute Medical Unit"),
]


def retire_old_roles(db: Session) -> None:
    """Owner ruling, 1 Dec 2026: only discharge nurses and the system administrator use the platform.
    Accounts with a removed role in an older database are switched off, not deleted, so the audit log
    and past reviews keep their names."""
    current = [r.value for r in Role]
    old = db.scalars(select(User).where(User.role.not_in(current), User.active.is_(True))).all()
    for u in old:
        u.active = False
    if old:
        db.commit()


def seed_database(db: Session, defaults: dict, seed: int) -> None:
    if db.scalars(select(Site)).first() is None:
        capacity = defaults["units"]["default_follow_up_capacity"]
        for name, code, country, region, phase, pilot, unit_name in SITES:
            site = Site(name=name, code=code, country=country, region=region, phase=phase, is_pilot=pilot)
            db.add(site)
            db.flush()
            db.add(Unit(site_id=site.id, name=unit_name, mode="silent", feed_active=pilot,
                        follow_up_capacity=capacity))
        db.commit()

    if db.scalars(select(User)).first() is None:
        spec = json.loads(ACCOUNTS_FILE.read_text())
        # A hosted copy sets its own password so the published demo password does not work there
        password_hash = hash_password(os.environ.get("RSIM_DEMO_PASSWORD") or spec["demo_password"])
        codes = {s.code: s.id for s in db.scalars(select(Site))}
        for acct in spec["accounts"]:
            db.add(User(username=acct["username"], display_name=acct["display_name"], role=acct["role"],
                        site_id=codes.get(acct["site"]) if acct["site"] else None,
                        password_hash=password_hash))
        db.commit()

    retire_old_roles(db)

    if db.get(SimState, 1) is None:
        db.add(SimState(id=1, hour=0, playing=False, speed=24, seed=seed, run_number=1))
        db.commit()
