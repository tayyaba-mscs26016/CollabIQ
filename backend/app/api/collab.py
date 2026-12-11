"""Team chat (with the AI task detector and voice notes), task board and the AI project planner."""
import base64
import binascii
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from .. import services as S
from ..core.db import get_db, insert, many, now, one, update
from ..core.deps import current_user, need_leader_or_teacher, need_member, project_access
from ..config import settings
from ..engine import gemini, nlp, planner
from ..schemas import MessageIn, PlanIn, SuggestionIn, TaskIn, TaskPatch, VoiceIn

router = APIRouter(prefix="/api/projects/{pid}", tags=["collaboration"])


def _msg_out(m: dict) -> dict:
    c = m.get("classification") or {}
    return {"id": m["id"], "member_id": m["member_id"], "author_name": m["author_name"], "text": m["text"],
            "created_at": m["created_at"], "label": c.get("label"), "is_work": c.get("is_work"),
            "cues": c.get("cues", []), "suggestion": m.get("suggestion"), "suggestion_status": m.get("suggestion_status"),
            "voice": bool(m.get("voice")), "duration_s": m.get("duration_s"), "transcript_by": m.get("transcript_by")}


# ------------------------------------------------------------------ chat
@router.get("/messages")
def messages(pid: int, after_id: int = 0, limit: int = 200, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    limit = max(1, min(limit, 500))
    if after_id:
        ms = many(con, "SELECT * FROM messages WHERE project_id = ? AND id > ? ORDER BY id LIMIT ?", pid, after_id, limit)
    else:  # latest page
        ms = many(con, "SELECT * FROM (SELECT * FROM messages WHERE project_id = ? ORDER BY id DESC LIMIT ?) ORDER BY id", pid, limit)
    if ms:
        from .notifications import mark_chat_seen
        mark_chat_seen(con, user["id"], pid, ms[-1]["id"])
    return [_msg_out(m) for m in ms]


def _create_message(con, pid: int, a: dict, user: dict, text: str, extra: dict | None = None) -> dict:
    member = a["member"]
    cls = nlp.classify_message(text)
    suggestion, status = None, "none"
    if member:  # teachers' messages are never turned into tasks
        ms = S.members_of(con, pid)
        det = nlp.detect_task(text, member["id"], [{"id": m["id"], "name": m["name"], "aliases": m.get("aliases") or []} for m in ms],
                              date.today())
        if det["is_task"]:
            suggestion, status = det, "pending"
    mid = insert(con, "messages", {"project_id": pid, "member_id": member["id"] if member else None,
                                   "author_name": (member["name"] if member else user["full_name"] + " (teacher)"),
                                   "text": text, "created_at": now(), "classification": cls,
                                   "suggestion": suggestion, "suggestion_status": status, **(extra or {})})
    S.invalidate(con, pid)
    con.commit()
    return _msg_out(one(con, "SELECT * FROM messages WHERE id = ?", mid))


@router.post("/messages", status_code=201)
def post_message(pid: int, body: MessageIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    text = body.text.strip()
    if not text:
        raise HTTPException(422, "Message is empty")
    return _create_message(con, pid, a, user, text)


@router.post("/messages/voice", status_code=201)
def post_voice(pid: int, body: VoiceIn, user=Depends(current_user), con=Depends(get_db)):
    """Voice note: Gemini turns the audio into text (English / Roman Urdu); the browser's live transcript is the
    fallback. The text then goes through the same classifier and task detector as a typed message."""
    a = project_access(con, pid, user)
    try:
        audio = base64.b64decode(body.audio_b64, validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "The recording could not be read - please try again")
    if len(audio) < 2000:
        raise HTTPException(422, "The recording is empty - hold the mic button and speak")
    text, by, note = None, None, None
    if gemini.configured():
        text, note = gemini.transcribe(body.audio_b64, body.mime if body.mime.startswith("audio/") else "audio/wav")
        by = "gemini" if text else None
    if not text and body.browser_text.strip():
        text, by = body.browser_text.strip()[:2000], "browser"
    if not text:
        raise HTTPException(422, note or "No speech was recognised. Speak clearly, or type the message.")
    folder = Path(settings.MEDIA_DIR) / "voice" / str(pid)
    folder.mkdir(parents=True, exist_ok=True)
    ext = ".wav" if "wav" in body.mime else ".webm"
    name = f"{now().replace(':', '').replace('-', '')[:15]}-{user['id']}{ext}"
    (folder / name).write_bytes(audio)
    out = _create_message(con, pid, a, user, text, {"voice": 1, "audio_path": f"voice/{pid}/{name}",
                                                    "duration_s": round(body.duration_s, 1), "transcript_by": by})
    if note and by == "browser":
        out["note"] = "Gemini could not transcribe this note, so the browser's transcript was used."
    return out


@router.get("/messages/{mid}/audio")
def message_audio(pid: int, mid: int, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    m = one(con, "SELECT audio_path FROM messages WHERE id = ? AND project_id = ?", mid, pid)
    if not m or not m.get("audio_path"):
        raise HTTPException(404, "No voice note on this message")
    base = Path(settings.MEDIA_DIR).resolve()
    f = (base / m["audio_path"]).resolve()
    if base not in f.parents or not f.exists():
        raise HTTPException(404, "The voice note file is missing")
    return FileResponse(f, media_type="audio/wav" if f.suffix == ".wav" else "audio/webm")


@router.delete("/messages/{mid}", status_code=204)
def delete_message(pid: int, mid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    m = one(con, "SELECT * FROM messages WHERE id = ? AND project_id = ?", mid, pid)
    if not m:
        raise HTTPException(404, "Message not found")
    own = a["member"] and m["member_id"] == a["member"]["id"]
    if not (own or a["is_leader"]):
        raise HTTPException(403, "You can only delete your own messages")
    if m.get("audio_path"):
        try:
            (Path(settings.MEDIA_DIR) / m["audio_path"]).unlink(missing_ok=True)
        except OSError:
            pass
    con.execute("DELETE FROM messages WHERE id = ?", (mid,))
    S.invalidate(con, pid)
    con.commit()


@router.post("/messages/{mid}/suggestion")
def handle_suggestion(pid: int, mid: int, body: SuggestionIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_member(a)
    m = one(con, "SELECT * FROM messages WHERE id = ? AND project_id = ?", mid, pid)
    if not m or not m.get("suggestion"):
        raise HTTPException(404, "No task suggestion on this message")
    if m["suggestion_status"] != "pending":
        raise HTTPException(409, "This suggestion was already handled")
    if body.action == "dismiss":
        update(con, "messages", mid, {"suggestion_status": "dismissed"})
        con.commit()
        return {"status": "dismissed"}
    s = m["suggestion"]
    assignee = body.assignee_id if body.assignee_id is not None else s.get("assignee_id")
    if assignee is not None and not one(con, "SELECT id FROM members WHERE id = ? AND project_id = ?", assignee, pid):
        raise HTTPException(422, "Assignee is not in this team")
    tid = insert(con, "tasks", {"project_id": pid, "title": (body.title or s.get("title") or "Task from chat")[:140],
                                "description": f"From team chat: “{m['text'][:300]}”", "assignee_id": assignee,
                                "created_by": a["member"]["id"], "status": "todo",
                                "due_date": body.due_date or s.get("due_date"), "created_at": now(), "source": "chat"})
    update(con, "messages", mid, {"suggestion_status": "accepted"})
    S.invalidate(con, pid)
    con.commit()
    return {"status": "accepted", "task": _task(con, tid)}


# ------------------------------------------------------------------ tasks
def _task(con, tid: int) -> dict:
    return one(con, """SELECT t.*, m.name AS assignee_name FROM tasks t LEFT JOIN members m ON m.id = t.assignee_id
                       WHERE t.id = ?""", tid)


@router.get("/tasks")
def tasks(pid: int, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    ts = many(con, """SELECT t.*, m.name AS assignee_name FROM tasks t LEFT JOIN members m ON m.id = t.assignee_id
                      WHERE t.project_id = ? ORDER BY CASE t.status WHEN 'doing' THEN 0 WHEN 'todo' THEN 1 ELSE 2 END,
                      COALESCE(t.due_date, '9999'), t.id""", pid)
    today = date.today().isoformat()
    for t in ts:
        t["overdue"] = bool(t["status"] != "done" and t["due_date"] and t["due_date"] < today)
        t["late"] = bool(t["status"] == "done" and t["due_date"] and t["completed_at"] and t["completed_at"][:10] > t["due_date"])
    return ts


def _check_assignee(con, pid, aid):
    if aid is not None and not one(con, "SELECT id FROM members WHERE id = ? AND project_id = ?", aid, pid):
        raise HTTPException(422, "Assignee is not in this team")


@router.post("/tasks", status_code=201)
def add_task(pid: int, body: TaskIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    if not (a["member"] or a["is_teacher"]):
        raise HTTPException(403, "Not allowed")
    _check_assignee(con, pid, body.assignee_id)
    data = body.model_dump() | {"project_id": pid, "created_by": (a["member"] or {}).get("id"), "created_at": now(),
                                "source": "manual" if a["member"] else "teacher"}
    if body.status == "done":
        data["completed_at"] = now()
    tid = insert(con, "tasks", data)
    S.invalidate(con, pid)
    con.commit()
    return _task(con, tid)


@router.patch("/tasks/{tid}")
def edit_task(pid: int, tid: int, body: TaskPatch, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    t = one(con, "SELECT * FROM tasks WHERE id = ? AND project_id = ?", tid, pid)
    if not t:
        raise HTTPException(404, "Task not found")
    if not (a["member"] or a["is_teacher"]):
        raise HTTPException(403, "Not allowed")
    data = body.model_dump(exclude_unset=True, exclude={"clear_due"})
    if "assignee_id" in data:
        _check_assignee(con, pid, data["assignee_id"])
    if body.clear_due:
        data["due_date"] = None
    if "status" in data and data["status"] != t["status"]:
        data["completed_at"] = now() if data["status"] == "done" else None
    update(con, "tasks", tid, data)
    S.invalidate(con, pid)
    con.commit()
    return _task(con, tid)


@router.delete("/tasks/{tid}", status_code=204)
def delete_task(pid: int, tid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    t = one(con, "SELECT * FROM tasks WHERE id = ? AND project_id = ?", tid, pid)
    if not t:
        raise HTTPException(404, "Task not found")
    own = a["member"] and t["created_by"] == a["member"]["id"]
    if not (own or a["is_leader"] or a["is_teacher"]):
        raise HTTPException(403, "Only the task's creator, the leader or the teacher can delete it")
    con.execute("DELETE FROM tasks WHERE id = ?", (tid,))
    S.invalidate(con, pid)
    con.commit()


# ------------------------------------------------------------------ AI planner
@router.post("/plan")
def plan(pid: int, body: PlanIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    p = a["project"]
    if body.apply:
        need_leader_or_teacher(a)
        if not body.tasks:
            raise HTTPException(422, "No tasks to add")
        ids = []
        for t in body.tasks:
            _check_assignee(con, pid, t.assignee_id)
            ids.append(insert(con, "tasks", {"project_id": pid, "title": t.title, "assignee_id": t.assignee_id,
                                             "due_date": t.due_date, "status": "todo", "created_at": now(),
                                             "created_by": (a["member"] or {}).get("id"), "source": "planner"}))
        S.invalidate(con, pid)
        con.commit()
        return {"added": len(ids)}
    desc = (body.description or p.get("description") or p["title"]).strip()
    start = date.fromisoformat(p["start_date"]) if p.get("start_date") else date.today()
    start = max(start, date.today())
    deadline = date.fromisoformat(p["deadline"]) if p.get("deadline") else None
    ms = [{"id": m["id"], "name": m["name"], "skills": m.get("skills") or [], "role_in_team": m.get("role_in_team")}
          for m in S.members_of(con, pid)]
    tasks_, method, err = planner.plan(desc, ms, start, deadline)
    names = {m["id"]: m["name"] for m in ms}
    for t in tasks_:
        t["assignee_name"] = names.get(t["assignee_id"])
    return {"tasks": tasks_, "method": method, "note": (f"Gemini unavailable ({err}) - used the built-in planner" if err else None)}
