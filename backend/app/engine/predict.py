"""Grade & risk prediction (machine learning).

Two models are trained on the same nine features per student:
  * grade  - RandomForestRegressor -> predicted final percentage, with a likely range from the spread of the trees
  * risk   - LogisticRegression    -> probability that the final grade ends below 50 % (D or F)
The logistic model is linear, so every prediction can be explained: each feature's push on the risk is
coefficient x (standardised value), and the biggest pushes are shown to the teacher in plain words.

Training data. A department rarely has labelled past FYP data, so the models are trained on a *simulated cohort*
of 2,000 students. Each simulated student has a hidden effort and skill level; their activity features and
final grade are generated from those with random noise (see _simulate). The relationships are deliberately
simple and published here so the teacher can judge them. Cross-validated accuracy on the simulated cohort is
reported in the app. Predictions are an early-warning signal, not a grade.
"""
from __future__ import annotations

import threading

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score, roc_auc_score
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .grading import letter

# key, label, how to show the value, direction that is "good" (+1 = higher is better)
FEATURES = [
    ("fair_share", "Fair-share index", "x", +1),
    ("completion", "Tasks completed", "%", +1),
    ("on_time", "Tasks done on time", "%", +1),
    ("overdue", "Overdue tasks", "n", -1),
    ("consistency", "Active weeks", "%", +1),
    ("last_minute", "Last-minute work", "%", -1),
    ("gap_days", "Longest inactive gap", "d", -1),
    ("viva", "Viva understanding", "/100", +1),
    ("attendance", "Meeting attendance", "%", +1),
]
KEYS = [f[0] for f in FEATURES]
DEFAULTS = {"viva": 60.0, "attendance": 0.8}   # used when a student has no viva / the team logs no meetings
N_SIM = 2000
FAIL_LINE = 50.0

_lock = threading.Lock()
_model: dict | None = None


def _sig(x):
    return 1 / (1 + np.exp(-x))


def _simulate(n: int = N_SIM, seed: int = 7):
    """Simulated cohort: hidden effort e and skill s drive both the observable features and the final grade."""
    r = np.random.default_rng(seed)
    e, s = r.normal(size=n), r.normal(size=n)
    X = np.column_stack([
        np.clip(1 + 0.38 * e + 0.08 * s + r.normal(0, .22, n), 0.05, 2.0),        # fair_share
        _sig(1.3 + 1.2 * e + r.normal(0, .55, n)),                                  # completion
        _sig(0.7 + 0.8 * e + 0.35 * s + r.normal(0, .6, n)),                        # on_time
        np.clip(r.poisson(np.clip(0.7 - 0.55 * e, 0.05, None)), 0, 8),              # overdue
        _sig(0.4 + 0.9 * e + r.normal(0, .5, n)),                                   # consistency
        _sig(-1.4 - 0.75 * e + r.normal(0, .6, n)),                                 # last_minute
        np.clip(np.round(np.exp(2.3 - 0.45 * e + r.normal(0, .4, n))), 0, 70),      # gap_days
        np.clip(62 + 13 * s + 5 * e + r.normal(0, 8, n), 3, 100),                    # viva
        _sig(1.6 + 0.9 * e + r.normal(0, .6, n)),                                   # attendance
    ])
    grade = np.clip(60 + 9.5 * e + 8.5 * s + r.normal(0, 6, n), 0, 100)
    return X, grade


def _train() -> dict:
    X, y = _simulate()
    risk = (y < FAIL_LINE).astype(int)
    rf = RandomForestRegressor(n_estimators=160, min_samples_leaf=5, random_state=1, n_jobs=1)
    lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    cv = KFold(5, shuffle=True, random_state=3)
    g_pred = cross_val_predict(rf, X, y, cv=cv)
    r_prob = cross_val_predict(lr, X, risk, cv=cv, method="predict_proba")[:, 1]
    rf.fit(X, y)
    lr.fit(X, risk)
    imp = rf.feature_importances_ / rf.feature_importances_.sum()
    return {
        "rf": rf, "lr": lr,
        "info": {
            "trained_on": f"Simulated cohort of {N_SIM:,} FYP students (hidden effort + skill -> activity and grade, with noise)",
            "samples": N_SIM, "risk_rate": round(float(risk.mean()), 3),
            "metrics": {"grade_mae": round(float(mean_absolute_error(y, g_pred)), 1),
                        "grade_r2": round(float(r2_score(y, g_pred)), 3),
                        "risk_auc": round(float(roc_auc_score(risk, r_prob)), 3),
                        "risk_accuracy": round(float(accuracy_score(risk, r_prob >= 0.5)), 3),
                        "cv": "5-fold cross-validation"},
            "models": {"grade": "Random forest regression (160 trees)", "risk": "Logistic regression (standardised features)"},
            "importance": sorted([{"feature": k, "label": lab, "weight": round(float(w), 3)}
                                  for (k, lab, _, _), w in zip(FEATURES, imp)], key=lambda d: -d["weight"]),
        },
    }


def model() -> dict:
    global _model
    with _lock:
        if _model is None:
            _model = _train()
        return _model


def warm_up() -> None:
    threading.Thread(target=model, daemon=True).start()


def _show(key: str, v: float) -> str:
    unit = next(f[2] for f in FEATURES if f[0] == key)
    if unit == "%":
        return f"{round(v * 100)}%"
    if unit == "x":
        return f"{v:.2f}"
    if unit == "d":
        return f"{int(v)} days"
    if unit == "/100":
        return f"{round(v)}/100"
    return str(int(v))


def features_for(member: dict, analysis_row: dict | None, weeks: int, viva: float | None, attendance: float | None,
                 overdue: int) -> tuple[dict, list[str]]:
    """Build the feature vector for one real student from the contribution analysis (+ viva, meetings)."""
    a = analysis_row or {}
    ts, act = a.get("tasks") or {}, a.get("activity") or {}
    assigned, done = ts.get("assigned", 0), ts.get("done", 0)
    imputed = []
    f = {
        "fair_share": min(float(a.get("fair_share_index") or 0), 2.0),
        "completion": done / assigned if assigned else 0.5,
        "on_time": ts.get("on_time", 0) / done if done else 0.5,
        "overdue": float(overdue),
        "consistency": min(act.get("active_weeks", 0) / max(weeks, 1), 1.0),
        "last_minute": float(act.get("last_minute_share") or 0),
        "gap_days": float(act.get("longest_gap_days") or 0),
        "viva": float(viva) if viva is not None else DEFAULTS["viva"],
        "attendance": float(attendance) if attendance is not None else DEFAULTS["attendance"],
    }
    if not assigned:
        imputed.append("completion")
    if not done:
        imputed.append("on_time")
    if viva is None:
        imputed.append("viva")
    if attendance is None:
        imputed.append("attendance")
    return f, imputed


def predict(students: list[dict]) -> dict:
    """students: [{member_id, name, features, imputed}] -> predictions with explanations."""
    m = model()
    rf, lr = m["rf"], m["lr"]
    out = []
    if students:
        X = np.array([[s["features"][k] for k in KEYS] for s in students], dtype=float)
        trees = np.stack([t.predict(X) for t in rf.estimators_])          # (trees, students)
        grade = rf.predict(X)
        lo, hi = np.percentile(trees, 15, axis=0), np.percentile(trees, 85, axis=0)
        prob = lr.predict_proba(X)[:, 1]
        scaler, clf = lr.named_steps["standardscaler"], lr.named_steps["logisticregression"]
        z = scaler.transform(X)
        push = z * clf.coef_[0]                                            # >0 raises the risk
        for i, s in enumerate(students):
            drivers = []
            for j in np.argsort(-np.abs(push[i]))[:4]:
                k, label, _, _ = FEATURES[j]
                if abs(push[i, j]) < 0.15:
                    continue
                raises = push[i, j] > 0
                drivers.append({"feature": k, "label": label, "value": _show(k, X[i, j]), "raises_risk": bool(raises),
                                "strength": round(float(abs(push[i, j])), 2), "imputed": k in s["imputed"]})
            p = float(prob[i])
            out.append({"member_id": s["member_id"], "name": s["name"],
                        "predicted_grade": round(float(grade[i]), 1), "range": [round(float(lo[i])), round(float(hi[i]))],
                        "letter": letter(float(grade[i])), "risk_probability": round(p, 3),
                        "risk_level": "high" if p >= 0.5 else "medium" if p >= 0.2 else "low",
                        "drivers": drivers,
                        "features": {k: {"value": s["features"][k], "shown": _show(k, s["features"][k]),
                                         "imputed": k in s["imputed"]} for k in KEYS},
                        "advice": _advice(drivers, p)})
    return {"model": m["info"], "features": [{"key": k, "label": lab, "good_when": "high" if d > 0 else "low"}
                                              for k, lab, _, d in FEATURES], "students": out}


ADVICE = {
    "completion": "Agree two small tasks they can finish this week.",
    "on_time": "Set nearer deadlines and check in before each one.",
    "overdue": "Clear the overdue tasks first - reassign if they are blocked.",
    "consistency": "Ask for a short progress update every week, not only before deadlines.",
    "last_minute": "Spread the work out: weekly mini-deadlines instead of one big one.",
    "gap_days": "Check in now - they have gone quiet for a long time.",
    "viva": "Ask them to explain their own module; schedule a practice viva.",
    "attendance": "Make sure they join the team meetings.",
    "fair_share": "Give them a clearly owned part of the project.",
}


def _advice(drivers: list[dict], p: float) -> str:
    bad = [d for d in drivers if d["raises_risk"] and not d["imputed"]]
    if p < 0.2 and not bad:
        return "On a good path - keep the current rhythm."
    return ADVICE[bad[0]["feature"]] if bad else "Not enough recorded work yet - check in with the student."
