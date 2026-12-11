"""Teacher insights: deadline forecast, originality (cross-team similarity) and the weekly progress report."""
from datetime import date

from fastapi import APIRouter, Depends

from .. import services as S
from ..core.db import get_db, many, one
from ..core.deps import current_user, need_leader_or_teacher, project_access
from ..engine import forecast as F
from ..engine import gemini, report, similarity

router = APIRouter(prefix="/api/projects/{pid}", tags=["insights"])


def _d(s):
    return date.fromisoformat(s[:10]) if s else None


def project_forecast(con, p: dict) -> dict:
    tasks = many(con, "SELECT title, status, due_date, created_at, completed_at, assignee_id FROM tasks WHERE project_id = ?", p["id"])
    return F.forecast(tasks, _d(p.get("start_date")) or _d(p.get("created_at")), _d(p.get("deadline")))


@router.get("/forecast")
def get_forecast(pid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    return project_forecast(con, a["project"])


def _prose_chunks(con, where: str, *args) -> list[dict]:
    return many(con, f"""SELECT c.id AS chunk_id, c.file_id, c.project_id, c.source, c.text, f.filename, f.uploaded_at
                         FROM chunks c JOIN files f ON f.id = c.file_id WHERE c.is_code = 0 AND {where}""", *args)


def project_similarity(con, pid: int) -> dict:
    return similarity.check(_prose_chunks(con, "c.project_id = ?", pid), _prose_chunks(con, "c.project_id != ?", pid))


@router.get("/similarity")
def get_similarity(pid: int, user=Depends(current_user), con=Depends(get_db)):
    """Teachers see the other project's name and text only when they supervise it; students see that a match exists
    and which of their own sentences overlap, never another team's work."""
    a = project_access(con, pid, user)
    r = project_similarity(con, pid)
    mine = {x["project_id"] for x in many(con, "SELECT project_id FROM project_teachers WHERE user_id = ?", user["id"])}
    titles = {x["id"]: x["title"] for x in many(con, "SELECT id, title FROM projects")}
    for m in r["matches"]:
        visible = a["is_teacher"] and m["other_project_id"] in mine
        m["other_project"] = titles.get(m["other_project_id"]) if visible else "Another team's project"
        if not visible:
            m["other_text"] = None
            m["other_file"] = None
            m["other_section"] = None
            m["other_project_id"] = None
            m["uploaded_first"] = None
    r["viewer"] = "teacher" if a["is_teacher"] else "student"
    return r


@router.get("/report")
def get_report(pid: int, days: int = 7, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_leader_or_teacher(a)
    days = max(1, min(days, 90))
    p = a["project"]
    members = S.members_of(con, pid)
    tasks = many(con, "SELECT * FROM tasks WHERE project_id = ?", pid)
    msgs = many(con, "SELECT member_id, text, created_at, classification FROM messages WHERE project_id = ?", pid)
    files = many(con, "SELECT member_id, filename, uploaded_at FROM files WHERE project_id = ?", pid)
    commits = S.commits_with_members(con, p)
    ms = many(con, "SELECT title, due_date FROM milestones WHERE project_id = ?", pid)
    r = report.build(p, members, tasks, msgs, commits, files, S.get_analysis(con, p), project_forecast(con, p), ms, days)
    narrative, note = None, None
    if gemini.configured():
        facts = {k: r[k] for k in ("period", "totals", "completed", "overdue", "upcoming", "next_milestone", "forecast", "flags", "quiet")}
        facts["people"] = [{k: x[k] for k in ("name", "tasks_done", "commits", "files", "work_messages", "done_titles")} for x in r["people"]]
        data, note = gemini.generate(report.REPORT_SYSTEM, str(facts)[:12000], as_json=True)
        if isinstance(data, dict) and data.get("summary"):
            narrative = {"summary": str(data["summary"])[:1500],
                         "recommendations": [str(x)[:300] for x in (data.get("recommendations") or [])][:5], "method": "gemini"}
    r["narrative"] = narrative or template_with_note(r, note)
    return r


def template_with_note(r: dict, note: str | None) -> dict:
    n = report.template_narrative(r)
    if note:
        n["note"] = f"Gemini was not used: {note}"
    return n


@router.get("/insights-summary")
def insights_summary(pid: int, user=Depends(current_user), con=Depends(get_db)):
    """Small summary used on the overview / supervisor cards."""
    a = project_access(con, pid, user)
    fc = project_forecast(con, a["project"])
    return {"forecast": {k: fc[k] for k in ("status", "headline", "on_time_probability", "finish_date", "remaining")}}



# ------------------------------------------------------------------ grade & risk prediction (ML)
def project_predictions(con, p: dict) -> dict:
    from ..engine import predict as P
    from .meetings import attendance
    pid = p["id"]
    an = S.get_analysis(con, p)
    rows = {r["member_id"]: r for r in an.get("members", [])}
    weeks = (an.get("window") or {}).get("weeks") or 1
    viva = S.latest_viva_scores(con, pid)
    att = attendance(con, pid)
    today = date.today().isoformat()
    students = []
    for m in S.members_of(con, pid):
        overdue = one(con, """SELECT COUNT(*) AS n FROM tasks WHERE project_id = ? AND assignee_id = ? AND status != 'done'
                              AND due_date IS NOT NULL AND due_date < ?""", pid, m["id"], today)["n"]
        f, imputed = P.features_for(m, rows.get(m["id"]), weeks, viva.get(m["id"]), att.get(m["id"]), overdue)
        students.append({"member_id": m["id"], "name": m["name"], "features": f, "imputed": imputed})
    r = P.predict(students)
    r["students"].sort(key=lambda s: -s["risk_probability"])
    r["team"] = {"avg_grade": round(sum(s["predicted_grade"] for s in r["students"]) / len(r["students"]), 1) if r["students"] else None,
                 "at_risk": sum(1 for s in r["students"] if s["risk_level"] == "high"),
                 "watch": sum(1 for s in r["students"] if s["risk_level"] == "medium")}
    return r


@router.get("/predictions")
def get_predictions(pid: int, user=Depends(current_user), con=Depends(get_db)):
    """Teachers see every student; a student sees only their own prediction."""
    a = project_access(con, pid, user)
    r = project_predictions(con, a["project"])
    if not a["is_teacher"]:
        me = a["member"]["id"]
        r["students"] = [s for s in r["students"] if s["member_id"] == me]
        r["team"] = None
    r["viewer"] = "teacher" if a["is_teacher"] else "student"
    return r


# ------------------------------------------------------------------ timeline / calendar
@router.get("/timeline")
def get_timeline(pid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    p = a["project"]
    names = {m["id"]: m["name"] for m in S.members_of(con, pid)}
    tasks = [{"id": t["id"], "title": t["title"], "status": t["status"], "assignee_id": t["assignee_id"],
              "assignee": names.get(t["assignee_id"]), "start": t["created_at"][:10], "due": t["due_date"],
              "completed": (t["completed_at"] or "")[:10] or None, "source": t["source"]}
             for t in many(con, "SELECT * FROM tasks WHERE project_id = ? ORDER BY COALESCE(due_date, created_at)", pid)]
    milestones = many(con, "SELECT id, title, due_date FROM milestones WHERE project_id = ? ORDER BY due_date", pid)
    meetings = [{"id": m["id"], "title": m["title"], "at": m["held_at"], "duration_min": m["duration_min"]}
                for m in many(con, "SELECT id, title, held_at, duration_min FROM meetings WHERE project_id = ? ORDER BY held_at", pid)]
    return {"start": (p.get("start_date") or p["created_at"])[:10], "deadline": p.get("deadline"), "today": date.today().isoformat(),
            "members": [{"id": i, "name": n} for i, n in names.items()], "tasks": tasks, "milestones": milestones, "meetings": meetings}
