/* Sims 2 Tracker Studio: the Lot maker (Phase 6), opened from the side bar.

   It opens on the ways to start a lot (the owner's mock-up, 16 Dec 2026: phase6-lotmaker-mockup). Stage 2 makes the
   first of them: an empty lot of any size the game has, home or community, with its name and description, into the
   game's lot bin (studio/lots.py, studio_server.lots_*). The main screen is the mock-up's: the lot on the left, a plan
   view in the middle, and on the right what it adds up to and what happens before it goes in (always shown, Q5). The
   player places the lot from the bin with the game's own tool. Put in the lot bin waits for its test in the game
   ("tested"); Check works now. Stage 2b adds one room of ordinary walls with a floor (studio/lotwalls.py), on flat
   ground 10 tiles from every edge, with its own switch ("rooms_tested"). The later stages add the builder's tools to
   the same screen. */
(() => {
  "use strict";
  const STARTS = [
    {key: "empty", title: "An empty lot", text: "Pick a size, from 2 × 3 up to 6 × 6, for a home or a community lot.", ready: true},
    {key: "plan", title: "From a floor plan", text: "A plan saved from a house listing, or drawn of your own home."},
    {key: "building", title: "From a real building", text: "A building's outline and storeys from OpenStreetMap, and your own photos of it."},
    {key: "photos", title: "From your photos", text: "Photos or a video of rooms, for walls, colours and furniture to check."},
    {key: "mine", title: "A lot you made", text: "Carry on with one you saved, or a copy of it."},
    {key: "shared", title: "A friend's shared lot", text: "Made again from your own game's files."},
  ];
  const L = {open: false, box: null, hood: "", start: null, sizes: [], tested: false, made: [], next: "", kind: "home", w: 0, d: 0,
             name: "", desc: "", picture: "", check: null, busy: false, err: "", madeErr: "", returnTo: null, seq: 0,
             room: false, rw: 4, rd: 4, wall: "", floor: "", walls: [], floors: [], roomsTested: false, spot: []};
  const $l = s => L.box?.querySelector(s);
  const say = t => `<p class="hint">${esc(t)}</p>`;
  const errP = t => `<p class="hint sc-err" role="alert">${esc(t)}</p>`;
  const blocks = n => n / 10;

  function shell() {
    const box = document.createElement("div");
    box.id = "studioLots"; box.className = "studio-maker"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "Lot maker");
    box.innerHTML = `<div class="sc-top mk-top"><div class="mk-title"><b>Lot maker</b> <small id="lmWhat"></small></div><span class="sc-gap"></span>`
      + `<button type="button" class="btn small" id="lmHome" title="Choose another way to start">All ways to start</button>`
      + `<button type="button" class="btn small sc-close" id="lmClose" title="Close (Esc)">Close</button></div>`
      + `<div class="mk-body" id="lmBody"></div>`;
    document.body.appendChild(box);
    return box;
  }
  function draw() {
    if (!L.box) return;
    $l("#lmWhat").textContent = L.start ? (L.name || "A new lot") : "";
    $l("#lmHome").hidden = !L.start;
    const body = $l("#lmBody");
    body.innerHTML = L.start ? main() : home();
    if (L.start) plan();
  }

  // ---------------------------------------------------------------- the ways to start, and the lots in the bin
  function home() {
    const card = s => `<button type="button" class="mk-kind${s.ready ? "" : " dim"}" data-lm-start="${s.key}"${s.ready ? "" : " disabled"}>`
      + `<b>${esc(s.title)}</b><span>${esc(s.text)}</span>${s.ready ? "" : `<span class="mk-status no">Later</span>`}</button>`;
    return `<div class="mk-home"><p class="hint">Make a lot, then put it in the game's lot bin. You place it from the bin in the neighbourhood view, with the game's own tool.</p>`
      + (L.err ? errP(L.err) : "")
      + `<h3 class="mk-h">Start a lot</h3><div class="mk-kinds">${STARTS.map(card).join("")}</div>`
      + `<h3 class="mk-h">In your lot bin</h3>${madeList()}</div>`;
  }
  function madeList() {
    if (L.madeErr) return `<div id="lmMade">${errP(L.madeErr)}</div>`;
    if (!L.made.length) return `<div id="lmMade">${say("Nothing yet. Lots you put in the lot bin are listed here, with Undo for each.")}</div>`;
    return `<div id="lmMade"><ul class="sc-songs">${L.made.map((r, i) => `<li>${esc(r.what)} <span class="hint">${esc(r.made ? vDate(r.made) : "")}</span>`
      + `${r.state === "saved" ? "" : ` <span class="hint">(not saved properly: Undo takes it out)</span>`}`
      + ` <button type="button" class="btn small" data-lm-undo="${i}" title="Takes it out of the lot bin; nothing is deleted"${L.busy ? " disabled" : ""}>Undo</button></li>`).join("")}</ul>`
      + say("Undo takes a lot out of the lot bin. Lots you've already placed in a neighbourhood stay there.") + `</div>`;
  }

  // ---------------------------------------------------------------- the main screen
  function sizeButtons() {
    const mine = L.sizes.filter(s => s.kind === L.kind);
    return `<div class="lm-sizes" role="group" aria-label="Lot size">${mine.map(s => `<button type="button" class="chip-btn${s.width === L.w && s.depth === L.d ? " on" : ""}" `
      + `data-lm-size="${s.width}x${s.depth}" aria-pressed="${s.width === L.w && s.depth === L.d}">${blocks(s.width)} × ${blocks(s.depth)}</button>`).join("")}</div>`;
  }
  function main() {
    const c = L.check, built = L.room && L.spot.length === 4, ready = L.tested && (!L.room || L.roomsTested);
    const put = !L.tested ? say("Lots go in the lot bin once they've been tested in the game. Until then, Check shows what would go in.")
      : !ready ? say("Lots with a room go in once they've been tested in the game. Until then, Check shows what would go in.") : "";
    return `<div class="lm-main">`
      + `<aside class="lm-side"><h4>Lot</h4>`
      + `<div class="lm-kind" role="group" aria-label="Kind of lot">${["home", "community"].map(k => `<label><input type="radio" name="lmKind" value="${k}"${L.kind === k ? " checked" : ""}> ${k === "home" ? "Home" : "Community lot"}</label>`).join("")}</div>`
      + `<h4>Size</h4>${sizeButtons()}<p class="hint">In 10-tile blocks, wide by deep. The street takes the front 10 tiles of every lot.</p>`
      + `<label class="lm-field">Name <input type="text" id="lmName" maxlength="40" value="${esc(L.name)}" placeholder="My lot" autocomplete="off"></label>`
      + `<label class="lm-field">Description <textarea id="lmDesc" maxlength="300" rows="3">${esc(L.desc)}</textarea></label>`
      + `<h4>A room</h4><label class="lm-kind"><span><input type="checkbox" id="lmRoom"${L.room ? " checked" : ""}> Add a room</span></label>`
      + (L.room ? `<div class="lm-room"><label class="lm-field">Wide <input type="number" id="lmRoomW" min="2" max="40" value="${L.rw}"></label>`
        + `<label class="lm-field">Deep <input type="number" id="lmRoomD" min="2" max="40" value="${L.rd}"></label></div>`
        + `<label class="lm-field">Walls <select id="lmWall">${L.walls.map(r => `<option value="${r.guid}"${r.guid === L.wall ? " selected" : ""}>${esc(r.name)}</option>`).join("")}</select></label>`
        + `<label class="lm-field">Floor <select id="lmFloor">${L.floors.map(r => `<option value="${r.guid}"${r.guid === L.floor ? " selected" : ""}>${esc(r.name)}</option>`).join("")}</select></label>`
        + `<p class="hint">In tiles. It goes in the middle of the lot, on flat ground at least 10 tiles from every edge.</p>` : "")
      + `</aside>`
      + `<section class="lm-plan"><canvas id="lmPlan" aria-label="Plan of the lot"></canvas>`
      + `<p class="hint" id="lmPlanNote">${L.w ? `${L.w} × ${L.d} tiles with the street, 1 tile = 1 m. ${built ? "One room on it." : "Nothing is built on it yet."}` : ""}</p></section>`
      + `<aside class="lm-side lm-right"><h4>The lot so far</h4>`
      + `<dl class="lm-facts"><dt>Built</dt><dd>${built ? `A room of ${L.spot[2] - L.spot[0]} × ${L.spot[3] - L.spot[1]} tiles` : "Nothing yet"}</dd><dt>Things placed</dt><dd>None</dd>`
      + `<dt>Lot size</dt><dd>${L.w ? `${L.w} × ${L.d} tiles` : "Choose a size"}</dd>${L.w ? `<dt>To build on</dt><dd>${L.w} × ${L.d - STREET} tiles</dd>` : ""}`
      + `<dt>Game memory</dt><dd>Adds nothing the game loads</dd></dl>`
      + `<h4>The lot bin's picture</h4>${L.picture ? `<img class="lm-pic" id="lmPic" src="${L.picture}" alt="The picture the lot bin shows for this lot" width="150" height="150">` : say("Choose a size to see it.")}`
      + `<h4>Before it goes in</h4>`
      + say("Checked twice, listed in Changes to your game, and Undo takes it out of the lot bin. The game must be closed.")
      + (c ? (c.ok ? `<p class="hint" id="lmChecked">Checked: ${c.resources} parts, ${Math.max(1, Math.round(c.size / 1024))} KB. It would go in as ${esc(c.next || "the next lot")}.</p>`
                   : errP("Not ready: " + (c.problems[0] || "it didn't pass"))) : "")
      + (L.err ? errP(L.err) : "") + put
      + `<div class="lm-go"><button type="button" class="btn small" id="lmCheck"${L.busy || !L.w ? " disabled" : ""}>Check</button>`
      + `<button type="button" class="btn small primary" id="lmPut" title="Saves it into the game's lot bin; the game must be closed"${L.busy || !L.w || !ready ? " disabled" : ""}>Put in the lot bin…</button></div>`
      + `</aside></div>`;
  }
  // (the plan view: the lot's tiles, a heavier line every 10, and the street, which takes the front 10 tiles of the
  // lot, along the bottom; the same as the bin's picture, lots.plan_picture)
  const STREET = 10;
  const streetColour = k => k === 0 || k === STREET - 1 ? "#c4beb0" : k === 1 || k === STREET - 2 ? "#78965c" : "#484a4e";
  function plan() {
    const cv = $l("#lmPlan");
    if (!cv || !L.w) return;
    const box = cv.parentElement.getBoundingClientRect(), ratio = devicePixelRatio || 1;
    const room = Math.max(200, Math.min(box.width - 24, 900));
    const t = Math.max(4, Math.floor(Math.min(room / (L.w + 2), (Math.max(260, innerHeight - 220)) / (L.d + 2))));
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
    if (L.room && L.spot.length === 4) {   // (the room: its floor, then its walls)
      const [x0, y0, x1, y1] = L.spot;
      g.fillStyle = "#e2dccd"; g.fillRect(t + x0 * t, t + y0 * t, (x1 - x0) * t, (y1 - y0) * t);
      g.strokeStyle = "#3b3a37"; g.lineWidth = Math.max(2, t / 3); g.strokeRect(t + x0 * t, t + y0 * t, (x1 - x0) * t, (y1 - y0) * t);
    }
    g.font = `${Math.max(11, Math.min(14, t * 1.5))}px system-ui, sans-serif`; g.textBaseline = "middle";
    g.fillStyle = "#f2efe6"; g.fillText("Street", t * 2, t + (L.d - STREET / 2 - 1.5) * t);
  }

  // ---------------------------------------------------------------- what the player does
  const ask = () => ({hood: L.hood, kind: L.kind, width: L.w, depth: L.d, name: L.name.trim() || "My lot", description: L.desc,
                      ...(L.room ? {room: {width: L.rw, depth: L.rd, wall: L.wall, floor: L.floor}} : {})});
  async function preview() {
    const seq = ++L.seq;
    L.picture = ""; L.check = null;
    try {
      const r = await api("/api/studio/lots/preview", ask());
      if (seq !== L.seq || !L.open) return;
      L.err = r.error || ""; L.picture = r.picture || ""; L.spot = r.room || [];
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
    if (!confirm(`Put “${L.name.trim() || "My lot"}” in the lot bin? The game must be closed. Undo takes it out again.`)) return;
    L.busy = true; L.err = ""; draw();
    try {
      const r = await api("/api/studio/lots/put", ask());
      if (r.error) L.err = r.error;
      else { toast(`In the lot bin as ${r.file}. Place it from the bin in the neighbourhood view.`); await load(); L.start = null; }
    } catch (e) { L.err = couldnt("put it in the lot bin", e); }
    L.busy = false;
    if (L.open) draw();
  }
  async function undo(i) {
    const r0 = L.made[i];
    if (!r0) return;
    L.busy = true; draw();
    try {
      const r = await api("/api/studio/lots/undo", {hood: L.hood, file: r0.file});
      if (r.error) toast(r.error, true); else toast("Taken out of the lot bin");
    } catch (e) { toast(couldnt("undo it", e), true); }
    L.busy = false;
    await load();
  }
  function choose(w, d) {
    L.w = w; L.d = d;
    draw(); preview();
  }
  function wire(box) {
    box.addEventListener("click", e => {
      const t = e.target.closest("button");
      if (!t || t.disabled) return;
      const ds = t.dataset;
      if (t.id === "lmClose") return close();
      if (t.id === "lmHome") { L.start = null; L.err = ""; return draw(); }
      if (t.id === "lmCheck") return runCheck();
      if (t.id === "lmPut") return put();
      if (ds.lmStart === "empty") {
        L.start = "empty"; L.err = ""; L.check = null; L.picture = "";
        const first = L.sizes.find(s => s.kind === L.kind && s.width === 30 && s.depth === 30) || L.sizes.find(s => s.kind === L.kind);
        if (first) return choose(first.width, first.depth);
        L.err = "Your game has no lot templates to start from."; return draw();
      }
      if (ds.lmSize) { const [w, d] = ds.lmSize.split("x").map(Number); return choose(w, d); }
      if (ds.lmUndo) return undo(+ds.lmUndo);
    });
    box.addEventListener("change", e => {
      const id = e.target.id;
      if (id === "lmRoom") { L.room = e.target.checked; L.spot = []; return L.w ? preview() : draw(); }
      if (id === "lmWall" || id === "lmFloor") { L[id === "lmWall" ? "wall" : "floor"] = e.target.value; return preview(); }
      if (id === "lmRoomW" || id === "lmRoomD") {
        const v = Math.max(2, Math.min(40, Math.round(+e.target.value) || 2));
        L[id === "lmRoomW" ? "rw" : "rd"] = v; e.target.value = v;
        return preview();
      }
      if (e.target.name === "lmKind") {
        L.kind = e.target.value;
        const same = L.sizes.find(s => s.kind === L.kind && s.width === L.w && s.depth === L.d) || L.sizes.find(s => s.kind === L.kind);
        if (same) choose(same.width, same.depth); else { L.w = L.d = 0; draw(); }
      }
    });
    box.addEventListener("input", e => {
      if (e.target.id === "lmName") { L.name = e.target.value; L.check = null; $l("#lmWhat").textContent = L.name || "A new lot"; }
      if (e.target.id === "lmDesc") { L.desc = e.target.value; L.check = null; }
    });
    box.addEventListener("keydown", e => { if (e.key === "Escape") { e.preventDefault(); close(); } });
  }

  // ---------------------------------------------------------------- open and close
  async function load() {
    try {
      const r = await api("/api/studio/lots/start.json?hood=" + encodeURIComponent(L.hood));
      L.loaded = true;
      if (r.error) { L.err = r.error; L.sizes = []; L.made = []; }
      else {
        L.sizes = r.sizes; L.tested = !!r.tested; L.made = r.made; L.next = r.next; L.madeErr = r.made_error || ""; L.err = "";
        L.roomsTested = !!r.rooms_tested; L.walls = r.walls || []; L.floors = r.floors || [];
        L.wall ||= r.wall || ""; L.floor ||= r.floor || "";
      }
    } catch (e) { L.err = couldnt("open the Lot maker", e); }
    if (L.open) draw();
  }
  let resizeT = 0;
  const onResize = () => { clearTimeout(resizeT); resizeT = setTimeout(() => { if (L.open && L.start) plan(); }, 150); };
  async function open(opts = {}) {
    if (L.open) close();
    Object.assign(L, {open: true, hood: opts.hood || (typeof current !== "undefined" ? current : "") || "", start: null, sizes: [], made: [], kind: "home", w: 0, d: 0,
                      name: "", desc: "", picture: "", check: null, busy: false, err: "", madeErr: "",
                      room: false, rw: 4, rd: 4, wall: "", floor: "", spot: [], loaded: false});
    L.returnTo = document.activeElement;
    L.box = shell();
    wire(L.box);
    draw();
    L.box.querySelector("#lmClose").focus();
    addEventListener("resize", onResize);
    await load();
  }
  function close() {
    if (!L.open) return;
    L.open = false; L.seq++;
    removeEventListener("resize", onResize);
    L.box?.remove(); L.box = null;
    if (L.returnTo?.isConnected) L.returnTo.focus();
  }
  window.StudioLots = {open, close, get state() { return L; }, STARTS};
})();
