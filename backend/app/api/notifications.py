"""Notifications & reminders, worked out live from each project's data (nothing to schedule or keep in sync).

Every notification has a stable key (e.g. "due:12:2026-12-07"), so "read" survives refreshes and a changed
deadline produces a fresh reminder. Students get their own deadlines, new tasks, team chat, meetings and
milestones; leaders also get team-wide overdue work; teachers get submissions to review, teams at risk and
students the prediction model flags.
"""
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends

from .. import services as S
from ..core.db import get_db, many, now, one
from ..core.deps import current_user
from ..schemas import ReadIn

router = APIRouter(prefix="/api/notifications", tags=["notifications"])

SOON_DAYS = 2


def _projects(con, user):
    if user["role"] == "teacher":
        return many(con, """SELECT p.*, NULL AS member_id, 0 AS is_leader, 1 AS is_teacher FROM projects p
                            JOIN project_teachers t ON t.project_id = p.id WHERE t.user_id = ?""", user["id"])
    return many(con, """SELECT p.*, m.id AS member_id, m.is_leader AS is_leader, 0 AS is_teacher FROM projects p
                        JOIN members m ON m.project_id = p.id WHERE m.user_id = ?""", user["id"])


def _d(s):
    try:
        return date.fromisoformat(s[:10]) if s else None
    except ValueError:
        return None


def build(con, user: dict, today: date | None = None) -> list[dict]:
    today = today or date.today()
    out: list[dict] = []

    def add(key, kind, level, title, body, p, link, at):
        out.append({"key": key, "type": kind, "level": level, "title": title, "body": body, "project_id": p["id"],
                    "project": p["title"].split(" - ")[0].split(" (")[0], "link": link, "at": at})

    for p in _projects(con, user):
        pid, base = p["id"], f"/p/{p['id']}"
        mine = p["member_id"]
        tasks = many(con, "SELECT * FROM tasks WHERE project_id = ?", pid)
        # ---- my tasks: overdue, due soon, newly assigned
        for t in tasks:
            due = _d(t["due_date"])
            if t["status"] == "done":
                continue
            if mine and t["assignee_id"] == mine:
                if due and due < today:
                    add(f"overdue:{t['id']}:{t['due_date']}", "overdue", "high", "Task overdue",
                        f"“{t['title']}” was due {due.strftime('%d %b')}.", p, f"{base}/tasks", f"{t['due_date']}T09:00:00")
                elif due and due <= today + timedelta(days=SOON_DAYS):
                    when = "today" if due == today else "tomorrow" if due == today + timedelta(days=1) else due.strftime("%a %d %b")
                    add(f"due:{t['id']}:{t['due_date']}", "due_soon", "medium", f"Due {when}", f"“{t['title']}”", p,
                        f"{base}/tasks", f"{(due - timedelta(days=SOON_DAYS)).isoformat()}T09:00:00")
                if t["created_by"] != mine and _d(t["created_at"]) and _d(t["created_at"]) >= today - timedelta(days=7):
                    add(f"assigned:{t['id']}", "assigned", "info", "New task for you", f"“{t['title']}”"
                        + (f" · due {due.strftime('%d %b')}" if due else ""), p, f"{base}/tasks", t["created_at"])
        # ---- leader: team overdue summary (one per day)
        if p["is_leader"] or p["is_teacher"]:
            late = [t for t in tasks if t["status"] != "done" and _d(t["due_date"]) and _d(t["due_date"]) < today]
            if p["is_leader"] and late:
                add(f"teamlate:{pid}:{today.isoformat()}", "team_overdue", "medium", f"{len(late)} overdue task(s) in the team",
                    "Oldest: “" + sorted(late, key=lambda x: x["due_date"])[0]["title"] + "”", p, f"{base}/tasks",
                    f"{today.isoformat()}T08:00:00")
        # ---- chat: unread messages from others
        seen = one(con, "SELECT last_id FROM chat_seen WHERE user_id = ? AND project_id = ?", user["id"], pid)
        last = seen["last_id"] if seen else 0
        new = many(con, """SELECT id, author_name, text, created_at FROM messages WHERE project_id = ? AND id > ?
                           AND (member_id IS NULL OR member_id != ?) ORDER BY id""", pid, last, mine or -1)
        if seen is None:
            new = [m for m in new if _d(m["created_at"]) and _d(m["created_at"]) >= today - timedelta(days=3)]
        if new:
            m = new[-1]
            add(f"chat:{pid}:{m['id']}", "chat", "info", f"{len(new)} new message(s)", f"{m['author_name']}: {m['text'][:90]}",
                p, f"{base}/chat", m["created_at"])
        # ---- meetings within the next 24 h
        for mt in many(con, "SELECT id, title, held_at FROM meetings WHERE project_id = ?", pid):
            try:
                start = datetime.fromisoformat(mt["held_at"][:16])
            except ValueError:
                continue
            if datetime.now() <= start <= datetime.now() + timedelta(hours=24):
                add(f"meet:{mt['id']}:{mt['held_at']}", "meeting", "medium", "Meeting soon",
                    f"“{mt['title']}” at {start.strftime('%a %H:%M')}", p, f"{base}/meetings",
                    (start - timedelta(hours=24)).isoformat(timespec="seconds"))
        # ---- milestones in the next 7 days without a submission
        for ms in many(con, "SELECT * FROM milestones WHERE project_id = ?", pid):
            due = _d(ms["due_date"])
            if due and today <= due <= today + timedelta(days=7) and not one(
                    con, "SELECT 1 AS x FROM submissions WHERE milestone_id = ?", ms["id"]):
                add(f"ms:{ms['id']}:{ms['due_date']}", "milestone", "medium", f"{ms['title']} due in {(due - today).days} day(s)",
                    "Nothing submitted yet.", p, f"{base}/milestones", f"{(due - timedelta(days=7)).isoformat()}T09:00:00")
        # ---- teacher: submissions to review, team at risk, students at risk
        if p["is_teacher"]:
            for s in many(con, """SELECT s.id, s.submitted_at, m.title FROM submissions s JOIN milestones m ON m.id = s.milestone_id
                                  WHERE s.project_id = ? AND s.status = 'submitted'""", pid):
                add(f"sub:{s['id']}", "review", "medium", "Submission to review", f"{s['title']}", p, f"{base}/milestones",
                    s["submitted_at"])
            from .insights import project_forecast   # local import: insights imports this package's siblings
            fc = project_forecast(con, p)
            if fc["status"] in ("late", "at_risk", "stalled", "overdue"):
                monday = today - timedelta(days=today.weekday())
                add(f"risk:{pid}:{fc['status']}:{monday.isoformat()}", "team_risk", "high" if fc["status"] != "at_risk" else "medium",
                    "Team may miss the deadline", fc["headline"], p, f"{base}/overview", f"{monday.isoformat()}T08:00:00")
            try:
                from .insights import project_predictions
                pr = project_predictions(con, p)
                hi = [s for s in pr["students"] if s["risk_level"] == "high"]
                if hi:
                    monday = today - timedelta(days=today.weekday())
                    add(f"pred:{pid}:{monday.isoformat()}:{','.join(str(s['member_id']) for s in hi)}", "student_risk", "high",
                        f"{len(hi)} student(s) at risk", ", ".join(s["name"] for s in hi) + " - see Predictions.", p,
                        f"{base}/predictions", f"{monday.isoformat()}T08:00:00")
            except Exception:   # noqa: BLE001 - a notification must never break the bell
                pass
    reads = {r["key"] for r in many(con, "SELECT key FROM notification_reads WHERE user_id = ?", user["id"])}
    for n in out:
        n["read"] = n["key"] in reads
    out.sort(key=lambda n: n["at"] or "", reverse=True)
    out.sort(key=lambda n: n["read"])
    return out[:60]


@router.get("")
def notifications(user=Depends(current_user), con=Depends(get_db)):
    items = build(con, user)
    return {"items": items, "unread": sum(1 for n in items if not n["read"])}


@router.post("/read")
def mark_read(body: ReadIn, user=Depends(current_user), con=Depends(get_db)):
    keys = [n["key"] for n in build(con, user)] if body.all else body.keys
    stamp = now()
    con.executemany("INSERT OR IGNORE INTO notification_reads (user_id, key, read_at) VALUES (?, ?, ?)",
                    [(user["id"], k[:200], stamp) for k in keys])
    con.commit()
    return {"ok": True, "marked": len(keys)}


def mark_chat_seen(con, user_id: int, pid: int, last_id: int) -> None:
    con.execute("""INSERT INTO chat_seen (user_id, project_id, last_id) VALUES (?, ?, ?)
                   ON CONFLICT(user_id, project_id) DO UPDATE SET last_id = MAX(last_id, excluded.last_id)""",
                (user_id, pid, last_id))
    con.commit()
