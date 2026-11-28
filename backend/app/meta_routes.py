from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import settings_svc
from .auth.deps import current_user, get_db
from .models import Site, Unit, User

BANNER = "Simulation only. Not for clinical use."
ADVISORY = "Advisory only. Clinical judgement decides."
STANDIN = "Development stand-in model. Not the team's model."

router = APIRouter(prefix="/api/meta", tags=["meta"])


@router.get("/status")
def status(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    bundle = request.app.state.bundle
    site_id = user.site_id
    if site_id is None:
        pilot = db.scalars(select(Site).where(Site.is_pilot.is_(True))).first()
        site_id = pilot.id if pilot else None
    unit = db.scalars(select(Unit).where(Unit.site_id == site_id)).first() if site_id else None
    site = db.get(Site, site_id) if site_id else None
    return {
        "banner": BANNER,
        "advisory": ADVISORY,
        "standin_warning": STANDIN if bundle.is_standin else None,
        "model_version": bundle.model_version,
        "is_standin": bundle.is_standin,
        "settings_version": settings_svc.get_active(db).id,
        "sim": request.app.state.engine.state(),
        "unit": {"id": unit.id, "name": unit.name, "mode": unit.mode, "site": site.name,
                 "pause_reason": unit.pause_reason} if unit else None,
    }
