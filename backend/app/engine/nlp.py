"""NLP for team chat (English + Roman Urdu).

1. classify_message  - lexicon-based classifier: task / progress / technical / question /
                       coordination / social. Every label carries the matched cues, so a
                       teacher can see WHY a message counted as work (explainable AI).
2. detect_task       - "AI Task Detector": finds work assignments inside chat messages
                       ("Ali tum ML model kal tak bana do") -> assignee, title, due date.
3. sentiment         - tiny polarity lexicon used for the team-mood timeline.
4. key_terms         - TF-IDF terms per member (what each person talks/works about).
"""
from __future__ import annotations

import math
import re
from collections import Counter
from datetime import date, datetime, timedelta

from .textutil import content_tokens, name_key, normalize, tokens

LEXICON: dict[str, list[str]] = {
    "progress": ["done", "completed", "complete", "finished", "pushed", "uploaded", "merged", "fixed", "implemented",
                 "deployed", "submitted", "added", "updated", "ho gaya", "ho gya", "hogaya", "hogya", "kar diya",
                 "kr diya", "kar dia", "kr dia", "bana diya", "bna diya", "bana dia", "bna dia", "bhej diya",
                 "bhej dia", "likh diya", "likh dia", "commit kar", "push kar", "push kr", "upload kar", "upload kr",
                 "khatam", "mukammal"],
    "task": ["i will", "i'll", "you do", "assign", "take care", "responsible", "your part", "my part", "will handle",
             "kar do", "kr do", "kar dena", "kr dena", "kar lena", "kr lena", "bana do", "bna do", "likh do",
             "bhej do", "dekh lo", "handle kar", "handle kr", "kar lunga", "kr lunga", "kar lungi", "kr lungi",
             "kar loon", "kr lon", "likh lunga", "likh lungi", "bana lunga", "bana lungi", "bna lungi", "bna lunga",
             "dekh lunga", "dekh lungi", "mera part", "tera part", "tumhara part", "zimmedari", "task", "todo", "to-do"],
    "technical": ["model", "dataset", "data", "api", "bug", "error", "code", "function", "database", "sql", "query",
                  "train", "training", "accuracy", "regression", "classifier", "frontend", "backend", "react", "python",
                  "pandas", "chart", "graph", "feature", "column", "csv", "server", "login", "ui", "design", "report",
                  "slides", "test", "github", "branch", "merge", "notebook", "algorithm", "dashboard", "cleaning",
                  "preprocessing", "eda", "visualization", "deploy", "fastapi", "flask", "html", "css", "excel"],
    "coordination": ["meeting", "call", "deadline", "tomorrow", "today", "tonight", "schedule", "submission", "submit",
                     "viva", "presentation", "zoom", "google meet", "class", "kal", "aaj", "parson", "baje",
                     "kitne baje", "milte", "milo", "plan"],
    "question": ["?", "how", "why", "kaise", "kese", "kesy", "kyun", "kyon", "kab", "kahan", "kidhar", "any idea",
                 "can someone", "koi bata", "samajh nahi", "samjh nahi", "help"],
    "social": ["lol", "haha", "hahaha", "hehe", "thanks", "thank you", "thx", "shukriya", "jazakallah", "good night",
               "gn", "good morning", "gm", "salam", "assalam", "nice", "great", "wow", "mashallah", "ok", "okay", "k",
               "hmm", "acha", "achha", "theek", "thik", "sahi", "👍", "😂", "🤣", "❤️", "🙏"],
}
WORK_LABELS = ("task", "progress", "technical", "coordination", "question")
_PRIORITY = ["progress", "task", "technical", "coordination", "question", "social"]


def _matches(text: str, cue: str) -> bool:
    if not cue[0].isalnum():  # emoji / punctuation cue
        return cue in text
    return re.search(r"(?<![a-z0-9])" + re.escape(cue) + r"(?![a-z0-9])", text) is not None


def classify_message(text: str) -> dict:
    t = normalize(text)
    hits = {lab: [c for c in cues if _matches(t, c)] for lab, cues in LEXICON.items()}
    words = tokens(t)
    scores = {lab: len(v) for lab, v in hits.items()}
    scores["technical"] = min(scores["technical"], 3)  # many tech nouns != many signals
    work_score = sum(scores[l] for l in WORK_LABELS)
    if not words and not work_score:
        label = "social"
    elif work_score == 0 or (len(words) <= 3 and scores["social"] and not (scores["progress"] or scores["task"])):
        label = "social"
    else:
        best = max(scores[l] for l in WORK_LABELS)
        label = next(l for l in _PRIORITY if l != "social" and scores[l] == best)
    total = sum(scores.values()) or 1
    return {"label": label, "is_work": label in WORK_LABELS,
            "confidence": round(min(0.55 + 0.15 * scores.get(label, 0), 0.97) if total else 0.5, 2),
            "cues": hits.get(label, [])[:4], "words": len(words)}


# --------------------------------------------------------------------------- task detector
ACTION_CUES = ["bana do", "bna do", "kar do", "kr do", "likh do", "bhej do", "dekh lo", "kar dena", "kr dena",
               "kar lena", "kr lena", "kar lo", "kr lo", "bana lena", "bna lena", "tayyar kar", "ready kar",
               "make", "build", "write", "prepare", "create", "finish", "complete", "handle", "do the", "design",
               "implement", "fix", "test", "train", "clean", "collect", "upload", "push", "draw", "record"]
SELF_CUES = ["i will", "i'll", "ill do", "main kar", "mai kar", "me kar", "mein kar", "main bana", "mai bana",
             "main likh", "mai likh", "kar lunga", "kr lunga", "kar lungi", "kr lungi", "bana lunga", "bna lunga",
             "bana lungi", "bna lungi", "likh lunga", "likh lungi", "dekh lunga", "dekh lungi", "mera kaam",
             "i can do", "leave it to me", "i'm on it", "im on it"]
YOU_CUES = ["tum", "tu", "ap", "aap", "you"]
WEEKDAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
            "mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
            "peer": 0, "somwar": 0, "mangal": 1, "budh": 2, "jumerat": 3, "jumma": 4, "juma": 4, "hafta": 5,
            "itwar": 6, "itwaar": 6}


def _due_date(t: str, today: date) -> str | None:
    if re.search(r"(?<![a-z])(aaj|aj|today|tonight|abhi)(?![a-z])", t):
        return today.isoformat()
    if re.search(r"(?<![a-z])(parson|day after tomorrow)(?![a-z])", t):
        return (today + timedelta(days=2)).isoformat()
    if re.search(r"(?<![a-z])(kal|tomorrow|tmrw|tmr)(?![a-z])", t):
        return (today + timedelta(days=1)).isoformat()
    if re.search(r"(?<![a-z])(next week|agle hafte|agle hafta|aglay hafte|end of next week)(?![a-z])", t):
        return (today + timedelta(days=7)).isoformat()
    if re.search(r"(?<![a-z])(this week|is hafte|iss hafte|by the weekend|weekend tak)(?![a-z])", t):
        return (today + timedelta(days=(4 - today.weekday()) % 7)).isoformat()   # this (or next) Friday
    m = re.search(r"(?<![a-z])(?:by |till |tak |before )?(" + "|".join(sorted(WEEKDAYS, key=len, reverse=True)) + r")(?![a-z])", t)
    if m:
        ahead = (WEEKDAYS[m.group(1)] - today.weekday()) % 7 or 7
        return (today + timedelta(days=ahead)).isoformat()
    m = re.search(r"(?<!\d)(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?(?!\d)", t)
    if m:
        d, mo = int(m.group(1)), int(m.group(2))
        y = int(m.group(3)) if m.group(3) else today.year
        y = y + 2000 if y < 100 else y
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            return None
    m = re.search(r"(\d{1,2})\s*(?:tarikh|tareekh|date)", t)
    if m:
        try:
            cand = date(today.year, today.month, int(m.group(1)))
            if cand < today:
                cand = date(today.year + (today.month == 12), today.month % 12 + 1, int(m.group(1)))
            return cand.isoformat()
        except ValueError:
            return None
    return None


def _clean_title(text: str, names: list[str]) -> str:
    t = re.sub(r"@\w+", " ", text)
    for n in names:
        for part in [n] + n.split():
            if len(part) > 2:
                t = re.sub(r"(?i)(?<![a-z])" + re.escape(part) + r"(?![a-z])", " ", t)
    t = re.sub(r"(?i)(?<![a-z])(tum|tu|aap|ap|please|pls|plz|yar|yaar|bhai|sis|bro|you|can you|kya tum)(?![a-z])", " ", t)
    days = "|".join(sorted(WEEKDAYS, key=len, reverse=True))
    t = re.sub(r"(?i)(?<![a-z])(by |till |before )?(" + days + r"|kal|aaj|parson|tomorrow|today|tonight)( tak)?(?![a-z])", " ", t)
    t = re.sub(r"(?i)(?<![a-z])(by |till |before )?(next week|this week|agle hafte|is hafte|iss hafte|by the weekend|"
               r"\d{1,2}\s*(?:tarikh|tareekh|date)|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?)( tak)?(?![a-z])", " ", t)
    t = re.sub(r"(?i)^\s*(main|mai|me|mein|i will|i'll)\s+", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" ,.-!:;")
    t = t[:1].upper() + t[1:]
    return (t[:77] + "…") if len(t) > 80 else t


def detect_task(text: str, sender_id: int | None, members: list[dict], today: date | None = None) -> dict:
    """members: [{id, name, aliases: [...]}]. Returns {is_task, assignee_id, title, due_date, confidence, why}."""
    today = today or date.today()
    t = normalize(text)
    if len(tokens(t)) < 3 or t.endswith("?") and not any(_matches(t, c) for c in ACTION_CUES):
        return {"is_task": False}
    has_action = any(_matches(t, c) for c in ACTION_CUES)
    is_self = any(_matches(t, c) for c in SELF_CUES)
    assignee, how = None, None
    for m in members:
        keys = {name_key(m["name"])} | {name_key(a) for a in m.get("aliases", []) if a}
        first = {k.split()[0] for k in keys if k}
        for k in keys | first:
            if k and len(k) > 2 and (re.search(r"(?<![a-z])@?" + re.escape(k) + r"(?![a-z])", t)):
                if m["id"] != sender_id:
                    assignee, how = m["id"], f"mentions {m['name']}"
                    break
        if assignee:
            break
    if not assignee and is_self:
        assignee, how = sender_id, "sender volunteers"
    if not assignee and has_action and any(_matches(t, c) for c in YOU_CUES) and len(members) == 2:
        other = [m for m in members if m["id"] != sender_id]
        assignee, how = (other[0]["id"], "only other member") if other else (None, None)
    if not (has_action or is_self) or not assignee:
        return {"is_task": False}
    due = _due_date(t, today)
    conf = 0.55 + 0.15 * has_action + 0.1 * bool(due) + 0.1 * (how != "only other member")
    names = [m["name"] for m in members] + [a for m in members for a in m.get("aliases", [])]
    return {"is_task": True, "assignee_id": assignee, "title": _clean_title(text, names) or "Task from chat",
            "due_date": due, "confidence": round(min(conf, 0.95), 2),
            "why": f"Action words found and {how}" + (f"; deadline understood as {due}" if due else "")}


# --------------------------------------------------------------------------- sentiment
POS = ["good", "great", "nice", "awesome", "perfect", "thanks", "thank", "excellent", "love", "zabardast", "zbrdst",
       "acha", "achha", "shukriya", "kamal", "behtareen", "mast", "done", "solved", "working", "chal gaya", "chal gya"]
NEG = ["bad", "late", "stuck", "problem", "issue", "error", "bug", "fail", "failed", "worst", "angry", "tension",
       "pareshan", "masla", "ghalat", "galat", "bura", "nahi chal", "nai chal", "not working", "crash", "delay",
       "kuch samajh nahi", "frustrated", "sorry"]


def sentiment(text: str) -> float:
    t = normalize(text)
    p = sum(_matches(t, w) for w in POS)
    n = sum(_matches(t, w) for w in NEG)
    return 0.0 if p == n else round((p - n) / (p + n), 2)


# --------------------------------------------------------------------------- key terms (TF-IDF)
def key_terms(docs_by_key: dict, top: int = 6, exclude: set | None = None) -> dict:
    """docs_by_key: {member_id: [text, ...]} -> {member_id: [(term, weight), ...]} using TF-IDF over members."""
    exclude = exclude or set()
    tfs = {k: Counter(w for d in docs for w in content_tokens(d) if w not in exclude) for k, docs in docs_by_key.items()}
    n = len(tfs) or 1
    df = Counter(w for tf in tfs.values() for w in tf)
    out = {}
    for k, tf in tfs.items():
        total = sum(tf.values()) or 1
        scored = [(w, (c / total) * (math.log((1 + n) / (1 + df[w])) + 1)) for w, c in tf.items() if c >= 1]
        scored.sort(key=lambda x: -x[1])
        out[k] = [(w, round(s, 4)) for w, s in scored[:top]]
    return out


def parse_iso(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
