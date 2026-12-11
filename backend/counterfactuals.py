"""Counterfactual search: which actionable change flips a dissatisfied
passenger to satisfied?

A "lever" is something an airline can act on: one of the 14 service
ratings (raised step by step up to 5) or flight delays (cut to 0 minutes).
All candidate passengers are scored in a single batched model call.
"""
from itertools import combinations, product

import numpy as np
import pandas as pd

SERVICE_RATING_FEATURES = (
    "Inflight wifi service",
    "Departure/Arrival time convenient",
    "Ease of Online booking",
    "Gate location",
    "Food and drink",
    "Online boarding",
    "Seat comfort",
    "Inflight entertainment",
    "On-board service",
    "Leg room service",
    "Baggage handling",
    "Checkin service",
    "Inflight service",
    "Cleanliness",
)
DELAY_LEVER = "Flight delays"
DELAY_FEATURES = ("Departure Delay in Minutes", "Arrival Delay in Minutes")
DELAY_COST = 1.0  # removing delays is weighted like a one-point rating increase
RATING_MAX = 5
THRESHOLD = 0.5


def _number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if np.isnan(number) else number


def levers_for(data):
    """Every actionable lever with its candidate options, cheapest first."""
    levers = []
    for feature in SERVICE_RATING_FEATURES:
        current = _number(data.get(feature))
        if current is None or not 0 <= current < RATING_MAX:
            continue
        options = [{
            "to": value,
            "cost": value - current,
            "updates": {feature: value},
        } for value in range(int(np.floor(current)) + 1, RATING_MAX + 1)]
        levers.append({"feature": feature, "kind": "rating", "from": current,
                       "from_label": f"{current:g}/5", "options": options})

    delays = [_number(data.get(f)) or 0.0 for f in DELAY_FEATURES]
    if any(d > 0 for d in delays):
        levers.append({
            "feature": DELAY_LEVER, "kind": "delay", "from": max(delays),
            "from_label": f"{delays[0]:g} min dep. / {delays[1]:g} min arr.",
            "options": [{"to": 0, "cost": DELAY_COST,
                         "updates": dict.fromkeys(DELAY_FEATURES, 0.0)}],
        })
    return levers


def satisfied_probability(model, rows, features):
    frame = pd.DataFrame(rows, columns=features)
    classes = list(model.classes_)
    return np.asarray(model.predict_proba(frame))[:, classes.index(1)]


def _to_label(lever, option):
    return "on time" if lever["kind"] == "delay" else f"{option['to']:g}/5"


def _change(lever, option, probability):
    return {
        "feature": lever["feature"],
        "kind": lever["kind"],
        "from": lever["from"],
        "to": option["to"],
        "from_label": lever["from_label"],
        "to_label": _to_label(lever, option),
        "increase": option["cost"],
        "satisfied_probability": float(probability),
    }


def explain(model, features, data, max_options=3):
    """Prediction explanation for one passenger (JSON-ready)."""
    levers = levers_for(data)
    rows, index = [[data[f] for f in features]], []
    for li, lever in enumerate(levers):
        for oi, option in enumerate(lever["options"]):
            changed = {**data, **option["updates"]}
            rows.append([changed[f] for f in features])
            index.append((li, oi))
    probs = satisfied_probability(model, rows, features)
    base = float(probs[0])
    by_option = {key: p for key, p in zip(index, probs[1:])}

    impact = []
    singles = []
    for li, lever in enumerate(levers):
        best_oi = len(lever["options"]) - 1
        best_p = by_option[(li, best_oi)]
        impact.append({
            "feature": lever["feature"], "kind": lever["kind"],
            "from_label": lever["from_label"],
            "to_label": _to_label(lever, lever["options"][best_oi]),
            "satisfied_probability": float(best_p),
            "uplift": float(best_p - base),
            "flips": bool(base < THRESHOLD <= best_p),
        })
        for oi, option in enumerate(lever["options"]):
            if by_option[(li, oi)] >= THRESHOLD:
                singles.append(_change(lever, option, by_option[(li, oi)]))
                break
    impact.sort(key=lambda item: -item["uplift"])

    if base >= THRESHOLD:
        counterfactual = {"status": "already_satisfied", "changes": []}
    elif singles:
        singles.sort(key=lambda c: (c["increase"], -c["satisfied_probability"]))
        counterfactual = {"status": "found", "changes": singles[:max_options]}
    else:
        counterfactual = _pair_search(model, features, data, levers)

    return {"satisfied_probability": base, "feature_impact": impact,
            "counterfactual": counterfactual}


def _pair_search(model, features, data, levers):
    rows, index = [], []
    for (a, la), (b, lb) in combinations(enumerate(levers), 2):
        for (ia, oa), (ib, ob) in product(enumerate(la["options"]),
                                          enumerate(lb["options"])):
            changed = {**data, **oa["updates"], **ob["updates"]}
            rows.append([changed[f] for f in features])
            index.append((a, ia, b, ib))
    if not rows:
        return {"status": "no_change_found", "changes": []}
    probs = satisfied_probability(model, rows, features)
    best = None
    for (a, ia, b, ib), p in zip(index, probs):
        if p < THRESHOLD:
            continue
        cost = levers[a]["options"][ia]["cost"] + levers[b]["options"][ib]["cost"]
        if best is None or (cost, -p) < (best[0], -best[1]):
            best = (cost, p, a, ia, b, ib)
    if best is None:
        return {"status": "no_change_found", "changes": []}
    _, p, a, ia, b, ib = best
    return {"status": "found_combination", "changes": [
        _change(levers[a], levers[a]["options"][ia], p),
        _change(levers[b], levers[b]["options"][ib], p),
    ]}
