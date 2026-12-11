"""Team meetings: schedule, attendance, notes (typed, dictated or recorded) and AI minutes with action items."""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException

from .. import services as S
from ..core.db import get_db, insert, many, now, one, update
from ..core.deps import current_user, project_access
from ..engine import gemini, minutes
from ..schemas import ActionAcceptIn, AudioIn, MeetingIn, MeetingPatch

router = APIRouter(prefix="/api/projects/{pid}/meetings", tags=["meetings"])


def _status(m: dict) -> str:
    try:
        start = datetime.fromisoformat(m["held_at"][:16])
    except ValueError:
        return "done"
    return "upcoming" if start > datetime.now() else "done"


def _out(m: dict, members: dict) -> dict:
    att = [a for a in (m.get("attendees") or []) if a in members]
    return {"id": m["id"], "title": m["title"], "held_at": m["held_at"], "duration_min": m["duration_min"],
            "agenda": m.get("agenda") or "", "notes": m.get("notes") or "", "attendees": att,
            "attendee_names": [members[a] for a in att], "minutes": m.get("minutes"), "minutes_at": m.get("minutes_at"),
            "status": _status(m), "created_at": m["created_at"]}


def attendance(con, pid: int) -> dict:
    """member_id -> share of past meetings attended (None when the team logged no past meetings)."""
    past = [m for m in many(con, "SELECT held_at, attendees FROM meetings WHERE project_id = ?", pid) if _status(m) == "done"]
    if not past:
        return {}
    ids = [m["id"] for m in S.members_of(con, pid)]
    return {i: round(sum(1 for m in past if i in (m.get("attendees") or [])) / len(past), 3) for i in ids}


@router.get("")
def list_meetings(pid: int, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    members = {m["id"]: m["name"] for m in S.members_of(con, pid)}
    ms = many(con, "SELECT * FROM meetings WHERE project_id = ? ORDER BY held_at DESC", pid)
    att = attendance(con, pid)
    return {"meetings": [_out(m, members) for m in ms],
            "attendance": [{"member_id": i, "name": members[i], "rate": r} for i, r in att.items()]}


def _check_attendees(con, pid: int, ids: list[int]) -> list[int]:
    valid = {m["id"] for m in S.members_of(con, pid)}
    return sorted({i for i in ids if i in valid})


@router.post("", status_code=201)
def create_meeting(pid: int, body: MeetingIn, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    mid = insert(con, "meetings", {"project_id": pid, "title": body.title.strip(), "held_at": body.held_at[:16],
                                   "duration_min": body.duration_min, "agenda": body.agenda, "notes": body.notes,
                                   "attendees": _check_attendees(con, pid, body.attendees), "created_by": user["id"],
                                   "created_at": now()})
    con.commit()
    members = {m["id"]: m["name"] for m in S.members_of(con, pid)}
    return _out(one(con, "SELECT * FROM meetings WHERE id = ?", mid), members)


def _get(con, pid: int, mid: int) -> dict:
    m = one(con, "SELECT * FROM meetings WHERE id = ? AND project_id = ?", mid, pid)
    if not m:
        raise HTTPException(404, "Meeting not found")
    return m


@router.patch("/{mid}")
def patch_meeting(pid: int, mid: int, body: MeetingPatch, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    _get(con, pid, mid)
    data = body.model_dump(exclude_none=True)
    if "attendees" in data:
        data["attendees"] = _check_attendees(con, pid, data["attendees"])
    if "held_at" in data:
        data["held_at"] = data["held_at"][:16]
    update(con, "meetings", mid, data)
    con.commit()
    members = {m["id"]: m["name"] for m in S.members_of(con, pid)}
    return _out(_get(con, pid, mid), members)


@router.delete("/{mid}", status_code=204)
def delete_meeting(pid: int, mid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    m = _get(con, pid, mid)
    if not (a["is_leader"] or a["is_teacher"] or m["created_by"] == user["id"]):
        raise HTTPException(403, "Only the person who added it, the team leader or the teacher can delete a meeting")
    con.execute("DELETE FROM meetings WHERE id = ?", (mid,))
    con.commit()


@router.post("/{mid}/minutes")
def make_minutes(pid: int, mid: int, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    m = _get(con, pid, mid)
    if len((m.get("notes") or "").split()) < 5:
        raise HTTPException(422, "Write (or dictate) a few lines of meeting notes first")
    members = S.members_of(con, pid)
    held = date.fromisoformat(m["held_at"][:10])
    att = len([a for a in (m.get("attendees") or []) if a in {x["id"] for x in members}])
    result, note = None, None
    if gemini.configured():
        system = minutes.SYSTEM.replace("{members}", ", ".join(x["name"] for x in members)).replace("{date}", held.isoformat())
        data, note = gemini.generate(system, f"Meeting: {m['title']}\nAgenda: {m.get('agenda') or '-'}\nNotes:\n{m['notes']}"[:15000],
                                     as_json=True)
        result = minutes.from_gemini(data, members)
    if result is None:
        result = minutes.build(m["notes"], members, held, att)
        if note:
            result["note"] = f"Gemini was not used: {note}"
    for a in result["action_items"]:
        a["status"] = "open"
    update(con, "meetings", mid, {"minutes": result, "minutes_at": now()})
    con.commit()
    return _out(_get(con, pid, mid), {x["id"]: x["name"] for x in members})


@router.post("/{mid}/actions/{idx}")
def accept_action(pid: int, mid: int, idx: int, body: ActionAcceptIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    m = _get(con, pid, mid)
    mins = m.get("minutes") or {}
    items = mins.get("action_items") or []
    if not 0 <= idx < len(items):
        raise HTTPException(404, "Action item not found")
    it = items[idx]
    if it.get("status") == "added":
        raise HTTPException(409, "Already on the task board")
    valid = {x["id"] for x in S.members_of(con, pid)}
    assignee = body.assignee_id if body.assignee_id in valid else (it.get("assignee_id") if it.get("assignee_id") in valid else None)
    tid = insert(con, "tasks", {"project_id": pid, "title": (body.title or it["task"])[:200], "assignee_id": assignee,
                                "created_by": a["member"]["id"] if a["member"] else None, "status": "todo",
                                "due_date": body.due_date or it.get("due_date"), "created_at": now(), "source": "meeting",
                                "description": f"From meeting: {m['title']} ({m['held_at'][:10]})"})
    it.update({"status": "added", "task_id": tid})
    update(con, "meetings", mid, {"minutes": mins})
    S.invalidate(con, pid)
    con.commit()
    return _out(_get(con, pid, mid), {x["id"]: x["name"] for x in S.members_of(con, pid)})


@router.post("/transcribe")
def transcribe(pid: int, body: AudioIn, user=Depends(current_user), con=Depends(get_db)):
    """Recorded meeting audio -> text (needs Gemini; the browser's dictation works without it)."""
    project_access(con, pid, user)
    if not gemini.configured():
        raise HTTPException(503, "Recording needs Gemini. Use Dictate (browser speech) instead, or connect Gemini in AI settings.")
    text, err = gemini.transcribe(body.audio_b64, body.mime)
    if not text:
        raise HTTPException(422, err or "No speech was recognised")
    return {"text": text}
