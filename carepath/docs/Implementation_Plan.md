# Implementation Plan: Early Hospital Readmission Risk Dashboard (Simulation App)

Version 1.1, 28 November 2026. MAI 104, Group 9.

**Changed in 1.1:** the project targets are revised openly through a formal change record (Section 4.1). This replaces the "recorded exception" path from version 1.0.

This plan turns `Readmission_App_Agent_Brief.md` into a build. The brief stays the source for project facts (model, targets, roles, modules A to O). This plan adds the decisions made on 27 November, the design for the admin side, and the order of work. Anything that is not in the brief or the labs is marked **[Proposed]** so you can confirm or change it.

---

## 1. What we are building and why

A web app that simulates the readmission risk dashboard running inside a hospital. It is for the MAI 104 final group project. It should let someone watching the demo see the whole project working: patients being discharged, the model scoring them, clinicians reviewing flags, outcomes arriving 30 days later, monitoring picking up problems, and governance controlling when the model is allowed to go live.

**Success looks like this:**
- A viewer can follow one patient from discharge to outcome, and follow the whole system from silent pilot to global rollout.
- The app uses the team's LightGBM model exactly as built. It shows the real results (recall 0.489, AUC 0.66) and never implies the original targets were met.
- Each role sees only what it should. An admin can change system settings, including the decision threshold, and can pull performance and usage reports.
- It looks clean and professional.

**Not goals:**
- No retraining, re-tuning or swapping of the model.
- No real EHR integration and no real patient data.
- No clinical use. Every screen carries the "Simulation only. Not for clinical use." banner.

**What would make it a failure even if it runs:**
- The app makes the model look better than it is.
- A screen suggests the score decides care.
- Roles are only cosmetic, so a nurse can reach admin data by typing a web address.

---

## 2. Decisions already made

| Decision | Choice | Who decided |
|---|---|---|
| Model files | Export the trained model, held-out test rows and training baseline from Colab (brief Section 5.5) | Owner |
| How it is shown | Runs on the laptop first. Packaged so it can go online later without rework | Owner |
| Admin threshold control | Admin changes the live decision weight directly. A reason is required. The change is logged and can be rolled back | Owner |
| Project targets | Revised openly to fit what the model can do, with a written justification. The original targets stay visible beside the revised ones (Section 4.1) | Owner |
| Stack | FastAPI backend, SQLite database, React front end | My call |
| Admin role | A new System Administrator role on top of the eight roles in the brief | My call |
| Where the code lives | A local folder, not inside OneDrive, because syncing thousands of dependency files causes problems | My call |

**One thing to know about the threshold choice.** Lab 10 says a change to the live weight needs Model Risk Committee approval. A direct admin change departs from that. To keep the app honest about it, the change form will have an optional "approval reference" field, the change will show in the audit log as an admin change, and the clinical lead will see a notice. You can say in the demo that the committee step is simplified.

---

## 3. Approaches considered

**A. Full app with a live model (chosen).** A Python backend loads the real model and scores each simulated discharge as it happens. A database stores everything. A React front end talks to the backend. Roles are checked on the server.
- Good: scoring is real, latency is really measured, RBAC and the audit log are real, and admin changes apply to everyone.
- Cost: more parts to build, and hosting later needs a service that can run Python.

**B. Scores worked out in advance, front end only.** Score all 20,075 test rows once, save the results to a file, and build a React app that runs fully in the browser.
- Good: simplest to host. It could sit on GitHub Pages for free.
- Why not: roles would be pretend, since everything lives in the browser. There would be no real audit log and no shared admin settings. It weakens exactly the parts you asked for.

**C. Streamlit.** One Python app with built-in widgets.
- Good: fastest to a first version.
- Why not: weak support for roles and login, limited control over layout, and awkward for a running simulation clock with many screens.

Approach A fits what you asked for. The "link later" goal is handled by packaging A as one container (Section 12).

---

## 4. How the model shortfall shapes the system

You asked to use the model as is and adjust around it. These are the adjustments. Each one follows from a number in brief Sections 5 and 6.

| Fact about the model | What the app does about it |
|---|---|
| Recall 0.489 and AUC 0.66 are below the original 80% and 0.75 targets | The validation gate first shows **FAIL** against the original targets, with the real values |
| Under the original rules this is a no-go at CP4/CP5 | The simulation starts with the pilot unit in **silent mode**. Going live is blocked by the pre-go-live checklist |
| This is the best setup the team found | The targets are revised through a formal change record (Section 4.1). After approval the gate reads "PASS against revised targets. Original targets not met." Both sets of numbers stay on screen |
| The model misses about half of early readmissions | The worklist carries a short plain-language note on what a flag means and what no flag means. A Low band never reads as "safe". Unflagged patients are shown as getting normal discharge care |
| About 1 in 5 flagged patients is readmitted within 30 days | The patient screen shows the band, the relative score and the reasons. It never shows a percentage chance |
| Probabilities are not calibrated | Scores are labelled "relative score" with a tooltip. Monitoring measures calibration and reports the slope against the 0.8 to 1.2 rule |
| 29% of discharges are flagged | **[Proposed]** Each unit has a daily follow-up capacity setting. The worklist sorts by relative score so staff work from the top. A notice appears when flags exceed capacity |
| Against the original targets every measure would show permanent red | Each model measure shows three things: the **original target**, the **current approved target**, and the change from the **validated baseline** (the Section 5.4 test results). The traffic light follows the approved target. The baseline change is what detects drift, and matches the Lab 10 rule of an AUROC drop of 0.03 or more |
| Reaching 80% recall needs weight 1.95, which flags 63% of patients | The threshold screen shows this trade-off before any change is applied |
| The model confuses `<30` with `>30` | Monitoring includes a three-class confusion table, and shows how many missed early readmissions were predicted `>30` |
| SHAP shows association, not cause | Reasons are worded as "factors behind this score", with the standing note that clinical judgement decides |

### 4.1 Target revision (Change Record CR-001)

The owner's decision is to revise the targets openly so they fit what the model can do, and to give the reasons. The app carries this as a formal change record. The original targets are never deleted or hidden.

**What changes about the tool's job.** The original targets describe a tool that catches most early readmissions. This model cannot do that at a workable alert volume. The revised targets describe a more modest tool: one that helps staff point limited follow-up time at a group of patients with a higher than average risk. Unflagged patients still get normal discharge care.

**Revised targets [Proposed values, owner to confirm].**

| Measure | Original target | Revised target | Model result | Status against revised |
|---|---|---|---|---|
| `<30` ROC-AUC | At least 0.75 | At least 0.65 | 0.66 | Met |
| `<30` recall | At least 80% | At least 45% | 48.9% | Met |
| Alert volume | Limit to be agreed with clinicians | At most 30% of discharges flagged | 29.1% | Met |
| Lift over chance (new) | None | Flagged patients are readmitted early at 1.5 times the overall rate or more | 1.68 times | Met |
| Stability (new) | None | Test Macro F1 within 0.02 of cross-validation | 0.432 against 0.433 | Met |
| Calibration slope | 0.8 to 1.2 as a go-live condition | Still measured and reported. No longer a go-live condition while the score is shown only as a relative score | Not yet measured | Reported |
| Fairness gaps | Under 5 points target, above 10 blocks go-live | **Unchanged** | Measured in the app | Unchanged |

How the lift figure is worked out: 2,305 of the 20,075 test patients were readmitted within 30 days, which is 11.5%. Of the 5,843 patients the model flagged, 1,127 were, which is 19.3%. 19.3 divided by 11.5 is 1.68. Put another way, flagging 29% of patients at random would catch 29% of early readmissions. The model catches 49%.

Recall and alert volume are read together. Of the weights in the notebook's trade-off table, only 1.15 meets both. Weight 1.00 gives recall 0.374, which is below 45%. Weight 1.30 flags 35.8%, which is above 30%. So the revised targets define a narrow approved operating range around the weight the team chose.

**Justification recorded in CR-001.**
1. **It is the best setup the team found.** The notebook compares three algorithms (logistic regression, LightGBM, CatBoost), each with three ways of handling class imbalance, across three feature tiers. The chosen LightGBM model was then tuned with Optuna.
2. **The result is stable.** Cross-validation and held-out test results agree (Macro F1 0.433 against 0.432), so the numbers are not a lucky split.
3. **The original bar was high for this kind of problem.** A systematic review of 26 readmission risk models (Kansagara and others, JAMA, 2011) found that most performed poorly. The large US multi-hospital models it covered reported c-statistics of about 0.55 to 0.65. An AUC of 0.66 is in line with that. See Section 15.
4. **The model still adds something.** It does 1.68 times better than chance at picking out early readmissions.
5. **The data has limits no tuning can fix.** It is US data from 1999 to 2008 with no social factors and no record of readmissions to other hospitals (brief Section 13).

**Safeguards that come with the revision.**
- Fairness rules are not loosened.
- The score stays advisory, and the worklist states plainly that the model misses about half of early readmissions.
- The revised targets are **provisional**. They are reviewed at CP6 (Week 25) against real pilot outcomes. The change record carries that review date.
- The Lab 10 drift rule still applies on top: an AUROC drop of 0.03 or more from baseline triggers action.

**Who approves [Proposed].** The data scientist raises the change record with the evidence. The clinical lead reviews it for the Model Risk Committee. The PM or sponsor approves it for the steering committee. The System Administrator cannot approve it, and nobody can approve a record they raised.

**How the app shows it.**
- A **Target change records** screen lists each record: original value, revised value, reasons, evidence, who raised, reviewed and approved it, and the review date.
- The validation gate always shows both columns. Before approval: "FAIL against original targets." After approval: "PASS against revised targets (CR-001). Original targets not met."
- The model registry, the About page and every performance report carry the same wording. No screen says simply "targets met".
- The demo can start before the change record is approved, so the audience sees the gate fail, the record being raised and approved, and the gate being judged again.

**Link to the admin threshold control.** The threshold screen shows whether a proposed weight keeps the model inside the approved targets. The admin can still apply a weight outside them, since the owner chose direct change. If that happens, the affected measures turn red and the unit shows "Operating outside approved targets" until the weight is brought back or a new change record is approved.

**A note on small numbers [my call].** The targets above are judged on the full 20,075 test patients. A rolling 30-day window in the simulation holds far fewer patients, so recall can swing by several points from chance alone. Live monitoring therefore shows each value with its uncertainty range, and a measure turns red only when the whole range sits outside the target.

**One thing to carry into the final report.** Labs 5, 7, 9 and 10 state the 80% and 0.75 targets. The report should include this change record, so the revision reads as a managed decision and not as a quiet edit.

---

## 5. Architecture

```
Browser (React)
   |  login, then every request carries the user's session
   v
FastAPI backend
   |- Auth and RBAC        checks the role on every request
   |- Scoring service      encoder -> 110 columns -> LightGBM -> weights -> band -> SHAP
   |- Simulation engine    clock, daily discharges, outcome arrival, auto-reviewer, fault injection
   |- Metrics service      recall, precision, AUC, calibration, fairness, PSI, usage
   |- Settings service     versioned settings, including the decision weight
   |- Audit service        append-only log of every action
   v
SQLite database            plus the model file and the two CSV files on disk
```

### 5.1 Backend
- **Python 3.13** in its own virtual environment. This PC only has Python 3.14, so 3.13 must be installed first. The saved model has to be loaded with the same library versions that made it: LightGBM 4.6.0 and scikit-learn 1.6.1, plus the numpy and pandas versions Colab used.
- **FastAPI** for the API. **SQLAlchemy** with **SQLite** for storage. **shap** for explanations.
- The model loads once at startup. If the file is missing or the versions do not match, the app refuses to start and says why.

### 5.2 Front end
- **React with TypeScript**, built with Vite.
- **[Proposed]** Tailwind with shadcn/ui components and lucide icons for a clean, consistent look. Recharts for charts. No emojis.
- One layout: a left navigation that only lists what the signed-in role can open, the simulation banner on top, and a status strip showing the simulated date, the unit's mode and the model version.

### 5.3 Login and roles
- A real login screen with seeded demo accounts, one or more per role. Passwords are stored hashed. The server issues a session after login.
- **Every API route checks the role on the server.** The front end hides what a role cannot use, but hiding is not the protection.
- For local demos there is a "quick sign-in" panel that lets you switch between demo users in one click. A setting turns this off when the app is hosted.
- Permissions are stored as data in one place (role to permission list). The brief's Section 9 table is the starting point.
- **Access is also limited by site [my call].** This follows the Lab 10 "data stays local" rule.
  - Nurses, physicians, case managers, the clinical lead and the privacy officer belong to one site. They see patient-level data for that site only.
  - The data scientist, MLOps engineer and PM or sponsor see summary numbers for every site and no patient-level data, as in the brief.
  - The System Administrator can open any site. Every patient screen the admin opens is logged.

### 5.4 Scoring
One function, used everywhere:
1. Take a record in the cleaned 32-field form.
2. Encode it with the saved encoder and put the 110 columns in training order.
3. Get the three class probabilities.
4. Multiply by the current decision weights and take the highest. That gives the band (High, Moderate, Low).
5. Run SHAP for the `<30` class. Keep the top 10 values and turn the top 3 into plain-language reasons using a label dictionary.
6. Save the prediction with the model version, the settings version, the time taken and whether it was shown.

During setup, the app also scores all 20,075 held-out rows once. That reference run does two jobs. It proves the app matches the notebook (acceptance test 1). It also builds the trade-off curve used by the threshold screen and the what-if explorer.

### 5.5 Simulation engine
- A simulated clock that runs on the server, counted in **hours**. Hours are needed because several rules are in hours: pause within 1 hour, feed failure over 4 hours.
- Controls: play, pause, speed, jump to day N, reset, and a seed so a demo can be repeated exactly.
- Each simulated day, each unit draws its discharges from its own share of the held-out test set, without reusing any row. Discharges are spread across the day.
- Thirty simulated days after each discharge, the true label arrives as the outcome.
- **[Proposed]** An optional auto-reviewer plays the clinicians, so monitoring has data. Its agreement rate and review delay are visible admin settings. Reviews it creates are marked as simulated.
- **[Proposed]** Fault injection for demos: a feed outage for N hours, a rise in missing values, a population shift at one site, or a slow scoring service.
- **[Proposed]** The clock also shows where the day falls in the project's 30-week plan (silent run Weeks 17 to 20, outcome window Weeks 21 to 25, live pilot Weeks 26 to 30).
- **[Proposed]** Saved demo starting points, so a presentation does not have to wait: "Day 0, silent pilot starts", "Day 45, outcomes arriving", "Change record approved, live pilot begins", "Drift incident at a rollout site".

**Test set budget [Proposed].** There are 20,075 rows and no row is reused. Suggested split: 8,000 for the Ontario pilot site and about 4,000 for each of three rollout sites. At 20 discharges a day, the pilot site lasts 400 simulated days. When a site runs out, its feed stops and the app says so.

**How rows are shared out [my call].** By default every site gets a random share, so no drift alert fires unless drift is injected. That keeps acceptance test 7 clean. The brief's idea of sites with a different mix (older patients, more transfers) is kept as an optional site profile the admin can pick at reset. A site with a skewed profile is expected to show drift against training, and the app labels it as a local population difference.

**What reset does [my call].** Reset and loading a saved starting point clear the simulation data: encounters, predictions, reviews, outcomes, concerns, incidents and monitoring snapshots. Users, settings history and the audit log are kept. Each run gets a run number, the reset itself is logged, and audit entries carry the run number they belong to.

### 5.6 Settings
- All Section 7 thresholds live in one defaults file.
- At first start they are copied into the database, where the admin can change them.
- Every change creates a new numbered settings version, needs a reason, and goes in the audit log. "Reset to project defaults" is always available.
- Every prediction and every monitoring snapshot records which settings version was active.

---

## 6. Roles

Nine roles: the eight in brief Section 9, plus **System Administrator**.

The brief's permission table stays as written, with two clarifications:
- **Worklist in silent mode.** The brief's table says "live mode only", but module A describes a silent-mode worklist. This plan follows module A. Clinicians can open the worklist in silent mode and see the patients, with the band, score and reasons hidden.
- **Incidents.** The privacy officer can see the incident log, since brief Section 2.2 lists incidents among their needs.

These rows are added for the new admin functions:

| Screen or action | Clinical lead | Data scientist | MLOps | Privacy | PM / sponsor | System Admin |
|---|---|---|---|---|---|---|
| Change live decision weight | No | No | No | No | No | Yes |
| Edit targets and alert rules | No | No | No | No | No | Yes |
| Simulation controls and fault injection | No | No | Yes | No | No | Yes |
| Manage users and assign roles | No | No | No | No | No | Yes |
| Performance reports and exports | Yes | Yes | Yes | No | Summary | Yes |
| Usage reports and exports | Yes | No | Yes | Yes | Summary | Yes |
| Settings change history | View | View | View | View | No | Yes |
| Clinical screens | As in brief | No | No | No | No | Read only |

Notes, all **[Proposed]**:
- The admin can view clinical screens but cannot record a clinical decision. Admin views of patient screens go in the audit log like anyone else's.
- The permission table itself is view-only in this version. The admin assigns roles to users but does not redefine what a role can do. This avoids an admin locking everyone out during a demo.
- Nurses, physicians and case managers have no access to the admin side at all.

**Who signs the pre-go-live checklist [Proposed].** The brief names committees and officers that are not among the app's roles. This is how they map:

| Signer in the brief | App role that signs |
|---|---|
| Site lead (readiness report, support) | Clinical lead |
| Chief Privacy Officer | Privacy officer |
| Site IT and security | MLOps engineer |
| Model Risk Committee (validation report) | Clinical lead signs for the committee. The data scientist submits the validation report as evidence and cannot sign it |
| Clinical data science lead (silent coverage) | Data scientist |
| Site clinical lead (training) | Clinical lead |
| Global Steering Committee (final approval) | PM / sponsor |

The System Administrator configures the system but signs nothing on the checklist. The validation check can only be signed once the gate passes against the approved targets, which means after change record CR-001 is approved (Section 4.1). This keeps the person who built the model, and the person who runs the system, from approving their own work.

---

## 7. Screens

Letters in brackets refer to the modules in brief Section 8.

### 7.1 Clinical side
| Screen | What it shows | Roles |
|---|---|---|
| Worklist (A) | Today's discharges for the unit, with band, relative score and top reason. Filters and sorting. Capacity notice. Silent and paused states hide scores | Nurse, physician, case manager, clinical lead |
| Patient detail (B) | The 32 inputs in five groups, band, relative score, top 3 reasons, SHAP bar chart, model version and time | Same |
| Review (C) | Arrange follow-up, no extra follow-up, or disagree. Disagree cannot be saved without a reason | Same |
| Report a concern (D) | A button on every screen. Category, description, optional patient link | Everyone |
| Training (O) | Short quiz and confidence survey. Feeds the checklist | Clinical roles |

### 7.2 Oversight side
| Screen | What it shows | Roles |
|---|---|---|
| Monitoring (G) | Model, calibration, data quality, drift, system health, clinical use and coverage. Each with target, value, baseline change and traffic light. Rolling 30-day and cumulative | Per brief |
| Fairness (H) | `<30` recall and calibration by age band, sex and race. Gap to overall. "Too small to judge" for small groups | Per brief |
| Incidents (J) | Log with severity, owner, response clock and status. Pause control | Clinical lead, MLOps, admin. View for privacy officer |
| Audit log (K) | Read-only, searchable, exportable | Clinical lead, MLOps, privacy, admin |
| Model registry (L) | Active version, training summary, test metrics, weights, validation gate result against original and revised targets | Data scientist, MLOps, admin. View for clinical lead and PM |
| Target change records (new) | Each change record with original and revised values, reasons, evidence, approvers and review date (Section 4.1) | Data scientist raises. Clinical lead reviews. PM or sponsor approves. View for MLOps, privacy and admin |
| What-if explorer (I) | Weight slider from 1.00 to 2.00 with recall, precision and share flagged. Labelled as exploration only | Data scientist, MLOps, admin. View for clinical lead and PM |
| Rollout (M) | Sites, phases, readiness scorecard, pre-go-live checklist, summary metrics only | Per brief |
| Project analytics (N) | Checkpoints CP1 to CP6 and the seven analytics areas, from a seeded file | PM, sponsor, admin |
| About this model | The limitations from brief Section 13, in full | Everyone |

### 7.3 Admin console (new)
| Section | What the admin can do |
|---|---|
| **Decision threshold** | See the current `<30` weight. Move it between 1.00 and 2.00. Before applying, see the projected recall, precision and share flagged, from the held-out test set and from pilot outcomes that have arrived. See whether the new weight stays inside the approved targets. Give a required reason and an optional approval reference. Apply. See the history of changes. Roll back to any earlier version |
| **Targets and alert rules** | Edit the operating rules from Section 7: fairness gaps, PSI limit, missing-data limit, drift trigger, response times, minimum group size. The **project targets** (original and revised) are shown here but cannot be edited from this screen. They change only through an approved change record, so no admin setting can turn a FAIL into a PASS |
| **Units and sites** | Set mode (silent, live, paused) and daily follow-up capacity. Mode changes still obey the checklist |
| **Simulation** | Daily discharge volume per unit, seed, speed, auto-reviewer settings, fault injection, saved starting points, reset |
| **Clinical options** | Edit the follow-up types and the disagree reasons |
| **Users and roles** | Add, disable and reset demo users. Assign role and site |
| **Performance reports** | Pick a site and period. See recall, precision, AUC, Macro F1, confusion table, calibration, fairness gaps and drift, each against target and baseline. Export to CSV, or open a print-ready page that saves as PDF |
| **Usage reports** | Sign-ins and active users by role. Score views. Reviews per day. Time from score to review. Override rate and the breakdown of disagree reasons. Follow-up completion. Concerns by category and whether response times were met. Settings changes. Export to CSV |
| **Settings history** | Every settings version, who changed what, when and why |

**How a threshold change takes effect [my call].** The new weight applies to discharges scored after the change. Patients already scored keep their band, so the record of what clinicians saw stays true. Monitoring charts mark the moment of the change, so a jump in alert volume can be traced to it.

---

## 8. Data model

The entities in brief Section 10 are used as written. These are added:

| Entity | Purpose |
|---|---|
| `SettingsVersion` | Numbered snapshot of all settings, with user, reason, approval reference and time |
| `RolePermission` | Which role can do what |
| `Session` | Sign-ins, for usage reports |
| `SimState` | Current simulated time, speed, seed and running state |
| `SitePool` | Which held-out rows belong to which site, and which have been used |
| `FollowUp` | Follow-up arranged from a review, with type and completion status |
| `FaultInjection` | What was injected, where, when and for how long |
| `TrainingResult` | Quiz score and confidence rating per user |
| `ReferenceRun` | The full held-out scoring run used for the parity test and trade-off curve |
| `TargetChangeRecord` | A target revision: measure, original value, revised value, reasons, evidence, raised by, reviewed by, approved by, status and review date |

`Prediction` also gains a `settings_version` field. `AuditLog` is append-only. The app has no route that edits or deletes it, and a simulation reset does not clear it (Section 5.5).

---

## 9. Build phases

Each phase ends with something you can see working. The acceptance tests are the ten in brief Section 14.

### Phase 0. Prerequisites
**Owner:**
- Run the export snippet from brief Section 5.5 at the end of the Colab notebook. If the Colab session has expired, the notebook has to be run again from the top first.
- Add the version record below to the snippet, so the local environment can match Colab exactly.
- Put the three files in `readmission-sim\backend\artifacts\`.

```python
import sys, numpy, pandas, sklearn, lightgbm, shap
print({
    "python": sys.version,
    "numpy": numpy.__version__,
    "pandas": pandas.__version__,
    "scikit-learn": sklearn.__version__,
    "lightgbm": lightgbm.__version__,
    "shap": shap.__version__,
})
```

**Me:**
- Install Python 3.13 beside 3.14 (with your go-ahead, since it changes the PC).
- Create the project folder, a git repository and the pinned environment.

**Done when:** the model file loads on this PC without a version warning.

### Phase 1. Scoring core
- Scoring function, label dictionary for plain-language reasons, reference run over all 20,075 rows.
- Defaults file with every Section 7 threshold.
- Database tables and seeded data: sites, units, users, fake names and MRNs from a fixed seed.

**Done when:** acceptance test 1 passes. Recall 0.489, precision 0.193 and 29.1% flagged, within the stated margins. **Nothing that depends on scores is built until this passes.** Phase 2 does not touch the model, so it can start while the Colab export is still on its way.

### Phase 2. Login, roles and the app shell
- Login, sessions, server-side role checks, audit service.
- React shell with navigation by role, the simulation banner and the status strip.

**Done when:** a test tries every route as every role and gets exactly the access in the permission table.

### Phase 3. Simulation engine
- Clock, daily draws, live scoring with latency, outcome arrival at day 30, jump to day, reset, seed.
- Auto-reviewer.

**Done when:** acceptance test 3 passes, and two runs with the same seed give identical results.

### Phase 4. Clinical screens
- Worklist, patient detail, review, report a concern.
- Silent, live and paused modes, switched through one go-live check. In this phase the check only asks whether the validation gate passes against the approved targets. Until Phase 6 builds the change record screens, the approved targets are loaded from a seeded record. Phase 8 extends the same check to the full checklist.

**Done when:** acceptance test 2 passes, and a disagreement cannot be saved without a reason. The second half of test 4, the override rate on monitoring, is confirmed at the end of Phase 5.

### Phase 5. Monitoring and fairness
- Metrics service and daily snapshots. Monitoring dashboard with targets, baseline change and traffic lights.
- Calibration plot and slope. PSI against the training baseline. Data quality. System health. Coverage.
- Fairness view.

**Done when:** every metric the app computes matches a direct scikit-learn calculation on the same rows, and acceptance test 4 passes in full.

### Phase 6. Admin console
- Decision threshold with preview, apply, history and rollback.
- Targets and rules, units and sites, simulation settings, clinical options, users and roles.
- Performance and usage reports with exports.
- What-if explorer, model registry and validation gate.
- Target change records: raise, review, approve, and re-judge the gate.

**Done when:** acceptance test 6 passes in its revised form. The brief's test 6 says the gate shows FAIL against Section 7. That still holds before the change record is approved. After approval the gate must show PASS against the revised targets and still show the original targets as not met, with the real values. This plan replaces the brief on that point. Also: a weight change alters the bands of new discharges only, appears in the audit log, and rollback restores 1.15.

### Phase 7. Incidents and pause
- Incident log, severity rules, response clocks, pause control with required reason.
- Concern triage flow for the clinical lead.

**Done when:** acceptance test 5 passes.

### Phase 8. Global rollout
- Sites with their own feeds, phases and modes. Readiness scorecard. Pre-go-live checklist with sign-off by role.
- Fault and drift injection. Global summary view with no patient-level data.

**Done when:** acceptance tests 7 and 8 pass.

### Phase 9. Supporting pages
- About this model, project analytics, training quiz.

### Phase 10. Demo readiness and packaging
- Saved demo starting points and a short demo script.
- Visual pass across all screens for consistency.
- One start script for the laptop.
- Container file and hosting notes for later.

**Done when:** acceptance tests 9 and 10 pass, and all ten pass together on a fresh install.

**Order and dependencies.** Phases 0, 1 and 3 are strictly in order. Phase 2 can run alongside 0 and 1. After Phase 3, Phases 4 and 5 can overlap, with 4 finishing first. Phase 6 needs 5. Phases 7 and 8 need 4 and 5. Phase 9 can be done at any point after 2.

**If time runs short,** the order to cut is: Phase 9 quiz and project analytics first, then the load test, then fault types beyond drift and feed outage, then one of the three rollout sites. The clinical flow, monitoring, admin console and validation gate are never cut.

---

## 10. Testing

| Kind | What it covers |
|---|---|
| Scoring parity | The reference run reproduces brief Section 5.4 |
| Role access | Every route against every role |
| Simulation | Same seed gives same result. Outcomes arrive at exactly day 30. No test row is used twice |
| Metrics | Each metric checked against scikit-learn. PSI and calibration slope checked against hand-worked examples |
| Rules | Disagree needs a reason. Checklist blocks go-live. Critical concern prompts a pause. Gate shows FAIL against original targets, and PASS against revised targets only after the change record is approved. Nobody can approve a record they raised |
| Screens | Automated browser tests in a hidden browser for the main journeys per role. They never take over your mouse or keyboard |
| Acceptance | One test per item in brief Section 14, run together before the demo |

---

## 11. Risks

| Risk | What we do |
|---|---|
| The exported model will not load, or gives different numbers, because library versions differ from Colab | Record Colab's versions at export. Pin them. The parity test catches any difference before anything else is built |
| The Colab session is gone and re-running takes long | The notebook must be re-run from the top. If Optuna tuning runs again, check that the final settings still match brief Section 5.1 before exporting |
| The export cannot be done at all | Fallback in brief Section 5.5. It needs the EDA notebook from the team's Drive, and the result is labelled as rebuilt |
| Too few outcomes early in the simulation make metrics jump around | Metrics show "not enough outcomes yet" below a minimum count. Saved starting points skip to days with enough data |
| Small fairness groups give misleading gaps | "Too small to judge" below the minimum group size |
| The test set runs out in a long demo | Site pools are budgeted in Section 5.5. The app warns before a pool is empty |
| Revised targets look like moving the goalposts to fit the model | The revision is a formal change record with reasons that do not depend on the result alone: an outside benchmark, the comparison of model options, and a better-than-chance test. The original targets stay on every screen. Fairness rules are untouched. The revision is provisional until CP6 |
| The revised targets sit close to the model's results, so chance alone could trip them in live monitoring | Targets are judged on the full test set. Live monitoring uses uncertainty ranges (Section 4.1) |
| Response time under 50 users cannot be shown by one person clicking | **[Proposed]** A small load test that sends 50 scoring requests at once and reports the result on the system health screen |
| Scope is large for a course project | The cut order in Section 9 |

---

## 12. Putting it online later

Nothing in the build blocks this. When you want a shared link:
- The backend serves the built front end, so the whole app is one program in one container.
- Settings come from the environment: demo quick sign-in off, a secret key for sessions, the database location.
- It needs a host that runs Python with enough memory for the model. The database resets when the host restarts unless a storage volume is attached. For a demo that is acceptable.
- Docker is not installed on this PC. It is only needed at this step.
- Demo passwords get changed before the link is shared.

---

## 13. Open questions

Question 1 needs your answer, because only you know it. The rest each have a proposed answer that will be used unless you say otherwise.

1. **When is this due, and how will it be presented?** A date, whether it is a live demo or a recording, roughly how long, and who drives it. This decides whether the full build is planned or the cut order in Section 9 is applied from the start.
2. **Are the revised target values right?** Proposed in Section 4.1: AUC at least 0.65, recall at least 45%, at most 30% of discharges flagged, lift of 1.5 or more. These are my suggestions and you may want different margins. The two I most want you to check are the 30% alert limit, which the labs say should be agreed with clinicians, and the move of calibration slope from a go-live condition to a reported measure.
3. **Daily discharge volume.** Proposed: 20 per unit per day, adjustable by the admin.
4. **Follow-up options.** Proposed: keep the list in brief module C, editable by the admin.
5. **Site names.** Proposed: Cedar Valley for the Ontario pilot. For the rollout sites, fictional names such as Maple Harbour General (Ontario), Prairie Ridge Health Centre (Manitoba) and Kilbrennan University Hospital (Ireland). Tell me if you want others.
6. **Demo user names.** Proposed: fictional names for all demo accounts. The four team members are credited on the About page only.
7. **Raw data input.** The app accepts only the cleaned 32-field form, so the EDA notebook is not needed. Say so if you want it to take raw dataset rows as well.

---

## 14. What happens after you approve this

1. You run the Colab export (Phase 0).
2. I write the detailed task list for Phases 1 to 3 and start building.
3. You see the parity test result before anything else is built on top of it.

---

## 15. Sources

- Kansagara D, Englander H, Salanitro A, and others. Risk prediction models for hospital readmission: a systematic review. JAMA. 2011. https://pmc.ncbi.nlm.nih.gov/articles/3603349/
  The figures quoted in Section 4.1 (26 models, c-statistics of about 0.55 to 0.65 for large US multi-hospital models) come from summaries of this paper. Read the paper itself and confirm them before citing it in the final report.
- Strack B, DeShazo JP, Gennings C, and others. Impact of HbA1c measurement on hospital readmission rates: analysis of 70,000 clinical database patient records. BioMed Research International. 2014. https://pmc.ncbi.nlm.nih.gov/articles/PMC3996476
  This is the paper behind the dataset.
- All model figures come from the team's notebook, as summarised in brief Sections 5 and 6.
