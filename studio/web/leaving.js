/* Sims 2 Tracker Studio (audit of 8.47, item 5): what would be lost if Studio's window, or the whole tracker, closed now.
   Most of Studio keeps itself (the scene, drafts, lots, the video being edited); a photo Sim not saved yet, the story page
   and a video being made don't. Settings → Close the tracker asks about those by name, then lets every window keep the
   rest before the tracker stops, and a window's own X asks before it closes over any of it.
   Studio is usually in a window of its own, so the windows ask each other over a channel only this tracker's pages share.
   StudioLeaving: unsaved() names what this window would lose; keep() keeps the rest now and names what couldn't be kept;
   all(), keepAll(), closeAll() and show() do the same for every window (page/versions.js, quitTracker). */
"use strict";
(() => {
  if (window.StudioLeaving) return;
  let going = false;   // (the player has said yes to closing: nothing asks again)

  function unsaved() {
    const S = window.StudioScene?.state, out = [...(S?.open ? window.StudioScene.unsaved() : [])];
    if (S?.veDrawing) out.push("A video that's still being made");
    const V = window.StudioVideos?.state;   // (plan 131)
    if (V?.job && !V.job.done) out.push("A video that's being made (what's finished so far is kept)");
    if (V?.copying) out.push("A video file that's still being copied in");
    if (document.querySelector("#mvProg")) out.push("A music video that's still being worked on (what's finished so far is kept)");
    out.push(...(window.StudioMaker?.unsaved() || []));
    return out;
  }
  // kept by itself a second or two after each change, and not kept yet
  const waiting = () => !!(window.StudioMaker?.waiting() || window.StudioLots?.waiting() || window.StudioVideos?.state?.dirty || window.StudioVideos?.state?.saving);
  async function keep() {
    const failed = [], V = window.StudioVideos;
    const one = async (what, run) => { let ok = false; try { ok = await run() !== false; } catch { ok = false; } if (!ok) failed.push(what); };
    await Promise.all([
      (V?.state?.dirty || V?.state?.saving) && one("The video you're editing", () => V.kit.flush()),
      window.StudioMaker?.state?.open && one("What you're making in Make for the game", () => window.StudioMaker.keepDraft()),
      window.StudioLots?.state?.open && one("The lot you're building", () => window.StudioLots.keepNow()),
      window.StudioScene?.state?.open && one("The scene", () => window.StudioScene.keepNow())]);
    return failed;
  }

  // ---- the other windows
  const me = Math.random().toString(36).slice(2), CH = window.BroadcastChannel ? new BroadcastChannel("studio-leaving") : null;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const studioWin = () => { try { const w = window.Studio?.win; return w && !w.closed && w.StudioLeaving ? w : null; } catch { return null; } };
  const asked = new Map();
  let heard = new Set();   // the windows that answered last time
  // what: "unsaved", "keep" or "close". Waits for the windows known to be there (up to most ms), else a moment for any
  async function others(what, most) {
    if (!CH) return [];
    const id = Math.random().toString(36).slice(2), got = new Map(), known = new Set(heard), w = studioWin();
    if (w) known.add(w.StudioLeaving.me);
    asked.set(id, m => got.set(m.from, m.list || []));
    CH.postMessage({ask: what, id});
    const t0 = Date.now(), all = () => [...known].every(k => got.has(k));
    while (Date.now() - t0 < (all() ? 300 : most)) { if (what !== "unsaved" && all()) break; await sleep(30); }
    asked.delete(id);
    if (what === "unsaved") heard = new Set(got.keys());
    const silent = [...known].filter(k => !got.has(k));
    return [...[...got.values()].flat(), ...(what === "keep" && silent.length ? ["The work in Studio's window, which didn't answer"] : [])];
  }
  if (CH) CH.onmessage = async e => {
    const m = e.data || {};
    if (m.answer) return void asked.get(m.answer)?.(m);
    if (m.here) {   // the tracker's page loaded again: it has Studio's window back, so closing it still works
      try { if (window.Studio?.inWindow && window.opener && !window.opener.closed && window.opener.Studio) window.opener.Studio.win = window; } catch {}
      return;
    }
    if (!m.ask) return;
    let list = [];
    if (m.ask === "unsaved") list = unsaved();
    else if (m.ask === "keep") list = await keep();
    else if (m.ask === "close") going = true;
    CH.postMessage({answer: m.id, from: me, list});
    if (m.ask === "close" && window.Studio?.inWindow) setTimeout(() => window.close(), 0);
  };
  CH?.postMessage({here: true});

  const uniq = l => [...new Set(l)];
  const all = async () => uniq([...unsaved(), ...await others("unsaved", 5000)]);
  const keepAll = async () => { const [mine, theirs] = await Promise.all([Promise.race([keep(), sleep(15000).then(() => ["Your work in Studio, which took too long to keep"])]), others("keep", 15000)]); return uniq([...mine, ...theirs]); };
  async function closeAll() {
    going = true;
    const w = window.Studio?.win;
    await others("close", 1500);
    try { w?.close(); } catch {}
    for (let i = 0; i < 30 && w && !w.closed; i++) await sleep(50);
  }
  // Keep working: Studio's window comes to the front, unless what isn't saved is in this one
  const show = () => { if (!unsaved().length) try { studioWin()?.focus(); } catch {} };

  // a window's own X: the browser asks before it closes
  addEventListener("beforeunload", e => {
    if (going || !unsaved().length && !waiting()) return;
    keep();   // (what keeps itself is kept while the question is up)
    e.preventDefault(); e.returnValue = "";
  });
  window.StudioLeaving = {me, unsaved, keep, all, keepAll, closeAll, show};
})();
