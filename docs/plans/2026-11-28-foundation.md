# Foundation (Phases 0 to 3) Implementation Plan

**Goal:** Build the parts every later screen stands on: the scoring core, login with server-side roles and an audit log, the app shell, and the simulation engine.

**Architecture:** A FastAPI backend loads a model bundle once at startup and scores encounters drawn from a held-out CSV by a server-side simulated clock. SQLite holds all state. A React shell signs users in, shows navigation filtered by role, and shows the banner and status strip.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy 2, SQLite, LightGBM 4.6.0, scikit-learn 1.6.1, pandas, pytest. React 18 with TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, lucide-react, Vitest.

**Spec:** `readmission-sim/docs/Implementation_Plan.md` (version 1.1). Project facts: `Readmission_App_Agent_Brief.md` in the Final Group Project folder.

## Global Constraints

- Every screen shows the banner text exactly: `Simulation only. Not for clinical use.`
- Every score shows the model version, the scoring time and the text `Advisory only. Clinical judgement decides.`
- Class order is `["NO", "<30", ">30"]` (0, 1, 2). Default decision weights are `(1.0, 1.15, 1.0)`.
- Band mapping: weighted class `<30` is `High`, `>30` is `Moderate`, `NO` is `Low`.
- Inputs reach the model as a plain array in the exact `feature_columns` order of the bundle.
- The `<30` probability is only ever called a "relative score". Never a percentage chance.
- Role checks run on the server for every route. Hiding a menu item is not protection.
- `encounter_id` and `patient_nbr` are never sent to clinician roles. Labels are not readable before their outcome arrives (discharge plus 720 simulated hours).
- No emojis in the UI. Icons come from lucide-react.
- The repo's local git email is the owner's GitHub noreply address.
- Until the team's exported bundle is present, the app runs on a **development stand-in** bundle. Every screen then shows a red strip: `Development stand-in model. Not the team's model.`

## Rulings made while planning (my calls)

| Ruling | Reason |
|---|---|
| SHAP values come from LightGBM's built-in TreeSHAP (`pred_contrib=True`), not the `shap` package | Same algorithm and same numbers as `TreeExplainer` for this model, without the numba dependency chain. An optional test compares the two when `shap` is installed |
| Reasons are grouped by input field. The SHAP values of all one-hot columns from one field are added together | Gives "Discharge disposition: Transferred to Other Care (raises)" instead of a raw dummy column name. SHAP values add, so the total is exact |
| Development uses a synthetic stand-in bundle built by `devtools/make_standin.py`, in the exact export format | The real files are not exported yet. The EDA cleaning rules are not on this PC, so real rows cannot be rebuilt without guessing. Synthetic rows are clearly fake, and they exercise the same loading, encoding and explaining code |
| Labels live only in the held-out store and in `Outcome` rows. `Encounter` has no label column | Makes "label hidden until outcome" true by construction |
| Simulated time is an integer hour count from hour 0. Day 0 is the first day of the silent run | Hour-based rules (pause within 1 hour, feed failure over 4 hours) need hours |
| Passwords are hashed with the standard library's `hashlib.scrypt` | No extra dependency |

## Review Focus

1. **A record with a category the encoder never saw** (a site codes a new admission type). Expected: scored with that field as all zeros, counted as an unseen category, no crash. Test: `test_unseen_category_scores_and_is_flagged` in Task 3.
2. **The bundle file is missing or was made with other library versions.** Expected: the app refuses to start with a message naming the file or the mismatched package. Test: `test_load_bundle_missing_file` and `test_version_mismatch_refuses` in Task 2.
3. **A jump far ahead, past a site's last unused row.** Expected: the feed stops at the last row, a notice is recorded, no row is used twice, outcomes for discharges inside the jump still arrive at exactly plus 720 hours. Tests: `test_pool_exhaustion_stops_feed` and `test_jump_outcomes_exact` in Task 8.
4. **A session token that is expired, forged, or belongs to a disabled user.** Expected: 401 on every protected route. Test: `test_bad_sessions_rejected` in Task 5.
5. **Reset while the clock is playing.** Expected: the background tick and the reset never interleave. After reset the state is the seeded start. Test: `test_reset_while_playing` in Task 9.

---

## File structure

```
readmission-sim/
  .gitignore                     artifacts, venv, node_modules, *.db
  README.md                      how to run
  backend/
    requirements.txt             pinned
    app/
      main.py                    create_app(settings) -> FastAPI
      config.py                  AppSettings (env based)
      project_defaults.json      Section 7 thresholds, original and revised targets
      db.py                      engine, SessionLocal, Base, init_db()
      models.py                  all ORM tables
      seed.py                    seed_database(db, settings)
      seed_accounts.json         demo accounts (username, display name, role, site)
      holdout.py                 HoldoutStore
      scoring/
        artifacts.py             ModelBundle, load_bundle(), check_versions()
        encode.py                encode(), field_map()
        scorer.py                Scorer, ScoreResult, FieldContribution
        reasons.py               FIELD_LABELS, reason_text()
        reference.py             run_reference(), tradeoff_curve()
      settings_svc.py            active settings and new versions
      auth/
        passwords.py             hash_password(), verify_password()
        permissions.py           Role, Permission, ROLE_PERMISSIONS
        deps.py                  current_user(), require()
        routes.py                /api/auth/*
      audit.py                   log_action(), /api/audit route
      meta_routes.py             /api/meta/status
      sim/
        names.py                 fake_identity()
        pools.py                 build_pools()
        engine.py                SimulationEngine
        runner.py                background play loop
        routes.py                /api/sim/*
    devtools/
      make_standin.py            synthetic held-out, baseline and stand-in bundle
    tests/
      conftest.py                stand-in artifacts in a temp dir, test client, per-role logins
      test_artifacts.py  test_encode.py  test_scorer.py  test_reasons.py
      test_reference.py  test_settings.py  test_auth.py  test_route_access.py
      test_audit.py  test_engine.py  test_sim_routes.py
      test_parity_real.py        runs only when the real bundle is present
    artifacts/                   (git-ignored) bundle and CSV files
  frontend/
    package.json  vite.config.ts  index.html
    src/
      main.tsx  App.tsx  api.ts  auth.tsx  nav.ts
      components/  Banner.tsx  StatusStrip.tsx  SideNav.tsx  SimControls.tsx  Placeholder.tsx
      pages/  LoginPage.tsx  HomePage.tsx  SimulationPage.tsx  AboutPage.tsx
      nav.test.ts
```

---

### Task 1: Environment, repo and stand-in artifacts

**Files:**
- Create: `.gitignore`, `README.md`, `backend/requirements.txt`, `backend/devtools/make_standin.py`, `backend/tests/conftest.py` (fixture only)

**Interfaces:**
- Produces: `make_standin(out_dir: Path, n_train: int = 6000, n_holdout: int = 20075, seed: int = 42) -> None`, writing `readmission_model_v1.joblib`, `holdout_test_cleaned.csv`, `train_baseline_cleaned.csv` and `versions.json` into `out_dir`. The joblib dict has exactly the keys of brief Section 5.5, with `model_version = "dev-standin-v0"` and an extra key `"is_standin": True`.
- Produces: pytest fixture `artifacts_dir` (session scope) that builds a small stand-in (`n_train=3000, n_holdout=2000`) in a temp dir.

- [ ] **Step 1:** Create `backend/.venv` with Python 3.13. Pin `lightgbm==4.6.0`, `scikit-learn==1.6.1`, `numpy`, `pandas`, `joblib`, `fastapi`, `uvicorn[standard]`, `sqlalchemy>=2`, `httpx`, `pytest`. Install. Run `python -c "import lightgbm, sklearn; print(lightgbm.__version__, sklearn.__version__)"`. Expected: `4.6.0 1.6.1`.
- [ ] **Step 2:** `git init`, set local `user.email` to the noreply address, add `.gitignore`.
- [ ] **Step 3:** Write `make_standin`. Raw columns in this order: the 10 numeric fields of brief 5.2, then the 22 categorical fields in the `ENCODE_COLS` order of notebook cell 6. Draw each categorical from the category lists in brief 5.2 with uneven, fixed probabilities. Draw labels from a fixed logistic rule that raises `<30` with `number_inpatient`, `number_emergency` and `number_diagnoses`, so the stand-in has signal. Fit `OneHotEncoder(drop="first", handle_unknown="ignore", sparse_output=False, dtype=float)` on training rows and build the feature matrix exactly like notebook `apply_encoder` (numeric columns first, then encoder names). Fit `LGBMClassifier(n_estimators=60, num_leaves=15, class_weight="balanced", random_state=42, verbose=-1)` on `np.asarray`. Holdout CSV carries `encounter_id`, `patient_nbr`, `label`.
- [ ] **Step 4:** Run `python -m devtools.make_standin --out artifacts`. Expected: four files, holdout with 20,075 rows and 35 columns.
- [ ] **Step 5:** Commit `chore: project setup and development stand-in artifacts`.

### Task 2: Bundle loading and version checks

**Files:** Create `backend/app/scoring/artifacts.py`, `backend/app/config.py`. Test `backend/tests/test_artifacts.py`.

**Interfaces:**
- Produces: `@dataclass ModelBundle(model, encoder, encode_cols: list[str], raw_columns: list[str], feature_columns: list[str], class_names: list[str], decision_weights: tuple[float, float, float], model_version: str, is_standin: bool)`.
- Produces: `class ArtifactError(Exception)`, `load_bundle(path: Path) -> ModelBundle`, `check_versions(versions_file: Path | None) -> None`.
- Produces: `AppSettings` with fields `artifacts_dir: Path`, `db_url: str`, `secret_key: str`, `quick_signin: bool = True`, `seed: int = 42`, read from env vars prefixed `RSIM_`.

- [ ] **Step 1: Tests.** `test_load_bundle_roundtrip` (stand-in loads, `len(feature_columns) == len(set(feature_columns))`, `class_names == ["NO", "<30", ">30"]`, `is_standin is True`). `test_load_bundle_missing_file` (raises `ArtifactError` whose message contains the file name). `test_bundle_missing_key` (a dict without `"encoder"` raises `ArtifactError` naming `encoder`). `test_version_mismatch_refuses` (a `versions.json` with `"lightgbm": "9.9.9"` raises `ArtifactError` naming `lightgbm`). `test_real_bundle_defaults_not_standin` (a dict without `is_standin` loads as `is_standin == False`).
- [ ] **Step 2:** Run, expect FAIL (module missing).
- [ ] **Step 3:** Implement. `check_versions` compares `lightgbm` and `scikit-learn` from `versions.json` (or the pinned `4.6.0` and `1.6.1` when the file is absent) with the installed versions, and warns rather than fails for numpy and pandas.
- [ ] **Step 4:** Run, expect PASS. Commit `feat: load and check model bundle`.

### Task 3: Encoding and field mapping

**Files:** Create `backend/app/scoring/encode.py`. Test `backend/tests/test_encode.py`.

**Interfaces:**
- Consumes: `ModelBundle`.
- Produces: `encode(bundle: ModelBundle, raw: pd.DataFrame) -> np.ndarray` (shape `(n, len(feature_columns))`, float64).
- Produces: `field_map(bundle: ModelBundle) -> dict[str, str]`, from each feature column to its raw field. Built from `encoder.categories_` and `encoder.drop_idx_`, never by splitting names on `_` (category names such as `Mental_Disorders` contain underscores).
- Produces: `unseen_fields(bundle: ModelBundle, raw: pd.DataFrame) -> list[list[str]]`, per row the fields whose value the encoder never saw.

- [ ] **Step 1: Tests.** `test_encode_matches_notebook_apply_encoder` (a copy of notebook cell 7's `apply_encoder` inside the test, followed by `[feature_columns]`, gives an array equal to `encode`). `test_encode_column_order` (columns reordered in the input frame give the same array). `test_field_map_covers_all_columns` (every feature column maps to a raw field, numeric fields map to themselves, `diag_1_category_Mental_Disorders` maps to `diag_1_category`). `test_unseen_category_scores_and_is_flagged` (a row with `admission_type = "Galactic"` encodes with zeros in all `admission_type_` columns and `unseen_fields` returns `["admission_type"]`).
- [ ] **Step 2:** Run, expect FAIL. **Step 3:** Implement. **Step 4:** Run, expect PASS. Commit `feat: encode records in training column order`.

### Task 4: Scorer, reasons, settings and reference run

**Files:** Create `scoring/scorer.py`, `scoring/reasons.py`, `scoring/reference.py`, `settings_svc.py`, `project_defaults.json`, `db.py`, `models.py`, `holdout.py`. Tests `test_scorer.py`, `test_reasons.py`, `test_reference.py`, `test_settings.py`, `test_parity_real.py`.

**Interfaces:**
- Produces: `@dataclass FieldContribution(field: str, value: str, shap_lt30: float)`.
- Produces: `@dataclass ScoreResult(prob_no: float, prob_lt30: float, prob_gt30: float, weighted_class: int, band: str, contributions: list[FieldContribution], latency_ms: float)`. `contributions` holds all 32 fields, sorted by absolute value, largest first.
- Produces: `class Scorer(bundle)` with `predict_proba(raw) -> np.ndarray`, `classify(proba, weights) -> np.ndarray`, `score(raw: pd.DataFrame, weights: tuple[float, float, float]) -> list[ScoreResult]`. `latency_ms` is the elapsed time of the whole `score` call, given to every row in it.
- Produces: `BANDS = {1: "High", 2: "Moderate", 0: "Low"}`.
- Produces: `reason_text(field: str, value: str, shap_lt30: float) -> str`.
- Produces: `@dataclass ReferenceMetrics(n, recall_lt30, precision_lt30, f1_lt30, auc_lt30, macro_auc, macro_f1, balanced_accuracy, accuracy, pct_flagged, confusion: list[list[int]])`, `run_reference(scorer, holdout: HoldoutStore, weights) -> ReferenceMetrics`, `tradeoff_curve(proba, y, weights) -> list[dict]` with keys `weight, recall_lt30, precision_lt30, pct_flagged`.
- Produces: `HoldoutStore(path: Path)` with `.features: pd.DataFrame` (raw columns only), `.labels: np.ndarray`, `.ids: pd.DataFrame` (`encounter_id`, `patient_nbr`), `len()`.
- Produces: `settings_svc.load_project_defaults() -> dict`, `get_active(db) -> SettingsVersion`, `create_version(db, user_id: int | None, changes: dict, reason: str, approval_ref: str | None = None) -> SettingsVersion`, `decision_weights(sv) -> tuple[float, float, float]`.
- Produces ORM tables (all in `models.py`): `Site, Unit, User, AuthSession, Encounter, Prediction, Explanation, Outcome, Review, SettingsVersion, ReferenceRun, AuditLog, SimState, PoolRow`. Fields as in spec Sections 8 and brief Section 10, plus `Prediction.settings_version`, `Encounter.source_row` (index into the held-out store), `Encounter.inputs` (JSON of the 32 fields), `PoolRow(site_id, source_row, used)`.

`project_defaults.json` holds, as numbers: every row of brief Section 7, the original targets (`auc_lt30 >= 0.75`, `recall_lt30 >= 0.80`, calibration slope `0.8` to `1.2`), the revised targets of spec Section 4.1 (`auc_lt30 >= 0.65`, `recall_lt30 >= 0.45`, `pct_flagged <= 30`, `lift >= 1.5`, `cv_macro_f1_gap <= 0.02`), `decision_weights [1.0, 1.15, 1.0]`, `discharges_per_unit_per_day 20`, `follow_up_types` and `disagree_reasons` from brief module C.

- [ ] **Step 1: Tests.**
  - `test_score_matches_model_directly`: `Scorer.predict_proba` equals `bundle.model.predict_proba(encode(...))` exactly.
  - `test_weights_change_band`: a row whose `<30` probability is just under the others becomes `High` with weight `(1.0, 2.0, 1.0)`.
  - `test_contributions_add_up`: for each row, the sum of `shap_lt30` over 32 fields plus the bias equals the raw `<30` margin from `pred_contrib` to within `1e-6`.
  - `test_contributions_grouped_by_field`: 32 contributions, unique fields, sorted by absolute value.
  - `test_reason_text`: `reason_text("number_inpatient", "3", 0.4) == "3 inpatient stays in the past year (raises)"`, `reason_text("number_inpatient", "1", 0.4) == "1 inpatient stay in the past year (raises)"`, `reason_text("discharge_disposition", "Transferred to Other Care", 0.2) == "Discharged to another care facility (raises)"`, `reason_text("diag_1_category", "Respiratory", -0.3) == "Main diagnosis: Respiratory (lowers)"`. Every one of the 32 fields has a label (no fallback to the raw name).
  - `test_reference_metrics_match_sklearn`: on the stand-in holdout, each metric equals the scikit-learn function on the same predictions.
  - `test_tradeoff_curve_monotone`: share flagged never falls as the weight rises from 1.00 to 2.00.
  - `test_settings_versions`: first `get_active` creates version 1 from defaults with weights `(1.0, 1.15, 1.0)`. `create_version` with a blank reason raises `ValueError`. A new version increments the number and keeps earlier versions unchanged.
  - `test_parity_real` (skipped unless `artifacts/readmission_model_v1.joblib` is not a stand-in): `recall_lt30 == 0.489 ± 0.005`, `precision_lt30 == 0.193 ± 0.005`, `pct_flagged == 29.1 ± 0.5`, `n == 20075`.
- [ ] **Step 2:** Run, expect FAIL. **Step 3:** Implement. Explanations use `bundle.model.booster_.predict(X, pred_contrib=True)`, whose multiclass output is three blocks of `len(feature_columns) + 1` columns. Block 1 is `<30`, and the last column of each block is the bias. **Step 4:** Run, expect PASS. Commit `feat: scoring core, reasons, settings and reference run`.

### Task 5: Login, sessions and permissions

**Files:** Create `auth/passwords.py`, `auth/permissions.py`, `auth/deps.py`, `auth/routes.py`, `seed.py`, `seed_accounts.json`, `main.py`. Tests `test_auth.py`.

**Interfaces:**
- Produces: `Role` (str enum): `nurse, physician, case_manager, clinical_lead, data_scientist, mlops, privacy_officer, pm_sponsor, sys_admin`.
- Produces: `Permission` (str enum) and `ROLE_PERMISSIONS: dict[Role, frozenset[Permission]]`, transcribing brief Section 9 and spec Section 6 in full, including later-phase permissions, so the table is written once.
- Produces: `current_user(request, db) -> User` (401 when no valid session), `require(*perms: Permission)` dependency (403 when the role lacks any of them), `site_scope(user, site_id: int) -> None` (403 when a site-bound role asks for another site).
- Produces routes: `POST /api/auth/login {username, password}` sets an httponly cookie `rsim_session`. `POST /api/auth/logout`. `GET /api/auth/me` returns `{id, display_name, role, site_id, permissions: [...]}`. `GET /api/auth/demo-accounts` returns usernames, names and roles, only when `quick_signin` is on (404 otherwise). `POST /api/auth/quick-signin {username}` signs in as a demo user, only when `quick_signin` is on.
- Produces: `create_app(settings: AppSettings) -> FastAPI`, which loads the bundle, the held-out store and the defaults, creates tables, seeds, and stores the reference run on first start.

Seed data: sites Cedar Valley (Ontario, phase 1, feed on), Maple Harbour General (Ontario, phase 0), Prairie Ridge Health Centre (Manitoba, phase 0), Kilbrennan University Hospital (Ireland, phase 0). Rollout feeds are off. One unit per site. All units start `silent`. Demo accounts: two nurses, one physician, one case manager, one clinical lead and one privacy officer at Cedar Valley, plus one data scientist, one MLOps engineer, one PM or sponsor and one System Administrator. All names are fictional. The demo password lives in `seed_accounts.json`.

- [ ] **Step 1: Tests.** `test_login_success_sets_cookie`, `test_login_wrong_password_401` (with the same message for an unknown user), `test_me_lists_permissions` (a nurse has `worklist.view` and lacks `threshold.change`), `test_bad_sessions_rejected` (expired, made-up and disabled-user tokens all get 401 on `/api/auth/me`), `test_quick_signin_off_404` (with `quick_signin=False`, both quick-sign-in routes return 404), `test_password_hash_not_plain` (the stored hash does not contain the password).
- [ ] **Step 2:** Run, expect FAIL. **Step 3:** Implement. Sessions last 12 real hours. **Step 4:** Run, expect PASS. Commit `feat: login, sessions and role permissions`.

### Task 6: Audit log, status route and route-access test

**Files:** Create `audit.py`, `meta_routes.py`. Tests `test_audit.py`, `test_route_access.py`.

**Interfaces:**
- Produces: `log_action(db, user: User | None, action: str, target: str = "", detail: dict | None = None) -> None`. Each entry stores `user_id, role, action, target, detail, sim_hour, real_time, run_number`.
- Produces: `GET /api/audit?action=&user_id=&limit=` (requires `audit.view`), newest first. No route updates or deletes audit rows.
- Produces: `GET /api/meta/status` (any signed-in user) returns `{banner, model_version, is_standin, sim: {hour, day, playing, speed}, unit: {name, mode} | null, settings_version}`.
- Produces: `PROTECTED_ROUTES: list[tuple[str, str, Permission | None]]` in `tests/test_route_access.py`. Every later task appends its routes here.

- [ ] **Step 1: Tests.** `test_login_and_logout_are_audited`, `test_audit_has_no_write_routes` (PUT, PATCH and DELETE on `/api/audit` give 405), `test_route_access_matrix` (for every route and every role, the status is 200 or 201 when the role has the permission, else 403, and 401 when not signed in).
- [ ] **Step 2 to 4:** FAIL, implement, PASS. Commit `feat: audit log and status`.

### Task 7: React app shell

**Files:** Create everything under `frontend/` in the file structure. Test `frontend/src/nav.test.ts`.

**Interfaces:**
- Consumes: `/api/auth/*`, `/api/meta/status`.
- Produces: `NAV_ITEMS: {path, label, icon, permission}[]` in `nav.ts` and `visibleNav(permissions: string[]) -> NAV_ITEMS`. Pages not built yet use `Placeholder` with the text "Built in a later phase".

Layout: left navigation, the banner across the top in a muted red, a status strip under it (simulated day and hour, unit and mode, model version, settings version). A red stand-in strip when `is_standin`. Login page with a username and password form and, when available, a "Demo accounts" list grouped by role for one-click sign-in. Light theme, neutral greys, one accent colour, Inter or system font.

- [ ] **Step 1: Test.** `visibleNav(["worklist.view"])` includes Worklist and excludes Admin console. `visibleNav([])` returns only items with no permission (About this model).
- [ ] **Step 2 to 4:** FAIL, implement, PASS (`npm test`). Then `npm run build` succeeds with no type errors.
- [ ] **Step 5:** In the in-app browser, sign in as a nurse and as the System Administrator. Check that the navigation differs, the banner shows, and the console has no errors. Commit `feat: app shell with role navigation`.

### Task 8: Simulation engine

**Files:** Create `sim/names.py`, `sim/pools.py`, `sim/engine.py`. Test `test_engine.py`.

**Interfaces:**
- Consumes: `Scorer`, `HoldoutStore`, `settings_svc`, ORM tables.
- Produces: `fake_identity(seed: int, source_row: int) -> tuple[str, str]` (name and MRN, stable for the same inputs, MRN pattern `CV-` plus 7 digits, with the site's own prefix).
- Produces: `build_pools(n_rows: int, seed: int, sizes: dict[int, int]) -> dict[int, list[int]]`, disjoint shuffled row lists per site. Default sizes: pilot 8,000, each rollout site 4,000.
- Produces: `class SimulationEngine(db_factory, scorer, holdout, seed)` with `state() -> dict`, `advance(hours: int) -> dict` (returns counts of discharges, scores and outcomes), `jump_to_day(day: int) -> dict`, `reset(seed: int | None = None) -> None`.

Behaviour: each day, each unit with its feed on draws `discharges_per_unit_per_day` rows at random from its unused pool. Discharge hours are spread from 08:00 to 20:00. At a discharge hour, rows are scored as one batch with the active weights, and `Prediction.shown` is true only if the unit is live. At discharge plus 720 hours, an `Outcome` row is written with the label from the held-out store. When a pool runs out, the unit's feed turns off and an audit entry `feed.exhausted` is written. Optional auto-reviewer (off by default, settings `agree_rate` and `delay_hours`) writes `Review` rows marked `simulated=True` for predictions shown in live units.

- [ ] **Step 1: Tests.** `test_same_seed_same_run` (two engines with seed 7 advanced 10 days give identical prediction rows). `test_no_row_used_twice`. `test_outcome_arrives_at_720_hours` (no outcome at hour 719 after discharge, one at 720). `test_jump_outcomes_exact` (after `jump_to_day(45)`, every outcome's arrival hour is its discharge hour plus 720, and none arrives after the current hour). `test_silent_mode_predictions_hidden` (`shown` is false for all predictions in a silent unit). `test_pool_exhaustion_stops_feed` (a pool of 30 at 20 a day runs out on day 2 and logs `feed.exhausted`). `test_settings_version_recorded` (predictions made after a weight change carry the new version).
- [ ] **Step 2 to 4:** FAIL, implement, PASS. Commit `feat: simulation engine`.

### Task 9: Simulation controls

**Files:** Create `sim/runner.py`, `sim/routes.py`, `frontend/src/components/SimControls.tsx`, `frontend/src/pages/SimulationPage.tsx`. Test `test_sim_routes.py`.

**Interfaces:**
- Produces routes, all requiring `sim.control` (MLOps and System Administrator): `POST /api/sim/play`, `POST /api/sim/pause`, `POST /api/sim/speed {hours_per_second}` (allowed 1, 6, 24, 72), `POST /api/sim/jump {day}`, `POST /api/sim/reset {seed?}`. `GET /api/sim/summary` (requires `sim.control` or `monitoring.view_full`) returns per-site counts: discharges, scored, shown, outcomes arrived, rows left.
- Produces: `SimRunner` running an asyncio loop that calls `engine.advance(speed)` once a real second while playing. A single `threading.Lock` guards every engine call, including reset.
- Every control action is audited.

- [ ] **Step 1: Tests.** `test_sim_controls_audited`, `test_nurse_cannot_control_sim` (403, also added to `PROTECTED_ROUTES`), `test_reset_while_playing` (start playing at speed 72, call reset, and the state is hour 0 with no encounters and the clock paused), `test_reset_keeps_audit_and_users` (audit entries and users survive, `run_number` goes up by one).
- [ ] **Step 2 to 4:** FAIL, implement, PASS.
- [ ] **Step 5:** In the in-app browser, sign in as MLOps, play at 24 hours a second, then jump to day 45. Check that the summary shows outcomes arriving. Commit `feat: simulation controls`.

### Task 10: Foundation check

- [ ] Run `pytest -q` in `backend` and `npm test` and `npm run build` in `frontend`. Expected: all pass, with `test_parity_real` skipped until the real bundle arrives.
- [ ] Add dev-server launch entries for the backend and frontend dev servers, and write `README.md` run steps, including where to put the exported files.
