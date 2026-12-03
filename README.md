# CarePath: Readmission Risk Dashboard

CarePath is a discharge dashboard for adults with diabetes. It ranks the patients going home by how likely they are to come back to hospital within 30 days, shows the reasons behind each score, and helps the discharge nurse plan follow-up before the patient leaves. A system administrator watches how the model performs once it is in use.

Built by Group 9 for MAI 104 AI Project Management at Seneca Polytechnic.

**Not for clinical use.** The hospital, units, staff and patient names are made up. The patients are held-out records from the [Diabetes 130-US Hospitals for Years 1999-2008](https://archive.ics.uci.edu/dataset/296/diabetes+130-us+hospitals+for+years+1999-2008) dataset.

## Who did what

The data exploration (EDA), preprocessing, and model development and evaluation were done by our team. That work is in [Group9_AI_Project_Management_104_Final](Group9_AI_Project_Management_104_Final), which holds the model notebook and the dataset. We compared multinomial logistic regression, LightGBM and CatBoost with five-fold cross-validation grouped by patient, and chose a class-weighted LightGBM model. On the held-out test set it reaches recall 0.489 and precision 0.193 for readmission within 30 days, and flags 29.1% of patients.

The app was developed with the help of AI. It is meant to showcase the model working in a discharge setting: how a nurse would see the scores, review patients and plan follow-up calls, and how an administrator would monitor the model, check fairness and respond to concerns.

## Screenshots

### Discharge nurse

**Sign in.** Each person signs in with a username and password, and their role decides which screens they see.

![Sign in](docs/screenshots/sign-in.png)

**Shift overview.** Reviews still to do today, calls assigned to the nurse, and the next patients to review.

![Nurse overview](docs/screenshots/nurse-overview.png)

**Discharge overview.** Today's numbers, the discharge queue ranked by score, and the selected patient's summary side by side.

![Discharge overview](docs/screenshots/discharge-overview.png)

**Patient record.** The risk band and score, why the patient ranks where they do, the factors that moved the score, and every input the model used.

![Patient record](docs/screenshots/patient-record.png)

**Follow-up plan.** The unit's call list, with a priority, a follow-up type and the person who makes each call.

![Follow-up plan](docs/screenshots/follow-up-plan.png)

**Entering a discharge by hand.** For a patient with diabetes who is missing from the record feed. The patient is scored as soon as the entry is saved.

![Enter a discharge by hand](docs/screenshots/manual-entry.png)

### System administrator

**Administrator overview.** What needs attention, model health next to the test-set baseline, and the status of each unit.

![Administrator overview](docs/screenshots/admin-overview.png)

**Monitoring.** Each measure uses only the outcomes that have arrived, with its 95% range and the test-set baseline beside it.

![Monitoring](docs/screenshots/monitoring.png)

**Fairness.** Recall and the share flagged by age band, sex and race, so a gap between groups shows up early.

![Fairness](docs/screenshots/fairness.png)

**Admin console.** Moving the decision weight shows how recall, precision and the share flagged would change, before anything is applied.

![Admin console](docs/screenshots/admin-console.png)

**Audit log.** Every action is recorded as a plain sentence with the time, the person and their role.

![Audit log](docs/screenshots/audit-log.png)

## Documents

- Design: [docs/Implementation_Plan.md](docs/Implementation_Plan.md)
- Every screen described: [docs/Screen_Guide.md](docs/Screen_Guide.md)
- Demo script: [docs/Demo_Script.md](docs/Demo_Script.md)
- Decisions made during the build: [docs/Build_Notes.md](docs/Build_Notes.md)
- Putting the team's model on the app: [docs/Load_Your_Model.md](docs/Load_Your_Model.md)

The screens read like a tool in use at a hospital and do not mention that the setting is simulated. The team documents still describe it as a simulation.

## Quick start on this laptop

Needs Python 3.13 and Node.js.

```powershell
.\start.ps1
```

This sets up anything missing, builds the front end and opens http://localhost:8000. Use `-Fresh` for a clean database before a demo, and `-Network` to let other devices on the same Wi-Fi open it.

Sign in with a username and password. The accounts are two discharge nurses (`nurse1` Priya Raman, `nurse2` Tomas Lindqvist) and the system administrator (`admin` Daniel Brooks). All three share the password in `backend/app/seed_accounts.json`.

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

Everyone signs in with a username and password. The database resets when the host restarts.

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
| `RSIM_QUICK_SIGNIN` | `0` | One-click sign-in route, used by the tests only |
| `RSIM_DEMO_PASSWORD` | from `seed_accounts.json` | Password given to demo accounts when the database is created |
| `RSIM_COOKIE_SECURE` | `0` | Set to `1` when served over HTTPS |
| `RSIM_SEED` | `42` | Seed for the simulation |
