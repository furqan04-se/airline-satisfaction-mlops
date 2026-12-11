"""Dataset-wide decision support: for passengers the model predicts as
dissatisfied, which single actionable change flips them to satisfied?

Uses the same held-out test split as train_model.py, aggregates per passenger
group (type of travel x customer type) and writes
backend/models/insights.json (served by GET /insights) and
frontend/public/insights.json (fallback for the static demo).
"""
import json
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split

from counterfactuals import THRESHOLD, levers_for, satisfied_probability

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = joblib.load(ROOT / "backend/models/model_bundle.joblib")
MODEL, FEATURES = BUNDLE["pipeline"], BUNDLE["features"]
CHUNK = 1000

df = pd.read_csv(ROOT / "data/train.csv")
df = df.drop(columns=[c for c in ["Unnamed: 0", "id"] if c in df.columns])
y = (df["satisfaction"] == "satisfied").astype(int)
X = df.drop(columns=["satisfaction"])
_, X_test, _, y_test = train_test_split(X, y, test_size=0.20, random_state=42)

pred = MODEL.predict(X_test)
metrics = {"accuracy": float(accuracy_score(y_test, pred)),
           "f1": float(f1_score(y_test, pred)),
           "test_passengers": int(len(X_test))}

unhappy = X_test[pred == 0]
records = unhappy.to_dict("records")
groups = (unhappy["Type of Travel"] + " · " + unhappy["Customer Type"]).tolist()

# One row per (passenger, lever): does any value of the lever flip them,
# the cheapest flipping increase, and the probability uplift at the lever max.
lever_rows = []
for start in range(0, len(records), CHUNK):
    chunk = records[start:start + CHUNK]
    rows, meta = [], []
    for pid, data in enumerate(chunk, start=start):
        rows.append([data[f] for f in FEATURES])
        meta.append((pid, None, None, None))
        for lever in levers_for(data):
            last = len(lever["options"]) - 1
            for oi, option in enumerate(lever["options"]):
                changed = {**data, **option["updates"]}
                rows.append([changed[f] for f in FEATURES])
                meta.append((pid, lever["feature"], option["cost"], oi == last))
    probs = satisfied_probability(MODEL, rows, FEATURES)
    frame = pd.DataFrame(meta, columns=["pid", "feature", "cost", "is_max"])
    frame["p"] = probs
    base = frame[frame["feature"].isna()].set_index("pid")["p"]
    options = frame[frame["feature"].notna()].copy()
    options["base"] = options["pid"].map(base)
    options["flips"] = options["p"] >= THRESHOLD
    for (pid, feature), opts in options.groupby(["pid", "feature"], sort=False):
        flipping = opts[opts["flips"]]
        top = opts[opts["is_max"]].iloc[0]
        lever_rows.append({
            "pid": pid, "feature": feature,
            "flips": not flipping.empty,
            "min_increase": float(flipping["cost"].min()) if not flipping.empty else np.nan,
            "p_flip": float(flipping.sort_values("cost")["p"].iloc[0]) if not flipping.empty else np.nan,
            "uplift": float(top["p"] - top["base"]),
        })
    print(f"scored {min(start + CHUNK, len(records))}/{len(records)} passengers")

levers = pd.DataFrame(lever_rows)
levers["group"] = levers["pid"].map(dict(enumerate(groups)))

# Best (cheapest, then most confident) single fix per passenger.
best = (levers[levers["flips"]]
        .sort_values(["pid", "min_increase", "p_flip"], ascending=[True, True, False])
        .drop_duplicates("pid"))


def summarise(name, pids):
    sub = levers[levers["pid"].isin(pids)]
    n = len(pids)
    fixes = best[best["pid"].isin(pids)]
    features = []
    for feature, rows in sub.groupby("feature"):
        flipped = rows[rows["flips"]]
        features.append({
            "feature": feature,
            "flip_rate": len(flipped) / n,
            "best_fix_share": int((fixes["feature"] == feature).sum()) / n,
            "avg_uplift": float(rows["uplift"].mean()),
            "median_increase": (float(flipped["min_increase"].median())
                                if len(flipped) else None),
        })
    features.sort(key=lambda f: (-f["flip_rate"], -f["avg_uplift"]))
    return {"group": name, "dissatisfied": n,
            "fixable_single_change": len(fixes) / n if n else 0.0,
            "features": features}


all_pids = list(range(len(records)))
pid_groups = pd.Series(groups)
summary = [summarise("All passengers", all_pids)]
for travel in ["Business travel", "Personal Travel"]:
    for customer in ["Loyal Customer", "disloyal Customer"]:
        name = f"{travel} · {customer}"
        summary.append(summarise(name, pid_groups[pid_groups == name].index.tolist()))

out = {"generated": date.today().isoformat(), "model": metrics,
       "predicted_dissatisfied": len(records), "groups": summary}
text = json.dumps(out, indent=2)
(ROOT / "backend/models/insights.json").write_text(text, encoding="utf-8")
(ROOT / "frontend/public/insights.json").write_text(text, encoding="utf-8")
print(f"Wrote insights for {len(records)} dissatisfied passengers")
for g in summary:
    top = ", ".join(f"{f['feature']} {f['flip_rate']:.0%}" for f in g["features"][:3])
    print(f"  {g['group']} (n={g['dissatisfied']}, fixable {g['fixable_single_change']:.0%}): {top}")
