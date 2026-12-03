// Drawn into every page during the recording: a cursor, click ripples, captions, title cards and a highlight ring.
(() => {
  if (window.__rec) return;
  const css = `
  #rec-layer, #rec-layer * { box-sizing: border-box; font-family: "DM Sans Variable", "DM Sans", "Segoe UI", system-ui, sans-serif; }
  #rec-layer { position: fixed; inset: 0; pointer-events: none; z-index: 2147483000; }
  #rec-cursor { position: absolute; left: 0; top: 0; width: 26px; height: 26px; will-change: transform;
    filter: drop-shadow(0 2px 3px rgba(0,0,0,.35)); z-index: 5; }
  .rec-ripple { position: absolute; width: 44px; height: 44px; margin: -22px 0 0 -22px; border-radius: 50%;
    border: 3px solid rgba(207,230,165,.95); background: rgba(19,58,48,.18); animation: rec-rip .55s ease-out forwards; z-index: 4; }
  @keyframes rec-rip { from { transform: scale(.35); opacity: 1 } to { transform: scale(1.35); opacity: 0 } }
  #rec-ring { position: absolute; border: 3px solid #cfe6a5; border-radius: 16px; box-shadow: 0 0 0 9999px rgba(15,48,40,.28);
    opacity: 0; transition: opacity .45s ease, left .6s cubic-bezier(.45,.05,.25,1), top .6s cubic-bezier(.45,.05,.25,1),
    width .6s cubic-bezier(.45,.05,.25,1), height .6s cubic-bezier(.45,.05,.25,1); z-index: 2; }
  #rec-cap { position: absolute; left: 288px; bottom: 30px; transform: translateY(18px); opacity: 0; max-width: 760px;
    background: rgba(15,48,40,.96); color: #fff; border-radius: 16px; padding: 16px 24px 17px 22px; border-left: 6px solid #cfe6a5;
    box-shadow: 0 18px 40px rgba(10,30,25,.35); transition: opacity .4s ease, transform .4s ease; z-index: 3; }
  #rec-cap.on { opacity: 1; transform: translateY(0); }
  #rec-cap b { display: block; font-size: 21px; font-weight: 650; letter-spacing: -.01em; }
  #rec-cap span { display: block; margin-top: 4px; font-size: 16.5px; line-height: 1.45; color: #d3e3d9; }
  #rec-card { position: absolute; inset: 0; background: #133a30; color: #fff; display: flex; flex-direction: column; justify-content: center;
    padding: 0 12%; opacity: 0; transition: opacity .6s ease; z-index: 6; }
  #rec-card.on { opacity: 1; }
  #rec-card .k { font-size: 18px; color: #cfe6a5; font-weight: 600; margin-bottom: 18px; }
  #rec-card .t { font-size: 64px; font-weight: 650; letter-spacing: -.025em; line-height: 1.05; }
  #rec-card .s { margin-top: 20px; font-size: 24px; line-height: 1.45; color: #c4d6cc; max-width: 900px; }
  #rec-card .logo { width: 64px; height: 64px; border-radius: 16px; background: #cfe6a5; display: flex; align-items: center; justify-content: center; margin-bottom: 30px; }
  `;
  const heart = `<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#133a30" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/><path d="M3.22 12H9.5l.5-1 2 4.5 2-7 1.5 3.5h5.27"/></svg>`;
  const arrow = `<svg width="26" height="26" viewBox="0 0 26 26"><path d="M3 2 L3 21 L8.2 16.4 L11.6 24 L15 22.5 L11.7 15 L18.6 15 Z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
  let pos = { x: 960, y: 540 };
  function mount() {
    if (document.getElementById("rec-layer")) return;
    const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
    const layer = document.createElement("div"); layer.id = "rec-layer";
    layer.innerHTML = `<div id="rec-ring"></div><div id="rec-cap"><b></b><span></span></div><div id="rec-card"></div><div id="rec-cursor">${arrow}</div>`;
    document.body.appendChild(layer);
    place(pos.x, pos.y, 0);
  }
  function el(id) { mount(); return document.getElementById(id); }
  function place(x, y, ms) {
    const c = document.getElementById("rec-cursor"); if (!c) return;
    c.style.transition = ms ? `transform ${ms}ms cubic-bezier(.45,.05,.25,1)` : "none";
    c.style.transform = `translate(${x - 3}px, ${y - 2}px)`;
    pos = { x, y };
  }
  window.__rec = {
    mount,
    move(x, y, ms) { mount(); place(x, y, ms); },
    ripple(x, y) { mount(); const r = document.createElement("div"); r.className = "rec-ripple"; r.style.left = x + "px"; r.style.top = y + "px";
      document.getElementById("rec-layer").appendChild(r); setTimeout(() => r.remove(), 700); },
    caption(t, s, left) { const c = el("rec-cap"); c.style.left = left || "288px"; c.querySelector("b").textContent = t; c.querySelector("span").textContent = s || "";
      c.querySelector("span").style.display = s ? "block" : "none"; c.classList.add("on"); },
    hideCaption() { el("rec-cap").classList.remove("on"); },
    card(k, t, s, logo) { const c = el("rec-card"); c.innerHTML = (logo ? `<div class="logo">${heart}</div>` : "") + (k ? `<div class="k">${k}</div>` : "") + `<div class="t">${t}</div>` + (s ? `<div class="s">${s}</div>` : "");
      c.classList.add("on"); },
    hideCard() { el("rec-card").classList.remove("on"); },
    ring(x, y, w, h) { const r = el("rec-ring"); const p = 8; r.style.left = (x - p) + "px"; r.style.top = (y - p) + "px"; r.style.width = (w + 2 * p) + "px"; r.style.height = (h + 2 * p) + "px"; r.style.opacity = 1; },
    hideRing() { el("rec-ring").style.opacity = 0; },
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
})();
