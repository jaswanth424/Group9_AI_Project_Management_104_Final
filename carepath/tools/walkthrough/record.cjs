// Records a walkthrough of CarePath in a hidden browser. Run: node record.cjs [--shots]
// Each scene in scenes.json lasts at least as long as its narration (durations.json, from tts.py)
// and long enough to read its caption. Scene start times go to cues.json for the voice-over.
const { chromium } = require("playwright-core");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");
const PW = JSON.parse(fs.readFileSync(ROOT + "/backend/app/seed_accounts.json", "utf8")).demo_password;
const BASE = "http://127.0.0.1:8000";
const OUT = __dirname;
const SHOTS = process.argv.includes("--shots");
const CLEAN = process.argv.includes("--clean"); // no captions: same pacing, for a presenter to talk over
const FRAMES_DIR = CLEAN ? "frames-clean" : "frames";
const FRAMES = path.join(OUT, FRAMES_DIR);
const OVERLAY = fs.readFileSync(path.join(OUT, "overlay.js"), "utf8");
const SCENES = Object.fromEntries(JSON.parse(fs.readFileSync(path.join(OUT, "scenes.json"), "utf8")).scenes.map((s) => [s.id, s]));
const DUR = fs.existsSync(path.join(OUT, "durations.json")) ? JSON.parse(fs.readFileSync(path.join(OUT, "durations.json"), "utf8")) : {};

let page, cdp, frames = [], cues = [], scene = null, captionOn = false, cur = { x: 960, y: 600 }, shotN = 0;
const t0 = Date.now();
const nowS = () => Date.now() / 1000;
const log = (m) => console.log(((Date.now() - t0) / 1000).toFixed(1).padStart(6) + "s  " + m);
const wait = (ms) => page.waitForTimeout(ms);
const untilT = async (t) => { const ms = (t - nowS()) * 1000; if (ms > 0) await wait(ms); };

async function rec(fn, ...args) {
  await page.evaluate(OVERLAY);
  return page.evaluate(([f, a]) => window.__rec[f](...a), [fn, args]);
}
async function shot(name) {
  if (!SHOTS) return;
  await page.screenshot({ path: path.join(OUT, "shots", String(++shotN).padStart(2, "0") + "-" + name + ".png") });
}

// ---------- Scenes and pacing ----------
function dwellFor(s) {
  const narr = DUR[s.id] ?? 0;
  if (s.card) return Math.max(narr + 1.2, 4.5);
  const words = (s.title + " " + s.body).split(/\s+/).length;
  const read = 1.2 + words / 3.3; // about 200 words a minute, an easy pace while watching
  return Math.max(narr + 1.0, read);
}
async function begin(id) {
  if (scene) await untilT(scene.start + scene.dwell);
  const s = SCENES[id];
  if (!s) throw new Error("no scene " + id);
  if (!s.card && !CLEAN) {
    if (captionOn) { await rec("hideCaption"); await wait(320); }
    await rec("caption", s.title, s.body, id.startsWith("login") ? "calc(44% + 48px)" : undefined);
    captionOn = true;
  }
  scene = { id, start: nowS(), dwell: dwellFor(s) };
  cues.push({ id, t: scene.start });
  log(`scene ${id} (${scene.dwell.toFixed(1)}s)`);
  await shot(id);
}
const at = (frac) => untilT(scene.start + frac * scene.dwell);
const finish = () => untilT(scene.start + scene.dwell);
async function hideCaption() { if (captionOn) { await rec("hideCaption"); captionOn = false; await wait(350); } }
async function cardScene(id, k, t, s, logo = false) {
  await begin(id);
  await rec("card", k, t, s, logo);
}

// ---------- Cursor and input ----------
async function moveTo(target, opts = {}) {
  const loc = (typeof target === "string" ? page.locator(target) : target).first();
  await loc.waitFor({ state: "visible", timeout: 15000 });
  if (opts.scroll !== false) await smoothInto(loc);
  const b = await loc.boundingBox();
  const x = Math.round(b.x + (opts.dx ?? b.width / 2)), y = Math.round(b.y + (opts.dy ?? b.height / 2));
  const ms = Math.round(Math.min(1100, Math.max(380, Math.hypot(x - cur.x, y - cur.y) * 0.9)));
  await rec("move", x, y, ms);
  await page.mouse.move(x, y, { steps: 8 });
  await wait(ms + 60);
  cur = { x, y };
  return { x, y };
}
async function click(target, opts = {}) {
  const p = await moveTo(target, opts);
  await wait(opts.pause ?? 200);
  await rec("ripple", p.x, p.y);
  await page.mouse.click(p.x, p.y);
  await wait(opts.after ?? 450);
}
async function type(target, text, opts = {}) {
  await click(target, { after: 200 });
  if (opts.clear) { await page.keyboard.press("Control+A"); await page.keyboard.press("Backspace"); }
  await page.keyboard.type(text, { delay: opts.delay ?? 45 });
  await wait(250);
}
async function choose(target, value) {
  // Native drop-down lists do not draw in a captured page, so point at the field and set it
  const loc = (typeof target === "string" ? page.locator(target) : target).first();
  await click(loc, { after: 250 });
  await page.keyboard.press("Escape").catch(() => {});
  await loc.selectOption(value);
  await wait(500);
}
async function smoothInto(loc) {
  const inView = await loc.evaluate((e) => { const r = e.getBoundingClientRect(); return r.top >= 70 && r.bottom <= window.innerHeight - 170; });
  if (inView) return;
  await loc.evaluate((e) => e.scrollIntoView({ behavior: "smooth", block: "center" }));
  await wait(950);
}
async function scrollBy(dy, ms = 1300) {
  await page.evaluate((d) => window.scrollBy({ top: d, behavior: "smooth" }), dy);
  await wait(ms);
}
async function ring(target) {
  const b = await (typeof target === "string" ? page.locator(target) : target).first().boundingBox();
  await rec("ring", b.x, b.y, b.width, b.height);
}
const hideRing = () => rec("hideRing");
const nav = (href) => page.locator(`nav[aria-label="Main"] a[href="${href}"]`);

async function signIn(user, id) {
  await page.getByLabel("Username").waitFor({ timeout: 15000 });
  await rec("mount");
  await begin(id);
  await type(page.getByLabel("Username"), user, { delay: 75 });
  await type(page.getByLabel("Password"), PW, { delay: 35 });
  await at(0.7);
  await click(page.getByRole("button", { name: "Sign in" }), { after: 300 });
  await nav("/").first().waitFor({ timeout: 15000 });
  await wait(700);
}
async function signOut() {
  await click(page.locator('nav[aria-label="Main"] button').last(), { after: 500 });
  await click(page.getByRole("button", { name: "Sign out" }).or(page.getByRole("menuitem", { name: "Sign out" })), { after: 800 });
  await page.getByLabel("Username").waitFor({ timeout: 15000 });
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
  await wait(400);
}

async function story() {
  // ---------- Opening ----------
  await page.goto(BASE + "/login");
  await page.getByLabel("Username").waitFor();
  await rec("card", "", "CarePath", "Readmission risk for adults with diabetes leaving hospital. A walkthrough for the discharge nurse and the system administrator.", true);
  await wait(800);
  if (!SHOTS) await startScreencast();
  await begin("intro");
  await cardScene("part1", "Part 1", "The discharge nurse", "Priya Raman reviews today's discharges at Cedar Valley Hospital, Medicine 4B, and plans the follow-up calls.");
  await finish();
  await rec("hideCard");
  await wait(700);

  // ---------- Nurse ----------
  await signIn("nurse1", "login1");

  await begin("home");
  await ring('section:has(h2:text("To do now"))').catch(() => {});
  await moveTo(page.getByText("Reviews to do today").first(), { scroll: false });
  await at(0.55);
  await hideRing();
  await scrollBy(420);
  await moveTo(page.getByText("Next to review").first(), { scroll: false });
  await at(0.92);
  await scrollBy(-600, 900);

  await click(nav("/worklist"), { after: 900 });
  await begin("worklist");
  await ring('main .grid:has-text("Discharging today")');
  await at(0.9);
  await hideRing();

  await begin("queue");
  await at(0.4);
  await click(page.getByRole("tab", { name: /^High/ }), { after: 600 });
  await at(0.8);
  await click(page.getByRole("tab", { name: /^All patients/ }), { after: 400 });

  await click(page.getByRole("button", { name: "Show Samuel Pereira" }), { after: 700 });
  const panel = page.locator('[aria-label="Patient discharge summary"]');
  await begin("patient");
  await at(0.5);
  await moveTo(panel.getByText("Why this patient ranks here"), { scroll: false });
  await at(0.75);
  await smoothInto(panel.getByText("Confirm before discharge").first());
  await moveTo(panel.getByText("Confirm before discharge").first(), { scroll: false });

  const disagree = panel.getByText("Disagree with score", { exact: true });
  await begin("disagree");
  await smoothInto(disagree);
  await click(disagree, { after: 500 });
  await at(0.4);
  await moveTo(panel.getByRole("button", { name: /Save/ }).first());
  await at(0.62);
  await choose(panel.locator('select[id^="dr-"]'), "Patient already has a plan");
  await at(0.85);
  await click(panel.getByRole("button", { name: /Save/ }).first(), { after: 900 });

  const next = page.getByRole("button", { name: /Next patient to review/ }).or(page.getByRole("link", { name: /Next patient to review/ }));
  await next.first().waitFor();
  await begin("arrange");
  await click(next.first(), { after: 900 });
  const arrange = panel.getByText("Arrange follow-up", { exact: true });
  await smoothInto(arrange);
  await at(0.3);
  await click(arrange, { after: 500 });
  await at(0.45);
  await choose(panel.locator('select[id^="prio-"]'), "High");
  await at(0.62);
  await choose(panel.locator('select[id^="fu-"]'), "Call within 48 hours");
  await at(0.8);
  await choose(panel.locator('select[id^="as-"]'), "Priya Raman");
  await finish();
  await click(panel.getByRole("button", { name: /Save review and add to follow-up plan/ }), { after: 700 });

  await begin("saved");
  await ring(nav("/worklist"));
  await moveTo(nav("/worklist"), { scroll: false });
  await at(0.9);
  await hideRing();

  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  await wait(800);
  await click(page.getByRole("link", { name: "Enter a discharge by hand" }), { after: 900 });
  await begin("manual");
  await type(page.getByLabel("Full name"), "Margaret Okafor", { delay: 50 });
  await type(page.getByLabel("MRN"), "CV-5520417", { delay: 50 });
  await choose(page.getByLabel("Age band"), "80 to 89");
  await type(page.getByLabel("Inpatient stays in the past year"), "4", { clear: true });
  await at(0.62);
  const dia = page.getByText("The patient has a diagnosis of diabetes in their record.");
  await smoothInto(dia);
  await click(dia, { after: 400 });
  await at(0.85);
  await click(page.getByText("I have checked these details against the patient's record."), { after: 400 });
  await finish();
  await click(page.getByRole("button", { name: "Score and add to queue" }), { after: 300 });
  await panel.getByText("Entered by hand").first().waitFor({ timeout: 15000 });
  await wait(600);

  await begin("scored");
  await moveTo(panel.getByText("Entered by hand").first(), { scroll: false });

  await click(nav("/follow-ups"), { after: 900 });
  await begin("followups");
  await at(0.65);
  await click(page.getByRole("tab", { name: /^Assigned to me/ }), { after: 600 });

  await begin("calls");
  await click(page.getByRole("button", { name: "Log call" }).first(), { after: 600 });
  await click(page.getByText("No answer", { exact: true }), { after: 300 });
  await at(0.38);
  await click(page.getByRole("button", { name: "Save attempt" }), { after: 900 });
  await click(page.getByRole("button", { name: "Log call" }).first(), { after: 600 });
  await click(page.getByText("Reached the patient", { exact: true }), { after: 300 });
  await at(0.85);
  await click(page.getByRole("button", { name: "Mark follow-up done" }), { after: 900 });

  await click(page.getByRole("button", { name: "Report a concern" }).first(), { after: 700 });
  await begin("concern");
  const dlg = page.getByRole("dialog");
  await choose(dlg.locator("select").first(), "safety");
  await type(dlg.locator("textarea").first(), "Two patients on the queue show a discharge destination that does not match their chart.", { delay: 22 });
  await at(0.88);
  await click(dlg.getByRole("button", { name: "Send" }), { after: 1300 });
  await click(dlg.getByRole("button", { name: "Close" }), { after: 500 }).catch(() => {});
  await finish();
  await hideCaption();
  await signOut();

  // ---------- Admin ----------
  await cardScene("part2", "Part 2", "The system administrator", "Daniel Brooks looks after the model, handles incidents and controls the settings for every site.");
  await finish();
  await rec("hideCard");
  await wait(700);
  await signIn("admin", "login2");

  await begin("adminhome");
  await ring('main section:has(h2:text("Needs attention"))').catch(() => {});
  await at(0.4);
  await hideRing();
  await scrollBy(520);
  await at(0.9);
  await scrollBy(-800, 900);

  await click(nav("/incidents"), { after: 900 });
  await begin("incident");
  await at(0.3);
  await moveTo(page.getByText("Critical concern: Patient safety").first());
  await at(0.8);
  await click(page.getByRole("button", { name: "Pause scores" }).first(), { after: 600 });

  await begin("paused");
  const pd = page.getByRole("dialog");
  await type(pd.locator("input").first(), "Checking the discharge destinations reported on Medicine 4B", { delay: 24 });
  await at(0.55);
  await click(pd.getByRole("button", { name: "Pause now" }), { after: 900 });
  await moveTo(page.getByText(/Display paused/).first(), { scroll: false }).catch(() => {});

  await click(nav("/monitoring"), { after: 1100 });
  await begin("monitoring");
  await at(0.5);
  await scrollBy(520, 1600);

  await click(nav("/fairness"), { after: 1100 });
  await begin("fairness");
  await at(0.5);
  await scrollBy(400, 1400);

  await click(nav("/admin"), { after: 1100 });
  await begin("weight");
  const slider = page.getByRole("slider", { name: "Weight" });
  const sb = await slider.boundingBox();
  await at(0.15);
  await moveTo(slider, { dx: sb.width * 0.17 });
  await slider.focus();
  for (const f of [0.3, 0.38, 0.46]) { await at(f); await page.keyboard.press("ArrowRight"); }
  await ring('main section:has(h2:text("Test-set results at the weight shown"))').catch(() => {});
  await at(0.82);
  await hideRing();
  for (let i = 0; i < 3; i++) { await page.keyboard.press("ArrowLeft"); await wait(350); }

  await click(nav("/audit"), { after: 1100 });
  await begin("audit");
  await at(0.5);
  await scrollBy(300, 1200);

  await finish();
  await hideCaption();
  await signOut();

  // ---------- Back on the ward ----------
  await signIn("nurse1", "login3");
  await click(nav("/worklist"), { after: 900 });
  await begin("ward");
  await moveTo(page.getByText(/Score display paused at/).first(), { scroll: false }).catch(() => {});
  await finish();
  await hideCaption();
  await cardScene("outro", "", "CarePath", "The score ranks patients for review. The nurse decides the follow-up.", true);
  await finish();
  await wait(600);
}

async function build() {
  const list = [];
  const end = nowS();
  for (let i = 0; i < frames.length; i++) {
    const d = i + 1 < frames.length ? frames[i + 1].t - frames[i].t : Math.max(end - frames[i].t, 1);
    list.push(`file '${frames[i].file.replace(/\\/g, "/")}'`, `duration ${Math.max(d, 0.001).toFixed(4)}`);
  }
  list.push(`file '${frames[frames.length - 1].file.replace(/\\/g, "/")}'`);
  fs.writeFileSync(path.join(OUT, CLEAN ? "frames-clean.txt" : "frames.txt"), list.join("\n"));
  const start = frames[0].t;
  if (!CLEAN) fs.writeFileSync(path.join(OUT, "cues.json"), JSON.stringify(cues.map((c) => ({ id: c.id, at: +(c.t - start).toFixed(3) })), null, 1));
  log(`frames ${frames.length}, length ${(end - start).toFixed(1)}s`);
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
  if (!SHOTS && frames.length) { await cdp.send("Page.stopScreencast").catch(() => {}); await build(); }
  await browser.close();
})();
