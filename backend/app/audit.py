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
from .dates import clock_label
from .auth.permissions import Permission
from .audit_text import GROUP_PREFIXES, GROUPS, Lookup, describe, role_text, who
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


@router.get("/groups")
def list_groups(_user: User = Depends(require(Permission.audit_view))):
    return [{"key": key, "label": label} for key, label, _prefixes in GROUPS]


@router.get("")
def list_audit(action: str | None = None, group: str | None = None, user_id: int | None = None,
               q: str | None = None, run: str | None = None, limit: int = Query(200, ge=1, le=5000),
               format: str = "json", db: Session = Depends(get_db),
               user: User = Depends(require(Permission.audit_view))):
    # A search reads the plain sentences, so it looks through more entries before cutting to the limit
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(5000 if q else limit)
    if action:
        stmt = stmt.where(AuditLog.action.startswith(action))
    if group:
        if group not in GROUP_PREFIXES:
            raise HTTPException(400, "Unknown group")
        stmt = stmt.where(or_(*[AuditLog.action.startswith(p) for p in GROUP_PREFIXES[group]]))
    if user_id is not None:
        stmt = stmt.where(AuditLog.user_id == user_id)
    # The screen shows the current run, so dates read as one timeline. run=all gives every run.
    if run != "all":
        if run and not run.isdigit():
            raise HTTPException(400, "run must be a whole number or all")
        stmt = stmt.where(AuditLog.run_number == (int(run) if run else sim_position(db)[1]))
    entries = list(db.scalars(stmt))
    look = Lookup(db, entries)
    rows = [{
        "id": a.id, "user_id": a.user_id, "username": a.username, "role": a.role, "role_label": role_text(a.role),
        "who": who(a, look), "text": describe(a, look),
        "action": a.action, "target": a.target, "detail": a.detail,
        "sim_hour": a.sim_hour, "run_number": a.run_number, "real_time": a.real_time.isoformat(),
    } for a in entries]
    if q:
        needle = q.lower()
        rows = [r for r in rows if needle in r["text"].lower() or needle in r["who"].lower()
                or needle in r["username"].lower()][:limit]
    if format == "csv":
        log_action(db, user, "audit.export", "audit log", {"rows": len(rows), "filter": {"action": action, "q": q}})
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "real_time", "run", "sim_hour", "hospital_time", "user", "username", "role",
                    "what_happened", "action", "target", "detail"])
        for r in rows:
            w.writerow([r["id"], r["real_time"], r["run_number"], r["sim_hour"], clock_label(r["sim_hour"]),
                        r["who"], r["username"], r["role_label"], r["text"], r["action"], r["target"],
                        json.dumps(r["detail"])])
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="audit_log.csv"'})
    return rows
