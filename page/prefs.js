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
  let ready = false, timer = 0, busy = false, again = false;
  async function send(whole = false) {
    clearTimeout(timer);
    if (busy) { again = true; return; }
    const keys = whole ? mine() : [...unsent()];
    if (!keys.length) return;
    busy = true;
    const set = values(keys);
    try {
      const r = await fetch("/api/uiprefs", {method: "POST", headers: {"Content-Type": "application/json"}, keepalive: JSON.stringify(set).length < 5e4, body: JSON.stringify({set, whole})});
      if (!r.ok) return;
      const got = await r.json();
      const left = unsent();   // a setting changed again while this was on its way stays unsent
      for (const k of keys) if (JSON.stringify(values([k])[k]) === JSON.stringify(set[k])) left.delete(k);
      put("s2tp.unsent", JSON.stringify([...left]));
      put("s2tp.rev", String(Math.max(rev(), got.rev)));
    } catch {   // the tracker isn't answering: sent at the next change, or the next start
    } finally { busy = false; if (again) { again = false; later(); } }
  }
  const later = () => { clearTimeout(timer); timer = setTimeout(send, 800); };
  function changed(k) {
    const u = unsent();
    if (!u.has(k)) put("s2tp.unsent", JSON.stringify([...u.add(k)]));
    if (ready) later();
  }
  async function start(reload = () => location.reload()) {
    let got;
    try { const r = await fetch("/api/uiprefs"); if (!r.ok) return; got = await r.json(); } catch { return; }
    const have = rev();
    if (!got.rev) await send(true);                    // the first time: everything this window has
    else if (got.rev !== have) {
      // The tracker's copy is newer, or this storage is new. What this window changed since it last matched stays its
      // own; a storage that never matched has only the page's starting values, so it takes everything.
      const keep = have ? unsent() : new Set();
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
  }
  return {changed, start, send};
})();
store.changed = prefSync.changed;
prefSync.start();
addEventListener("pagehide", () => prefSync.send());
