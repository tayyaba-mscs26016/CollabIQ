"""Invite links: start/stop the online link from inside the app, and look up what an invite code opens."""
import os

from fastapi import APIRouter, Depends, HTTPException, Request

from ..core import tunnel
from ..core.db import get_db, one
from ..core.deps import current_user
from ..core.ratelimit import LOCAL_HOSTS, client_ip, limiter, via_tunnel

router = APIRouter(prefix="/api", tags=["share"])


def at_laptop(request: Request) -> bool:
    """Only someone using the app on the laptop that runs it may open or close the internet link."""
    host = request.client.host if request.client else "local"
    return host in LOCAL_HOSTS and not via_tunnel(request)


def _out(request: Request) -> dict:
    return {"online": tunnel.status(), "wifi_url": os.environ.get("TV_LAN_URL") or None, "can_control": at_laptop(request)}


@router.get("/share")
def share_status(request: Request, user=Depends(current_user)):
    return _out(request)


@router.post("/share/start")
def share_start(request: Request, user=Depends(current_user)):
    if not at_laptop(request):
        raise HTTPException(403, "The online link can only be started on the laptop that runs CollabIQ")
    tunnel.start()
    return _out(request)


@router.post("/share/stop")
def share_stop(request: Request, user=Depends(current_user)):
    if not at_laptop(request):
        raise HTTPException(403, "The online link can only be stopped on the laptop that runs CollabIQ")
    tunnel.stop()
    return _out(request)


@router.get("/invite/{code}")
def invite_info(code: str, request: Request, con=Depends(get_db)):
    """Public: shown on the sign-in page of an invite link (project title and whether to register as student or teacher)."""
    limiter.check(f"invite:{client_ip(request)}", 30, 60)
    c = code.strip().upper()[:12]
    p = one(con, "SELECT title, member_code, teacher_code FROM projects WHERE member_code = ? OR teacher_code = ?", c, c)
    if not p:
        raise HTTPException(404, "This invite link is not valid any more - ask for a new one")
    return {"code": c, "title": p["title"], "role": "teacher" if p["teacher_code"] == c else "student"}
