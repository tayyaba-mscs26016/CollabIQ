"""AI engine settings: connect / test / remove the Gemini key from inside the app.

The key is written to backend/.env on the computer running CollabIQ and is never sent back to any
browser (only its last 4 characters). Changing it is allowed for teachers, and for anyone using the
app on the computer that runs the server itself (the owner of the installation).
"""
import re

from ..core.ratelimit import via_tunnel
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..config import settings
from ..core.deps import current_user
from ..core.envfile import write_env as _write_env
from ..engine import gemini

router = APIRouter(prefix="/api/ai", tags=["ai settings"])

MODELS = [
    {"id": "gemini-flash-latest", "label": "Gemini Flash", "hint": "Fast and smart - recommended"},
    {"id": "gemini-flash-lite-latest", "label": "Gemini Flash-Lite", "hint": "Fastest, a little less detailed"},
]
LOCAL = {"127.0.0.1", "::1", "localhost", "local", "testclient"}


class KeyIn(BaseModel):
    key: str = Field(min_length=20, max_length=200)
    model: str = "gemini-flash-latest"


class ModelIn(BaseModel):
    model: str


def _can_manage(request: Request, user: dict) -> bool:
    host = request.client.host if getattr(request, "client", None) else "local"
    if user["role"] == "teacher" or (user.get("email") or "").lower() in settings.ADMIN_EMAILS:
        return True
    return host in LOCAL and not via_tunnel(request)


def _mask(k: str) -> str | None:
    return f"••••{k[-4:]}" if k else None


def _status(request: Request, user: dict) -> dict:
    return {"gemini": gemini.configured(), "model": settings.GEMINI_MODEL, "key_hint": _mask(settings.GEMINI_API_KEY),
            "models": MODELS, "can_manage": _can_manage(request, user)}


@router.get("/status")
def status(request: Request, user=Depends(current_user)):
    return _status(request, user)


@router.put("/key")
def set_key(body: KeyIn, request: Request, user=Depends(current_user)):
    if not _can_manage(request, user):
        raise HTTPException(403, "Only a teacher, or someone on the computer running CollabIQ, can change the AI key")
    key = re.sub(r"\s+", "", body.key)                       # pasted keys often carry spaces or line breaks
    key = re.sub(r"^(GEMINI_API_KEY|GOOGLE_API_KEY|API_KEY)[=:]", "", key, flags=re.I).strip("\"'`")
    if not re.fullmatch(r"[A-Za-z0-9_.\-]{20,300}", key):
        raise HTTPException(422, "That does not look like a Gemini API key - paste only the key itself "
                                 "(it starts with “AQ.” or “AIza”), nothing before or after it")
    model = body.model if body.model in {m["id"] for m in MODELS} else MODELS[0]["id"]
    ok, msg, secs = gemini.ping(key, model)
    if not ok:
        raise HTTPException(400, f"The key was not saved: {msg}")
    _write_env({"GEMINI_API_KEY": key, "GEMINI_MODEL": model})
    settings.GEMINI_API_KEY, settings.GEMINI_MODEL = key, model
    return {**_status(request, user), "message": f"Gemini connected - {msg}", "seconds": secs}


@router.put("/model")
def set_model(body: ModelIn, request: Request, user=Depends(current_user)):
    if not _can_manage(request, user):
        raise HTTPException(403, "Only a teacher, or someone on the computer running CollabIQ, can change the AI model")
    if body.model not in {m["id"] for m in MODELS}:
        raise HTTPException(422, "Unknown model")
    _write_env({"GEMINI_MODEL": body.model})
    settings.GEMINI_MODEL = body.model
    return _status(request, user)


@router.post("/test")
def test(request: Request, user=Depends(current_user)):
    if not gemini.configured():
        raise HTTPException(400, "No Gemini key is set yet")
    ok, msg, secs = gemini.ping(settings.GEMINI_API_KEY, settings.GEMINI_MODEL)
    return {"ok": ok, "message": msg, "seconds": secs}


@router.delete("/key")
def remove_key(request: Request, user=Depends(current_user)):
    if not _can_manage(request, user):
        raise HTTPException(403, "Only a teacher, or someone on the computer running CollabIQ, can change the AI key")
    _write_env({"GEMINI_API_KEY": ""})
    settings.GEMINI_API_KEY = ""
    return _status(request, user)
