"""Append-only audit log (brief module K). There is no route that edits or deletes entries."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth.deps import get_db, require
from .auth.permissions import Permission
from .models import AuditLog, SimState, User


def sim_position(db: Session) -> tuple[int, int]:
    state = db.get(SimState, 1)
    return (state.hour, state.run_number) if state else (0, 1)


def log_action(db: Session, user: User | None, action: str, target: str = "",
               detail: dict | None = None, commit: bool = True) -> None:
    hour, run = sim_position(db)
    db.add(AuditLog(
        user_id=user.id if user else None,
        username=user.username if user else "system",
        role=user.role if user else "system",
        action=action, target=target, detail=detail or {},
        sim_hour=hour, run_number=run,
    ))
    if commit:
        db.commit()


router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
def list_audit(action: str | None = None, user_id: int | None = None,
               limit: int = Query(200, ge=1, le=2000),
               db: Session = Depends(get_db), _user: User = Depends(require(Permission.audit_view))):
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        q = q.where(AuditLog.action == action)
    if user_id is not None:
        q = q.where(AuditLog.user_id == user_id)
    return [{
        "id": a.id, "user_id": a.user_id, "username": a.username, "role": a.role,
        "action": a.action, "target": a.target, "detail": a.detail,
        "sim_hour": a.sim_hour, "run_number": a.run_number, "real_time": a.real_time.isoformat(),
    } for a in db.scalars(q)]
