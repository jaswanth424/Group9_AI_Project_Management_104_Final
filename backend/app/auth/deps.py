"""Request dependencies: database session, signed-in user, permission and site checks."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterator

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..models import AuthSession, User
from .permissions import SITE_BOUND, Permission, Role, has

COOKIE = "rsim_session"


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as db:
        yield db


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Not signed in")
    session = db.get(AuthSession, token)
    now = datetime.now(timezone.utc)
    if session is None or session.ended:
        raise HTTPException(401, "Not signed in")
    expires = session.expires_at
    if expires.tzinfo is None:  # SQLite returns naive datetimes
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= now:
        raise HTTPException(401, "Session expired")
    user = db.get(User, session.user_id)
    if user is None or not user.active:
        raise HTTPException(401, "Not signed in")
    return user


def require(*perms: Permission):
    """All the listed permissions are needed."""
    def check(user: User = Depends(current_user)) -> User:
        for perm in perms:
            if not has(user.role, perm):
                raise HTTPException(403, "Your role cannot do this")
        return user
    return check


def require_any(*perms: Permission):
    def check(user: User = Depends(current_user)) -> User:
        if not any(has(user.role, p) for p in perms):
            raise HTTPException(403, "Your role cannot do this")
        return user
    return check


def site_scope(user: User, site_id: int) -> None:
    """Site-bound roles may only see their own site."""
    if Role(user.role) in SITE_BOUND and user.site_id != site_id:
        raise HTTPException(403, "You can only see your own site")
