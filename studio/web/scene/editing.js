  // ---------------------------------------------------------------- (8.37, items 44-46) everyday editing
  // What's selected shows an outline; a click picks what's under the pointer (not the nearest Sim in a wide circle);
  // a drag keeps the floor under the pointer; the keys nudge, turn and raise what's selected; Ctrl+D copies a piece,
  // Ctrl+A selects everything, Ctrl+click adds to the selection and Ctrl+drag on empty floor draws a box round what to
  // select; a right-click opens a menu of the same actions; poses on the timeline are markers to click and drag.
  const NUDGE = 0.1, NUDGE_FINE = 0.02, TURN = 45 * deg, TURN_FINE = 5 * deg, RAISE = 0.05, RAISE_FINE = 0.01, RAISE_MAX = 10;
  // (the outline: round the Sim's bones, or a piece's own size, as the picture draws them)
  const BOX3 = new WeakMap();
  const box3Of = st => {
    if (!st?.body?.parts) return null;
    if (BOX3.has(st)) return BOX3.get(st);
    const bytes = b64 => new Float32Array(Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer);
    const b = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9];
    for (const pt of st.body.parts) {
      if (!pt.mesh?.pos) continue;
      const p = bytes(pt.mesh.pos);
      for (let k = 0; k < p.length; k += 3) for (let c = 0; c < 3; c++) { b[c] = Math.min(b[c], p[k + c]); b[c + 3] = Math.max(b[c + 3], p[k + c]); }
    }
    const out = b[0] <= b[3] ? b : null;
    BOX3.set(st, out);
    return out;
  };
  // a thing's box on the picture {x0, y0, x1, y1, depth}, or null when it isn't drawn
  function screenBox(ref) {
    if (!S.view) return null;
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, depth = 0, n = 0;
    const add = p => { if (!p || !Number.isFinite(p.x) || !Number.isFinite(p.y)) return; x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y); depth += p.depth || 0; n++; };
    if (ref[0] === "s") {
      const a = act(+ref.slice(1));
      if (!a?.sk || a.slot === undefined || a.rec.hidden) return null;
      const helpers = new Set(Object.keys(a.sk.at).filter(b => /_ik|target|_grip|_surface/.test(b)).map(b => a.sk.at[b]));   // (1115: the game's own aids, some a metre to the side)
      M.world(a.sk).forEach((w, j) => { if (!helpers.has(j)) add(projectOf(a, w.t)); });
      if (!n) return null;
      const h = y1 - y0, pad = Math.max(6, h * 0.06);
      return {x0: x0 - pad, y0: y0 - Math.max(10, h * 0.12), x1: x1 + pad, y1: y1 + pad, depth: depth / n};
    }
    const it = S.items[+ref.slice(1)];
    if (!it || it.slot === undefined || it.rec?.hidden) return null;
    const b = box3Of(it.stage);
    if (b) for (const x of [b[0], b[3]]) for (const y of [b[1], b[4]]) for (const z of [b[2], b[5]]) add(S.view.project([x, y, z], it.slot));
    else { const c = S.view.project([0, 0, 0.4], it.slot); if (c) { add({...c, x: c.x - 24, y: c.y - 24}); add({...c, x: c.x + 24, y: c.y + 24}); } }   // (not drawn yet: round its middle)
    return n ? {x0: x0 - 4, y0: y0 - 4, x1: x1 + 4, y1: y1 + 4, depth: depth / n} : null;
  }
  function selMarks() {
    const el = $("#scSelMarks");
    if (!el) return;
    const show = !S.playing && S.tool === "move" ? S.sel : [];
    const boxes = show.map(screenBox).filter(Boolean);
    el.innerHTML = boxes.map(b => `<i style="left:${b.x0.toFixed(1)}px;top:${b.y0.toFixed(1)}px;width:${(b.x1 - b.x0).toFixed(1)}px;height:${(b.y1 - b.y0).toFixed(1)}px"></i>`).join("");
  }
  // (plan 202) the thing drawn there by its own shape, or within a few pixels of it: {ref, at: the point on it}, or null
  function shapeAt(px, py) {
    const h = S.view?.hit?.(px, py);
    if (!h) return null;
    const i = S.actors.findIndex(a => a.slot === h.actor), k = i < 0 ? S.items.findIndex(it => it.slot === h.actor) : -1;
    return i >= 0 || k >= 0 ? {ref: i >= 0 ? "s" + i : "i" + k, at: h.at} : null;
  }
  // what's under the pointer: the nearest thing drawn there; else one with no shape to go by yet whose outline holds it,
  // or a Sim's or piece's middle within a short reach; "" for empty floor
  function hitAt(px, py) {
    const shape = shapeAt(px, py);
    if (shape) return shape.ref;
    let best = "", bd = 1e9;
    const refs = [...S.actors.map((_, i) => "s" + i), ...S.items.map((_, k) => "i" + k)];
    for (const ref of refs) {
      const thing = ref[0] === "s" ? S.actors[+ref.slice(1)] : S.items[+ref.slice(1)];
      if (S.view?.drawnNow?.(thing.slot)) continue;
      const b = screenBox(ref);
      if (b && px >= b.x0 && px <= b.x1 && py >= b.y0 && py <= b.y1 && b.depth < bd) { bd = b.depth; best = ref; }
    }
    if (best) return best;
    const i = simAt(px, py);
    if (i >= 0) { const a = act(i), b = a.sk?.at.pelvis ?? a.sk?.at.root_trans, p = b !== undefined && projectOf(a, M.world(a.sk)[b].t); if (p && Math.hypot(p.x - px, p.y - py) < 30) return "s" + i; }
    const k = itemAt(px, py);
    if (k >= 0) { const q = S.view.project([0, 0, 0.4], S.items[k].slot); if (q && Math.hypot(q.x - px, q.y - py) < 30) return "i" + k; }
    return "";
  }
  // the point on a level floor (height z) under the pointer, or null when the view is too flat to tell
  function planeAt(px, py, z = 0, steep = 0) {   // (steep: the least the pointer must look down)
    const cv = $("#scCv"), k = S.view?.camera;
    if (!cv || !k || !Number.isFinite(k.tilt) || !S.view.unproject) return null;
    const U = S.view.unproject(px - cv.clientWidth / 2, py - cv.clientHeight / 2, 1, -1);
    const ct = Math.cos(k.tilt), st = Math.sin(k.tilt), F = [ct * Math.sin(k.yaw), ct * Math.cos(k.yaw), -st], T = [k.cx + k.px, k.py, k.cz];
    const den = U[2] - F[2], d = den ? (z - T[2] - k.dist * F[2]) / den : -1;
    if (!(d > 0) || d > 400 || Math.abs(den) < 0.02 || (steep && den > -steep)) return null;
    const p = [0, 1, 2].map(c => T[c] + d * U[c] + (k.dist - d) * F[c]);
    return p.every(Number.isFinite) ? p : null;
  }
  // (snapping: on a lot or a room, the first thing moved lands on the tiles' half-metre grid; Alt moves freely)
  const snapsHere = () => !!(S.scene.lot || S.scene.room);
  const snapTo = v => Math.round(v * 2) / 2;
  // the selection's parts for one step of Undo (seated Sims go with their seat)
  const selParts = () => [...new Set([...selSims().map(x => "s" + x), ...(selItems().length ? ["items"] : []), ...(selItems().length ? S.scene.sims.map((r, x) => r.seat ? "s" + x : null).filter(Boolean) : [])])];
  const selRecs = () => [...selSims().map(i => [simRec(i), i]), ...selItems().map(k => [S.scene.items[k], -1, k])].filter(([r]) => r && !r.locked);
  // the selection moved by (mx, my) on the floor
  function moveBy(mx, my) {
    for (const i of selSims()) { const r = simRec(i); if (r.locked) continue; r.place.x += mx; r.place.y += my; if (r.seat) unseat(i, true); }
    for (const k of selItems()) {
      const r = S.scene.items[k]; if (r.locked) continue;
      r.place.x += mx; r.place.y += my; bedTub(k);
      S.scene.sims.forEach((s, i) => { if (s.seat?.item === k) seatPlace(i); });
    }
  }
  // a pointer drag's start, so what was grabbed stays under the pointer as it moves: at the height it was grabbed (plan
  // 253: at floor height, a Sim held by the waist ran ahead). Held level with the eye there's no height to follow, so
  // the drag then goes the plain way (moveSel), all through.
  let floorDrag = null;
  function floorDragStart(px, py) {
    const first = selRecs()[0]?.[0];
    if (!first) { floorDrag = null; return; }
    const held = shapeAt(px, py), z = held ? held.at[2] : first.place.z || 0, at = planeAt(px, py, z, held ? 0.06 : 0);
    floorDrag = at ? {at, first, x: first.place.x, y: first.place.y, z} : null;
  }
  // true when the drag was followed on the floor (otherwise the caller moves it the old way)
  function floorDragTo(px, py, free) {
    if (!floorDrag) return false;
    const now = planeAt(px, py, floorDrag.z);
    if (!now) return true;   // (past the horizon: it waits where it is)
    let x = floorDrag.x + now[0] - floorDrag.at[0], y = floorDrag.y + now[1] - floorDrag.at[1];
    if (snapsHere() && !free) { x = snapTo(x); y = snapTo(y); }
    moveBy(x - floorDrag.first.place.x, y - floorDrag.first.place.y);
    return true;
  }
  // a run of key presses on the selection is one step of Undo, as the joint keys are
  function keyEdit(fn) {
    const recs = selRecs();
    if (!recs.length) {
      if (S.sel.length) toast(`Locked: unlock ${S.sel.length > 1 ? "them" : "it"} under In the scene to change ${S.sel.length > 1 ? "them" : "it"}.`);
      return;
    }
    if (!dragStep && !dragStart(selParts(), "keys")) return;
    fn(recs);
    clearTimeout(keyStepT); keyStepT = setTimeout(dragEnd, 700);
    redraw();
  }
  function nudge(dx, dy, fine) {   // (dx, dy: -1, 0 or 1 across and into the picture)
    const c = S.view?.camera, cy = Math.cos(c?.yaw || 0), sy = Math.sin(c?.yaw || 0), by = fine ? NUDGE_FINE : NUDGE;
    keyEdit(() => moveBy(by * (-dx * cy + dy * sy), by * (dx * sy + dy * cy)));
  }
  function turnSel(fine, back = false) {
    const by = (fine ? TURN_FINE : TURN) * (back ? -1 : 1);
    keyEdit(recs => {
      for (const [r, i, k] of recs) {
        r.place.turn = (r.place.turn || 0) + by;
        if (i >= 0 && r.seat) unseat(i);
        if (k !== undefined) bedTub(k);
        if (k !== undefined) S.scene.sims.forEach((s, j) => { if (s.seat?.item === k) seatPlace(j); });
      }
    });
  }
  function raiseSel(up, fine) {
    const by = (fine ? RAISE_FINE : RAISE) * (up ? 1 : -1);
    keyEdit(recs => {
      for (const [r, i, k] of recs) {   // (2264: a sunken tub on ground below 0 isn't sent up to it, 2275: and can be put back down on it; whoever's on a piece goes with it)
        const was = r.place.z || 0, tub = S.items[k]?.stage?.holes;
        putUp(r, Math.max(tub ? Math.min(0, was, bedOf(k, was) ?? 0) : 0, Math.min(RAISE_MAX, was + by)));
        if (tub) S.items[k].bedStep = null;
        if (i >= 0 && r.seat) unseat(i);
        if (k !== undefined) carrySeated(k, (r.place.z || 0) - was);
      }
    });
  }
  function selectAll() {
    S.sel = [...S.scene.sims.map((r, i) => r.hidden ? null : "s" + i), ...S.scene.items.map((r, k) => r.hidden ? null : "i" + k)].filter(Boolean);
    S.lotSel = null;
    if (S.sel.length > 1) S.rtab = "together";
    sideAndTop(); redraw();
  }
  // Ctrl+D: the pieces selected, again beside themselves (Sims are in a scene once each)
  async function duplicateSel() {
    const ks = selItems();
    if (!ks.length) return toast(selSims().length ? "Only furniture can be copied: each Sim is in a scene once." : "Select a piece of furniture first.");
    if (S.scene.items.length + ks.length > MAX_PIECES) return toast(`A scene holds up to ${MAX_PIECES} pieces of furniture.`);
    const made = [];
    await change(["items"], async () => {
      for (const k of ks) {
        const src = S.scene.items[k], it = await newItem(src.key, src.model || "");
        if (!it) break;
        const {hidden, locked, ...keep} = src;
        Object.assign(it.rec, {...keep, place: {...src.place, x: src.place.x + 0.5, y: src.place.y + 0.5}});
        made.push("i" + (S.scene.items.length - 1));
      }
    });
    if (!made.length) return;
    S.sel = made; await refresh(); sideAndTop();
    toast(made.length > 1 ? `Copied ${made.length} pieces.` : "Copied.");
  }
  // (box select) Ctrl+drag or Shift+drag on empty floor: everything whose middle is inside joins the selection
  function boxShow(a, b) {
    const el = $("#scBox"); if (!el) return;
    if (!a) { el.hidden = true; return; }
    el.hidden = false;
    Object.assign(el.style, {left: Math.min(a[0], b[0]) + "px", top: Math.min(a[1], b[1]) + "px", width: Math.abs(b[0] - a[0]) + "px", height: Math.abs(b[1] - a[1]) + "px"});
  }
  function boxSelect(a, b) {
    const x0 = Math.min(a[0], b[0]), x1 = Math.max(a[0], b[0]), y0 = Math.min(a[1], b[1]), y1 = Math.max(a[1], b[1]);
    const got = [...S.actors.map((_, i) => "s" + i), ...S.items.map((_, k) => "i" + k)].filter(ref => {
      const bx = screenBox(ref); if (!bx) return false;
      const cx = (bx.x0 + bx.x1) / 2, cy = (bx.y0 + bx.y1) / 2;
      return cx >= x0 && cx <= x1 && cy >= y0 && cy <= y1;
    });
    S.sel = [...new Set([...S.sel, ...got])]; S.lotSel = null;
    if (S.sel.length > 1) S.rtab = "together";
    sideAndTop(); redraw();
  }
  // (the right-click menu) the same actions as the keys, for what's under the pointer or the empty floor
  let ctxSpot = null, ctxFrom = [0, 0, []];
  function ctxClose() {
    const m = $("#scCtx"), mine = m?.contains(document.activeElement);
    if (m) { m.hidden = true; m.innerHTML = ""; }
    if (mine) $("#scCv")?.focus({preventScroll: true});
  }
  // of: what it's for when it isn't what's under the pointer (the menu key, 1574): "s<n>", "i<n>", or "t<n>" on the lot
  function ctxOpen(px, py, of = "") {
    const m = $("#scCtx"); if (!m) return;
    if (S.playing) return toast("Stop what's playing first, then open the menu.", false, 4000, {one: "ctx"});
    const ref = of ? (of[0] === "t" ? null : of) : hitAt(px, py), before = [...S.sel];
    ctxFrom = [px, py, before, of];
    if (ref && !S.sel.includes(ref)) { S.sel = [ref]; S.lotSel = null; sideAndTop(); }
    const it = (act2, label, keyName, off = false) => `<button type="button" class="sc-mi" role="menuitem" data-sc-edit="${act2}"${off ? " disabled" : ""}>${label}${keyName ? `<kbd>${keyName}</kbd>` : ""}</button>`;
    let html;
    if (ref) {
      const r = ref[0] === "s" ? simRec(+ref.slice(1)) : S.scene.items[+ref.slice(1)], pieces = selItems().length;
      html = (ref[0] === "s" ? ctxSimRows(+ref.slice(1)) : ctxThingRows(ref, before)) + it("turn", "Turn", "R") + it("raise", "Raise", "Page Up") + it("lower", "Lower", "Page Down", !selRecs().some(([x]) => x.place.z))
        + (pieces ? it("dup", "Copy", "Ctrl+D") : "") + it("centre", "Centre the view on it", "")
        + `<button type="button" class="sc-mi" role="menuitem" data-sc-lock="${ref}">${r?.locked ? "Unlock" : "Lock"}</button>`
        + `<button type="button" class="sc-mi" role="menuitem" data-sc-hide="${ref}">Hide</button>`
        + it("remove", "Remove from the scene", "Delete");
    } else {
      // (on a lot, the scene can be moved to the spot clicked, another floor too: a double-click did this before)
      ctxSpot = lotInfo() ? lotFloorAt(px, py) : null;
      const n = of ? +of.slice(1) : lotThingAt(px, py);   // (E6: a sofa or bed on the lot itself, or anything there to look at)
      html = (n != null ? ctxThingRows("t" + n, before) : "") + it("all", "Select all", "Ctrl+A") + it("add", "Add…", "") + it("fit", "Fit everyone in", "F") + (ctxSpot ? it("spot", "Move the scene here", "") : "");
    }
    ctxShow(html);
  }
  function ctxBack() { const [px, py, before, of] = ctxFrom, now = S.sel; S.sel = before; ctxOpen(px, py, of); if (!S.sel.length) S.sel = now; }
  // (1574) the menu key, or Shift+F10: for what's selected, where it's drawn, or what's in the middle of the picture
  function ctxByKey() {
    const cv = $("#scCv"), ref = S.sel[0] || (S.lotSel != null ? "t" + S.lotSel : ""), t = ref[0] === "t" && lotThing(S.lotSel);
    const at = t ? S.room?.slot !== undefined && S.view?.project([t[4], t[5], t[6] + 0.5], S.room.slot) : null, b = ref && !t ? screenBox(ref) : null;
    const [x, y] = b ? [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2] : at ? [at.x, at.y] : [cv.clientWidth / 2, cv.clientHeight / 2];
    ctxOpen(Math.max(0, Math.min(cv.clientWidth, x)), Math.max(0, Math.min(cv.clientHeight, y)), ref);
  }
  // the keys inside it: up and down its rows, right into a list, left back out
  function ctxKey(e, t) {
    const m = $("#scCtx"), rows = [...m.querySelectorAll("button:not([disabled])")], n = rows.indexOf(t.closest("button"));
    const to = {ArrowDown: (n + 1) % rows.length, ArrowUp: (n + rows.length - 1) % rows.length, Home: 0, End: rows.length - 1}[e.key];
    const go = e.key === "ArrowLeft" ? m.querySelector("[data-sc-ctx=back]") : e.key === "ArrowRight" && rows[n]?.querySelector("span + span[aria-hidden]") ? rows[n] : null;
    if (to === undefined && !go) return false;
    e.preventDefault();
    if (go) go.click(); else rows[to]?.focus();
    return true;
  }
  function ctxShow(html) {
    const m = $("#scCtx"), [px, py] = ctxFrom; if (!m) return;
    m.innerHTML = html; m.hidden = false;
    const st = $("#scStage")?.getBoundingClientRect(), cv = $("#scCv")?.getBoundingClientRect();
    const ox = (cv?.left || 0) - (st?.left || 0), oy = (cv?.top || 0) - (st?.top || 0);
    const w = m.offsetWidth, h = m.offsetHeight, W = st?.width || 800, H = st?.height || 600;
    Object.assign(m.style, {left: Math.max(0, Math.min(W - w, px + ox)) + "px", top: Math.max(0, Math.min(H - h, py + oy)) + "px"});
    m.querySelector("button:not([disabled])")?.focus({preventScroll: true});
  }
  async function editDo(what) {
    ctxClose();
    if (what === "turn") return turnSel(false);
    if (what === "raise") return raiseSel(true, false);
    if (what === "lower") return raiseSel(false, false);
    if (what === "dup") return duplicateSel();
    if (what === "all") return selectAll();
    if (what === "add") return addDialog("any");
    if (what === "fit") { fit(); return redraw(); }
    if (what === "remove") return removeSel();
    if (what === "spot") { const w = ctxSpot; ctxSpot = null; if (w && !S.playing) await moveSpot(w.at, w.level); return; }
    if (what === "centre") {
      const ref = S.sel[0]; if (!ref) return;
      if (ref[0] === "s") { const a = act(+ref.slice(1)), hip = a?.sk && worldOf(a, a.sk.at.pelvis !== undefined ? "pelvis" : "root_trans"); if (hip) lookAt(hip); }
      else { const k = +ref.slice(1); if (S.items[k]?.slot !== undefined) lookAt(S.view.placed([0, 0, 0.4], S.items[k].slot)); }
      return redraw();
    }
  }
  // (the timeline's poses as markers) a click goes to the pose; a drag moves it (every Sim shown with a pose there)
  function wireKeyMarks(bar) {
    bar.querySelectorAll("[data-sc-tk]").forEach(b => {
      b.onpointerdown = e => {
        if (S.playing) return;
        e.preventDefault();
        try { b.setPointerCapture(e.pointerId); } catch {}
        const at0 = +b.dataset.scTk, line = bar.getBoundingClientRect(), T = tl();
        let moved = false, to = at0;
        b.onpointermove = ev => {
          if (!moved && Math.abs(ev.clientX - e.clientX) < 4) return;
          moved = true;
          to = Math.max(0, Math.min(T.len, Math.round(((ev.clientX - line.left) / Math.max(1, line.width)) * T.len * 20) / 20));
          b.style.left = (100 * to / T.len).toFixed(2) + "%";
        };
        b.onpointerup = b.onpointercancel = async () => {
          b.onpointermove = b.onpointerup = b.onpointercancel = null;
          if (!moved) { scrub(at0); return timeBar(); }
          await movePoseMark(at0, to);
        };
      };
      b.onkeydown = e => {   // (the keyboard: Enter goes there; the arrows move it a tenth of a second, Shift a hundredth)
        const at0 = +b.dataset.scTk;
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); scrub(at0); return timeBar(); }
        if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
          e.preventDefault(); e.stopPropagation();
          const by = (e.shiftKey ? 0.05 : 0.1) * (e.key === "ArrowLeft" ? -1 : 1);
          movePoseMark(at0, Math.max(0, Math.min(tl().len, Math.round((at0 + by) * 100) / 100)), true);
        }
      };
    });
  }
  async function movePoseMark(from, to, refocus = false) {
    const si = (selSims().length ? selSims() : S.actors.map((_, i) => i)).filter(i => keysOf(i).some(k => Math.abs(k.at - from) < 0.05));
    if (!si.length || Math.abs(to - from) < 0.01) return timeBar();
    if (si.some(i => keysOf(i).some(k => Math.abs(k.at - to) < 0.05 && Math.abs(k.at - from) >= 0.05))) { toast("There's a pose there already: move it somewhere else first."); return timeBar(); }
    await change(si.map(i => "s" + i), () => {
      for (const i of si) simRec(i).keys = keysOf(i).map(k => Math.abs(k.at - from) < 0.05 ? {...k, at: Math.round(to * 100) / 100} : k).sort((x, y) => x.at - y.at);
    });
    scrub(to); timeBar(); sideAndTop();
    if (refocus) $(`[data-sc-tk="${Math.round(to * 100) / 100}"]`)?.focus({preventScroll: true});
  }
