"""Deadline forecast: will the team finish its task board before the deadline?

Data: the task board (when each task was created and completed).
Method:
  1. Burndown series - open tasks per day from the project start to today.
  2. Velocity - least-squares slope (numpy.polyfit) of cumulative completed tasks over the recent
     window (last 28 days, or since the start). This is the team's current pace in tasks/day.
  3. Projection - finish date = today + remaining tasks / velocity, compared with the deadline.
  4. Monte Carlo - 2,000 simulated futures that resample the team's real daily completions from the
     window (bootstrap); the share of futures that clear every remaining task by the deadline is the
     probability of finishing on time. Recent days count as much as they really happened, nothing more.
Nothing here judges people; it tells the team and the supervisor early whether the plan is realistic.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np

from .nlp import parse_iso

WINDOW_DAYS = 28
SIMULATIONS = 2000


def _day(s) -> date | None:
    if not s:
        return None
    return parse_iso(s).date() if isinstance(s, str) else s


def forecast(tasks: list[dict], start: date | None, deadline: date | None, today: date | None = None) -> dict:
    today = today or date.today()
    total = len(tasks)
    done = [t for t in tasks if t.get("status") == "done"]
    remaining = total - len(done)
    created = [_day(t.get("created_at")) or today for t in tasks]
    completed = [_day(t.get("completed_at")) if t.get("status") == "done" else None for t in tasks]
    start = start or (min(created) if created else today)
    out = {"total": total, "done": len(done), "remaining": remaining, "start": start.isoformat(),
           "deadline": deadline.isoformat() if deadline else None, "today": today.isoformat(),
           "window_days": 0, "velocity_per_week": 0.0, "required_per_week": None, "finish_date": None,
           "finish_range": None, "on_time_probability": None, "days_left": (deadline - today).days if deadline else None,
           "series": [], "status": "no_data", "headline": "", "advice": []}
    if total == 0:
        out["headline"] = "No tasks on the board yet - plan the work (or use the AI planner) to get a forecast."
        return out

    # 1. burndown: open tasks at the end of each day
    end = max(today, deadline or today)
    series = []
    d = start
    while d <= today:
        open_n = sum(1 for c, f in zip(created, completed) if c <= d and (f is None or f > d))
        series.append({"date": d.isoformat(), "open": open_n})
        d += timedelta(days=1)

    # 2. velocity: slope of cumulative completions over the recent window
    win_start = max(start, today - timedelta(days=WINDOW_DAYS - 1))
    n_days = (today - win_start).days + 1
    daily = np.zeros(n_days)
    for f in completed:
        if f and win_start <= f <= today:
            daily[(f - win_start).days] += 1
    cum = np.cumsum(daily)
    if n_days >= 2 and cum[-1] > 0:
        slope = float(np.polyfit(np.arange(n_days), cum, 1)[0])
    else:
        slope = float(cum[-1]) / max(n_days, 1)
    velocity = max(slope, 0.0)
    out["window_days"] = n_days
    out["velocity_per_week"] = round(velocity * 7, 2)

    if remaining == 0:
        out.update(status="done", headline="Every task on the board is done.", series=series)
        return out

    days_left = (deadline - today).days if deadline else None
    if days_left is not None:
        out["required_per_week"] = round(remaining / max(days_left, 1) * 7, 2)

    # 3. projection
    if velocity > 0.01:
        need = math.ceil(remaining / velocity)
        finish = today + timedelta(days=need)
        out["finish_date"] = finish.isoformat()
        # 4. Monte Carlo over the observed daily completions (bootstrap)
        rng = np.random.default_rng(42)
        horizon = max(days_left or 0, 1)
        sims = rng.choice(daily, size=(SIMULATIONS, max(horizon, need * 3, 30)), replace=True).cumsum(axis=1)
        if days_left is not None and days_left > 0:
            out["on_time_probability"] = round(float((sims[:, days_left - 1] >= remaining).mean()), 3)
        elif days_left is not None:
            out["on_time_probability"] = 0.0
        hit = np.argmax(sims >= remaining, axis=1).astype(float)
        hit[~(sims >= remaining).any(axis=1)] = np.nan
        if np.isfinite(hit).any():
            lo, hi = np.nanpercentile(hit, [20, 80])
            out["finish_range"] = [(today + timedelta(days=int(lo) + 1)).isoformat(), (today + timedelta(days=int(hi) + 1)).isoformat()]
        # projection line for the chart
        d = today + timedelta(days=1)
        last = min(finish, end + timedelta(days=60))
        while d <= last:
            series.append({"date": d.isoformat(), "projected": round(max(remaining - velocity * (d - today).days, 0), 2)})
            d += timedelta(days=1)
        series[len([s for s in series if "open" in s]) - 1]["projected"] = remaining
    out["series"] = series

    # status + plain-language explanation
    p = out["on_time_probability"]
    if days_left is not None and days_left < 0:
        out["status"] = "overdue"
        out["headline"] = f"The deadline has passed with {remaining} task(s) still open."
    elif velocity <= 0.01:
        out["status"] = "stalled"
        out["headline"] = f"No tasks were finished in the last {n_days} days - {remaining} task(s) are still open."
    elif deadline is None:
        out["status"] = "no_deadline"
        out["headline"] = f"At the current pace the remaining {remaining} task(s) finish around {out['finish_date']}. Set a deadline for a full forecast."
    else:
        if p is not None and p >= 0.75:
            out["status"] = "on_track"
        elif p is not None and p >= 0.4:
            out["status"] = "at_risk"
        else:
            out["status"] = "late"
        out["headline"] = (f"At the current pace ({out['velocity_per_week']} tasks/week) the board is finished around "
                           f"{out['finish_date']}; the deadline is {deadline.isoformat()}."
                           + (f" Chance of finishing on time: {round(p * 100)}%." if p is not None else ""))
    advice = []
    if out["required_per_week"] is not None and velocity * 7 < out["required_per_week"]:
        advice.append(f"The team needs about {out['required_per_week']} tasks/week but is doing {out['velocity_per_week']}.")
    overdue = sum(1 for t in tasks if t.get("status") != "done" and t.get("due_date") and _day(t["due_date"]) < today)
    if overdue:
        advice.append(f"{overdue} open task(s) are already past their due date - start with those.")
    recent_new = sum(1 for c in created if c > today - timedelta(days=14))
    if recent_new >= max(3, total // 4):
        advice.append(f"{recent_new} task(s) were added in the last two weeks - the scope is still growing.")
    out["advice"] = advice
    return out
