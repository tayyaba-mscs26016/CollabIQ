"""Project evidence: uploaded documents/code (also milestone submissions), Git history import, author matching."""
import base64
import binascii
import json

from fastapi import APIRouter, Depends, HTTPException

from .. import services as S
from ..config import settings
from ..core.db import get_db, insert, many, now, one
from ..core.deps import current_user, need_leader_or_teacher, need_member, project_access
from ..engine import documents, gitlog
from ..schemas import FileIn, GitFolderIn, GitTextIn, IdentityIn

router = APIRouter(prefix="/api/projects/{pid}", tags=["data"])


# ------------------------------------------------------------------ files
@router.get("/files")
def files(pid: int, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    return many(con, """SELECT f.id, f.filename, f.kind, f.words, f.size, f.uploaded_at, f.purpose, f.sections, f.member_id,
                               m.name AS member_name, (SELECT COUNT(*) FROM chunks c WHERE c.file_id = f.id) AS chunks
                        FROM files f LEFT JOIN members m ON m.id = f.member_id WHERE f.project_id = ? ORDER BY f.uploaded_at DESC""", pid)


@router.post("/files", status_code=201)
def upload(pid: int, body: FileIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    member = need_member(a)
    try:
        data = base64.b64decode(body.content_b64.split(",", 1)[-1], validate=False)
    except (binascii.Error, ValueError):
        raise HTTPException(422, "File data is damaged - please try again")
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {settings.MAX_UPLOAD_MB} MB")
    if not data:
        raise HTTPException(422, "File is empty")
    name = body.filename
    if not name.lower().endswith(documents.SUPPORTED):
        raise HTTPException(415, "Unsupported file type. Use PDF, Word (.docx), PowerPoint (.pptx), notebook (.ipynb), code/text files or a .zip")
    if body.milestone_id is not None and not one(con, "SELECT id FROM milestones WHERE id = ? AND project_id = ?", body.milestone_id, pid):
        raise HTTPException(404, "Milestone not found")
    try:
        sections = documents.extract(name, data)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception as e:  # corrupted office files etc.
        raise HTTPException(422, f"Could not read this file ({type(e).__name__}). Is it a valid {name.rsplit('.', 1)[-1]} file?")
    chunks = documents.chunk(sections)
    words = documents.word_count(sections)
    fid = insert(con, "files", {"project_id": pid, "member_id": member["id"], "filename": name, "kind": documents.kind_of(name),
                                "words": words, "size": len(data), "uploaded_at": now(),
                                "purpose": "submission" if body.milestone_id else "knowledge", "sections": len(sections)})
    con.executemany("INSERT INTO chunks (project_id, file_id, source, text, is_code) VALUES (?, ?, ?, ?, ?)",
                    [(pid, fid, c["source"], c["text"], int(c["is_code"])) for c in chunks])
    if body.milestone_id:
        insert(con, "submissions", {"project_id": pid, "milestone_id": body.milestone_id, "file_id": fid,
                                    "member_id": member["id"], "note": body.note, "submitted_at": now()})
    S.invalidate(con, pid)
    con.commit()
    warn = None
    if not chunks:
        warn = "No readable text found (a scanned PDF or images only?). The file is saved but the viva cannot use it."
    return {"id": fid, "filename": name, "kind": documents.kind_of(name), "words": words, "sections": len(sections),
            "chunks": len(chunks), "warning": warn}


@router.get("/files/{fid}/preview")
def preview(pid: int, fid: int, user=Depends(current_user), con=Depends(get_db)):
    project_access(con, pid, user)
    f = one(con, "SELECT * FROM files WHERE id = ? AND project_id = ?", fid, pid)
    if not f:
        raise HTTPException(404, "File not found")
    cs = many(con, "SELECT source, text FROM chunks WHERE file_id = ? ORDER BY id LIMIT 6", fid)
    return {"file": f, "excerpts": cs}


@router.delete("/files/{fid}", status_code=204)
def delete_file(pid: int, fid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    f = one(con, "SELECT * FROM files WHERE id = ? AND project_id = ?", fid, pid)
    if not f:
        raise HTTPException(404, "File not found")
    own = a["member"] and f["member_id"] == a["member"]["id"]
    if not (own or a["is_leader"]):
        raise HTTPException(403, "Only the uploader or the team leader can delete a file")
    con.execute("DELETE FROM files WHERE id = ?", (fid,))
    S.invalidate(con, pid)
    con.commit()


# ------------------------------------------------------------------ git
def _store_commits(con, pid: int, text: str) -> dict:
    commits = gitlog.parse_git_log(text)
    if not commits:
        raise HTTPException(422, "No commits found. Run the exact command shown in the app inside your project folder and paste ALL of its output.")
    added = 0
    for c in commits:
        cur = con.execute("INSERT OR IGNORE INTO commits (project_id, hash, author, email, date, message, files, effort) "
                          "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                          (pid, c["hash"], c["author"], c["email"], c["date"], c["message"][:300],
                           json.dumps(c["files"][:300]), json.dumps(gitlog.commit_effort(c))))
        added += cur.rowcount
    S.invalidate(con, pid)
    con.commit()
    return {"found": len(commits), "added": added, "duplicates": len(commits) - added}


@router.get("/git")
def git_status(pid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    mapping = S.git_mapping(con, a["project"])
    authors = S.git_authors(con, pid)
    names = {m["id"]: m["name"] for m in S.members_of(con, pid)}
    for au in authors:
        r = mapping.get(au["key"], {})
        au.update(member_id=r.get("member_id"), member_name=names.get(r.get("member_id")), score=r.get("score"),
                  why=r.get("why"), manual=r.get("manual", False))
    recent = many(con, "SELECT hash, author, date, message, effort FROM commits WHERE project_id = ? ORDER BY date DESC LIMIT 30", pid)
    for c in recent:
        c["lines"] = (c.pop("effort") or {}).get("capped_lines")
    total = one(con, "SELECT COUNT(*) AS n, MIN(date) AS first, MAX(date) AS last FROM commits WHERE project_id = ?", pid)
    return {"command": gitlog.GIT_COMMAND, "commits": total["n"], "first": total["first"], "last": total["last"],
            "authors": authors, "recent": recent}


@router.post("/git/text")
def git_text(pid: int, body: GitTextIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_member(a)
    return _store_commits(con, pid, body.text)


@router.post("/git/folder")
def git_folder(pid: int, body: GitFolderIn, user=Depends(current_user), con=Depends(get_db)):
    """Works when the backend runs on the same computer as the repository (the normal local setup)."""
    a = project_access(con, pid, user)
    need_member(a)
    try:
        text = gitlog.run_git_on_folder(body.path.strip().strip('"'))
    except FileNotFoundError:
        raise HTTPException(422, "Git is not installed on this computer (or not on PATH). Paste the git log text instead.")
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception as e:
        raise HTTPException(422, f"Could not read that folder: {e}")
    return _store_commits(con, pid, text)


@router.delete("/git", status_code=204)
def git_clear(pid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_leader_or_teacher(a)
    con.execute("DELETE FROM commits WHERE project_id = ?", (pid,))
    S.invalidate(con, pid)
    con.commit()


@router.put("/git/identity")
def set_identity(pid: int, body: IdentityIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_leader_or_teacher(a)
    valid = {m["id"] for m in S.members_of(con, pid)}
    for v in body.mapping.values():
        if v is not None and v not in valid:
            raise HTTPException(422, "Unknown member in mapping")
    st = a["project"].get("settings") or {}
    gm = {**(st.get("git_map") or {}), **body.mapping}
    S.save_settings(con, a["project"], {"git_map": gm})
    S.invalidate(con, pid)
    con.commit()
    return git_status(pid, user, con)
