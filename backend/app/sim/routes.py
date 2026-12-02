from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import log_action
from ..dates import clock_label, date_label
from ..auth.deps import get_db, require, require_any
from ..auth.permissions import Permission
from ..models import FaultInjection, Site, User
from .engine import FAULT_KINDS
from .scenarios import SCENARIOS
from .scenarios import load as load_scenario_fn

ALLOWED_SPEEDS = (1, 6, 24, 72)

router = APIRouter(prefix="/api/sim", tags=["simulation"])
control = require(Permission.sim_control)


class SpeedBody(BaseModel):
    hours_per_second: int


class JumpBody(BaseModel):
    day: int | None = None  # jump to the start of this day
    days: int | None = None  # or skip ahead this many whole days, keeping the time of day


class ResetBody(BaseModel):
    seed: int | None = None


def _engine(request: Request):
    return request.app.state.engine


@router.get("/state")
def sim_state(request: Request, _user: User = Depends(control)):
    return _engine(request).state()


@router.get("/summary")
def sim_summary(request: Request,
                _user: User = Depends(require_any(Permission.sim_control, Permission.monitoring_full))):
    return {"state": _engine(request).state(), "sites": _engine(request).summary()}


@router.post("/play")
def play(request: Request, db: Session = Depends(get_db), user: User = Depends(control)):
    _engine(request).set_playing(True)
    log_action(db, user, "sim.play")
    return _engine(request).state()


@router.post("/pause")
def pause(request: Request, db: Session = Depends(get_db), user: User = Depends(control)):
    _engine(request).set_playing(False)
    log_action(db, user, "sim.pause")
    return _engine(request).state()


@router.post("/speed")
def speed(body: SpeedBody, request: Request, db: Session = Depends(get_db), user: User = Depends(control)):
    if body.hours_per_second not in ALLOWED_SPEEDS:
        raise HTTPException(422, f"Speed must be one of {ALLOWED_SPEEDS} hours per second")
    _engine(request).set_speed(body.hours_per_second)
    log_action(db, user, "sim.speed", detail={"hours_per_second": body.hours_per_second})
    return _engine(request).state()


@router.post("/jump")
def jump(body: JumpBody, request: Request, db: Session = Depends(get_db), user: User = Depends(control)):
    engine = _engine(request)
    try:
        if body.days is not None:
            if body.days < 1:
                raise ValueError("Skip at least one day.")
            target = engine.state()["hour"] + body.days * 24
        elif body.day is not None:
            target = body.day * 24
        else:
            target = None
        limit = engine.limit_hour() if engine.limit_hour else None
        if target is not None and limit is not None and target > limit:
            raise ValueError(f"The clock cannot go past today. The latest time is {clock_label(limit)}.")
        if body.days is not None:
            counts = engine.advance(body.days * 24)
        elif body.day is not None:
            counts = engine.jump_to_day(body.day)
        else:
            raise ValueError("Give a day or a number of days.")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    log_action(db, user, "sim.jump", date_label(engine.state()["day"]), counts)
    return {"state": _engine(request).state(), "counts": counts}


@router.post("/reset")
def reset(body: ResetBody, request: Request, user: User = Depends(control)):
    _engine(request).reset(body.seed, user=user)
    return _engine(request).state()


# ---- fault injection (plan Section 5.5) ---------------------------------------------------------
class FaultBody(BaseModel):
    site_id: int
    kind: str
    hours: int | None = None
    rate: float | None = None
    seconds: float | None = None


@router.get("/faults")
def faults(request: Request, db: Session = Depends(get_db),
           _user: User = Depends(require_any(Permission.sim_control, Permission.monitoring_full))):
    state = _engine(request).state()
    names = {s.id: s.name for s in db.scalars(select(Site))}
    rows = db.scalars(select(FaultInjection).where(FaultInjection.run_number == state["run_number"])
                      .order_by(FaultInjection.id.desc())).all()
    return {"kinds": FAULT_KINDS, "faults": [{
        "id": f.id, "site_id": f.site_id, "site": names.get(f.site_id), "kind": f.kind, "label": FAULT_KINDS[f.kind],
        "start_hour": f.start_hour, "end_hour": f.end_hour, "params": f.params,
        "active": f.start_hour <= state["hour"] and (f.end_hour is None or f.end_hour > state["hour"]),
    } for f in rows]}


@router.post("/faults")
def inject(body: FaultBody, request: Request, db: Session = Depends(get_db), user: User = Depends(control)):
    if db.get(Site, body.site_id) is None:
        raise HTTPException(404, "No such site")
    params = {}
    if body.kind == "missing_rise":
        params["rate"] = min(max(body.rate if body.rate is not None else 0.35, 0.05), 0.9)
    if body.kind == "slow_scoring":
        params["seconds"] = min(max(body.seconds if body.seconds is not None else 12, 1), 60)
    if body.hours is not None and body.hours <= 0:
        raise HTTPException(422, "Hours must be positive")
    try:
        fault = _engine(request).inject(body.site_id, body.kind, body.hours, params, user=user)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"id": fault.id}


@router.post("/faults/{fault_id}/end")
def end_fault(fault_id: int, request: Request, user: User = Depends(control)):
    try:
        _engine(request).end_fault(fault_id, user=user)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"ok": True}


# ---- demo starting points -----------------------------------------------------------------------
@router.get("/scenarios")
def list_scenarios(_user: User = Depends(control)):
    return SCENARIOS


@router.post("/scenarios/{key}")
def load_scenario(key: str, request: Request, user: User = Depends(control)):
    try:
        spec = load_scenario_fn(_engine(request), key, user=user)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return {"loaded": spec, "state": _engine(request).state()}
