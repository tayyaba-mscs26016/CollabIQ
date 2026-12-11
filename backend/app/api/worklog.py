"""Work log: what each student actually did, with dates.

The teacher (and the team leader) can open any member; a student sees only their own log.
Viva results stay private: they are shown only to the teacher and to the student themselves.
"""
from collections import Counter
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException

from .. import services as S
from ..core.db import get_db, many
from ..core.deps import current_user, project_access
from ..engine import identity
from ..engine.nlp import classify_message
from .meetings import _status as meeting_status

router = APIRouter(prefix="/api/projects/{pid}", tags=["worklog"])

TYPES = ("task", "commit", "file", "message", "meeting", "submission", "viva")


def _day(s) -> str:
    return (s or "")[:10]


def _is_work(m: dict) -> bool:
    c = m.get("classification") or classify_message(m.get("text") or "")
    return bool(c.get("is_work"))


def _load(con, project: dict) -> dict:
    pid = project["id"]
    mapping = S.git_mapping(con, project)
    commits = []
    for c in many(con, "SELECT hash, author, email, date, message, files, effort FROM commits WHERE project_id = ?", pid):
        c["member_id"] = mapping.get(identity.author_key(c["author"], c["email"]), {}).get("member_id")
        commits.append(c)
    return {
        "commits": commits,
        "tasks": many(con, "SELECT * FROM tasks WHERE project_id = ?", pid),
        "files": many(con, "SELECT id, member_id, filename, kind, words, uploaded_at, purpose FROM files WHERE project_id = ?", pid),
        "messages": many(con, "SELECT * FROM messages WHERE project_id = ? ORDER BY id", pid),
        "meetings": many(con, "SELECT id, title, held_at, duration_min, attendees FROM meetings WHERE project_id = ?", pid),
        "submissions": many(con, """SELECT s.*, m.title AS milestone, f.filename FROM submissions s
                                    JOIN milestones m ON m.id = s.milestone_id LEFT JOIN files f ON f.id = s.file_id
                                    WHERE s.project_id = ?""", pid),
        "vivas": many(con, "SELECT * FROM viva_sessions WHERE project_id = ? AND status = 'finished'", pid),
    }


def _summary(d: dict, mid: int, show_viva: bool) -> dict:
    today = date.today().isoformat()
    mine = [t for t in d["tasks"] if t["assignee_id"] == mid]
    done = [t for t in mine if t["status"] == "done"]
    commits = [c for c in d["commits"] if c["member_id"] == mid]
    msgs = [m for m in d["messages"] if m["member_id"] == mid]
    past = [m for m in d["meetings"] if meeting_status(m) == "done"]
    attended = [m for m in past if mid in (m.get("attendees") or [])]
    days = ({_day(t["completed_at"]) for t in done} | {_day(c["date"]) for c in commits}
            | {_day(f["uploaded_at"]) for f in d["files"] if f["member_id"] == mid} | {_day(m["created_at"]) for m in msgs}
            | {_day(s["submitted_at"]) for s in d["submissions"] if s["member_id"] == mid}) - {""}
    out = {
        "tasks_assigned": len(mine),
        "tasks_done": len(done),
        "tasks_open": len(mine) - len(done),
        "tasks_overdue": sum(1 for t in mine if t["status"] != "done" and t["due_date"] and t["due_date"] < today),
        "tasks_late": sum(1 for t in done if t["due_date"] and t["completed_at"] and _day(t["completed_at"]) > t["due_date"]),
        "commits": len(commits),
        "lines": sum(((c.get("effort") or {}).get("capped_lines") or 0) for c in commits),
        "files": sum(1 for f in d["files"] if f["member_id"] == mid),
        "messages": len(msgs),
        "work_messages": sum(1 for m in msgs if _is_work(m)),
        "voice_notes": sum(1 for m in msgs if m.get("voice")),
        "meetings_attended": len(attended),
        "meetings_past": len(past),
        "submissions": sum(1 for s in d["submissions"] if s["member_id"] == mid),
        "active_days": len(days),
        "last_active": max(days) if days else None,
        "viva": None,
    }
    if show_viva:
        vs = [v for v in d["vivas"] if v["member_id"] == mid]
        best = None
        for v in vs:
            val = v["teacher_marks"] if v["teacher_marks"] is not None else (v.get("summary") or {}).get("understanding")
            if val is not None and (best is None or (v["mode"] == "official", val) > (best["mode"] == "official", best["score"])):
                best = {"score": round(float(val), 1), "mode": v["mode"]}
        out["viva"] = best
        out["vivas"] = len(vs)
    return out


def _events(d: dict, mid: int, show_viva: bool) -> list[dict]:
    ev = []
    for t in d["tasks"]:
        if t["assignee_id"] == mid and t["status"] == "done" and t["completed_at"]:
            late = bool(t["due_date"] and _day(t["completed_at"]) > t["due_date"])
            ev.append({"at": t["completed_at"], "type": "task", "title": f"Completed task: {t['title']}",
                       "detail": (f"Due {t['due_date']}" if t["due_date"] else "No due date") + (" (late)" if late else ""),
                       "tone": "warn" if late else "good"})
        if t["created_by"] == mid:
            who = "" if t["assignee_id"] in (None, mid) else " for a teammate"
            ev.append({"at": t["created_at"], "type": "task", "title": f"Created task{who}: {t['title']}",
                       "detail": f"Source: {t.get('source') or 'manual'}", "tone": "neutral"})
    for c in d["commits"]:
        if c["member_id"] == mid:
            files = c.get("files") or []
            lines = (c.get("effort") or {}).get("capped_lines")
            bits = [f"{len(files)} file{'s' if len(files) != 1 else ''}"] + ([f"{lines} lines"] if lines is not None else [])
            ev.append({"at": c["date"], "type": "commit", "title": (c["message"] or "").splitlines()[0][:140] or "(no message)",
                       "detail": f"{(c['hash'] or '')[:7]} · " + " · ".join(bits), "files": [f.get("path") if isinstance(f, dict) else str(f) for f in files[:8]], "tone": "neutral"})
    for f in d["files"]:
        if f["member_id"] == mid:
            words = f" · {f['words']} words" if f.get("words") else ""
            ev.append({"at": f["uploaded_at"], "type": "file", "title": f"Uploaded {f['filename']}",
                       "detail": f"{f.get('kind') or 'file'}{words}", "tone": "neutral"})
    for m in d["messages"]:
        if m["member_id"] == mid and _is_work(m):
            ev.append({"at": m["created_at"], "type": "message", "title": ("Voice note: " if m.get("voice") else "") + m["text"][:220],
                       "detail": (m.get("classification") or classify_message(m["text"])).get("label", "work"), "tone": "neutral"})
    for m in d["meetings"]:
        if meeting_status(m) != "done":
            continue
        here = mid in (m.get("attendees") or [])
        ev.append({"at": m["held_at"], "type": "meeting", "title": ("Attended: " if here else "Missed: ") + m["title"],
                   "detail": f"{m.get('duration_min') or 30} min", "tone": "good" if here else "bad"})
    for s in d["submissions"]:
        if s["member_id"] == mid:
            marks = f" · {s['marks']:g} marks" if s.get("marks") is not None else ""
            ev.append({"at": s["submitted_at"], "type": "submission", "title": f"Submitted milestone: {s['milestone']}",
                       "detail": f"{s.get('filename') or 'no file'} · {s.get('status') or 'submitted'}{marks}",
                       "note": s.get("feedback") or s.get("note"), "tone": "good"})
    if show_viva:
        for v in d["vivas"]:
            if v["member_id"] == mid:
                val = v["teacher_marks"] if v["teacher_marks"] is not None else (v.get("summary") or {}).get("understanding")
                ev.append({"at": v["finished_at"] or v["created_at"], "type": "viva",
                           "title": f"{'Official' if v['mode'] == 'official' else 'Practice'} viva finished",
                           "detail": f"Score {round(float(val))}/100" if val is not None else "Not scored yet",
                           "note": v.get("teacher_comment"), "tone": "neutral"})
    ev.sort(key=lambda e: (e["at"] or "")[:19], reverse=True)
    return ev


def _daily(events: list[dict], days: int = 56) -> list[dict]:
    """Counts per day for the last `days` days (meetings missed are not activity)."""
    counts = Counter(_day(e["at"]) for e in events if e["tone"] != "bad")
    start = date.today() - timedelta(days=days - 1)
    return [{"date": (start + timedelta(i)).isoformat(), "count": counts.get((start + timedelta(i)).isoformat(), 0)}
            for i in range(days)]


@router.get("/worklog")
def worklog(pid: int, member_id: int | None = None, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    me = a["member"]["id"] if a["member"] else None
    see_all = a["is_teacher"] or a["is_leader"]
    members = S.members_of(con, pid)
    visible = members if see_all else [m for m in members if m["id"] == me]
    if member_id is None:
        member_id = me if me is not None else (visible[0]["id"] if visible else None)
    if member_id is not None and member_id not in {m["id"] for m in visible}:
        raise HTTPException(403, "You can only see your own work log")
    d = _load(con, a["project"])

    team = []
    for m in visible:
        s = _summary(d, m["id"], a["is_teacher"] or m["id"] == me)
        team.append({"member_id": m["id"], "name": m["name"], "role_in_team": m.get("role_in_team"),
                     "is_leader": bool(m.get("is_leader")), **s})

    out = {"can_see_all": see_all, "is_teacher": a["is_teacher"], "team": team, "member": None,
           "summary": None, "events": [], "daily": []}
    if member_id is not None:
        show_viva = a["is_teacher"] or member_id == me
        m = next(x for x in members if x["id"] == member_id)
        ev = _events(d, member_id, show_viva)
        out.update(member={"id": m["id"], "name": m["name"], "email": m.get("email"), "role_in_team": m.get("role_in_team"),
                           "skills": m.get("skills") or [], "is_leader": bool(m.get("is_leader"))},
                   summary=_summary(d, member_id, show_viva), events=ev, daily=_daily(ev))
    return out
