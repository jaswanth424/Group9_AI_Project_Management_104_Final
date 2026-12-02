# Screen Guide: Readmission Risk Dashboard

This guide describes each screen of the Readmission Risk dashboard at Cedar Valley Hospital, in the order people use them. It can be used in the project submission. The hospital, staff and patients are fictional. Patients come from the held-out test set of the Diabetes 130-US dataset, with made-up names, record numbers and rooms.

Two kinds of staff use the dashboard:

- **Discharge nurse** (Priya Raman, Tomas Lindqvist). Reviews each patient going home and makes the follow-up calls.
- **System administrator** (Daniel Brooks). Runs the system, watches how the model performs and handles concerns.

Every screen has a "Report a concern" button at the top and the hospital date and time in the top corner.

## Sign-in

- **Who:** everyone.
- **What it is for:** signing in on a ward computer.
- **Headings:** "Recent on this workstation" lists the people who use this computer. One click signs them in. "Sign in with your hospital account" takes a username and password.

## Discharge nurse

### Overview (shift page)

- **What it is for:** what the nurse needs to do now.
- **Top line:** the date, the unit and the shift, for example "Fri 4 Dec, Medicine 4B, day shift, 07:00 to 19:00".
- **Unit status tag:**
  - "Scores on": the risk band and reasons show for each patient.
  - "Scores hidden": scores are recorded but not shown.
  - "Scores paused": the administrator has paused them after a concern.
- **To do now:** three cards that open the work.
  - "Reviews to do today": today's discharges waiting for review.
  - "Calls assigned to me": open follow-up calls in the nurse's name.
  - "Overdue calls": calls open for more than 48 hours.
- **My concerns:** concerns the nurse reported, with their status ("Waiting for triage", "Triaged, answer pending", "Answered").

### Discharge overview

- **What it is for:** reviewing each patient going home and deciding on follow-up.
- **Top line:** "The score ranks patients for review. You decide the follow-up. A Low band does not mean the patient is safe."
- **Cards:**
  - "Discharging today"
  - "High band today"
  - "Clinical reviews" (how many are done)
  - "Follow-up capacity" (call slots left today)
- **Discharge queue:** pending reviews first, then by score. Each row shows the patient, the discharge time, the risk band tag (High, Moderate, Low), the priority and a review tag:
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

### Follow-up plan

- **What it is for:** making the calls that came out of reviews.
- **Cards:** "Call slots today", "Open calls", "Overdue" and "Done in the last 7 days".
- **Coordinator call list:** filters "All open", "Assigned to me" and "Overdue". Each call shows the patient, the priority, the follow-up type, who it is assigned to and who planned it.
- **Log call:** the outcome is required.
  - "Reached the patient" closes the call.
  - "No answer", "Left a message" and "Number not working" keep it open and count the attempt.
- **Done or removed in the last 7 days:** calls finished or taken off the plan, with dates.

### Training

- **What it is for:** a 10-question check every nurse passes before seeing scores.

## System administrator

### Overview

The unit status, links to every screen, and the daily checks in order.

### Monitoring

- **What it is for:** how the model performs once outcomes arrive, 30 days after discharge.
- **What it shows:** each measure with its value, uncertainty range and validated baseline against both target sets, the original project targets (80% recall, 0.75 AUC) and the revised targets in force. It also covers data drift, missing data, system speed and how often nurses disagree.

### Fairness

Recall and flag rates by age group, sex and race, so no group is missed more than others.

### Incidents

- **What it is for:** concerns from nurses, incidents opened by monitoring, and pausing the scores.
- **What happens:** a Critical concern opens an incident that needs the scores paused within 1 hour.

### Audit log

Every action with the time, the user and their role. It can be searched and exported as CSV.

### Reports

A performance report and a usage report, as CSV or printed to PDF.

### Admin console

Every change needs a reason and creates a new settings version.

| Tab | What it is for |
|---|---|
| Decision threshold | The decision weight for the early readmission class (1.15), with the validation gate and the trade-off between catching readmissions and flagging too many patients. |
| Targets and rules | Monitoring limits and rules. |
| Units | Turn a unit's scores on or hide them, start or stop a site's discharge feed, and set the daily follow-up capacity. |
| Clinical options | Follow-up types and disagreement reasons the nurses pick from. |
| Users and roles | Add, disable and reset users. |
| Data | The hospital clock (advance time, skip ahead), saved points to set up a presentation, covering nurse reviews for the other shifts, site faults and a load test for checking monitoring, and reset. |

### Settings history

Every settings version, who made it, when and why.

### About this model

What the score means, the model's results against both target sets, its limits and the model team.

## Saved points for a presentation

Admin console, Data, Saved points:

| Saved point | Hospital date | What it shows |
|---|---|---|
| Pilot start | Mon 5 Oct 2026 | Scores hidden. Nurses see patients but no scores. |
| First outcomes | Thu 19 Nov 2026 | Six weeks of hidden scoring, so Monitoring has data. |
| Scores live on Medicine 4B | Fri 4 Dec 2026, 14:00 | Scores on since 4 Nov. Today's discharges so far wait for review. Priya has 2 calls assigned to her. |
| Drift at Maple Harbour General | Wed 13 Jan 2027, 14:00 | A second site whose patients changed. Drift alerts are open. |
