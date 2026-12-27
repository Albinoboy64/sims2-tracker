  // ---------------------------------------------------------------- the lot's kind and size (split from lotmaker.js in 8.61)
  // A part of lotmaker.js. A plan that fits the new size comes with it (plan 273); one that doesn't is cleared, after asking.
  // (plan 265) Home or Community lot: the plan stays where the new kind has this size; otherwise a size it has, asked
  // about first when something is drawn. The kind changes with the size, so No and Undo leave both as they were.
  function chooseKind(kind) {
    if (kind === L.kind) return;
    const same = L.w && L.sizes.some(s => s.kind === kind && s.depth === L.w && s.width === L.d), its = L.sizes.filter(s => s.kind === kind);
    const other = its.find(s => anyBuilt() && shiftFor(s.depth, s.width)) || its[0];   // (one the plan fits on, if there is one)
    if (!same && other) return choose(other.width, other.depth, false, kind);
    const before = save();
    L.kind = kind; L.ground = new Set(); L.under = new Set(); L.underWalls = []; L.fut = []; L.check = null;
    if (!same) { L.w = L.d = 0; return draw(); }
    L.hist.push(before);
    draw(); preview(); later3d();
    if (L.planId || anyBuilt()) keepSoon();
  }
  function choose(tw, td, carried = false, kind = L.kind) {   // (a template's size: the plan is it turned, see toLot)
    const w = td, d = tw;
    if (!carried && anyBuilt() && (w !== L.w || d !== L.d)) {
      const by = shiftFor(w, d);
      if (by) {   // (plan 273: it fits, so it's kept; Undo puts the old size back)
        if (kind !== L.kind) toast(`${kind === "home" ? "Homes" : "Community lots"} don't come in that size, so the lot is now ${blocks(w)} × ${blocks(d)} blocks. What you've drawn is kept.`);
        return resize(w, d, kind, by);
      }
      const big = "What's drawn on this lot doesn't fit the new size, so changing it clears the walls and rooms.";   // (8.37, item 26: the tracker's own box; nothing changes until yes)
      window.ask(kind === L.kind ? {title: "Change the size?", html: `<p>${big}</p>`, ok: "Change the size", danger: true}
        : {title: kind === "home" ? "Change to a home?" : "Change to a community lot?", html: `<p>${kind === "home" ? "Homes" : "Community lots"} don't come in a size it fits, so this clears the walls and rooms drawn on it.</p>`, ok: "Change it", danger: true})
        .then(yes => { if (!L.open) return; if (!yes) return draw(); resize(w, d, kind); if (L.planId) keepSoon(); });
      return draw();
    }
    resize(w, d, kind);
    if (L.planId && !carried) keepSoon();   // (8.37: a kept lot is kept again at its new size, cleared)
  }
  function resize(w, d, kind = L.kind, by = null) {   // (by: how far to move the plan, to keep it)
    const before = L.w ? save() : null;   // (8.37, item 43: a new size can be undone)
    L.kind = kind; L.w = w; L.d = d; L.ground = new Set(); L.under = new Set(); L.underWalls = [];
    if (by) shiftPlan(...by); else { L.up = newStoreys(); L.level = 0; L.roofs = []; L.things = []; }   // (1315: Foundation stays as chosen)
    L.sup = null; L.note = L.steepWords = ""; L.check = null; L.sel = null; L.zoom = 1;
    if (before && before !== save()) { L.hist.push(before); L.fut = []; } else if (!before) { L.hist = []; L.fut = []; }
    draw(); preview(); later3d();
    L.moved = !!by;
    if (by) { if (L.things.length) thingsFit(); keepSoon(); }
  }
  // (717) the ground of a new size is known once it answers: what was kept may now be on a slope, which only Check said
  // (1034) the words are kept apart from the note, so another tool or storey doesn't take them away while the red is still there
  // (1007) r: preview's answer. Which tiles under the building are out of step comes with a refusal (r.steep), and which corners, for walls
  // (r.steep_corners): shown in red, as what's upstairs over nothing is; the red refusal isn't said beside these words, however often the
  // plan changes, and they go once it's put right
  const redWalls = (g, t, walls) => {   // (upstairs over nothing, or on ground too steep)
    g.strokeStyle = "rgba(190,60,50,.95)"; g.beginPath();
    for (const k of walls) { const [x, y, o] = k.split(","); g.moveTo(t + x * t, t + y * t); g.lineTo(t + (+x + (o === "h")) * t, t + (+y + (o === "v")) * t); }
    g.stroke();
  };
  const planNote = () => [L.note, L.steepWords].filter(Boolean).join(" ");
  function steepNow(r) {
    const off = new Set((r.steep_corners || []).map(String));
    L.under = new Set((r.steep || []).map(([x, y]) => tileFromLot(x, y).join(",")));
    L.underWalls = [...L.up[0].segs.keys()].filter(k => { const [x, y, o] = k.split(","); return off.has(String(toLot(+x, +y))) || off.has(String(toLot(+x + (o === "h"), +y + (o === "v")))); });
    const slope = /too steep/.test(L.err), n = [...L.up[0].tiles.keys()].filter(k => L.ground.has(k) || L.under.has(k)).length;
    L.steep = slope || n > 0;
    if (L.steep && (L.moved || L.steepWords)) {   // (said for a new size, and kept up to date till it's put right)
      const what = n ? `${plural(n, "tile", "tiles")} of the ground floor ${n === 1 ? "is" : "are"}` : L.underWalls.length ? "Some of the ground floor's walls are" : "Some of the ground floor is";
      L.steepWords = `${what} now on ground too steep to build on${n || L.under.size || L.underWalls.length ? ", shown in red on the ground floor's plan" : ""}. Build that part somewhere else, or Undo to go back to the size before.`;
      if (slope) L.err = "";
    } else {
      L.steepWords = "";
      if (slope && (n || L.under.size || L.underWalls.length)) L.err += " It's shown in red on the ground floor's plan.";   // (1058: the refusal says where to look, from upstairs too)
    }
    L.moved = false;
  }
  // (plan 273) How far the plan moves to sit on a lot of w x d tiles, [across, down], or null if it doesn't fit there. It keeps its
  // distance from the street and its place across the lot where it can.
  function shiftFor(w, d) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    const take = (x, y, X, Y) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, X); y1 = Math.max(y1, Y); };
    for (const u of L.up) {
      for (const k of u.tiles.keys()) { const [x, y] = k.split(",").map(Number); take(x, y, x + 1, y + 1); }
      for (const k of u.segs.keys()) { const [x, y, o] = k.split(","); take(+x, +y, +x + (o === "h"), +y + (o === "v")); }
    }
    for (const r of L.roofs) take(r[0], r[1], r[2] + 1, r[3] + 1);
    for (const t of L.things) for (const [x, y] of thingTiles(t)) take(x, y, x + 1, y + 1);
    const ax = CLEAR_EDGE, ay = CLEAR_EDGE, bx = w - CLEAR_EDGE, by = d - CLEAR_STREET;
    if (x1 - x0 > bx - ax || y1 - y0 > by - ay) return null;
    const near = (want, lo, hi) => Math.max(lo, Math.min(hi, want));
    return [near(Math.round((w - L.w) / 2), ax - x0, bx - x1), near(d - L.d, ay - y0, by - y1)];
  }
  function shiftPlan(dx, dy) {
    const key = k => { const [x, y, ...o] = k.split(","); return [+x + dx, +y + dy, ...o].join(","); };
    L.up = L.up.map(u => ({segs: new Map([...u.segs].map(([k, v]) => [key(k), v])), tiles: new Map([...u.tiles].map(([k, v]) => [key(k), v]))}));
    L.roofs = L.roofs.map(([x0, y0, x1, y1, ...rest]) => [x0 + dx, y0 + dy, x1 + dx, y1 + dy, ...rest]);
    L.things = L.things.map(t => ({...t, x: t.x + dx, y: t.y + dy}));
    if (G.img) movePicture(dx, dy);
  }
  async function thingsFit() {   // (each size and kind of lot takes things from its own lots of the game's: any this one hasn't got are left off, and said)
    const run = L.run, want = `${L.kind}/${L.d}/${L.w}`;
    await loadThings();
    if (!L.open || L.run !== run || L.offerFor !== want || !L.offer) return;
    const have = new Set(L.offer.map(o => o.key)), n = L.things.length;
    L.things = L.things.filter(t => have.has(t.key));
    if (L.things.length === n) return;
    L.note = `${plural(n - L.things.length, "door, window or thing", "doors, windows and things")} can't go on a lot of this size, so ${n - L.things.length === 1 ? "it was" : "they were"} left off. Undo goes back to the size before.`;
    L.moved = true;   // (975: this took the place of the steep ground's words, which are said again after it)
    draw(); preview(); keepSoon();
  }
