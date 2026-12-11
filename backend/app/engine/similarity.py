"""Originality check: how much of a team's documents also appears in other teams' documents.

Data: the text chunks (about 140 words each) extracted from every uploaded document on this server.
Method:
  1. TF-IDF vectors with word 1-2 grams (sublinear tf, English stop words removed), fitted on all chunks.
  2. Cosine similarity between each of this project's chunks and every chunk of the other projects.
  3. Shared phrases: word 6-grams that appear in both chunks are merged into the longest common
     passages, so the teacher sees exactly which sentences overlap. Overlap = share of the chunk's words
     inside such passages (catches a copied paragraph inside an otherwise new section).
  4. Score = max(cosine, overlap). A chunk "matches" at >= 0.45; >= 0.8 is a near copy, >= 0.6 heavy overlap.
  5. Originality % = share of this project's document words that are NOT inside a matching chunk.
Only prose is compared (code chunks are skipped: shared boilerplate such as imports is normal).
A match is a reason to look closer, never proof of copying - teams may quote the same source.
"""
from __future__ import annotations

import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

MATCH = 0.45
HEAVY = 0.6
NEAR = 0.8
SHINGLE = 6


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text.lower())


def shared_passages(a: str, b: str, n: int = SHINGLE, top: int = 3) -> list[str]:
    """Longest runs of words that appear in both texts (built from shared word n-grams)."""
    wa, wb = _words(a), _words(b)
    if len(wa) < n or len(wb) < n:
        return []
    grams_b = {tuple(wb[i:i + n]) for i in range(len(wb) - n + 1)}
    hit = [tuple(wa[i:i + n]) in grams_b for i in range(len(wa) - n + 1)]
    runs, i = [], 0
    while i < len(hit):
        if hit[i]:
            j = i
            while j + 1 < len(hit) and hit[j + 1]:
                j += 1
            runs.append(" ".join(wa[i:j + n]))
            i = j + 1
        else:
            i += 1
    return sorted(runs, key=len, reverse=True)[:top]


def level(score: float) -> str:
    return "near_copy" if score >= NEAR else "heavy" if score >= HEAVY else "similar"


def check(own: list[dict], others: list[dict]) -> dict:
    """own / others: [{chunk_id, file_id, filename, project_id, text}] (prose chunks only)."""
    own = [c for c in own if len(_words(c["text"])) >= 25]
    others = [c for c in others if len(_words(c["text"])) >= 25]
    total_words = sum(len(_words(c["text"])) for c in own)
    result = {"chunks_checked": len(own), "compared_with": len(others),
              "other_projects": len({c["project_id"] for c in others}), "total_words": total_words,
              "originality": 100.0, "matches": [], "files": []}
    if not own or not others:
        return result
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=1)
    m = vec.fit_transform([c["text"] for c in own] + [c["text"] for c in others])
    sim = cosine_similarity(m[:len(own)], m[len(own):])
    matched_words = 0
    per_file: dict = {}
    for i, c in enumerate(own):
        j = int(sim[i].argmax())
        cos = float(sim[i, j])
        shared = shared_passages(c["text"], others[j]["text"], top=6) if cos >= 0.2 else []
        overlap = min(1.0, sum(len(x.split()) for x in shared) / max(len(_words(c["text"])), 1))
        s = max(cos, overlap)
        f = per_file.setdefault(c["file_id"], {"file_id": c["file_id"], "filename": c["filename"], "chunks": 0,
                                               "matched_chunks": 0, "max_score": 0.0, "words": 0, "matched_words": 0})
        w = len(_words(c["text"]))
        f["chunks"] += 1
        f["words"] += w
        f["max_score"] = max(f["max_score"], round(s, 3))
        if s >= MATCH:
            o = others[j]
            matched_words += w
            f["matched_chunks"] += 1
            f["matched_words"] += w
            result["matches"].append({"score": round(s, 3), "cosine": round(cos, 3), "overlap": round(overlap, 3), "level": level(s), "file_id": c["file_id"], "filename": c["filename"],
                                      "section": c.get("source"), "text": c["text"][:900],
                                      "other_project_id": o["project_id"], "other_file": o["filename"],
                                      "other_section": o.get("source"), "other_text": o["text"][:900],
                                      "shared": shared[:3],
                                      "uploaded_first": ("this" if (c.get("uploaded_at") or "") < (o.get("uploaded_at") or "") else "other")
                                      if c.get("uploaded_at") and o.get("uploaded_at") else None})
    result["matches"].sort(key=lambda x: -x["score"])
    for f in per_file.values():
        f["originality"] = round(100 * (1 - f["matched_words"] / f["words"]), 1) if f["words"] else 100.0
    result["files"] = sorted(per_file.values(), key=lambda f: f["originality"])
    result["originality"] = round(100 * (1 - matched_words / total_words), 1) if total_words else 100.0
    return result
