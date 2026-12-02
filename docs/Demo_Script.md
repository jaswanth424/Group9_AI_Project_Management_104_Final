# Demo Script: Readmission Risk Dashboard

This script walks through the dashboard as it is used at Cedar Valley Hospital, from hidden scoring to scores on the ward and a concern. It takes about 10 minutes. Two kinds of staff use it: the discharge nurse and the system administrator. To switch person, open the menu under your name at the bottom of the side menu, pick "Sign out", then pick the next person under "Recent on this workstation".

The screens do not say the app is a simulation. This script is for the team. The hospital, staff and patients are fictional. Until the team's model files are loaded, the admin's gate, Monitoring and Reports screens carry one grey line giving the validated results. [Load_Your_Model.md](Load_Your_Model.md) explains how to load the model. [Screen_Guide.md](Screen_Guide.md) describes every screen.

## Before you start

- On the laptop: run `.\start.ps1 -Fresh` from the `readmission-sim` folder. The app opens at http://localhost:8000.
- Sign in as Daniel Brooks, open Admin console, Data, and load the saved point you need. Each one takes a few seconds.

## 1. The problem and the model (1 minute)

Account: Daniel Brooks (system administrator). Screen: About this model.

Say: the hospital wants to find adults with diabetes who are likely to be readmitted within 30 days, so nurses can plan follow-up before discharge. The model is LightGBM with three classes, and the `<30` class gets a weight of 1.15. On the held-out test set it catches 48.9% of early readmissions at 19.3% precision and flags 29.1% of patients. That is below the original targets of 80% recall and 0.75 AUC. The team revised the targets openly in change record CR-001, and the app shows both sets.

## 2. Scores hidden (2 minutes)

Same account. Admin console, Data.

1. Load "First outcomes (17 Nov)". Six weeks of scoring with the scores hidden.
2. Open Monitoring. Measures use only outcomes that have arrived. Each one shows its value, uncertainty range, validated baseline and both target sets.

Account: Priya Raman (discharge nurse). Screen: Discharge overview.

3. The unit shows "Scores hidden". She sees her patients but no scores. Every patient gets the usual discharge care.

## 3. The decision weight and the gate (1 minute)

Account: Daniel Brooks. Admin console, Decision threshold.

1. The validation gate reads against both target sets. Recall and AUC miss the original targets, with the real values shown.
2. Move the slider to 1.30 without applying. Recall, precision and share flagged change, and the gate shows the weight is outside the approved targets. Move it back. The gate box is amber at 1.15: it passes the revised targets but not the original ones.

## 4. Scores on (1 minute)

Same account. Admin console, Data.

1. Load "Scores live on Medicine 4B (2 Dec)". The nurses were briefed and the unit's scores were turned on on 2 Nov, after 30 days with the scores hidden. The covering nurses reviewed earlier patients. It stops at 14:00 on Wednesday 2 December, with today's discharges waiting for the day shift. A new database starts at this point too.
2. On the Units tab, Medicine 4B shows "Scores on". This is where the admin turns a unit's scores on. A dialog asks for the reason.
3. Open Overview. The cards show what needs attention, model health against both target sets, the units, recent changes and today's activity.

## 5. On the ward (3 minutes)

Account: Priya Raman. Screen: Overview, then Discharge overview.

1. The Overview is her shift page: today's reviews still to do (usually between 8 and 14), the calls assigned to her and any overdue calls. Below that, the next patients to review, today on Medicine 4B, her calls and a short guide to the risk bands.
2. On the Discharge overview, the cards show who is going home today, how many are in the High band, how many reviews are done and how many call slots are left.
3. Click a patient. The summary shows the room, attending physician, the band and score (not a chance of readmission), why this patient ranks here, facts from the record and points to confirm before discharge.
4. Choose "Disagree with score" and try to save without a reason. It cannot be saved. Pick a reason and save. A nurse who disagrees can still arrange follow-up.
5. Press "Next patient to review". On a High patient, choose "Arrange follow-up". Set the priority, the follow-up type and who makes the call. Save. The count next to Discharge overview drops by one.
6. Back on the Discharge overview, press "Enter a discharge by hand". Explain that this is for a patient missing from the record feed. Type a name and MRN, set "Inpatient stays in the past year" to 4, tick the check box and press "Score and add to queue". The patient opens in the queue with a band, a score, the reasons and the "Entered by hand" tag.
7. Open the Follow-up plan and pick "Assigned to me". Press "Log call" and choose "No answer". The call stays open and shows the attempt. Log it again and choose "Reached the patient". It moves to the done list.

## 6. A Critical concern (1.5 minutes)

1. As the nurse, press "Report a concern", choose Patient safety and describe the problem. A Critical incident opens. The concern shows under My concerns on her Overview.
2. Sign in as Daniel Brooks and go to Incidents. Triage the concern, then pause the scores with a reason. The incident shows "Display paused (within 1 hour)".
3. As the nurse, the unit now shows "Scores paused" with the reason, and the scores are hidden.

## 7. The admin's records (1 minute)

Account: Daniel Brooks.

1. Reports: the performance report (CSV or print to PDF) and the usage report (sign-ins, score views, reviews, override rate, concerns).
2. Audit log: every step of this walkthrough is there as a plain sentence, with time, person and role. Filter by "Reviews and follow-up calls" to show only the review work.
3. Settings history: each settings change reads as a sentence with the old and new value.

## Optional: drift at a second site (1 minute)

Account: Daniel Brooks. Load "Drift at Maple Harbour General (2 Dec)". On Monitoring for Maple Harbour General, the missing-data and drift measures are red and incidents have opened. Each incident names the inputs that changed, such as "Age band" or "Discharge destination".

## If something goes wrong

- Reload the page. The clock keeps its place on the server.
- Load a saved point to get back to a known state.
- On the laptop, `.\start.ps1 -Fresh` starts again from an empty database.
