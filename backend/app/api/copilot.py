"""Team Copilot: ask questions about the project in plain English / Roman Urdu.
Answers come from the project's own facts (analysis, tasks, milestones, chat). Gemini phrases the answer when a key
is configured; otherwise a built-in intent matcher answers the common questions."""
from datetime import date

from fastapi import APIRouter, Depends

from .. import services as S
from ..core.db import get_db, many
from ..core.deps import current_user, project_access
from ..engine import gemini
from ..engine.textutil import normalize
from ..schemas import CopilotIn

router = APIRouter(prefix="/api", tags=["copilot"])

SYSTEM = """You are CollabIQ Copilot, an assistant for a university project team and their supervisor.
Answer ONLY from the FACTS below. If the facts do not contain the answer, say so and suggest what data to add.
Be short (max 8 lines), specific (names, numbers, dates) and fair: contribution numbers are estimates from recorded
activity, never proof. Reply in the same language/style as the question (English or Roman Urdu)."""


def _facts(con, a) -> tuple[str, dict]:
    p = a["project"]
    r = S.get_analysis(con, p)
    today = date.today().isoformat()
    tasks = many(con, "SELECT t.title, t.status, t.due_date, m.name AS who FROM tasks t LEFT JOIN members m ON m.id = t.assignee_id WHERE t.project_id = ?", p["id"])
    open_t = [t for t in tasks if t["status"] != "done"]
    overdue = [t for t in open_t if t["due_date"] and t["due_date"] < today]
    ms = many(con, "SELECT title, due_date FROM milestones WHERE project_id = ? ORDER BY COALESCE(due_date,'9999')", p["id"])
    upcoming = [m for m in ms if m["due_date"] and m["due_date"] >= today]
    chat = many(con, "SELECT author_name, text, created_at FROM messages WHERE project_id = ? ORDER BY id DESC LIMIT 25", p["id"])
    lines = [f"PROJECT: {p['title']} | course {p.get('course') or '-'} | deadline {p.get('deadline') or 'not set'} | today {today}",
             f"TEAM BALANCE: {r['team']['balance']} (Gini {r['team']['gini']}) | totals {r['team']['totals']}"]
    for m in r["members"]:
        lines.append(f"- {m['name']}: fair-share index {m['fair_share_index']} ({m['level']}); {m['summary'].rstrip('.')}; "
                     f"focus {', '.join(m['focus_terms'][:5]) or '-'}; flags {', '.join(f['text'] for f in m['flags']) or 'none'}")
    if a["is_teacher"]:
        viva = S.latest_viva_scores(con, p["id"])
        names = {m["member_id"]: m["name"] for m in r["members"]}
        lines.append("VIVA UNDERSTANDING: " + (", ".join(f"{names.get(k, k)} {v:.0f}%" for k, v in viva.items()) or "no vivas yet"))
    lines.append(f"OPEN TASKS ({len(open_t)}): " + "; ".join(f"{t['title']} -> {t['who'] or 'unassigned'} (due {t['due_date'] or '-'}, {t['status']})" for t in open_t[:25]))
    lines.append(f"OVERDUE ({len(overdue)}): " + "; ".join(f"{t['title']} ({t['who'] or 'unassigned'}, {t['due_date']})" for t in overdue[:15]))
    lines.append("MILESTONES: " + "; ".join(f"{m['title']} {m['due_date'] or 'no date'}" for m in ms))
    lines.append("RECENT CHAT: " + " | ".join(f"{c['author_name']}: {c['text'][:120]}" for c in reversed(chat)))
    return "\n".join(lines), {"r": r, "open": open_t, "overdue": overdue, "upcoming": upcoming, "tasks": tasks}


def _builtin(q: str, f: dict) -> str:
    t = normalize(q)
    r = f["r"]
    ms = r["members"]
    if not ms:
        return "No members yet - add your team first."
    by_name = next((m for m in ms if any(w in t.split() for w in m["name"].lower().split() if len(w) > 2)), None)
    if by_name:
        mine = [x for x in f["open"] if x["who"] == by_name["name"]]
        fl = "; ".join(x["text"] for x in by_name["flags"]) or "no flags"
        return (f"{by_name['name']}: fair-share index {by_name['fair_share_index']} ({by_name['level']}). {by_name['summary'].rstrip('.')}.\n"
                f"Open tasks: {', '.join(x['title'] for x in mine) or 'none'}. Flags: {fl}.")
    if any(w in t for w in ("overdue", "late", "pending", "reh gay", "reh gaye", "baqi", "remaining")):
        if not f["overdue"] and not f["open"]:
            return "Nothing is pending - all tasks are done."
        od = "\n".join(f"- {x['title']} ({x['who'] or 'unassigned'}, due {x['due_date']})" for x in f["overdue"][:8])
        return f"{len(f['open'])} open task(s), {len(f['overdue'])} overdue." + (f"\n{od}" if od else "")
    if any(w in t for w in ("most", "sab se zyada", "zyada", "top", "best", "leading")):
        top = ms[0]
        return f"{top['name']} has the highest fair-share index ({top['fair_share_index']}): {top['summary'].rstrip('.')}."
    if any(w in t for w in ("least", "kam", "free", "lowest", "nothing", "kuch nahi")):
        low = ms[-1]
        return f"{low['name']} has the lowest fair-share index ({low['fair_share_index']}, {low['level']}): {low['summary'].rstrip('.')}. Check the evidence before concluding anything."
    if any(w in t for w in ("deadline", "milestone", "next", "agla", "due", "kab")):
        if f["upcoming"]:
            u = f["upcoming"][0]
            return f"Next milestone: {u['title']} on {u['due_date']}." + (f" {len(f['open'])} task(s) still open." if f["open"] else "")
        return "No upcoming milestone dates are set."
    if any(w in t for w in ("balance", "fair", "equal", "barabar")):
        return f"Team balance: {r['team']['balance']} (Gini {r['team']['gini']}; 0 = perfectly equal). " + \
               ", ".join(f"{m['name']} {m['fair_share_index']}" for m in ms)
    return ("I can answer questions like: “who did the most work?”, “what is overdue?”, “Ali ne kya kaam kiya?”, "
            "“next deadline kab hai?”, “is the team balanced?”. Add a Gemini key for free-form answers.")


@router.post("/projects/{pid}/copilot")
def ask(pid: int, body: CopilotIn, user=Depends(current_user), con=Depends(get_db)):
    a = project_access(con, pid, user)
    facts, f = _facts(con, a)
    if gemini.configured():
        contents = [{"role": h.role, "parts": [{"text": h.text}]} for h in body.history[-8:]]
        contents.append({"role": "user", "parts": [{"text": f"FACTS:\n{facts}\n\nQUESTION: {body.question}"}]})
        text, err = gemini.generate(SYSTEM, contents)
        if text:
            return {"answer": text, "method": "gemini"}
        return {"answer": _builtin(body.question, f), "method": "built-in", "note": f"Gemini unavailable ({err})"}
    return {"answer": _builtin(body.question, f), "method": "built-in"}
