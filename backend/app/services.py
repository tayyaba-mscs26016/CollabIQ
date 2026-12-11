"""Glue between the database and the AI/DS engine (used by several routers)."""
from __future__ import annotations

import json
import secrets
import string
from datetime import date

from .core.db import insert, many, now, one, update
from .engine import contribution, grading, identity


def code(n: int = 6) -> str:
    alphabet = string.ascii_uppercase.replace("O", "").replace("I", "") + "23456789"
    return "".join(secrets.choice(alphabet) for _ in range(n))


def members_of(con, pid: int) -> list[dict]:
    ms = many(con, """SELECT m.*, u.email AS user_email FROM members m LEFT JOIN users u ON u.id = m.user_id
                      WHERE m.project_id = ? ORDER BY m.is_leader DESC, m.id""", pid)
    for m in ms:
        m["email"] = m.get("email") or m.get("user_email")
    return ms


def git_authors(con, pid: int) -> list[dict]:
    rows = many(con, "SELECT author, email, COUNT(*) AS commits FROM commits WHERE project_id = ? GROUP BY author, email", pid)
    return [{"key": identity.author_key(r["author"], r["email"]), "name": r["author"], "email": r["email"],
             "commits": r["commits"]} for r in rows]


def git_mapping(con, project: dict) -> dict:
    ms = members_of(con, project["id"])
    manual = (project.get("settings") or {}).get("git_map", {})
    manual = {k: (int(v) if v is not None else None) for k, v in manual.items()}
    return identity.resolve(git_authors(con, project["id"]), ms, manual)


def commits_with_members(con, project: dict, mapping: dict | None = None) -> list[dict]:
    mapping = mapping if mapping is not None else git_mapping(con, project)
    out = []
    for c in many(con, "SELECT * FROM commits WHERE project_id = ?", project["id"]):
        k = identity.author_key(c["author"], c["email"])
        out.append({"member_id": mapping.get(k, {}).get("member_id"), "date": c["date"], "message": c["message"],
                    "effort": c["effort"]})
    return out


def compute_analysis(con, project: dict) -> dict:
    pid = project["id"]
    ms = members_of(con, pid)
    mapping = git_mapping(con, project)
    commits = commits_with_members(con, project, mapping)
    msgs = many(con, "SELECT member_id, text, created_at, classification FROM messages WHERE project_id = ?", pid)
    tasks = many(con, "SELECT * FROM tasks WHERE project_id = ?", pid)
    files = many(con, "SELECT member_id, filename, kind, words, uploaded_at FROM files WHERE project_id = ?", pid)
    deadline = date.fromisoformat(project["deadline"]) if project.get("deadline") else None
    result = contribution.analyze([{"id": m["id"], "name": m["name"]} for m in ms], msgs, tasks, commits, files,
                                  today=date.today(), deadline=deadline)
    unmatched = [k for k, v in mapping.items() if v["member_id"] is None]
    result["git"] = {"authors": len(mapping), "unmatched": unmatched}
    con.execute("INSERT OR REPLACE INTO analyses (project_id, result, created_at) VALUES (?, ?, ?)",
                (pid, json.dumps(result), now()))
    con.commit()
    return result


def get_analysis(con, project: dict, fresh: bool = False) -> dict:
    if not fresh:
        a = one(con, "SELECT result FROM analyses WHERE project_id = ?", project["id"])
        if a and a["result"]:
            return a["result"]
    return compute_analysis(con, project)


def invalidate(con, pid: int) -> None:
    con.execute("DELETE FROM analyses WHERE project_id = ?", (pid,))


def official_viva_scores(con, pid: int) -> dict:
    """Best finished official viva per member -> understanding 0-100 (teacher marks override)."""
    out: dict = {}
    for s in many(con, "SELECT * FROM viva_sessions WHERE project_id = ? AND mode = 'official' AND status = 'finished'", pid):
        val = s["teacher_marks"] if s["teacher_marks"] is not None else (s.get("summary") or {}).get("understanding")
        if val is not None and (s["member_id"] not in out or val > out[s["member_id"]]):
            out[s["member_id"]] = float(val)
    return out


def latest_viva_scores(con, pid: int) -> dict:
    """Official if any, else best practice score - used for the cross-check preview."""
    out = official_viva_scores(con, pid)
    for s in many(con, "SELECT * FROM viva_sessions WHERE project_id = ? AND status = 'finished'", pid):
        u = (s.get("summary") or {}).get("understanding")
        if u is not None and s["member_id"] not in out:
            out[s["member_id"]] = float(u)
    return out


def grade_sheet(con, project: dict) -> dict:
    st = project.get("settings") or {}
    rubric = st.get("rubric") or grading.DEFAULT_RUBRIC
    team_marks = dict(st.get("team_marks") or {})
    # milestone reviews pre-fill team components (teacher's explicit team mark still wins)
    for ms in many(con, "SELECT * FROM milestones WHERE project_id = ? AND component_key IS NOT NULL", project["id"]):
        sub = one(con, "SELECT marks FROM submissions WHERE milestone_id = ? AND marks IS NOT NULL ORDER BY reviewed_at DESC LIMIT 1", ms["id"])
        if sub and team_marks.get(ms["component_key"]) is None:
            team_marks[ms["component_key"]] = sub["marks"]
    sheet = grading.grade_sheet([{"id": m["id"], "name": m["name"]} for m in members_of(con, project["id"])],
                                get_analysis(con, project), official_viva_scores(con, project["id"]), rubric,
                                {k: v for k, v in team_marks.items() if v is not None}, st.get("overrides") or {})
    return sheet


def save_settings(con, project: dict, patch: dict) -> dict:
    st = dict(project.get("settings") or {})
    st.update(patch)
    update(con, "projects", project["id"], {"settings": st})
    project["settings"] = st
    return st


def add_member(con, pid: int, name: str, user_id: int | None = None, email: str | None = None, leader: bool = False,
               aliases: list | None = None, skills: list | None = None, role_in_team: str | None = None) -> int:
    return insert(con, "members", {"project_id": pid, "user_id": user_id, "name": name, "email": email,
                                   "aliases": aliases or [], "skills": skills or [], "role_in_team": role_in_team,
                                   "is_leader": int(leader), "created_at": now()})
