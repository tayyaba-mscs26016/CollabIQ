"""Viva Room: personalised questions from each student's OWN work, voice/typed answers, AI marking,
follow-ups, speech analytics, teacher questions/marks in official vivas."""
from fastapi import APIRouter, Depends, HTTPException

from .. import services as S
from ..core.db import get_db, insert, many, now, one, update
from ..core.deps import current_user, need_teacher, project_access
from ..engine import gemini, viva
from ..schemas import AnswerIn, TeacherQuestionIn, TeacherScoreIn, VivaFinishIn, VivaStartIn

router = APIRouter(prefix="/api/projects/{pid}/viva", tags=["viva"])
MAX_FOLLOWUPS = 2


def _session(con, pid: int, sid: int) -> dict:
    s = one(con, "SELECT v.*, m.name AS member_name FROM viva_sessions v JOIN members m ON m.id = v.member_id "
                 "WHERE v.id = ? AND v.project_id = ?", sid, pid)
    if not s:
        raise HTTPException(404, "Viva session not found")
    return s


def _can_view(a, s) -> bool:
    return a["is_teacher"] or (a["member"] is not None and a["member"]["id"] == s["member_id"])


def _can_answer(a, s) -> bool:
    return s["status"] == "active" and _can_view(a, s)


def _turns(con, sid: int) -> list[dict]:
    return many(con, "SELECT * FROM viva_turns WHERE session_id = ? ORDER BY idx", sid)


def _effective(t: dict) -> dict:
    """Teacher score (0-10) replaces the AI score when given."""
    if t.get("teacher_score") is not None:
        ev = dict(t.get("evaluation") or {"correctness": None, "depth": None, "clarity": None})
        ev["score"] = t["teacher_score"]
        return t | {"evaluation": ev}
    return t


def _out(con, s: dict, a) -> dict:
    turns = _turns(con, s["id"])
    hide = not a["is_teacher"] and s["status"] == "active"
    out_turns = []
    for t in turns:
        t = dict(t)
        if hide and not t["answer"] and t.get("evaluation") is None:  # no peeking at the model answer
            t["reference"], t["key_points"] = None, []
        out_turns.append(t)
    current = next((t for t in out_turns if t["answered_at"] is None), None)
    return {**s, "turns": out_turns, "current_turn_id": current["id"] if current else None,
            "progress": {"answered": sum(1 for t in turns if t["answered_at"]), "total": len(turns)},
            "can_answer": _can_answer(a, s), "can_mark": a["is_teacher"] and s["mode"] == "official"}


def _context_for(con, project: dict, member_id: int, n: int):
    analysis = S.get_analysis(con, project)
    info = next((m for m in analysis["members"] if m["member_id"] == member_id), {})
    focus = info.get("focus_terms", [])
    areas = info.get("areas", [])
    prefer = [f["filename"] for f in many(con, "SELECT filename FROM files WHERE project_id = ? AND member_id = ?", project["id"], member_id)]
    mapping = S.git_mapping(con, project)
    from ..engine import identity
    for c in many(con, "SELECT author, email, effort FROM commits WHERE project_id = ?", project["id"]):
        if mapping.get(identity.author_key(c["author"], c["email"]), {}).get("member_id") == member_id:
            prefer.extend((c["effort"] or {}).get("paths", [])[:20])
    prefer = list(dict.fromkeys(prefer))[:200]
    chunks = many(con, "SELECT source, text, is_code FROM chunks WHERE project_id = ?", project["id"])
    tasks = [t["title"] for t in many(con, "SELECT title FROM tasks WHERE project_id = ? AND assignee_id = ?", project["id"], member_id)]
    query = focus + [a["area"] for a in areas] + " ".join(tasks).split()
    context = viva.retrieve(chunks, query, prefer, k=max(n + 3, 8))
    summary = info.get("summary") or "No recorded activity yet."
    if tasks:
        summary += " Tasks: " + "; ".join(tasks[:10])
    return context, focus, areas, summary


@router.post("", status_code=201)
def start(pid: int, body: VivaStartIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    m = one(con, "SELECT * FROM members WHERE id = ? AND project_id = ?", body.member_id, pid)
    if not m:
        raise HTTPException(404, "Student not found in this project")
    if body.mode == "official":
        need_teacher(a)
    elif not (a["member"] and a["member"]["id"] == body.member_id) and not a["is_teacher"]:
        raise HTTPException(403, "You can only practise your own viva")
    context, focus, areas, summary = _context_for(con, a["project"], m["id"], body.num_questions)
    asked = [r["question"] for r in many(con, "SELECT t.question FROM viva_turns t JOIN viva_sessions v ON v.id = t.session_id "
                                               "WHERE v.member_id = ? ORDER BY t.id DESC LIMIT 15", m["id"])]
    qs, note, origin = None, None, "builtin"
    if gemini.configured() and context:
        qs, err = gemini.ai_questions({"name": m["name"], "focus_terms": focus}, summary, context, body.num_questions, body.language, asked)
        if qs:
            origin = "gemini"
        else:
            note = f"Gemini unavailable ({err}) - built-in questions used."
    if not qs:
        qs = viva.fallback_questions(m["name"], context, focus, areas, body.num_questions)
        if body.language == "ur" and not note:
            note = "Built-in questions are in English (add a Gemini key for Roman Urdu questions). You can answer in Roman Urdu."
        if not context:
            note = (note + " " if note else "") + "No project documents uploaded yet, so questions are general. Upload the report/code for personalised questions."
    sid = insert(con, "viva_sessions", {"project_id": pid, "member_id": m["id"], "started_by": user["id"], "mode": body.mode,
                                        "language": body.language, "num_questions": len(qs), "status": "active",
                                        "created_at": now(), "ai_note": note})
    for i, q in enumerate(qs):
        insert(con, "viva_turns", {"session_id": sid, "idx": i, "question": q["question"], "topic": q.get("topic"),
                                   "difficulty": q.get("difficulty", "medium"), "reference": q.get("reference", ""),
                                   "source": q.get("source", ""), "key_points": q.get("key_points", []), "origin": origin,
                                   "asked_at": now() if i == 0 else None})
    con.commit()
    return _out(con, _session(con, pid, sid), a)


@router.get("")
def list_sessions(pid: int, member_id: int | None = None, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    sql = ("SELECT v.id, v.member_id, m.name AS member_name, v.mode, v.language, v.status, v.created_at, v.finished_at, "
           "v.summary, v.teacher_marks, v.num_questions FROM viva_sessions v JOIN members m ON m.id = v.member_id WHERE v.project_id = ?")
    args = [pid]
    if not a["is_teacher"]:
        if not a["member"]:
            return []
        sql += " AND v.member_id = ?"
        args.append(a["member"]["id"])
    elif member_id:
        sql += " AND v.member_id = ?"
        args.append(member_id)
    return many(con, sql + " ORDER BY v.created_at DESC", *args)


@router.get("/{sid}")
def get_session(pid: int, sid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    s = _session(con, pid, sid)
    if not _can_view(a, s):
        raise HTTPException(403, "You can only see your own vivas")
    return _out(con, s, a)


def _mark(question: dict, answer: str, language: str) -> dict:
    if not answer.strip():
        return {"score": 0.0, "correctness": 0.0, "depth": 0.0, "clarity": 0.0, "method": "skipped",
                "feedback": "Skipped - no answer given.", "missing_points": question.get("key_points", [])[:4], "follow_up": None}
    if gemini.configured():
        ev, err = gemini.ai_mark(question, answer, language)
        if ev:
            return ev
        ev = viva.score_answer(question, answer)
        ev["note"] = f"Gemini unavailable ({err}); built-in marking used."
        return ev
    return viva.score_answer(question, answer)


@router.post("/{sid}/answer")
def answer(pid: int, sid: int, body: AnswerIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    s = _session(con, pid, sid)
    if not _can_answer(a, s):
        raise HTTPException(403, "This viva is finished or not yours")
    t = one(con, "SELECT * FROM viva_turns WHERE id = ? AND session_id = ?", body.turn_id, sid)
    if not t:
        raise HTTPException(404, "Question not found")
    if t["answered_at"]:
        raise HTTPException(409, "This question was already answered")
    metrics = viva.speech_metrics(body.answer, body.metrics)
    ev = _mark(t, body.answer, s["language"])
    update(con, "viva_turns", t["id"], {"answer": body.answer, "metrics": metrics, "evaluation": ev, "answered_at": now()})
    # adaptive follow-up on weak answers (max 2 per session, never a follow-up of a follow-up)
    followups = one(con, "SELECT COUNT(*) AS n FROM viva_turns WHERE session_id = ? AND is_followup = 1", sid)["n"]
    if ev.get("follow_up") and ev["score"] < 6 and body.answer.strip() and not t["is_followup"] and followups < MAX_FOLLOWUPS:
        con.execute("UPDATE viva_turns SET idx = idx + 1 WHERE session_id = ? AND idx > ?", (sid, t["idx"]))
        insert(con, "viva_turns", {"session_id": sid, "idx": t["idx"] + 1, "question": ev["follow_up"], "topic": t["topic"],
                                   "difficulty": t["difficulty"], "reference": t["reference"], "source": t["source"],
                                   "key_points": ev.get("missing_points") or t["key_points"], "is_followup": 1,
                                   "origin": ev.get("method", "builtin")})
    nxt = one(con, "SELECT id FROM viva_turns WHERE session_id = ? AND answered_at IS NULL ORDER BY idx LIMIT 1", sid)
    if nxt:
        con.execute("UPDATE viva_turns SET asked_at = COALESCE(asked_at, ?) WHERE id = ?", (now(), nxt["id"]))
    con.commit()
    return _out(con, _session(con, pid, sid), a) | {"last_evaluation": ev, "last_metrics": metrics}


@router.post("/{sid}/question")
def teacher_question(pid: int, sid: int, body: TeacherQuestionIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_teacher(a)
    s = _session(con, pid, sid)
    if s["status"] != "active":
        raise HTTPException(409, "This viva is already finished")
    last = one(con, "SELECT MAX(idx) AS i FROM viva_turns WHERE session_id = ?", sid)["i"]
    pending = one(con, "SELECT id FROM viva_turns WHERE session_id = ? AND answered_at IS NULL", sid)
    insert(con, "viva_turns", {"session_id": sid, "idx": (last or 0) + 1, "question": body.question.strip(), "topic": "Teacher question",
                               "difficulty": "medium", "reference": "", "source": "Asked by the teacher", "key_points": [],
                               "origin": "teacher", "asked_at": None if pending else now()})
    con.commit()
    return _out(con, s, a)


@router.put("/{sid}/score")
def teacher_score(pid: int, sid: int, body: TeacherScoreIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    need_teacher(a)
    _session(con, pid, sid)
    t = one(con, "SELECT id FROM viva_turns WHERE id = ? AND session_id = ?", body.turn_id, sid)
    if not t:
        raise HTTPException(404, "Question not found")
    update(con, "viva_turns", t["id"], {"teacher_score": body.score})
    s = _session(con, pid, sid)
    if s["status"] == "finished":  # keep the summary in step with the teacher's marks
        update(con, "viva_sessions", sid, {"summary": viva.summarize([_effective(x) for x in _turns(con, sid)])})
    con.commit()
    return _out(con, _session(con, pid, sid), a)


@router.post("/{sid}/finish")
def finish(pid: int, sid: int, body: VivaFinishIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    s = _session(con, pid, sid)
    if not _can_view(a, s):
        raise HTTPException(403, "Not your viva")
    if s["mode"] == "official" and not a["is_teacher"]:
        raise HTTPException(403, "Only the teacher can close an official viva")
    if (body.teacher_marks is not None or body.teacher_comment) and not a["is_teacher"]:
        raise HTTPException(403, "Only the teacher can give viva marks")
    summary = viva.summarize([_effective(t) for t in _turns(con, sid)])
    data = {"status": "finished", "finished_at": s["finished_at"] or now(), "summary": summary}
    if a["is_teacher"]:
        data.update(teacher_marks=body.teacher_marks, teacher_comment=body.teacher_comment)
    update(con, "viva_sessions", sid, data)
    con.commit()
    return _out(con, _session(con, pid, sid), a)


@router.delete("/{sid}", status_code=204)
def delete(pid: int, sid: int, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    s = _session(con, pid, sid)
    own_practice = s["mode"] == "practice" and a["member"] and a["member"]["id"] == s["member_id"]
    if not (own_practice or a["is_teacher"]):
        raise HTTPException(403, "Only the teacher can delete an official viva")
    con.execute("DELETE FROM viva_sessions WHERE id = ?", (sid,))
    con.commit()
