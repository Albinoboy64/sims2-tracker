/* Sims 2 Tracker Studio: the Lot maker (Phase 6), opened from the side bar.

   It opens on the ways to start a lot (the owner's mock-up, 16 Dec 2026: phase6-lotmaker-mockup). Stage 2 makes the
   first of them: an empty lot of any size the game has, home or community, with its name and description, into the
   game's lot bin (studio/lots.py, studio_server.lots_*). The main screen is the mock-up's: the lot on the left, a plan
   view in the middle, and on the right what it adds up to and what happens before it goes in (always shown, Q5). The
   player places the lot from the bin with the game's own tool. Put in the lot bin waits for its test in the game
   ("tested"); Check works now. Stage 2b adds one room of ordinary walls with a floor (studio/lotwalls.py), on flat
   ground clear of the edges, with its own switch ("rooms_tested"). Stage 3 turns that into the builder: rooms,
   walls and floors drawn on the plan, painted room by room, sent as a plan of whole-tile walls (each side's covering)
   and floor tiles (lotwalls.built_lot). Everything goes on ground that isn't too steep (gentler slopes are levelled
   under it, lotwalls.level_ground) at least 2 tiles
   from the sides and back and 11 from the street edge (r25: as near as the game's own lots' walls come), and the
   plan shows where that is. A floor plan picture can go under the plan as
   a guide (G, below): scaled from a length the player knows, traced into walls for the player to fix. Stage 7 starts
   one from a real building (B, below): buildings near a place from OpenStreetMap, or from a map file the player
   saved; the one picked is proposed on the grid (studio/building.py), walls, floors, storeys and roofs, to change. */
(() => {
  "use strict";
  const STARTS = [
    {key: "empty", title: "An empty lot", text: "Pick a size, from 2 × 3 up to 6 × 6, for a home or a community lot.", ready: true},
    {key: "plan", title: "From a floor plan", text: "A plan saved from a house listing, or drawn of your own home.", ready: true},
    {key: "building", title: "From a real building", text: "A building's outline and storeys from OpenStreetMap, and your own photos of it.", ready: true},
    {key: "photos", title: "From your photos", text: "Photos or a video of rooms, or a phone's room scan, for walls, colours and furniture.", ready: true},
  ];   // (8.37, item 35: no "Later" cards; a lot you made is under Lots you're making, a friend's through Open a friend's lot)
  const newStorey = () => ({segs: new Map(), tiles: new Map()}), STOREYS = 4;   // (lotwalls.STOREYS: the ground floor and three above)
  const newStoreys = () => Array.from({length: STOREYS}, newStorey);
  const L = {open: false, box: null, hood: "", start: null, sizes: [], tested: false, made: [], next: "", kind: "home", w: 0, d: 0,
             name: "", desc: "", picture: "", check: null, busy: false, err: "", madeErr: "", returnTo: null, seq: 0,
             wall: "", floor: "", walls: [], floors: [], roomsTested: false, ground: new Set(),
             roof: "", roofDefault: "", roofShape: "gable", roofCovers: [], roofs: [], roomSize: "", rw: 4, rd: 4, roomScale: 1.5,
             tool: "room", level: 0, up: newStoreys(), sup: null, base: "", hist: [], fut: [], drag: null, note: "", pt: 0};
  for (const k of ["segs", "tiles"]) Object.defineProperty(L, k, {get: () => L.up[L.level][k], set: v => { L.up[L.level][k] = v; }});
  const anyBuilt = () => L.up.some(u => u.segs.size || u.tiles.size) || L.roofs.length > 0 || L.things.length > 0;
  const $l = s => L.box?.querySelector(s);
  const say = t => `<p class="hint">${esc(t)}</p>`;
  const errP = t => `<p class="hint sc-err" role="alert">${esc(t)}</p>`;
  const TYPING = "input:not([type=range]):not([type=checkbox]):not([type=radio]):not([type=file]), textarea";   // (8.35: Esc leaves these)
  const PHOTO_ERR = "Couldn't open that photo: it isn't a photo or video this page can show, or it's over 40 MB. Try a JPEG or MP4.";   // (8.35)
  const BSI_LINK = `<a href="https://modthesims.info/d/690428/" target="_blank" rel="noopener noreferrer">Body Shop Installer for Legacy Collection</a>`;   // (8.35: a named link)
  const blocks = n => n / 10;

  function shell() {
    const box = document.createElement("div");
    box.id = "studioLots"; box.className = "studio-maker"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "Lot maker");
    box.innerHTML = `<div class="sc-top mk-top"><div class="mk-title"><b>Lot maker</b> <small id="lmWhat"></small></div><span class="sc-gap"></span>`
      + `<button type="button" class="btn small" id="lmHome" title="Choose another way to start">All ways to start</button>`
      // (8.37, item 33) Put is the main button and Check a quieter Check only, in the top bar where they're always seen
      + `<button type="button" class="btn small subtle" id="lmCheck" title="Checks it as the game would read it, without saving it" hidden>Check only</button>`
      + `<button type="button" class="btn small primary" id="lmPut" title="Saves it into the game's lot bin; the game must be closed" hidden>Put in the lot bin…</button>`
      + `<button type="button" class="btn small" data-studio-guide="lots" title="How to make, check and share lots">Guide</button>`
      + `<button type="button" class="x sc-close" id="lmClose" aria-label="Close" title="Close the Lot maker; your lot is kept">×</button></div>`
      + `<div class="mk-body" id="lmBody"></div>`;
    document.body.appendChild(box);
    return box;
  }
  // (8.37) the control that had the keyboard, found again in the new drawing: by its id, else its data-lm-* value, else
  // a radio's name and value; and where each scrolling column was, so an edit doesn't send the player back to the top
  function focusKey(a) {
    if (!a || !L.box?.contains(a) || a === L.box) return null;
    if (a.id) return {sel: "#" + CSS.escape(a.id), a};
    const k = [...a.attributes].find(x => x.name.startsWith("data-lm-"));
    if (k) return {sel: `[${k.name}="${CSS.escape(k.value)}"]`, a};
    return a.name ? {sel: `[name="${CSS.escape(a.name)}"][value="${CSS.escape(a.value)}"]`, a} : null;
  }
  const SCROLLERS = ".lm-plan, .lm-side, .mk-home";
  function draw() {
    if (!L.box) return;
    if (L.drag && L.start && $l("#lmPlan")) return plan();   // (8.37: mid-drag, only the plan, so its canvas and pointer capture stay)
    $l("#lmWhat").textContent = L.start ? (L.name || "A new lot") : "";
    $l("#lmHome").hidden = !L.start;
    { const ready = L.tested && !waitsFor(), ck = $l("#lmCheck"), pt = $l("#lmPut");
      ck.hidden = pt.hidden = !L.start; ck.disabled = L.busy || !L.w; pt.disabled = L.busy || !L.w || !ready; }
    if (L.planId && G.img && !L.drag) guideKeep(L.planId);   // (8.37, item 35: only when the picture or its place changed)
    const body = $l("#lmBody"), was = focusKey(document.activeElement), home0 = !L.start;
    const scrolls = [...body.querySelectorAll(SCROLLERS)].map(el => [el.className, el.scrollTop]);
    const caret = was && typeof was.a.selectionStart === "number" ? [was.a.selectionStart, was.a.selectionEnd] : null;
    const pw = $l("#lmPlanWrap"), pws = pw ? [pw.scrollLeft, pw.scrollTop] : null;   // (8.37, item 41: a zoomed plan stays where it was)
    body.innerHTML = L.start ? main() : home();
    if (L.start) { plan(); attach3d(); buildingMap(); facadeDraw(); roomDraw(); if (pws && $l("#lmPlanWrap")) [$l("#lmPlanWrap").scrollLeft, $l("#lmPlanWrap").scrollTop] = pws; if (PK.for) pickerDraw(); } else attachHist();
    const now = [...body.querySelectorAll(SCROLLERS)];
    if (now.length === scrolls.length && home0 === !L.start) now.forEach((el, i) => { if (el.className === scrolls[i][0]) el.scrollTop = scrolls[i][1]; });
    if (was && !was.a.isConnected) {
      const el = L.box.querySelector(was.sel);
      if (el && !el.disabled) {
        el.focus({preventScroll: true});
        if (caret) try { el.setSelectionRange(...caret); } catch (_) { /* (a number box has no caret to put back) */ }
      }
    }
  }

  // ---------------------------------------------------------------- the ways to start, and the lots in the bin
  function home() {
    const card = s => `<button type="button" class="mk-kind${s.ready ? "" : " dim"}" data-lm-start="${s.key}"${s.ready ? "" : " disabled"}>`
      + `<b>${esc(s.title)}</b><span>${esc(s.text)}</span>${s.ready ? "" : `<span class="mk-status no">Later</span>`}</button>`;
    return `<div class="mk-home"><p class="hint">Make a lot, then put it in the game's lot bin. You place it from the bin in the neighbourhood view, with the game's own tool.</p>`
      + (L.err ? errP(L.err) : "") + nextCard() + focusCard()
      + `<h3 class="mk-h">Start a lot</h3><div class="mk-kinds lm-starts">${STARTS.map(card).join("")}</div>`
      + `<p><button type="button" class="btn small" id="lmOpenShared" title="A friend's shared file; their lot joins Lots you're making">Open a friend's lot…</button></p>`
      + `<h3 class="mk-h">Lots you're making</h3>${plansList()}`
      + `<h3 class="mk-h">In your lot bin</h3>${madeList()}`
      + `<h3 class="mk-h">Lots in this neighbourhood</h3>${healthList()}</div>`;
  }
  // (audit of 8.47, item 51) what to do in the game with the lot just put in the bin: stays until it's closed
  const nextCard = () => !L.binned ? "" : `<section class="card lm-next" id="lmNext" role="status"><b>“${esc(L.binned)}” is in the lot bin. Next, in the game:</b>`
    + `<ol class="lm-steps"><li>Start the game and open the neighbourhood.</li><li>In the neighbourhood view, open Lots and Houses, pick “${esc(L.binned)}” from the lot bin and place it.</li></ol>`
    + `<button type="button" class="btn small" id="lmNextDone">Done</button></section>`;
  // (Phase 6 extra) Lot check: missing custom content, busy lots and crashes on each of this neighbourhood's lots
  function healthList() {
    const H = L.health;
    if (!H) return `<div id="lmHealth"><button type="button" class="btn small" id="lmHealthGo" title="Missing content, rooms out of reach, busy lots, crashes"${L.busy ? " disabled" : ""}>Check them</button>`
      + say("Looks for custom content a lot needs that isn't in your game, rooms Sims may not be able to reach, lots busy enough to strain the game's memory, and crashes on each lot.") + `</div>`;
    if (H.busy) return `<div id="lmHealth" role="status">${loadingHtml("Checking the lots")}</div>`;
    if (H.error) return `<div id="lmHealth">${errP(H.error)}<button type="button" class="btn small" id="lmHealthGo">Try again</button></div>`;
    const shut = r => r.reach?.judged && r.reach.shut?.length ? r.reach.shut : null;
    const worth = H.lots.filter(r => r.error || r.missing.length || r.busy || r.crashes || shut(r));
    // (Phase 7, awareness map) opened for one lot, from the Map or a crash: that lot is marked, or said to be clear
    const focus = L.focus ? H.lots.find(r => r.id === L.focus.id || L.focus.name && r.name.trim().toLowerCase() === L.focus.name.trim().toLowerCase()) : null;
    const focusSay = !L.focus ? "" : !focus ? say(`${L.focus.name || "That lot"} isn't one of this neighbourhood's lots with a lot file, so it wasn't checked.`)
      : worth.includes(focus) ? "" : say(`Nothing found on ${focus.name}.`);
    const unjudged = H.lots.filter(r => !r.error && r.reach && !r.reach.judged).length;
    const line = r => r.error ? esc(r.error) : [
      r.missing.length ? `needs ${plural(r.missing_kinds, "thing", "things")} that ${r.missing_kinds === 1 ? "isn't" : "aren't"} in your game or Downloads: ${esc(r.missing.slice(0, 4).map(([n, k]) => k > 1 ? `${n} (${k})` : n).join(", "))}${r.missing_kinds > 4 ? ` and ${r.missing_kinds - 4} more` : ""}` : "",
      shut(r) ? `Sims may not be able to reach ${shut(r).map(([f, names, n]) => `${esc(names.slice(0, 3).join(", "))}${n > 3 ? ` and ${n - 3} more` : ""} ${esc(f)}`).join(", or ")}` : "",
      r.busy ? `busy: ${r.things} things, against ${H.middle} on the neighbourhood's middle lot` : "",
      r.crashes ? `the game crashed here ${r.crashes === 1 ? "once" : `${r.crashes} times`}${r.near_limit ? `, ${r.near_limit === r.crashes ? (r.crashes === 1 ? "near" : "each near") : `${r.near_limit} of them near`} its memory limit` : ""}` : ""].filter(Boolean).join("; ");
    return `<div id="lmHealth">${focusSay}${worth.length ? `<ul class="sc-songs lm-health">${worth.map(r => `<li${r === focus ? ' class="lm-focus" tabindex="-1"' : ""}><b>${esc(r.name)}</b>: ${line(r)}.</li>`).join("")}</ul>`
        : say(`Nothing found on ${plural(H.lots.length, "lot", "lots")}.`)}`
      + say(`Rooms out of reach are worked out from the lot's doors, arches, gates and stairs: look in the game before changing anything.${unjudged ? ` ${plural(unjudged, "lot wasn't", "lots weren't")} checked for them: lifts and some stairs aren't followed yet.` : ""} Busy lots and missing content are what to look at after a crash.`)
      + `<button type="button" class="btn small" id="lmHealthGo"${L.busy ? " disabled" : ""}>Check again</button>`
      + (H.lots.length ? `<div class="lm-go"><label class="lm-field">A lot's history <select id="lmHistLot">${H.lots.map(r => `<option value="${r.id}"${(HI.lot ? HI.lot.id === r.id : focus === r) ? " selected" : ""}>${esc(r.name)}</option>`).join("")}</select></label>`
        + `<button type="button" class="btn small" id="lmHistGo" title="How it changed across your neighbourhood's backups">Show its history</button></div>` : "")
      + historyBox() + `</div>`;
  }

  // ---------------------------------------------------------------- Lot history (Phase 6 extra)
  // One lot now and in each of the neighbourhood's backups, newest first, with what was added and taken away since the
  // one before; any of them drawn in Studio's 3D view, and Pictures of each draws them all in turn to keep a picture.
  const HI = {lot: null, versions: null, busy: false, err: "", pick: "now", pics: {}, cv: null, view: null, gen: 0, msg: ""};
  function historyBox() {
    if (!HI.lot) return "";
    const label = v => v.from === "now" ? "Now" : `Backup of ${vDate(v.at)}`;
    const words = list => list.map(([n, k]) => k > 1 ? `${n} (${k})` : n).join(", ");
    return `<section id="lmHist" aria-label="History of ${esc(HI.lot.name)}"><h4>History of “${esc(HI.lot.name)}”</h4>`
      + (HI.busy ? loadingHtml("Reading the backups") : HI.err ? errP(HI.err)
        : !HI.versions.length ? say("This lot isn't in any backup yet.")
        : `<ol class="lm-hist">${HI.versions.map((v, i) => `<li${HI.pick === v.from ? ' class="on"' : ""}>`
            + (HI.pics[v.from] ? `<img src="${HI.pics[v.from]}" alt="${esc(label(v))}" width="120">` : "")
            + `<button type="button" class="chip-btn${HI.pick === v.from ? " on" : ""}" data-lm-ver="${i}" aria-pressed="${HI.pick === v.from}">${esc(label(v))}</button>`
            + ` <span class="hint">${plural(v.things, "thing", "things")}${v.added.length ? `; added: ${esc(words(v.added))}` : ""}${v.removed.length ? `; taken away: ${esc(words(v.removed))}` : ""}${i === HI.versions.length - 1 ? "" : !v.added.length && !v.removed.length ? "; no things changed" : ""}</span></li>`).join("")}</ol>`
          + `<div id="lmHistHost" class="lm-3d-host"></div><p class="hint" id="lmHistMsg" role="status">${esc(HI.msg)}</p>`)
      + `<div class="lm-go">${HI.versions?.length ? `<button type="button" class="btn small" id="lmHistPics" title="Draws each in turn and keeps a picture of it">Pictures of each</button>` : ""}`
      + `<button type="button" class="btn small" id="lmHistClose">Close the history</button></div></section>`;
  }
  const sayHist = t => { HI.msg = t; const m = $l("#lmHistMsg"); if (!m) return; if (/…$|\d%/.test(t)) waitText(m, t); else m.textContent = t; };   // (8.38: a wait as a bar)
  function attachHist() { const host = $l("#lmHistHost"); if (host && HI.cv && HI.cv.parentElement !== host) host.appendChild(HI.cv); }
  async function historyOpen(id) {
    const row = L.health?.lots?.find(r => r.id === id);
    if (!row) return;
    closeHistView();
    Object.assign(HI, {lot: row, versions: null, busy: true, err: "", pick: "now", pics: {}, msg: ""}); draw();
    let r;
    try { r = await api(`/api/studio/lots/history.json?hood=${encodeURIComponent(L.hood)}&id=${id}`); } catch (e) { r = {error: couldnt("read the backups", e)}; }
    if (!L.open || HI.lot !== row) return;
    HI.busy = false;
    if (r.error) HI.err = r.error; else HI.versions = r.versions;
    draw();
    if (HI.versions?.length) histShow(HI.versions[0].from);
  }
  function closeHistView() { HI.gen++; HI.view?.close?.(); HI.view = null; }
  // the version drawn on the history's canvas; resolves once drawn (or null, with the reason said)
  async function histDraw(from) {
    const n = ++HI.gen;
    try {
      await scripts3d();
      await face3dReady(() => L.open && HI.gen === n, s => sayHist(`Reading the game's 3D files (${Math.round(s.progress?.pct || 1)}%). The first time takes a few minutes.`));
    } catch (e) { sayHist(couldnt("draw it", e)); return null; }
    let got;
    try { got = await api(`/api/studio/lot.json?hood=${encodeURIComponent(L.hood)}&id=${HI.lot.id}&where=middle&things=1&from=${encodeURIComponent(from)}`); }
    catch (e) { got = {error: couldnt("draw it", e)}; }
    if (n !== HI.gen || !L.open) return null;
    if (got.error) { sayHist(got.error); return null; }
    HI.view?.close?.(); HI.view = null;   // (a new canvas each time, as refresh3d's)
    HI.cv?.remove();
    HI.cv = document.createElement("canvas"); HI.cv.className = "lm-3d-cv"; HI.cv.setAttribute("aria-label", "The lot in 3D");
    attachHist();
    const host = $l("#lmHistHost"), w = Math.max(280, Math.round(host?.getBoundingClientRect().width || 480)), h = Math.round(w * 0.55), dpr = devicePixelRatio || 1;
    const span = Math.max(got.lot?.w || 30, got.lot?.d || 30) + 4, D = 1.3 * span;
    let ready;
    const done = new Promise(ok => { ready = ok; });
    HI.view = window.S3View(HI.cv, [got], {size: [w * dpr | 0, h * dpr | 0], places: [{x: 0, y: 0, turn: 0}], shadows: () => false,
      frame: {s: 2 * D / span, cx: 0, cz: 0, dist: D}, wide: () => true, lot: () => ({walls: "", top: null}), onReady: () => { HI.view?.draw(Math.PI / 2, -0.75, 1, 0); ready(); }});
    if (!HI.view) { sayHist(Studio.no3d()); return null; }
    HI.cv.style.width = w + "px"; HI.cv.style.height = h + "px";
    HI.view.draw(Math.PI / 2, -0.75, 1, 0);
    await Promise.race([done, new Promise(ok => setTimeout(ok, 8000))]);
    if (n !== HI.gen) return null;
    HI.view.draw(Math.PI / 2, -0.75, 1, 0);
    return HI.cv;
  }
  async function histShow(from) {
    HI.pick = from; sayHist("Drawing…"); draw();
    if (await histDraw(from)) sayHist("");
  }
  async function histPictures() {
    const keep = HI.pick;
    for (const [i, v] of HI.versions.entries()) {
      if (!L.open || !HI.lot) return;
      sayHist(`Drawing ${i + 1} of ${HI.versions.length}…`);
      const cv = await histDraw(v.from);
      if (!cv) return;
      try { HI.pics[v.from] = cv.toDataURL("image/jpeg", 0.8); } catch (_) { /* (a canvas the page can't read: no picture) */ }
    }
    draw();
    await histShow(keep);
  }
  async function healthCheck() {
    L.health = {busy: true}; draw();
    let r;
    try { r = await api(`/api/studio/lots/health.json?hood=${encodeURIComponent(L.hood)}`); } catch (e) { r = {error: couldnt("check the lots", e)}; }
    if (!L.open) return;
    L.health = r; draw();
    const f = $l(".lm-focus");
    if (f) { f.scrollIntoView({block: "center"}); f.focus({preventScroll: true}); }
  }
  // (the lots kept as they're made: carry on with one, or delete it, with Undo)
  function plansList() {
    const ps = L.plans || [];
    if (!ps.length) return `<div id="lmPlans">${say("None yet. A lot you build is kept here as you go, to carry on with later.")}</div>`;
    return `<div id="lmPlans"><ul class="sc-songs">${ps.map(p => p.error ? `<li>${errP(p.error)}</li>`
      : `<li>${esc(p.name)} <span class="hint">${p.kind === "community" ? "Community lot" : "Home"}, ${p.depth} × ${p.width} tiles, ${esc(vDate(p.saved))}</span>`
        + ` <button type="button" class="btn small" data-lm-plan="${p.id}" title="Open it in the Lot maker"${L.busy ? " disabled" : ""}>Carry on</button>`
        + ` <button type="button" class="btn small" data-lm-share="${p.id}" title="One file to send to a friend with the tracker"${L.busy ? " disabled" : ""}>Share</button>`
        + ` <button type="button" class="btn small" data-lm-forget="${p.id}" title="Delete it from this list; Undo puts it back"${L.busy ? " disabled" : ""}>Delete</button></li>`).join("")}</ul></div>`;
  }
  // (the lot as it's built, kept a moment after each change: one request at a time, the last change always kept)
  let keepT = 0, keepRun = null, keepNext = null, keepErr = null;   // (8.35: keepErr, the last keep's message if it failed)
  const keepSoon = () => { clearTimeout(keepT); keepT = setTimeout(keep, 1500); };
  function keepFailed(e) {
    keepErr?.remove?.();
    keepErr = toast(`Couldn't keep this lot: ${errWhy(e, "keep this lot") || "the tracker didn't say why"}. Your changes are only on this screen until it's kept. Try again.`,
                    true, 0, {action: {label: "Keep it now", run: keep}});
  }
  function keep() {   // (resolves once every change asked for so far is kept)
    clearTimeout(keepT); keepT = 0;
    // (8.37: a lot already kept is kept again when it's emptied, by Clear, Erase or Undo; only a lot never kept is skipped)
    if (!L.open || !L.start || !L.w || !anyBuilt() && !L.planId && !keepRun) return keepRun || Promise.resolve();
    // the lot as it is now, taken at once: a change made while one is being kept is sent after it even if the Lot
    // maker has closed or gone back to its start meanwhile (audit 20 Dec: it was dropped then)
    const {hood, ...lot} = ask();
    lot.plan ||= planOut();   // (an empty plan: the kept lot has nothing built)
    keepNext = {lot, run: L.run};
    keepRun ||= (async () => {
      let id = L.planId, run = L.run;
      while (keepNext) {
        const {lot, run: its} = keepNext;
        keepNext = null;
        if (its !== run) { run = its; id = L.run === run ? L.planId : ""; }   // (8.43: another lot started meanwhile: never over the one before)
        try {
          const r = await api("/api/studio/lots/keep", {lot, ...(id ? {id} : {})});
          if (r.error) { keepFailed(r.error); continue; }
          if (r.id) { id = r.id; if (L.run === run) L.planId = id; }
          if (L.run === run) guideKeep(id);   // (8.43: not L.seq, which each new preview raises: the lot was then kept twice)
          keepErr?.remove?.(); keepErr = null;
        } catch (e) { keepFailed(e); }
      }
      keepRun = null;
    })();
    return keepRun;
  }
  let forgets = 0;   // (8.47: lots deleted so far: an answer from before a delete put the lot back on the list)
  async function plansAgain() {   // (Lots you're making, read again: a lot kept since the Lot maker opened is listed)
    try {
      const was = forgets;
      const r = await api("/api/studio/lots/start.json?hood=" + encodeURIComponent(L.hood));
      if (r.error) return;
      if (was !== forgets) return plansAgain();
      L.plans = r.plans || []; L.made = r.made; L.next = r.next;
    } catch (e) { return; }
    if (L.open && !L.start) draw();
  }
  function fromLot(p) {   // (a kept plan, in the lot's tiles, back on the plan: planOut the other way)
    const up = newStoreys(), back = (a, b) => [L.w - b, L.d - a];
    for (const x of p.walls || []) {
      const [X0, Y0] = back(x[0], x[1]), [X1, Y1] = back(x[2], x[3]);
      up[x[6] || 0].segs.set(Y0 === Y1 ? `${Math.min(X0, X1)},${Y0},h` : `${X0},${Math.min(Y0, Y1)},v`, [x[5], x[4]]);
    }
    for (const f of p.floors || []) up[f[3] || 0].tiles.set(`${L.w - 1 - f[1]},${L.d - 1 - f[0]}`, f[2]);
    L.up = up; L.sup = null;
    L.roofs = (p.roofs || []).map(r => [L.w - r[1], L.d - r[0], L.w - r[3] - 1, L.d - r[2] - 1, r[4], r[5] || 0]);
    L.things = (p.things || []).map(([key, tx, ty, dir, level]) => ({key, x: L.w - 1 - ty, y: L.d - 1 - tx, dir, level}));
    if (p.roof) L.roof = p.roof;
    L.base = p.foundation || "";   // (8.45: lotmaker/foundation.js)
    for (const [tx, ty, dir] of p.steps || []) L.things.push({key: "steps", kind: "steps", x: L.w - 1 - ty, y: L.d - 1 - tx, dir, level: 0});
  }
  async function carryOn(id) {
    L.busy = true; draw();
    await keep();   // (the lot open now kept as it is before another takes its place: audit 20 Dec)
    let r;
    try { r = await api("/api/studio/lots/plan", {id}); } catch (e) { r = {error: couldnt("open it", e)}; }
    L.busy = false;
    if (!L.open) return;
    if (r.error || !r.lot) { L.err = r.error || couldnt("open it", "it isn't there any more"); return draw(); }
    const lot = r.lot;
    Object.assign(L, {kind: lot.kind, start: "empty", step: "", err: "", check: null, picture: "", name: lot.name || "", desc: lot.description || ""});
    choose(lot.width, lot.depth, true);   // (no "starts again?": the lot open before is kept, and a No left this lot drawn at the wrong size)
    fromLot(lot.plan || {});
    L.planId = id; L.run++; L.hist = []; L.fut = [];
    noPicture();
    draw();
    guideBack(id);   // (8.37, item 35: its floor plan picture and scale, if one was kept)
    // (Phase 6 extra) a lot from a friend's game: walls, floors and a roof this game hasn't got become the ones chosen
    // here, and things it hasn't got are left off, with a line saying so (Undo puts them back to look at)
    const before = save(), walls = new Set(L.walls.map(r => r.guid)), floors = new Set(L.floors.map(r => r.guid));
    let covers = 0, gone = 0;
    for (const g of L.up) {
      for (const [k, v] of g.segs) if (!walls.has(v[0]) || !walls.has(v[1])) { g.segs.set(k, v.map(x => walls.has(x) ? x : L.wall)); covers++; }
      for (const [k, v] of g.tiles) if (!floors.has(v)) { g.tiles.set(k, L.floor); covers++; }
    }
    if (L.base && L.base !== "brick" && !walls.has(L.base)) { L.base = L.wall; covers++; }
    if (L.roof && !L.roofCovers.some(r => r.guid === L.roof)) { L.roof = L.roofDefault; covers++; }
    if (L.things.length) {
      await loadThings();   // (their kinds, to draw them as doors, windows or things)
      if (!L.open || L.planId !== id) return;
      if (L.offer) { const have = new Set(L.offer.map(o => o.key)), n = L.things.length; L.things = L.things.filter(t => have.has(t.key)); gone = n - L.things.length; }
    }
    if (covers || gone) {
      L.note = `Your game hasn't got everything this lot uses: ${[covers ? `${plural(covers, "wall or floor", "walls and floors")} now use${covers === 1 ? "s" : ""} your chosen ones` : "", gone ? `${plural(gone, "door, window or thing was", "doors, windows and things were")} left off` : ""].filter(Boolean).join(", and ")}. Undo shows it as it was.`;
      changed(before);
    } else draw();
    later();
  }
  async function forget(id) {
    try {
      const r = await api("/api/studio/lots/forget", {id});
      if (r.error) return toast(r.error, true);
      const name = (L.plans || []).find(p => p.id === id)?.name;
      forgets++;
      L.plans = (L.plans || []).filter(p => p.id !== id); draw();
      toast(`Deleted ${name ? `“${name}”` : "the lot"} from Lots you're making`, false, 0, {keep: true, action: {label: "Undo", run: async () => {   // (8.35: kept until closed)
        try { const u = await api("/api/studio/lots/unforget", {id}); if (u.error) toast(u.error, true); } catch (e) { toast(couldnt("put it back", e), true); }
        await load();
      }}});
    } catch (e) { toast(couldnt("delete it", e), true); }
  }
  function madeList() {
    if (L.madeErr) return `<div id="lmMade">${errP(L.madeErr)}</div>`;
    if (!L.made.length) return `<div id="lmMade">${say("Nothing yet. Lots you put in the lot bin are listed here.")}</div>`;
    return `<div id="lmMade"><ul class="sc-songs">${L.made.map((r, i) => `<li>${esc(r.what)} <span class="hint">${esc(r.made ? vDate(r.made) : "")}</span>`
      + `${r.state === "saved" ? "" : ` <span class="hint">(not saved properly: Undo takes it out)</span>`}`
      + `</li>`).join("")}</ul>`
      + `<p class="hint">To take one out of the lot bin, use Tracker's changes, where Undo is for everything the tracker put in. Lots you've already placed in a neighbourhood stay there. <button type="button" class="btn small" data-studio-changes>Tracker's changes</button></p></div>`;
  }

  // ---------------------------------------------------------------- the main screen
  function sizeButtons() {
    const mine = L.sizes.filter(s => s.kind === L.kind);
    return `<div class="lm-sizes" role="group" aria-label="Lot size">${mine.map(s => `<button type="button" class="chip-btn${s.width === L.w && s.depth === L.d ? " on" : ""}" `
      + `data-lm-size="${s.width}x${s.depth}" aria-pressed="${s.depth === L.w && s.width === L.d}">${blocks(s.depth)} × ${blocks(s.width)}</button>`).join("")}</div>`;
  }
  function main() {
    const c = L.check, n = counts(), built = n.walls + n.floors > 0;
    const why = waitsFor(), ready = L.tested && !why;
    const put = !L.tested ? say("Lots go in the lot bin once they've been tested in the game. Until then, Check only shows what would go in.")
      : why ? say(`Lots with ${why} go in once they've been tested in the game. Until then, Check only shows what would go in.`) : "";
    return `<div class="lm-main">`
      + `<aside class="lm-side"><h4>Lot</h4>`
      + `<div class="lm-kind" role="group" aria-label="Kind of lot">${["home", "community"].map(k => `<label><input type="radio" name="lmKind" value="${k}"${L.kind === k ? " checked" : ""}> ${k === "home" ? "Home" : "Community lot"}</label>`).join("")}</div>`
      + `<h4>Size</h4>${sizeButtons()}<p class="hint">In 10-tile blocks, along the street by back from it. The street takes the front 10 tiles of every lot.</p>`
      + `<label class="lm-field">Name <input type="text" id="lmName" maxlength="40" value="${esc(L.name)}" placeholder="My lot" autocomplete="off"></label>`
      + `<label class="lm-field">Description <textarea id="lmDesc" maxlength="300" rows="3">${esc(L.desc)}</textarea></label>`
      + `<h4>Build with</h4>`
      + `<label class="lm-field">Room size <select id="lmRoomSize"><option value="">Drag to size</option>${ROOM_SIZES.map(([n, w, d], i) => `<option value="${i}"${L.roomSize === String(i) ? " selected" : ""}>${n}, ${w} × ${d} m</option>`).join("")}<option value="own"${L.roomSize === "own" ? " selected" : ""}>Your own size</option></select></label>`
      + (L.roomSize ? `<div class="lm-size2"><label class="lm-field">Across, m <input type="number" id="lmRoomW" min="1" max="${ROOM_MOST}" value="${L.rw}"></label><label class="lm-field">Down, m <input type="number" id="lmRoomD" min="1" max="${ROOM_MOST}" value="${L.rd}"></label><button type="button" class="btn small" id="lmRoomTurn" title="Swap across and down">Turn</button></div>` : "")
      + `<label class="lm-field">Walls <select id="lmWall">${coverList(L.walls, L.wall)}</select>${pickBtn("wall")}</label>`
      + `<label class="lm-field">Floor <select id="lmFloor">${coverList(L.floors, L.floor)}</select>${pickBtn("floor")}</label>`
      + foundationField()
      + `<label class="lm-field">Roof shape <select id="lmRoofShape">${ROOF_SHAPES.map(([k, n]) => `<option value="${k}"${k === L.roofShape ? " selected" : ""}>${n}</option>`).join("")}</select></label>`
      + `<label class="lm-field">Roof <select id="lmRoof">${L.roofCovers.map(r => `<option value="${r.guid}"${r.guid === L.roof ? " selected" : ""}>${esc(r.name)}</option>`).join("")}</select></label>`
      + say("From your game's catalogue. New rooms, walls and floors use these, and Paint puts them on a whole room. The game keeps one roof covering for the whole lot.")
      + `<details class="lm-fold" id="lmBringFold"${L.bringOpen || G.img || L.scanSay || L.start === "plan" ? " open" : ""}><summary>Bring in a plan, photo or scan</summary>`
      + `<h4>From a photo of a room</h4><div id="lmRoomPick">${roomBox()}</div>`
      + `<h4>Scale</h4>${scaleBox()}`
      + `<h4>From a room scan</h4><div id="lmScan"><button type="button" class="btn small" id="lmScanOpen"${L.busy ? " disabled" : ""}>Open a room scan…</button><input type="file" id="lmScanFile" accept=".json,application/json" multiple hidden>`
      + (L.scanSay ? `<p class="hint${L.scanBad ? " sc-err" : ""}" role="${L.scanBad ? "alert" : "status"}" id="lmScanSay">${esc(L.scanSay)}</p>` : say("A room scanned with a phone, such as an iPhone's RoomPlan scan saved as JSON. Its walls, doors and windows go on the ground floor. Pick several rooms of one home to put them together."))
      + `</div>`
      + `<h4>Floor plan picture</h4><div id="lmGuide">${guideText()}</div>`
      + `</details></aside>`
      + `<section class="lm-plan">${steps()}${L.start === "building" ? buildingBox() : ""}${tools()}${optionBar()}<div class="lm-planwrap" id="lmPlanWrap"><canvas id="lmPlan"${L.tool === "move" ? ' class="lm-grab"' : ""} tabindex="0" aria-label="Plan of the lot. Arrow keys and Enter draw; number keys choose tools"></canvas></div>`
      + `<p class="hint${L.note ? " sc-err" : ""}" id="lmPlanNote"${L.note ? ' role="alert"' : ""}>${esc(L.note || (L.w ? `${L.w} × ${L.d} tiles with the street. ${planHint()}` : ""))}</p>${L.w ? view3dText() : ""}</section>`
      + `<aside class="lm-side lm-right"><h4>The lot so far</h4>`
      + `<dl class="lm-facts"><dt>Built</dt><dd id="lmBuilt">${built ? builtText(n) : "Nothing yet"}</dd><dt>Things placed</dt><dd id="lmThings">${esc(thingsText())}</dd>`
      + `<dt>Lot size</dt><dd>${L.w ? `${L.w} × ${L.d} tiles` : "Choose a size"}</dd>${L.w ? `<dt>To build on</dt><dd>${L.w} × ${L.d - STREET} tiles</dd>` : ""}`
      + `<dt title="Build mode's full prices; moving in may charge less">Build cost</dt><dd id="lmPrice">${esc(priceText())}</dd>`
      + (L.worth ? `<dt title="The land, things and building, as the game prices them">To move in</dt><dd id="lmWorth">${esc(worthText())}</dd>` : "")
      + `<dt>Walk check</dt><dd id="lmWalk">${esc(walkText())}</dd>`
      + (adriftText() ? `<dt>Upstairs</dt><dd id="lmAdrift" class="sc-err">${esc(adriftText().replace(/^./, c => c.toUpperCase()))}</dd>` : "")
      + `<dt title="From the game's own houses; a warning, never a refusal">Room checks</dt><dd id="lmRoomChecks">${checksText()}</dd>`
      + `<dt>Game memory</dt><dd id="lmMem">${esc(memText())}</dd></dl>`
      + `<h4>In Studio</h4><p><button type="button" class="btn small" id="lmScene" title="Open Scene with this lot as the set"${L.w && anyBuilt() ? "" : " disabled"}>Use in a scene</button></p>`
      + `<h4>The lot bin's picture</h4>${L.picture ? `<img class="lm-pic" id="lmPic" src="${L.picture}" alt="The picture the lot bin shows for this lot" width="150" height="150">` : say(L.w ? "Drawing the picture…" : "Choose a size to see it.")}`
      + `<h4>Before it goes in</h4>`
      + say("Checked twice, listed in Tracker's changes, and Undo takes it out of the lot bin. The game must be closed.")
      + (c ? (c.ok ? `<p class="hint" id="lmChecked"${c.next ? ` title="It would go in as ${esc(c.next)}"` : ""}>Checked: ${c.resources} parts, ${Math.max(1, Math.round(c.size / 1024))} KB.${ready ? " Ready for the lot bin." : ""}</p>`
                   : errP("Not ready: " + (c.problems[0] || "it didn't pass"))) : "")
      + (L.err ? errP(L.err) : "") + put
      + `<details class="lm-fold" id="lmMoreFold"${L.moreOpen || FAM.sims || FAM.done ? " open" : ""}><summary>More: a family and a Sims2Pack</summary>`
      + `<h4>A family for it</h4><div id="lmFam">${familyBox(ready)}</div>`
      + `<h4>For another player</h4><p class="hint">A Sims2Pack they install with the Clean Installer. Lots made by the tracker hold no Sims. On the Legacy Collection, the Clean Installer can put files in the wrong folder until the ${BSI_LINK} has been run once.</p>`
      + `<p><button type="button" class="btn small" id="lmPack" title="Saves the lot as a Sims2Pack to your PC's Downloads folder"${L.busy || !L.w || !ready ? " disabled" : ""}>Save as a Sims2Pack</button></p></details>`
      + `</aside></div>`;
  }
  // ---------------------------------------------------------------- a family and their home (Phase 6 extra)
  // Photo Sims put in with the lot, all at once (the lot bin and SavedSims, all or nothing, one Undo for all); the
  // player places the lot, makes the family from the Sim Bin and moves them in, with the game's own tools.
  const FAM_AGES = ["Child", "Teen", "Adult", "Elder"];
  const FAM = {sims: null, pick: {}, err: "", done: null, busy: false};
  function familyBox(ready) {
    if (FAM.done) {
      const d = FAM.done, lot = `“${esc(d.name)}”`;
      return `<p class="hint" role="status">In the game: ${lot} in the lot bin and ${plural(d.sims.length, "Sim", "Sims")} saved for the Sim Bin.</p>`
        + `<ol class="lm-steps"><li>In the neighbourhood view, open Lots and Houses, pick ${lot} from the lot bin and place it.</li>`
        + `<li>Open Create-a-Family. For each Sim, add a Sim of their age and sex, press the Sim Bin button and pick them: a star marks them.</li>`
        + `<li>Save the family, then pick them in the Family Bin and click ${lot} to move them in.</li></ol>`
        + (FAM.err ? errP(FAM.err) : "")
        + `<div class="lm-go"><button type="button" class="btn small" id="lmFamUndo" title="Takes the lot and the Sims out again; nothing is deleted"${FAM.busy ? " disabled" : ""}>Undo all</button>`
        + `<button type="button" class="btn small" id="lmFamDone">Done</button></div>`;
    }
    if (!FAM.sims) return say("Photo Sims to move in, put in with the lot all at once.")
      + (FAM.err ? errP(FAM.err) : "") + `<p><button type="button" class="btn small" id="lmFamLoad"${FAM.busy ? " disabled" : ""}>Choose a family…</button></p>`;
    if (!FAM.sims.length) return say("No photo Sims yet. Make one from a photo in Scene first.");
    const n = Object.keys(FAM.pick).length;
    return `<ul class="lm-fam">${FAM.sims.map(s => `<li><label><input type="checkbox" data-lm-fam="${s.id}"${FAM.pick[s.id] ? " checked" : ""}> ${esc(s.name || "Unnamed")}</label>`
        + ` <select data-lm-famage="${s.id}" aria-label="${esc(s.name || "Their")} age"${FAM.pick[s.id] ? "" : " disabled"}>${FAM_AGES.map(a => `<option${(FAM.pick[s.id] || famAge(s)) === a ? " selected" : ""}>${a}</option>`).join("")}</select></li>`).join("")}</ul>`
      + say(`At most 8. If one can't go in, none does.${ready ? "" : " Until this lot can go in the lot bin, this waits too."}`)
      + (FAM.err ? errP(FAM.err) : "")
      + `<p><button type="button" class="btn small" id="lmFamPut" title="The lot and the Sims together; close the game first"${FAM.busy || L.busy || !L.w || !ready || !n || n > 8 ? " disabled" : ""}>Put in with the family…</button></p>`;
  }
  const famAge = s => FAM_AGES.includes(s.age) ? s.age : "Adult";
  // What in this lot still waits for its test in the game, as words for "Lots with ... go in once ...", or "" (the
  // server's _lot_held says the same and refuses on its own).
  function waitsFor() {
    const n = counts();
    if (n.walls + n.floors > 0 && !L.roomsTested) return "walls or floors";
    if (L.uneven && !L.levelTested) return "walls or floors on sloping ground";   // (the server levels it: lots/preview)
    if (n.roofs && !L.roofsTested) return "roofs";
    if (L.roofs.some(r => newRoof(r[4]) && r[4] !== "mansard") && !L.shedsTested) return "a shed roof";
    if (L.roofs.some(r => r[4] === "mansard") && !L.mansardsTested) return "a mansard roof";
    if (n.storeys > 2 && !L.tallTested) return "more than one storey upstairs";
    if ((n.storeys > 1 || L.things.some(t => t.level === 1)) && !L.upstairsTested) return "an upstairs";
    if (L.base && !L.foundationsTested) return "a foundation";
    if (L.things.length && !L.thingsTested) return "doors, windows and things";
    if (L.things.some(isStairs) && !L.stairsTested) return "stairs";
    if (L.things.some(t => isStairs(t) && stairShape(t) === "built") && !L.builtTested) return "stairs built step by step";
    return "";
  }
  const putReady = () => L.tested && !waitsFor();
  const drawFam = () => { const b = $l("#lmFam"); if (b) b.innerHTML = familyBox(putReady()); };
  async function familyLoad() {
    FAM.busy = true; FAM.err = ""; drawFam();
    try { const r = await api("/api/studio/photosims"); FAM.sims = r.sims || []; } catch (e) { FAM.err = couldnt("list your photo Sims", e); }
    FAM.busy = false;
    if (L.open) draw();
  }
  async function familyPut() {
    const sims = Object.entries(FAM.pick).map(([id, age]) => ({id, age}));
    if (!await window.ask({title: "Put the lot and family in the game?", html: `<p>“${esc(L.name.trim() || "My lot")}” goes in the lot bin and ${plural(sims.length, "photo Sim", "photo Sims")} in the game. The Sims 2 must be closed. Undo all takes them out again.</p>`, ok: "Put them in the game"})) return;   // (8.37, item 26: the tracker's own box)
    FAM.busy = L.busy = true; FAM.err = ""; draw();
    let r;
    try { r = await api("/api/studio/lots/family", {...ask(), sims}); } catch (e) { r = {error: couldnt("put them in the game", e)}; }
    FAM.busy = L.busy = false;
    if (r.error) FAM.err = r.error;
    else { FAM.done = r; FAM.pick = {}; await load(); }
    if (L.open) draw();
  }
  async function familyUndo() {
    FAM.busy = true; FAM.err = ""; drawFam();
    let r;
    try { r = await api("/api/studio/lots/family/undo", {hood: L.hood, lot: FAM.done.lot, sims: FAM.done.sims}); } catch (e) { r = {error: couldnt("undo it", e)}; }
    FAM.busy = false;
    if (r.error) FAM.err = r.error;
    else { FAM.done = null; toast("Taken out of the lot bin and SavedSims. Nothing was deleted."); await load(); }
    if (L.open) draw();
  }

  // (the plan view: the lot's tiles, a heavier line every 10, and the street, which takes the front 10 tiles of the
  // lot, along the bottom; the same as the bin's picture, lots.plan_picture)
  const STREET = 10;
  const streetColour = k => k === 0 || k === STREET - 1 ? "#c4beb0" : k === 1 || k === STREET - 2 ? "#78965c" : "#484a4e";
  function plan() {
    const cv = $l("#lmPlan");
    L.sup = null;   // (what upstairs can go over, worked out again for each drawing)
    if (!cv || !L.w) return;
    const box = (cv.closest(".lm-plan") || cv.parentElement).getBoundingClientRect(), ratio = devicePixelRatio || 1;
    const room = Math.max(200, Math.min(box.width - 24, 900));
    const t = Math.max(4, Math.floor(Math.min(room / (L.w + 2), (Math.max(260, innerHeight - 220)) / (L.d + 2)) * (L.zoom || 1)));   // (8.37, item 41: zoomed)
    const W = (L.w + 2) * t, H = (L.d + 2) * t, yard = L.d - STREET;
    cv.width = W * ratio; cv.height = H * ratio; cv.style.width = W + "px"; cv.style.height = H + "px";
    const g = cv.getContext("2d");
    g.scale(ratio, ratio);
    const css = getComputedStyle(L.box), col = n => css.getPropertyValue(n).trim() || "#888";
    g.fillStyle = col("--bg"); g.fillRect(0, 0, W, H);
    g.fillStyle = "#7fae5c"; g.fillRect(t, t, L.w * t, yard * t);
    g.strokeStyle = "rgba(0,0,0,.12)";
    for (let x = 0; x <= L.w; x++) { g.beginPath(); g.moveTo(t + x * t + .5, t); g.lineTo(t + x * t + .5, t + yard * t); g.lineWidth = x % 10 ? 1 : 2; g.stroke(); }
    for (let y = 0; y <= yard; y++) { g.beginPath(); g.moveTo(t, t + y * t + .5); g.lineTo(t + L.w * t, t + y * t + .5); g.lineWidth = y % 10 ? 1 : 2; g.stroke(); }
    for (let k = 0; k < STREET; k++) { g.fillStyle = streetColour(k); g.fillRect(t, t + (L.d - 1 - k) * t, L.w * t, t); }
    g.strokeStyle = "#c8c4b4"; g.lineWidth = Math.max(1, t / 6); g.setLineDash([t * 2, t * 2]);
    const mid = t + (L.d - STREET / 2) * t;
    g.beginPath(); g.moveTo(t, mid); g.lineTo(t + L.w * t, mid); g.stroke(); g.setLineDash([]);
    g.strokeStyle = col("--muted"); g.lineWidth = 1; g.strokeRect(t + .5, t + .5, L.w * t - 1, L.d * t - 1);
    guideDraw(g, t);
    const a = area();
    if (a) {   // (where building can go: shaded outside it, and on ground that isn't flat)
      g.fillStyle = "rgba(30,30,30,.28)";
      for (let x = 0; x < L.w; x++) for (let y = 0; y < yard; y++)
        if (!okTile(x, y)) g.fillRect(t + x * t, t + y * t, t, t);
      g.strokeStyle = "rgba(255,255,255,.8)"; g.lineWidth = 1; g.setLineDash([4, 3]);
      g.strokeRect(t + a[0] * t + .5, t + a[1] * t + .5, (a[2] - a[0]) * t - 1, (a[3] - a[1]) * t - 1); g.setLineDash([]);
    }
    if (L.level) {   // (upstairs: the storey below faded under it)
      g.fillStyle = "rgba(226,220,205,.35)";
      for (const k of L.up[L.level - 1].tiles.keys()) { const [x, y] = k.split(",").map(Number); g.fillRect(t + x * t, t + y * t, t, t); }
      g.strokeStyle = "rgba(59,58,55,.35)"; g.lineWidth = Math.max(1, t / 5); g.beginPath();
      for (const k of L.up[L.level - 1].segs.keys()) { const [x, y, o] = k.split(","); g.moveTo(t + x * t, t + y * t); g.lineTo(t + (+x + (o === "h")) * t, t + (+y + (o === "v")) * t); }
      g.stroke();
    }
    g.fillStyle = "#e2dccd";
    for (const k of L.tiles.keys()) { const [x, y] = k.split(",").map(Number); g.fillRect(t + x * t, t + y * t, t, t); }
    foundationDraw(g, t);
    const drag = L.drag && L.drag.now ? L.drag : null;
    g.strokeStyle = "#3b3a37"; g.lineWidth = Math.max(2, t / 3); g.lineCap = "square";
    g.beginPath();
    for (const k of L.segs.keys()) {
      const [x, y, o] = k.split(",");
      g.moveTo(t + x * t, t + y * t); g.lineTo(t + (+x + (o === "h")) * t, t + (+y + (o === "v")) * t);
    }
    g.stroke();
    thingsDraw(g, t);
    if (L.level) {   // (8.37: what's upstairs over nothing, in red)
      const {tiles, walls} = adrift();
      g.fillStyle = "rgba(190,60,50,.45)";
      for (const k of tiles) { const [x, y] = k.split(",").map(Number); g.fillRect(t + x * t, t + y * t, t, t); }
      g.strokeStyle = "rgba(190,60,50,.95)"; g.beginPath();
      for (const k of walls) { const [x, y, o] = k.split(","); g.moveTo(t + x * t, t + y * t); g.lineTo(t + (+x + (o === "h")) * t, t + (+y + (o === "v")) * t); }
      g.stroke();
    }
    for (const r of L.roofs) if (r[5] === L.level) roofDraw(g, t, r, "rgba(150,72,52,.32)", "rgba(120,52,36,.9)");
    g.lineCap = "butt";
    L.pt = t;
    editDraw(g, t);   // (8.37, items 39-40: what's picked up, and what a click or drag would do)
    g.font = `${Math.max(11, Math.min(14, t * 1.5))}px system-ui, sans-serif`; g.textBaseline = "middle";
    g.fillStyle = "#f2efe6"; g.fillText("Street", t * 2, t + (L.d - STREET / 2 - 1.5) * t);
  }

  // (a roof on the plan: its tiles shaded and its ridge drawn as the game puts it, along the longer side, a tall
  // gable's along the shorter, a hipped roof's shorter by half the span at each end, with lines down to the corners)
  function ridgeOf([x0, y0, x1, y1, shape]) {
    const w = x1 - x0 + 1, h = y1 - y0 + 1;
    let across = shape === "tall" ? w < h : w > h;   // (along the plan's x; square: along the lot's x, the plan's y)
    const span = across ? h : w, A = [x0, y0], B = [x1 + 1, y1 + 1];
    if (across) {
      const ym = (A[1] + B[1]) / 2, cut = shape === "hipped" ? Math.min(span / 2, w / 2) : 0;
      return [[A[0] + cut, ym], [B[0] - cut, ym]];
    }
    const xm = (A[0] + B[0]) / 2, cut = shape === "hipped" ? Math.min(span / 2, h / 2) : 0;
    return [[xm, A[1] + cut], [xm, B[1] - cut]];
  }
  function roofDraw(g, t, r, fill, line) {
    const [x0, y0, x1, y1, shape] = r, X = v => t + v * t;
    g.fillStyle = fill; g.fillRect(X(x0), X(y0), (x1 - x0 + 1) * t, (y1 - y0 + 1) * t);
    g.strokeStyle = line; g.lineWidth = Math.max(1, t / 6);
    g.strokeRect(X(x0) + .5, X(y0) + .5, (x1 - x0 + 1) * t - 1, (y1 - y0 + 1) * t - 1);
    if (newRoof(shape)) {   // (lotmaker/roofs.js)
      for (const [a, b, heavy] of shedLines(r)) { g.lineWidth = Math.max(1, t / 6) * (heavy ? 2.5 : 1); g.beginPath(); g.moveTo(X(a[0]), X(a[1])); g.lineTo(X(b[0]), X(b[1])); g.stroke(); }
      return;
    }
    const [p, q] = ridgeOf(r);
    g.beginPath(); g.moveTo(X(p[0]), X(p[1])); g.lineTo(X(q[0]), X(q[1]));
    if (shape === "hipped") {
      const c = [[x0, y0], [x1 + 1, y0], [x1 + 1, y1 + 1], [x0, y1 + 1]];
      for (const k of c) { const e = Math.hypot(k[0] - p[0], k[1] - p[1]) <= Math.hypot(k[0] - q[0], k[1] - q[1]) ? p : q; g.moveTo(X(k[0]), X(k[1])); g.lineTo(X(e[0]), X(e[1])); }
    }
    g.stroke();
  }

  // ---------------------------------------------------------------- what the player does
  // (the game's lots run back from the street along their first axis: a template's tiles x 0 to 9 are its street. The
  // plan is the lot seen from above with the street along its foot, as the 3D view shows it from the street: its width
  // is a template's second number, its depth the first, and plan tile (x, y) is the lot's (depth - 1 - y, width - 1 - x).
  // That's a mirror of the plan's own x and y, so a wall's right side on the plan is its left in the lot, and the two
  // are swapped as they're sent.)
  const toLot = (x, y) => [L.d - y, L.w - x];                 // (a grid corner)
  const tileFromLot = (x, y) => [L.w - 1 - y, L.d - 1 - x];   // (a tile, back)
  const ask = () => ({hood: L.hood, kind: L.kind, width: L.d, depth: L.w, name: L.name.trim() || "My lot", description: L.desc,
                      ...(anyBuilt() ? {plan: planOut()} : {})});
  async function preview() {
    const seq = ++L.seq;
    L.picture = ""; L.check = null;
    try {
      const r = await api("/api/studio/lots/preview", ask());
      if (seq !== L.seq || !L.open) return;
      L.err = r.error || ""; L.picture = r.picture || ""; L.uneven = !!r.uneven; L.worth = r.worth || null;
      if (r.ground) L.ground = new Set(r.ground.map(([x, y]) => tileFromLot(x, y).join(",")));
    } catch (e) { if (seq === L.seq) L.err = couldnt("show it", e); }
    if (L.open) draw();
  }
  async function runCheck() {
    L.busy = true; L.err = ""; draw();
    try {
      const r = await api("/api/studio/lots/check", ask());
      L.check = r.error ? null : r; L.err = r.error || "";
    } catch (e) { L.err = couldnt("check it", e); }
    L.busy = false;
    if (L.open) draw();
  }
  async function put() {
    if (!await window.ask({title: "Put it in the lot bin?", html: `<p>“${esc(L.name.trim() || "My lot")}” goes in the lot bin. The Sims 2 must be closed. Undo in Tracker's changes takes it out again.</p>`, ok: "Put in the lot bin"})) return;
    L.busy = true; L.err = ""; draw();
    try {
      const r = await api("/api/studio/lots/put", ask());
      if (r.error) L.err = r.error;
      else { L.binned = L.name.trim() || "My lot"; toast(`“${L.binned}” is in the lot bin`); await load(); L.start = null; }   // (8.35: not its file name)
    } catch (e) { L.err = couldnt("put it in the lot bin", e); }
    L.busy = false;
    if (L.open) draw();
  }
  async function pack() {   // (made by the tracker in its outgoing folder, then saved by the browser like a shared file)
    L.busy = true; L.err = ""; draw();
    let r;
    try { r = await api("/api/studio/lots/sims2pack", ask()); } catch (e) { r = {error: couldnt("make the Sims2Pack", e)}; }
    L.busy = false;
    if (r.error) L.err = r.error;
    else {
      const a = Object.assign(document.createElement("a"), {href: `/api/studio/share/file?token=${r.token}`, download: r.name});
      document.body.append(a); a.click(); a.remove();
      toast(`Saving “${r.name}” where your browser keeps downloads.`, false, 8000);
    }
    if (L.open) draw();
  }
  // (plan 265) Home or Community lot: the plan stays where the new kind has this size; otherwise a size it has, asked
  // about first when something is drawn. The kind changes with the size, so No and Undo leave both as they were.
  function chooseKind(kind) {
    if (kind === L.kind) return;
    const same = L.w && L.sizes.some(s => s.kind === kind && s.depth === L.w && s.width === L.d), other = L.sizes.find(s => s.kind === kind);
    if (!same && other) return choose(other.width, other.depth, false, kind);
    const before = save();
    L.kind = kind; L.ground = new Set(); L.fut = []; L.check = null;
    if (!same) { L.w = L.d = 0; return draw(); }
    L.hist.push(before);
    draw(); preview(); later3d();
    if (L.planId || anyBuilt()) keepSoon();
  }
  function choose(tw, td, carried = false, kind = L.kind) {   // (a template's size: the plan is it turned, see toLot)
    const w = td, d = tw;
    if (!carried && anyBuilt() && (w !== L.w || d !== L.d)) {   // (8.37, item 26: the tracker's own box; nothing changes until yes)
      window.ask(kind === L.kind ? {title: "Change the size?", html: "<p>A new size clears the walls and rooms drawn on this lot.</p>", ok: "Change the size", danger: true}
        : {title: kind === "home" ? "Change to a home?" : "Change to a community lot?", html: `<p>${kind === "home" ? "Homes" : "Community lots"} don't come in this size, so this clears the walls and rooms drawn on it.</p>`, ok: "Change it", danger: true})
        .then(yes => { if (!L.open) return; if (!yes) return draw(); resize(w, d, kind); if (L.planId) keepSoon(); });
      return draw();
    }
    resize(w, d, kind);
    if (L.planId && !carried) keepSoon();   // (8.37: a kept lot is kept again at its new size, cleared)
  }
  function resize(w, d, kind = L.kind) {
    const before = L.w ? save() : null;   // (8.37, item 43: a new size can be undone)
    L.kind = kind; L.w = w; L.d = d; L.ground = new Set();
    L.up = newStoreys(); L.level = 0; L.sup = null; L.roofs = []; L.things = []; L.base = ""; L.note = ""; L.check = null; L.sel = null; L.zoom = 1;
    if (before && before !== save()) { L.hist.push(before); L.fut = []; } else if (!before) { L.hist = []; L.fut = []; }
    draw(); preview(); later3d();
  }

  // ---------------------------------------------------------------- the builder (stage 3)
  // Walls are whole-tile edges: "x,y,h" runs from corner (x, y) to (x + 1, y), "x,y,v" from (x, y) to (x, y + 1). Each
  // holds [covering on its right, on its left] going that way, as the game stores them: an h wall's right is the tile
  // above it (x, y - 1), a v wall's right is the tile (x, y). Floors are tiles "x,y" with their covering.
  const ROOF_SHAPES = [["gable", "Gable, ridge along the long side"], ["tall", "Gable, ridge along the short side"], ["hipped", "Hipped"]];
  const TOOLS = [
    {key: "room", label: "Room", hint: "Drag across the tiles for a room: walls round it and a floor inside."},
    {key: "wall", label: "Wall", hint: "Drag along the grid lines for a straight wall."},
    {key: "floor", label: "Floor", hint: "Drag across the tiles to lay floor."},
    {key: "paint", label: "Paint", hint: "Click inside a room to put the chosen walls and floor on all of it."},
    {key: "roof", label: "Roof", hint: "Drag across the tiles a roof covers. It sits on top of the walls."},
    {key: "things", label: "Things", hint: "Click inside a wall for a door or window, or on a tile for a thing."},
    {key: "erase", label: "Erase", hint: "Drag across walls, floors, things and whole roofs to take them away."},
    {key: "move", label: "Move picture", hint: "Drag the floor plan picture to line it up with the plan.", guide: true},
  ];
  // Room templates: everyday sizes in metres (1 tile = 1 m), or the player's own measurements.
  const ROOM_SIZES = [["Single bedroom", 3, 3], ["Double bedroom", 4, 4], ["Bathroom", 3, 2], ["Kitchen", 4, 3],
                      ["Living room", 5, 4], ["Dining room", 4, 3], ["Hall", 2, 4], ["Garage", 3, 6]];
  const ROOM_MOST = 30;
  const toolHint = () => (L.tool === "room" && L.roomSize
    ? `Click where the room's top left corner goes for a ${L.rw} × ${L.rd} m room. Hold to move it first.`
    : TOOLS.find(x => x.key === L.tool).hint) + (L.tool === "roof" ? " In the game, roofs show from the floor above, or with its Roof tool." : "") + groundHint();
  // (why some of the plan is darker: the template's ground too steep to level. Gentler slopes are levelled under
  // what's built, as Build mode levels them: lotwalls.level_ground)
  const groundHint = () => !L.ground.size || L.level ? "" : " The darker ground inside the dashed line is too steep to build on.";
  const STEPS = [
    {key: "scale", label: "Scale", tool: null, hint: "Click both ends of a length you know on the picture, then say how long it is."},
    {key: "inside", label: "Inside walls", tool: "room", hint: "Trace walls, then fix them, or draw the rooms over the picture."},
    {key: "outside", label: "Outside", tool: "floor", hint: "Lay paths and patios round the house."},
    {key: "decorate", label: "Decorate", tool: "paint", hint: "Choose walls and a floor, then Paint each room."},
    {key: "furnish", label: "Furnish", tool: "things", hint: "Add doors, windows and things copied from your game's own lots."},
  ];
  function steps() {   // (lots started from a floor plan only)
    if (L.start !== "plan") return "";
    return `<ol class="lm-steps" aria-label="Steps">${STEPS.map((x, i) => `<li><button type="button" class="chip-btn${L.step === x.key ? " on" : ""}" data-lm-step="${x.key}"`
      + `${L.step === x.key ? ' aria-current="step"' : ""}${x.later ? " disabled" : ""} title="${esc(x.hint)}">${i + 1}. ${x.label}</button></li>`).join("")}</ol>`;
  }
  const STOREY_NAMES = [["Ground floor", "Build on the ground floor"], ["Upstairs", "Build the storey above, over the ground floor's rooms"],
                        ["Second storey up", "Build over the rooms upstairs"], ["Third storey up", "Build over the second storey"]];
  const inUse = i => L.up[i].segs.size > 0 || L.up[i].tiles.size > 0;
  const storeyShown = i => i < 2 || inUse(i - 1) || inUse(i) || L.level === i;   // (the higher ones once there's a storey for them to stand on)
  function goStorey(i) { L.level = i; L.sup = null; }
  function tools() {
    return `<div class="lm-tools" role="toolbar" aria-label="Build">`
      + STOREY_NAMES.map(([n, tip], i) => !storeyShown(i) ? "" : `<button type="button" class="chip-btn${L.level === i ? " on" : ""}" data-lm-level="${i}" aria-pressed="${L.level === i}" aria-keyshortcuts="${i > L.level ? "PageUp" : "PageDown"}" title="${tip} (${i > L.level || i && i === L.level ? "Page Up" : "Page Down"})">${n}</button>`).join("")
      + `<span class="sc-gap"></span>${TOOLS.filter(x => !x.guide || G.img).map((x, i) => `<button type="button" class="chip-btn${L.tool === x.key ? " on" : ""}" `
      + `data-lm-tool="${x.key}" aria-pressed="${L.tool === x.key}" aria-keyshortcuts="${i + 1}" title="${esc(x.hint)} (${i + 1})">${x.label}</button>`).join("")}<span class="sc-gap"></span>`
      + `<button type="button" class="btn small" id="lmUndoStep" title="Undo the last change to the plan"${L.hist.length ? "" : " disabled"}>Undo</button>`
      + `<button type="button" class="btn small" id="lmRedoStep" title="Redo it"${L.fut.length ? "" : " disabled"}>Redo</button>`
      + `<button type="button" class="btn small" id="lmClear" title="Take everything off the plan"${anyBuilt() ? "" : " disabled"}>Clear</button></div>`
      + (L.tool === "things" ? (loadThings(), thingBar()) : "");   // (loadThings: again only for another kind or size)
  }
  // ---------------------------------------------------------------- from a real building (stage 7)
  // B.list: the buildings near the place (in metres round it, x east and y north), nearest first; B.pick the one
  // chosen; B.made what the server proposed for it, on the plan.
  const B = {place: "", list: null, credit: "", pick: "", busy: false, err: "", made: null, turn: null, again: false};
  const BUILT_SHOWN = 30;
  const bldLabel = b => {
    const what = b.name || (b.kind && b.kind !== "yes" ? b.kind[0].toUpperCase() + b.kind.slice(1).replace(/_/g, " ") : "Building");
    const lev = b.levels ? `, ${b.levels} ${b.levels === 1 ? "storey" : "storeys"}` : "";
    return `${what}${lev}, ${Math.round(b.across[0])} × ${Math.round(b.across[1])} m`;
  };
  function buildingBox() {
    const picked = B.list?.find(b => b.id === B.pick);
    if (B.made && picked && !B.again) {
      return `<div class="lm-bld" id="lmBld"><p class="hint" id="lmBldSay">${esc(bldLabel(picked))}: ${B.made.across[0]} × ${B.made.across[1]} m on the grid, `
        + `${B.made.storeys === 1 ? "one storey" : "two storeys"}${B.made.roof ? `, ${B.made.roof === "hipped" ? "a hipped" : "a gable"} roof` : ", a flat roof"}. `
        + `${Math.round(B.made.lined_up) ? `Its walls are turned ${Math.abs(Math.round(B.made.lined_up))}° to line up with the grid.` : ""}${B.made.sloping ? ` ${plural(B.made.sloping, "tile is", "tiles are")} on sloping ground, which is levelled under the house.${L.levelTested ? "" : " Lots like that go in the lot bin once levelling has been tested in the game."}` : ""}${B.made.levels > 2 ? ` OpenStreetMap gives ${B.made.levels} storeys; the Lot maker builds up to 2.` : ""}</p>`
        + `<div class="lm-go"><button type="button" class="btn small" id="lmBldTurn" title="A quarter turn, so another side faces the street"${B.busy ? " disabled" : ""}>Turn it</button>`
        + `<button type="button" class="btn small" id="lmBldAgain" title="Pick another building, or another place">Choose another</button></div>`
        + `<p class="hint lm-credit">${esc(B.credit)}</p>${facadeBox()}</div>`;
    }
    const list = B.list ? (B.list.length
      ? `<canvas id="lmBldMap" width="320" height="220" aria-label="The buildings found, round the place"></canvas>`
        + `<ul class="lm-bld-list">${B.list.slice(0, BUILT_SHOWN).map(b => `<li><button type="button" class="chip-btn${b.id === B.pick ? " on" : ""}" data-lm-bld="${esc(b.id)}" aria-pressed="${b.id === B.pick}">${esc(bldLabel(b))}</button></li>`).join("")}</ul>`
        + `<div class="lm-go"><button type="button" class="btn small primary" id="lmBldBuild"${B.pick && !B.busy ? "" : " disabled"}>Build it</button></div>`
        + `<p class="hint lm-credit">${esc(B.credit)}</p>`
      : say("No buildings there. Try another place, or check the position.")) : "";
    return `<div class="lm-bld" id="lmBld"><h4>Find the building</h4>`
      + `<div class="lm-go"><label class="lm-field">Place <input type="text" id="lmBldPlace" value="${esc(B.place)}" placeholder="An address, a postcode, 52.2022, 0.1334 or a map link" autocomplete="off"></label>`
      + `<button type="button" class="btn small primary" id="lmBldFind"${B.busy ? " disabled" : ""}>Find buildings</button>`
      + `<button type="button" class="btn small" id="lmBldOpen"${B.busy ? " disabled" : ""}>Open a map file…</button><input type="file" id="lmBldFile" accept=".osm,.json,.xml" hidden></div>`
      + say("Find buildings sends the address or position to OpenStreetMap's search and map service. A map file is one saved from openstreetmap.org with Export; it stays on this PC.")
      + (B.found && B.list ? `<p class="hint" role="status" id="lmBldFound">Found: ${esc(B.found)}</p>` : "")
      + (B.busy ? `<p class="hint" role="status">Reading the map. The map service can take up to a minute.</p>` : "") + (B.err ? errP(B.err) : "") + list + `</div>`;
  }
  function buildingMap() {   // (the outlines found, north up, the picked one filled)
    const cv = $l("#lmBldMap");
    if (!cv || !B.list?.length) return;
    const shown = B.list.slice(0, BUILT_SHOWN), pts = shown.flatMap(b => b.outline);
    const x0 = Math.min(...pts.map(p => p[0])), x1 = Math.max(...pts.map(p => p[0])), y0 = Math.min(...pts.map(p => p[1])), y1 = Math.max(...pts.map(p => p[1]));
    const k = Math.min((cv.width - 16) / Math.max(1, x1 - x0), (cv.height - 16) / Math.max(1, y1 - y0));
    const at = ([x, y]) => [8 + (x - x0) * k, cv.height - 8 - (y - y0) * k];
    const g = cv.getContext("2d");
    g.clearRect(0, 0, cv.width, cv.height);
    B.mapAt = {x0, y0, k, h: cv.height};
    for (const b of shown) {
      g.beginPath();
      for (const ring of [b.outline, ...b.holes]) ring.forEach((p, i) => { const [x, y] = at(p); i ? g.lineTo(x, y) : g.moveTo(x, y); });
      g.closePath();
      g.fillStyle = b.id === B.pick ? "rgba(70,110,170,.75)" : "rgba(120,120,120,.25)"; g.fill("evenodd");
      g.strokeStyle = b.id === B.pick ? "#2c4f86" : "rgba(80,80,80,.7)"; g.lineWidth = 1; g.stroke();
    }
  }
  const insideRing = (ring, x, y) => {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i], [xj, yj] = ring[j];
      if ((yi > y) !== (yj > y) && x < xi + (y - yi) * (xj - xi) / (yj - yi)) inside = !inside;
    }
    return inside;
  };
  function buildingAt(e) {   // (a click on the map: the building under it)
    const cv = $l("#lmBldMap"), m = B.mapAt;
    if (!cv || !m) return;
    const r = cv.getBoundingClientRect(), px = (e.clientX - r.left) * cv.width / r.width, py = (e.clientY - r.top) * cv.height / r.height;
    const x = m.x0 + (px - 8) / m.k, y = m.y0 + (m.h - 8 - py) / m.k;
    const hit = B.list.slice(0, BUILT_SHOWN).find(b => insideRing(b.outline, x, y) && !b.holes.some(hh => insideRing(hh, x, y)));
    if (hit) { B.pick = hit.id; draw(); }
  }
  async function buildingFind(ask) {
    B.busy = true; B.err = ""; draw();
    let r;
    try { r = await api("/api/studio/lots/area", ask); } catch (e) { r = {error: couldnt("read the map", e)}; }
    B.busy = false;
    if (!L.open) return;
    if (r.error) { B.err = r.error; return draw(); }
    B.list = r.buildings; B.credit = r.credit; B.found = r.found || "";
    const inside = r.centre ? r.buildings.find(b => insideRing(b.outline, 0, 0)) : null;   // (the place given is the map's middle)
    B.pick = (inside || r.buildings[0])?.id || "";
    draw();
  }
  async function buildingBuild(turn) {
    const b = B.list?.find(x => x.id === B.pick);
    if (!b) return;
    if (anyBuilt() && !B.made && !await window.ask({title: "Build it over your lot?", html: "<p>Building it replaces the walls and rooms drawn so far.</p>", ok: "Build it", danger: true})) return;
    // (8.37) Turn it builds it again: changes made since Build it are lost, so it asks first
    if (B.made && B.madeAt && JSON.stringify(planNow()) !== B.madeAt && !await window.ask({title: "Turn it?", html: "<p>Turning it builds it again, without the changes you've made since.</p>", ok: "Turn it", danger: true})) return;
    B.busy = true; B.err = ""; draw();
    let r;
    const {outline, holes, levels, height, roof, kind} = b;
    try { r = await api("/api/studio/lots/building", {hood: L.hood, kind: L.kind, turn, scale: L.roomScale, building: {outline, holes, levels, height, roof: roof || null, kind}}); }
    catch (e) { r = {error: couldnt("build it", e)}; }
    B.busy = false;
    if (!L.open) return;
    if (r.error) { B.err = r.error; B.again = true; return draw(); }
    B.made = r; B.turn = r.turn; B.again = false;
    const h0 = L.hist.length, built0 = L.w ? save() : null;   // (8.37, item 43: Build it is one Undo step)
    Object.assign(F, {corners: [], flat: null, boxes: [], say: "", drag: null});   // (a new front: its corners clicked again)
    L.up = newStoreys(); L.roofs = []; L.things = []; L.base = "";   // (so choose() starts it without asking again)
    choose(r.template[0], r.template[1]);
    const inside = new Set(r.tiles.map(([x, y]) => x + "," + y));
    for (let lev = 0; lev < r.storeys; lev++) {
      const u = L.up[lev];
      const side = (k, at) => { const w = u.segs.get(k) || [L.wall, L.wall]; w[at] = L.wall; u.segs.set(k, w); };
      for (const [x, y] of r.tiles) {
        u.tiles.set(x + "," + y, L.floor);
        if (!inside.has(x + "," + (y - 1))) side(`${x},${y},h`, 1);
        if (!inside.has(x + "," + (y + 1))) side(`${x},${y + 1},h`, 0);
        if (!inside.has((x - 1) + "," + y)) side(`${x},${y},v`, 0);
        if (!inside.has((x + 1) + "," + y)) side(`${x + 1},${y},v`, 1);
      }
    }
    if (r.roof) L.roofs = r.roofs.map(q => [...q, r.roof, r.storeys - 1]);
    L.level = 0; L.sup = null; L.check = null;
    if (!L.name) L.name = (b.name || "").replace(/[^ -~]/g, "").trim().slice(0, 40);
    if (!L.desc) L.desc = "Outline from OpenStreetMap: (c) OpenStreetMap contributors, ODbL.";
    B.madeAt = JSON.stringify(planNow());
    L.hist.length = Math.min(L.hist.length, h0);
    if (built0 && built0 !== save()) { L.hist.push(built0); L.fut = []; }
    draw(); later(); keepSoon();
  }

  // ---------------------------------------------------------------- a still from a photo or a video (stage 7)
  // A photo comes back as it is; a video opens over the Lot maker to pick the moment, then that frame comes back.
  // Either is drawn on a canvas at most 1600 pixels across. null when it can't be read or the player cancels.
  async function stillFrom(f) {
    if (f.size > 2e9) return null;
    const canvasOf = src => {
      const w = src.videoWidth || src.width, h = src.videoHeight || src.height, k = Math.min(1, 1600 / Math.max(w, h));
      const cv = Object.assign(document.createElement("canvas"), {width: Math.max(1, Math.round(w * k)), height: Math.max(1, Math.round(h * k))});
      cv.getContext("2d").drawImage(src, 0, 0, cv.width, cv.height);
      return cv;
    };
    if (!/^video\//.test(f.type)) {
      if (f.size > 40e6) return null;
      try { return canvasOf(await createImageBitmap(f)); } catch (_) { return null; }
    }
    const url = URL.createObjectURL(f), box = document.createElement("div");
    box.className = "lm-frame"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "Pick a moment in the video");
    box.innerHTML = `<p class="hint">Play or drag to the moment you want, then use that frame.</p><video id="lmFrameVideo" controls muted playsinline preload="auto"></video>`
      + `<div class="lm-go"><button type="button" class="btn small primary" id="lmFrameUse" disabled>Use this frame</button><button type="button" class="btn small" id="lmFrameCancel">Cancel</button></div>`;
    L.box.appendChild(box);
    const v = box.querySelector("video");
    v.src = url;
    try {
      return await new Promise(done => {
        v.addEventListener("loadeddata", () => { box.querySelector("#lmFrameUse").disabled = false; }, {once: true});
        v.addEventListener("error", () => done(null), {once: true});
        box.querySelector("#lmFrameUse").addEventListener("click", () => { v.pause(); done(v.videoWidth ? canvasOf(v) : null); });
        box.querySelector("#lmFrameCancel").addEventListener("click", () => done(false));   // (8.35: false, the player's Cancel: no error)
        box.addEventListener("keydown", e => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); done(false); } });
        box.querySelector("#lmFrameCancel").focus();
      });
    } finally { box.remove(); URL.revokeObjectURL(url); }
  }

  // ---------------------------------------------------------------- walls and floors like a photo's (stage 7)
  // R.img: the photo of a room; each click on it takes the colour there (the mean of a 9 by 9 patch) and asks for
  // the game's walls or floors nearest it; R.matches those (only ones in this lot's catalogue lists).
  const R = {img: null, mode: "wall", picked: null, matches: null, busy: false, err: ""};
  function roomBox() {
    if (!R.img) return `<button type="button" class="btn small" id="lmRoomOpen" title="Find your game's walls and floors like the ones in a photo">Open a photo or video…</button><input type="file" id="lmRoomFile" accept="image/*,video/*" hidden>`
      + (R.err ? errP(R.err) : "") + say("Click a wall or floor in it to find your game's nearest. It stays on this PC.");
    const list = L[R.mode === "wall" ? "walls" : "floors"], have = new Set(list.map(r => r.guid));
    const found = (R.matches || []).filter(m => have.has(m.guid));
    return `<div class="lm-go" role="group" aria-label="Match"><button type="button" class="chip-btn${R.mode === "wall" ? " on" : ""}" data-lm-room="wall" aria-pressed="${R.mode === "wall"}">Walls</button>`
      + `<button type="button" class="chip-btn${R.mode === "floor" ? " on" : ""}" data-lm-room="floor" aria-pressed="${R.mode === "floor"}">Floors</button></div>`
      + `<canvas id="lmRoomPhoto" aria-label="Your photo: click a ${R.mode} in it"></canvas>`
      + (R.busy ? loadingHtml("Finding the nearest") : R.err ? errP(R.err)
        : R.matches ? (found.length ? `<p class="hint">Nearest first. Choosing one makes it the ${R.mode} to build and paint with.</p><ul class="lm-matches">${found.map(m => `<li><button type="button" class="chip-btn${(R.mode === "wall" ? L.wall : L.floor) === m.guid ? " on" : ""}" data-lm-match="${m.guid}" title="${esc(m.name)}"><span class="lm-swatch" style="background:${/^#[0-9a-f]{6}$/.test(m.colour) ? m.colour : "transparent"}"></span>${esc(m.name)}</button></li>`).join("")}</ul>`
          : say("None of the nearest is in this lot's list. Try another spot.")) : say(`Click a ${R.mode} in the photo.`))
      + `<div class="lm-go"><button type="button" class="btn small" id="lmRoomClose">Close the photo</button></div>`;
  }
  function roomDraw() {
    const cv = $l("#lmRoomPhoto");
    if (!cv || !R.img) return;
    const k = Math.min(1, 230 / R.img.width);
    cv.width = Math.round(R.img.width * k); cv.height = Math.round(R.img.height * k);
    const g = cv.getContext("2d");
    g.drawImage(R.img, 0, 0, cv.width, cv.height);
    if (R.picked) { g.strokeStyle = "#fff"; g.lineWidth = 2; g.beginPath(); g.arc(R.picked[0] * cv.width, R.picked[1] * cv.height, 6, 0, 7); g.stroke(); }
  }
  async function roomPick(e) {
    const cv = e.target, r = cv.getBoundingClientRect(), u = (e.clientX - r.left) / r.width, v = (e.clientY - r.top) / r.height;
    const x = Math.round(u * R.img.width), y = Math.round(v * R.img.height), x0 = Math.max(0, x - 4), y0 = Math.max(0, y - 4);
    const px = R.img.getContext("2d").getImageData(x0, y0, Math.min(9, R.img.width - x0), Math.min(9, R.img.height - y0)).data, sum = [0, 0, 0];
    for (let i = 0; i < px.length; i += 4) for (let c = 0; c < 3; c++) sum[c] += px[i + c];
    const n = px.length / 4, colour = sum.map(c => Math.round(c / n));
    R.picked = [u, v]; R.busy = true; R.err = ""; R.matches = null; draw();
    let got;
    try { got = await api("/api/studio/lots/colours", {hood: L.hood, kind: R.mode, colours: [colour]}); } catch (er) { got = {error: couldnt("match the colour", er)}; }
    R.busy = false;
    if (!L.open) return;
    if (got.error) R.err = got.error; else R.matches = got.matches[0];
    draw();
  }

  // ---------------------------------------------------------------- a phone's room scan (stage 7)
  // The server lays it on the grid (studio/roomscan.py); here it joins the plan: walls kept where there are some,
  // floors in the rooms its walls close, the game's own doors and windows on their walls facing in, and things the
  // game has with the scan's words for them (fridge, toilet...). On a lot from a real building, inside its outline.
  const THING_WORDS = {fridge: /fridge|refrigerator/i, stove: /stove|oven|range/i, oven: /oven|stove/i, sink: /sink/i, toilet: /toilet/i, bath: /bath|tub/i,
                       bed: /\bbed\b/i, sofa: /sofa|couch|loveseat/i, chair: /chair/i, table: /table/i, television: /\btv\b|television/i,
                       dishwasher: /dishwasher/i, fireplace: /fireplace/i, storage: /dresser|bookcase|shel/i};
  async function scanFrom(f) {
    const bad = t => { L.scanSay = t; L.scanBad = true; draw(); };   // (8.35: shown as an error, not a hint)
    if (Array.isArray(f) && f.length === 1) f = f[0];
    if (Array.isArray(f)) {   // (rooms of one home, scanned one by one: RoomPlan keeps them in one frame, so put together)
      if (f.reduce((n, x) => n + x.size, 0) > 10e6) return bad("Couldn't use the room scan: it's over 10 MB. Try fewer rooms.");
      const rooms = [];
      for (const x of f) {
        let j;
        try { j = JSON.parse(await x.text()); } catch (e) { return bad(`Couldn't use the room scan: ${x.name} isn't a room scan saved as JSON. Choose another file.`); }
        if (j && Array.isArray(j.rooms)) rooms.push(...j.rooms); else rooms.push(j);
      }
      f = new File([JSON.stringify({rooms})], "rooms.json", {type: "application/json"});
    }
    if (f.size > 10e6) return bad("Couldn't use the room scan: it's over 10 MB. Try fewer rooms.");
    const file = await new Promise(done => { const rd = new FileReader(); rd.onload = () => done(String(rd.result).split(",")[1] || ""); rd.onerror = () => done(null); rd.readAsDataURL(f); });
    if (file === null) return bad("Couldn't read that file. Try again.");
    L.busy = true; L.scanSay = "Reading the scan…"; L.scanBad = false; draw();
    let r;
    try { r = await api("/api/studio/lots/scan", {hood: L.hood, kind: L.kind, file, scale: L.roomScale, size: L.w ? [L.d, L.w] : null}); } catch (e) { r = {error: couldnt("use the room scan", e)}; }
    L.busy = false;
    if (!L.open) return;
    if (r.error) return bad(r.error);
    if (!L.w) choose(r.template[0], r.template[1]);
    const b = B.made && B.made.template[0] === L.d && B.made.template[1] === L.w ? B.made : null;
    const dx = b ? b.at[0] - r.at[0] : 0, dy = b ? b.at[1] - r.at[1] : 0;   // (the same building: its rooms inside the outline)
    const storeys = [r, ...(r.up || [])].slice(0, STOREY_NAMES.length);   // (8.47: and those above it, each on its own storey)
    if (L.things.length || storeys.some(s => s.doors.length || s.windows.length || s.objects.length)) await loadThings();
    const before = save(), was = L.level;
    let walls = 0, doors = 0, windows = 0, things = 0, missing = 0;
    storeys.forEach((s, lev) => {
    const g = (L.up[lev] ||= newStorey());
    L.level = lev; L.sup = null;   // (okTile and held are about the storey shown)
    for (const [x, y, o] of s.walls.filter(([x, y, o]) => !lev || okSeg(`${x + dx},${y + dy},${o}`))) { const k = `${x + dx},${y + dy},${o}`; if (!g.segs.has(k)) g.segs.set(k, [L.wall, L.wall]); walls++; }
    const {reg, outside} = regions(g.segs);
    const inRoom = (x, y) => reg.has(x + "," + y) && reg.get(x + "," + y) !== outside;
    for (let x = r.at[0] + dx; x < r.at[0] + dx + r.across[0]; x++) for (let y = r.at[1] + dy; y < r.at[1] + dy + r.across[1]; y++)
      if (inRoom(x, y) && !g.tiles.has(x + "," + y) && (!lev || okTile(x, y))) g.tiles.set(x + "," + y, L.floor);
    const pick = (k, want) => (L.offer || []).find(r2 => r2.kind === k && r2.key === want) || (L.offer || []).find(r2 => r2.kind === k);
    const onWall = (o, x, y, side) => {   // (the game's door or window on edge (x, y, side), on its tile in the room)
      const t = side === "h" ? (inRoom(x, y) ? {x, y, dir: 0} : {x, y: y - 1, dir: 4}) : (inRoom(x, y) ? {x, y, dir: 6} : {x: x - 1, y, dir: 2});
      Object.assign(t, {key: o.key, kind: o.kind, level: lev});
      if (!g.segs.has(wallKey(t)) || L.things.some(u => u.level === lev && kindOf(u) !== "thing" && wallKey(u) === wallKey(t))
          || thingTiles(t).some(([i, j]) => i < 0 || j < 0 || i >= L.w || j >= L.d - STREET || takenAt(i, j, lev))) return false;
      L.things.push(t); return true;
    };
    for (const [kind, list] of [["door", s.doors], ["window", s.windows]]) {
      const o = pick(kind, F[kind]);
      for (const [x, y, side, n] of list) {
        if (!o) { missing++; continue; }
        for (let i = 0; i < (kind === "door" ? 1 : n); i++) {   // (a wide window: one of the game's a metre along its wall)
          const k = i - Math.floor(((kind === "door" ? 1 : n) - 1) / 2), X = x + dx + (side === "h" ? k : 0), Y = y + dy + (side === "v" ? k : 0);
          if (onWall(o, X, Y, side)) kind === "door" ? doors++ : windows++;
        }
      }
    }
    for (const [x, y, word] of s.objects) {
      const o = word && (L.offer || []).find(r2 => r2.kind === "thing" && THING_WORDS[word]?.test(plainName(r2)));
      const X = x + dx, Y = y + dy;
      if (!o || !okTile(X, Y) || takenAt(X, Y, lev) || lev && !g.tiles.has(X + "," + Y)) { missing++; continue; }
      L.things.push({key: o.key, kind: o.kind, x: X, y: Y, dir: 0, level: lev}); things++;
    }
    });
    L.level = was; L.sup = null;
    L.scanSay = `From the scan, ${r.across[0]} × ${r.across[1]} m: ${storeys.length > 1 ? `${storeys.length} storeys, ` : ""}${plural(walls, "wall", "walls")}, ${plural(doors, "door", "doors")}, ${plural(windows, "window", "windows")} and ${plural(things, "thing", "things")}`
      + `${missing ? `; ${missing} left off (not in your game's lists, or no room for it)` : ""}.${r.storeys > storeys.length ? ` It has more storeys: ${storeys.length > 1 ? `the lowest ${storeys.length} are` : "the ground floor's"} taken.` : ""}${storeys.length > 1 ? " Add stairs with Things: a scan doesn't say how they turn." : ""}`
      + `${b ? " Put inside the building's outline." : ""} Undo takes it off.`;
    L.level = 0;
    changed(before);
  }

  // ---------------------------------------------------------------- the front from the player's photo (stage 7)
  // F.corners: the front wall's corners clicked on the photo (bottom left, bottom right, top right, top left, in its
  // pixels); F.flat the wall made flat at its size on the plan (PER_M pixels a metre, 3 m a storey); F.boxes the
  // windows and doors dragged over it, [u0, v0, u1, v1, "window" | "door"] in 0-1 across and down.
  const F = {img: null, name: "", corners: [], flat: null, boxes: [], mode: "window", drag: null, say: ""};
  const PER_M = 40, STOREY_M = 3, CORNER_NAMES = ["bottom left", "bottom right", "top right", "top left"];
  function front() {   // (the building's front on the plan: for each column, its tile nearest the street, a storey)
    const r = B.made;
    if (!r) return null;
    const xs = r.tiles.map(t => t[0]), x0 = Math.min(...xs), x1 = Math.max(...xs), near = new Map();
    for (const [x, y] of r.tiles) if (!near.has(x) || y > near.get(x)) near.set(x, y);
    return {x0, x1, near, storeys: r.storeys, w: x1 - x0 + 1, h: r.storeys * STOREY_M};
  }
  function facadeBox() {
    const fr = front();
    if (!fr) return "";
    const head = `<h4>Windows and doors from your photo</h4>`;
    if (!F.img) return head + `<div class="lm-go"><button type="button" class="btn small" id="lmFacOpen">Open a photo or video of the front…</button><input type="file" id="lmFacFile" accept="image/*,video/*" hidden></div>`
      + say("A photo of the side facing the street, taken from in front. It stays on this PC.");
    if (F.corners.length < 4) return head + `<canvas id="lmFacPhoto" aria-label="Your photo: click the front wall's corners"></canvas>`
      + `<p class="hint" role="status" id="lmFacSay">Click the front wall's ${CORNER_NAMES[F.corners.length]} corner${F.corners.length ? "" : ", at the ground"}.</p>`
      + `<div class="lm-go"><button type="button" class="btn small" id="lmFacAgain">Start again</button></div>`;
    const n = k => F.boxes.filter(b => b[4] === k).length;
    return head + `<div class="lm-go" role="group" aria-label="Mark"><button type="button" class="chip-btn${F.mode === "window" ? " on" : ""}" data-lm-fac="window" aria-pressed="${F.mode === "window"}">Windows</button>`
      + `<button type="button" class="chip-btn${F.mode === "door" ? " on" : ""}" data-lm-fac="door" aria-pressed="${F.mode === "door"}">Doors</button></div>`
      + facadeKinds()
      + `<canvas id="lmFacFlat" aria-label="The front, made flat: drag over each window or door"></canvas>`
      + `<p class="hint" id="lmFacSay">${esc(F.say || `The front made flat, ${fr.w} × ${fr.h} m. Drag over each ${F.mode}. ${plural(n("window"), "window", "windows")} and ${plural(n("door"), "door", "doors")} marked.`)}</p>`
      + `<div class="lm-go"><button type="button" class="btn small primary" id="lmFacPut"${F.boxes.length ? "" : " disabled"}>Put them on the plan</button>`
      + `<button type="button" class="btn small" id="lmFacUndo"${F.boxes.length ? "" : " disabled"}>Take the last off</button>`
      + `<button type="button" class="btn small" id="lmFacAgain">Start again</button></div>`;
  }
  function facadeKinds() {   // (which of the game's own windows and doors to use)
    if (!L.offer) return say("Reading your game's own windows and doors…");
    const sel = (k, id, label) => {
      const rows = L.offer.filter(r => r.kind === k);
      if (!rows.length) return "";
      if (!rows.some(r => r.key === F[k])) F[k] = rows[0].key;
      return `<label class="lm-field">${label} <select id="${id}">${rows.map(r => `<option value="${esc(r.key)}"${r.key === F[k] ? " selected" : ""}>${esc(r.name)}</option>`).join("")}</select></label>`;
    };
    return `<div class="lm-go">${sel("window", "lmFacWindow", "Window")}${sel("door", "lmFacDoor", "Door")}</div>`;
  }
  async function facadeFrom(f) {
    const cv = await stillFrom(f);
    if (!L.open) return;
    if (!cv) { B.err = cv === null ? PHOTO_ERR : ""; return draw(); }
    Object.assign(F, {img: cv, name: f.name || "Photo", corners: [], flat: null, boxes: [], say: ""});
    B.err = ""; draw();
  }
  function squareToQuad(q) {   // (the unit square's (0,0), (1,0), (1,1), (0,1) onto q's four points: Heckbert's mapping)
    const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = q;
    const dx1 = x1 - x2, dx2 = x3 - x2, dx3 = x0 - x1 + x2 - x3, dy1 = y1 - y2, dy2 = y3 - y2, dy3 = y0 - y1 + y2 - y3;
    let g = 0, h = 0;
    if (Math.abs(dx3) > 1e-9 || Math.abs(dy3) > 1e-9) {
      const den = dx1 * dy2 - dx2 * dy1;
      g = (dx3 * dy2 - dx2 * dy3) / den; h = (dx1 * dy3 - dx3 * dy1) / den;
    }
    const a = x1 - x0 + g * x1, b = x3 - x0 + h * x3, d = y1 - y0 + g * y1, e = y3 - y0 + h * y3;
    return (u, v) => { const w = g * u + h * v + 1; return [(a * u + b * v + x0) / w, (d * u + e * v + y0) / w]; };
  }
  function facadeFlat() {   // (the photo inside the four corners, made flat at the front's size)
    const fr = front(), [bl, br, tr, tl] = F.corners, map = squareToQuad([tl, tr, br, bl]);
    const k = Math.min(PER_M, 1200 / fr.w, 600 / fr.h), W = Math.max(8, Math.round(fr.w * k)), H = Math.max(8, Math.round(fr.h * k));
    const src = F.img.getContext("2d").getImageData(0, 0, F.img.width, F.img.height), out = new ImageData(W, H);
    for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) {
      const [x, y] = map((i + .5) / W, (j + .5) / H), sx = Math.min(F.img.width - 1, Math.max(0, Math.round(x))), sy = Math.min(F.img.height - 1, Math.max(0, Math.round(y)));
      const a = 4 * (sy * F.img.width + sx), b = 4 * (j * W + i);
      out.data[b] = src.data[a]; out.data[b + 1] = src.data[a + 1]; out.data[b + 2] = src.data[a + 2]; out.data[b + 3] = 255;
    }
    const cv = Object.assign(document.createElement("canvas"), {width: W, height: H});
    cv.getContext("2d").putImageData(out, 0, 0);
    F.flat = cv;
  }
  function facadeDraw() {
    const ph = $l("#lmFacPhoto");
    if (ph && F.img) {
      const k = Math.min(1, 420 / F.img.width);
      ph.width = Math.round(F.img.width * k); ph.height = Math.round(F.img.height * k); F.shown = k;
      const g = ph.getContext("2d");
      g.drawImage(F.img, 0, 0, ph.width, ph.height);
      g.fillStyle = "#c0392b"; g.strokeStyle = "#c0392b"; g.lineWidth = 2; g.beginPath();
      F.corners.forEach(([x, y], i) => { i ? g.lineTo(x * k, y * k) : g.moveTo(x * k, y * k); });
      g.stroke();
      for (const [x, y] of F.corners) { g.beginPath(); g.arc(x * k, y * k, 4, 0, 7); g.fill(); }
    }
    const fl = $l("#lmFacFlat");
    if (fl && F.flat) {
      const fr = front();
      fl.width = F.flat.width; fl.height = F.flat.height;
      const g = fl.getContext("2d");
      g.drawImage(F.flat, 0, 0);
      g.strokeStyle = "rgba(255,255,255,.45)"; g.lineWidth = 1;   // (the tiles along it, and the storeys)
      for (let i = 1; i < fr.w; i++) { g.beginPath(); g.moveTo(i * fl.width / fr.w + .5, 0); g.lineTo(i * fl.width / fr.w + .5, fl.height); g.stroke(); }
      for (let i = 1; i < fr.storeys; i++) { g.beginPath(); g.moveTo(0, i * fl.height / fr.storeys + .5); g.lineTo(fl.width, i * fl.height / fr.storeys + .5); g.stroke(); }
      for (const [u0, v0, u1, v1, k] of [...F.boxes, ...(F.drag ? [F.drag] : [])]) {
        g.strokeStyle = k === "door" ? "#e0a050" : "#7fc4f0"; g.lineWidth = 2;
        g.strokeRect(u0 * fl.width, v0 * fl.height, (u1 - u0) * fl.width, (v1 - v0) * fl.height);
      }
    }
  }
  const facAt = (e, cv) => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };
  function facadeDown(e) {
    if (e.target.id === "lmFacPhoto") {
      const [u, v] = facAt(e, e.target);
      F.corners.push([u * F.img.width, v * F.img.height]);
      if (F.corners.length === 4) facadeFlat();
      return draw();
    }
    const [u, v] = facAt(e, e.target);
    F.drag = [u, v, u, v, F.mode, u, v];
    e.target.setPointerCapture?.(e.pointerId);
  }
  function facadeMove(e) {
    const cv = $l("#lmFacFlat");
    if (!F.drag || !cv) return;
    const [u, v] = facAt(e, cv).map(z => Math.min(1, Math.max(0, z))), [, , , , k, su, sv] = F.drag;
    F.drag = [Math.min(su, u), Math.min(sv, v), Math.max(su, u), Math.max(sv, v), k, su, sv];
    facadeDraw();
  }
  function facadeUp(e) {
    if (!F.drag) return;
    facadeMove(e);
    const [u0, v0, u1, v1, k] = F.drag, fr = front();
    F.drag = null;
    if ((u1 - u0) * fr.w >= 0.3 && (v1 - v0) * fr.h >= 0.3) F.boxes.push([u0, v0, u1, v1, k]);   // (a click, not a box: nothing)
    F.say = ""; draw();
  }
  function facadePut() {   // (each box: the game's own window or door, on the front wall of the tile behind it)
    const fr = front(), want = k => (L.offer || []).find(r => r.kind === k && r.key === F[k]) || (L.offer || []).find(r => r.kind === k);
    if (!L.offer) { F.say = "Reading your game's own windows and doors. Try again in a moment."; loadThings(); return draw(); }
    const before = save();
    let put = 0, skipped = 0;
    for (const [u0, v0, u1, v1, k] of F.boxes) {
      const o = want(k), level = Math.max(0, Math.min(fr.storeys - 1, fr.storeys - 1 - Math.floor((v0 + v1) / 2 * fr.storeys)));
      if (!o || k === "door" && level) { skipped++; continue; }
      const wide = (u1 - u0) * fr.w, n = k === "door" ? 1 : Math.max(1, Math.round(wide)), mid = (u0 + u1) / 2 * fr.w;
      for (let i = 0; i < n; i++) {
        const x = fr.x0 + Math.min(fr.w - 1, Math.max(0, Math.floor(mid - n / 2 + i + .5))), y = fr.near.get(x);
        const t = {key: o.key, kind: o.kind, x, y, dir: 4, level};   // (facing the street: its wall behind it, on the tile's street side)
        const clash = y === undefined || !L.up[level].segs.has(wallKey(t))
          || L.things.some(u => u.level === level && kindOf(u) !== "thing" && wallKey(u) === wallKey(t))
          || thingTiles(t).some(([i2, j2]) => j2 >= L.d - STREET || takenAt(i2, j2, level));
        if (clash) { skipped++; continue; }
        L.things.push(t); put++;
      }
    }
    F.say = `${plural(put, "window or door", "windows and doors")} put on the front${skipped ? `; ${skipped} left off (a door upstairs, a bit of wall already taken, or no wall there)` : ""}. Undo takes them off.`;
    changed(before);
  }

  // ---------------------------------------------------------------- doors, windows and things (stage 4)
  // Each is copied from one of the game's own bin lots (studio/lotthings.py). On the plan: L.things [{key, x, y (the
  // plan tile of its lead), dir (the game's direction), level}]. The game's direction 2 faces the lot's +y, which is
  // the plan's left; a door or window has its wall behind it, and a door's second part is across that wall.
  const THING_KINDS = [["stairs", "Stairs"], ["steps", "Porch steps"], ["door", "Doors"], ["window", "Windows"], ["thing", "Things"]];
  const FRONT = {2: [-1, 0], 4: [0, -1], 6: [1, 0], 0: [0, 1]};    // (a thing's front, as a step on the plan)
  const TURN_NEXT = {4: 6, 6: 0, 0: 2, 2: 4};                      // (a quarter turn clockwise on the plan)
  const DIRECTIONS_OK = new Set([0, 2, 4, 6]);                     // (the game's four directions)
  const FACES = {0: "Faces the street", 4: "Faces the back", 2: "Faces left", 6: "Faces right"};   // (8.37: the way the next thing faces, on the plan)
  const asThing = k => k === "stairs" || k === "steps" ? "thing" : k;   // (both are placed, turned and moved as things are: lotmaker/stairs.js, foundation.js)
  const kindOf = t => asThing((L.offer || []).find(r => r.key === t.key)?.kind || t.kind || "thing");
  const behind = (t) => { const [dx, dy] = FRONT[t.dir]; return [-dx, -dy]; };
  function wallKey(t) {   // (the wall a door or window is on: the edge of its tile behind it)
    const [bx, by] = behind(t);
    return bx ? `${t.x + (bx > 0)},${t.y},v` : `${t.x},${t.y + (by > 0)},h`;
  }
  function thingTiles(t) {   // (the tiles it takes: each part's offset from the lead in the lot's axes, turned with it, r36)
    if (isSteps(t)) return flights(t).map(f => f.step);
    const row = (L.offer || []).find(r => r.key === t.key);
    if (row && row.parts && row.parts.length > 1 && DIRECTIONS_OK.has(row.dir)) {
      const steps = (((t.dir - row.dir) / 2) % 4 + 4) % 4;
      return row.parts.filter((_, i) => !row.storeys?.[i]).map(([dx, dy]) => { for (let i = 0; i < steps; i++) [dx, dy] = [dy, -dx]; return [t.x - dy, t.y - dx]; });
    }
    if (kindOf(t) !== "door") return [[t.x, t.y]];
    const [bx, by] = behind(t);
    return [[t.x, t.y], [t.x + bx, t.y + by]];
  }
  const takenAt = (x, y, lev) => L.things.some(t => t.level === lev && thingTiles(t).some(([i, j]) => i === x && j === y)) || (lev ? stairsOver(x, y, lev) : stepsFoot(x, y));
  function thingBar() {
    const sel = L.offer ? `<label class="lm-field">Thing <select id="lmThing">${thingGroups().map(([n, rows]) => {
      return rows.length ? `<optgroup label="${n}">${rows.map(r => `<option value="${esc(r.key)}"${r.key === L.thingKey ? " selected" : ""}>${esc(thingLabel(r))}</option>`).join("")}</optgroup>` : "";
    }).join("")}</select></label>` : "";
    const one = (L.offer || []).find(r => r.key === L.thingKey);
    return `<div class="lm-tools" role="toolbar" aria-label="Things">`
      + (L.offerErr ? errP(L.offerErr) : !L.offer ? say("Reading your game's own lots…") : !L.offer.length ? say("None of your game's own lots has things that fit this size of lot.") : sel
        + `<button type="button" class="btn small" id="lmThingTurn" title="Turn it a quarter (R)"${one && asThing(one.kind) === "thing" ? "" : " disabled"}>Turn</button>`
        + (one && asThing(one.kind) === "thing" ? ` <span class="hint" id="lmThingFace" role="status">${one.kind === "stairs" ? stairsFace(one, L.thingDir) : ({steps: GOES_DOWN}[one.kind] || FACES)[L.thingDir] || ""}</span>` : ""))
      + `</div>`;
  }
  async function loadThings() {
    const want = `${L.kind}/${L.d}/${L.w}`;
    if (L.offerFor === want) return;
    L.offerFor = want; L.offer = null; L.offerErr = "";
    try {
      const r = await api(`/api/studio/lots/things.json?hood=${encodeURIComponent(L.hood)}&kind=${L.kind}&width=${L.d}&depth=${L.w}`);
      if (L.offerFor !== want) return;
      if (r.error) L.offerErr = r.error; else { L.offer = r.things; L.thingsTested = !!r.tested; }
      if (L.offer && !L.offer.some(o => o.key === L.thingKey)) L.thingKey = (L.offer.find(o => o.kind === "door") || L.offer[0])?.key || "";
    } catch (e) { if (L.offerFor === want) L.offerErr = couldnt("read your game's own lots", e); }
    if (L.open && L.start) draw();
  }
  function addThing(p) {
    const o = (L.offer || []).find(r => r.key === L.thingKey);
    if (!o) return "Choose a door, window or thing first.";
    const [x, y] = tileOf(p);
    if (o.kind === "steps" && L.level) return "Porch steps go on the ground floor. Choose Ground floor first.";
    if (o.kind === "stairs" && L.level && !(L.level + 1 < STOREYS && inUse(L.level + 1))) return L.level === 1 ? "Stairs climb to the floor above. Choose Ground floor first, or build another floor over this one." : "Stairs climb to the floor above, and there's none over this one.";
    if (!okTile(x, y)) return upMsg("Things go on the tiles you can build on.", "Upstairs, things go over the ground floor's rooms.");
    if (L.level && !L.tiles.has(x + "," + y)) return "Upstairs, things go on a floor.";   // (the game's lots have none in mid-air: audit 20 Dec)
    if (takenAt(x, y, L.level)) return "Something's already on that tile.";
    if (asThing(o.kind) === "thing") {   // (8.37: every tile a bigger thing takes is checked, not only the one clicked)
      const t = {key: o.key, kind: o.kind, x, y, dir: L.thingDir, level: L.level};
      if (isSteps(t)) stepsTurned(t);
      const tiles = thingTiles(t);
      if (tiles.some(([i, j]) => !okTile(i, j) || L.level && !L.tiles.has(i + "," + j)))
        return upMsg("That doesn't fit on the tiles you can build on there. Turn it, or click further in.", "Upstairs, all of it has to go on a floor. Turn it, or click further in.");
      if (tiles.some(([i, j]) => takenAt(i, j, L.level))) return "Something's already where that would go.";
      const has = new Set(tiles.map(([i, j]) => i + "," + j));
      if (tiles.some(([i, j]) => has.has((i + 1) + "," + j) && L.segs.has(`${i + 1},${j},v`) || has.has(i + "," + (j + 1)) && L.segs.has(`${i},${j + 1},h`)))
        return "That would go across a wall. Turn it, or put it on one side of the wall.";
      const why = stairsProblem(t) || stepsProblem(t);
      if (why) return why;
      L.things.push(t); return "";
    }
    const fx = p[0] - x, fy = p[1] - y;   // (the nearest side of the tile with a wall on it)
    const sides = [[2, 1 - fx], [6, fx], [4, 1 - fy], [0, fy]].map(([dir, far]) => ({dir, far, t: {key: o.key, kind: o.kind, x, y, dir, level: L.level}}))
      .filter(s => L.segs.has(wallKey(s.t))).sort((a, b) => a.far - b.far);
    if (!sides.length) return `${o.kind === "door" ? "Doors" : "Windows"} go on a wall: click inside a tile next to one.`;
    const t = sides[0].t;
    if (L.things.some(u => u.level === t.level && kindOf(u) !== "thing" && wallKey(u) === wallKey(t))) return "That bit of wall already has a door or window.";
    if (thingTiles(t).some(([i, j]) => i < 0 || j < 0 || i >= L.w || j >= L.d - STREET || takenAt(i, j, t.level))) return "The other side of that wall isn't free.";
    L.things.push(t);
    return "";
  }
  function thingsText() {
    if (!L.things.length) return "None";
    const n = k => L.things.filter(t => kindOf(t) === k).length;
    const st = L.things.filter(isStairs).length, ps = L.things.filter(isSteps).length;
    return [plural(st, "staircase", "staircases"), plural(ps, "set of porch steps", "sets of porch steps"), plural(n("door"), "door", "doors"), plural(n("window"), "window", "windows"), plural(n("thing") - st - ps, "thing", "things")].filter(s => !s.startsWith("0 ")).join(", ");
  }
  function thingsDraw(g, t) {
    const X = v => t + v * t;
    for (const th of L.things) {
      if (isStairs(th)) { stairsDraw(g, t, th); continue; }
      if (isSteps(th)) { stepsDraw(g, t, th); continue; }
      if (th.level !== L.level) continue;
      const k = kindOf(th);
      if (k === "thing") {
        const on = thingTiles(th), xs = on.map(p => p[0]), ys = on.map(p => p[1]), x0 = Math.min(...xs), y0 = Math.min(...ys);
        const w = Math.max(...xs) - x0 + 1, h = Math.max(...ys) - y0 + 1, [dx, dy] = FRONT[th.dir];   // (its front: a light bar on that side)
        // (8.47: over every tile it takes, in one piece where they make a block)
        for (const [x, y, a, b] of on.length === w * h ? [[x0, y0, w, h]] : on.map(p => [...p, 1, 1])) {
          g.fillStyle = "#8a6d4a"; g.fillRect(X(x) + t * .15, X(y) + t * .15, t * (a - .3), t * (b - .3));
          g.fillStyle = "#f2efe6";
          g.fillRect(X(x) + t * (dx > 0 ? a - .3 : .2), X(y) + t * (dy > 0 ? b - .3 : .2), t * (dx ? .1 : a - .4), t * (dy ? .1 : b - .4));
        }
        continue;
      }
      const [x, y, o] = wallKey(th).split(","), A = [X(+x), X(+y)], B = [X(+x + (o === "h")), X(+y + (o === "v"))];
      g.strokeStyle = k === "door" ? "#b07a3e" : "#8ec3e6"; g.lineWidth = Math.max(2, t / 3);
      g.beginPath(); g.moveTo(A[0] + (B[0] - A[0]) * .15, A[1] + (B[1] - A[1]) * .15); g.lineTo(A[0] + (B[0] - A[0]) * .85, A[1] + (B[1] - A[1]) * .85); g.stroke();
    }
  }
  const CLEAR_EDGE = 2, CLEAR_STREET = STREET + 1;   // (lotwalls.EDGE and FRONT: clear of the sides and back, and of the street edge)
  const area = () => L.w - 2 * CLEAR_EDGE < 2 || L.d - CLEAR_EDGE - CLEAR_STREET < 2 ? null : [CLEAR_EDGE, CLEAR_EDGE, L.w - CLEAR_EDGE, L.d - CLEAR_STREET];
  function supported(lev = L.level) {   // (upstairs: the tiles over a ground-floor floor or inside a ground-floor room)
    const g = L.up[Math.max(0, lev - 1)], out = new Set(g.tiles.keys());
    if (g.segs.size) { const {reg, outside} = regions(g.segs); for (const [k, r] of reg) if (r !== outside) out.add(k); }
    return out;
  }
  const held = k => (L.sup ||= supported()).has(k);
  function adrift(lev = L.level) {   // (8.37: upstairs floor tiles and walls left over nothing, after a ground-floor change)
    const sup = supported(lev), u = L.up[lev];
    const tiles = [...u.tiles.keys()].filter(k => !sup.has(k));
    const walls = [...u.segs.keys()].filter(k => {
      if (L.up[lev - 1].segs.has(k)) return false;
      const [x, y, o] = k.split(","), X = +x, Y = +y;
      return !(o === "h" ? [[X, Y - 1], [X, Y]] : [[X - 1, Y], [X, Y]]).some(([i, j]) => sup.has(i + "," + j));
    });
    return {tiles, walls};
  }
  function adriftText() {
    const all = L.up.map((_, i) => i ? adrift(i) : {tiles: [], walls: []}), tiles = all.flatMap(a => a.tiles), walls = all.flatMap(a => a.walls);
    if (!tiles.length && !walls.length) return "";
    const what = [tiles.length ? plural(tiles.length, "floor tile", "floor tiles") : "", walls.length ? plural(walls.length, "wall", "walls") : ""].filter(Boolean).join(" and ");
    return `${what} upstairs ${tiles.length + walls.length === 1 ? "is" : "are"} over nothing. Build under ${tiles.length + walls.length === 1 ? "it" : "them"}, or erase ${tiles.length + walls.length === 1 ? "it" : "them"}.`;
  }
  function okTile(x, y) {
    const a = area();
    return !!a && x >= a[0] && x < a[2] && y >= a[1] && y < a[3] && !L.ground.has(x + "," + y) && (!L.level || held(x + "," + y));
  }
  const upMsg = (ground, upstairs) => L.level ? upstairs : ground;
  function okSeg(k) {   // (inside the area, and every tile the wall touches flat)
    const a = area(), [x, y, o] = k.split(","), X = +x, Y = +y;
    if (!a || X < a[0] || Y < a[1] || X + (o === "h") > a[2] || Y + (o === "v") > a[3]) return false;
    const near = o === "h" ? [[X, Y - 1], [X, Y]] : [[X - 1, Y], [X, Y]];
    if (L.level && !L.up[L.level - 1].segs.has(k) && !near.some(([i, j]) => held(i + "," + j))) return false;   // (upstairs: over a wall or a floor)
    return near.every(([i, j]) => i < a[0] || j < a[1] || i >= a[2] || j >= a[3] || !L.ground.has(i + "," + j));
  }
  // (8.37: with the storey it was on, so Undo and Redo show the storey they change)
  const planNow = () => [L.up.map(u => [[...u.segs], [...u.tiles]]), L.roofs, L.things, L.base];
  // (8.37, item 43: with the lot's size and where the floor plan picture sits, so Undo covers those too)
  const save = () => JSON.stringify([...planNow(), L.level, L.w, L.d, G.img ? [G.x, G.y, G.s, G.n] : null, L.kind]);   // (plan 265: and which kind of lot it is)
  function restore(st) {
    const [u, r, th, base, lev, w, d, gd, kind] = JSON.parse(st);
    L.up = u.map(([s, t]) => ({segs: new Map(s), tiles: new Map(t)})); L.roofs = r || []; L.things = th || []; L.base = base || ""; L.sup = null;
    if (lev >= 0 && lev < STOREYS) L.level = lev;
    if (w && d && (w !== L.w || d !== L.d || kind !== L.kind)) { L.kind = kind; L.w = w; L.d = d; L.ground = new Set(); preview(); later3d(); }
    if (gd && G.img && gd[3] === G.n) { movePicture(gd[0] - G.x, gd[1] - G.y); G.s = gd[2]; }
  }
  function changed(before) {
    if (before === save()) return;
    L.hist.push(before); if (L.hist.length > Studio.UNDO) L.hist.shift();
    L.sup = null;
    L.fut = []; L.check = null;
    draw(); later(); keepSoon();
  }
  let laterT = 0;
  const later = () => { clearTimeout(laterT); laterT = setTimeout(preview, 300); later3d(); };

  function at(e) {   // (the pointer in tiles, on the plan)
    const r = $l("#lmPlan").getBoundingClientRect(), t = L.pt || 1;
    return [(e.clientX - r.left) / t - 1, (e.clientY - r.top) / t - 1];
  }
  const tileOf = p => [Math.floor(p[0]), Math.floor(p[1])];
  const cornerOf = p => [Math.round(p[0]), Math.round(p[1])];
  function rect(d) {
    if (d.tool === "room" && L.roomSize) { const [x, y] = tileOf(d.now); return [x, y, x + L.rw - 1, y + L.rd - 1]; }   // (a sized room, its corner under the pointer)
    const a = tileOf(d.from), b = tileOf(d.now);
    return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
  }
  function wallLine(d) {   // (from the corner pressed, straight across or down, whichever is longer)
    const p = cornerOf(d.from), q = cornerOf(d.now);
    return Math.abs(q[0] - p[0]) >= Math.abs(q[1] - p[1]) ? [p, [q[0], p[1]]] : [p, [p[0], q[1]]];
  }
  function segsOf(p, q) {
    const out = [];
    if (p[1] === q[1]) for (let x = Math.min(p[0], q[0]); x < Math.max(p[0], q[0]); x++) out.push(`${x},${p[1]},h`);
    else for (let y = Math.min(p[1], q[1]); y < Math.max(p[1], q[1]); y++) out.push(`${p[0]},${y},v`);
    return out;
  }
  function addRoom([x0, y0, x1, y1]) {
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) if (!okTile(x, y)) return upMsg(`A room goes on ground that isn't too steep, at least 2 tiles from the sides and back and a tile back from the street (the clear part of the plan).`,
                                                                                          "Upstairs, a room goes over the ground floor's rooms or floors.");
    const side = (k, inside) => {   // (inside: 0 = the room is on the wall's right, 1 = its left)
      const s = L.segs.get(k) || [L.wall, L.wall];
      s[inside] = L.wall; L.segs.set(k, s);
    };
    for (let x = x0; x <= x1; x++) { side(`${x},${y0},h`, 1); side(`${x},${y1 + 1},h`, 0); }
    for (let y = y0; y <= y1; y++) { side(`${x0},${y},v`, 0); side(`${x1 + 1},${y},v`, 1); }
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) L.tiles.set(x + "," + y, L.floor);
    return "";
  }
  function addWall(p, q) {
    const ks = segsOf(p, q);
    if (!ks.length) return "";
    if (!ks.every(okSeg)) return upMsg(`Walls go on ground that isn't too steep, at least 2 tiles from the sides and back and a tile back from the street (the clear part of the plan).`,
                                       "Upstairs, walls go over the ground floor's walls, rooms or floors.");
    for (const k of ks) if (!L.segs.has(k)) L.segs.set(k, [L.wall, L.wall]);
    return "";
  }
  function addFloor([x0, y0, x1, y1]) {   // (8.37: a drag partly off the clear part keeps what was laid, {note, partial})
    let skipped = 0, laid = 0;
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) okTile(x, y) ? (L.tiles.set(x + "," + y, L.floor), laid++) : skipped++;
    if (!skipped) return "";
    if (!laid) return upMsg("Floor goes only on the clear part of the plan.", "Upstairs, floor goes only over the ground floor's rooms or floors.");
    return {partial: true, note: upMsg("Floor goes only on the clear part of the plan; the rest was left.",
                                       "Upstairs, floor goes only over the ground floor's rooms or floors; the rest was left.")};
  }
  const ROOFS_MOST = 64;   // (lotwalls.ROOF_MOST)
  function addRoof([x0, y0, x1, y1]) {
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) if (!okTile(x, y)) return upMsg(`A roof goes over ground that isn't too steep, at least 2 tiles from the sides and back and a tile back from the street (the clear part of the plan).`,
                                                                                          "Upstairs, a roof goes over the ground floor's rooms or floors.");
    if (!roofFits([x0, y0, x1, y1, L.roofShape])) return `A mansard roof needs at least ${MANSARD_LEAST} tiles each way. Drag further, or choose another shape.`;
    const same = L.roofs.findIndex(r => r[0] === x0 && r[1] === y0 && r[2] === x1 && r[3] === y1 && r[5] === L.level);
    if (same >= 0) { L.roofs[same] = [x0, y0, x1, y1, L.roofShape, L.level]; return ""; }
    if (L.roofs.length >= ROOFS_MOST) return `A lot can have up to ${ROOFS_MOST} roofs.`;
    L.roofs.push([x0, y0, x1, y1, L.roofShape, L.level]);   // (a roof sits on the storey it's drawn on)
    return "";
  }
  function erase([x0, y0, x1, y1]) {
    L.roofs = L.roofs.filter(r => r[5] !== L.level || !(r[0] >= x0 && r[1] >= y0 && r[2] <= x1 && r[3] <= y1));
    L.things = L.things.filter(t => t.level !== L.level || !thingTiles(t).some(([x, y]) => x >= x0 && x <= x1 && y >= y0 && y <= y1));
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) L.tiles.delete(x + "," + y);
    for (const k of [...L.segs.keys()]) {
      const [x, y, o] = k.split(","), X = +x, Y = +y, X1 = X + (o === "h"), Y1 = Y + (o === "v");
      if (X >= x0 && X1 <= x1 + 1 && Y >= y0 && Y1 <= y1 + 1) L.segs.delete(k);
    }
    // (8.37) a door or window whose wall was erased goes with it, not left in mid-air
    L.things = L.things.filter(t => t.level !== L.level || kindOf(t) === "thing" || L.segs.has(wallKey(t)));
    return "";
  }
  function regions(segs = L.segs) {   // ({tile: region}, the region that reaches the edge): tiles joined across sides with no wall
    const reg = new Map();
    let n = 0, outside = -1;
    for (let sx = 0; sx < L.w; sx++) for (let sy = 0; sy < L.d; sy++) {
      if (reg.has(sx + "," + sy)) continue;
      const id = n++, todo = [[sx, sy]];
      reg.set(sx + "," + sy, id);
      while (todo.length) {
        const [x, y] = todo.pop();
        if (x === 0 || y === 0 || x === L.w - 1 || y === L.d - 1) outside = id;
        for (const [nx, ny, wall] of [[x + 1, y, `${x + 1},${y},v`], [x - 1, y, `${x},${y},v`], [x, y + 1, `${x},${y + 1},h`], [x, y - 1, `${x},${y},h`]]) {
          if (nx < 0 || ny < 0 || nx >= L.w || ny >= L.d || segs.has(wall) || reg.has(nx + "," + ny)) continue;
          reg.set(nx + "," + ny, id); todo.push([nx, ny]);
        }
      }
    }
    return {reg, outside};
  }
  function paint(p) {
    const [x, y] = tileOf(p), {reg, outside} = regions(), id = reg.get(x + "," + y);
    if (id === undefined) return "";
    if (id === outside) return "Paint fills a closed room. Draw all its walls first, or use Floor outside.";
    for (const [k, r] of reg) if (r === id) {
      const [i, j] = k.split(",").map(Number);
      if (!okTile(i, j)) return "Part of that room isn't on the clear part of the plan.";
    }
    const what = L.paintWhat || "both";   // (8.37, item 43: walls and floor, walls only or floor only)
    if (what !== "walls") for (const [k, r] of reg) if (r === id) L.tiles.set(k, L.floor);
    if (what !== "floor") for (const [k, s] of L.segs) {   // (each wall side that faces the room)
      const [i, j, o] = k.split(","), I = +i, J = +j;
      const right = o === "h" ? reg.get(I + "," + (J - 1)) : reg.get(I + "," + J);
      const left = o === "h" ? reg.get(I + "," + J) : reg.get((I - 1) + "," + J);
      if (right === id) s[0] = L.wall;
      if (left === id) s[1] = L.wall;
    }
    return "";
  }
  function counts() {
    let rooms = 0;
    let walls = 0, floors = 0;
    for (const u of L.up) {
      walls += u.segs.size; floors += u.tiles.size;
      if (u.segs.size && L.w) { const {reg, outside} = regions(u.segs); rooms += new Set([...reg.values()].filter(r => r !== outside)).size; }
    }
    return {walls, floors, rooms, roofs: L.roofs.length, storeys: 1 + Math.max(0, ...L.up.map((_, i) => inUse(i) ? i : 0), ...L.roofs.map(r => r[5]))};
  }
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  // (the walk check: can Sims get everywhere? A closed room needs a door in its walls or stairs into it, and an
  // upstairs needs stairs)
  function walkCheck() {
    const shut = L.up.map(() => 0);
    L.up.forEach((u, lev) => {
      if (!u.segs.size || !L.w) return;
      const {reg, outside} = regions(u.segs), doors = new Set(L.things.filter(t => t.level === lev && kindOf(t) === "door").map(wallKey));
      for (const id of new Set([...reg.values()].filter(r => r !== outside))) {
        const way = [...u.segs.keys()].some(k => doors.has(k) && (() => {
          const [i, j, o] = k.split(","), I = +i, J = +j;
          return [o === "h" ? reg.get(I + "," + (J - 1)) : reg.get(I + "," + J), o === "h" ? reg.get(I + "," + J) : reg.get((I - 1) + "," + J)].includes(id);
        })());
        if (!way && !stairsInto(reg, id, lev)) shut[lev]++;
      }
    });
    const noStairs = L.up.map((_, i) => i).filter(i => i && inUse(i) && !L.things.some(t => isStairs(t) && t.level === i - 1));   // (the storeys nothing climbs to)
    return {shut, stairs: noStairs.length > 0, noStairs};
  }
  function walkText() {
    if (!L.w || !anyBuilt()) return "Nothing to walk to yet";
    const {shut, stairs, noStairs} = walkCheck(), n = shut.reduce((a, b) => a + b, 0);
    const porch = porchText();
    if (!n && !stairs) return porch ? porch + "." : "Sims can reach everything";
    const fix = [n ? "doors with Things" : "", stairs ? "stairs with Things, or in the game's Build mode" : ""].filter(Boolean).join(", and ");
    return [n ? `${plural(n, "room has", "rooms have")} no door yet` : "", stairs ? `${noStairs[0] === 1 ? "upstairs" : `the ${STOREY_NAMES[noStairs[0]][0].toLowerCase()}`} has no stairs yet` : ""].filter(Boolean).join(", and ")
      .replace(/^./, c => c.toUpperCase()) + `. Add ${fix}.${porch ? ` ${porch}.` : ""}`;
  }
  // (the build cost, research r17: §70 a wall piece on either storey, each side's covering at its catalogue cost, each
  // floor tile at its covering's cost; roofs free. It matched the game's own stored total on 20 of its 64 bin lots,
  // the rest differing by things the Lot maker doesn't build, so it's "about" until the sitting's S11)
  const WALL_PRICE = 70, FOUNDATION_PRICE = 4;
  function price() {
    const cost = (rows, g) => rows.find(r => r.guid === g)?.cost || 0;
    let n = 0, floors = 0;
    const open = stairHoles();
    for (const u of L.up) {
      for (const sides of u.segs.values()) n += WALL_PRICE + cost(L.walls, sides[0]) + cost(L.walls, sides[1]);
      for (const [k, g] of u.tiles) if (!open.has(k + "@" + L.up.indexOf(u))) floors += cost(L.floors, g) * 4;   // (in quarters, rounded down once, as the game does)
    }
    if (L.base) {   // (r17: §4 a tile of foundation, and its sides' covering)
      const up = raised(), side = L.base === "brick" ? 0 : cost(L.walls, L.base);
      n += FOUNDATION_PRICE * up.size;
      if (side) for (const k of up) { const [x, y] = k.split(",").map(Number); n += side * [[x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]].filter(p => !up.has(p.join(","))).length; }
    }
    return n + Math.floor(floors / 4);
  }
  const priceText = () => L.w && anyBuilt() ? `About §${price().toLocaleString("en-GB")}` : "Nothing yet";
  const usesMade = () => L.things.some(t => t.key.startsWith("made/"))
    || [[L.walls, u => [...u.segs.values()].flat()], [L.floors, u => [...u.tiles.values()]]].some(([rows, used]) => { const mine = new Set((rows || []).filter(r => r.made).map(r => r.guid)); return mine.size > 0 && L.up.some(u => used(u).some(g => mine.has(g))); });
  const memText = () => (usesMade() ? "Adds nothing new: what you made is in your Downloads already, and the rest is the game's own." : "Adds nothing new: it's all the game's own.") + (L.mem?.known ? ` ${L.mem.line}` : "");
  const builtText = n => [n.storeys > 1 ? `${n.storeys} storeys` : "", n.rooms ? plural(n.rooms, "room", "rooms") : "", n.walls ? plural(n.walls, "wall", "walls") : "",
                          n.floors ? plural(n.floors, "floor tile", "floor tiles") : "", n.roofs ? plural(n.roofs, "roof", "roofs") : ""].filter(Boolean).join(", ");
  function planOut() {
    const walls = [], floors = [], up = lev => lev ? [lev] : [];   // (a last 1, 2 or 3: on that storey above the ground, r16 Q4)
    L.up.forEach((u, lev) => {
      for (const [k, s] of u.segs) { const [x, y, o] = k.split(","), X = +x, Y = +y; walls.push([...toLot(X, Y), ...toLot(X + (o === "h"), Y + (o === "v")), s[1], s[0], ...up(lev)]); }
      for (const [k, g] of u.tiles) { const [x, y] = k.split(",").map(Number); floors.push([L.d - 1 - y, L.w - 1 - x, g, ...up(lev)]); }
    });
    const roofs = L.roofs.map(([x0, y0, x1, y1, s, lev]) => [...toLot(x0, y0), ...toLot(x1 + 1, y1 + 1), s, ...up(lev)]);
    const steps = L.base ? L.things.filter(isSteps).map(t => [L.d - 1 - t.y, L.w - 1 - t.x, t.dir]) : [];
    const things = L.things.filter(t => !isSteps(t)).map(t => [t.key, L.d - 1 - t.y, L.w - 1 - t.x, t.dir, t.level]);   // (the lead's tile in the lot's own axes)
    return {walls, floors, roofs, roof: L.roofs.length ? L.roof : "", ...(things.length ? {things} : {}), ...(L.base ? {foundation: L.base} : {}), ...(steps.length ? {steps} : {})};
  }
  function down(e) {
    if (!L.w) return;
    if (e.button === 1 || e.button === 0 && L.space) { e.preventDefault(); return void panStart(e); }   // (8.37, item 41: the middle button or Space pans)
    if (e.button !== 0) return;
    if (L.busy) { L.note = "Wait for the check to finish."; return draw(); }   // (8.37, item 43: not ignored without a word)
    const p = at(e);
    L.kbd = false; L.hover = null;   // (the preview of where the pointer was gives way to what the click says)
    if (G.picks && L.tool !== "move") return markDown(p, e);   // (8.37: while Mark a length waits, nothing is drawn; a click marks, a drag moves the picture)
    if (L.tool === "select") return selDown(p, e);   // (8.37, item 39)
    if (clickAt(p, e)) return;
    L.drag = {tool: L.tool, from: p, now: p, before: save()};
    try { e.target.setPointerCapture(e.pointerId); } catch (_) { /* (no such pointer: the drag still works inside the plan) */ }
    plan();
  }
  function clickAt(p) {   // (the tools a click uses: Paint and Things; true when it was one)
    if (L.tool === "paint") { const before = save(); L.note = paint(p); L.note ? draw() : changed(before); return true; }
    if (L.tool === "things") { const before = save(); L.note = addThing(p); L.note ? draw() : changed(before); return true; }
    return false;
  }
  function move(e) {
    if (L.pan) return void panMove(e);
    if (!L.drag) return hoverAt(at(e));   // (8.37, item 40: what a click would do, as the pointer moves)
    if (e.pointerType === "mouse" && e.buttons === 0) { L.drag = null; return plan(); }   // (8.37: let go outside the window: the drag ends)
    if (stillMark(e)) return;
    const was = L.drag.now;
    L.drag.now = at(e);
    if (L.drag.tool === "move" && G.img) movePicture(L.drag.now[0] - was[0], L.drag.now[1] - was[1]);
    plan();
  }
  function up(e) {
    if (L.pan) { L.pan = null; return; }
    const d = L.drag;
    if (!d) return;
    d.now = at(e);
    finish(d);
  }
  function finish(d) {   // (a drag let go, or a keyboard drag's second Enter)
    L.sup = null;
    L.drag = null;
    if (d.tool === "select") return selUp(d);
    if (d.mark) return markAt(d.mark);
    const before = d.before && d.tool === "move" ? d.before : save();
    if (d.tool === "move") return before === save() ? draw() : changed(before);   // (8.37, item 43: moving the picture is undone too)
    const one = d.tool === "erase" && isClick(d) && pickAt(d.from);
    if (one) {   // (8.37, item 39: a click takes the one thing under it; on nothing, the tile as before)
      removeOne(one); L.note = "";
      return before === save() ? draw() : changed(before);
    }
    const r0 = rect(d), rr = clips(d.tool) ? clipRect(r0) : r0, cut = rr.join() !== r0.join();   // (8.37, item 40: clipped, not refused)
    const r = d.tool === "room" ? addRoom(rr) : d.tool === "wall" ? addWall(...wallLine(d))
      : d.tool === "floor" ? addFloor(rr) : d.tool === "roof" ? addRoof(rr) : d.tool === "erase" ? erase(rr) : "";
    L.note = typeof r === "string" ? r : r.note;
    if (L.note && !r.partial) { restore(before); return draw(); }
    if (!L.note && cut && d.tool !== "erase") L.note = "Only the clear part of the plan was used; the rest was left.";
    if (before === save()) return draw();
    changed(before);
  }
  // ---------------------------------------------------------------- the floor plan guide (stage 3)
  // A picture of a floor plan, shown under the plan to build over. It never leaves the page. Set the scale with two
  // clicks on a length you know; Trace walls finds the plan's dark lines along the tile edges, for the player to fix.
  // G.x, G.y: where the picture's top-left corner is, in tiles; G.s: tiles (metres) per picture pixel.
  const G = {img: null, name: "", x: 0, y: 0, s: 0.05, alpha: 0.5, picks: null, move: null, err: ""};
  function guideText() {
    if (!G.img) return `<button type="button" class="btn small" id="lmGuideAdd" title="Show a floor plan picture under the plan">Choose a picture…</button>`
      + `<input type="file" id="lmGuideFile" accept="image/*" hidden>`
      + say("A floor plan from a house listing, or a drawing. It stays on this PC.");
    if (G.picks && G.picks.length === 2)
      return `<p class="hint">${esc(G.name)}</p><div class="lm-go"><label class="lm-field">That length is <input type="number" id="lmGuideMetres" min="0.5" max="200" step="0.1" placeholder="metres"></label></div>`
        + `<div class="lm-go"><button type="button" class="btn small primary" id="lmGuideSet">Set the scale</button><button type="button" class="btn small" id="lmGuideCancel">Cancel</button>${movePictureButton()}</div>`
        + (G.err ? errP(G.err) : "") + say(`In metres. At this scale a metre is ${L.roomScale} tiles.`);
    const picking = G.picks && L.tool !== "move" ? (G.picks.length ? "Now click the other end." : "Click one end of a length you know.") : "";
    return `<p class="hint">${esc(G.name)}, ${Math.round(G.img.width * G.s / L.roomScale)} × ${Math.round(G.img.height * G.s / L.roomScale)} m as set.</p>`
      + `<div class="lm-go"><button type="button" class="btn small primary" id="lmGuideFind" title="Read the plan's room sizes and measure the rooms from them"${G.busy ? " disabled" : ""}>${G.busy ? "Reading the plan…" : "Find the scale"}</button>`
      + `<button type="button" class="btn small${G.picks && L.tool !== "move" ? " on" : ""}" id="lmGuideScale" title="Click both ends of a length you know">Mark a length…</button>`
      + `<button type="button" class="btn small" id="lmGuideTrace" title="Draw walls along the picture's dark lines">Trace walls</button>${movePictureButton()}</div>`
      + `<label class="lm-field">Show it <input type="range" id="lmGuideAlpha" min="10" max="100" value="${Math.round(G.alpha * 100)}"></label>`
      + `<div class="lm-go"><button type="button" class="btn small" id="lmGuideRemove" title="Take the picture away">Remove the picture</button></div>`
      + (G.said ? `<p class="hint" role="status" id="lmGuideSaid">${esc(G.said)}</p>` : "") + foundList()
      + (picking ? `<p class="hint" role="status">${picking}</p>` : say("Press Move picture, then drag it or use the arrow keys. Traced walls are a start: check each one against the picture."));
  }
  function foundList() {   // (each room size read on the plan: used for the scale, or left out and why)
    if (!G.found?.length) return "";
    return `<ul class="lm-found">${G.found.slice(0, 12).map(r => `<li class="${r.kept ? "" : "sc-muted"}">${esc(r.name || "A room")}: ${r.width.toFixed(2)} × ${r.depth.toFixed(2)} m, `
      + `${r.kept ? "used" : esc(r.why)}</li>`).join("")}</ul>`;
  }
  function guideDraw(g, t) {
    if (!G.img) return;
    g.save(); g.globalAlpha = G.alpha;
    g.drawImage(G.img, t + G.x * t, t + G.y * t, G.img.width * G.s * t, G.img.height * G.s * t);
    g.restore();
    for (const r of G.found || []) {   // (the labels read: green where used for the scale, orange where left out)
      const [x0, y0, x1, y1] = r.box;
      g.strokeStyle = r.kept ? "#2e8b57" : "#d9822b"; g.lineWidth = 2;
      g.strokeRect(t + (G.x + x0 * G.s) * t, t + (G.y + y0 * G.s) * t, (x1 - x0) * G.s * t, (y1 - y0) * G.s * t);
    }
    if (G.picks) {
      g.fillStyle = "#c0392b";
      for (const p of G.picks) { g.beginPath(); g.arc(t + p[0] * t, t + p[1] * t, Math.max(3, t / 3), 0, 7); g.fill(); }
    }
  }
  // (8.37, item 35) the picture, where it sits and its scale, kept with the lot (lotkeep.js) and back with Carry on
  async function guideKeep(id) {
    if (!id || !G.img || !window.StudioLotKeep) return;
    const sig = [id, G.name, G.x, G.y, G.s, G.alpha].join("|");
    if (sig === G.keptSig) return;
    if (!G.blob) {   // (a picture from a canvas or a video frame: kept as a PNG)
      try { const c = Object.assign(document.createElement("canvas"), {width: G.img.width, height: G.img.height}); c.getContext("2d").drawImage(G.img, 0, 0); G.blob = await new Promise(r => c.toBlob(r, "image/png")); }
      catch (_) { return; }
    }
    if (G.blob && await window.StudioLotKeep.put(id, {blob: G.blob, name: G.name, x: G.x, y: G.y, s: G.s, alpha: G.alpha})) G.keptSig = sig;
  }
  async function guideBack(id) {
    const g = window.StudioLotKeep && await window.StudioLotKeep.get(id);
    if (!g || L.planId !== id) return;
    let img;
    try { img = await createImageBitmap(g.blob); } catch (_) { return; }
    if (L.planId !== id) return;
    Object.assign(G, {img, blob: g.blob, name: g.name || "Floor plan", x: g.x, y: g.y, s: g.s, alpha: g.alpha, picks: null, found: null, said: "", err: ""});
    G.keptSig = [id, G.name, G.x, G.y, G.s, G.alpha].join("|");
    draw();
  }
  async function guideFrom(src, name) {   // (a File, Blob, image or canvas)
    let img = src;
    if (src instanceof Blob) {
      if (src.size > 40e6) { L.note = "That picture is too big. Choose one under 40 MB."; return draw(); }
      try { img = await createImageBitmap(src); } catch (_) { L.note = "Couldn't open that file: it isn't a picture this page can show. Try a JPEG or PNG."; return draw(); }
    }
    noPicture();   // (8.43: nothing read from the picture before it)
    G.img = img; G.name = name || src.name || "Floor plan"; G.blob = src instanceof Blob ? src : null; G.keptSig = "";
    const a = area() || [0, 0, L.w, L.d];
    G.s = Math.min((a[2] - a[0]) / img.width, (a[3] - a[1]) / img.height);   // (to fill the area that can be built on, until the scale is set)
    G.x = a[0]; G.y = a[1]; G.picks = L.start === "plan" && L.step === "scale" ? [] : null; L.note = "";
    draw();
  }
  function guideScale(metres) {   // (the two picks are `metres` apart: scale about the first, at the scale chosen)
    const [p, q] = G.picks, d = Math.hypot(q[0] - p[0], q[1] - p[1]);
    // (8.35) no length typed: said, and the two ends kept to type it
    if (!(metres > 0)) { G.err = "Couldn't set the scale: type the length in metres, such as 3.5. Try again."; return; }
    G.picks = null; G.err = "";
    if (d < 0.05) return;
    const k = metres * L.roomScale / d, px = (p[0] - G.x) / G.s, py = (p[1] - G.y) / G.s;
    G.s *= k; G.x = p[0] - px * G.s; G.y = p[1] - py * G.s;
  }
  // (18 Dec) A plan's walls are its darkest grey that covers much of it: black on some plans, mid grey (128) on many
  // listing plans, which a fixed "darker than 100" missed altogether. wallTone finds that grey; wallPx says whether a
  // pixel is it (or anything darker), leaving coloured room fills, door arcs and the paler grey of fittings out.
  function wallTone(px, n) {
    const bins = new Uint32Array(64);
    let seen = 0;
    for (let i = 0; i < n; i += 3) {
      const r = px[i * 4], g = px[i * 4 + 1], b = px[i * 4 + 2];
      if (px[i * 4 + 3] < 128) continue;
      seen++;
      const l = r * .3 + g * .59 + b * .11;
      if (l < 176 && Math.max(r, g, b) - Math.min(r, g, b) < 40) bins[l >> 2]++;
    }
    for (let k = 0; k < 44; k++)   // (the darkest grey with a real share of the picture, a bin either side counted: a
      // JPEG's walls spread over a few; a big paler grey fill, a garage say, mustn't win over black walls)
      if ((k ? bins[k - 1] : 0) + bins[k] + bins[k + 1] > seen * 0.015) return Math.min(176, Math.max(100, k * 4 + 32));
    return 100;
  }
  const wallPx = (px, i, tone) => {
    const r = px[i], g = px[i + 1], b = px[i + 2], l = r * .3 + g * .59 + b * .11;
    return l < 100 || l < tone && Math.max(r, g, b) - Math.min(r, g, b) < 40;
  };
  function guideTrace() {
    // (18 Dec) From the plan's wall mask (planMask: its wall colour, thin strokes such as text, door arcs and fittings
    // left out, door and window gaps bridged), each wall line goes to the tile edge nearest its middle, and each end to
    // the nearest corner. Before, a dark pixel had to lie within a quarter tile of an edge, so grey walls, and walls
    // that fell between edges, were missed. The mask is split into walls running across and walls running down (each
    // wall pixel goes with its longer run, a corner's square with both), so a crossing wall never pulls a wall's middle
    // off. A wall's run reaches the outside of the wall it meets, half a wall past its middle, so that half is taken off
    // before its end is rounded.
    const M = planMask(G.img), {wall, W, H, m} = M, hr = new Uint16Array(W * H), vr = new Uint16Array(W * H);
    for (let y = 0; y < H; y++) for (let x = 0, n = 0; x <= W; x++) {
      if (x < W && wall[y * W + x]) { n++; continue; }
      for (let q = 1; q <= n; q++) hr[y * W + x - q] = Math.min(n, 65535);
      n = 0;
    }
    for (let x = 0; x < W; x++) for (let y = 0, n = 0; y <= H; y++) {
      if (y < H && wall[y * W + x]) { n++; continue; }
      for (let q = 1; q <= n; q++) vr[(y - q) * W + x] = Math.min(n, 65535);
      n = 0;
    }
    const long = 1.5 * M.k, half = Math.min(0.25, M.k / m * G.s / 2);
    const on = (x, y, down) => {   // (a wall running down (or across) at tile point x, y)
      const ix = Math.floor((x - G.x) / G.s * m), iy = Math.floor((y - G.y) / G.s * m), i = iy * W + ix;
      return ix >= 0 && iy >= 0 && ix < W && iy < H && wall[i] === 1 && (hr[i] > long && vr[i] > long || (down ? vr[i] > hr[i] : hr[i] >= vr[i]));
    };
    const step = Math.max(1 / 64, Math.min(0.0625, G.s / m / 2));   // (about a mask pixel, or a 64th of a tile on big ones)
    const mid = (x, y, across) => {   // (the middle of the wall run nearest this point, across the edge, or null)
      let best = null, run = null;
      for (let k = -1; k <= 1 + 1e-9; k += step) {
        const hit = k <= 1 && (across ? on(x, y + k, false) : on(x + k, y, true));
        if (hit && run === null) run = k;
        if (!hit && run !== null) { const c = (run + k - step) / 2; if (best === null || Math.abs(c) < Math.abs(best)) best = c; run = null; }
      }
      return best;
    };
    const along = at => {   // (the wall's mean offset across the edge where half its length or more lies near it, or null)
      let n = 0, sum = 0;
      for (let k = 0; k < 16; k++) { const c = at((k + 0.5) / 16); if (c !== null && Math.abs(c) <= 0.6) { n++; sum += c; } }
      return n / 16 - half >= 0.5 - 1e-9 ? sum / n : null;   // (so a wall's end goes to the nearest corner)
    };
    // (a wall about halfway between two edges is near both: the nearer one takes it, the lower one on a tie, so it's
    // drawn once rather than on neither, as when each edge saw only some of its length)
    const keep = (c, next, prev) => c !== null && !(next !== null && c > 0 && Math.abs(next) < Math.abs(c) - 0.05)
      && !(prev !== null && c < 0 && Math.abs(prev) <= Math.abs(c) + 0.05);
    const h = (x, y) => along(f => mid(x + f, y, true)), v = (x, y) => along(f => mid(x, y + f, false));
    const hs = [], vs = [];
    for (let x = 0; x < L.w; x++) for (let y = 0; y <= L.d; y++) hs[x * (L.d + 1) + y] = h(x, y);
    for (let x = 0; x <= L.w; x++) for (let y = 0; y < L.d; y++) vs[x * L.d + y] = v(x, y);
    const at = (a, i, ok) => ok ? a[i] : null;
    let added = 0;
    const take = k => { if (!L.segs.has(k) && okSeg(k)) { L.segs.set(k, [L.wall, L.wall]); added++; } };
    for (let x = 0; x < L.w; x++) for (let y = 0; y <= L.d; y++) {
      const i = x * (L.d + 1) + y;
      if (keep(hs[i], at(hs, i + 1, y < L.d), at(hs, i - 1, y > 0))) take(`${x},${y},h`);
    }
    for (let x = 0; x <= L.w; x++) for (let y = 0; y < L.d; y++) {
      const i = x * L.d + y;
      if (keep(vs[i], at(vs, i + L.d, x < L.w), at(vs, i - L.d, x > 0))) take(`${x},${y},v`);
    }
    if (added) {   // (18 Dec: each room it closes gets the floor chosen, as a drawn room does; floors already laid are kept)
      const {reg, outside} = regions();
      for (const [k, id] of reg) if (id !== outside && !L.tiles.has(k) && okTile(...k.split(",").map(Number))) L.tiles.set(k, L.floor);
    }
    return added;
  }

  // ---------------------------------------------------------------- room size and Find the scale (r26, r28)
  // Sims' rooms are about one and a half times real ones, length for length (r26, from the game's own houses), so a
  // real plan goes in at a room size: tiles a metre. Find the scale reads the room sizes printed on the plan (Windows'
  // own text reading, studio/planread.py) and measures the room round each label on the picture's walls.
  const SCALES = [[1.2, "Snug"], [1.5, "Like the game"], [2, "Roomy"], [1, "Life size"]];
  function scaleBox() {
    return `<label class="lm-field">Scale <select id="lmScale">${SCALES.map(([v, n]) => `<option value="${v}"${v === L.roomScale ? " selected" : ""}>${n}, ${v} tiles a metre</option>`).join("")}</select></label>`
      + say("How big rooms come out: Sims' rooms are bigger than real ones, about one and a half times in the game's own houses. Used for floor plans, room scans and real buildings.");
  }
  function planMask(img) {   // (the picture's walls: dark, at least half a wall thick, gaps for doors and windows bridged)
    const m = Math.min(1, 1600 / Math.max(img.width, img.height)), W = Math.max(1, Math.round(img.width * m)), H = Math.max(1, Math.round(img.height * m));
    const c = document.createElement("canvas"); c.width = W; c.height = H;
    const cx = c.getContext("2d", {willReadFrequently: true});
    cx.fillStyle = "#fff"; cx.fillRect(0, 0, W, H); cx.drawImage(img, 0, 0, W, H);
    const px = cx.getImageData(0, 0, W, H).data, dark = new Uint8Array(W * H), tone = Math.max(110, wallTone(px, W * H));
    for (let i = 0; i < W * H; i++) dark[i] = wallPx(px, i * 4, tone) ? 1 : 0;
    // (the wall's thickness: at each dark pixel the shorter of its dark runs across and down, the commonest of those
    // of 3 pixels or more. Walls are most of a plan's dark pixels, and inside a wall the shorter run is its
    // thickness; text strokes are thinner. Before 18 Dec it was the middle run along every seventh row, which a plan
    // of long grey walls put at twice their thickness and a plan of thin lines at a wall's length)
    const across = new Uint16Array(W * H), most = new Uint32Array(Math.max(W, H) + 2);
    for (let y = 0; y < H; y++) for (let x = 0; x <= W; x++) {
      if (x < W && dark[y * W + x]) continue;
      let n = 0; while (n < x && dark[y * W + x - 1 - n]) n++;
      for (let q = 1; q <= n; q++) across[y * W + x - q] = Math.min(n, 65535);
    }
    for (let x = 0; x < W; x++) for (let y = 0; y <= H; y++) {
      if (y < H && dark[y * W + x]) continue;
      let n = 0; while (n < y && dark[(y - 1 - n) * W + x]) n++;
      for (let q = 1; q <= n; q++) { const t = Math.min(n, across[(y - q) * W + x]); if (t >= 3) most[t]++; }
    }
    let k = 6, top = 0;
    for (let n = 3; n < most.length - 1; n++) { const v = most[n - 1] + most[n] + most[n + 1]; if (v > top) { top = v; k = n; } }
    if (top) k = [k - 1, k, k + 1].filter(n => n >= 3).reduce((a, b) => most[b] > most[a] ? b : a);   // (the peak itself)
    const r = Math.max(1, Math.floor(k / 4));
    const sum = new Int32Array((W + 1) * (H + 1)), box = (a, x0, y0, x1, y1) => a[y1 * (W + 1) + x1] - a[y0 * (W + 1) + x1] - a[y1 * (W + 1) + x0] + a[y0 * (W + 1) + x0];
    const integral = src => { for (let y = 0; y < H; y++) { let row = 0; for (let x = 0; x < W; x++) { row += src[y * W + x]; sum[(y + 1) * (W + 1) + x + 1] = sum[y * (W + 1) + x + 1] + row; } } };
    integral(dark);
    const kept = new Uint8Array(W * H), side = (2 * r + 1) ** 2;   // (strokes thinner than about half a wall go: text, arcs, fittings)
    for (let y = r; y < H - r; y++) for (let x = r; x < W - r; x++) if (box(sum, x - r, y - r, x + r + 1, y + r + 1) === side) kept[y * W + x] = 1;
    integral(kept);
    const wall = new Uint8Array(W * H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (box(sum, Math.max(0, x - r), Math.max(0, y - r), Math.min(W, x + r + 1), Math.min(H, y + r + 1)) > 0) wall[y * W + x] = 1;
    const bridge = (n, len, at) => {   // (along each line: two wall runs joined over a door or window gap, r28's rule)
      // (18 Dec: and only where both sides of the gap are that wall's own ends, about a wall thick across. Where one
      // side is a wall crossing the line, the gap is a room, not a doorway: on a listing plan a bedroom's side wall and
      // the long wall beyond it had been joined straight across the bedroom)
      const own = (i, j) => {
        let t = 1;
        for (let d = 1; d <= 2 * k && i + d < n && wall[at(i + d, j)]; d++) t++;
        for (let d = 1; d <= 2 * k && i - d >= 0 && wall[at(i - d, j)]; d++) t++;
        return t <= 1.5 * k + 2;
      };
      for (let i = 0; i < n; i++) {
        let prev = null, start = -1;
        for (let j = 0; j <= len; j++) {
          const on = j < len && wall[at(i, j)];
          if (on && start < 0) start = j;
          if (!on && start >= 0) {
            const cur = [start, j];
            if (prev && cur[1] - cur[0] >= k - 2 && prev[1] - prev[0] >= k - 2 && Math.max(cur[1] - cur[0], prev[1] - prev[0]) >= 2 * k && cur[0] - prev[1] < 16 * k
                && own(i, prev[1] - 1) && own(i, cur[0]))
              for (let g = prev[1]; g < cur[0]; g++) wall[at(i, g)] = 1;
            prev = cur; start = -1;
          }
        }
      }
    };
    bridge(H, W, (y, x) => y * W + x);
    bridge(W, H, (x, y) => y * W + x);
    return {wall, W, H, m, k};
  }
  function measureRoom(M, cx, cy) {   // ([across, down] in mask pixels, or null: rays from the label to the walls round it)
    const {wall, W, H} = M, spread = Math.round(60 * M.m) || 1, most = Math.max(W, H);
    const ray = (x, y, dx, dy) => { for (let n = 1; n < most; n++) { const X = x + dx * n, Y = y + dy * n; if (X < 0 || Y < 0 || X >= W || Y >= H) return null; if (wall[Y * W + X]) return n; } return null; };
    const side = (dx, dy) => {
      const got = [];
      for (let i = 0; i < 21; i++) {
        const o = Math.round(-spread + i * spread / 10), x = Math.round(cx + (dx ? 0 : o)), y = Math.round(cy + (dy ? 0 : o));
        if (x < 0 || y < 0 || x >= W || y >= H || wall[y * W + x]) continue;
        const n = ray(x, y, dx, dy);
        if (n) got.push(n);
      }
      if (got.length <= 10) return null;   // (most rays must meet a wall)
      got.sort((a, b) => a - b);
      return got[Math.floor(got.length * 0.75)];   // (furniture only ever makes a ray shorter)
    };
    const l = side(-1, 0), r = side(1, 0), u = side(0, -1), d = side(0, 1);
    return l && r && u && d ? [l + r, u + d] : null;
  }
  const median = a => { const b = [...a].sort((x, y) => x - y); return b.length ? (b.length % 2 ? b[b.length >> 1] : (b[b.length / 2 - 1] + b[b.length / 2]) / 2) : 0; };
  async function planFind() {
    if (!G.img || G.busy) return;
    const n = G.n;
    G.busy = true; G.said = ""; G.found = null; draw();
    let r;
    try {
      const f = Math.min(1, 4000 / Math.max(G.img.width, G.img.height)), c = document.createElement("canvas");
      c.width = Math.round(G.img.width * f); c.height = Math.round(G.img.height * f);
      const cx = c.getContext("2d"); cx.fillStyle = "#fff"; cx.fillRect(0, 0, c.width, c.height); cx.drawImage(G.img, 0, 0, c.width, c.height);
      let picture = c.toDataURL("image/png").split(",")[1];
      if (picture.length > 12e6) picture = c.toDataURL("image/jpeg", 0.92).split(",")[1];   // (a photo of a plan: many times smaller, and read as well)
      r = await api("/api/studio/lots/planread", {picture});
      if (r.rooms) r.rooms.forEach(x => { x.box = x.box.map(v => v / f); });
    } catch (e) { r = {error: couldnt("read the plan", e)}; }
    if (n !== G.n) return;   // (8.43: another picture, or another lot, by the time this one was read)
    G.busy = false;
    if (!L.open || !G.img) return;
    if (r.error) { G.said = r.error; G.picks = []; return draw(); }
    const M = planMask(G.img), est = [];
    G.found = (r.rooms || []).map(x => {
      const got = measureRoom(M, (x.box[0] + x.box[2]) / 2 * M.m, (x.box[1] + x.box[3]) / 2 * M.m), one = {...x, kept: false, why: "no closed room round it"};
      if (!got) return one;
      const [a, b] = got, ways = [[a / x.width, b / x.depth], [a / x.depth, b / x.width]];
      const pair = Math.abs(ways[0][0] / ways[0][1] - 1) <= Math.abs(ways[1][0] / ways[1][1] - 1) ? ways[0] : ways[1];
      one.est = pair; est.push(...pair);
      return one;
    });
    const mid = median(est), near = est.filter(v => Math.abs(v / mid - 1) <= 0.15);
    let perM = 0, how = "";
    for (const x of G.found) if (x.est) { x.kept = x.est.every(v => Math.abs(v / mid - 1) <= 0.15); if (!x.kept) x.why = "its walls don't match the others (an open-plan or L-shaped room?)"; }
    if (G.found.filter(x => x.kept).length >= 2) { perM = median(near); how = `from ${plural(G.found.filter(x => x.kept).length, "room", "rooms")} on the plan`; }
    else if (r.area) {   // (the total area: inside the outside walls, to about 5%)
      const {wall, W, H} = M, out = new Uint8Array(W * H), todo = [];
      for (let x = 0; x < W; x++) todo.push(x, (H - 1) * W + x);
      for (let y = 0; y < H; y++) todo.push(y * W, y * W + W - 1);
      while (todo.length) { const i = todo.pop(); if (out[i] || wall[i]) continue; out[i] = 1; const x = i % W; if (x > 0) todo.push(i - 1); if (x < W - 1) todo.push(i + 1); if (i >= W) todo.push(i - W); if (i < W * (H - 1)) todo.push(i + W); }
      let inside = 0; for (let i = 0; i < W * H; i++) inside += !out[i];
      if (inside > W * H * 0.02) { perM = Math.sqrt(inside / r.area); how = `from the total area, ${r.area} m², to about 5%`; }
    }
    if (!perM) {
      G.picks = [];
      G.said = r.none ? "This PC can't read the text on the plan (Windows' English text reading isn't installed). Click both ends of a length you know instead."
        : (r.rooms || []).length ? "The room sizes read on the plan didn't agree well enough. Click both ends of a length you know instead."
          : "No room sizes were found on the plan. Click both ends of a length you know instead.";
      return draw();
    }
    const {wall, W, H, m} = M;   // (the house's outside: the walls' bounding box, in picture pixels)
    let x0 = W, y0 = H, x1 = -1, y1 = -1;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (wall[y * W + x]) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    G.box = x1 < 0 ? null : [x0 / m, y0 / m, (x1 + 1) / m, (y1 + 1) / m];
    G.s = L.roomScale / (perM / m);
    const a = area() || [0, 0, L.w, L.d];
    const half = M.k / m / 2;   // (the outside walls' middles on the area's corner, so Trace walls puts them on its edges)
    if (G.box) { G.x = a[0] - (G.box[0] + half) * G.s; G.y = a[1] - (G.box[1] + half) * G.s; }
    G.said = `Scale found ${how}: ${(perM / m).toFixed(1)} pixels a metre. ` + fitNote();
    draw();
  }
  function fitNote() {   // (whether the house fits this lot at the room size chosen, and the smallest lot that takes it)
    if (!G.box) return "";
    const w = Math.ceil((G.box[2] - G.box[0]) * G.s), d = Math.ceil((G.box[3] - G.box[1]) * G.s), cw = L.w - 4, cd = L.d - 13;
    if (w <= cw && d <= cd) return `The house is about ${w} × ${d} tiles and fits this lot.`;
    const fits = k => L.sizes.filter(s => s.kind === L.kind && s.depth - 4 >= Math.ceil(w * k / L.roomScale) && s.width - 13 >= Math.ceil(d * k / L.roomScale))
      .sort((p, q) => p.width * p.depth - q.width * q.depth)[0];
    const s = fits(L.roomScale), snug = !s && L.roomScale > 1.2 && fits(1.2);
    return `The house is about ${w} × ${d} tiles, more than this lot's ${Math.max(0, cw)} × ${Math.max(0, cd)} to build on. `
      + (s ? `A ${blocks(s.depth)} × ${blocks(s.width)} lot takes it.` : snug ? `At the Snug scale a ${blocks(snug.depth)} × ${blocks(snug.width)} lot takes it.` : "No lot in your game takes it at this scale: build part of it.");
  }
  // include lotmaker/stairs.js
  // include lotmaker/foundation.js
  // include lotmaker/roofs.js
  // include lotmaker/worth.js
  // include lotmaker/room_checks.js
  // include lotmaker/view3d.js
  // include lotmaker/focus.js
  function step(back) {
    const from = back ? L.hist : L.fut, to = back ? L.fut : L.hist;
    if (!from.length) return;
    const st = from.pop(), lev = JSON.parse(st)[4];   // (8.37: both ways go to the storey the change was on)
    if (lev >= 0 && lev < STOREYS) L.level = lev;
    to.push(save()); restore(st);
    L.check = null; L.note = ""; draw(); later(); keepSoon();   // (8.37: an undo is kept like any other change)
  }
  function wire(box) {
    editWire(box);   // (8.37, items 39-43: lotmaker/editing.js)
    pickerWire(box);   // (8.37, item 42: lotmaker/picker.js)
    box.addEventListener("click", async e => {
      const t = e.target.closest("button");
      if (!t || t.disabled) return;
      const ds = t.dataset;
      if (t.id === "lmClose") return close();
      if (t.id === "lmHome") {   // (the last change kept first, then the list read again so it shows there: audit 20 Dec)
        const kept = keep(); L.start = null; L.err = ""; draw();
        kept.then(plansAgain);
        return;
      }
      if (t.id === "lmHealthGo") return healthCheck();
      if (t.id === "lmFocusCheck" || t.id === "lmFocusHist") return focusGo(t.id === "lmFocusHist");
      if (t.id === "lmHistGo") return historyOpen(+$l("#lmHistLot").value);
      if (t.id === "lmHistClose") { closeHistView(); HI.lot = null; HI.cv = null; return draw(); }
      if (t.id === "lmHistPics") return histPictures();
      if (ds.lmVer !== undefined) return histShow(HI.versions[+ds.lmVer].from);
      if (t.id === "lmCheck") return runCheck();
      if (t.id === "lmPut") return put();
      if (t.id === "lmFamLoad") return familyLoad();
      if (t.id === "lmFamPut") return familyPut();
      if (t.id === "lmFamUndo") return familyUndo();
      if (t.id === "lmNextDone") { L.binned = ""; return draw(); }
      if (t.id === "lmFamDone") { FAM.done = null; FAM.err = ""; return draw(); }
      if (t.id === "lmPack") return pack();
      if (ds.lmStart === "building") {
        freshLot("building");
        Object.assign(B, {list: null, pick: "", made: null, err: "", again: false, turn: null});
        draw(); $l("#lmBldPlace")?.focus(); return;
      }
      if (t.id === "lmBldFind") {
        B.place = $l("#lmBldPlace").value.trim();
        if (!B.place) { B.err = "Type the building's position, or paste a map link that has it."; return draw(); }
        return buildingFind({place: B.place});
      }
      if (t.id === "lmBldOpen") return $l("#lmBldFile")?.click();
      if (ds.lmBld) { B.pick = ds.lmBld; return draw(); }
      if (t.id === "lmBldBuild") return buildingBuild(null);
      if (t.id === "lmBldTurn") return buildingBuild(((B.turn ?? 0) + 1) % 4);
      if (t.id === "lmBldAgain") { B.again = true; B.made = null; Object.assign(F, {img: null, corners: [], flat: null, boxes: [], say: ""}); return draw(); }
      if (t.id === "lmFacOpen") { loadThings(); return $l("#lmFacFile")?.click(); }
      if (t.id === "lmFacAgain") { Object.assign(F, {corners: [], flat: null, boxes: [], say: ""}); return draw(); }
      if (t.id === "lmFacUndo") { F.boxes.pop(); F.say = ""; return draw(); }
      if (t.id === "lmFacPut") return facadePut();
      if (t.id === "lmRoomOpen") return $l("#lmRoomFile")?.click();
      if (t.id === "lmScanOpen") return $l("#lmScanFile")?.click();
      if (t.id === "lmRoomClose") { Object.assign(R, {img: null, picked: null, matches: null, err: ""}); return draw(); }
      if (ds.lmRoom) { R.mode = ds.lmRoom; R.matches = null; R.picked = null; R.err = ""; return draw(); }
      if (ds.lmMatch) { L[R.mode] = ds.lmMatch; return draw(); }
      if (ds.lmFac) { F.mode = ds.lmFac; F.say = ""; return draw(); }
      if (ds.lmStart === "empty" || ds.lmStart === "plan" || ds.lmStart === "photos") {
        const pick = ds.lmStart === "plan";
        freshLot(pick ? "plan" : "empty");   // (a new lot: kept as one of its own; 8.36: a floor plan keeps its steps)
        const first = L.sizes.find(s => s.kind === L.kind && s.width === 30 && s.depth === 30) || L.sizes.find(s => s.kind === L.kind);
        L.step = pick ? "scale" : "";
        if (first) { choose(first.width, first.depth); if (pick) $l("#lmGuideFile")?.click(); if (ds.lmStart === "photos") { $l("#lmRoomOpen")?.scrollIntoView({block: "center"}); $l("#lmRoomOpen")?.focus(); } return; }
        L.err = "Couldn't start: the empty lots that come with the game weren't found. Check the game's folder in Settings."; return draw();
      }
      if (ds.lmSize) { const [w, d] = ds.lmSize.split("x").map(Number); return choose(w, d); }
      if (ds.lmPlan) return carryOn(ds.lmPlan);
      if (ds.lmForget) return forget(ds.lmForget);
      if (ds.lmShare) return window.Studio?.share("lot", [ds.lmShare]);
      if (ds.lmTool) { L.tool = ds.lmTool; L.note = ""; return draw(); }
      if (ds.lmLevel) { goStorey(+ds.lmLevel); L.note = ""; return draw(); }
      if (ds.lmStep) {
        const st = STEPS.find(x => x.key === ds.lmStep);
        L.step = st.key; L.note = "";
        if (st.tool) L.tool = st.tool;
        else if (L.tool === "move") L.tool = "room";   // (8.42: Scale's clicks mark a length again)
        if (st.key === "scale" && G.img && !G.picks) G.picks = [];
        return draw();
      }
      if (t.id === "lmUndoStep") return step(true);
      if (t.id === "lmRedoStep") return step(false);
      if (t.id === "lmGuideAdd") return $l("#lmGuideFile")?.click();
      if (t.id === "lmGuideScale") { G.picks = G.picks && L.tool !== "move" ? null : []; G.err = ""; if (L.tool === "move") L.tool = "room"; return draw(); }
      if (t.id === "lmGuideCancel") { G.picks = null; G.err = ""; return draw(); }
      if (t.id === "lmGuideFind") { G.picks = null; planFind(); return; }
      if (t.id === "lmGuideSet") { guideScale(+$l("#lmGuideMetres").value); return draw(); }
      if (t.id === "lmGuideRemove") { if (L.planId) window.StudioLotKeep?.forget(L.planId); noPicture(); if (L.tool === "move") L.tool = "room"; return draw(); }
      if (t.id === "lmGuideTrace") {
        const before = save(), n = guideTrace();
        L.note = n ? "" : "No wall lines found along the tile edges. Set the scale, line the picture up, then try again.";
        return n ? changed(before) : draw();
      }
      if (t.id === "lm3dShow") return show3d();
      if (t.id === "lm3dHide") return hide3d();
      if (t.id === "lmScene") {   // (the lot as it is now, kept in the scene: Scene draws it as the 3D view does)
        if (!L.w || !anyBuilt() || typeof Studio?.scene !== "function") return;
        const {hood, ...made} = ask();
        made.key = Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
        await close();
        if (L.open) return;
        return Studio.scene({madeLot: made});
      }
      if (t.id === "lmThingTurn") { L.thingDir = TURN_NEXT[L.thingDir]; return draw(); }   // (8.37: shown at once)
      if (t.id === "lmOpenShared") return window.Studio?.openShared?.(() => { if (L.open && !L.start) load().then(() => L.open && draw()); });
      if (t.id === "lmRoomTurn") { [L.rw, L.rd] = [L.rd, L.rw]; L.roomSize = "own"; return draw(); }
      if (t.id === "lmClear") { const before = save(); L.up = newStoreys(); L.sup = null; L.roofs = []; L.things = []; L.base = ""; L.note = ""; return changed(before); }
    });
    // (8.37) the plan takes the keyboard when clicked, so Ctrl+Z, Ctrl+Y and R (turn) work straight after drawing
    box.addEventListener("pointerdown", e => { if (e.target.id === "lmPlan") { e.target.focus({preventScroll: true}); down(e); } else if (e.target.id === "lmBldMap") buildingAt(e); else if (e.target.id === "lmFacPhoto" || e.target.id === "lmFacFlat") facadeDown(e); else if (e.target.id === "lmRoomPhoto" && !R.busy) roomPick(e); });
    box.addEventListener("pointermove", e => { if (L.drag) move(e); else if (F.drag) facadeMove(e); });
    box.addEventListener("pointerup", e => { if (L.drag) up(e); else if (F.drag) facadeUp(e); });
    box.addEventListener("pointercancel", () => { if (L.drag) { if (L.drag.tool === "move" && L.drag.before) restore(L.drag.before); L.drag = null; plan(); } });
    box.addEventListener("toggle", e => { if (e.target.id === "lmBringFold") L.bringOpen = e.target.open; else if (e.target.id === "lmMoreFold") L.moreOpen = e.target.open; }, true);   // (8.37, item 35)
    box.addEventListener("change", e => {
      const id = e.target.id;
      if (id === "lmWall" || id === "lmFloor") { L[id === "lmWall" ? "wall" : "floor"] = e.target.value; return; }
      if (id === "lmBase") {   // (8.45) none, brick, or the walls chosen above
        const before = save(), v = e.target.value;
        L.base = v === "wall" ? L.wall : v;
        if (!v) L.things = L.things.filter(t => !isSteps(t));
        L.note = L.base && !raised().size ? "The foundation goes in under the rooms you draw." : "";
        return changed(before);
      }
      if (id === "lmRoofShape") { L.roofShape = e.target.value; return; }
      if (id === "lmScale") {   // (a picture already scaled keeps its metres: it grows or shrinks from its top left corner)
        const k = +e.target.value;
        if (!SCALES.some(([v]) => v === k)) return;
        if (G.img) G.s *= k / L.roomScale;
        L.roomScale = k;
        if (G.img && G.box) G.said = fitNote();
        return draw();
      }
      if (e.target.dataset.lmFam) {
        const s = FAM.sims.find(x => x.id === e.target.dataset.lmFam);
        if (e.target.checked) FAM.pick[s.id] = famAge(s); else delete FAM.pick[s.id];
        return drawFam();
      }
      if (e.target.dataset.lmFamage) { if (FAM.pick[e.target.dataset.lmFamage]) FAM.pick[e.target.dataset.lmFamage] = e.target.value; return; }
      if (id === "lmThing") { L.thingKey = e.target.value; L.note = ""; return draw(); }
      if (id === "lmRoomSize") {
        L.roomSize = e.target.value; L.tool = "room"; L.note = "";
        const t = ROOM_SIZES[+L.roomSize]; if (L.roomSize !== "own" && t) [L.rw, L.rd] = [t[1], t[2]];
        return draw();
      }
      if (id === "lmRoof") { L.roof = e.target.value; if (L.roofs.length) { L.check = null; later(); } return; }
      if (id === "lmGuideFile") { const f = e.target.files?.[0]; if (f) guideFrom(f); return; }
      if (id === "lmFacWindow" || id === "lmFacDoor") { F[id === "lmFacWindow" ? "window" : "door"] = e.target.value; return; }
      if (id === "lmFacFile") { const f = e.target.files?.[0]; if (f) facadeFrom(f); return; }
      if (id === "lmScanFile") { const fs = [...(e.target.files || [])]; if (fs.length) scanFrom(fs); e.target.value = ""; return; }
      if (id === "lmRoomFile") {
        const f = e.target.files?.[0];
        if (!f) return;
        stillFrom(f).then(cv => { if (!L.open) return; Object.assign(R, {img: cv || null, picked: null, matches: null, err: cv === null ? PHOTO_ERR : ""}); draw(); });   // (8.35: in its own box, not the plan's note)
        return;
      }
      if (id === "lmBldFile") {   // (a map file the player saved: sent as it is, read by the tracker)
        const f = e.target.files?.[0];
        if (!f) return;
        if (f.size > 5e6) { B.err = "Couldn't read that map file: it's over 5 MB. Export a smaller area from openstreetmap.org."; return draw(); }
        const rd = new FileReader();
        rd.onload = () => buildingFind({file: String(rd.result).split(",")[1] || ""});
        rd.onerror = () => { B.err = "Couldn't read that map file. Try exporting it again from openstreetmap.org."; draw(); };
        rd.readAsDataURL(f);
        return;
      }
      if (e.target.name === "lmKind") chooseKind(e.target.value);
    });
    box.addEventListener("input", e => {
      if (e.target.id === "lmGuideAlpha") { G.alpha = +e.target.value / 100; if (L.planId) guideKeep(L.planId); return plan(); }
      if (e.target.id === "lmRoomW" || e.target.id === "lmRoomD") {   // (typed measurements: whole metres, 1 to 30)
        const v = Math.round(+e.target.value);
        if (!(v >= 1 && v <= ROOM_MOST)) return;
        L[e.target.id === "lmRoomW" ? "rw" : "rd"] = v; L.roomSize = "own";
        $l("#lmRoomSize").value = "own"; $l("#lmPlanNote").textContent = `${L.w} × ${L.d} tiles with the street. ${toolHint()}`;
        return;
      }
      if (e.target.id === "lmBldPlace") { B.place = e.target.value; return; }
      if (e.target.id === "lmName") { L.name = e.target.value; L.check = null; $l("#lmWhat").textContent = L.name || "A new lot"; keepSoon(); }
      if (e.target.id === "lmDesc") { L.desc = e.target.value; L.check = null; keepSoon(); }
    });
    box.addEventListener("keydown", keys);
  }
  // (8.37) Tab and Shift+Tab go round the Lot maker, not the page or the Map behind it
  function trapTab(e) {
    const items = [...L.box.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]):not([type=hidden]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')]
      .filter(el => el.getClientRects().length && !el.closest("[hidden], [inert]"));
    if (!items.length) return;
    const first = items[0], last = items[items.length - 1], at = document.activeElement;
    if (!L.box.contains(at)) { e.preventDefault(); (e.shiftKey ? last : first).focus(); }
    else if (e.shiftKey && at === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && at === last) { e.preventDefault(); first.focus(); }
  }
  // (8.37) a key pressed with the keyboard nowhere (after a click on empty space): the Lot maker's, as Scene's outside
  const outsideKeys = e => {
    if (!L.open || L.box?.contains(e.target) || e.target !== document.body && e.target !== document.documentElement) return;
    if (document.querySelector("#ask")?.open) return;
    keys(e);
  };
  // (8.37, MK2) the browser's own undo stays only in boxes being typed in; after a list, slider or tick box, Ctrl+Z is the plan's
  const TEXT_UNDO = "textarea, input:not([type=range]):not([type=checkbox]):not([type=radio]):not([type=color]):not([type=file]):not([type=button]):not([type=submit])";
  function keys(e) {
    if (e.key === "Tab") return trapTab(e);
    if (e.key === "Escape") {
      e.preventDefault();
      if (L.drag) { if (L.drag.tool === "move" && L.drag.before) restore(L.drag.before); L.drag = null; L.note = ""; plan(); }   // (8.42: the picture goes back)
      else if (L.sel && L.tool === "select" && e.target.id === "lmPlan") { L.sel = null; plan(); }
      else if (e.target.matches?.(TYPING)) e.target.blur();   // (8.35: out of the box, not the whole Lot maker)
      else if (L.sel) { L.sel = null; plan(); }   // (8.37, item 51: steps back first)
      else Studio.escClose(e, $l("#lmClose"), "the Lot maker");
      return;
    }
    if (e.key === "Enter" && e.target.id === "lmBldPlace") { e.preventDefault(); $l("#lmBldFind")?.click(); return; }
    if (L.start && planKeys(e)) { e.preventDefault(); return; }   // (8.37, items 39, 43: the plan's own keys)
    if (e.key === " " && e.target.id === "lmPlan") { e.preventDefault(); L.space = true; return; }
    if (e.key.toLowerCase() === "r" && L.tool === "things" && !e.ctrlKey && !e.metaKey && !/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) { L.thingDir = TURN_NEXT[L.thingDir]; return draw(); }
    if ((e.ctrlKey || e.metaKey) && !e.target.matches?.(TEXT_UNDO) && L.start) {
      if (e.key.toLowerCase() === "z") { e.preventDefault(); step(!e.shiftKey); }
      else if (e.key.toLowerCase() === "y") { e.preventDefault(); step(false); }
    }
  }

  // ---------------------------------------------------------------- open and close
  async function load() {
    try {
      const r = await api("/api/studio/lots/start.json?hood=" + encodeURIComponent(L.hood));
      L.loaded = true;
      if (r.error) { L.err = r.error; L.sizes = []; L.made = []; }
      else {
        L.sizes = r.sizes; L.tested = !!r.tested; L.made = r.made; L.next = r.next; L.madeErr = r.made_error || ""; L.err = "";
        L.plans = r.plans || []; L.thingsTested = !!r.things_tested; L.stairsTested = !!r.stairs_tested; L.builtTested = !!r.built_stairs_tested; L.foundationsTested = !!r.foundations_tested;
        L.roomsTested = !!r.rooms_tested; L.roofsTested = !!r.roofs_tested; L.shedsTested = !!r.sheds_tested; L.mansardsTested = !!r.mansards_tested; L.worthTested = !!r.totals_tested; L.upstairsTested = !!r.upstairs_tested; L.tallTested = !!r.tall_tested; L.levelTested = !!r.level_tested; L.walls = r.walls || []; L.floors = r.floors || []; L.roofCovers = r.roofs || [];
        L.wall ||= r.wall || ""; L.floor ||= r.floor || ""; L.roofDefault = r.roof || ""; L.roof ||= L.roofDefault;
        api("/api/memorypeak?hood=" + encodeURIComponent(L.hood)).then(m => {   // (Phase 4c's gauge: the last time played)
          L.mem = m?.gauge || null;
          const el = $l("#lmMem"); if (el) el.textContent = memText();
        }).catch(() => { /* (no reading yet: the line says what it can) */ });
      }
    } catch (e) { L.err = couldnt("open the Lot maker", e); }
    if (L.open) draw();
  }
  let resizeT = 0;
  const onResize = () => { clearTimeout(resizeT); resizeT = setTimeout(() => { if (L.open && L.start) plan(); }, 150); };
  async function open(opts = {}) {
    if (L.open) { await close(); if (L.open) return; }   // (8.35: a No to closing over a lot that couldn't be kept)
    Object.assign(L, {open: true, hood: opts.hood || (typeof current !== "undefined" ? current : "") || "", start: null, sizes: [], made: [], kind: "home", w: 0, d: 0, scanSay: "", scanBad: false, health: null,
                      focus: opts.lot ? {id: opts.lot.id ?? null, name: opts.lot.name || ""} : null,
                      name: "", desc: "", picture: "", check: null, busy: false, err: "", madeErr: "",
                      wall: "", floor: "", loaded: false, ground: new Set(), tool: "room", level: 0, up: newStoreys(), sup: null,
                      roof: "", roofShape: "gable", roofs: [], planId: "", plans: [],
                      things: [], offer: null, offerFor: "", offerErr: "", thingKey: "", thingDir: 0, thingsTested: false,
                      hist: [], fut: [], drag: null, note: ""});
    freshLot(null);
    L.returnTo = document.activeElement;
    L.box = shell();
    wire(L.box);
    draw();
    L.box.querySelector("#lmClose").focus();
    addEventListener("resize", onResize);
    document.addEventListener("keydown", outsideKeys, true);
    await load();
    // (Phase 7, awareness map) from the Map's lot panel or a crash: straight to Lot check, or to one lot's history
    if (L.open && !L.err && (opts.check || opts.history)) await focusGo(opts.history);
  }
  async function close() {
    if (!L.open || L.asking) return;
    if (keepErr) {   // (8.35: the last keep failed, so closing loses those changes; 8.37: the tracker's own box)
      L.asking = true;
      const yes = await window.ask({title: "Close the Lot maker?", html: "<p>This lot couldn't be kept, so your latest changes are only on this screen.</p>", ok: "Close anyway", no: "Stay", danger: true});
      L.asking = false;
      if (!yes || !L.open) return;
      keepErr?.remove?.(); keepErr = null;
    }
    if (keepT) keep();   // (a change still waiting to be kept: kept now, as the Lot maker closes)
    L.open = false; L.seq++; L.run++;
    removeEventListener("resize", onResize);
    document.removeEventListener("keydown", outsideKeys, true);
    V3.gen++; V3.view?.close?.(); V3.view = null; V3.cv = null; V3.on = false;
    closeHistView(); Object.assign(HI, {lot: null, versions: null, cv: null, pics: {}});
    Object.assign(FAM, {sims: null, pick: {}, err: "", done: null, busy: false});
    L.box?.remove(); L.box = null; G.img = null;
    if (L.returnTo?.isConnected) L.returnTo.focus();
  }
// include lotmaker/editing.js
// include lotmaker/picker.js
  // (audit of 8.47, item 5) for leaving.js: a change still to be kept, and keeping it now (false if it couldn't be)
  const waiting = () => L.open && !!(keepT || keepRun || keepErr);
  const keepNow = async () => { if (keepT || keepErr) keep(); await keepRun; return !keepErr; };
  window.StudioLots = {open, close, waiting, keepNow, get state() { return L; }, get guide() { return G; }, get building() { return B; }, get facade() { return F; }, get room() { return R; }, scanFrom, facadeFrom, squareToQuad, stillFrom, roomFrom: async f => { R.img = await stillFrom(f) || null; R.matches = null; R.picked = null; draw(); }, get view3d() { return V3; }, STARTS, TOOLS, planOut, fromLot, price, wallKey, thingTiles, keep, regions, guideFrom, guideScale, roomChecks, raised, shedLines, planMask, measureRoom};
})();
