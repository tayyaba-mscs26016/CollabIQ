"""Identity resolution: link git authors ("ali-r", "Ali Raza", ali.raza@gmail.com) to team members.

The same person often appears under several names. We score every (author, member) pair with
email match, alias match, fuzzy name similarity and token overlap, then assign greedily by best
score. Pairs below the threshold are left for the student/teacher to map by hand.
"""
from __future__ import annotations

from difflib import SequenceMatcher

from .textutil import name_key

THRESHOLD = 0.62


def _email_local(e: str) -> str:
    return name_key((e or "").split("@")[0].replace(".", " ").replace("_", " ").replace("-", " "))


def pair_score(author: str, email: str, member: dict) -> tuple[float, str]:
    a = name_key(author.replace(".", " ").replace("_", " ").replace("-", " "))
    el = _email_local(email)
    if email and member.get("email") and email.lower() == member["email"].lower():
        return 1.0, "same email"
    keys = [name_key(member["name"])] + [name_key(x) for x in member.get("aliases", []) if x]
    keys = [k for k in keys if k]
    if (email or "").lower() in [x.lower() for x in member.get("aliases", [])]:
        return 0.98, "email listed as alias"
    best, why = 0.0, ""
    for k in keys:
        for cand, label in ((a, "name"), (el, "email name")):
            if not cand:
                continue
            if cand == k or cand.replace(" ", "") == k.replace(" ", ""):
                return 0.95, f"{label} matches"
            ratio = SequenceMatcher(None, cand.replace(" ", ""), k.replace(" ", "")).ratio()
            ta, tk = set(cand.split()), set(k.split())
            overlap = len(ta & tk) / max(len(tk), 1)
            prefix = 0.85 if any(x.startswith(y) or y.startswith(x) for x in ta for y in tk if min(len(x), len(y)) >= 3) else 0
            s = max(ratio, 0.55 + 0.4 * overlap if overlap else 0, prefix * (0.8 + 0.2 * overlap))
            if s > best:
                best, why = s, f"similar {label} ({round(s * 100)}%)"
    return round(best, 3), why


def resolve(authors: list[dict], members: list[dict], manual: dict | None = None) -> dict:
    """authors: [{key, name, email, commits}] ; manual: {author_key: member_id or None}.
    Returns {author_key: {member_id, score, why, manual}}."""
    manual = manual or {}
    result: dict = {}
    pairs = []
    for au in authors:
        if au["key"] in manual:
            result[au["key"]] = {"member_id": manual[au["key"]], "score": 1.0, "why": "set by hand", "manual": True}
            continue
        for m in members:
            s, why = pair_score(au["name"], au.get("email", ""), m)
            pairs.append((s, au["key"], m["id"], why))
    pairs.sort(key=lambda p: -p[0])
    used_authors = set(result)
    for s, key, mid, why in pairs:  # one member may own several author identities (laptop + lab PC)
        if key in used_authors or s < THRESHOLD:
            continue
        result[key] = {"member_id": mid, "score": s, "why": why, "manual": False}
        used_authors.add(key)
    for au in authors:
        result.setdefault(au["key"], {"member_id": None, "score": 0.0, "why": "no confident match", "manual": False})
    return result


def author_key(name: str, email: str) -> str:
    return (email or name).strip().lower()
