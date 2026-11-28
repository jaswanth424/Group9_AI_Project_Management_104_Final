from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..audit import log_action
from ..auth.deps import get_db, require, require_any
from ..auth.permissions import Permission
from ..models import User

ALLOWED_SPEEDS = (1, 6, 24, 72)

router = APIRouter(prefix="/api/sim", tags=["simulation"])
control = require(Permission.sim_control)


class SpeedBody(BaseModel):
    hours_per_second: int


class JumpBody(BaseModel):
    day: int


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
        raise HTTPException(422, f"Speed must be one of {ALLOWED_SPEEDS} simulated hours per second")
    _engine(request).set_speed(body.hours_per_second)
    log_action(db, user, "sim.speed", detail={"hours_per_second": body.hours_per_second})
    return _engine(request).state()


@router.post("/jump")
def jump(body: JumpBody, request: Request, db: Session = Depends(get_db), user: User = Depends(control)):
    try:
        counts = _engine(request).jump_to_day(body.day)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    log_action(db, user, "sim.jump", f"day {body.day}", counts)
    return {"state": _engine(request).state(), "counts": counts}


@router.post("/reset")
def reset(body: ResetBody, request: Request, user: User = Depends(control)):
    _engine(request).reset(body.seed, user=user)
    return _engine(request).state()
