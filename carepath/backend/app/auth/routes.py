from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import log_action
from ..models import AuthSession, Site, User
from .deps import COOKIE, current_user, get_db
from .passwords import DUMMY_HASH, verify_password
from .permissions import ROLE_LABELS, ROLE_PERMISSIONS, Role

SESSION_HOURS = 12
BAD_LOGIN = "Username or password is incorrect"

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginBody(BaseModel):
    username: str
    password: str


class QuickBody(BaseModel):
    username: str


def _start_session(request: Request, response: Response, db: Session, user: User, how: str) -> dict:
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(token=token, user_id=user.id,
                       expires_at=datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)))
    log_action(db, user, "auth.login", user.username, {"method": how})
    secure = request.app.state.settings.cookie_secure
    # Over HTTPS the app may be shown inside a hosting page's frame, which needs SameSite=None
    response.set_cookie(COOKIE, token, httponly=True, samesite="none" if secure else "lax", secure=secure,
                        max_age=SESSION_HOURS * 3600)
    return user_payload(db, user)


def user_payload(db: Session, user: User) -> dict:
    site = db.get(Site, user.site_id) if user.site_id else None
    return {
        "id": user.id, "username": user.username, "display_name": user.display_name,
        "role": user.role, "role_label": ROLE_LABELS[Role(user.role)],
        "site_id": user.site_id, "site_name": site.name if site else None,
        "permissions": sorted(p.value for p in ROLE_PERMISSIONS[Role(user.role)]),
    }


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.scalars(select(User).where(User.username == body.username.strip())).first()
    if user is None:
        verify_password(body.password, DUMMY_HASH)
        raise HTTPException(401, BAD_LOGIN)
    if not verify_password(body.password, user.password_hash) or not user.active:
        raise HTTPException(401, BAD_LOGIN)
    return _start_session(request, response, db, user, "password")


def _quick_enabled(request: Request) -> None:
    if not request.app.state.settings.quick_signin:
        raise HTTPException(404, "Not found")


@router.get("/demo-accounts")
def demo_accounts(request: Request, db: Session = Depends(get_db)):
    _quick_enabled(request)
    users = db.scalars(select(User).where(User.active.is_(True)).order_by(User.id)).all()
    sites = {s.id: s.name for s in db.scalars(select(Site))}
    return [{"username": u.username, "display_name": u.display_name, "role": u.role,
             "role_label": ROLE_LABELS[Role(u.role)], "site_name": sites.get(u.site_id)} for u in users]


@router.post("/quick-signin")
def quick_signin(body: QuickBody, request: Request, response: Response, db: Session = Depends(get_db)):
    _quick_enabled(request)
    user = db.scalars(select(User).where(User.username == body.username)).first()
    if user is None or not user.active:
        raise HTTPException(401, BAD_LOGIN)
    return _start_session(request, response, db, user, "quick")


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    # Always succeeds and always clears the cookie, so signing out never gets stuck on an old session
    token = request.cookies.get(COOKIE)
    session = db.get(AuthSession, token) if token else None
    if session and not session.ended:
        session.ended = True
        user = db.get(User, session.user_id)
        if user:
            log_action(db, user, "auth.logout", user.username)
    db.commit()
    secure = request.app.state.settings.cookie_secure
    response.delete_cookie(COOKIE, httponly=True, samesite="none" if secure else "lax", secure=secure)
    return {"ok": True}


@router.get("/me")
def me(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return user_payload(db, user)
