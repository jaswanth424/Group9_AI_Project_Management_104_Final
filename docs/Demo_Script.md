# Demo Script: Readmission Risk Dashboard (Simulation)

This script shows how the system would work in a hospital, from the first silent day to a live pilot with an incident. It takes about 12 minutes. Each step names the demo account to use. Switch accounts with Sign out, then pick the account on the sign-in page.

Every screen carries the red banner "Simulation only. Not for clinical use." Until the team's model files are loaded, a second strip says the app is running on a development stand-in.

## Before you start

- On the laptop: run `.\start.ps1 -Fresh` from the `readmission-sim` folder. The app opens at http://localhost:8000.
- On a hosted link: open the link, sign in as Arjun Patel (MLOps), go to Simulation and load "Day 0: silent pilot starts". This gives everyone the same starting point.

## 1. The problem and the model (1 minute)

Account: any except the discharge nurse. Screen: About this model.

Say: the hospital wants to find adults with diabetes who are likely to be readmitted within 30 days, so staff can plan follow-up before discharge. The model is LightGBM with three classes, and the `<30` class gets a weight of 1.15. On the held-out test set it catches 48.9% of early readmissions at 19.3% precision and flags 29.1% of patients. That is below the original targets of 80% recall and 0.75 AUC. The app shows this openly.

## 2. Silent pilot (2 minutes)

Account: Arjun Patel (MLOps). Screen: Simulation.

1. Press Play at "1 day/s". Patients are discharged every day and scored at discharge. Outcomes arrive 30 simulated days later.
2. Pause, then load "Day 45: outcomes arriving" to skip ahead.

Account: Priya Raman (discharge nurse). Screen: Discharge overview.

3. Show that the nurse sees the patients but no scores: "Silent pilot: scores are being recorded but not shown." Normal discharge care applies to everyone.

Account: Mei Lin Zhao (data scientist). Screen: Monitoring.

4. Show that measures use only arrived outcomes, each with its target, value, uncertainty range and validated baseline.

## 3. The validation gate fails honestly (1 minute)

Same account. Screen: Model registry.

The gate reads "FAIL against original targets." Recall and AUC are shown with their real values. Under the project's own rules, this is a no-go.

## 4. Change record CR-001 (2 minutes)

Screen: Target change records.

1. As the data scientist, press "Raise for review". The record gives the reasons: best setup the team found, stable results, an outside benchmark (Kansagara 2011), lift over chance, and the data's limits.
2. Sign in as Dr. Sarah Whitfield (clinical lead) and mark it reviewed.
3. Sign in as Grace Adeyemi (PM / sponsor) and approve it.
4. The gate is judged again: "PASS against revised targets (CR-001). Original targets not met." Both sets of targets stay on screen. Nobody can approve a record they raised, and the system administrator cannot approve at all.

## 5. Go-live is blocked by the checklist (2 minutes)

Screen: Global rollout, Cedar Valley Hospital.

1. Show the eight checks from Lab 10 and who signs each. The Go live button is locked.
2. To save time, sign in as Arjun Patel and load the starting point "CR-001 approved, live pilot running (Day 60)". It replays the training, the pause test and the sign-offs, and the audit log records each one. It stops at 14:00 on day 60. Yesterday's patients were reviewed by the simulated clinician. Today's discharges are waiting for staff.

## 6. Live use on the ward (3 minutes)

Account: Priya Raman (nurse). Screen: Discharge overview.

1. The top cards show who is going home today, how many are in the High band, how many reviews are done, and how many follow-up call slots are left.
2. The discharge queue lists pending reviews first, then by relative score. The tabs filter by band. Click a patient: the summary on the right shows the room, attending physician, the band and relative score (not a percentage chance), the top 3 reasons, facts from the record and points to confirm before discharge.
3. Choose "Disagree with score" and try to save without a reason. It cannot be saved. Pick a reason and save. A clinician who disagrees can still tick "Arrange follow-up anyway", for example when the score looks too low.
4. Press "Next patient to review". On this High patient, choose "Arrange follow-up". Set the priority (it starts at the band's suggestion, the clinician decides), the follow-up type and who makes the call. Save. The patient now shows "Clinical review recorded" and is on the follow-up plan. The count next to Discharge overview in the side menu drops by one.
5. "Full record" opens the chart of what moved the score and every input the model used.
6. Open the Follow-up plan and pick "Assigned to me". Press "Log call" and choose "No answer". The call stays open and shows the attempt. Log it again and choose "Reached the patient". It moves to the done list.

Account: Kofi Mensah (case manager). Screen: Follow-up plan.

7. The call list is sorted by priority. Remove a call with a reason, for example a family doctor appointment already booked. Every step goes to the audit log.

## 7. A Critical concern (1.5 minutes)

1. As the nurse, press "Report a concern", choose Patient safety, and describe the problem. The app opens a Critical incident and stops the clock.
2. Sign in as the clinical lead and go to Incidents. Pause the score display with a reason. The incident shows "Display paused (within 1 hour)".
3. As the nurse, the discharge overview now shows the pause reason and hides all scores.

## 8. The admin side (1.5 minutes)

Account: Daniel Brooks (system administrator). Screen: Admin console.

1. Decision threshold: move the slider to 1.30. Before applying, the admin sees recall, precision and share flagged, and that 1.30 is outside the approved targets. Applying needs a reason. New discharges use the new weight. Patients already scored keep their band.
2. Roll back to the earlier version to restore 1.15.
3. Reports: the performance report (CSV or print to PDF) and the usage report (sign-ins, score views, reviews, override rate, concerns).
4. Audit log: every step of this demo is there, with user, role and simulated time.

## Optional: drift at a rollout site (1 minute)

Account: Arjun Patel. Load "Drift incident at a rollout site (Day 100)". On Global rollout or Monitoring for Maple Harbour General, the missing-data and drift measures are red and incidents have opened. The global view shows summary numbers only, with no patient-level data.

## If something goes wrong

- Reload the page. The simulation keeps running on the server.
- Load a starting point to get back to a known state. It takes a few seconds.
- On the laptop, `.\start.ps1 -Fresh` starts again from an empty database.
