const { request } = require("playwright-core");
const fs = require("fs");
const PW = JSON.parse(fs.readFileSync(require("path").resolve(__dirname, "../../backend/app/seed_accounts.json"), "utf8")).demo_password;
(async () => {
  const api = await request.newContext({ baseURL: "http://127.0.0.1:8000" });
  await api.post("/api/auth/login", { data: { username: "admin", password: PW } });
  const r = await api.post("/api/sim/scenarios/live");
  const w = await (await api.get("/api/worklist")).json();
  const inc = await (await api.get("/api/incidents")).json().catch(() => null);
  console.log("live", r.status(), "unit", w.unit.mode, "rows", w.rows.length, "hand-entered", w.rows.filter((x) => x.manual).length);
  await api.post("/api/auth/logout");
})();
