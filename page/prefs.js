/* ================= the page's settings, kept with the tracker's data =================
   (audit of 8.47, item 39) This window's storage belongs to its address, port included, so the theme, columns, saved
   views and the rest were gone on a day the tracker had to use another port, and no data copy had them. The page still
   reads its own storage (store, in basics.js); this keeps a copy in tracker.db (uiprefs.py) and takes it back when the
   storage is new or behind. "s2tp." names are this file's own notes, not settings. */
const prefSync = (() => {
  const get = k => { try { return localStorage.getItem(k); } catch { return null; } };
  const put = (k, v) => { try { localStorage.setItem(k, v); } catch {} };
  const rev = () => +get("s2tp.rev") || 0;
  const unsent = () => { try { return new Set(JSON.parse(get("s2tp.unsent") || "[]")); } catch { return new Set(); } };
  const mine = () => { try { return Object.keys(localStorage).filter(k => k.startsWith("s2t.")).map(k => k.slice(4)); } catch { return []; } };
  const values = keys => {
    const out = {};
    for (const k of keys) { try { const v = get("s2t." + k); if (v !== null) out[k] = JSON.parse(v); } catch {} }
    return out;
  };
  // (plan 303) whether this window's storage was used before settings were kept with the tracker's data. Asked now, before
  // the page writes its starting values. Such a storage has the player's own settings; a new one has none to lose
  const said = k => { const v = get("s2t." + k); return !!v && !["null", "false", '""'].includes(v); };
  const USED = !rev() && !get("s2tp.new") && (said("toured") || said("seenVersion"));
  if (!USED && !rev()) put("s2tp.new", "1");
  let ready = false, timer = 0, busy = false, again = false;
  async function send(whole = false, more = {}) {   // more: {used}, and {over: rev} to take the place of what's kept
    clearTimeout(timer);
    if (busy) { again = true; return; }
    const keys = whole ? mine() : [...unsent()];
    if (!keys.length) return;
    busy = true;
    const set = values(keys);
    try {
      const r = await fetch("/api/uiprefs", {method: "POST", headers: {"Content-Type": "application/json"}, keepalive: JSON.stringify(set).length < 5e4, body: JSON.stringify({set, whole, ...more})});
      if (!r.ok) return;
      const got = await r.json();
      if (whole && !got.rev) return;   // another window was first: taken at the next start
      const left = unsent();   // a setting changed again while this was on its way stays unsent
      for (const k of keys) if (JSON.stringify(values([k])[k]) === JSON.stringify(set[k])) left.delete(k);
      put("s2tp.unsent", JSON.stringify([...left]));
      // (plan 303) only when nothing came in between: else this window hasn't seen it all, and matches at its next start
      if (whole || got.rev <= rev() + 1) put("s2tp.rev", String(whole ? got.rev : Math.max(rev(), got.rev)));
      return true;
    } catch {   // the tracker isn't answering: sent at the next change, or the next start
    } finally { busy = false; if (again) { again = false; later(); } }
  }
  const later = () => { clearTimeout(timer); timer = setTimeout(send, 800); };
  function changed(k) {
    const u = unsent();
    if (!u.has(k)) put("s2tp.unsent", JSON.stringify([...u.add(k)]));
    if (ready) later();
  }
  async function start(reload = () => location.reload(), used = USED) {
    let got; ready = false; clearTimeout(timer);
    try { const r = await fetch("/api/uiprefs"); if (!r.ok) return; got = await r.json(); } catch { return; }
    const have = rev();
    if (!got.rev) await send(true, {used});            // the first time: everything this window has
    // (plan 303) what's kept came from a new window's starting values (another port, the browser Edge couldn't open), and
    // this one has the player's own: they take its place, not the other way round
    else if (!have && used && got.used === false) await send(true, {used, over: got.rev});
    else if (got.rev !== have) {
      // The tracker's copy is newer, or this storage is new. What this window changed since it last matched stays its
      // own; a storage that never matched has only the page's starting values, so it takes everything.
      const keep = have ? unsent() : new Set();
      if (!have && used && mine().some(k => !NOTES.has(k) && get("s2t." + k) !== JSON.stringify(got.prefs[k]))) {   // (plan 303) both were used: nobody can say which is right, so these are kept and offered
        const own = JSON.stringify({prefs: values(mine())});
        put(ASIDE, own);
        if (get(ASIDE) !== own) return;   // (no room to keep them: left as they are)
      }
      let differs = false;
      for (const k of mine()) if (!(k in got.prefs) && !keep.has(k)) { try { localStorage.removeItem("s2t." + k); } catch {} differs = true; }
      for (const [k, v] of Object.entries(got.prefs)) {
        const text = JSON.stringify(v);
        if (!keep.has(k) && get("s2t." + k) !== text) { put("s2t." + k, text); differs = true; }
      }
      put("s2tp.unsent", JSON.stringify([...keep]));
      put("s2tp.rev", String(got.rev));
      // drawn again with them; once only, in case this storage can't keep anything
      if (differs && rev() === got.rev && !sessionStorage.getItem("s2tp.again")) { sessionStorage.setItem("s2tp.again", "1"); return reload(); }
    }
    ready = true;
    if (unsent().size) later();
    offer();
  }
  // (plan 303) this window's own settings from before, when the tracker's took their place: offered once, and in Settings
  // for as long as they're kept. Using them puts the others aside in their place, so it can be undone the same way.
  const ASIDE = "s2tp.aside", NOTES = new Set(["seenVersion", "newsSince", "toured", "colAddedOff", "liveOffered", "liveLater"]);   // (not choices: no reason to ask)
  const aside = () => { try { return JSON.parse(get(ASIDE))?.prefs || null; } catch { return null; } };
  const wear = set => {
    for (const k of mine()) if (!(k in set) && !NOTES.has(k)) { try { localStorage.removeItem("s2t." + k); } catch {} }
    for (const [k, v] of Object.entries(set)) if (!NOTES.has(k)) put("s2t." + k, JSON.stringify(v));
  };
  async function swap(reload = () => location.reload()) {
    const other = aside(), now = values(mine()), kept = get(ASIDE);
    if (!other) return;
    try {
      const at = (await api("/api/uiprefs")).rev;
      put(ASIDE, JSON.stringify({prefs: now, offered: true}));
      if (JSON.stringify(aside()) !== JSON.stringify(now)) throw new Error("this window has no room to keep both");
      wear(other);
      if (!await send(true, {used: true, over: at})) throw new Error("the tracker is busy");
    } catch (e) {
      wear(now); put(ASIDE, kept);
      return toast(couldnt("change the settings", e), true);
    }
    reload();
  }
  function offer() {
    let a = null;
    try { a = JSON.parse(get(ASIDE)); } catch {}
    if (!a?.prefs || a.offered || studioWin) return;
    put(ASIDE, JSON.stringify({...a, offered: true}));
    toast("This window had different settings, from before. The tracker's own are in use.", false, 0, {keep: true, action: {label: "Use this window's", run: () => swap()}});
  }
  return {changed, start, send, aside, swap, leaving: () => { if (ready) send(); }};
})();
store.changed = prefSync.changed;
prefSync.start();
addEventListener("pagehide", () => prefSync.leaving());
