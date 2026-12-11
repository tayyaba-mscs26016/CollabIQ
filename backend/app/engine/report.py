"""Weekly progress report for the supervisor: what happened in the last N days, per student, plus risks.

Built only from recorded activity (tasks finished, commits, documents, work-related chat). The
narrative paragraph is written by Gemini from these facts when a key is set; otherwise a template
writes it. Every sentence can be checked against the tables in the same report.
"""
from __future__ import annotations

from datetime import date, timedelta

from .nlp import classify_message, parse_iso


def _in(s, since: date, until: date) -> bool:
    if not s:
        return False
    d = parse_iso(s).date() if isinstance(s, str) else s
    return since <= d <= until


def build(project: dict, members: list[dict], tasks: list[dict], messages: list[dict], commits: list[dict],
          files: list[dict], analysis: dict, fc: dict, milestones: list[dict], days: int = 7,
          today: date | None = None) -> dict:
    today = today or date.today()
    since = today - timedelta(days=days - 1)
    names = {m["id"]: m["name"] for m in members}
    rows = {m["id"]: {"member_id": m["id"], "name": m["name"], "tasks_done": 0, "on_time": 0, "commits": 0, "lines": 0,
                      "files": 0, "work_messages": 0, "done_titles": []} for m in members}
    done = []
    for t in tasks:
        if t.get("status") == "done" and _in(t.get("completed_at"), since, today):
            r = rows.get(t.get("assignee_id"))
            on_time = not t.get("due_date") or parse_iso(t["completed_at"]).date() <= parse_iso(t["due_date"]).date()
            done.append({"title": t["title"], "who": names.get(t.get("assignee_id"), "Unassigned"), "on_time": on_time,
                         "completed_at": t["completed_at"][:10]})
            if r:
                r["tasks_done"] += 1
                r["on_time"] += int(on_time)
                r["done_titles"].append(t["title"])
    for c in commits:
        r = rows.get(c.get("member_id"))
        if r and _in(c.get("date"), since, today):
            r["commits"] += 1
            r["lines"] += int((c.get("effort") or {}).get("lines", 0))
    for f in files:
        r = rows.get(f.get("member_id"))
        if r and _in(f.get("uploaded_at"), since, today):
            r["files"] += 1
    for m in messages:
        r = rows.get(m.get("member_id"))
        if r and _in(m.get("created_at"), since, today):
            cls = m.get("classification") or classify_message(m.get("text", ""))
            r["work_messages"] += int(bool(cls.get("is_work")))
    people = list(rows.values())
    for r in people:
        r["activity"] = r["tasks_done"] * 3 + r["commits"] * 2 + r["files"] * 2 + r["work_messages"]
        r["quiet"] = r["activity"] == 0
    people.sort(key=lambda r: -r["activity"])

    open_tasks = [t for t in tasks if t.get("status") != "done"]
    overdue = [{"title": t["title"], "who": names.get(t.get("assignee_id"), "Unassigned"), "due_date": t["due_date"]}
               for t in open_tasks if t.get("due_date") and parse_iso(t["due_date"]).date() < today]
    upcoming = [{"title": t["title"], "who": names.get(t.get("assignee_id"), "Unassigned"), "due_date": t["due_date"]}
                for t in open_tasks if t.get("due_date") and today <= parse_iso(t["due_date"]).date() <= today + timedelta(days=7)]
    next_ms = next((m for m in sorted(milestones, key=lambda m: m.get("due_date") or "9999")
                    if m.get("due_date") and parse_iso(m["due_date"]).date() >= today), None)
    flags = [{"name": m["name"], "text": f["text"], "level": f["level"]}
             for m in analysis.get("members", []) for f in m.get("flags", []) if f["level"] in ("high", "medium")]
    totals = {k: sum(r[k] for r in people) for k in ("tasks_done", "commits", "lines", "files", "work_messages")}
    quiet = [r["name"] for r in people if r["quiet"]]
    return {"project": {"id": project["id"], "title": project["title"], "course": project.get("course"),
                        "deadline": project.get("deadline")},
            "period": {"from": since.isoformat(), "to": today.isoformat(), "days": days},
            "totals": totals, "people": people, "completed": done, "overdue": overdue, "upcoming": upcoming,
            "next_milestone": {"title": next_ms["title"], "due_date": next_ms["due_date"]} if next_ms else None,
            "forecast": {k: fc.get(k) for k in ("status", "headline", "finish_date", "on_time_probability",
                                                "velocity_per_week", "required_per_week", "remaining", "advice")},
            "balance": analysis.get("team", {}).get("balance"), "gini": analysis.get("team", {}).get("gini"),
            "flags": flags[:8], "quiet": quiet}


def template_narrative(r: dict) -> dict:
    t, p = r["totals"], r["period"]
    lead = r["people"][0] if r["people"] and r["people"][0]["activity"] else None
    s = (f"In the last {p['days']} days the team finished {t['tasks_done']} task(s), made {t['commits']} commit(s), "
         f"uploaded {t['files']} file(s) and posted {t['work_messages']} work message(s).")
    if lead:
        s += f" {lead['name']} was the most active."
    if r["quiet"]:
        s += f" No recorded activity from {', '.join(r['quiet'])}."
    if r["forecast"].get("headline"):
        s += " " + r["forecast"]["headline"]
    rec = []
    if r["overdue"]:
        rec.append(f"Ask about the {len(r['overdue'])} overdue task(s), starting with “{r['overdue'][0]['title']}” ({r['overdue'][0]['who']}).")
    if r["quiet"]:
        rec.append(f"Check in with {', '.join(r['quiet'])} - talk first, the data may be missing work done offline.")
    if r["forecast"].get("status") in ("late", "at_risk", "stalled"):
        rec.append("Agree a reduced scope or a catch-up plan for the remaining tasks.")
    if r["next_milestone"]:
        rec.append(f"Next milestone: {r['next_milestone']['title']} on {r['next_milestone']['due_date']}.")
    return {"summary": s, "recommendations": rec[:4], "method": "built-in"}


REPORT_SYSTEM = """You write short weekly progress reports for a university supervisor about one student team project.
Use ONLY the JSON facts given. Be specific (names, numbers, task titles), neutral and fair: low recorded activity
is a reason to talk, not proof of laziness. Return JSON: {"summary": "90-140 words", "recommendations": [3-4 short actions]}"""
