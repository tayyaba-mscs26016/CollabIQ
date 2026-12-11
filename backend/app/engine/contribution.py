"""TeamScore: measure who did what in a team project, transparently.

Five dimensions, each built from cleaned activity data:
  delivery       tasks completed from the task board (on-time completions weigh more)
  code           git commits -> noise-filtered, capped, log-scaled changed lines
  documents      files each member uploaded (report sections, slides, notebooks)
  collaboration  work-related chat messages, progress updates, planning (tasks created)
  consistency    share of project weeks the member was active, penalised for last-minute bursts

For every share-based dimension a member's *index* = their share x team size, so 1.0 means
"exactly an equal share". The overall Fair-Share Index is a weighted mean of capped indices,
scaled by consistency. Team balance is measured with the Gini coefficient. Weights are fixed
and shown in the UI; dimensions with no data at all are dropped and the weights renormalised.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from .nlp import classify_message, key_terms, parse_iso, sentiment

WEIGHTS = {"delivery": 0.30, "code": 0.25, "documents": 0.10, "collaboration": 0.20, "consistency": 0.15}
EVENT_WEIGHT = {"message": 1.0, "commit": 2.0, "task_done": 3.0, "file": 2.0}
INDEX_CAP = 2.0


def gini(values: list[float]) -> float:
    v = sorted(x for x in values if x >= 0)
    n = len(v)
    if n == 0 or sum(v) == 0:
        return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(v))
    return round((2 * cum) / (n * sum(v)) - (n + 1) / n, 3)


def _d(s) -> date | None:
    if not s:
        return None
    return parse_iso(s).date() if isinstance(s, str) else s


def analyze(members: list[dict], messages: list[dict], tasks: list[dict], commits: list[dict], files: list[dict],
            today: date | None = None, deadline: date | None = None, team_mark: float | None = None,
            max_mark: float = 100) -> dict:
    today = today or date.today()
    ids = [m["id"] for m in members]
    n = len(ids) or 1
    names = {m["id"]: m["name"] for m in members}

    # ---------------- events (for timeline + consistency) ----------------
    events: list[tuple[int, datetime, str, float]] = []
    msg_stats = {i: Counter() for i in ids}
    mood_by_week: dict = defaultdict(list)
    work_texts = defaultdict(list)
    for m in messages:
        mid = m.get("member_id")
        if mid not in msg_stats:
            continue
        c = m.get("classification") or classify_message(m["text"])
        msg_stats[mid]["messages"] += 1
        msg_stats[mid][c["label"]] += 1
        if c["is_work"]:
            msg_stats[mid]["work"] += 1
            work_texts[mid].append(m["text"])
            events.append((mid, parse_iso(m["created_at"]), "message", EVENT_WEIGHT["message"]))
        t = parse_iso(m["created_at"])
        mood_by_week[_week(t.date())].append(sentiment(m["text"]))
    # conversation starters: first message after a 3h silence
    ordered = sorted((parse_iso(m["created_at"]), m.get("member_id")) for m in messages if m.get("member_id") in msg_stats)
    prev = None
    for t, mid in ordered:
        if prev is None or (t - prev).total_seconds() > 3 * 3600:
            msg_stats[mid]["initiations"] += 1
        prev = t

    task_stats = {i: Counter() for i in ids}
    for tk in tasks:
        a = tk.get("assignee_id")
        if tk.get("created_by") in task_stats:
            task_stats[tk["created_by"]]["created"] += 1
        if a not in task_stats:
            continue
        task_stats[a]["assigned"] += 1
        due = _d(tk.get("due_date"))
        if tk.get("status") == "done":
            done_at = _d(tk.get("completed_at")) or today
            on_time = due is None or done_at <= due
            task_stats[a]["done"] += 1
            task_stats[a]["on_time" if on_time else "late"] += 1
            when = parse_iso(tk["completed_at"]) if tk.get("completed_at") else datetime.combine(today, datetime.min.time())
            events.append((a, when, "task_done", EVENT_WEIGHT["task_done"]))
            work_texts[a].append(tk.get("title", ""))
        else:
            if due and due < today:
                task_stats[a]["overdue"] += 1
            if tk.get("status") == "doing":
                task_stats[a]["doing"] += 1

    code_stats = {i: Counter() for i in ids}
    area_lines = {i: Counter() for i in ids}
    for c in commits:
        mid = c.get("member_id")
        if mid not in code_stats:
            continue
        eff = c["effort"]
        code_stats[mid]["commits"] += 1
        code_stats[mid]["lines"] += eff["lines"]
        code_stats[mid]["effort"] += eff["effort"]
        for a, v in eff["areas"].items():
            area_lines[mid][a] += v
        events.append((mid, parse_iso(c["date"]), "commit", EVENT_WEIGHT["commit"]))
        work_texts[mid].append(c.get("message", ""))
        work_texts[mid].extend(p.replace("/", " ").replace("_", " ").replace(".", " ") for p in eff.get("paths", [])[:8])

    file_stats = {i: Counter() for i in ids}
    for f in files:
        mid = f.get("member_id")
        if mid not in file_stats:
            continue
        file_stats[mid]["files"] += 1
        file_stats[mid]["words"] += f.get("words", 0)
        file_stats[mid]["doc_points"] += 1 + math.log1p(f.get("words", 0)) / 2
        file_stats[mid][f.get("kind", "other")] += 1
        events.append((mid, parse_iso(f["uploaded_at"]), "file", EVENT_WEIGHT["file"]))
        work_texts[mid].append(f.get("filename", "").rsplit(".", 1)[0].replace("_", " ").replace("-", " "))

    # ---------------- project window, weekly timeline, consistency ----------------
    if events:
        start = min(e[1] for e in events).date()
        end = max(max(e[1] for e in events).date(), deadline or start)
    else:
        start = end = today
    end = min(end, max(today, start))
    weeks = []
    w = _week(start)
    while w <= _week(end):
        weeks.append(w)
        w = w + timedelta(days=7)
    weekly = {wk: Counter() for wk in weeks}
    daily_active = defaultdict(set)
    for mid, t, kind, wt in events:
        wk = _week(t.date())
        if wk in weekly:
            weekly[wk][mid] += wt
        daily_active[mid].add(t.date())
    span_days = max((end - start).days, 1)
    tail_start = end - timedelta(days=max(1, round(span_days * 0.2)))

    per = []
    for i in ids:
        mine = [e for e in events if e[0] == i]
        total_w = sum(e[3] for e in mine)
        tail_w = sum(e[3] for e in mine if e[1].date() > tail_start)
        active_weeks = sum(1 for wk in weeks if weekly[wk][i] > 0)
        last_minute = round(tail_w / total_w, 3) if total_w else 0.0
        days = sorted(daily_active[i])
        gaps = [(b - a).days for a, b in zip([start] + days, days + [end])]
        longest_gap = max(gaps) if gaps else span_days
        consistency = (active_weeks / len(weeks)) if weeks else 0.0
        consistency *= 1 - 0.6 * max(0.0, last_minute - 0.25)
        per.append({"member_id": i, "total_activity": round(total_w, 2), "active_days": len(days),
                    "active_weeks": active_weeks, "last_minute_share": last_minute,
                    "longest_gap_days": longest_gap, "consistency": round(max(consistency, 0.0), 3)})
    per_by = {p["member_id"]: p for p in per}

    raw = {
        "delivery": {i: task_stats[i]["on_time"] * 1.25 + task_stats[i]["late"] * 1.0 for i in ids},
        "code": {i: code_stats[i]["effort"] for i in ids},
        "documents": {i: file_stats[i]["doc_points"] for i in ids},
        "collaboration": {i: msg_stats[i]["work"] + 1.5 * msg_stats[i]["progress"] + 1.0 * task_stats[i]["created"]
                          + 0.5 * msg_stats[i]["initiations"] for i in ids},
    }
    available = {d: sum(v.values()) > 0 for d, v in raw.items()}
    available["consistency"] = bool(events)
    weights = {d: w for d, w in WEIGHTS.items() if available[d]}
    wsum = sum(weights.values()) or 1
    weights = {d: round(w / wsum, 4) for d, w in weights.items()}

    indices = {i: {} for i in ids}
    for d, vals in raw.items():
        tot = sum(vals.values())
        for i in ids:
            indices[i][d] = round((vals[i] / tot) * n, 3) if tot else None
    team_cons = sum(p["consistency"] for p in per) / n if per else 0
    for i in ids:
        indices[i]["consistency"] = round(per_by[i]["consistency"] / team_cons, 3) if team_cons else None

    overall = {}
    for i in ids:
        s = sum(weights[d] * min(indices[i][d], INDEX_CAP) for d in weights if indices[i][d] is not None)
        overall[i] = round(s, 3)
    tot_overall = sum(overall.values()) or 1
    shares = {i: overall[i] / tot_overall for i in ids}

    # ---------------- focus areas (used to target the viva) ----------------
    name_words = {w for m in members for w in m["name"].lower().split()}
    terms = key_terms({i: work_texts[i] for i in ids}, top=8, exclude=name_words)

    results = []
    for i in ids:
        idx = overall[i]
        flags = []
        p = per_by[i]
        if events and idx < 0.5:
            flags.append({"code": "free_rider", "level": "high", "text": "Contributed less than half of an equal share"})
        elif events and idx < 0.75:
            flags.append({"code": "below_share", "level": "medium", "text": "Below an equal share of the work"})
        if idx > 1.6:
            flags.append({"code": "overloaded", "level": "info", "text": "Carried a much larger share than others"})
        if p["total_activity"] >= 6 and p["last_minute_share"] > 0.5:
            flags.append({"code": "last_minute", "level": "medium",
                          "text": f"{round(p['last_minute_share'] * 100)}% of their activity was in the final 20% of the project"})
        if span_days >= 28 and p["longest_gap_days"] >= 14:
            flags.append({"code": "inactive_gap", "level": "medium", "text": f"Inactive for {p['longest_gap_days']} days in a row"})
        ts = task_stats[i]
        if ts["overdue"] + ts["late"] >= 2:
            flags.append({"code": "deadlines", "level": "medium", "text": f"{ts['late']} late and {ts['overdue']} overdue task(s)"})
        ms = msg_stats[i]
        if ms["messages"] >= 10 and ms["work"] / ms["messages"] < 0.3:
            flags.append({"code": "chatty", "level": "info", "text": "Most chat messages were not about the work"})
        areas = [{"area": a, "share": round(v / max(sum(area_lines[i].values()), 1), 3)} for a, v in area_lines[i].most_common(4)]
        level = ("Leading" if idx >= 1.25 else "Fair share" if idx >= 0.8 else "Below share" if idx >= 0.5 else "Free-rider risk") if events else "No data"
        results.append({
            "member_id": i, "name": names[i], "fair_share_index": idx, "contribution_share": round(shares[i], 4),
            "level": level, "indices": indices[i],
            "tasks": dict(task_stats[i]), "chat": dict(msg_stats[i]), "code": {k: round(v, 2) for k, v in code_stats[i].items()},
            "files": dict(file_stats[i]) | {"doc_points": round(file_stats[i]["doc_points"], 2)},
            "activity": p, "areas": areas, "focus_terms": [t for t, _ in terms.get(i, [])],
            "flags": flags, "summary": _summary(task_stats[i], code_stats[i], msg_stats[i], file_stats[i], areas),
        })
    results.sort(key=lambda r: -r["fair_share_index"])

    g = gini([r["contribution_share"] for r in results])
    balance = "No data yet" if not events else "Balanced" if g < 0.15 else "Somewhat uneven" if g < 0.3 else "Uneven"
    marks = None
    if team_mark is not None:
        marks = [{"member_id": r["member_id"], "name": r["name"],
                  "factor": round(_mark_factor(r["fair_share_index"]), 3),
                  "suggested_mark": round(min(max_mark, team_mark * _mark_factor(r["fair_share_index"])), 1)} for r in results]
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "window": {"start": start.isoformat(), "end": end.isoformat(), "weeks": len(weeks)},
        "weights": weights, "dimensions_available": available,
        "members": results,
        "team": {"gini": g, "balance": balance, "size": n,
                 "totals": {"messages": sum(s["messages"] for s in msg_stats.values()),
                            "work_messages": sum(s["work"] for s in msg_stats.values()),
                            "tasks": len(tasks), "tasks_done": sum(1 for t in tasks if t.get("status") == "done"),
                            "commits": sum(s["commits"] for s in code_stats.values()),
                            "files": sum(s["files"] for s in file_stats.values())}},
        "timeline": [{"week": wk.isoformat(), **{str(i): round(weekly[wk][i], 2) for i in ids}} for wk in weeks],
        "mood": [{"week": wk.isoformat(), "mood": round(sum(v) / len(v), 3), "messages": len(v)}
                 for wk, v in sorted(mood_by_week.items()) if v],
        "marks": marks,
        "method": "Share-of-team indices per dimension (1.0 = equal share), weighted, capped at 2.0, scaled by "
                  "consistency; Gini coefficient for balance. Lines of code are noise-filtered, capped at 800 per "
                  "commit and log-scaled so big auto-generated commits do not dominate.",
    }


def _mark_factor(index: float) -> float:
    """Bounded, transparent individual-mark factor: 1.0 at an equal share, 0.6 minimum, 1.1 maximum."""
    return max(0.6, min(1.1, 0.6 + 0.4 * index))


def _week(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _summary(ts, cs, ms, fs, areas) -> str:
    parts = []
    if ts["assigned"]:
        parts.append(f"completed {ts['done']} of {ts['assigned']} assigned task(s)" + (f" ({ts['on_time']} on time)" if ts["done"] else ""))
    if cs["commits"]:
        parts.append(f"{cs['commits']} commit(s)" + (f", mostly {areas[0]['area']}" if areas else ""))
    if fs["files"]:
        parts.append(f"uploaded {fs['files']} file(s)")
    if ms["messages"]:
        parts.append(f"{ms['work']} of {ms['messages']} chat message(s) about the work")
    return ("Has " if parts else "No recorded activity yet") + "; ".join(parts) + ("." if parts else "")
