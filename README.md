# Readmission Risk Dashboard (Simulation)

A simulated version of the Group 9 (MAI 104) early hospital readmission risk dashboard. It runs the team's LightGBM model on held-out patients, inside a simulated hospital with a clock, roles, monitoring and governance.

**Simulation only. Not for clinical use.**

- Design: [docs/Implementation_Plan.md](docs/Implementation_Plan.md)
- Build plan for the first phases: [docs/plans/2026-11-28-foundation.md](docs/plans/2026-11-28-foundation.md)

## Model files

The app needs three files from the team's Colab notebook in `backend/artifacts/`:

- `readmission_model_v1.joblib`
- `holdout_test_cleaned.csv`
- `train_baseline_cleaned.csv`

plus `versions.json`, the library versions recorded at export. The export code is in brief Section 5.5 and plan Phase 0.

Until those files arrive, the app runs on a **development stand-in**: synthetic patients and a small model trained on them. Every screen then shows a red strip saying so. To make the stand-in:

```powershell
cd backend
.venv\Scripts\python -m devtools.make_standin --out artifacts
```

The script refuses to overwrite the team's real model.

## First-time setup

Needs Python 3.13 (the model was trained with LightGBM 4.6.0 and scikit-learn 1.6.1) and Node.js.

```powershell
cd backend
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
cd ..\frontend
npm install
```

## Running

Backend (port 8000):

```powershell
cd backend
.venv\Scripts\python -m uvicorn app.main:create_app --factory --port 8000
```

Front end with live reload (port 5173, calls the backend through a proxy):

```powershell
cd frontend
npm run dev
```

Then open http://localhost:5173. The sign-in page lists demo accounts for every role. The demo password is in `backend/app/seed_accounts.json`.

After `npm run build`, the backend also serves the built front end on port 8000, so one program runs the whole app.

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest -q
cd ..\frontend
npm test
```

`tests/test_parity_real.py` checks that the app reproduces the notebook's held-out results (recall 0.489, precision 0.193, 29.1% flagged). It is skipped until the team's real model is in `backend/artifacts/`.

## Settings

Environment variables, all optional:

| Variable | Default | Meaning |
|---|---|---|
| `RSIM_ARTIFACTS_DIR` | `backend/artifacts` | Where the model files are |
| `RSIM_DB_URL` | `sqlite:///backend/data/readmission_sim.db` | Database |
| `RSIM_QUICK_SIGNIN` | `1` | One-click demo sign-in. Turn off before putting the app online |
| `RSIM_COOKIE_SECURE` | `0` | Set to `1` when served over HTTPS |
| `RSIM_SEED` | `42` | Seed for the simulation |
