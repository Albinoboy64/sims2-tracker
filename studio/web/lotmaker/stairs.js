  // ---------------------------------------------------------------- stairs (8.44)
  // A part of lotmaker.js. Straight stairs are one of the game's own things, nine parts in a line (studio/lotthings.py,
  // STAIR_LINE): five tiles on the ground floor, and four on the storey above, where the first three are left open over
  // the steps and the last is where Sims arrive. In L.things like any thing, on the ground floor; thingTiles gives the
  // ground floor's five.
  const CLIMBS = {4: "Climbs to the back", 0: "Climbs to the street", 2: "Climbs left", 6: "Climbs right"};
  const isStairs = t => ((L.offer || []).find(r => r.key === t.key)?.kind || t.kind) === "stairs";
  function stairsUp(t) {   // ({hole: the plan tiles upstairs left open over the steps, top: the tile they arrive on, way: a step up})
    const [dx, dy] = FRONT[t.dir], at = k => [t.x + k * dx, t.y + k * dy];
    return {hole: [at(1), at(2), at(3)], top: at(4), way: [dx, dy]};
  }
  const stairsOver = (x, y, lev) => L.things.some(t => { if (!isStairs(t) || t.level !== lev - 1) return false; const u = stairsUp(t); return [...u.hole, u.top].some(([i, j]) => i === x && j === y); });
  const stairHoles = () => new Set(L.things.filter(isStairs).flatMap(t => stairsUp(t).hole.map(p => `${p.join(",")}@${t.level + 1}`)));   // ("x,y@storey")
  const between = ([x, y], [i, j]) => i !== x ? `${Math.max(i, x)},${y},v` : `${x},${Math.max(j, y)},h`;   // (the wall between two tiles side by side)
  // What's wrong with stairs where they stand (or would), in words, or "". there: they're on the plan already.
  function stairsProblem(t, there = false) {
    if (!isStairs(t)) return "";
    const {hole, top, way} = stairsUp(t), up = L.up[t.level + 1] || newStorey(), low = [t.x - way[0], t.y - way[1]], has = p => up.tiles.has(p.join(","));
    if (!has(top)) return there ? "The stairs have no floor upstairs to arrive on." : "Stairs need a floor upstairs where they arrive. Lay it first, or turn them.";
    const line = [...hole, top], onTop = L.things.some(o => o !== t && o.level === t.level + 1 && thingTiles(o).some(([i, j]) => line.some(p => p[0] === i && p[1] === j)));
    if (line.some((p, i) => i && up.segs.has(between(line[i - 1], p)))) return "A wall upstairs crosses the stairs.";
    if (onTop || !there && L.things.some(o => o !== t && isStairs(o) && o.level === t.level && line.some(p => { const u = stairsUp(o); return [...u.hole, u.top].some(q => q[0] === p[0] && q[1] === p[1]); })))
      return "Something upstairs is over the stairs.";
    const round = ([x, y]) => [[x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]], same = (a, b) => a[0] === b[0] && a[1] === b[1];
    if (!round(top).some(p => !same(p, hole[2]) && has(p) && !up.segs.has(between(top, p)))) return "Sims can't step off the stairs upstairs: leave a floor beside the top.";
    if (!round(low).some(p => !same(p, [t.x, t.y]) && !L.up[t.level].segs.has(between(low, p)) && (!t.level || L.up[t.level].tiles.has(p.join(","))))) return "Sims can't reach the bottom of the stairs: leave a side open.";
    return "";
  }
  // Whether stairs lead into this room: only upstairs, as a ground-floor room still needs a door for anyone to get in.
  const stairsInto = (reg, id, lev) => lev > 0 && L.things.some(t => isStairs(t) && t.level === lev - 1 && reg.get(stairsUp(t).top.join(",")) === id);
  function stairsDraw(g, t, th) {
    if (th.level !== L.level && th.level !== L.level - 1) return;
    const above = th.level === L.level - 1;
    const X = v => t + v * t, {hole, top, way: [dx, dy]} = stairsUp(th), box = ps => {
      const xs = ps.map(p => p[0]), ys = ps.map(p => p[1]), x = Math.min(...xs), y = Math.min(...ys);
      return [X(x), X(y), (Math.max(...xs) - x + 1) * t, (Math.max(...ys) - y + 1) * t];
    };
    const [x, y, w, h] = box(above ? hole : thingTiles(th));
    g.fillStyle = above ? "rgba(0,0,0,.45)" : "#a98a5c"; g.fillRect(x, y, w, h);
    g.strokeStyle = above ? "rgba(255,255,255,.55)" : "#5d4726"; g.lineWidth = Math.max(1, t / 12); g.beginPath();
    for (let k = 0; k <= (dx ? w : h) + .5; k += t / 3) { if (dx) { g.moveTo(x + k, y); g.lineTo(x + k, y + h); } else { g.moveTo(x, y + k); g.lineTo(x + w, y + k); } }
    g.stroke();
    const [cx, cy] = above ? [X(top[0] + .5), X(top[1] + .5)] : [X(th.x + dx * 1.5 + .5), X(th.y + dy * 1.5 + .5)];   // (an arrow, up the stairs)
    g.fillStyle = "#f2efe6"; g.beginPath(); g.moveTo(cx + dx * t * .4, cy + dy * t * .4);
    g.lineTo(cx - dx * t * .3 + dy * t * .3, cy - dy * t * .3 + dx * t * .3); g.lineTo(cx - dx * t * .3 - dy * t * .3, cy - dy * t * .3 - dx * t * .3); g.closePath(); g.fill();
  }
