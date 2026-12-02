# Screen Guide: Readmission Risk Dashboard

This guide describes each screen of the Readmission Risk dashboard at Cedar Valley Hospital, in the order people use them. The dashboard is only for adults with diabetes going home. The model was built on patients with diabetes, so it scores no one else. It can be used in the project submission. The hospital, staff and patients are fictional. Patients come from the held-out test set of the Diabetes 130-US dataset, with made-up names, record numbers and rooms.

Two kinds of staff use the dashboard:

- **Discharge nurse** (Priya Raman, Tomas Lindqvist). Reviews each patient going home and makes the follow-up calls.
- **System administrator** (Daniel Brooks). Runs the system, watches how the model performs and handles concerns.

Every screen shows the hospital date and time in the top corner. Nurses also have a "Report a concern" button at the top. The administrator does not, because concerns come to the administrator.

The pilot ward is **Medicine 4B**: the general medicine ward on floor 4, wing B, at Cedar Valley Hospital. The side menu shows this under the care team.

Dates are always in the past. The hospital clock cannot run beyond the present day.

## Sign-in

- **Who:** everyone.
- **What it is for:** signing in on a ward computer.
- **Headings:** "Recent on this workstation" lists the people who use this computer. One click signs them in. "Sign in with your hospital account" takes a username and password.

## Discharge nurse

### Overview (shift page)

- **What it is for:** what the nurse needs to do now.
- **Top line:** the date, the unit and the shift, for example "Wed 2 Dec, Medicine 4B, day shift, 07:00 to 19:00".
- **Unit status tag:**
  - "Scores on": the risk band and reasons show for each patient.
  - "Scores hidden": scores are recorded but not shown.
  - "Scores paused": the administrator has paused them after a concern.
- **To do now:** three cards that open the work.
  - "Reviews to do today": today's discharges waiting for review.
  - "Calls assigned to me": open follow-up calls in the nurse's name.
  - "Overdue calls": calls open for more than 48 hours.
- **Next to review:** today's discharges still waiting, High band first. Each row gives the room, the time the patient went home and the top reason.
- **Today on Medicine 4B:** how many patients have gone home so far, call slots left, reviews done, and the spread of bands today.
- **My calls:** open follow-up calls in the nurse's name and any overdue call.
- **Reading the risk band:** what High, Moderate and Low mean, and that a Low band does not mean the patient is safe.
- **My concerns:** concerns the nurse reported, with their status ("Waiting for triage", "Triaged, answer pending", "Answered").

### Discharge overview

- **What it is for:** reviewing each patient going home and deciding on follow-up.
- **Top line:** "The score ranks patients for review. You decide the follow-up. A Low band does not mean the patient is safe."
- **Cards:**
  - "Discharging today"
  - "High band today"
  - "Clinical reviews" (how many are done)
  - "Follow-up capacity" (call slots left today)
- **Discharge queue:** pending reviews first, then by score. Each row shows:
  - **Patient:** name, MRN, age band and sex.
  - **Discharge and stay:** the discharge time, where the patient went and how many days they were in hospital, for example "To another care facility after 5 days". A missing destination shows in amber.
  - **Risk band and top reason:** the band tag (High, Moderate, Low), the score, and the factor that moved the score most. An up arrow raises the score, a down arrow lowers it.
  - **Review and priority:** the review tag, with the priority below it. A pending patient shows the priority suggested from the band, underlined with dots, until the nurse sets one.
- **Review filter:** "All reviews", "Waiting for review", "Call planned", "Call done" or "Reviewed, no call", each with its count. Review tags:
  - "Pending"
  - "Reviewed"
  - "Call planned"
  - "Call done"
  - "No call"
- **Patient summary** (opens beside the queue):
  - **Readmission risk:** the band and a score out of 100, with "Ranks patients for review. Not a chance of readmission."
  - **Why this patient ranks here:** the top three reasons, each marked raises or lowers.
  - **From the record:** facts such as past stays, emergency visits, length of stay and medication changes.
  - **Confirm before discharge:** points to check with the patient or the receiving team.
  - **Your review:** the nurse picks one decision and saves it.
    - "Arrange follow-up": choose the priority, the follow-up type and who makes the call.
    - "No extra follow-up".
    - "Disagree with score": a reason is required, and the nurse can still arrange follow-up.
- After saving, "Next patient to review" opens the next pending patient.
- **Enter a discharge by hand** (button at the top): for a patient with diabetes who went home but is missing from the record feed, for example while the feed is down. The nurse types the name, the MRN and the record fields the model uses, grouped as on the patient record. Each field starts at the most common value for adults, and the nurse ticks two boxes: that the patient has a diagnosis of diabetes in their record, and that they checked the details against the record. Without the diabetes box the entry cannot be saved. "Score and add to queue" scores the patient at once and opens them in the queue, tagged "Entered by hand". The entry is in the audit log under the nurse's name. Ages under 20 and newborn admissions are not offered, because these are adult wards.

### When patients are scored

Each patient is scored once, at the moment of discharge, as the record arrives from the hospital record system (or when a nurse enters it by hand). The score does not change afterwards. The queue re-ranks as new discharges arrive and refreshes every few seconds. Outcomes arrive 30 days later and feed Monitoring, but never change a patient's score.

### Follow-up plan

- **What it is for:** making the calls that came out of reviews.
- **Cards:** "Call slots today", "Open calls", "Overdue" and "Done in the last 7 days".
- **Coordinator call list:** filters "All open", "Assigned to me" and "Overdue". Each call shows the patient, the priority, the follow-up type, who it is assigned to and who planned it.
- **Log call:** the outcome is required.
  - "Reached the patient" closes the call.
  - "No answer", "Left a message" and "Number not working" keep it open and count the attempt.
- **Done or removed in the last 7 days:** calls finished or taken off the plan, with dates.

## System administrator

### Overview

- **Needs attention:** open incidents (and how many are Critical), concerns to triage, overdue calls, and measures that are amber or red on Monitoring. Each card opens the screen that deals with it.
- **Model health:** recall, ROC-AUC, lift and ROC-AUC drop over the last 30 days of arrived outcomes, beside each measure's test-set baseline.
- **Units:** each unit with its score display and discharge feed.
- **Recent changes:** score display, settings, incident and user changes in plain sentences.
- **Today:** discharges, reviews, disagreements, sign-ins and score views today.
- **Open incidents** and the **Daily checks**, in the order the administrator works through them.

### Monitoring

- **What it is for:** how the model performs once outcomes arrive, 30 days after discharge.
- **What it shows:** each measure with its value, uncertainty range and test-set baseline. A measure turns red only when its whole uncertainty range falls below the baseline. It also covers data drift, missing data, system speed and how often nurses disagree.
- **Measure names:** "early readmission" means readmitted within 30 days. In the dataset this class is called "<30". "Recall, early readmission" is the share of patients readmitted within 30 days that the model flagged. Higher is better for recall, precision, ROC-AUC and lift.

### Fairness

Recall and the share flagged by age band, sex and race (as recorded), so no group is missed more than others. Groups with fewer than 50 early readmissions are marked too small to judge, not hidden.

### Incidents

- **What it is for:** concerns from nurses, incidents opened by monitoring, and pausing the scores.
- **What happens:** a Critical concern opens an incident that needs the scores paused within 1 hour. "Log an incident" asks for the site, the severity, a title and a description. Monitoring also opens incidents on its own for a feed outage, data drift or a rise in missing inputs, naming the inputs in plain words.

### Audit log

Every action as a plain sentence, with the time, the person and their role, in the form "Reviewed (patient name): arrange follow-up, Call within 48 hours". Reviews by covering nurses are listed under their own names. It can be searched, filtered by type of activity (sign-in, records viewed, reviews and calls, concerns and incidents, and so on) and exported as CSV.

### Reports

A performance report and a usage report, as CSV or printed to PDF.

### Admin console

Every change needs a reason, typed into a dialog, and settings changes create a new settings version.

| Tab | What it is for |
|---|---|
| Decision threshold | The decision weight for the early readmission class (1.15), the test-set results at that weight and the trade-off between catching readmissions and flagging too many patients. |
| Rules | Monitoring limits and rules. Only rules the app acts on can be edited. |
| Units | Turn a unit's scores on or hide them, start or stop a site's discharge feed, and set the daily follow-up capacity. |
| Clinical options | Follow-up types and disagreement reasons the nurses pick from. |
| Users and roles | Add users, change a role or site, disable an account and reset a password. Role, site and account changes ask for a reason. |
| Data | The hospital clock (advance time, skip ahead), saved points to set up a presentation, covering nurse reviews for the other shifts, site faults and a load test for checking monitoring, and reset. |

### Settings history

Every settings version, who made it, when and why. Each change reads as a sentence with the old and new value, for example "Decision weight for early readmission from 1.15 to 1.3".

### About this model

What the score means, how the risk band is set, the model's results on the held-out test set, its limits and the model team.

**How the band is set.** The band is not a cut on the score. The model gives each patient a likelihood for each outcome: not readmitted, readmitted within 30 days, readmitted after 30 days. The likelihood of readmission within 30 days is multiplied by the decision weight (1.15), and the band follows whichever comes out largest. High means within 30 days is largest, Moderate means after 30 days, Low means not readmitted. The score is the likelihood of readmission within 30 days, times 100.

With a weight of 1.15, no patient scoring under 30 can be High. Above 30 the band depends on the other two likelihoods, so the ranges overlap. On the held-out test set:

| Band | Patients | Lowest score | Middle score | Highest score |
|---|---|---|---|---|
| High | 5,843 | 30 | 42 | 87 |
| Moderate | 5,484 | 7 | 28 | 45 |
| Low | 8,748 | 3 | 21 | 43 |

**Worked example.** Two patients from the live saved point. The three likelihoods always add up to 100%.

| | Not readmitted | Within 30 days | After 30 days | Within 30 days x 1.15 | Largest | Band | Score |
|---|---|---|---|---|---|---|---|
| Patient A | 36.1% | 31.9% | 32.0% | 36.7% | Within 30 days (36.7 beats 36.1) | High | 32 |
| Patient B | 39.6% | 30.7% | 29.7% | 35.3% | Not readmitted (39.6 beats 35.3) | Low | 31 |

Their scores are almost the same, but A is High and B is Low. The weight tips A over and does not tip B. A score of 32 means the model gave readmission within 30 days 32 parts out of 100.

## Saved points for a presentation

Admin console, Data, Saved points:

| Saved point | Hospital date | What it shows |
|---|---|---|
| Pilot start | Sat 3 Oct 2026 | Scores hidden. Nurses see patients but no scores. |
| First outcomes | Tue 17 Nov 2026 | Six weeks of hidden scoring, so Monitoring has data. |
| Scores live on Medicine 4B | Wed 2 Dec 2026, 14:00 | Scores on since 2 Nov. Today's discharges so far wait for review. Priya has calls assigned to her. A new database starts here. |
| Drift at Maple Harbour General | Wed 2 Dec 2026, 14:00 | A second site whose patients changed from 2 Nov. Drift alerts are open. |

Only adults aged 20 and over are sent to the wards, because these are adult medical units.
