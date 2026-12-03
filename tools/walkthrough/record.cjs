// Records a walkthrough of CarePath in a hidden browser. Run: node record.cjs [--shots]
const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");
const PW = JSON.parse(fs.readFileSync(ROOT + "/backend/app/seed_accounts.json", "utf8")).demo_password;
const BASE = "http://127.0.0.1:8000";
const OUT = __dirname;
const FRAMES = path.join(OUT, "frames");
const SHOTS = process.argv.includes("--shots");
const OVERLAY = fs.readFileSync(path.join(OUT, "overlay.js"), "utf8");

let page, cdp, frames = [], cur = { x: 960, y: 600 }, shotN = 0;
const t0 = Date.now();
const log = (m) => console.log(((Date.now() - t0) / 1000).toFixed(1).padStart(6) + "s  " + m);
const wait = (ms) => page.waitForTimeout(ms);

async function rec(fn, ...args) {
  await page.evaluate(OVERLAY);
  return page.evaluate(([f, a]) => window.__rec[f](...a), [fn, args]);
}
async function shot(name) {
  if (!SHOTS) return;
  await page.screenshot({ path: path.join(OUT, "shots", String(++shotN).padStart(2, "0") + "-" + name + ".png") });
}

async function moveTo(target, opts = {}) {
  const loc = typeof target === "string" ? page.locator(target) : target;
  await loc.first().waitFor({ state: "visible", timeout: 15000 });
  if (opts.scroll !== false) await smoothInto(loc.first());
  const b = await loc.first().boundingBox();
  const x = Math.round(b.x + (opts.dx ?? b.width / 2)), y = Math.round(b.y + (opts.dy ?? b.height / 2));
  const dist = Math.hypot(x - cur.x, y - cur.y);
  const ms = Math.round(Math.min(1100, Math.max(350, dist * 0.9)));
  await rec("move", x, y, ms);
  await page.mouse.move(x, y, { steps: 8 });
  await wait(ms + 60);
  cur = { x, y };
  return { x, y };
}
async function click(target, opts = {}) {
  const p = await moveTo(target, opts);
  await wait(opts.pause ?? 180);
  await rec("ripple", p.x, p.y);
  await page.mouse.click(p.x, p.y);
  await wait(opts.after ?? 450);
}
async function type(target, text, opts = {}) {
  await click(target, { after: 200 });
  if (opts.clear) { await page.keyboard.press("Control+A"); await page.keyboard.press("Backspace"); }
  await page.keyboard.type(text, { delay: opts.delay ?? 45 });
  await wait(300);
}
async function choose(target, value) {
  // Native drop-down lists do not draw in a captured page, so point at the field and set it
  await click(target, { after: 250 });
  await page.keyboard.press("Escape").catch(() => {});
  await (typeof target === "string" ? page.locator(target) : target).first().selectOption(value);
  await wait(550);
}
async function smoothInto(loc) {
  const inView = await loc.evaluate((e) => {
    const r = e.getBoundingClientRect();
    return r.top >= 70 && r.bottom <= window.innerHeight - 150;
  });
  if (inView) return;
  await loc.evaluate((e) => e.scrollIntoView({ behavior: "smooth", block: "center" }));
  await wait(900);
}
async function scrollBy(selector, dy, ms = 1200) {
  await page.evaluate(([s, d]) => {
    const e = s ? document.querySelector(s) : document.scrollingElement;
    (e || document.scrollingElement).scrollBy({ top: d, behavior: "smooth" });
  }, [selector, dy]);
  await wait(ms);
}
async function ring(target) {
  const b = await page.locator(target).first().boundingBox();
  await rec("ring", b.x, b.y, b.width, b.height);
}
async function caption(t, s, hold = 0, left) { await rec("caption", t, s, left); await shot(t.replace(/[^a-z]+/gi, "_")); if (hold) await wait(hold); }
const hideCaption = () => rec("hideCaption");
const hideRing = () => rec("hideRing");

async function card(k, t, s, ms, logo = false) {
  await rec("card", k, t, s, logo);
  await wait(700);
  await shot("card");
  await wait(ms);
  await rec("hideCard");
  await wait(650);
}

async function signIn(user, name) {
  await page.getByLabel("Username").waitFor({ timeout: 15000 });
  await wait(500);
  await rec("mount");
  await caption("Signing in", `${name} signs in with a hospital username and password. What each person sees depends on their role.`, 0, "calc(44% + 48px)");
  await type(page.getByLabel("Username"), user, { delay: 70 });
  await type(page.getByLabel("Password"), PW, { delay: 35 });
  await click(page.getByRole("button", { name: "Sign in" }), { after: 300 });
  await page.locator('nav[aria-label="Main"]').waitFor({ timeout: 15000 });
  await hideCaption();
  await wait(1200);
}
async function signOut() {
  await click(page.locator('nav[aria-label="Main"] button').last(), { after: 500 });
  await click(page.getByRole("button", { name: "Sign out" }).or(page.getByRole("menuitem", { name: "Sign out" })), { after: 800 });
}

async function startScreencast() {
  fs.rmSync(FRAMES, { recursive: true, force: true });
  fs.mkdirSync(FRAMES, { recursive: true });
  cdp.on("Page.screencastFrame", async (f) => {
    const file = path.join(FRAMES, String(frames.length).padStart(6, "0") + ".jpg");
    fs.writeFileSync(file, Buffer.from(f.data, "base64"));
    frames.push({ file, t: f.metadata.timestamp });
    cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
}

async function story() {
  // ---------- Opening ----------
  await page.goto(BASE + "/login");
  await page.getByLabel("Username").waitFor();
  await rec("card", "", "CarePath", "Readmission risk for adults with diabetes leaving hospital. A walkthrough for the discharge nurse and the system administrator.", true);
  await wait(500);
  if (!SHOTS) await startScreencast();
  await wait(4200);
  await rec("card", "Part 1", "The discharge nurse", "Priya Raman reviews today's discharges at Cedar Valley Hospital, Medicine 4B, and plans the follow-up calls.");
  await wait(3600);
  await rec("hideCard");
  await wait(700);
  log("login nurse");

  // ---------- Nurse ----------
  await signIn("nurse1", "Priya Raman");
  log("nurse overview");
  await caption("Priya's shift page", "Reviews still to do today, calls assigned to her and any overdue calls. Below are the next patients to review.");
  await ring('section:has(h2:text("To do now")), [aria-labelledby]:has(h2:text("To do now"))').catch(() => {});
  await moveTo(page.getByText("Reviews to do today").first(), { scroll: false });
  await wait(2600);
  await hideRing();
  await scrollBy(null, 420, 1500);
  await moveTo(page.getByText("Next to review").first(), { scroll: false });
  await wait(1800);
  await scrollBy(null, -600, 900);

  log("worklist");
  await click(page.locator('nav[aria-label="Main"] a[href="/worklist"]'), { after: 1200 });
  await caption("Discharge overview", "Who is going home today, how many are in the High band, reviews done and follow-up call slots left.");
  await ring('main .grid:has-text("Discharging today")');
  await wait(3400);
  await hideRing();
  await caption("The discharge queue", "Pending reviews come first, ranked by score. Each row shows the band and the factor that moved the score most.");
  await click(page.getByRole("tab", { name: /^High/ }), { after: 1400 });
  await click(page.getByRole("tab", { name: /^All patients/ }), { after: 900 });

  log("patient");
  await click(page.getByRole("button", { name: "Show Samuel Pereira" }), { after: 900 });
  await caption("Patient discharge summary", "The band and score, why this patient ranks here, facts from the record and points to confirm before discharge.");
  const panel = page.locator('[aria-label="Patient discharge summary"]');
  await moveTo(panel.getByText("Why this patient ranks here"), { scroll: false });
  await wait(2200);
  await smoothInto(panel.getByText("From the record").first());
  await wait(2000);

  log("disagree");
  const disagree = panel.getByText("Disagree with score", { exact: true });
  await smoothInto(disagree);
  await click(disagree, { after: 700 });
  await caption("A reason is needed to disagree", "The nurse decides. If the nurse disagrees with the score, the review cannot be saved without a reason.");
  await moveTo(panel.getByRole("button", { name: /Save/ }).first());
  await wait(1700);
  await choose(panel.locator('select[id^="dr-"]'), "Patient already has a plan");
  await click(panel.getByRole("button", { name: /Save/ }).first(), { after: 1300 });

  log("next patient");
  const next = page.getByRole("button", { name: /Next patient to review/ }).or(page.getByRole("link", { name: /Next patient to review/ }));
  await caption("Arranging follow-up", "The next patient opens. The nurse sets the priority, the type of follow-up and who makes the call.");
  await click(next.first(), { after: 1100 });
  const panel2 = page.locator('[aria-label="Patient discharge summary"]');
  const arrange = panel2.getByText("Arrange follow-up", { exact: true });
  await smoothInto(arrange);
  await click(arrange, { after: 700 });
  await choose(panel2.locator('select[id^="prio-"]'), "High");
  await choose(panel2.locator('select[id^="fu-"]'), "Call within 48 hours");
  await choose(panel2.locator('select[id^="as-"]'), "Priya Raman");
  await click(panel2.getByRole("button", { name: /Save review and add to follow-up plan/ }), { after: 1200 });
  await caption("Saved to the plan", "The review is recorded and the call joins the follow-up plan. The count of reviews to do drops by one.");
  await ring('nav[aria-label="Main"] a[href="/worklist"]');
  await moveTo(page.locator('nav[aria-label="Main"] a[href="/worklist"]'), { scroll: false });
  await wait(2600);
  await hideRing();

  log("manual entry");
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  await wait(700);
  await click(page.getByRole("link", { name: "Enter a discharge by hand" }), { after: 1000 });
  await caption("Entering a discharge by hand", "For a patient with diabetes who is missing from the record feed. Only patients with diabetes can be scored.");
  await type(page.getByLabel("Full name"), "Margaret Okafor", { delay: 55 });
  await type(page.getByLabel("MRN"), "CV-5520417", { delay: 55 });
  await choose(page.getByLabel("Age band"), "80 to 89");
  await type(page.getByLabel("Inpatient stays in the past year"), "4", { clear: true });
  await type(page.getByLabel("Emergency visits in the past year"), "2", { clear: true });
  await smoothInto(page.getByText("The patient has a diagnosis of diabetes in their record."));
  await click(page.getByText("The patient has a diagnosis of diabetes in their record."), { after: 400 });
  await click(page.getByText("I have checked these details against the patient's record."), { after: 400 });
  await click(page.getByRole("button", { name: "Score and add to queue" }), { after: 1800 });
  await caption("Scored straight away", "The patient joins the queue with a band, a score and the reasons, tagged as entered by hand.");
  await moveTo(page.locator('[aria-label="Patient discharge summary"]').getByText("Why this patient ranks here"), { scroll: false }).catch(() => {});
  await wait(3000);

  log("follow-ups");
  await click(page.locator('nav[aria-label="Main"] a[href="/follow-ups"]'), { after: 1200 });
  await caption("Follow-up plan", "The call list for the unit. Each call has a priority, a type and the person who makes it.");
  await wait(1800);
  await click(page.getByRole("tab", { name: /^Assigned to me/ }), { after: 1100 });
  await caption("Logging a call", "No answer keeps the call open and records the attempt. Reaching the patient marks the follow-up done.");
  await click(page.getByRole("button", { name: "Log call" }).first(), { after: 700 });
  await click(page.getByText("No answer", { exact: true }), { after: 400 });
  await click(page.getByRole("button", { name: "Save attempt" }), { after: 1400 });
  await click(page.getByRole("button", { name: "Log call" }).first(), { after: 700 });
  await click(page.getByText("Reached the patient", { exact: true }), { after: 400 });
  await click(page.getByRole("button", { name: "Mark follow-up done" }), { after: 1500 });

  log("concern");
  await click(page.getByRole("button", { name: "Report a concern" }).first(), { after: 800 });
  await caption("Reporting a concern", "Any nurse can raise a concern. A patient safety concern opens a Critical incident for the administrator.");
  const dlg = page.getByRole("dialog");
  await choose(dlg.locator("select").first(), "safety");
  await type(dlg.locator("textarea").first(), "Two patients on the queue show a discharge destination that does not match their chart.", { delay: 28 });
  await click(dlg.getByRole("button", { name: "Send" }), { after: 1600 });
  await click(dlg.getByRole("button", { name: "Close" }), { after: 600 }).catch(() => {});
  await hideCaption();
  await signOut();

  // ---------- Admin ----------
  await rec("card", "Part 2", "The system administrator", "Daniel Brooks watches the model, handles incidents and controls the settings for every site.");
  await wait(3600);
  await rec("hideCard");
  await wait(600);
  log("login admin");
  await signIn("admin", "Daniel Brooks");
  await caption("Administrator overview", "What needs attention, model health beside the test-set baseline, and the units at each site.");
  await ring('main section:has(h2:text("Needs attention"))').catch(() => {});
  await wait(3000);
  await hideRing();
  await scrollBy(null, 520, 1500);
  await wait(1200);
  await scrollBy(null, -800, 900);

  log("incidents");
  await click(page.locator('nav[aria-label="Main"] a[href="/incidents"]'), { after: 1200 });
  await caption("A Critical incident", "The patient safety concern opened a Critical incident. The score display on the unit must be paused within one hour.");
  await wait(2600);
  await click(page.getByRole("button", { name: "Pause scores" }).first(), { after: 800 });
  const pd = page.getByRole("dialog");
  await type(pd.locator("input").first(), "Checking the discharge destinations reported on Medicine 4B", { delay: 26 });
  await click(pd.getByRole("button", { name: "Pause now" }), { after: 1800 });
  await caption("Scores paused", "Medicine 4B now shows the pause with its reason. The incident records that the display was paused within the hour.");
  await wait(3000);

  log("monitoring");
  await click(page.locator('nav[aria-label="Main"] a[href="/monitoring"]'), { after: 1400 });
  await caption("Monitoring", "Each measure uses only the outcomes that have arrived, with its 95% range and the test-set baseline beside it.");
  await wait(2200);
  await scrollBy(null, 520, 1600);
  await wait(1400);

  log("fairness");
  await click(page.locator('nav[aria-label="Main"] a[href="/fairness"]'), { after: 1400 });
  await caption("Fairness", "Recall and the share flagged for each group, so a gap between groups is seen early.");
  await wait(2400);
  await scrollBy(null, 400, 1400);
  await wait(800);

  log("admin console");
  await click(page.locator('nav[aria-label="Main"] a[href="/admin"]'), { after: 1400 });
  await caption("The decision weight", "Moving the weight shows how recall, precision and the share flagged would change on the test set, before anything is applied.");
  const slider = page.getByRole("slider", { name: "Weight" });
  const sb = await slider.boundingBox();
  await moveTo(slider, { dx: sb.width * 0.5 });
  await slider.focus();
  for (let i = 0; i < 3; i++) { await page.keyboard.press("ArrowRight"); await wait(750); }
  await ring('main section:has(h2:text("Test-set results at the weight shown")), main div:has(> h2:text("Test-set results at the weight shown"))').catch(() => {});
  await wait(2600);
  await hideRing();
  for (let i = 0; i < 3; i++) { await page.keyboard.press("ArrowLeft"); await wait(350); }
  await wait(800);

  log("audit");
  await click(page.locator('nav[aria-label="Main"] a[href="/audit"]'), { after: 1400 });
  await caption("Audit log", "Every step in this walkthrough is recorded as a plain sentence with the time, the person and their role.");
  await wait(3600);

  log("reports");
  await click(page.locator('nav[aria-label="Main"] a[href="/reports"]'), { after: 1400 });
  await caption("Reports", "A performance report and a usage report for the project team, ready to download or print.");
  await wait(2800);
  await hideCaption();
  await signOut();

  // ---------- Back on the ward ----------
  log("nurse again");
  await signIn("nurse1", "Priya Raman");
  await click(page.locator('nav[aria-label="Main"] a[href="/worklist"]'), { after: 1400 });
  await caption("Back on the ward", "Priya now sees that the scores are paused and why. Patients still get the usual discharge care while the scores are hidden.");
  await wait(4200);
  await hideCaption();
  await wait(400);
  await rec("card", "", "CarePath", "The score ranks patients for review. The nurse decides the follow-up.", true);
  await wait(4500);
}

async function build() {
  const list = [];
  for (let i = 0; i < frames.length; i++) {
    const d = i + 1 < frames.length ? frames[i + 1].t - frames[i].t : 4.5; // the end card is still, so hold it
    list.push(`file '${frames[i].file.replace(/\\/g, "/")}'`, `duration ${Math.max(d, 0.001).toFixed(4)}`);
  }
  list.push(`file '${frames[frames.length - 1].file.replace(/\\/g, "/")}'`);
  fs.writeFileSync(path.join(OUT, "frames.txt"), list.join("\n"));
  const total = frames[frames.length - 1].t - frames[0].t;
  log(`frames ${frames.length}, length ${total.toFixed(1)}s`);
}

(async () => {
  if (SHOTS) { fs.rmSync(path.join(OUT, "shots"), { recursive: true, force: true }); fs.mkdirSync(path.join(OUT, "shots"), { recursive: true }); }
  const browser = await chromium.launch({ args: ["--force-color-profile=srgb", "--hide-scrollbars"] });
  const ctx = await browser.newContext({ viewport: { width: 1536, height: 864 }, deviceScaleFactor: 1.25 });
  await ctx.addInitScript(OVERLAY);
  page = await ctx.newPage();
  cdp = await ctx.newCDPSession(page);
  // Start from the live point: Wed 2 Dec 2026, 14:00
  const api = ctx.request;
  await api.post(BASE + "/api/auth/logout");
  let r = await api.post(BASE + "/api/auth/login", { data: { username: "admin", password: PW } });
  if (!r.ok()) throw new Error("admin login " + r.status());
  r = await api.post(BASE + "/api/sim/scenarios/live");
  if (!r.ok()) throw new Error("live point " + r.status());
  await api.post(BASE + "/api/auth/logout");
  log("live point loaded");
  try {
    await story();
  } catch (e) {
    await page.screenshot({ path: path.join(OUT, "fail.png") }).catch(() => {});
    console.error("FAILED:", e.message.split("\n").slice(0, 6).join("\n"));
    process.exitCode = 1;
  }
  if (!SHOTS) { await cdp.send("Page.stopScreencast").catch(() => {}); await wait(300); await build(); }
  await browser.close();
})();
