/* (8.37, item 35) The Lot maker's floor plan picture, kept with each lot being made: the picture, where it sits and its
   scale, in this browser's own storage on this PC (IndexedDB), by the lot's id. It never leaves the page, as the
   picture never has. A lot without one, or a browser that can't keep it, simply opens without the picture. */
"use strict";
window.StudioLotKeep = (() => {
  const DB = "s2t-lotguides", STORE = "guides", MAX = 40e6;
  let dbP = null;
  const db = () => dbP ||= new Promise((ok, no) => {
    if (typeof indexedDB === "undefined") return no(new Error("no storage"));
    const r = indexedDB.open(DB, 1);
    r.onupgradeneeded = () => r.result.createObjectStore(STORE);
    r.onsuccess = () => ok(r.result);
    r.onerror = () => no(r.error);
  }).catch(e => { dbP = null; throw e; });
  const run = async (mode, fn) => {
    const d = await db();
    return new Promise((ok, no) => {
      const t = d.transaction(STORE, mode), req = fn(t.objectStore(STORE));
      t.oncomplete = () => ok(req?.result);
      t.onerror = t.onabort = () => no(t.error);
    });
  };
  const okId = id => typeof id === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(id);
  return {
    // {blob, name, x, y, s, alpha} for a lot, or null
    async get(id) {
      if (!okId(id)) return null;
      try {
        const v = await run("readonly", st => st.get(id));
        if (!v || !(v.blob instanceof Blob) || v.blob.size > MAX || ![v.x, v.y, v.s, v.alpha].every(Number.isFinite) || !(v.s > 0)) return null;
        return {blob: v.blob, name: String(v.name || "").slice(0, 120), x: v.x, y: v.y, s: v.s, alpha: Math.max(0.1, Math.min(1, v.alpha))};
      } catch { return null; }
    },
    async put(id, g) {
      if (!okId(id) || !(g?.blob instanceof Blob) || g.blob.size > MAX) return false;
      try { await run("readwrite", st => st.put({blob: g.blob, name: g.name || "", x: +g.x || 0, y: +g.y || 0, s: +g.s || 0.05, alpha: +g.alpha || 0.5}, id)); return true; }
      catch { return false; }
    },
    async forget(id) {
      if (!okId(id)) return;
      try { await run("readwrite", st => st.delete(id)); } catch { /* (nothing kept: nothing to forget) */ }
    },
  };
})();
