"""Append-only audit log (brief module K). There is no route that edits or deletes entries."""

from __future__ import annotations

import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import or_, select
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
def list_audit(action: str | None = None, user_id: int | None = None, q: str | None = None,
               run: str | None = None, limit: int = Query(200, ge=1, le=5000), format: str = "json",
               db: Session = Depends(get_db), user: User = Depends(require(Permission.audit_view))):
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if action:
        stmt = stmt.where(AuditLog.action.startswith(action))
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    # The screen shows the current run, so dates read as one timeline. run=all gives every run.
    if run != "all":
        if run and not run.isdigit():
            raise HTTPException(400, "run must be a whole number or all")
        stmt = stmt.where(AuditLog.run_number == (int(run) if run else sim_position(db)[1]))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(AuditLog.username.ilike(like), AuditLog.target.ilike(like),
                              AuditLog.action.ilike(like)))
    rows = [{
        "id": a.id, "user_id": a.user_id, "username": a.username, "role": a.role,
        "action": a.action, "target": a.target, "detail": a.detail,
        "sim_hour": a.sim_hour, "run_number": a.run_number, "real_time": a.real_time.isoformat(),
    } for a in db.scalars(stmt)]
    if format == "csv":
        log_action(db, user, "audit.export", "audit log", {"rows": len(rows), "filter": {"action": action, "q": q}})
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "real_time", "run", "sim_hour", "username", "role", "action", "target", "detail"])
        for r in rows:
            w.writerow([r["id"], r["real_time"], r["run_number"], r["sim_hour"], r["username"], r["role"],
                        r["action"], r["target"], json.dumps(r["detail"])])
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="audit_log.csv"'})
    return rows
