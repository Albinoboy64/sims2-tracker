/* The page side of tools/app_regress.py: added to index.html (or phone.html) only by that tool, never by the app.
   It stops the clock at a fixed moment (so "3 days ago" reads the same on every run), then opens every panel the
   record covers for every neighbourhood and sends back the text each one shows. __FIXED__, __HOODS__ and __MODE__
   are filled in by the tool. */
"use strict";
(() => {
  const FIXED = __FIXED__ * 1000, HOODS = __HOODS__, MODE = __MODE__;
  const RealDate = Date;
  class FixedDate extends RealDate {
    constructor(...a) { if (a.length) super(...a); else super(FIXED); }
    static now() { return FIXED; }
  }
  window.Date = FixedDate;
  const errors = [];
  addEventListener("error", e => errors.push(`${e.message} (line ${e.lineno})`));
  addEventListener("unhandledrejection", e => errors.push("unhandled: " + (e.reason && (e.reason.stack || e.reason))));
  window.confirm = () => true;
  try { localStorage.clear(); } catch {}

  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)];
  const norm = el => el ? el.textContent.replace(/\s+/g, " ").trim() : "";
  async function until(test, what, ms = 20000) {
    const end = RealDate.now() + ms;
    for (;;) {
      let v;
      try { v = test(); } catch { v = false; }
      if (v) return v;
      if (RealDate.now() > end) throw new Error("waited too long for " + what);
      await sleep(30);
    }
  }
  async function post(part, body) {
    await fetch("/__regress", {method: "POST", body: JSON.stringify({part, body})});
  }
  // Requests the page has made and not yet finished: some boxes (a household's Last turn and While you were away)
  // fill in quietly after a fetch, with no "Loading…" text to wait for.
  let pending = 0;
  const realFetch = window.fetch.bind(window);
  window.fetch = (...a) => { pending++; return realFetch(...a).finally(() => setTimeout(() => pending--, 0)); };
  const loading = () => pending > 0 || /Loading…|Reading…|Loading the|Working it out/.test(q("#dBody")?.textContent || "");
  async function settle() {
    await sleep(0);
    if (!loading()) { await sleep(0); if (!loading()) return; }
    try { await until(() => !loading(), "loading", 8000); } catch { errors.push("still loading: " + (panel && panel.kind)); }
    await sleep(0);
  }
  const SKIP_TAB = /3d|faces|looks/i;   // 3D views draw with WebGL: not part of this record (face_regress has them)
  async function panelText(p, out, key) {
    try { openPanel(p); } catch (e) { out[key] = "ERROR " + e.message; return; }
    await settle();
    const seen = new Set();
    for (let i = 0; i < 20; i++) {
      const tabs = qa("#dTabs .tab");
      const cur = tabs.find(t => t.getAttribute("aria-selected") === "true") || tabs[0];
      const name = cur ? cur.dataset.tab : "-";
      if (!seen.has(name)) {
        if (!seen.size) out[`${key}/head`] = norm(q("#dHead"));   // the panel's heading, once (it's the same on every tab)
        seen.add(name);
        q("#todayCrash")?.remove();   // (from this PC's own crash files, not the saves, and filled in late)
        if (!SKIP_TAB.test(name)) out[`${key}/${name}`] = norm(q("#dBody"));
      }
      const next = tabs.find(t => !seen.has(t.dataset.tab));
      if (!next) break;
      if (SKIP_TAB.test(next.dataset.tab)) { seen.add(next.dataset.tab); continue; }
      next.click();
      await settle();
    }
    closePanel(true);
  }

  async function runTracker() {
    await until(() => typeof hoods !== "undefined" && hoods.length && data, "the page");
    for (let i = 0; i < 30 && q("#tourCard"); i++) { q("#tourNext")?.click() || q("#tourCard .x")?.click(); await sleep(40); }
    for (const id of HOODS) {
      const out = {};
      try {
        await select(id);
        await until(() => data && current === id, "neighbourhood " + id);
        await sleep(50);
        out.grid = norm(q("#main"));
        for (const p of [{kind: "today"}, {kind: "recent"}, {kind: "rels"}, {kind: "rotation", tab: "now"}, {kind: "legacy"},
                         {kind: "health"}, {kind: "lots"}])
          await panelText(p, out, p.kind);
        const fams = data.families.filter(f => f.household).sort((a, b) => a.id - b.id);
        for (const f of fams) await panelText({kind: "family", id: f.id}, out, `family/${f.id}`);
        const sims = data.sims.filter(s => s.playable && !s.gone).sort((a, b) => a.guid.localeCompare(b.guid));
        for (const s of sims) await panelText({kind: "sim", guid: s.guid, tab: "overview"}, out, `sim/${s.guid}`);
        for (const f of fams) {
          const g = f.members.find(m => simsByGuid().has(m));
          if (!g) continue;
          openTree(g); await sleep(30);
          out[`tree/${f.id}`] = norm(q("#treeview"));
          closeTree();
        }
      } catch (e) { out.error = String(e && e.message || e); }
      await post(id, out);
    }
    await post("done", {errors});
  }

  async function runPhone() {
    await until(() => typeof data !== "undefined" && data && hoods.length, "the phone page");
    for (const id of HOODS) {
      const out = {};
      try {
        const sel = q("#hood");
        sel.value = id; sel.dispatchEvent(new Event("change"));
        await until(() => data && data.id === id, "phone neighbourhood " + id);
        for (const t of ["homes", "bdays", "news"]) {
          q(`nav [data-tab="${t}"]`).click();
          await sleep(0);
          out[t] = norm(q("#main"));
        }
      } catch (e) { out.error = String(e && e.message || e); }
      await post(id, out);
    }
    await post("done", {errors});
  }
  addEventListener("load", () => setTimeout(MODE === "phone" ? runPhone : runTracker, 300));
})();
