  // ---------------------------------------------------------------- editing the plan (8.37, items 39-43)
  // A part of lotmaker.js (put together by pagefiles.py), in its closure: L, G, the plan's own functions and keys.
  // Select picks up what's placed; Erase takes one thing a click; the plan shows what a click or drag will do (red
  // with the reason when it won't be allowed); the wheel zooms round the pointer, Space or the middle button pans;
  // the arrow keys and Enter draw without a mouse; the number keys choose tools and Page Up and Page Down storeys.
  TOOLS.unshift({key: "select", label: "Select", hint: "Click a thing, door, window, wall or roof: drag it, R turns it, Delete removes it."});
  TOOLS.find(x => x.key === "erase").hint = "Click to take away one thing, or drag across an area.";
  TOOLS.find(x => x.key === "paint").hint = "Click inside a room to put the chosen walls, floor or both on all of it.";
  TOOLS.find(x => x.key === "move").hint = "Drag the floor plan picture, or nudge it with the arrow keys.";
  const ZOOM_MOST = 6, NEAR_WALL = 0.3;
  const PAINT_WHAT = [["both", "Walls and floor"], ["walls", "Walls only"], ["floor", "Floor only"]];
  // (the tool's own choices, in a bar of its own above the plan that keeps its height, so the plan doesn't jump)
  function optionBar() {
    const bits = [];
    if (L.tool === "paint") bits.push(`<label class="lm-field">Paint <select id="lmPaintWhat">${PAINT_WHAT.map(([k, n]) => `<option value="${k}"${(L.paintWhat || "both") === k ? " selected" : ""}>${n}</option>`).join("")}</select></label>`);
    if (L.tool === "select") bits.push(`<span class="hint" id="lmSelSay" role="status">${esc(selText())}</span>`);
    if (L.tool === "roof") bits.push(`<button type="button" class="btn small" id="lmRoofAll" title="Roofs every closed room, in the shape chosen on the left"${L.up.some(u => u.segs.size) ? "" : " disabled"}>Roof over the whole house</button>`);   // (E36)
    if (L.tool === "things") { loadThings(); bits.push(thingBar()); }   // (loadThings: again only for another kind or size)
    bits.push(`<span class="sc-gap"></span>${L.w ? viewSwitch() : ""}<button type="button" class="btn small" id="lmZoomOut" title="Zoom out (or the mouse wheel)"${(L.zoom || 1) > 1 ? "" : " disabled"}>−</button>`
      + `<button type="button" class="btn small" id="lmZoomIn" title="Zoom in (or the mouse wheel)"${(L.zoom || 1) < ZOOM_MOST ? "" : " disabled"}>+</button>`
      + `<button type="button" class="btn small" id="lmFit" title="The whole lot in view"${(L.zoom || 1) > 1 ? "" : " disabled"}>Fit</button>`);
    return `<div class="lm-optbar" id="lmOptBar">${bits.join("")}</div>`;
  }
  // ---- what's under the pointer, nearest single thing first: a thing, then a door or window, a wall, a roof, a floor
  function pickAt(p) {
    const [x, y] = tileOf(p), lev = L.level;
    const thing = L.things.findIndex(t => t.level === lev && kindOf(t) === "thing" && thingTiles(t).some(([i, j]) => i === x && j === y));
    if (thing >= 0) return {kind: "thing", i: thing};
    const wall = nearWall(p);
    if (wall) {
      const dw = L.things.findIndex(t => t.level === lev && kindOf(t) !== "thing" && wallKey(t) === wall);
      if (dw >= 0) return {kind: "opening", i: dw};
      return {kind: "wall", k: wall};
    }
    const roof = L.roofs.findIndex(r => r[5] === lev && x >= r[0] && x <= r[2] && y >= r[1] && y <= r[3]);
    if (roof >= 0) return {kind: "roof", i: roof};
    if (L.tiles.has(x + "," + y)) return {kind: "floor", k: x + "," + y};
    return null;
  }
  function nearWall(p) {   // (the wall nearest the point, within NEAR_WALL of a tile)
    let best = null, bd = NEAR_WALL;
    const [x, y] = tileOf(p);
    for (const k of [`${x},${y},h`, `${x},${y + 1},h`, `${x},${y},v`, `${x + 1},${y},v`]) {
      if (!L.segs.has(k)) continue;
      const [i, j, o] = k.split(","), d = o === "h" ? Math.abs(p[1] - j) : Math.abs(p[0] - i);
      if (d < bd) { bd = d; best = k; }
    }
    return best;
  }
  const selWords = {thing: "thing", opening: "door or window", wall: "wall", roof: "roof", floor: "floor tile"};
  function selText() {
    const s = L.sel;
    if (!s) return "Click something on the plan to pick it up.";
    const what = thingName(s) || (s.kind === "opening" ? (kindOf(L.things[s.i]) === "door" ? "A door" : "A window") : "A " + selWords[s.kind]);
    return `${what}: drag it, ${s.kind === "thing" || s.kind === "opening" ? "R turns it, " : s.kind === "roof" ? "R changes its shape, " : ""}Delete removes it.`;
  }
  const selOk = () => {   // (the selection still names something, after Undo or another change)
    const s = L.sel;
    if (!s) return false;
    if (s.kind === "thing" || s.kind === "opening") return !!L.things[s.i] && L.things[s.i].level === L.level;
    if (s.kind === "roof") return !!L.roofs[s.i] && L.roofs[s.i][5] === L.level;
    if (s.kind === "wall") return L.segs.has(s.k);
    return L.tiles.has(s.k);
  };
  // ---- a change tried on the plan and taken back: what a click or drag would do, without doing it
  function trial(fn) {
    const before = save(), note = L.note;
    try { return fn(); } finally { restore(before); L.note = note; }
  }
  const failed = r => typeof r === "string" ? !!r : !!(r && r.note && !r.partial);
  const why = r => typeof r === "string" ? r : r?.note || "";
  // ---- drags clipped to the part you can build on, instead of refused
  function clipRect(r) {
    const a = area();
    if (!a) return r;
    const c = [Math.max(r[0], a[0]), Math.max(r[1], a[1]), Math.min(r[2], a[2] - 1), Math.min(r[3], a[3] - 1)];
    return c[0] > c[2] || c[1] > c[3] ? r : c;
  }
  const clips = tool => tool === "roof" || tool === "erase" || tool === "floor" || tool === "room" && !L.roomSize;
  // ---- one thing taken away (a click with Erase, Delete with Select)
  function removeOne(s) {
    if (!s) return "";
    if (s.kind === "thing" || s.kind === "opening") L.things.splice(s.i, 1);
    else if (s.kind === "roof") L.roofs.splice(s.i, 1);
    else if (s.kind === "wall") { L.segs.delete(s.k); L.things = L.things.filter(t => t.level !== L.level || kindOf(t) === "thing" || L.segs.has(wallKey(t))); }
    else if (s.kind === "floor") L.tiles.delete(s.k);
    return "";
  }
  // ---- moving what's picked up by whole tiles (a wall: its straight run, and the room's sides with it)
  function moveSel(s, dx, dy) {
    if (!dx && !dy) return "";
    if (s.kind === "thing") {
      const t = L.things[s.i], moved = {...t, x: t.x + dx, y: t.y + dy}, tiles = thingTiles(moved);
      L.things.splice(s.i, 1);
      if (tiles.some(([i, j]) => !okTile(i, j) || takenAt(i, j, t.level) || L.level && !L.tiles.has(i + "," + j))) { L.things.splice(s.i, 0, t); return "It doesn't fit there: something's in the way, or it's off the clear part."; }
      const why = stairsProblem(moved) || stepsProblem(moved);
      if (why) { L.things.splice(s.i, 0, t); return why; }
      L.things.splice(s.i, 0, moved); return "";
    }
    if (s.kind === "roof") {
      const r = L.roofs[s.i], m = [r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy, r[4], r[5]];
      for (let x = m[0]; x <= m[2]; x++) for (let y = m[1]; y <= m[3]; y++) if (!okTile(x, y)) return "A roof goes over the clear part of the plan.";
      L.roofs[s.i] = m; return "";
    }
    if (s.kind === "opening") {   // (to the wall nearest where it's let go, on the same side as before)
      const t = L.things[s.i], key = t.key, dir = t.dir;
      L.things.splice(s.i, 1);
      const nt = {key, kind: t.kind, x: t.x + dx, y: t.y + dy, dir, level: t.level};
      const bad = !L.segs.has(wallKey(nt)) ? "Doors and windows go on a wall." : L.things.some(u => u.level === nt.level && kindOf(u) !== "thing" && wallKey(u) === wallKey(nt)) ? "That bit of wall already has a door or window."
        : thingTiles(nt).some(([i, j]) => i < 0 || j < 0 || i >= L.w || j >= L.d - STREET || takenAt(i, j, nt.level)) ? "The other side of that wall isn't free." : "";
      L.things.splice(s.i, 0, bad ? t : nt);
      return bad;
    }
    if (s.kind === "wall") return moveRun(s, dx, dy);
    return "";
  }
  function runOf(k) {   // (the straight run of walls k is part of: [first corner, last corner], "h" or "v")
    const [x, y, o] = k.split(","), X = +x, Y = +y;
    let a = o === "h" ? X : Y, b = a;
    const key = n => o === "h" ? `${n},${Y},h` : `${X},${n},v`;
    while (L.segs.has(key(a - 1))) a--;
    while (L.segs.has(key(b + 1))) b++;
    return {o, X, Y, a, b, keys: Array.from({length: b - a + 1}, (_, i) => key(a + i))};
  }
  function moveRun(s, dx, dy) {   // (a room's edge moved out or in: its sides grow or shrink, and the floor with it)
    const run = runOf(s.k), d = run.o === "h" ? dy : dx;
    if (!d) return "";
    const at = run.o === "h" ? run.Y : run.X, to = at + d;
    const sides = run.keys.map(k => L.segs.get(k));
    const ends = [run.a, run.b + 1];   // (the run's two corners, along it)
    const perp = (c, n) => run.o === "h" ? `${c},${n},v` : `${n},${c},h`;   // (a wall across the run's line, at corner c, from n to n+1)
    const tile = (c, n) => run.o === "h" ? `${c},${n}` : `${n},${c}`;
    for (const k of run.keys) L.segs.delete(k);
    const lo = Math.min(at, to), hi = Math.max(at, to);
    for (const c of ends) {
      const before = L.segs.has(perp(c, at - 1)), after = L.segs.has(perp(c, at));   // (a side going back from the run, or on from it)
      for (let n = lo; n < hi; n++) {
        const k = perp(c, n);
        if (d > 0 ? before : after) { if (!L.segs.has(k)) L.segs.set(k, [L.wall, L.wall]); }   // (grows out to the new line)
        else if (d > 0 ? after : before) L.segs.delete(k);                                       // (shrinks back to it)
      }
    }
    // (floor between the old line and the new: laid when the room grows towards it, taken up when it shrinks)
    for (let c = run.a; c <= run.b; c++) {
      const inside = L.tiles.get(tile(c, d > 0 ? at - 1 : at));
      for (let n = lo; n < hi; n++) {
        const k = tile(c, n);
        if (inside && !L.tiles.has(k)) L.tiles.set(k, inside);
        else if (!inside && L.tiles.has(k) && L.tiles.get(tile(c, d > 0 ? at : at - 1)) !== undefined) L.tiles.delete(k);
      }
    }
    run.keys.forEach((k0, i) => { const [x, y, o] = k0.split(","); L.segs.set(o === "h" ? `${x},${+y + d},h` : `${+x + d},${y},v`, sides[i]); });
    const moved = run.keys.map(k0 => { const [x, y, o] = k0.split(","); return o === "h" ? `${x},${+y + d},h` : `${+x + d},${y},v`; });
    if (![...L.segs.keys()].every(okSeg) || [...L.tiles.keys()].some(k => { const [i, j] = k.split(",").map(Number); return !okTile(i, j); }))
      return "A wall goes on the clear part of the plan.";
    L.things = L.things.filter(t => t.level !== L.level || kindOf(t) === "thing" || L.segs.has(wallKey(t)));
    s.k = moved[run.keys.indexOf(s.k)];
    return "";
  }
  function turnSel() {
    const s = L.sel;
    if (!selOk()) return;
    const before = save();
    if (s.kind === "thing") {
      const t = L.things[s.i], turned = {...t, dir: TURN_NEXT[t.dir]};
      L.things.splice(s.i, 1);
      const tiles = thingTiles(turned);
      const bad = tiles.some(([i, j]) => !okTile(i, j) || takenAt(i, j, t.level)), why = bad ? "" : stairsProblem(turned) || stepsProblem(turned);
      L.things.splice(s.i, 0, bad || why ? t : turned);
      if (bad || why) { L.note = why || "It doesn't fit turned that way here."; return draw(); }
    } else if (s.kind === "opening") {   // (flipped: the same bit of wall, facing the other way)
      const t = L.things[s.i], [bx, by] = behind(t), flipped = {...t, x: t.x + bx, y: t.y + by, dir: (t.dir + 4) % 8};
      L.things.splice(s.i, 1);
      const bad = wallKey(flipped) !== wallKey(t) || thingTiles(flipped).some(([i, j]) => i < 0 || j < 0 || i >= L.w || j >= L.d - STREET || takenAt(i, j, t.level));
      L.things.splice(s.i, 0, bad ? t : flipped);
      if (bad) { L.note = "The other side of that wall isn't free."; return draw(); }
    } else if (s.kind === "roof") {
      const r = L.roofs[s.i], shapes = roofShapes(r);
      L.roofs[s.i] = [...r.slice(0, 4), shapes[(shapes.indexOf(r[4]) + 1) % shapes.length], r[5]];
    } else return;
    L.note = ""; changed(before);
  }
  function deleteSel() {
    if (!selOk()) { L.sel = null; return; }
    const before = save();
    removeOne(L.sel); L.sel = null; L.note = "";
    changed(before);
  }
  // ---- the pointer on the plan: Select picks up and drags; Erase takes one thing on a click
  function selDown(p, e) {
    L.sel = pickAt(p);
    L.note = "";
    if (L.sel && L.sel.kind !== "floor") { L.drag = {tool: "select", from: p, now: p, sel: {...L.sel}, before: save()}; try { e.target.setPointerCapture(e.pointerId); } catch (_) { /* (the drag still works in the plan) */ } }
    draw();
  }
  function selDelta(d) {   // (whole tiles moved; a wall by the grid lines crossed)
    const f = d.sel.kind === "wall" ? cornerOf : tileOf, a = f(d.from), b = f(d.now);
    return [b[0] - a[0], b[1] - a[1]];
  }
  function selUp(d) {
    const [dx, dy] = selDelta(d);
    if (!dx && !dy) return draw();
    const r = moveSel(L.sel, dx, dy);
    if (r) { restore(d.before); L.note = r; return draw(); }
    L.note = ""; changed(d.before);
  }
  const isClick = d => Math.hypot(d.now[0] - d.from[0], d.now[1] - d.from[1]) < 0.25;
  // ---- the preview: what a click or drag will do, red with the reason when it won't be allowed
  function hoverAt(p) { L.hover = p; if (!L.drag) plan(); }
  function editDraw(g, t) {
    const X = v => t + v * t, d = L.drag && L.drag.now ? L.drag : null, p = d ? d.now : L.hover;
    const bad = "rgba(190,60,50,.35)", badLine = "rgba(190,60,50,.95)", good = "rgba(70,110,170,.25)", goodLine = "rgba(70,110,170,.95)";
    let reason = "";
    if (selOk()) {   // (what's picked up, outlined)
      const s = L.sel;
      g.save(); g.strokeStyle = "#f5b301"; g.lineWidth = Math.max(2, t / 4); g.setLineDash([Math.max(3, t / 3), Math.max(2, t / 4)]);
      if (s.kind === "thing") for (const [i, j] of thingTiles(L.things[s.i])) g.strokeRect(X(i), X(j), t, t);
      else if (s.kind === "roof") { const r = L.roofs[s.i]; g.strokeRect(X(r[0]), X(r[1]), (r[2] - r[0] + 1) * t, (r[3] - r[1] + 1) * t); }
      else if (s.kind === "floor") { const [i, j] = s.k.split(",").map(Number); g.strokeRect(X(i), X(j), t, t); }
      else {
        const k = s.kind === "opening" ? wallKey(L.things[s.i]) : s.k, [x, y, o] = k.split(",");
        g.beginPath(); g.moveTo(X(+x), X(+y)); g.lineTo(X(+x + (o === "h")), X(+y + (o === "v"))); g.stroke();
      }
      g.restore();
    }
    if (d && d.tool === "select" && d.sel) {   // (where it would go)
      const [dx, dy] = selDelta(d);
      if (dx || dy) {
        const r = trial(() => { const s = {...d.sel}; restore(d.before); return moveSel(s, dx, dy); });
        reason = r;
        g.fillStyle = r ? bad : good;
        if (d.sel.kind === "thing") for (const [i, j] of thingTiles(L.things[d.sel.i])) g.fillRect(X(i + dx), X(j + dy), t, t);
        if (d.sel.kind === "roof") { const q = L.roofs[d.sel.i]; g.fillRect(X(q[0] + dx), X(q[1] + dy), (q[2] - q[0] + 1) * t, (q[3] - q[1] + 1) * t); }
      }
    } else if (d && ["room", "floor", "roof", "erase"].includes(d.tool)) {   // (the area, its size, and whether it's allowed)
      const r0 = rect(d), r = clips(d.tool) ? clipRect(r0) : r0, w = r[2] - r[0] + 1, h = r[3] - r[1] + 1;
      const res = d.tool === "erase" ? "" : trial(() => d.tool === "room" ? addRoom(r) : d.tool === "floor" ? addFloor(r) : addRoof(r));
      reason = failed(res) ? why(res) : "";
      g.fillStyle = reason ? bad : d.tool === "erase" ? "rgba(190,60,50,.25)" : good;
      g.fillRect(X(r[0]), X(r[1]), w * t, h * t);
      label(g, t, `${w} × ${h} ${w * h === 1 ? "tile" : "tiles"}`, X(r[0]) + w * t / 2, X(r[1]) - t * .6);
    } else if (d && d.tool === "wall") {
      const [a, b] = wallLine(d), n = Math.abs(b[0] - a[0]) + Math.abs(b[1] - a[1]);
      const res = trial(() => addWall(a, b));
      reason = why(res);
      g.strokeStyle = reason ? badLine : goodLine; g.lineWidth = Math.max(2, t / 3);
      g.beginPath(); g.moveTo(X(a[0]), X(a[1])); g.lineTo(X(b[0]), X(b[1])); g.stroke();
      label(g, t, `${n} ${n === 1 ? "tile" : "tiles"}`, (X(a[0]) + X(b[0])) / 2, Math.min(X(a[1]), X(b[1])) - t * .6);
    } else if (!d && p && L.w) {   // (before pressing: the outline of what a click would do)
      const [x, y] = tileOf(p);
      if (L.tool === "room" && L.roomSize) {
        const r = [x, y, x + L.rw - 1, y + L.rd - 1], res = trial(() => addRoom(r));
        reason = why(res);
        g.fillStyle = reason ? bad : good; g.fillRect(X(x), X(y), L.rw * t, L.rd * t);
        label(g, t, `${L.rw} × ${L.rd} tiles`, X(x) + L.rw * t / 2, X(y) - t * .6);
      } else if (L.tool === "things" && L.thingKey) {
        const res = trial(() => addThing(p));
        const o = (L.offer || []).find(r => r.key === L.thingKey);
        reason = o && asThing(o.kind) !== "thing" && !nearWall(p) ? "" : why(res);   // (720: on the way to a wall, nothing's wrong yet; a click there still says)
        if (o && asThing(o.kind) === "thing") {
          const ghost = {key: o.key, kind: o.kind, x, y, dir: L.thingDir, level: L.level};
          if (isSteps(ghost)) stepsTurned(ghost);
          g.fillStyle = reason ? bad : "rgba(138,109,74,.55)";
          for (const [i, j] of thingTiles(ghost)) g.fillRect(X(i) + t * .1, X(j) + t * .1, t * .8, t * .8);
          if (isStairs(ghost)) stairsLanding(g, t, ghost);
          const [fx, fy] = FRONT[ghost.dir];   // (its front, as the placed ones show it)
          g.fillStyle = "#f2efe6"; g.fillRect(X(x) + t * (fx > 0 ? .7 : .2), X(y) + t * (fy > 0 ? .7 : .2), t * (fx ? .1 : .6), t * (fy ? .1 : .6));
        } else {
          const k = nearWall(p);
          if (k) { const [i, j, oo] = k.split(","); g.strokeStyle = reason ? badLine : o?.kind === "door" ? "#b07a3e" : "#8ec3e6"; g.lineWidth = Math.max(2, t / 3);
            g.beginPath(); g.moveTo(X(+i), X(+j)); g.lineTo(X(+i + (oo === "h")), X(+j + (oo === "v"))); g.stroke(); }
        }
      } else if (L.tool === "paint") {   // (the room Paint would fill)
        const {reg, outside} = regions(), id = reg.get(x + "," + y);
        if (id !== undefined && id !== outside) { g.fillStyle = good; for (const [k, r] of reg) if (r === id) { const [i, j] = k.split(",").map(Number); g.fillRect(X(i), X(j), t, t); } }
      } else if (L.tool === "erase" || L.tool === "select") {   // (the one thing a click would pick)
        const s = pickAt(p);
        if (s && !(L.tool === "select" && selOk() && JSON.stringify(s) === JSON.stringify(L.sel))) {
          g.save(); g.strokeStyle = L.tool === "erase" ? badLine : "rgba(245,179,1,.7)"; g.lineWidth = Math.max(1, t / 6);
          if (s.kind === "thing") for (const [i, j] of thingTiles(L.things[s.i])) g.strokeRect(X(i), X(j), t, t);
          else if (s.kind === "roof") { const r = L.roofs[s.i]; g.strokeRect(X(r[0]), X(r[1]), (r[2] - r[0] + 1) * t, (r[3] - r[1] + 1) * t); }
          else if (s.kind === "floor") { const [i, j] = s.k.split(",").map(Number); g.strokeRect(X(i), X(j), t, t); }
          else { const k = s.kind === "opening" ? wallKey(L.things[s.i]) : s.k, [i, j, oo] = k.split(","); g.lineWidth = Math.max(2, t / 3); g.beginPath(); g.moveTo(X(+i), X(+j)); g.lineTo(X(+i + (oo === "h")), X(+j + (oo === "v"))); g.stroke(); }
          g.restore();
          if (thingName(s)) label(g, t, thingName(s), X(x) + t / 2, X(y) - t * .6);
        }
      }
    }
    if (L.cur && L.kbd) {   // (the keyboard's tile)
      g.save(); g.strokeStyle = "#fff"; g.lineWidth = 2; g.setLineDash([3, 2]); g.strokeRect(X(L.cur[0]) + 1, X(L.cur[1]) + 1, t - 2, t - 2); g.restore();
    }
    const say = $l("#lmPlanNote");
    if (say && (reason || L.reasonShown)) {   // (the reason it won't be allowed, as it's drawn; the hint again after)
      L.reasonShown = !!reason;
      say.classList.toggle("sc-err", !!reason || !!planNote());
      say.textContent = reason || planNote() || planHint();
    }
  }
  function label(g, t, text, x, y) {
    g.save();
    g.font = `${Math.max(11, Math.min(13, t * 1.2))}px system-ui, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle";
    const w = g.measureText(text).width + 8, h = Math.max(15, t);
    y = Math.max(h / 2 + 1, y);
    g.fillStyle = "rgba(20,20,22,.8)"; g.fillRect(x - w / 2, y - h / 2, w, h);
    g.fillStyle = "#fff"; g.fillText(text, x, y);
    g.restore();
  }
  // ---- moving the floor plan picture (8.42): with Move picture, a drag anywhere on the plan or the arrow keys (a quarter
  // tile; Shift, a whole one). While Mark a length waits, a click marks an end and a drag moves the picture.
  const NUDGE = 0.25, MARK_STILL = 5;   // (tiles; how far in pixels a click may slip and still be a click)
  const planHint = () => L.tool === "move" ? toolHint()
    : L.start === "plan" && L.step ? STEPS.find(x => x.key === L.step).hint + (G.picks ? " Drag to move the picture." : "") : toolHint();
  const movePictureButton = () => `<button type="button" class="btn small${L.tool === "move" ? " on" : ""}" data-lm-tool="${L.tool === "move" ? "room" : "move"}" `
    + `aria-pressed="${L.tool === "move"}" title="Drag the picture into place on the plan">Move picture</button>`;
  function movePicture(dx, dy) {   // (the marked ends stay on the same spots of the picture)
    G.x += dx; G.y += dy;
    if (G.picks) G.picks = G.picks.map(([x, y]) => [x + dx, y + dy]);
  }
  function markDown(p, e) {
    L.drag = {tool: "move", from: p, now: p, before: save(), mark: p, px: [e.clientX, e.clientY]};
    try { e.target.setPointerCapture(e.pointerId); } catch (_) { /* (still works inside the plan) */ }
  }
  function stillMark(e) {   // (still a click, not yet a drag)
    const d = L.drag;
    if (!d.mark) return false;
    if (Math.hypot(e.clientX - d.px[0], e.clientY - d.px[1]) < MARK_STILL) return true;
    d.mark = null;
    return false;
  }
  function markAt(p) {   // (the first two clicks are the ends; after that a click moves the nearer one)
    if (!G.picks) return;
    if (G.picks.length < 2) G.picks.push(p);
    else { const d = q => Math.hypot(q[0] - p[0], q[1] - p[1]); G.picks[d(G.picks[0]) <= d(G.picks[1]) ? 0 : 1] = p; }
    draw();
  }
  // ---- a new lot starts clean (8.43): nothing of the lot or the picture before it, its Undo steps included
  function noPicture() {   // (G.n: a new number for each picture, so an answer or an Undo step for another is left alone)
    Object.assign(G, {img: null, blob: null, keptSig: "", name: "", picks: null, found: null, said: "", box: null, err: "", busy: false, n: (G.n || 0) + 1});
  }
  function freshLot(start) {
    Object.assign(L, {start, step: "", err: "", check: null, picture: "", planId: "", w: 0, d: 0, name: "", desc: "", worth: null, note: "", tool: "room", level: 0, sup: null, base: "",
                      up: newStoreys(), roofs: [], things: [], hist: [], fut: [], sel: null, cur: null, kbd: false, hover: null, drag: null, zoom: 1, run: (L.run || 0) + 1});
    noPicture();
    Object.assign(F, {img: null, corners: [], flat: null, boxes: [], say: "", drag: null});
    Object.assign(R, {img: null, mode: "wall", picked: null, matches: null, busy: false, err: ""});
  }
  // ---- zoom and pan
  function zoomTo(z, about) {
    const wrap = $l("#lmPlanWrap"), cv = $l("#lmPlan");
    z = Math.max(1, Math.min(ZOOM_MOST, Math.round(z * 100) / 100));
    if (!wrap || !cv || z === (L.zoom || 1)) return;
    const r = cv.getBoundingClientRect(), wr = wrap.getBoundingClientRect();
    const pt = about || [wr.left + wr.width / 2, wr.top + wr.height / 2], fx = (pt[0] - r.left) / r.width, fy = (pt[1] - r.top) / r.height;
    L.zoom = z; plan();
    const r2 = cv.getBoundingClientRect();
    wrap.scrollLeft += r2.left + fx * r2.width - pt[0]; wrap.scrollTop += r2.top + fy * r2.height - pt[1];
    const bar = $l("#lmOptBar"); if (bar) bar.outerHTML = optionBar();
  }
  function panStart(e) {
    const wrap = $l("#lmPlanWrap");
    if (!wrap) return false;
    L.pan = {x: e.clientX, y: e.clientY, sl: wrap.scrollLeft, st: wrap.scrollTop};
    try { e.target.setPointerCapture(e.pointerId); } catch (_) { /* (still pans in the plan) */ }
    return true;
  }
  function panMove(e) {
    const wrap = $l("#lmPlanWrap");
    if (!L.pan || !wrap) return false;
    wrap.scrollLeft = L.pan.sl - (e.clientX - L.pan.x); wrap.scrollTop = L.pan.st - (e.clientY - L.pan.y);
    return true;
  }
  // ---- keys on the plan: number keys for tools, Page Up and Down for storeys, arrows and Enter to draw, and with
  // something picked up, the arrows move it, R turns it and Delete removes it (as in Scene)
  function planKeys(e) {
    if (e.ctrlKey || e.metaKey || e.altKey || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return false;
    const tools = TOOLS.filter(x => !x.guide || G.img);
    if (/^[1-9]$/.test(e.key) && tools[+e.key - 1]) { L.tool = tools[+e.key - 1].key; L.sel = null; L.note = ""; L.drag = null; draw(); return true; }
    if (e.key === "PageUp" || e.key === "PageDown") { const lev = L.level + (e.key === "PageUp" ? 1 : -1); if (lev >= 0 && lev < STOREYS && storeyShown(lev)) { goStorey(lev); L.sel = null; L.drag = null; draw(); } return true; }
    if (e.target.id !== "lmPlan" || !L.w) return false;
    const arrows = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]};
    if (L.tool === "select" && selOk()) {
      if (arrows[e.key]) { const before = save(), r = moveSel(L.sel, ...arrows[e.key]); if (r) { restore(before); L.note = r; draw(); } else { L.note = ""; changed(before); } return true; }
      if (e.key === "Delete" || e.key === "Backspace") { deleteSel(); return true; }
      if (e.key.toLowerCase() === "r") { turnSel(); return true; }
    }
    if (L.tool === "move" && G.img && arrows[e.key]) {
      const before = save(), n = e.shiftKey ? 1 : NUDGE;
      movePicture(arrows[e.key][0] * n, arrows[e.key][1] * n); changed(before); return true;
    }
    if (arrows[e.key]) {
      const a = area() || [0, 0, L.w, L.d - STREET];
      L.kbd = true; L.cur ||= [Math.floor((a[0] + a[2]) / 2), Math.floor((a[1] + a[3]) / 2)];
      L.cur = [Math.max(0, Math.min(L.w - 1, L.cur[0] + arrows[e.key][0])), Math.max(0, Math.min(L.d - 1, L.cur[1] + arrows[e.key][1]))];
      const p = [L.cur[0] + .5, L.cur[1] + .5];
      if (L.drag) L.drag.now = L.drag.tool === "wall" ? [L.cur[0], L.cur[1]] : p; else L.hover = p;
      plan(); return true;
    }
    if (e.key === "Enter" && L.cur) {   // (starts a room, wall, floor or roof, and ends it; a click for the others)
      const p = [L.cur[0] + .5, L.cur[1] + .5], fake = {button: 0, target: e.target, pointerId: -1};
      if (L.drag) { const d = L.drag; finish(d); return true; }
      if (G.picks && L.tool !== "move") return markAt([...L.cur]), true;   // (8.43: Enter marks a length's ends, as a click does)
      if (["room", "wall", "floor", "roof", "erase"].includes(L.tool) && !(L.tool === "room" && L.roomSize)) {
        L.drag = {tool: L.tool, from: L.tool === "wall" ? [L.cur[0], L.cur[1]] : p, now: L.tool === "wall" ? [L.cur[0], L.cur[1]] : p, kbd: true};
        L.note = "Move with the arrow keys, then press Enter again to finish."; return draw(), true;
      }
      clickAt(p, fake); return true;
    }
    if (e.key === "Escape" && (L.sel || L.drag?.kbd)) { L.sel = null; L.drag = null; L.note = ""; draw(); return true; }
    return false;
  }
  function editWire(box) {
    box.addEventListener("click", e => {
      const id = e.target.closest?.("button")?.id;
      if (id === "lmZoomIn" || id === "lmZoomOut") zoomTo((L.zoom || 1) * (id === "lmZoomIn" ? 1.5 : 1 / 1.5));
      else if (id === "lmFit") { zoomTo(1); const w = $l("#lmPlanWrap"); if (w) w.scrollLeft = w.scrollTop = 0; }
    });
    box.addEventListener("change", e => { if (e.target.id === "lmPaintWhat") { L.paintWhat = e.target.value; plan(); } });
    box.addEventListener("wheel", e => {   // (8.37, item 41: zoom round the pointer)
      if (e.target.id !== "lmPlan" || !L.w || e.ctrlKey) return;
      e.preventDefault();
      zoomTo((L.zoom || 1) * (e.deltaY < 0 ? 1.15 : 1 / 1.15), [e.clientX, e.clientY]);
    }, {passive: false});
    box.addEventListener("keyup", e => { if (e.key === " ") L.space = false; });
    box.addEventListener("focusout", () => { L.space = false; });   // (8.43: let go somewhere else, or in another window)
    box.addEventListener("pointerleave", e => { if (e.target.id === "lmPlan" && L.hover && !L.drag) { L.hover = null; plan(); } }, true);
  }
