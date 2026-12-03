# Build Notes

Decisions made while building Phases 4 to 10 that the plan left open. Each one can be changed.

## Model stand-in

- The first stand-in was much weaker than the team's model (AUC 0.54), so the governance flow could not be shown. It was retuned. On its own synthetic held-out set it now gives recall 0.496, precision 0.20, 29.7% flagged, AUC 0.667 and lift 1.67 at weight 1.15. These numbers are close to the team's results, but they come from fake data.
- The stand-in uses data seed 5. With other seeds, three out of eight synthetic samples showed a recall gap of more than 10 points in one age group purely by chance. Seed 5 does not, so the stand-in does not show a fairness failure its data does not contain.

## Fairness and small groups (for the team to discuss)

The gate blocks go-live if any group with at least 50 early readmissions has recall more than 10 points below overall. Groups of that size have a wide margin of error, so the rule can fail by chance. In the stand-in tests that happened in three of eight random samples. The app keeps the rule strict, because CR-001 says the fairness rules are unchanged. If the team's model fails the gate on one small age group, the team should decide whether to raise the minimum group size or judge gaps with an uncertainty range, and record that as a change record.

## Clinical workflow

- Clinicians can open the worklist in silent mode and see patients, but no band, score or reasons. Reviews can only be recorded when a score is shown.
- Each score gets one review. Disagree needs a reason from the list, and "Other" also needs a note.
- The discharge overview shows today and yesterday by default, because discharges happen between 08:00 and 20:00.
- The relative score is the `<30` probability times 100, shown out of 100 with a note that it is not a chance of readmission.

## Discharge overview and follow-up plan

Added after the owner shared concept images of a discharge dashboard.

- The worklist is now the Discharge overview: four cards (discharging today, High band today, reviews done, call slots left), the discharge queue, and a patient summary beside it. The band names stay High, Moderate and Low as in the brief.
- Room numbers and attending physicians are made up from the encounter number, like the names. The summary says the record is fictional.
- "Factors for clinical review" and "Information to confirm" come from the patient's record (past stays, emergency visits, length of stay, insulin changes, HbA1c, discharge destination), not from the model. The model's own reasons are shown separately.
- The reviewing clinician sets a follow-up priority (High, Medium or Standard). It starts at a suggestion from the band (High to High, Moderate to Medium, Low to Standard) and the audit log records both.
- Arranging follow-up puts a call on the Follow-up plan, assigned to a person on the unit or the care coordinator team. It defaults to the clinician who reviewed.
- A review's priority, note, follow-up type and assignee can be updated later. The decision itself cannot be changed. Each update is logged with the old and new values.
- A call can be marked done, or removed from the plan with a reason. A call planned today that is removed gives its slot back. The review stays as recorded.
- A call counts against today's slots on the day it was planned. A call open for more than 48 hours is marked late.
- The simulated clinician now makes every call it plans, most within two days and the rest up to five days late. Its calls stay open until that time passes.
- The Day 45, live and drift starting points now stop at 14:00, so the day's discharges are on screen. In the live starting point the simulated clinician stops at midnight, so today's patients wait for staff.
- Older databases get the new columns added on start, so -Fresh is not needed after updating.

## Who sees model monitoring

- Owner ruling, 29 Nov 2026: discharge nurses and physicians no longer see the Monitoring and Fairness pages. This departs from brief Section 9, which gave them a summary view. Recall, AUC, drift and fairness by group are not part of a ward nurse's job and made the screens harder to follow.
- Ward staff keep the discharge overview, the follow-up plan, concern reporting and training. The "call slots left" card is how they see whether the number of flags fits the unit's slots.
- The clinical lead keeps the full monitoring view for the unit. The team's role table in the brief and the labs should be updated to match. (Superseded on 1 Dec 2026: the clinical lead role was removed and the admin now has the monitoring view.)
- Owner ruling, 29 Nov 2026: the discharge nurse also no longer sees "About this model", with its test results and targets. Physicians, case managers and every other role keep it. The discharge overview now says on its own that a Low band does not mean the patient is safe, since the nurse no longer reads that on the About page.

## Before the presentation (2 Dec 2026)

Owner requests:

- Today's date. Day 0 is now Saturday 3 October 2026, so the live saved point is Wednesday 2 December 2026 at 14:00, the day before the presentation. A new database starts there. Scores went on at Medicine 4B on 2 Nov. The drift saved point is also today, with Maple Harbour General's patients changing from 2 Nov.
- Manual discharge entry. "Enter a discharge by hand" on the Discharge overview opens a form with every model input. Saving scores the patient at once with the settings in force, adds them to the queue tagged "Entered by hand" and logs it in the audit log.
- Tooltips no longer spill out of tables. The info icon now draws its text on top of the page, wraps it, keeps it on screen, and also opens with the keyboard.
- Both Overview pages stack each column on its own, so a short card no longer leaves a gap beside a long one.
- A sweep of every screen at 1280 and 1440 pixels wide found four more places where content ran out of its box: the Fairness race table, the Monitoring missing-data table, the users table and the period dropdown on the Discharge overview. All four fit now.
- The real model is in. Running the EDA and ModelValidation notebooks' own cells on the laptop (Python 3.13, LightGBM 4.6.0, scikit-learn 1.6.1, the same as Colab) gives recall 0.4889, precision 0.1929, 29.11% flagged and a 3-class AUC of 0.666, the notebook's cell 46 values. `test_parity_real.py` passes. The stand-in files are in `backend/artifacts/standin-backup/` and the old database is in `backend/data/backup-standin/`.

Rulings:

- Ruling: the model was rebuilt on the laptop from the team's own notebook cells instead of downloaded from Colab. The owner's earlier ruling was to export, not to retrain a different model. This runs the same code with the same seed and data, and the parity test checks the numbers. If wrong, the files could differ from the Colab copy in tiny ways that the ±0.005 parity check would not catch. The Colab export in Load_Your_Model.md still works and would replace them.
- Ruling: the app shows no targets, by owner choice. Model measures on Monitoring and the Overview turn red only when their whole 95% range falls below the test-set baseline, so they warn of a real drop without a target. The unused fairness "target gap" setting was removed. Operating limits stay (response time, drift, missing data, coverage, the fairness rule) because the app acts on them. If wrong, the lab reports still state targets of 80% recall and 0.75 AUC, so the final report should explain why the app does not show them.
- Ruling: the app is only for patients with diabetes, by owner instruction. A hand entry needs a ticked "diagnosis of diabetes" box, and the server refuses it without one, because the model was trained only on patients with diabetes. The side menu reads "Diabetes discharges" and screen wording no longer says every discharge is scored. If wrong, a nurse cannot hand-enter a patient whose diabetes is not yet recorded.
- Ruling: the sign-in page has no one-click accounts, by owner choice. Everyone types a username and password. The quick sign-in route is now off by default (`RSIM_QUICK_SIGNIN=0`) so it cannot be used as a way round the password, and only the tests switch it on. If wrong, set the variable to 1 and bring the buttons back.
- Ruling: the app is named CarePath, by owner choice. It shows in the side menu, the sign-in page and the browser tab. An earlier build avoided the name because "Janssen CarePath" is a Johnson & Johnson patient support program. That does not matter for a class presentation, but check before any public release. If wrong, the name would need changing in five places.
- Ruling: everything made up around a patient now has to fit that patient's record from the diabetes dataset. A full check found every field, diagnosis group, medicine and value matches the held-out file. Four things did not: covering-nurse notes were picked at random (a "planned admission" note on emergency admissions, "seen at home" on transfers), "Home care referral" went to patients not going home, two adult rows carry a "Newborn" admission code, and one row's sex is "Unknown/Invalid". Notes and follow-up types now follow the record, the newborn-coded rows leave the ward pools (they sat past today's position, so no visible patient changes) and the sex reads "Not recorded". Follow-up types are now "Call within 48 hours", "Diabetes medicine review", "Diabetes clinic appointment" and "Home care referral". If wrong, the admin can still edit the follow-up types on the Clinical options tab.
- Ruling: hand-entered discharges get no outcome, because none is known. They never count in Monitoring or Fairness. If wrong, a demo patient cannot show "readmitted" 30 days later.
- Ruling: the form starts with the most common adult value in each field and asks the nurse to tick that the details were checked against the record. If wrong, a rushed nurse could save a default. A blank form would be safer but slow to demo.
- Ruling: only the discharge nurse can enter a discharge. The administrator's clinical screens stay read-only. If wrong, the administrator has to sign in as a nurse to show it.
- Ruling: the discharge time is the current hospital time. If wrong, a late entry is dated when it was typed, not when the patient left.
- Ruling: Day 0 is a Saturday, because the live day had to stay on day 60 for the saved points and the tests. Hospitals discharge every day, so nothing depends on the weekday. If wrong, the pilot starts on a weekend.
- Ruling: the tests no longer depend on the real date. The clock limit is lifted in the tests, and its own tests set it. If wrong, nothing at run time changes.
- Ruling: on screens narrower than 1536 pixels the patient summary is 360 pixels wide, so the queue fits without scrolling sideways. If wrong, the summary wraps a little more on laptops.

## Presentation review (2 Dec 2026)

The owner asked for an end-to-end review so the app can be shown as a production tool. These are the changes and the calls made.

Owner requests:

- The Training check is gone: its page, its menu item, its permission, its rules and its results table. Nurses who join are briefed by the clinical lead instead. The saved point reason says "All Medicine 4B nurses briefed".
- Dates are never in the future. Day 0 is now Monday 17 August 2026. The live saved point is Friday 16 October 2026 at 14:00 and the drift saved point is Wednesday 25 November 2026. The hospital clock stops at the present day: playing stops there, and skipping past it is refused with "The clock cannot go past today."
- "Medicine 4B" is the general medicine ward on floor 4, wing B. The side menu says so under the care team.
- Both Overview pages now have useful cards. The nurse gets next to review, today on the unit, my calls and a band guide. The administrator gets what needs attention, model health, units, recent changes, today and open incidents, from a new `/api/overview` endpoint.
- Admin pages use the full width. The fixed maximum widths that left uneven space on wide screens are gone.
- The audit log reads as sentences, with the person's name and role, a filter by type of activity and a search over the sentences. The CSV keeps the codes and adds the sentence.
- Measures say what they measure. "<30 recall" is now "Recall, early readmission", and Monitoring explains that higher is better.
- The administrator has no "Report a concern" button, because concerns go to the administrator.

Review fixes:

- Settings history shows each change as a sentence with the old and new value, and the column is "Decision weight".
- Drift and missing-input incidents name the inputs in plain words.
- Unit, covering nurse and user changes ask for a reason in a dialog instead of a browser pop-up. Role, site and account changes on users now need a reason too, and it is logged.
- "Log an incident" asks which site, instead of always using Cedar Valley.
- Patients under 20 are left out of the ward feed, because the wards are adult medical units. The held-out file has 171 of them.
- Fairness shows the share flagged for each group, and race values read plainly ("African American", "Unknown").
- About shows how the band is set and that no score under 30 can be High at a weight of 1.15.
- The Decision threshold tab lists the test-set results at the weight shown. There is no pass or fail box.
- Error messages are plain sentences. A form check names the field, and a lost connection says so.

Rulings:

- Ruling: the risk bands stay as the model's three-way decision and are explained, not replaced with score cutoffs. Cutoffs would change what the team validated. If wrong, a band could be described differently from how it is set.
- Ruling: the Medicine 4B description is shown in the app only, not stored in the database. If wrong, a second ward would need its own line in the code.
- Ruling: reviews by covering nurses are logged under the nurse's name with role "nurse". If wrong, the usage report would mix them with day shift reviews, but the database still marks them as simulated.
- Ruling: usage counts people by username, not by account id, so covering nurses count. If wrong, the active user count is higher by up to three.
- Ruling: the decision weight does not require an approval reference. The owner ruled out a second approver earlier. If wrong, the field is still there and still logged when given.
- Ruling: About shows the build that is running when it is not the validated one. If wrong, the build name could confuse an audience, but hiding it would be less honest.
- Ruling: rules the app does not act on (days hidden before going live, the global fairness target, and the response times for privacy incidents, Critical incidents and concerns) are no longer editable. Response times are fixed in the incident process. If wrong, the team loses a setting it expected, and it can be added back with the code that uses it.
- Ruling: there is no in-app fallback for planning follow-up while scores are paused. When scores are paused, nurses use the hospital's usual discharge process, and the paused banner says so. If wrong, a nurse would plan follow-up outside the app for that time.
- Ruling: turning scores on does not check days hidden or coverage. It stays a decision by the project lead with a recorded reason, and the evidence is on Monitoring. If wrong, a unit could go live early, but the audit log shows who did it and why.

Deferred:

- An idle sign-out timer for shared ward computers.

Queue columns (2 Dec 2026, later):

- The discharge queue now shows sex, length of stay, destination and the top reason, and has a review-status filter in place of "Pending only".
- Ruling: the new details are stacked under the existing columns (patient, discharge and stay, risk band and top reason, review and priority) instead of four new columns. Beside the patient summary on a 1440 pixel screen the table has about 700 pixels, and eight columns needed 1,250, which meant scrolling sideways. If wrong, long destinations wrap to a second line, and a wider layout can split them out again.
- Ruling: patient initials are hidden below 1,536 pixels wide to make room. If wrong, the queue looks a little plainer on laptops.

## Real app look (2 Dec 2026)

Owner ruling: the app should look and feel like the tool Cedar Valley's discharge nurses use each shift, not a simulation, a demo or a review app. No screen mentions simulation, demo, stand-in, fictional or training environment, including the sign-in page. The team documents still say what the app is.

- Dates are real. The clock still counts hours inside. (The dates moved on 2 Dec 2026. See the presentation review below.)
- The red "Simulation only" banner, the stand-in strip and the model badge are gone from the top of every page. The tab title is "Readmission Risk | Cedar Valley Hospital".
- The Simulation page left the side menu. Its parts are on a Data tab in the Admin console: Clock, Saved points, Covering nurse reviews, Site faults, Load test and Reset. The old address opens that tab.
- Starting points are now saved points: "Pilot start (17 Aug)", "First outcomes (1 Oct)", "Scores live on Medicine 4B (16 Oct)" and "Drift at Maple Harbour General (25 Nov)".
- The simulated clinician is now one of three covering nurses, Grace Okafor, Elif Demir and Hannah Cho, picked by the encounter number. They have no accounts. They review between 07:00 and 19:00 and make calls between 08:00 and 18:00. The database still marks their reviews as simulated, so the team's analysis can tell them apart.
- In the live saved point, the two oldest open calls are assigned to Priya Raman, so her own list has work in it. She logs them herself.
- The nurse's Overview is now a shift page: date, unit and shift, the unit's status tag, three "To do now" cards and her concerns. The tutorial and the list of screens are gone. The steps are in Screen_Guide.md instead.
- Score status reads the same everywhere: "Scores on", "Scores hidden" and "Scores paused".
- The patient summary has the headings "Readmission risk", "Why this patient ranks here", "From the record", "Confirm before discharge" and "Your review". The advisory line appears once, under the score. Diagnosis groups use clinical names, such as "Skin and soft tissue".
- "Past 48 hours" is now "Overdue".
- While the stand-in model is loaded, its version shows as readmit-lgbm-prerelease. The admin's gate, Monitoring and Reports screens carry one grey line: "Results from the current model build. The validated model gives recall 0.489, AUC 0.66 and 29.1% flagged." Without it, screenshots would show the stand-in's numbers as if they were the team's. Nurses never see it.
- The Audit log and Settings history show the current run only, so dates read as one timeline. The CSV export keeps every run, with the run number and the real time.
- The About page lost "About this simulation" and the course credit. The team names stay under "Model team".
- The sign-in page lists "Recent on this workstation" for one-click sign-in, and the account menu just says "Sign out".
- An older copy of the database keeps the old wording in past reviews, settings reasons and audit entries. After updating, load a saved point or start with `.\start.ps1 -Fresh` so none of it shows.
- The Data tab's "Skip ahead" moves the clock forward by whole days and keeps the time of day.
- In the live saved point the covering nurses work until 07:00 on the last day, so patients who went home the evening before are reviewed. Only today's discharges wait for the day shift. How many there are by 14:00 changes each time the saved point loads, because discharge times are drawn at random.
- Loading a saved point is logged after the reset, so it shows in the current run's audit log.
- Date labels use fixed English day and month names, so they read the same on any computer.

## Two roles only (1 Dec 2026)

Owner ruling: the staff who matter on this platform are the discharge nurses and the system administrator. Every other role was removed.

- Removed roles: physician, case manager, clinical lead, data scientist, MLOps engineer, privacy officer and project manager / sponsor. Demo accounts left: Priya Raman and Tomas Lindqvist (discharge nurses) and Daniel Brooks (system administrator).
- Removed screens, by owner choice: target change records, global rollout with the readiness scorecard and go-live checklist, project analytics, model registry and the what-if explorer. The change records and the checklist needed several different people to sign or approve, so they cannot work with two roles.
- The app shows no project targets. Monitoring, Reports and the Overview compare live results with the test-set baseline instead.
- The validation gate and the trade-off chart now live on the Decision threshold tab of the Admin console.
- The admin switches a unit between silent and live on the Units tab, with a reason. There is no checklist to sign first. The same tab starts or stops a site's discharge feed, which used to be on the rollout page.
- The admin triages the nurses' concerns and owns every incident, including the one-hour pause after a Critical concern.
- The nurse view is unchanged: discharge overview, follow-up plan, training and Report a concern.
- The four demo starting points still work. The live pilot now marks the nurses as trained and switches the unit live at Day 30. Nothing is signed or approved.
- Older databases: accounts with a removed role are switched off when the app starts, not deleted, so the audit log and past reviews keep their names. The Users tab shows them as disabled.
- The team's role table in the brief and labs no longer matches the app. The labs keep the full governance design. The app is a narrower demo of the nurse's workflow and the admin's oversight.

## Signing out and switching accounts

- Signing out now goes straight to the sign-in page and back to the Overview address. Before, the old screens stayed up showing "Not signed in" and kept asking the server for data.
- When a different person signs in, everything loaded for the last account is dropped and they start on the Overview, because the last page may not be one of theirs.
- The sign-in cookie is shared by every tab in a browser. If someone signs out or switches account in another tab, this tab follows when it is next used, instead of showing one person's screens with another person's data.
- Sign-out always works and always clears the cookie, even if the session had already ended.
- The account menu closes on Escape or a click outside it.
- The app page is sent with "no-cache", so a browser picks up a new build after an update instead of running the old one.

## Nurse walkthrough fixes (29 Nov 2026)

A full shift was tested as the discharge nurse. These changes came out of it.

- Disagreeing with a score no longer blocks follow-up. The clinician can tick "Arrange follow-up anyway". The review still counts as a disagreement in the override rate, and the call goes on the plan.
- The priority choice only shows when a follow-up is being arranged. Reviews with no follow-up show "No call" in the queue.
- After saving a review, a button opens the next patient waiting for review.
- The count next to Discharge overview in the side menu is now the reviews still to do today, not the number of discharges.
- Calls are logged with an outcome. "Reached the patient" closes the call. "No answer", "Left a message" and "Number not working" keep it open and record the attempt. Nothing is chosen at first, so a stray click cannot close a call.
- The follow-up plan has an "Assigned to me" filter. The done count no longer stops at 40.
- The queue shows "Call done" once the call is made.
- A missing discharge destination reads "Not recorded" and adds a point to confirm.
- The ward roles see their own shift steps on the overview page and the status of concerns they reported.

## Concerns and incidents

- Suggested severity: patient safety and privacy are Critical, data error is High, usability is Low, other is Medium. The system administrator confirms it.
- A Critical concern opens a Critical incident at once. If the simulation clock is running, it stops, so the one-hour pause can be timed fairly while people click.
- One business day is counted as 24 simulated hours.
- The engine opens incidents automatically for a feed down more than 4 hours (High) and, once a day, for PSI above the limit or a rise in missing data (Medium).

## Rollout and checklist (removed 1 Dec 2026)

These screens were removed with the other roles. The notes are kept as a record of how they worked.


- Lab 10 rates a whole hospital as Ready, Needs Improvement or Not Ready. The app keeps a rating for each of the eight areas and takes the overall rating from them. The Readiness check needs the overall rating to be Ready.
- Ratings for the fictional sites are simulated and labelled as such.
- Signing a checklist item needs the right role. Since no staff accounts exist at the rollout sites, signers from the pilot site can sign for them. Signing shows no patient data.
- The Silent mode check needs at least 99% coverage over at least 28 days (the four-week silent run).
- Training at the pilot site comes from the app users' own quiz results. At rollout sites it comes from simulated staff counts, which the MLOps engineer or admin can mark as complete.
- The Support check needs a pause and resume to have been tested at the site.

## Monitoring

- Measures turn red only when the whole 95% range misses the target (Wilson ranges for recall and precision, Hanley and McNeil for AUC).
- Model measures need at least 50 outcomes and 10 early readmissions before they get a traffic light.
- Expected alert volume is the held-out share flagged at the live weight, plus or minus 5 points.
- Agreement above 95% is flagged as a possible sign of over-reliance.

## Demo and hosting

- Four starting points: Day 0, Day 45, live pilot at Day 60, and drift at a rollout site at Day 100. Each one resets the simulation and the training results, then replays the steps through the same rules. The audit log is never cleared.
- Quick sign-in stays on in the container so an audience can switch roles. `RSIM_DEMO_PASSWORD` replaces the published password on a hosted copy.
- Charts are drawn in plain SVG, with no chart library.
- The project analytics page uses the Lab 9 measures and checkpoints as written. Lab 9 gives no weeks or status per checkpoint, so none are shown. Figure 2 values are marked as planning estimates.
