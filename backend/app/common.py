"""Helpers shared by the route modules."""

from __future__ import annotations

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import governance
from .auth.permissions import SITE_BOUND, Role
from .models import Site, SimState, Unit, User
from .monitoring import Ctx


def ctx(db: Session, request: Request) -> Ctx:
    return Ctx.build(db, request.app.state)


def now(db: Session) -> tuple[int, int]:
    s = db.get(SimState, 1)
    return s.hour, s.run_number


def site_names(db: Session) -> dict[int, str]:
    return {s.id: s.name for s in db.scalars(select(Site))}


def resolve_site(db: Session, user: User, site_id: int | None) -> int:
    """Site-bound roles always get their own site. Others pick one, defaulting to the pilot."""
    if Role(user.role) in SITE_BOUND:
        if site_id is not None and site_id != user.site_id:
            raise HTTPException(403, "You can only see your own site")
        return user.site_id
    if site_id is not None:
        if db.get(Site, site_id) is None:
            raise HTTPException(404, "No such site")
        return site_id
    pilot = db.scalars(select(Site).where(Site.is_pilot.is_(True))).first()
    return pilot.id


def site_or_all(db: Session, user: User, site_id: int | None) -> int | None:
    """For summary views: site-bound roles see their own site, others may see all sites (None)."""
    if Role(user.role) in SITE_BOUND:
        return resolve_site(db, user, site_id)
    if site_id is not None and db.get(Site, site_id) is None:
        raise HTTPException(404, "No such site")
    return site_id


def unit_for_site(db: Session, site_id: int) -> Unit:
    unit = db.scalars(select(Unit).where(Unit.site_id == site_id)).first()
    if unit is None:
        raise HTTPException(404, "No unit at this site")
    return unit


def gate_now(db: Session, request: Request) -> dict:
    c = ctx(db, request)
    return governance.gate(db, c.ref, c.settings, c.weight)


def checklist_ctx(db: Session, request: Request) -> dict:
    c = ctx(db, request)
    return {"settings": c.settings, "run": c.run, "gate": governance.gate(db, c.ref, c.settings, c.weight)}
