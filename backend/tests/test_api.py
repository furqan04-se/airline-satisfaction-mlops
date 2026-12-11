import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app import app, FEATURES

PAYLOAD = json.loads((ROOT / "backend/test_payload.json").read_text(encoding="utf-8"))

def test_health():
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json()["features"] == len(FEATURES)

def test_predict_valid():
    response = app.test_client().post("/predict", json=PAYLOAD)
    assert response.status_code == 200, response.get_json()
    assert "prediction" in response.get_json()


def test_predict_returns_smallest_single_rating_counterfactual(monkeypatch):
    class WifiThresholdModel:
        classes_ = [0, 1]

        def predict(self, frame):
            return (frame["Inflight wifi service"] >= 4).astype(int).to_numpy()

        def predict_proba(self, frame):
            satisfied = self.predict(frame).astype(float)
            return np.column_stack([1 - satisfied, satisfied])

    monkeypatch.setattr("app.MODEL", WifiThresholdModel())
    response = app.test_client().post("/predict", json=PAYLOAD)

    assert response.status_code == 200, response.get_json()
    counterfactual = response.get_json()["counterfactual"]
    assert counterfactual["status"] == "found"
    assert counterfactual["changes"] == [{
        "feature": "Inflight wifi service",
        "kind": "rating",
        "from": 2.0,
        "to": 4,
        "from_label": "2/5",
        "to_label": "4/5",
        "increase": 2.0,
        "satisfied_probability": 1.0,
    }]
    impact = response.get_json()["feature_impact"]
    assert impact[0]["feature"] == "Inflight wifi service"
    assert impact[0]["flips"] is True


def test_predict_finds_two_feature_combination(monkeypatch):
    class TwoServicesModel:
        classes_ = [0, 1]

        def predict(self, frame):
            return self.predict_proba(frame)[:, 1].round().astype(int)

        def predict_proba(self, frame):
            ok = ((frame["Inflight wifi service"] >= 3)
                  & (frame["Online boarding"] >= 3)).astype(float).to_numpy()
            return np.column_stack([1 - ok, ok])

    monkeypatch.setattr("app.MODEL", TwoServicesModel())
    response = app.test_client().post("/predict", json=PAYLOAD)
    counterfactual = response.get_json()["counterfactual"]
    assert counterfactual["status"] == "found_combination"
    assert {c["feature"] for c in counterfactual["changes"]} == {
        "Inflight wifi service", "Online boarding"}
    assert all(c["to"] == 3 for c in counterfactual["changes"])


def test_real_model_returns_explanation():
    body = app.test_client().post("/predict", json=PAYLOAD).get_json()
    assert body["counterfactual"]["status"] in {
        "found", "found_combination", "no_change_found", "already_satisfied"}
    assert len(body["feature_impact"]) > 0
    assert 0 <= body["satisfied_probability"] <= 1


def test_insights_endpoint():
    response = app.test_client().get("/insights")
    assert response.status_code == 200
    groups = response.get_json()["groups"]
    assert len(groups) == 5
    assert groups[0]["features"]


def test_predict_missing_feature():
    incomplete = dict(PAYLOAD)
    incomplete.pop(FEATURES[0])
    response = app.test_client().post("/predict", json=incomplete)
    assert response.status_code == 400

def test_predict_invalid_json():
    response = app.test_client().post("/predict", data="not-json",
                                      content_type="application/json")
    assert response.status_code == 400

def test_predict_rejects_age_below_seven():
    underage = dict(PAYLOAD)
    underage["Age"] = 6
    response = app.test_client().post("/predict", json=underage)
    assert response.status_code == 400
    assert "minimum age is 7" in response.get_json()["error"]