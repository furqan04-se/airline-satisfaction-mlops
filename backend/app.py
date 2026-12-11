import json
from pathlib import Path
import joblib
import pandas as pd
from flask import Flask, jsonify, request

from counterfactuals import explain

BASE = Path(__file__).resolve().parent
BUNDLE = joblib.load(BASE / "models/model_bundle.joblib")
MODEL = BUNDLE["pipeline"]
FEATURES = BUNDLE["features"]
TASK = BUNDLE.get("task", "classification")
LABELS = BUNDLE.get("labels", {})
INSIGHTS_PATH = BASE / "models/insights.json"

app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify(status="ok", features=len(FEATURES), task=TASK)

@app.get("/insights")
def insights():
    if not INSIGHTS_PATH.exists():
        return jsonify(error="Insights not built. Run build_insights.py"), 404
    return jsonify(json.loads(INSIGHTS_PATH.read_text(encoding="utf-8")))


@app.post("/predict")
def predict():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Expected a JSON object"), 400
    missing = [f for f in FEATURES if f not in data]
    extra = [f for f in data if f not in FEATURES]
    if missing or extra:
        return jsonify(error="Input schema mismatch",
                       missing=missing, extra=extra), 400
    try:
        age = float(data["Age"])
    except (TypeError, ValueError):
        return jsonify(error="Invalid age"), 400
    if age < 7:
        return jsonify(error="Age is not suitable. The minimum age is 7."), 400
    frame = pd.DataFrame([[data[f] for f in FEATURES]], columns=FEATURES)
    try:
        prediction = MODEL.predict(frame)[0]
        prediction = (prediction.item() if hasattr(prediction, "item")
                      else prediction)
        result = {"prediction": prediction, "task": TASK,
                  "label": LABELS.get(prediction),
                  "disclaimer": "Research/teaching prototype only."}
        if TASK == "classification" and hasattr(MODEL, "predict_proba"):
            result["probabilities"] = MODEL.predict_proba(frame)[0].tolist()
            result.update(explain(MODEL, FEATURES, data))
        return jsonify(result)
    except (ValueError, TypeError) as exc:
        return jsonify(error="Invalid input", detail=str(exc)), 400
    except Exception:
        app.logger.exception("Prediction failed")
        return jsonify(error="Prediction processing failed"), 500

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)