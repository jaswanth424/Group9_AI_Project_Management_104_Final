# Demo Script: Readmission Risk Dashboard (Simulation)

This script shows how the system works in a hospital, from a silent start to a live pilot with an incident. It takes about 10 minutes. There are two kinds of staff on the platform: the discharge nurse and the system administrator. Switch accounts from the menu under your name at the bottom of the side menu. Pick "Sign out and switch account", then pick the account on the sign-in page.

Every screen carries the red banner "Simulation only. Not for clinical use." Until the team's model files are loaded, a second strip says the app is running on a development stand-in. [Load_Your_Model.md](Load_Your_Model.md) explains how to load them.

## Before you start

- On the laptop: run `.\start.ps1 -Fresh` from the `readmission-sim` folder. The app opens at http://localhost:8000.
- On a hosted link: open the link, sign in as Daniel Brooks (system administrator), go to Simulation and load "Day 0: silent pilot starts". This gives everyone the same starting point.

## 1. The problem and the model (1 minute)

Account: Daniel Brooks (system administrator). Screen: About this model.

Say: the hospital wants to find adults with diabetes who are likely to be readmitted within 30 days, so nurses can plan follow-up before discharge. The model is LightGBM with three classes, and the `<30` class gets a weight of 1.15. On the held-out test set it catches 48.9% of early readmissions at 19.3% precision and flags 29.1% of patients. That is below the original targets of 80% recall and 0.75 AUC. The team revised the targets openly in change record CR-001, and the app shows both sets.

## 2. Silent pilot (2 minutes)

Same account. Screen: Simulation.

1. Press Play at "1 day/s". Patients are discharged every day and scored at discharge. Outcomes arrive 30 simulated days later.
2. Pause, then load "Day 45: outcomes arriving" to skip ahead.
3. Open Monitoring. Measures use only outcomes that have arrived. Each one shows its value, uncertainty range, validated baseline and both target sets.

Account: Priya Raman (discharge nurse). Screen: Discharge overview.

4. Show that the nurse sees the patients but no scores: "Silent pilot: scores are being recorded but not shown." Normal discharge care applies to everyone.

## 3. The decision weight and the gate (1 minute)

Account: Daniel Brooks. Screen: Admin console, Decision threshold tab.

1. The validation gate reads against both target sets. Recall and AUC miss the original targets, with the real values shown.
2. Move the slider to 1.30 without applying. Recall, precision and share flagged change, and the gate shows the weight is outside the approved targets. Move it back.

## 4. Going live (1 minute)

Same account. Screen: Simulation.

1. Load "Live pilot running (Day 60)". It marks the nurses as trained and switches the unit live at Day 30, and the audit log records each step. It stops at 14:00 on day 60. Earlier patients were reviewed by the simulated nurse. Today's discharges wait for staff.
2. On the Admin console, the Units tab shows the unit is live. This is where the admin switches a unit live, with a reason.

## 5. Live use on the ward (3 minutes)

Account: Priya Raman (discharge nurse). Screen: Overview, then Discharge overview.

1. The Overview shows her shift step by step and how many reviews are still to do today.
2. On the Discharge overview, the top cards show who is going home today, how many are in the High band, how many reviews are done, and how many follow-up call slots are left.
3. The queue lists pending reviews first, then by relative score. Click a patient: the summary shows the room, attending physician, the band and relative score (not a percentage chance), the top 3 reasons, facts from the record and points to confirm before discharge.
4. Choose "Disagree with score" and try to save without a reason. It cannot be saved. Pick a reason and save. A nurse who disagrees can still tick "Arrange follow-up anyway", for example when the score looks too low.
5. Press "Next patient to review". On a High patient, choose "Arrange follow-up". Set the priority, the follow-up type and who makes the call. Save. The count next to Discharge overview in the side menu drops by one.
6. Open the Follow-up plan and pick "Assigned to me". Press "Log call" and choose "No answer". The call stays open and shows the attempt. Log it again and choose "Reached the patient". It moves to the done list.

## 6. A Critical concern (1.5 minutes)

1. As the nurse, press "Report a concern", choose Patient safety, and describe the problem. The app opens a Critical incident and stops the clock. The concern shows on her Overview with its status.
2. Sign in as Daniel Brooks and go to Incidents. Triage the concern, then pause the score display with a reason. The incident shows "Display paused (within 1 hour)".
3. As the nurse, the Discharge overview now shows the pause reason and hides all scores.

## 7. The admin's records (1 minute)

Account: Daniel Brooks.

1. Reports: the performance report (CSV or print to PDF) and the usage report (sign-ins, score views, reviews, override rate, concerns).
2. Audit log: every step of this demo is there, with user, role and simulated time.

## Optional: drift at a second site (1 minute)

Account: Daniel Brooks. Load "Drift incident at a second site (Day 100)". On Monitoring for Maple Harbour General, the missing-data and drift measures are red and incidents have opened.

## If something goes wrong

- Reload the page. The simulation keeps running on the server.
- Load a starting point to get back to a known state. It takes a few seconds.
- On the laptop, `.\start.ps1 -Fresh` starts again from an empty database.
