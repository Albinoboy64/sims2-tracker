  // ---------------------------------------------------------------- stairs (8.44; spiral and sweeping 8.46; built step by step 8.47)
  // A part of lotmaker.js. Stairs are the game's own, copied whole (studio/lotstairs.py), in L.things like any thing, on the storey
  // they climb from; thingTiles gives that storey's tiles. STAIR_TILES has the rest, as KINDS there has it: facing the game's
  // direction 2 from the lead's tile, "hole" the tiles upstairs left open over the steps, "floor" those that need a floor, "foot"
  // where Sims step on and "top" where they arrive.
  const STAIR_TILES = {
    straight: {hole: [[0, 1], [0, 2], [0, 3]], floor: [[0, 4]], foot: [[0, -1]], top: [[0, 4]]},
    built: {hole: [[0, 0], [0, 1], [0, 2], [0, 3]], floor: [[0, 4]], foot: [[0, -1]], top: [[0, 4]]},
    spiral: {hole: [[1, 0], [1, 1], [0, 1]], floor: [[0, 0]], foot: [[0, 0]], top: [[0, 0]]},
    sweeping: {hole: [[0, 1], [1, 1], [0, 2], [1, 2], [0, 3], [1, 3]], floor: [[-1, 4], [0, 4], [1, 4], [2, 4]], foot: [[0, -1], [1, -1]],
               top: [[-1, 4], [0, 4], [1, 4], [2, 4]]}
  };
  const CLIMBS = {4: "Climbs to the back", 0: "Climbs to the street", 2: "Climbs left", 6: "Climbs right"};
  const SPIRAL_STEPS = {2: "Sims use its front right corner", 4: "Sims use its front left corner", 6: "Sims use its back left corner", 0: "Sims use its back right corner"};
  const isStairs = t => ((L.offer || []).find(r => r.key === t.key)?.kind || t.kind) === "stairs";
  const stairShape = t => { const s = (L.offer || []).find(r => r.key === t.key)?.stairs; return Object.hasOwn(STAIR_TILES, s) ? s : "straight"; };
  const stairsFace = (o, dir) => (o.stairs === "spiral" ? SPIRAL_STEPS : CLIMBS)[dir] || "";
  function stairsUp(t) {   // ({hole, floor, foot, top: [plan tiles], over: every tile taken upstairs, way: a step up, for straight and sweeping ones})
    const n = (((t.dir - 2) / 2) % 4 + 4) % 4, row = STAIR_TILES[stairShape(t)];
    const at = ([a, b]) => { for (let i = 0; i < n; i++) [a, b] = [b, -a]; return [t.x - b, t.y - a]; };   // (the lot's axes, turned, then the plan's)
    const u = {hole: row.hole.map(at), floor: row.floor.map(at), foot: row.foot.map(at), top: row.top.map(at), way: FRONT[t.dir]};
    u.over = [...u.hole, ...u.floor];
    return u;
  }
  const wallLines = (g, t, segs) => { g.beginPath(); for (const k of segs.keys()) { const [x, y, o] = k.split(","); g.moveTo(t + x * t, t + y * t); g.lineTo(t + (+x + (o === "h")) * t, t + (+y + (o === "v")) * t); } g.stroke(); };
  function belowDraw(g, t) {   // (the storey below, faded)
    const u = L.up[L.level - 1];
    g.fillStyle = "rgba(226,220,205,.35)";
    for (const k of u.tiles.keys()) { const [x, y] = k.split(",").map(Number); g.fillRect(t + x * t, t + y * t, t, t); }
    g.strokeStyle = "rgba(59,58,55,.35)"; g.lineWidth = Math.max(1, t / 5); wallLines(g, t, u.segs);
  }
  function aboveDraw(g, t) {   // (715) the walls of the storey above, dashed, while things are placed: stairs come up among them
    const u = L.up[L.level + 1];
    if (!u?.segs.size) return;
    g.save(); g.lineCap = "butt"; g.setLineDash([Math.max(3, t * .4), Math.max(2, t * .3)]); g.strokeStyle = "rgba(70,110,170,.75)"; g.lineWidth = Math.max(1.5, t / 6); wallLines(g, t, u.segs); g.restore();
  }
  const oneOf = (ps, [x, y]) => ps.some(p => p[0] === x && p[1] === y);
  const stairsOver = (x, y, lev) => L.things.some(t => isStairs(t) && t.level === lev - 1 && oneOf(stairsUp(t).over, [x, y]));
  const stairHoles = () => new Set(L.things.filter(isStairs).flatMap(t => stairsUp(t).hole.map(p => `${p.join(",")}@${t.level + 1}`)));   // ("x,y@storey")
  const between = ([x, y], [i, j]) => i !== x ? `${Math.max(i, x)},${y},v` : `${x},${Math.max(j, y)},h`;   // (the wall between two tiles side by side)
  // What's wrong with stairs where they stand (or would), in words, or "". there: they're on the plan already.
  function stairsProblem(t, there = false) {
    if (!isStairs(t)) return "";
    const {floor, foot, top, over} = stairsUp(t), up = L.up[t.level + 1] || newStorey(), here = L.up[t.level], low = thingTiles(t), has = p => up.tiles.has(p.join(","));
    if (!floor.every(has)) return there ? "The stairs have no floor upstairs to arrive on." : "Stairs need a floor upstairs where they arrive. Lay it first, or turn them.";
    const round = ([x, y]) => [[x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]];
    if (over.some(p => round(p).some(q => oneOf(over, q) && up.segs.has(between(p, q))))) return "A wall upstairs crosses the stairs.";
    if (L.things.some(o => o !== t && o.level === t.level + 1 && thingTiles(o).some(p => oneOf(over, p)))
        || !there && L.things.some(o => o !== t && isStairs(o) && o.level === t.level && stairsUp(o).over.some(p => oneOf(over, p))))
      return "Something upstairs is over the stairs.";
    if (!top.some(a => round(a).some(p => !oneOf(over, p) && has(p) && !up.segs.has(between(a, p))))) return "Sims can't step off the stairs upstairs: leave a floor beside the top.";
    if (!foot.some(a => round(a).some(p => !oneOf(low, p) && !here.segs.has(between(a, p)) && (!t.level || here.tiles.has(p.join(",")))))) return "Sims can't reach the bottom of the stairs: leave a side open.";
    return "";
  }
  // (plan 271) while they're being placed: the floor above they open, and where Sims come out on it
  function stairsLanding(g, t, th) {
    const {hole, top} = stairsUp(th), X = v => t + v * t;
    g.save(); g.lineWidth = Math.max(1.5, t / 8);
    g.setLineDash([4, 3]); g.strokeStyle = "rgba(20,20,22,.85)"; g.fillStyle = "rgba(20,20,22,.22)";
    for (const [i, j] of hole) { g.fillRect(X(i), X(j), t, t); g.strokeRect(X(i) + 1, X(j) + 1, t - 2, t - 2); }
    g.setLineDash([]); g.strokeStyle = "#2f7fd0"; g.fillStyle = "rgba(47,127,208,.3)";
    for (const [i, j] of top) { g.fillRect(X(i), X(j), t, t); g.strokeRect(X(i) + 1, X(j) + 1, t - 2, t - 2); }
    g.restore();
    const xs = top.map(p => p[0]), y = Math.min(...top.map(p => p[1])), h = Math.max(...top.map(p => p[1])) - y + 1, mid = X((Math.min(...xs) + Math.max(...xs) + 1) / 2);
    label(g, t, "Comes out here", mid, th.dir === 0 ? X(y + h) + t * .7 : X(y) - t * .6);
  }
  // Whether stairs lead into this room: only upstairs, as a ground-floor room still needs a door for anyone to get in.
  const stairsInto = (reg, id, lev) => lev > 0 && L.things.some(t => isStairs(t) && t.level === lev - 1 && stairsUp(t).top.some(p => reg.get(p.join(",")) === id));
  function stairsDraw(g, t, th) {
    if (th.level !== L.level && th.level !== L.level - 1) return;
    const above = th.level === L.level - 1, shape = stairShape(th);
    const X = v => t + v * t, {hole, foot, top, way: [dx, dy]} = stairsUp(th), box = ps => {
      const xs = ps.map(p => p[0]), ys = ps.map(p => p[1]), x = Math.min(...xs), y = Math.min(...ys);
      return [X(x), X(y), (Math.max(...xs) - x + 1) * t, (Math.max(...ys) - y + 1) * t];
    };
    const tiles = above ? hole : thingTiles(th), [x, y, w, h] = box(tiles);
    g.fillStyle = above ? "rgba(0,0,0,.45)" : "#a98a5c";
    for (const p of tiles) g.fillRect(X(p[0]), X(p[1]), t, t);
    g.strokeStyle = above ? "rgba(255,255,255,.55)" : "#5d4726"; g.lineWidth = Math.max(1, t / 12); g.beginPath();
    const mid = ps => [X(ps.reduce((n, p) => n + p[0], 0) / ps.length + .5), X(ps.reduce((n, p) => n + p[1], 0) / ps.length + .5)];
    if (shape === "spiral") {   // (its steps as spokes round the post, the corner Sims use left clear)
      const [px, py] = mid([...hole, ...top]), [sx, sy] = mid(top), a0 = Math.atan2(sy - py, sx - px);
      for (let k = 0; k <= 12; k++) { const a = a0 + Math.PI * (.25 + k / 8); g.moveTo(px, py); g.lineTo(px + Math.cos(a) * t * .95, py + Math.sin(a) * t * .95); }
    } else for (const p of tiles) for (let k = 0; k <= t + .5; k += t / 3) { if (dx) { g.moveTo(X(p[0]) + k, X(p[1])); g.lineTo(X(p[0]) + k, X(p[1]) + t); } else { g.moveTo(X(p[0]), X(p[1]) + k); g.lineTo(X(p[0]) + t, X(p[1]) + k); } }
    g.stroke();
    if (above && shape !== "spiral") g.strokeRect(x, y, w, h);
    const [cx, cy] = mid(above ? top : shape === "spiral" ? foot : tiles);
    const [ax, ay] = shape === "spiral" ? (above ? [-dx, -dy] : [-dy, dx]) : [dx, dy];   // (an arrow: up the stairs, or on and off a spiral)
    g.fillStyle = "#f2efe6"; g.beginPath(); g.moveTo(cx + ax * t * .4, cy + ay * t * .4);
    g.lineTo(cx - ax * t * .3 + ay * t * .3, cy - ay * t * .3 + ax * t * .3); g.lineTo(cx - ax * t * .3 - ay * t * .3, cy - ay * t * .3 - ax * t * .3); g.closePath(); g.fill();
  }
