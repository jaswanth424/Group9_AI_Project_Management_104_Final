# Design: make the app read like a real discharge tool in use

Date: 2 Dec 2026. Status: waiting for the owner's approval. A builder review was done and its questions are settled below as my calls.

## Why

The owner wants the app to look and feel like the tool Cedar Valley's discharge nurses actually open each shift, not a simulation, a demo or a review app. Every screen should read the way a nurse or the system administrator would read it, with plain headings and status tags. It must stay simple enough to describe screen by screen in the MAI 104 project submission.

## Goals

- No screen says simulation, simulated, demo, stand-in, fictional or training environment. This includes the sign-in page and the browser tab title (owner ruling, 2 Dec 2026: "No mention at all").
- Times read as real dates and times, not "Day 60, 14:00".
- The nurse's screens read as a working tool: what to do now, short headings, status tags, one advisory line where it matters, not a tutorial.
- The admin keeps every control needed to set up a presentation, out of the side menu and in plain words.
- A short screen guide the owner can use for the submission.

## Non-goals

- No new features and no change to scoring, rules, permissions or the two roles.
- The real model is not loaded in this work (owner put it on hold).
- The team's documents (README, Build_Notes, Demo_Script) may still say the app is a simulation. They are for the team and the marker, not the screens.

## Anti-goals

- The app must not claim the model meets the original targets. The original 80% recall and 0.75 AUC targets stay visible beside the revised ones on the admin's screens.
- Removing labels must not make the score look like a chance of readmission or a decision. The nurse still sees once, near the score, that it ranks patients for review and that the nurse decides.

## Approaches

1. **Real dates, clock moved into the Admin console (chosen by the owner).** Hours since Day 0 are shown as calendar dates. The Simulation page leaves the side menu and becomes a "Data" tab in the Admin console. Nurses never see it.
2. Real wall clock with no controls. Ruled out: a demo in the evening shows no discharges, and outcomes take 30 real days, so Monitoring would stay empty.
3. Change the nurse screens only. Ruled out: the owner asked for the whole application.

## Design

### 1. Dates and times

- Day 0 is Monday 5 October 2026. The internal clock stays in hours since Day 0. Only the display changes.
- With that start, the live starting point (Day 60) is Friday 4 December 2026, close to the submission date.
- One shared formatter on the front end:
  - Top bar: "Fri 4 Dec 2026, 14:00".
  - Lists and records: "Today, 14:00", "Yesterday, 09:00", otherwise "Wed 2 Dec, 09:00".
  - Charts by day: "4 Dec".
- Backend text that includes a day (CSV exports, scenario titles, audit targets such as "day 12") uses the same dates. A small Python helper mirrors the front-end one.

### 2. Labels removed

- The red banner and the stand-in strip at the top of every page.
- "Simulation only. Not for clinical use." on the sign-in page.
- "(Simulation)" in the browser tab title. The new title is "Readmission Risk | Cedar Valley Hospital".
- The model version badge in the top bar. The version stays on the About page and in Monitoring for the admin.
- "Fictional record…" under the patient summary and "Names, MRNs and rooms are fictional" under the queue.
- "(simulated)" after reviewer names and "by a simulated clinician" on the follow-up plan.
- Simulated counts in Monitoring and Reports ("12 reviews (8 simulated)", "the rest simulated"). Show totals only.
- "Simulated time" columns in the Audit log and Settings history. One "Time" column with the app's date and time. The real-world timestamp and the run number are dropped from the screen but stay in the CSV export.
- Incidents: "One business day is counted as 24 simulated hours" and the sentence about the clock stopping. The behaviour stays the same.
- Monitoring chart axis "Simulated day" becomes "Outcome date".
- About page: the "About this simulation" section and the Group 9 course credit.
- The access-denied message "Sign out and pick another demo account" becomes "Your account does not have access to this page."

### 3. The stand-in model on admin screens (my call)

While the stand-in model is loaded, the admin's numbers (gate, Monitoring, Reports) are not the team's results. Showing them with no note would put wrong figures in screenshots of a submission that quotes recall 0.489. So one small grey line stays on those three admin screens only: "Results from the current model build. The validated model gives recall 0.489, AUC 0.66 and 29.1% flagged." It does not use the words stand-in or simulation. It disappears when the real model is loaded. Nurses never see it.

### 4. People instead of the simulated clinician

- Reviews and calls made by the engine show a named colleague instead of "Simulated clinician". Three names, picked by encounter number so they stay the same: Grace Okafor, Elif Demir and Hannah Cho, all "Discharge nurse". None shares a first name with an account. Calls planned by them are still assigned to the care coordinator team as now.
- These names do not get accounts and do not appear on the sign-in page.
- The engine works day-shift hours. Its reviews fall between 07:00 and 19:00 and its calls between 08:00 and 18:00. Anything due outside those hours moves to the start of the next window. This changes some counts at each saved point (for example how many calls are overdue). No team document quotes those counts.
- At the "Scores live" saved point, two of the open calls are assigned to Priya Raman, so her "Calls assigned to me" card has work in it.
- The data still records which reviews came from the engine (the `simulated` column stays), so tests and the team's analysis keep working. Only the screens stop showing it.

### 4a. Text already stored, and the audit timeline

- Text the code writes from now on is reworded: saved points log "Saved point" instead of "Demo starting point", and their reasons no longer say simulated.
- Settings history shows each changed setting through a label map, so the internal key `simulation.auto_reviewer` reads "Covering nurse reviews". The key itself is not renamed.
- Rows written before this change keep their old text. After the build, the app is started once with `-Fresh` so the local database holds no old wording. This only clears the local practice database.
- Every saved point and reset starts a new run with the clock back at Day 0. The Audit log and Settings history show the current run only, so dates read as one timeline. The CSV export keeps every run with its run number. A line under the table says "Showing activity since 5 Oct 2026."
- The banned-word check covers text people read. API field names such as `simulated` and `is_standin` stay, since nobody sees them.

### 5. Sign-in page

- Left side: hospital name and product name, "Cedar Valley Hospital" and "Readmission Risk, Discharge dashboard", with one line on what it is for: "Plan follow-up for adults with diabetes going home." No project or course text.
- Right side: "Sign in" with username and password.
- The one-click accounts stay, under the heading "Recent on this workstation", with name, role and site. This keeps switching accounts quick in a presentation and reads like a shared ward computer.

### 6. Nurse overview page (Home)

The tutorial is replaced by a shift page:

- Heading "Good afternoon, Priya." with the date, unit and shift: "Medicine 4B, day shift 07:00 to 19:00".
- A status tag for the unit: "Scores on", "Scores hidden" (silent) or "Scores paused", with one line each.
- "To do now": three cards that link straight to the work, "Reviews to do today" (count), "Calls assigned to me" (count) and "Calls past 48 hours" (count).
- "My concerns": the status of concerns she reported, as now.
- The "Your screens" and "Your shift, step by step" blocks are removed. The steps move to the screen guide document.

The admin overview keeps its page, with the steps reworded: "Simulation" becomes "Data (Admin console)", and no line mentions the simulation.

### 7. Discharge overview and patient summary (nurse)

- The long green advisory box at the top becomes one line under the page title: "The score ranks patients for review. You decide the follow-up. A Low band does not mean the patient is safe."
- Inside the patient summary, the advisory appears once, under the score: "Ranks patients for review. Not a chance of readmission." The repeated "Advisory only. Clinical judgement decides." lines go.
- Section headings become: "Readmission risk", "Why this patient ranks here", "From the record", "Confirm before discharge", "Your review".
- Diagnosis groups read as clinical terms: Circulatory becomes "Circulatory system", Skin becomes "Skin and soft tissue", Injury becomes "Injury or poisoning", and so on for each group in the data. One lookup in the backend display labels.
- Status tags in the queue stay the same set: Pending, Reviewed, Call planned, Call done, No call. "Past 48 hours" becomes "Overdue".
- The empty-queue message no longer mentions running anything: "No discharges in this period yet. Patients go home between 08:00 and 20:00."

### 8. Follow-up plan

- "Planned Day 56, 15:00 by a simulated clinician" becomes "Planned Wed 30 Nov, 15:00 by Grace Okafor".
- "Past 48 hours" becomes "Overdue" in the card, the filter and the tag.
- The done list shows dates.

### 9. Admin: the Data tab

- The Simulation page and its side-menu item are removed. Its contents move to a new "Data" tab in the Admin console, last in the tab row.
- Wording on the tab:
  - "Clock": the date and time, Play and Pause, and speed, worded as "Advance time" with "1 hour per second", "1 day per second" and so on.
  - "Saved points": the four starting points renamed "Pilot start (5 Oct)", "First outcomes (19 Nov)", "Scores live on Medicine 4B (4 Dec)" and "Drift at Maple Harbour General (13 Jan)". Loading one asks for confirmation as now.
  - "Covering nurse": the auto-reviewer, worded as "Reviews by the covering nurse" with its agreement rate. On or off with a reason, as now.
  - "Test tools": the load test, feed outage and drift injection, under one heading with one line saying they are for testing the monitoring.
  - "Reset": same confirmation, reworded to "Clears all patients, scores, reviews and outcomes. Users, settings and the audit log are kept."
- Permissions do not change: the tab needs `sim.control`, which only the admin has.
- The old `/simulation` address redirects to `/admin?tab=data`.

### 10. Screen guide for the submission

New `docs/Screen_Guide.md`. One short section per screen, nurse first, then admin: who uses it, what it is for, its headings and tags, and what each action does. Plain enough to paste into the submission. It may say the patients and the hospital are fictional, since it is a team document.

### 11. Tests

- Backend and front-end tests that check removed wording are updated to the new wording.
- New tests:
  - The date formatter, front end and backend, for Day 0, Day 60, today and yesterday.
  - No text shown to people from `/api/meta/status`, the patient summary, the follow-up plan, the audit log or settings history contains the words simulated, simulation, stand-in, demo or fictional. Field names are not checked.
  - Engine reviews fall between 07:00 and 19:00.
  - Engine calls fall between 08:00 and 18:00.
  - `/simulation` redirects to the Admin console Data tab.
- All existing tests pass.

### 12. Check in the browser

Walk every screen as Priya and as Daniel at the live starting point. Search each page's text for the banned words. Screenshot the main nurse screens.

## Left to the builder

- Exact card layout and spacing on the nurse overview, within the existing look (forest sidebar, DM Sans, sage tones).
- Wording of short helper lines not listed here, following the owner's style: plain, no em dashes, no semicolons, no invented facts.
- Which internal names (file names, API paths such as `/api/sim`) change. API paths may stay as they are, since nobody sees them.
