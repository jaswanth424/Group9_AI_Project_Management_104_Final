# Real App Feel Implementation Plan

**Goal:** Make every screen read like Cedar Valley's discharge tool in use: real dates, no simulation wording, a shift page for the nurse, the clock in an Admin console Data tab.

**Architecture:** The engine keeps its hour clock. A date helper on each side (Python `app/dates.py`, TypeScript `src/dates.ts`) turns hours into calendar text. Wording changes are local to each page. The Simulation page's parts move into a new `DataTab` component inside the Admin console.

**Tech Stack:** FastAPI, SQLAlchemy, pytest (backend/.venv), React 18, TanStack Query, Vite, Tailwind, vitest.

**Spec:** `docs/specs/2026-12-02-real-app-feel-design.md`

## Global Constraints

- Day 0 is Monday 5 October 2026. Hour h is `EPOCH + h hours`.
- Banned on screen: simulated, simulation, stand-in, demo, fictional (any case). Field names in JSON are not checked.
- The original targets (80% recall, 0.75 AUC) stay visible beside the revised ones on admin screens.
- Covering nurses: Grace Okafor, Elif Demir, Hannah Cho, role "Discharge nurse". Picked by `encounter_id % 3`.
- Engine reviews between 07:00 and 19:00, engine calls between 08:00 and 18:00.
- Owner style for all copy: plain, no em dashes, no semicolons, no invented facts. Lucide icons, no emojis.

## Review Focus

1. A review or call shifted into the next working window lands after the current clock: it must not be written early. Test: the engine writes no review whose `created_hour` is after the clock.
2. Hours at the year boundary (Day 87 = 31 Dec, Day 88 = 1 Jan 2027) must format with the right year. Test in both date helpers.
3. Older databases still hold old wording. The build ends with a `-Fresh` start, and the banned-word test runs on a fresh app.
4. The Audit log default view must still show the current run's rows after a saved point is loaded. Test: after `load_scenario`, `/api/audit` without `run` returns only current-run rows.
5. `/simulation` bookmarked by the admin must land on the Data tab, and a nurse visiting it must not see admin tools. Test in the route redirect (front end) and the existing permission test.

---

### Task 1: Dates, covering nurses and engine hours (backend)

**Files:**
- Create: `backend/app/dates.py`
- Modify: `backend/app/sim/names.py`, `backend/app/sim/engine.py` (`_auto_review`), `backend/app/clinical_routes.py` (`_who`), `backend/app/sim/scenarios.py`
- Test: `backend/tests/test_dates.py`, `backend/tests/test_engine.py`

**Interfaces:**
- Produces: `EPOCH: date`, `clock_label(hour: int) -> str` ("Fri 4 Dec 2026, 14:00"), `date_label(day: int) -> str` ("4 Dec"), `into_window(hour: int, start: int, end: int) -> int` (same hour if `start <= hour%24 < end`, else the next `start`), `covering_nurse(encounter_id: int) -> str` in `sim/names.py`.

- [ ] **Step 1: Write the failing tests**

```python
def test_clock_label():
    assert clock_label(0) == "Mon 5 Oct 2026, 00:00"
    assert clock_label(60 * 24 + 14) == "Fri 4 Dec 2026, 14:00"
    assert clock_label(88 * 24) == "Fri 1 Jan 2027, 00:00"

def test_date_label():
    assert date_label(60) == "4 Dec"

def test_into_window():
    assert into_window(24 + 9, 8, 18) == 24 + 9
    assert into_window(24 + 3, 8, 18) == 24 + 8
    assert into_window(24 + 20, 8, 18) == 48 + 8

def test_covering_nurse_is_stable():
    assert covering_nurse(3) == covering_nurse(3)
    assert {covering_nurse(i) for i in range(3)} == {"Grace Okafor", "Elif Demir", "Hannah Cho"}
```

In `test_engine.py`: `test_engine_works_day_shift_hours` runs a live unit for 10 days and asserts every engine review has `7 <= created_hour % 24 < 19`, every `follow_up_done_hour` has `8 <= h % 24 < 18`, and no review has `created_hour` after the clock.

- [ ] **Step 2: Run them and see them fail** — `.venv/Scripts/python -m pytest tests/test_dates.py tests/test_engine.py -q`
- [ ] **Step 3: Implement** `dates.py`, `covering_nurse`. In `_auto_review`, review time is `into_window(scored_hour + delay, 7, 19)`, skip the prediction this tick if that is after `h1`, call done time is `into_window(..., 8, 18)`. The "Other" note becomes "Reviewed by the covering nurse". `_who` returns `covering_nurse(enc_id)` for engine reviews. Scenarios: `NOTE = "Saved point"`, titles "Pilot start (5 Oct)", "First outcomes (19 Nov)", "Scores live on Medicine 4B (4 Dec)", "Drift at Maple Harbour General (13 Jan)", details without the word simulated. In the live saved point, after replay, assign the two oldest open engine calls to "Priya Raman".
- [ ] **Step 4: Run the whole backend suite** — `.venv/Scripts/python -m pytest -q`. Fix tests that pinned old scenario titles or "Simulated clinician".
- [ ] **Step 5: Commit** "Real dates, covering nurses and day-shift hours in the engine"

### Task 2: Wording in API responses (backend)

**Files:**
- Modify: `backend/app/meta_routes.py`, `backend/app/clinical_routes.py`, `backend/app/scoring/reasons.py`, `backend/app/governance.py`, `backend/app/admin_routes.py` (usage report), `backend/app/audit.py` and the settings history route
- Test: `backend/tests/test_wording.py`, `backend/tests/test_audit.py`

**Interfaces:**
- Produces: `/api/meta/status` without `banner` and `standin_warning` keys (keeps `is_standin`, `model_version`). Patient summary without `fictional_note`, with `advisory = "Ranks patients for review. Not a chance of readmission."`. `/api/audit` and settings history default to the current run (`run` query param still works, `run=all` returns every run). Usage per-day rows carry `date` (from `date_label`) and no `simulated` count in the text.

- [ ] **Step 1: Write the failing tests.** `test_wording.py`: walk `/api/meta/status`, a live patient summary, `/api/follow-ups`, `/api/audit`, settings history and `/api/reports/usage` as the right users. Collect every string value (not keys) recursively and assert none matches `re.compile(r"simulat|stand-in|standin|demo|fictional", re.I)`. `test_audit.py`: `test_audit_defaults_to_current_run` loads a saved point and asserts every returned row has the current `run_number`.
- [ ] **Step 2: Run and see them fail.**
- [ ] **Step 3: Implement.** Diagnosis labels in `VALUE_TEXT["diag_1_category"]` (same map for 2 and 3): Circulatory "Circulatory system", Diabetes "Diabetes", Digestive "Digestive system", Endocrine/Metabolic "Endocrine or metabolic", External "External cause", Genitourinary "Genitourinary system", Infectious "Infection", Injury "Injury or poisoning", Mental_Disorders "Mental health", Missing "Not recorded", Musculoskeletal "Musculoskeletal", Neoplasms "Cancer or tumour", Nervous_System "Nervous system", Other "Other", Respiratory "Respiratory system", Skin "Skin and soft tissue", Supplementary "Other health contact". `_phrase` uses the same labels. Gate note: "Results from the current model build. The validated model gives recall 0.489, AUC 0.66 and 29.1% flagged." Usage CSV "extra" drops "simulated". The CSV audit export keeps run and real time.
- [ ] **Step 4: Run the whole backend suite.**
- [ ] **Step 5: Commit** "Plain wording in API responses, current-run audit view"

### Task 3: Shared date formatting and chrome (front end)

**Files:**
- Create: `frontend/src/dates.ts`, `frontend/src/dates.test.ts`
- Modify: `frontend/src/components/ui.tsx` (`hourLabel`), `frontend/src/api.ts` (`simClock` → `clockLabel`, `Status` type), `frontend/src/components/PatientSummary.tsx` (relative labels), `frontend/src/components/Layout.tsx`, `frontend/index.html`, `frontend/src/App.tsx`, `frontend/src/nav.ts`, `frontend/src/nav.test.ts`, `frontend/src/pages/LoginPage.tsx`

**Interfaces:**
- Produces: `clockLabel(hour: number): string`, `whenLabel(hour: number, nowHour: number): string` ("Today, 14:00", "Yesterday, 09:00", else "Wed 2 Dec, 09:00"), `dayLabel(day: number): string` ("4 Dec"). `hourLabel` in ui.tsx becomes `clockLabel` without the year ("Fri 4 Dec, 14:00").

- [ ] **Step 1: Failing vitest** with the same cases as Task 1 (Day 0, Day 60 14:00, Day 88) plus `whenLabel(60*24+9, 60*24+14) === "Today, 09:00"`.
- [ ] **Step 2: Run** `npx vitest run` and see it fail.
- [ ] **Step 3: Implement.** Use `Date.UTC(2026, 9, 5)` plus hours, formatted with fixed English day and month names (no locale dependence). Layout: remove the banner row and the model badge, clock pill shows `clockLabel` with title "Hospital time". Tab title "Readmission Risk | Cedar Valley Hospital". Access-denied text "Your account does not have access to this page." `nav.ts`: remove the Simulation item, audit blurb "Every action with user, role and time." `App.tsx`: `/simulation` renders `<Navigate to="/admin?tab=data" replace />`. Login page per spec Section 5 ("Recent on this workstation", no project text, no warning chip).
- [ ] **Step 4: Run** `npx tsc --noEmit && npx vitest run`.
- [ ] **Step 5: Commit** "Calendar dates, plain chrome and sign-in page"

### Task 4: Nurse screens (front end)

**Files:**
- Modify: `frontend/src/pages/HomePage.tsx`, `frontend/src/pages/WorklistPage.tsx`, `frontend/src/components/PatientSummary.tsx`, `frontend/src/pages/FollowUpsPage.tsx`, `frontend/src/pages/TrainingPage.tsx` (wording check only)

- [ ] **Step 1: Home for the nurse** per spec Section 6: greeting with `clockLabel` date, unit and shift line, unit status tag ("Scores on", "Scores hidden", "Scores paused") with one line, three "To do now" link cards (reviews to do today from `counts["/worklist"]`, calls assigned to me and overdue calls from `/api/follow-ups`), My concerns. Remove ROLE_GUIDE text that mentions the simulation, "Your screens" and "Your shift, step by step" for the nurse. Admin steps: the Simulation step becomes "Data (Admin console)", "Load a saved point or advance the clock."
- [ ] **Step 2: Discharge overview and summary** per spec Section 7: one advisory line under the title, headings "Readmission risk", "Why this patient ranks here", "From the record", "Confirm before discharge", "Your review", one advisory line under the score, remove the "fictional" lines and "(simulated)", "Past 48 hours" becomes "Overdue", new empty-queue text.
- [ ] **Step 3: Follow-up plan** per spec Section 8.
- [ ] **Step 4: Run** `npx tsc --noEmit && npx vitest run && npm run build`.
- [ ] **Step 5: Commit** "Nurse screens read as a working tool"

### Task 5: Admin screens and the Data tab (front end)

**Files:**
- Create: `frontend/src/components/DataTab.tsx` (clock, speed, saved points, covering nurse, test tools, reset, moved from `SimulationPage.tsx` and `SimTools.tsx`)
- Delete: `frontend/src/pages/SimulationPage.tsx`
- Modify: `frontend/src/components/SimTools.tsx`, `frontend/src/pages/AdminPage.tsx` (tab "data", read `?tab=` from the URL), `MonitoringPage.tsx`, `ReportsPage.tsx`, `IncidentsPage.tsx`, `AuditPage.tsx`, `SettingsHistoryPage.tsx` (label map for changed keys: `simulation.auto_reviewer` "Covering nurse reviews", `simulation` "Data"), `AboutPage.tsx`, `components/Gate.tsx`, `HomePage.tsx` admin steps

- [ ] **Step 1: Build `DataTab`** with the four headings from spec Section 9 and the reset text. Show only with `sim.control`. Speeds labelled "1 hour per second", "6 hours per second", "1 day per second", "3 days per second".
- [ ] **Step 2: Admin page** gets the Data tab last, opened by `?tab=data`.
- [ ] **Step 3: Wording** on Monitoring ("Outcome date" axis, no simulated counts, load-test hint "Run it from Admin console, Data"), Reports (totals only, stand-in note replaced by the Gate line from Task 2), Incidents (drop the 24-hour and clock sentences), Audit and Settings history (one Time column, "Showing activity since 5 Oct 2026."), About (drop "About this simulation" and the course credit, keep targets).
- [ ] **Step 4: Front-end banned-word check:** `grep -rniE "simulat|stand-in|demo|fictional" frontend/src --include=*.tsx` shows only identifiers (type names, imports, API paths), no visible text.
- [ ] **Step 5: Run** `npx tsc --noEmit && npx vitest run && npm run build`, then the backend suite.
- [ ] **Step 6: Commit** "Admin screens and the Data tab"

### Task 6: Screen guide, team docs, fresh start and browser check

**Files:**
- Create: `docs/Screen_Guide.md`
- Modify: `docs/Build_Notes.md` (new section "Real app look (2 Dec 2026)"), `docs/Demo_Script.md` (Simulation page steps point to Admin console, Data, dates instead of days), `README.md` (areas table)

- [ ] **Step 1: Write the screen guide** per spec Section 10.
- [ ] **Step 2: Update the team docs.**
- [ ] **Step 3: Restart the app with `-Fresh`**, load "Scores live on Medicine 4B (4 Dec)".
- [ ] **Step 4: Walk every screen** as Priya and as Daniel. For each page, `get_page_text` and search for the banned words. Screenshot Home, Discharge overview with a patient open, Follow-up plan, and the Admin Data tab.
- [ ] **Step 5: Commit** "Screen guide and team docs for the real app look"
