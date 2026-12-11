"""Projects, members, joining with codes, contribution analysis, milestones, grading, teacher overview."""
import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from .. import services as S
from ..core.db import get_db, insert, many, now, one, update
from ..core.deps import current_user, need_leader_or_teacher, need_teacher, project_access
from ..engine import grading
from ..schemas import GradingIn, JoinIn, MemberIn, MilestoneIn, ProjectIn, ProjectPatch, ReviewIn

router = APIRouter(prefix="/api", tags=["projects"])


def project_out(con, p: dict, a) -> dict:
    pid = p["id"]
    counts = one(con, """SELECT (SELECT COUNT(*) FROM members WHERE project_id = :p) AS members,
                                (SELECT COUNT(*) FROM tasks WHERE project_id = :p) AS tasks,
                                (SELECT COUNT(*) FROM tasks WHERE project_id = :p AND status = 'done') AS tasks_done,
                                (SELECT COUNT(*) FROM messages WHERE project_id = :p) AS messages,
                                (SELECT COUNT(*) FROM commits WHERE project_id = :p) AS commits,
                                (SELECT COUNT(*) FROM files WHERE project_id = :p) AS files""".replace(":p", str(int(pid))))
    teachers = many(con, "SELECT u.id, u.full_name, u.email FROM project_teachers t JOIN users u ON u.id = t.user_id WHERE t.project_id = ?", pid)
    out = {k: p[k] for k in ("id", "title", "course", "description", "start_date", "deadline", "created_at", "is_demo")}
    out.update(counts=counts, teachers=teachers, my_member_id=(a["member"] or {}).get("id"),
               is_teacher=a["is_teacher"], is_leader=a["is_leader"], member_code=p["member_code"],
               teacher_code=p["teacher_code"] if (a["is_leader"] or a["is_teacher"]) else None)
    return out


def member_out(m: dict) -> dict:
    return {k: m.get(k) for k in ("id", "name", "email", "aliases", "skills", "role_in_team", "is_leader", "user_id")} | \
           {"has_account": m.get("user_id") is not None}


# ------------------------------------------------------------------ projects
@router.get("/projects")
def my_projects(user=Depends(current_user), con=Depends(get_db)):
    ps = many(con, """SELECT DISTINCT p.* FROM projects p
                      LEFT JOIN members m ON m.project_id = p.id AND m.user_id = :u
                      LEFT JOIN project_teachers t ON t.project_id = p.id AND t.user_id = :u
                      WHERE m.id IS NOT NULL OR t.user_id IS NOT NULL ORDER BY p.created_at DESC""".replace(":u", str(int(user["id"]))))
    out = []
    for p in ps:
        a = project_access(con, p["id"], user)
        item = project_out(con, p, a)
        an = one(con, "SELECT result FROM analyses WHERE project_id = ?", p["id"])
        if an and an["result"]:
            r = an["result"]
            item["balance"] = r["team"]["balance"]
            item["gini"] = r["team"]["gini"]
            item["flags"] = sum(len(m["flags"]) for m in r["members"] if any(f["level"] == "high" for f in m["flags"]))
        out.append(item)
    return out


@router.post("/projects", status_code=201)
def create_project(body: ProjectIn, user=Depends(current_user), con=Depends(get_db)):
    pid = insert(con, "projects", {"title": body.title.strip(), "course": body.course, "description": body.description,
                                   "start_date": body.start_date or now()[:10], "deadline": body.deadline,
                                   "member_code": S.code(), "teacher_code": "T" + S.code(5), "created_by": user["id"],
                                   "settings": {"rubric": grading.DEFAULT_RUBRIC}, "created_at": now()})
    if user["role"] == "teacher":
        con.execute("INSERT INTO project_teachers (project_id, user_id) VALUES (?, ?)", (pid, user["id"]))
    else:
        S.add_member(con, pid, user["full_name"], user_id=user["id"], email=user["email"], leader=True, role_in_team="Team lead")
    for title, key, days in (("Proposal & SRS", "proposal", None), ("Mid evaluation", "mid", None), ("Final report & product", "final", body.deadline)):
        insert(con, "milestones", {"project_id": pid, "title": title, "component_key": key, "due_date": days, "created_at": now()})
    con.commit()
    p = one(con, "SELECT * FROM projects WHERE id = ?", pid)
    return project_out(con, p, project_access(con, pid, user))


@router.get("/projects/{pid}")
def get_project(pid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    out = project_out(con, a["project"], a)
    out["members"] = [member_out(m) for m in S.members_of(con, pid)]
    return out


@router.patch("/projects/{pid}")
def patch_project(pid: int, body: ProjectPatch, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_leader_or_teacher(a)
    update(con, "projects", pid, body.model_dump(exclude_unset=True))
    con.commit()
    return get_project(pid, user, con)


@router.delete("/projects/{pid}", status_code=204)
def delete_project(pid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    if a["project"]["created_by"] != user["id"]:
        raise HTTPException(403, "Only the person who created the project can delete it")
    con.execute("DELETE FROM projects WHERE id = ?", (pid,))
    con.commit()


@router.post("/projects/join")
def join(body: JoinIn, user=Depends(current_user), con=Depends(get_db)):
    c = body.code.strip().upper()
    p = one(con, "SELECT * FROM projects WHERE member_code = ? OR teacher_code = ?", c, c)
    if not p:
        raise HTTPException(404, "No project has this code - check it with your team leader / teacher")
    if p["teacher_code"] == c:
        if user["role"] != "teacher":
            raise HTTPException(403, "This is a TEACHER code. Students join with the team code.")
        con.execute("INSERT OR IGNORE INTO project_teachers (project_id, user_id) VALUES (?, ?)", (p["id"], user["id"]))
    else:
        if user["role"] != "student":
            raise HTTPException(403, "This is a TEAM code for students. Teachers join with the teacher code.")
        if not one(con, "SELECT id FROM members WHERE project_id = ? AND user_id = ?", p["id"], user["id"]):
            # claim a placeholder member with the same email or name, else create a new member
            ph = one(con, """SELECT * FROM members WHERE project_id = ? AND user_id IS NULL
                             AND (lower(email) = ? OR lower(name) = ?) LIMIT 1""", p["id"], user["email"], user["full_name"].lower())
            if ph:
                update(con, "members", ph["id"], {"user_id": user["id"], "email": user["email"]})
            else:
                S.add_member(con, p["id"], user["full_name"], user_id=user["id"], email=user["email"])
            S.invalidate(con, p["id"])
    con.commit()
    return get_project(p["id"], user, con)


# ------------------------------------------------------------------ members
@router.post("/projects/{pid}/members", status_code=201)
def add_member(pid: int, body: MemberIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_leader_or_teacher(a)
    if one(con, "SELECT id FROM members WHERE project_id = ? AND lower(name) = ?", pid, body.name.strip().lower()):
        raise HTTPException(409, "A member with this name already exists")
    mid = S.add_member(con, pid, body.name.strip(), email=(body.email or "").lower() or None, aliases=body.aliases,
                       skills=body.skills, role_in_team=body.role_in_team)
    S.invalidate(con, pid)
    con.commit()
    return member_out(one(con, "SELECT * FROM members WHERE id = ?", mid))


@router.patch("/projects/{pid}/members/{mid}")
def edit_member(pid: int, mid: int, body: MemberIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    m = one(con, "SELECT * FROM members WHERE id = ? AND project_id = ?", mid, pid)
    if not m:
        raise HTTPException(404, "Member not found")
    if not (a["is_leader"] or a["is_teacher"] or (a["member"] and a["member"]["id"] == mid)):
        raise HTTPException(403, "You can only edit your own profile")
    update(con, "members", mid, {"name": body.name.strip(), "email": (body.email or "").lower() or m["email"],
                                 "aliases": body.aliases, "skills": body.skills, "role_in_team": body.role_in_team})
    S.invalidate(con, pid)
    con.commit()
    return member_out(one(con, "SELECT * FROM members WHERE id = ?", mid))


@router.delete("/projects/{pid}/members/{mid}", status_code=204)
def remove_member(pid: int, mid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_leader_or_teacher(a)
    m = one(con, "SELECT * FROM members WHERE id = ? AND project_id = ?", mid, pid)
    if not m:
        raise HTTPException(404, "Member not found")
    if m["is_leader"]:
        raise HTTPException(400, "The team leader cannot be removed")
    con.execute("DELETE FROM members WHERE id = ?", (mid,))
    S.invalidate(con, pid)
    con.commit()


# ------------------------------------------------------------------ contribution analysis
@router.get("/projects/{pid}/analysis")
def analysis(pid: int, fresh: bool = False, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    r = S.get_analysis(con, a["project"], fresh=fresh)
    viva = S.latest_viva_scores(con, pid)
    me = (a["member"] or {}).get("id")
    r = json.loads(json.dumps(r))  # copy - the cached result is shared
    for m in r["members"]:
        visible = a["is_teacher"] or m["member_id"] == me  # viva results are private to the student and the teacher
        u = viva.get(m["member_id"]) if visible else None
        m["viva_understanding"] = u
        m["cross_check"] = grading.quadrant(m["fair_share_index"], u) if visible else None
    return r


# ------------------------------------------------------------------ milestones & submissions
@router.get("/projects/{pid}/milestones")
def milestones(pid: int, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    ms = many(con, "SELECT * FROM milestones WHERE project_id = ? ORDER BY COALESCE(due_date, '9999'), id", pid)
    for m in ms:
        m["submissions"] = many(con, """SELECT s.*, f.filename, f.words, mb.name AS member_name, u.full_name AS reviewer
                                         FROM submissions s LEFT JOIN files f ON f.id = s.file_id
                                         LEFT JOIN members mb ON mb.id = s.member_id LEFT JOIN users u ON u.id = s.reviewed_by
                                         WHERE s.milestone_id = ? ORDER BY s.submitted_at DESC""", m["id"])
    return ms


@router.post("/projects/{pid}/milestones", status_code=201)
def add_milestone(pid: int, body: MilestoneIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_leader_or_teacher(a)
    mid = insert(con, "milestones", body.model_dump() | {"project_id": pid, "created_at": now()})
    con.commit()
    return one(con, "SELECT * FROM milestones WHERE id = ?", mid)


@router.patch("/projects/{pid}/milestones/{mid}")
def edit_milestone(pid: int, mid: int, body: MilestoneIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_leader_or_teacher(a)
    if not one(con, "SELECT id FROM milestones WHERE id = ? AND project_id = ?", mid, pid):
        raise HTTPException(404, "Milestone not found")
    update(con, "milestones", mid, body.model_dump())
    con.commit()
    return one(con, "SELECT * FROM milestones WHERE id = ?", mid)


@router.delete("/projects/{pid}/milestones/{mid}", status_code=204)
def delete_milestone(pid: int, mid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_teacher(a)
    con.execute("DELETE FROM milestones WHERE id = ? AND project_id = ?", (mid, pid))
    con.commit()


@router.put("/projects/{pid}/submissions/{sid}/review")
def review(pid: int, sid: int, body: ReviewIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_teacher(a)
    s = one(con, "SELECT * FROM submissions WHERE id = ? AND project_id = ?", sid, pid)
    if not s:
        raise HTTPException(404, "Submission not found")
    update(con, "submissions", sid, {"marks": body.marks, "feedback": body.feedback, "status": "reviewed",
                                     "reviewed_by": user["id"], "reviewed_at": now()})
    con.commit()
    return one(con, "SELECT * FROM submissions WHERE id = ?", sid)


# ------------------------------------------------------------------ grading
@router.get("/projects/{pid}/grading")
def get_grading(pid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    sheet = S.grade_sheet(con, a["project"])
    if not a["is_teacher"]:  # students see only their own row
        me = (a["member"] or {}).get("id")
        sheet["rows"] = [r for r in sheet["rows"] if r["member_id"] == me]
        sheet["student_view"] = True
    return sheet


@router.put("/projects/{pid}/grading")
def put_grading(pid: int, body: GradingIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_teacher(a)
    st = a["project"].get("settings") or {}
    patch = {}
    if body.rubric is not None:
        keys = [r.key for r in body.rubric]
        if len(set(keys)) != len(keys):
            raise HTTPException(422, "Rubric keys must be unique")
        patch["rubric"] = [r.model_dump() for r in body.rubric]
    if body.team_marks is not None:
        patch["team_marks"] = {**(st.get("team_marks") or {}), **body.team_marks}
    if body.overrides is not None:
        ov = {**(st.get("overrides") or {}), **body.overrides}
        patch["overrides"] = {k: v for k, v in ov.items() if v is not None}
    S.save_settings(con, a["project"], patch)
    con.commit()
    return S.grade_sheet(con, a["project"])


@router.get("/projects/{pid}/grading.csv")
def grading_csv(pid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_teacher(a)
    sheet = S.grade_sheet(con, a["project"])
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Student", "Fair-share index"] + [f"{c['label']} (/{c['max']:g})" for c in sheet["rubric"]] +
               [f"Total (/{sheet['total_max']:g})", "Percent", "Grade", "Cross-check"])
    for r in sheet["rows"]:
        w.writerow([r["name"], r["fair_share_index"]] + [r["cells"][c["key"]]["final"] for c in sheet["rubric"]] +
                   [r["total"], r["percent"], r["letter"] or "incomplete", r["cross_check"]["label"]])
    name = "".join(ch for ch in a["project"]["title"] if ch.isalnum() or ch in " -_")[:40].strip().replace(" ", "_")
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name or "project"}_grades.csv"'})


# ------------------------------------------------------------------ teacher overview
@router.get("/teacher/overview")
def teacher_overview(user=Depends(current_user), con=Depends(get_db)):
    if user["role"] != "teacher":
        raise HTTPException(403, "Teachers only")
    out = []
    for p in many(con, "SELECT p.* FROM projects p JOIN project_teachers t ON t.project_id = p.id WHERE t.user_id = ? ORDER BY p.created_at DESC", user["id"]):
        r = S.get_analysis(con, p)
        viva = S.official_viva_scores(con, p["id"])
        students = []
        for m in r["members"]:
            students.append({"member_id": m["member_id"], "name": m["name"], "fair_share_index": m["fair_share_index"],
                             "level": m["level"], "flags": m["flags"], "official_viva": viva.get(m["member_id"]),
                             "cross_check": grading.quadrant(m["fair_share_index"] if r["team"]["totals"] else None, viva.get(m["member_id"]))})
        pending = one(con, "SELECT COUNT(*) AS n FROM submissions WHERE project_id = ? AND status = 'submitted'", p["id"])["n"]
        from .insights import project_forecast, project_predictions, project_similarity
        fc = project_forecast(con, p)
        sim = project_similarity(con, p["id"])
        pred = {s["member_id"]: s for s in project_predictions(con, p)["students"]}
        for s in students:
            ps = pred.get(s["member_id"])
            s["predicted_grade"] = ps["predicted_grade"] if ps else None
            s["risk_level"] = ps["risk_level"] if ps else None
        out.append({"forecast": {k: fc[k] for k in ("status", "headline", "on_time_probability", "finish_date", "remaining")},
                    "originality": sim["originality"] if sim["chunks_checked"] else None,
                    "copy_matches": len(sim["matches"]),
                    "id": p["id"], "title": p["title"], "course": p["course"], "deadline": p["deadline"], "is_demo": p["is_demo"],
                    "balance": r["team"]["balance"], "gini": r["team"]["gini"], "totals": r["team"]["totals"],
                    "students": students, "pending_reviews": pending,
                    "predicted_at_risk": sum(1 for s in students if s["risk_level"] == "high"),
                    "vivas_done": len(viva), "alerts": sum(1 for s in students if any(f["level"] == "high" for f in s["flags"])
                                                           or s["cross_check"]["level"] == "high")})
    return out
