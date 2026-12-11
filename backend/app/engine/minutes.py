"""AI meeting minutes: summary, decisions, action items and risks from a meeting's notes (English / Roman Urdu).

Built-in method (no internet needed):
  1. Split the notes into sentences / bullet lines.
  2. Action items  - the chat task detector (who + action words + deadline) runs on every line.
  3. Decisions     - lines with decision cues ("decided", "agreed", "final", "tay hua", "faisla" ...).
  4. Risks/issues  - lines with problem cues ("stuck", "delay", "bug", "masla", "mushkil" ...).
  5. Summary       - TF-IDF vectors of all lines; the 3 most central lines (highest total cosine similarity to the
                     rest = most representative of the meeting) are kept in their original order.
With Gemini connected the same structure is written by Gemini and owners are matched back to team members.
"""
from __future__ import annotations

import re
from datetime import date

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from . import nlp
from .textutil import name_key, normalize

DECISION_CUES = ["decided", "decide", "agreed", "agree", "final kar", "final kiya", "final ki", "scope final", "finalise", "finalize", "approved", "going with",
                 "we will use", "will use", "settled", "chose", "choose", "tay hua", "tay kiya", "tay hai", "tay ho",
                 "faisla", "final kar", "decide kiya", "agree hue", "manzoor", "use karenge", "use karein ge"]
RISK_CUES = ["problem", "issue", "risk", "blocker", "blocked", "stuck", "delay", "late", "bug", "error", "concern",
             "not working", "crash", "behind", "masla", "mushkil", "pareshani", "dikkat", "nahi chal", "nai chal",
             "kam nahi", "slow"]

SYSTEM = """You write minutes for a university final-year-project team meeting. The notes may mix English and
Roman Urdu. Reply with JSON only:
{"summary": "3-4 sentences in English",
 "decisions": ["..."],
 "action_items": [{"task": "short imperative task", "owner": "exact member name or null", "due_date": "YYYY-MM-DD or null"}],
 "risks": ["..."]}
Use only what is in the notes. Members: {members}. Meeting date: {date}."""


def sentences(text: str) -> list[str]:
    out = []
    for line in (text or "").splitlines():
        line = re.sub(r"^\s*([-*•▪]|\d+[.)])\s*", "", line).strip()
        for s in re.split(r"(?<=[.!?।])\s+", line):
            s = s.strip()
            if len(s.split()) >= 3:
                out.append(s)
    return out


def _has(text: str, cues: list[str]) -> bool:
    t = normalize(text)
    return any(re.search(r"(?<![a-z])" + re.escape(c) + r"(?![a-z])", t) for c in cues)


def build(notes: str, members: list[dict], held: date, attended: int) -> dict:
    sents = sentences(notes)
    ms = [{"id": m["id"], "name": m["name"], "aliases": m.get("aliases") or []} for m in members]
    names = {m["id"]: m["name"] for m in members}
    actions, decisions, risks = [], [], []
    firsts = [name_key(m["name"]).split()[0] for m in members if name_key(m["name"])]
    for s in sents:
        low = normalize(s)
        if re.match(r"^(risk|concern|issue|problem|masla|blocker)\b", low):
            risks.append(s)
            continue
        mentioned = sum(1 for f in firsts if re.search(r"(?<![a-z])" + re.escape(f) + r"(?![a-z])", low))
        det = nlp.detect_task(s, None, ms, held) if mentioned <= 1 else {"is_task": False}   # "A does X, B does Y" = a split, not one task
        if det.get("is_task"):
            actions.append({"task": det["title"], "assignee_id": det["assignee_id"], "owner": names.get(det["assignee_id"]),
                            "due_date": det["due_date"], "source": s})
        elif _has(s, DECISION_CUES):
            decisions.append(s)
        elif _has(s, RISK_CUES):
            risks.append(s)
    key = _central(sents, 3)
    lead = f"{attended} of {len(members)} member(s) attended."
    if key:
        summary = lead + " " + " ".join(k if k.endswith((".", "!", "?")) else k + "." for k in key)
    else:
        summary = lead + " No notes were written."
    return {"summary": summary, "key_points": key, "decisions": decisions[:8], "action_items": actions[:10],
            "risks": risks[:6], "method": "builtin"}


def _central(sents: list[str], k: int) -> list[str]:
    if len(sents) <= k:
        return sents
    try:
        m = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit_transform(sents)
    except ValueError:
        return sents[:k]
    score = cosine_similarity(m).sum(axis=1)
    top = sorted(sorted(range(len(sents)), key=lambda i: -score[i])[:k])
    return [sents[i] for i in top]


def match_owner(owner: str | None, members: list[dict]) -> int | None:
    if not owner:
        return None
    o = name_key(owner)
    for m in members:
        keys = {name_key(m["name"])} | {name_key(a) for a in (m.get("aliases") or [])}
        if o in keys or any(o and (o == k.split()[0] or k.split()[0] == o.split()[0]) for k in keys if k):
            return m["id"]
    return None


def from_gemini(data: dict, members: list[dict]) -> dict | None:
    if not isinstance(data, dict) or not data.get("summary"):
        return None
    names = {m["id"]: m["name"] for m in members}
    acts = []
    for a in (data.get("action_items") or [])[:10]:
        if not isinstance(a, dict) or not a.get("task"):
            continue
        mid = match_owner(a.get("owner"), members)
        due = a.get("due_date") if isinstance(a.get("due_date"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", a["due_date"]) else None
        acts.append({"task": str(a["task"])[:200], "assignee_id": mid, "owner": names.get(mid), "due_date": due, "source": None})
    clean = lambda xs: [str(x)[:300] for x in (xs or []) if x][:8]  # noqa: E731
    return {"summary": str(data["summary"])[:1500], "key_points": [], "decisions": clean(data.get("decisions")),
            "action_items": acts, "risks": clean(data.get("risks")), "method": "gemini"}
