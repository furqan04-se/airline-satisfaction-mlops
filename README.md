# Airline Passenger Satisfaction Predictor

Full-stack ML app: a scikit-learn model, a Flask API, an Angular frontend,
Docker Compose, GitHub Actions CI and GitHub Pages deployment.

It predicts whether a passenger is satisfied and, for dissatisfied passengers,
finds the smallest actionable change (a service rating or flight delays) that
flips the model's prediction to satisfied. Results are also aggregated per
passenger group (business/personal travel x loyal/disloyal customer).

## Project structure

```
backend/
  app.py               Flask API: /health, /predict, /insights
  counterfactuals.py   Counterfactual search (single change, then 2-change fallback)
  train_model.py       Trains the HistGradientBoosting pipeline
  build_insights.py    Dataset-wide, per-group counterfactual analysis
  models/              model_bundle.joblib, insights.json
  tests/               pytest suite
frontend/              Angular app (served by nginx in Docker)
data/                  train.csv (Kaggle Airline Passenger Satisfaction)
compose.yaml           Runs backend + frontend together
.github/workflows/     ci.yml (tests, build, Docker), pages.yml (GitHub Pages)
```

## API

| Method | Path | Returns |
|---|---|---|
| GET | `/health` | Service status and feature count |
| POST | `/predict` | Prediction, probabilities, `counterfactual` and `feature_impact` |
| GET | `/insights` | Per-group summary of which changes flip dissatisfied passengers |

`counterfactual.status` is one of `found` (up to 3 single changes, smallest
first), `found_combination` (cheapest pair of changes), `already_satisfied`
or `no_change_found`.

## Run locally

1. Backend: `python backend/app.py` (http://127.0.0.1:5000)
2. Frontend: `cd frontend`, then `npx ng serve --proxy-config proxy.conf.json`
   (http://localhost:4200)

## Run with Docker Compose

```sh
docker compose up --build
```

Open the app at http://localhost:8080. nginx serves Angular and forwards
`/api` to the backend. The backend health endpoint is at
http://localhost:5000/health. Stop with `docker compose down`.

## Rebuild the model and insights

```sh
python backend/train_model.py      # needs data/train.csv
python backend/build_insights.py   # about 6 minutes; writes both insights.json files
```

Run `build_insights.py` again after retraining.

## Tests

```sh
python -m pytest -q backend/tests
cd frontend && npx ng test --watch=false
```

## CI/CD

- `ci.yml`: backend tests, Angular build, then `docker compose build` and a
  smoke test of the running containers.
- `pages.yml`: deploys the static Angular build to GitHub Pages. Predictions
  need the backend, so the Pages demo shows only the dataset-wide insights.

## Limitations

Counterfactuals are model what-ifs, not causal evidence. Raising inflight wifi
dominates the results because a wifi rating of 5 is strongly associated with
satisfaction in this dataset. Research/teaching prototype only.
