"""Authentication and project access rules.

  student  - a member of the project (members.user_id) ; the leader (creator) manages members
  teacher  - joined the project with its teacher code (project_teachers) ; grades, official vivas
"""
from __future__ import annotations

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import get_db, one
from .security import decode_token

bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), con=Depends(get_db)) -> dict:
    if creds is None:
        raise HTTPException(401, "Not signed in")
    try:
        payload = decode_token(creds.credentials)
    except Exception:
        raise HTTPException(401, "Session expired - please sign in again")
    u = one(con, "SELECT * FROM users WHERE id = ?", int(payload["sub"]))
    if not u:
        raise HTTPException(401, "Account not found")
    return u


class Access(dict):
    """{'project': ..., 'member': member-row or None, 'is_teacher': bool, 'is_leader': bool}"""


def project_access(con, project_id: int, user: dict) -> Access:
    p = one(con, "SELECT * FROM projects WHERE id = ?", project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    member = one(con, "SELECT * FROM members WHERE project_id = ? AND user_id = ?", project_id, user["id"])
    is_teacher = user["role"] == "teacher" and one(con, "SELECT 1 AS x FROM project_teachers WHERE project_id = ? AND user_id = ?",
                                                   project_id, user["id"]) is not None
    if not member and not is_teacher:
        raise HTTPException(403, "You are not part of this project")
    return Access(project=p, member=member, is_teacher=is_teacher,
                  is_leader=bool(member and (member["is_leader"] or p["created_by"] == user["id"])))


def need_teacher(a: Access) -> None:
    if not a["is_teacher"]:
        raise HTTPException(403, "Only the project's teacher/supervisor can do this")


def need_member(a: Access) -> dict:
    if not a["member"]:
        raise HTTPException(403, "Only team members can do this")
    return a["member"]


def need_leader_or_teacher(a: Access) -> None:
    if not (a["is_leader"] or a["is_teacher"]):
        raise HTTPException(403, "Only the team leader or the teacher can do this")
