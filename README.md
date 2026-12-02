# CarePath: Readmission Risk Dashboard (Simulation)

A simulated version of the Group 9 (MAI 104) early hospital readmission risk dashboard for adults with diabetes. It runs the team's LightGBM model on held-out patients inside a simulated hospital with a clock, two roles (the discharge nurse and the system administrator), monitoring, fairness, incidents and an admin console.

**Simulation only. Not for clinical use.**

The screens read like a tool in use at the hospital and do not say they are a simulation (owner ruling, 2 Dec 2026). This README and the team documents still describe it as one. [docs/Screen_Guide.md](docs/Screen_Guide.md) describes every screen for the submission.

- Design: [docs/Implementation_Plan.md](docs/Implementation_Plan.md)
- Demo script: [docs/Demo_Script.md](docs/Demo_Script.md)
- Decisions made during the build: [docs/Build_Notes.md](docs/Build_Notes.md)
- Putting the team's model on the app: [docs/Load_Your_Model.md](docs/Load_Your_Model.md)

## Quick start on this laptop

Needs Python 3.13 and Node.js.

```powershell
.\start.ps1
```

This sets up anything missing, builds the front end and opens http://localhost:8000. Use `-Fresh` for a clean database before a demo, and `-Network` to let other devices on the same Wi-Fi open it.

The sign-in page lists the demo accounts: two discharge nurses and the system administrator. The demo password is in `backend/app/seed_accounts.json`.

## What is in the app

| Area | Screens |
|---|---|
| Clinical | Discharge overview (today's numbers, the discharge queue with stay, destination, top reason and a review filter, and a patient summary side by side), clinical review with clinician-set priority (disagree needs a reason), follow-up plan with call slots, full patient record with SHAP chart, manual discharge entry for when the record feed is down, Report a concern on every nurse screen |
| Overview | Nurse: to-do cards, next to review, today on the unit, my calls, band guide. Admin: what needs attention, model health, units, recent changes, today |
| Oversight (admin) | Monitoring (model, calibration, data quality, drift, system health, clinical use, coverage), fairness, incidents, concern triage and pause, audit log in plain sentences |
| Administration (admin) | Admin console (live decision weight with its test-set results, rules, units with go-live and feed controls, clinical options, users), reports with CSV and print, a Data tab (hospital clock, saved points, covering nurse reviews, site faults, load test, reset), settings history |

The discharge nurse sees the clinical screens only. Everything else belongs to the system administrator.

## Model files

The app needs these files from the team's Colab notebook in `backend/artifacts/`:

- `readmission_model_v1.joblib`
- `holdout_test_cleaned.csv`
- `train_baseline_cleaned.csv`
- `versions.json`, the library versions recorded at export

[docs/Load_Your_Model.md](docs/Load_Your_Model.md) has the export code for Colab and every step after it. No code changes are needed.

On 2 Dec 2026 the team's model was rebuilt on the laptop by running the notebooks' own cells (`Diabetes_Readmission_Data_EDA.ipynb`, then `Diabetes_ModelValidation (5).ipynb`) and the export code. It matches the notebook: recall 0.489, precision 0.193, 29.1% flagged, and `test_parity_real.py` passes. The app now runs `readmit-lgbm-tier3-v1`. The script is `backend/devtools/build_real_model.py`.

Without those files the app runs on a **development stand-in**: synthetic patients and a small model trained on them, tuned to behave roughly like the team's model. The stand-in used until 2 Dec is kept in `backend/artifacts/standin-backup/`. To remake it:

```powershell
cd backend
.venv\Scripts\python -m devtools.make_standin --out artifacts
```

The script refuses to overwrite the team's real model.

## Putting it online

The `Dockerfile` builds one container that serves the whole app. It suits Hugging Face Spaces (Docker type, free CPU tier) or Render.

1. Create a Space with the Docker SDK and push this folder to it. To use the team's model, include `backend/artifacts/` in that push. Without it, the container makes the stand-in.
2. In the Space settings, add a secret `RSIM_DEMO_PASSWORD` so the password in this repository does not work there.
3. Share the direct app link (ending in `.hf.space`), not the Space page. Browsers can block sign-in cookies inside the Space page's frame.

Quick sign-in stays on in the container so an audience can switch accounts in one click. Anyone with the link can then act as the admin, which is fine for synthetic data. Set `RSIM_QUICK_SIGNIN=0` to require passwords. The database resets when the host restarts.

## Running for development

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

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest -q
cd ..\frontend
npm test
```

- `tests/test_acceptance.py` covers acceptance criteria 2 to 10 of the brief.
- `tests/test_route_access.py` tries every protected route as both roles.
- `tests/test_metrics.py` checks the monitoring maths against scikit-learn and hand-worked examples.
- `tests/test_parity_real.py` checks that the app reproduces the notebook's held-out results (recall 0.489, precision 0.193, 29.1% flagged). It is skipped until the team's real model is in `backend/artifacts/`.

## Settings

Environment variables, all optional:

| Variable | Default | Meaning |
|---|---|---|
| `RSIM_ARTIFACTS_DIR` | `backend/artifacts` | Where the model files are |
| `RSIM_DB_URL` | `sqlite:///backend/data/readmission_sim.db` | Database |
| `RSIM_QUICK_SIGNIN` | `1` | One-click demo sign-in |
| `RSIM_DEMO_PASSWORD` | from `seed_accounts.json` | Password given to demo accounts when the database is created |
| `RSIM_COOKIE_SECURE` | `0` | Set to `1` when served over HTTPS |
| `RSIM_SEED` | `42` | Seed for the simulation |
