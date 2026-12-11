"""Integrity cross-check (TeamScore x VivaMate) and the FYP grade sheet.

Cross-check: a student's Fair-Share Index (what the data says they did) is compared with their
viva Understanding score (whether they can explain their own part). Four quadrants:
  Contributed & understands   -> fine
  Contributed, can't explain  -> work may have been done by someone/something else: review
  Understands, low contribution -> knows the project but did little of the recorded work
  Low on both                 -> at risk
Nothing here is an accusation: flags tell the teacher where to look, with the evidence.

Grade sheet: rubric components are either TEAM (one mark per team, individualised with the
contribution factor) or INDIVIDUAL (viva = from official viva sessions, contribution = from the
Fair-Share Index, or entered by hand). Teacher overrides always win.
"""
from __future__ import annotations

DEFAULT_RUBRIC = [
    {"key": "proposal", "label": "Proposal & SRS", "max": 10, "type": "team"},
    {"key": "mid", "label": "Mid evaluation", "max": 20, "type": "team"},
    {"key": "final", "label": "Final report & product", "max": 30, "type": "team"},
    {"key": "viva", "label": "Viva", "max": 25, "type": "viva"},
    {"key": "contribution", "label": "Individual contribution", "max": 15, "type": "contribution"},
]


def contribution_factor(index: float | None) -> float:
    """Bounded and transparent: 1.0 at an equal share, never below 0.6 or above 1.1."""
    if index is None:
        return 1.0
    return max(0.6, min(1.1, 0.6 + 0.4 * index))


def quadrant(index: float | None, understanding: float | None) -> dict:
    if index is None or understanding is None:
        return {"code": "incomplete", "label": "Needs viva" if understanding is None else "Needs activity data",
                "level": "info", "text": "Run an official viva and analyse the team's activity to cross-check."}
    hi_c, hi_u = index >= 0.8, understanding >= 60
    if hi_c and hi_u:
        return {"code": "solid", "label": "Contributed & understands", "level": "good",
                "text": "Recorded work and viva performance agree."}
    if hi_c and not hi_u:
        return {"code": "mismatch", "label": "Contributed but couldn't explain", "level": "high",
                "text": "Lots of recorded work, but weak answers about it. Ask follow-up questions in person "
                        "(possible copied, outsourced or AI-generated work, or simply viva nerves)."}
    if hi_u and not hi_c:
        return {"code": "low_contribution", "label": "Understands, contributed little", "level": "medium",
                "text": "Explains the project well but has little recorded work - check for work done outside the tool."}
    return {"code": "at_risk", "label": "Low contribution & weak viva", "level": "high",
            "text": "Little recorded work and weak understanding of it."}


def grade_sheet(members: list[dict], contribution: dict | None, viva_by_member: dict, rubric: list[dict],
                team_marks: dict, overrides: dict) -> dict:
    """members [{id,name}], contribution = analysis result, viva_by_member {id: understanding 0-100 or None},
    team_marks {component_key: marks}, overrides {(member_id, key) as 'mid:key': marks}."""
    idx = {m["member_id"]: m for m in (contribution or {}).get("members", [])}
    total_max = sum(c["max"] for c in rubric) or 1
    rows = []
    for m in members:
        info = idx.get(m["id"], {})
        fsi = info.get("fair_share_index")
        f = contribution_factor(fsi)
        cells, total, complete = {}, 0.0, True
        for c in rubric:
            key, mx = c["key"], float(c["max"])
            suggested, basis = None, ""
            if c["type"] == "team":
                tm = team_marks.get(key)
                if tm is not None:
                    suggested = round(min(mx, float(tm) * f), 1)
                    basis = f"team mark {tm} × contribution factor {f:.2f}"
            elif c["type"] == "viva":
                u = viva_by_member.get(m["id"])
                if u is not None:
                    suggested = round(mx * u / 100, 1)
                    basis = f"official viva understanding {u:.0f}%"
            elif c["type"] == "contribution":
                if fsi is not None:
                    suggested = round(mx * min(fsi, 1.0), 1)
                    basis = f"Fair-Share Index {fsi:.2f} (1.0 or more = full marks)"
            ov = overrides.get(f"{m['id']}:{key}")
            final = float(ov) if ov is not None else suggested
            if final is None:
                complete = False
            else:
                total += final
            cells[key] = {"suggested": suggested, "override": ov, "final": final, "basis": basis or "not available yet"}
        pct = total / total_max * 100
        rows.append({"member_id": m["id"], "name": m["name"], "fair_share_index": fsi, "factor": round(f, 3),
                     "viva": viva_by_member.get(m["id"]), "cells": cells, "total": round(total, 1),
                     "percent": round(pct, 1), "letter": letter(pct) if complete else None, "complete": complete,
                     "cross_check": quadrant(fsi, viva_by_member.get(m["id"]))})
    return {"rubric": rubric, "total_max": total_max, "team_marks": team_marks, "rows": rows}


def letter(pct: float) -> str:
    for cut, g in ((85, "A"), (80, "A-"), (75, "B+"), (71, "B"), (68, "B-"), (64, "C+"), (61, "C"), (58, "C-"),
                   (54, "D+"), (50, "D")):
        if pct >= cut:
            return g
    return "F"
