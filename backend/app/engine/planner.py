"""AI Project Planner: split a project description into tasks and suggest who should do what.

Gemini proposes a work-breakdown when available; otherwise a template plan is chosen from the
project type (ML / data, web app, mobile app, research) and tasks are dealt to members by skill
keywords, balancing the load (greedy least-loaded assignment).
"""
from __future__ import annotations

from datetime import date, timedelta

from . import gemini
from .textutil import normalize

TEMPLATES = {
    "ml": [("Collect and describe the dataset", "data", 3), ("Clean data and handle missing values", "data", 4),
           ("Exploratory data analysis with charts", "data", 4), ("Feature engineering", "ml", 4),
           ("Train baseline and main ML models", "ml", 6), ("Evaluate models (accuracy, confusion matrix, cross-validation)", "ml", 4),
           ("Build the user interface / dashboard", "frontend", 6), ("Connect model to the app (API)", "backend", 5),
           ("Write the report: methodology and results", "docs", 5), ("Prepare presentation slides and demo", "docs", 3)],
    "web": [("Write requirements / SRS", "docs", 3), ("Design database schema", "backend", 3), ("Design UI screens", "frontend", 4),
            ("Build login and user roles", "backend", 4), ("Build main backend APIs", "backend", 6), ("Build frontend pages", "frontend", 7),
            ("Testing and bug fixing", "testing", 4), ("Deployment / setup guide", "backend", 2),
            ("Write final report", "docs", 5), ("Prepare presentation and demo", "docs", 3)],
    "research": [("Literature review", "docs", 6), ("Define research questions", "docs", 2), ("Data collection", "data", 5),
                 ("Analysis", "data", 6), ("Results and visualisations", "data", 4), ("Write discussion and conclusion", "docs", 4),
                 ("References and formatting", "docs", 2), ("Presentation", "docs", 3)],
}
SKILL_WORDS = {"data": ["data", "pandas", "excel", "sql", "analysis", "statistics", "eda"],
               "ml": ["ml", "machine learning", "model", "ai", "python", "deep learning", "sklearn"],
               "frontend": ["frontend", "react", "ui", "ux", "design", "html", "css", "figma", "flutter"],
               "backend": ["backend", "api", "database", "server", "node", "django", "flask", "fastapi", "java"],
               "docs": ["writing", "report", "documentation", "presentation", "slides", "research"],
               "testing": ["testing", "qa", "test"]}


def _kind(description: str) -> str:
    d = normalize(description)
    if any(w in d for w in ("machine learning", " ml", "predict", "model", "classification", "dataset", "data science", "ai ")):
        return "ml"
    if any(w in d for w in ("survey", "research", "study", "literature")):
        return "research"
    return "web"


def template_plan(description: str, members: list[dict], start: date, deadline: date | None) -> list[dict]:
    tasks = TEMPLATES[_kind(description)]
    total_days = max(((deadline or start + timedelta(days=60)) - start).days, len(tasks))
    load = {m["id"]: 0 for m in members}
    out, cursor = [], 0
    weight_sum = sum(w for _, _, w in tasks)
    for title, area, w in tasks:
        def fit(m):
            skills = normalize(" ".join(m.get("skills", []) or []) + " " + (m.get("role_in_team") or ""))
            return sum(1 for s in SKILL_WORDS.get(area, []) if s in skills)
        best = sorted(members, key=lambda m: (-fit(m), load[m["id"]]))[0] if members else None
        if best:
            load[best["id"]] += w
        cursor += w
        due = start + timedelta(days=round(total_days * cursor / weight_sum))
        out.append({"title": title, "area": area, "assignee_id": best["id"] if best else None,
                    "due_date": due.isoformat(), "why": f"{area} task" + (f"; matches {best['name']}'s skills" if best and fit(best) else "; balances workload")})
    return out


PLAN_SYSTEM = """You are an experienced FYP supervisor. Break the project into 8-12 concrete tasks that together deliver it,
in a sensible order, and assign each to the best-suited member (use their skills, balance the workload).
Return JSON: {"tasks": [{"title": str (max 70 chars, imperative), "area": str, "assignee": member name,
"days_from_start": int, "why": short str}]}"""


def plan(description: str, members: list[dict], start: date, deadline: date | None) -> tuple[list[dict], str, str | None]:
    """Returns (tasks, method, gemini_error)."""
    if gemini.configured() and members:
        roster = "\n".join(f"- {m['name']}: skills {', '.join(m.get('skills') or []) or 'not given'}; role {m.get('role_in_team') or '-'}" for m in members)
        span = ((deadline - start).days if deadline else 60)
        data, err = gemini.generate(PLAN_SYSTEM, f"PROJECT: {description}\nDAYS AVAILABLE: {span}\nMEMBERS:\n{roster}", as_json=True)
        if isinstance(data, dict) and isinstance(data.get("tasks"), list):
            by_name = {normalize(m["name"]): m["id"] for m in members}
            out = []
            for t in data["tasks"][:14]:
                if not isinstance(t, dict) or not t.get("title"):
                    continue
                a = by_name.get(normalize(str(t.get("assignee", ""))))
                if a is None:  # first-name match
                    a = next((mid for nm, mid in by_name.items() if nm.split()[0] == normalize(str(t.get("assignee", ""))).split(" ")[0]), None)
                try:
                    days = max(1, min(int(t.get("days_from_start", 7)), span))
                except (TypeError, ValueError):
                    days = 7
                out.append({"title": str(t["title"])[:80], "area": str(t.get("area") or "")[:30], "assignee_id": a,
                            "due_date": (start + timedelta(days=days)).isoformat(), "why": str(t.get("why") or "")[:140]})
            if out:
                return out, "gemini", None
        return template_plan(description, members, start, deadline), "template", err
    return template_plan(description, members, start, deadline), "template", None
