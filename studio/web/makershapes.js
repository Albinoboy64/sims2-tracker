/* Make for the game: new shapes of the game's own clothes, hair, glasses and jewellery (8.47; studio/reshape.py, server_parts/shapes.py).
   Opened by maker.js for its "shapes" card, with the maker's own helpers as K. The player picks one of the game's pieces, then moves
   sliders or opens a copy of its shape they changed in Blender. The drawing here is a plain one of the piece's own points, shaded and in its
   colours, with the game's shape as a faint outline behind; the server works out every new point. */
"use strict";
(() => {
  if (window.StudioShapes) return;
  const PICK = [["clothes", "Clothes"], ["hair", "Hair"], ["accessories", "Glasses and jewellery"]];
  let K = null, Z = null, moveT = 0, moveN = 0, findT = 0;
  const fresh = () => ({pick: "clothes", find: "", items: null, total: 0, err: "", item: null, plan: null, sliders: {}, obj: null, objName: "", v: null, name: "", msg: "",
                        busy: false, check: null, yaw: 0.5, tilt: 0.1, own: false});
  const floats = b => new Float32Array(Uint8Array.from(atob(b), c => c.charCodeAt(0)).buffer), whole = b => new Uint32Array(Uint8Array.from(atob(b), c => c.charCodeAt(0)).buffer);
  const bytes = b => Uint8Array.from(atob(b), c => c.charCodeAt(0)), mesh = m => ({v: floats(m.v), t: whole(m.t), c: bytes(m.c)});
  const here = () => K.M.open && K.M.kind === "shapes", $ = s => K.$m(s);

  async function list() {
    const z = Z, pick = z.pick;
    let got;
    try { got = await K.api(`/api/studio/make/items.json?hood=${encodeURIComponent(K.M.hood)}&kind=${pick}&only=shapes&find=${encodeURIComponent(z.find)}`); }
    catch (e) { got = {error: `Couldn't list them: ${K.why(e)}. Try again.`}; }
    if (z !== Z || pick !== z.pick || !here() || z.item) return;
    z.items = got.items || []; z.total = got.total || 0; z.err = got.error || "";
    drawList();
  }
  const listHtml = () => Z.err ? K.errP(Z.err) : !Z.items ? K.progHtml(null, "Reading the game's list") : !Z.items.length ? K.say("Nothing matches.")
    : `<ul class="mk-items">${Z.items.map((x, i) => `<li class="mk-card"><button type="button" class="mk-item" data-sh-item="${i}"><b>${K.esc(x.label)}</b><small>${K.esc([x.what, x.who].filter(Boolean).join(", "))}</small></button></li>`).join("")}</ul>`
      + (Z.total > Z.items.length ? `<p class="hint">Showing ${Z.items.length} of ${Z.total}. Type more in Find to see others.</p>` : "");
  function drawList() { const el = $("#shList"); if (el) el.innerHTML = listHtml(); }

  function draw(body, k) {
    K = k;
    if (!Z || K.M.shapesNew) { K.M.shapesNew = false; Z = fresh(); list(); }
    body.innerHTML = Z.item ? editor() : `<div class="mk-shapes-pick"><p class="hint">Start from one of the game's own. Its pictures and the way it moves stay the game's; only its shape changes.</p>`
      + `<div class="mk-seg" role="group" aria-label="What to reshape">${PICK.map(([p, w]) => `<button type="button" class="chip-btn${Z.pick === p ? " on" : ""}" aria-pressed="${Z.pick === p}" data-sh-pick="${p}">${w}</button>`).join("")}</div>`
      + `<label class="sc-field"><span>Find</span><input type="search" id="shFind" value="${K.esc(Z.find)}" autocomplete="off"></label><div id="shList">${listHtml()}</div></div>`;
    wire(body.firstElementChild);
    paint();
  }
  function editor() {
    const p = Z.plan, back = `<p><button type="button" class="btn small" data-sh-back>Choose another</button></p>`;
    if (!p) return `<div class="mk-tables"><div class="mk-tb-form">${back}${Z.msg || K.progHtml(null, "Reading its shape")}</div></div>`;
    const c = Z.check, off = Z.busy ? " disabled" : "";
    return `<div class="mk-tables"><div class="mk-tb-form">${back}<div class="mk-from"><b>${K.esc(Z.item.label)}</b><small>${K.esc([p.part, Z.item.who].filter(Boolean).join(", "))}</small></div>`
      + (Z.obj ? K.say(`Using the shape in “${Z.objName}”.`) + `<p><button type="button" class="btn small" data-sh-noobj>Use the sliders instead</button></p>`
        : p.sliders.map(([key, label, lo, hi, unit]) => `<label class="sc-field"><span>${label}</span>`
          + `<input type="range" data-sh="${key}" min="${lo}" max="${hi}" step="1" value="${Z.sliders[key] || 0}" data-reset="0" data-unit="${unit === "%" ? "%" : " " + unit}"></label>`).join("")
          + `<p><button type="button" class="btn small" data-sh-zero>Back to the game's shape</button></p>`)
      + `<p><button type="button" class="btn small" id="shOwn" title="Hold to see the game's own" aria-pressed="${Z.own}">Hold to compare</button></p>`
      + `<label class="sc-field"><span>Name</span><input type="text" id="shName" maxlength="40" value="${K.esc(Z.name)}" autocomplete="off"></label>`
      + `<p><button type="button" class="btn small subtle" id="shCheck" title="Makes it and checks it as the game would read it"${off}>Check only</button> `
      + `<button type="button" class="btn small primary" id="shPut" title="Saves it into Downloads; the game must be closed"${Z.busy || !p.tested ? " disabled" : ""}>Put in the game…</button></p>`
      + (p.tested ? "" : K.say("New shapes are made and checked here, but can't go in the game until they've passed a test in the game itself."))
      + (Z.msg || "") + (c ? (c.ok ? K.say(`Checked: ${c.resources} parts, ${Math.max(1, Math.round(c.size / 1024))} KB, in ${c.colours === 1 ? "one colour" : `${c.colours} colours`}.`) : c.problems.map(K.errP).join("")) : "")
      + `<details class="mk-tb-photo"${Z.obj ? " open" : ""}><summary>Change the shape in Blender</summary><p class="hint">Save its shape, import the OBJ file in Blender, move its points, then export it as OBJ and open it here. Don't add, remove or join points: this one has ${p.points}.</p>`
      + `<p><button type="button" class="btn small" id="shSave">Save its shape…</button> <label class="btn small mk-file">Open a changed shape…<input type="file" id="shObj" accept=".obj" hidden></label></p></details>`
      + `</div><div class="mk-tb-view"><canvas id="shView" width="560" height="640" tabindex="0" aria-label="Its shape in 3D. Drag or use the arrow keys to turn it."></canvas>`
      + `<p class="hint">Drag to turn it. A plain drawing: the game shades it and moves it on a Sim.</p></div></div>`;
  }

  async function choose(item) {
    const z = Z;
    z.item = item; z.plan = null; z.sliders = {}; z.obj = null; z.v = null; z.check = null; z.msg = ""; z.name = item.label.split(",")[0].slice(0, 30);
    K.draw();
    let got;
    try { got = await K.api("/api/studio/shapes/plan", ask()); } catch (e) { got = {error: `Couldn't start from that: ${K.why(e)}. Try again.`}; }
    if (z !== Z || z.item !== item || !here()) return;
    if (got.error) z.msg = K.errP(got.error);
    else { z.plan = got; z.mesh = mesh(got.mesh); z.with = got.with.map(mesh); z.yaw = z.pick === "clothes" ? 0.4 : 0.6; }
    K.draw();
  }
  const ask = () => ({hood: K.M.hood, kind: Z.pick, key: Z.item.key, name: Z.name, ...(Z.obj ? {obj: Z.obj} : {sliders: Z.sliders})});
  function changed() {
    const z = Z;
    z.check = null; K.M.dirty = true;
    clearTimeout(moveT);
    if (!z.obj && !Object.values(z.sliders).some(Boolean)) { ++moveN; z.v = null; return paint(); }
    moveT = setTimeout(async () => {
      const n = ++moveN;
      let got;
      try { got = await K.api("/api/studio/shapes/move", ask()); } catch (e) { got = {error: `Couldn't show it: ${K.why(e)}. Try again.`}; }
      if (n !== moveN || z !== Z || !here()) return;
      const was = z.msg;
      z.msg = got.error ? K.errP(got.error) : "";
      if (got.error && z.obj) { z.obj = null; z.v = null; }
      else if (!got.error) z.v = floats(got.v);
      if (z.msg !== was) K.draw(); else paint();
    }, 90);
  }
  async function send(what) {
    const z = Z;
    if (z.busy || (what === "put" && !await K.askPut(K.M.hood, z.check))) return;
    z.busy = true; K.M.putting = what === "put"; z.msg = K.progHtml(null, what === "put" ? "Making it, checking it and saving it" : "Making it and checking it"); K.draw();
    let got;
    try { got = await K.api(`/api/studio/shapes/${what}`, ask()); }
    catch (e) { got = {error: `Couldn't ${what === "put" ? "put it in the game" : "check it"}: ${K.why(e)}. Try again.`}; }
    K.M.putting = false; z.busy = false;
    z.msg = got.error ? K.errP(got.error) : "";
    if (!got.error && what === "check") z.check = got;
    if (!got.error && what === "put") { K.M.made = null; K.M.dirty = false; z.msg = K.say(`Saved as “${got.file.replace(/\.package$/i, "")}”. Next time the game starts, it's in Create-a-Sim, marked with a star. Undo is in Changes to your game.`); }
    if (z === Z && here()) K.draw();
  }
  async function saveObj() {
    let got;
    try { got = await K.api("/api/studio/shapes/obj", ask()); } catch (e) { got = {error: `Couldn't save its shape: ${K.why(e)}. Try again.`}; }
    if (got.error) { Z.msg = K.errP(got.error); return K.draw(); }
    const a = Object.assign(document.createElement("a"), {href: URL.createObjectURL(new Blob([got.text], {type: "text/plain"})), download: got.name});
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
  }
  async function openObj(file) {
    if (file.size > 3.5e6) { Z.msg = K.errP("Couldn't open it: it's over 3.5 MB. Export only this shape."); return K.draw(); }
    // (only the points are sent: the rest of the file is the game's as it was)
    Z.obj = (await file.text()).split("\n").filter(l => l.startsWith("v ")).join("\n") || "none"; Z.objName = file.name; Z.msg = "";
    K.draw(); changed();
  }

  // The drawing: every triangle, furthest first, shaded by the way it faces
  function paint() {
    const cv = $("#shView");
    if (!cv || !Z?.plan) return;
    const g = cv.getContext("2d"), W = cv.width, H = cv.height, a = Z.yaw, cy = Math.cos(a), sy = Math.sin(a), ct = Math.cos(Z.tilt), st = Math.sin(Z.tilt);
    const now = Z.own || !Z.v ? Z.mesh.v : Z.v, lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    for (const v of [Z.mesh.v, ...(Z.v ? [Z.v] : []), ...Z.with.map(w => w.v)]) for (let i = 0; i < v.length; i++) { lo[i % 3] = Math.min(lo[i % 3], v[i]); hi[i % 3] = Math.max(hi[i % 3], v[i]); }
    const mid = lo.map((x, k) => (x + hi[k]) / 2), s = 0.86 * Math.min(W / Math.max(0.05, Math.hypot(hi[0] - lo[0], hi[1] - lo[1])), H / Math.max(0.05, hi[2] - lo[2]));
    // (the game's +y is a Sim's front: turned to face the player at yaw 0)
    const place = v => { const out = new Float32Array(v.length); for (let i = 0; i < v.length; i += 3) {
      const x = -(v[i] - mid[0]), y = v[i + 1] - mid[1], z = v[i + 2] - mid[2], X = x * cy + y * sy, Y = -x * sy + y * cy;
      out[i] = W / 2 + X * s; out[i + 1] = H / 2 - (z * ct - Y * st) * s; out[i + 2] = Y * ct + z * st; } return out; };
    g.clearRect(0, 0, W, H);
    const tris = [];
    for (const [v, m] of [...Z.with.map(w => [w.v, w]), [now, Z.mesh]]) {
      const p = place(v);
      for (let i = 0; i < m.t.length; i += 3) {
        const A = 3 * m.t[i], B = 3 * m.t[i + 1], C = 3 * m.t[i + 2], cross = (p[B] - p[A]) * (p[C + 1] - p[A + 1]) - (p[B + 1] - p[A + 1]) * (p[C] - p[A]);
        const e = [v[B] - v[A], v[B + 1] - v[A + 1], v[B + 2] - v[A + 2]], f = [v[C] - v[A], v[C + 1] - v[A + 1], v[C + 2] - v[A + 2]];
        const n = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]], len = Math.hypot(...n) || 1;
        const Y = (n[0] * sy + n[1] * cy) / len, light = 0.55 + 0.45 * Math.abs(Y * ct + n[2] / len * 0.35);
        if (cross) tris.push([p[A + 2] + p[B + 2] + p[C + 2], p[A], p[A + 1], p[B], p[B + 1], p[C], p[C + 1], ...[0, 1, 2].map(k => Math.round(m.c[i + k] * light))]);
      }
    }
    tris.sort((p, q) => p[0] - q[0]);
    for (const t of tris) {
      g.fillStyle = g.strokeStyle = `rgb(${t[7]},${t[8]},${t[9]})`; g.lineWidth = 0.7;
      g.beginPath(); g.moveTo(t[1], t[2]); g.lineTo(t[3], t[4]); g.lineTo(t[5], t[6]); g.closePath(); g.fill(); g.stroke();
    }
  }

  function wire(box) {
    box.addEventListener("click", e => {
      const t = e.target.closest("button");
      if (!t) return;
      const d = t.dataset;
      if (d.shPick) { Z.pick = d.shPick; Z.items = null; Z.err = ""; K.draw(); return list(); }
      if (d.shItem !== undefined) return choose(Z.items[+d.shItem]);
      if ("shBack" in d) { Z.item = null; Z.plan = null; Z.msg = ""; K.M.dirty = false; K.draw(); if (!Z.items) list(); return; }
      if ("shZero" in d) { Z.sliders = {}; K.draw(); return changed(); }
      if ("shNoobj" in d) { Z.obj = null; Z.v = null; K.draw(); return changed(); }
      if (t.id === "shCheck") return send("check");
      if (t.id === "shPut") return send("put");
      if (t.id === "shSave") return saveObj();
    });
    box.addEventListener("input", e => {
      const t = e.target;
      if (t.id === "shFind") { Z.find = t.value; clearTimeout(findT); findT = setTimeout(list, 250); }
      if (t.id === "shName") { Z.name = t.value; K.M.dirty = true; }
      if (t.dataset.sh) { Z.sliders[t.dataset.sh] = +t.value; changed(); }
    });
    box.addEventListener("change", e => { if (e.target.id === "shObj" && e.target.files[0]) openObj(e.target.files[0]); });
    const own = on => { if (Z.own !== on) { Z.own = on; $("#shOwn")?.setAttribute("aria-pressed", on); paint(); } };
    box.addEventListener("pointerdown", e => {
      if (e.target.id === "shOwn") { own(true); window.addEventListener("pointerup", () => own(false), {once: true}); }
      if (e.target.id !== "shView") return;
      let x = e.clientX, y = e.clientY;
      const cv = e.target;
      cv.setPointerCapture?.(e.pointerId);
      const move = ev => { Z.yaw += (ev.clientX - x) * 0.01; Z.tilt = Math.max(-1, Math.min(1, Z.tilt + (ev.clientY - y) * 0.006)); x = ev.clientX; y = ev.clientY; paint(); };
      cv.addEventListener("pointermove", move);
      cv.addEventListener("pointerup", () => cv.removeEventListener("pointermove", move), {once: true});
    });
    box.addEventListener("keydown", e => {
      if (e.target.id === "shOwn" && (e.key === " " || e.key === "Enter")) { e.preventDefault(); own(true); }
      if (e.target.id === "shView" && e.key.startsWith("Arrow")) { e.preventDefault();
        if (e.key === "ArrowLeft" || e.key === "ArrowRight") Z.yaw += e.key === "ArrowLeft" ? -0.15 : 0.15; else Z.tilt = Math.max(-1, Math.min(1, Z.tilt + (e.key === "ArrowUp" ? -0.1 : 0.1)));
        paint(); }
    });
    box.addEventListener("keyup", e => { if (e.target.id === "shOwn") own(false); });
    box.addEventListener("focusout", e => { if (e.target.id === "shOwn") own(false); });
  }
  window.StudioShapes = {draw, get state() { return Z; }, choose, openObj};
})();
