  // ---------------------------------------------------------------- a house on a foundation (8.45)
  // A part of lotmaker.js. L.base: "" on the ground, "brick" or a wall covering for its sides (studio/lotfoundation.py). The
  // rooms rise 75 cm, and any floor that touches them, so a porch does too; other floors stay on the ground. Porch steps
  // (studio/lotsteps.py) live in L.things as {key: "steps", x, y (the tile of the flight with the left rail), dir (the way down)}, two tiles wide.
  const GOES_DOWN = {0: "Down to the street", 4: "Down to the back", 2: "Down to the left", 6: "Down to the right"};
  const isSteps = t => t.key === "steps";
  function raised() {   // (the plan tiles a foundation goes under: lotfoundation.raised_tiles)
    const g = L.up[0], out = new Set();
    if (!L.base || !g.segs.size) return out;
    const {reg, outside} = regions(g.segs);
    for (const [k, r] of reg) if (r !== outside) out.add(k);
    const todo = [...out];
    while (todo.length) {
      const [x, y] = todo.pop().split(",").map(Number);
      for (const k of [`${x + 1},${y}`, `${x - 1},${y}`, `${x},${y + 1}`, `${x},${y - 1}`]) if (g.tiles.has(k) && !out.has(k)) { out.add(k); todo.push(k); }
    }
    return out;
  }
  // The two flights of a set of steps, each {top, step, foot} on the plan
  function flights(t) {
    const [dx, dy] = FRONT[t.dir], at = (x, y) => ({top: [x - dx, y - dy], step: [x, y], foot: [x + dx, y + dy]});
    return [at(t.x, t.y), at(t.x + dy, t.y - dx)];   // (lotsteps.beside, the plan being the lot mirrored)
  }
  const stepsFoot = (x, y) => L.things.some(t => isSteps(t) && flights(t).some(f => f.foot[0] === x && f.foot[1] === y));
  const stepsAtWalls = (a, b) => L.up[0].segs.has(between(a, b));
  // What's wrong with steps where they stand (or would), in words, or "". there: they're on the plan already.
  function stepsProblem(t, there = false) {
    if (!isSteps(t)) return "";
    const up = raised(), key = p => p.join(","), a = area();
    if (!L.base) return "Porch steps are for a house on a foundation. Choose one under Build with first.";
    for (const f of flights(t)) {
      if (!up.has(key(f.top))) return there ? "The porch steps have no raised floor behind them." : "Porch steps go against the edge of the raised house or its porch. Turn them, or click beside the edge.";
      if (up.has(key(f.step)) || up.has(key(f.foot))) return "There's no room for the porch steps to come down.";
      if (!a || f.step[0] < a[0] || f.step[0] >= a[2] || f.step[1] < a[1] || f.step[1] >= a[3] || f.foot[0] < a[0] || f.foot[0] >= a[2] || f.foot[1] < a[1] || f.foot[1] > a[3])
        return "The porch steps come down too near the lot's edge or the street.";
      if (L.up[0].tiles.has(key(f.step))) return "There's a floor where the porch steps stand. Leave one tile clear for them.";
      if (stepsAtWalls(f.top, f.step)) return "Porch steps can't come straight out of a wall. Lay a porch floor outside the door and put them against that.";
      if (stepsAtWalls(f.step, f.foot)) return "A wall stands in front of the porch steps.";
      if (L.things.some(o => o !== t && o.level === 0 && (isSteps(o) ? flights(o).flatMap(q => [q.step, q.foot]) : thingTiles(o)).some(p => [f.step, f.foot].some(q => q[0] === p[0] && q[1] === p[1]))))
        return "Something's in the way of the porch steps.";
    }
    return "";
  }
  // Turns new steps to face away from the edge beside them, when the way chosen has none behind it.
  function stepsTurned(t) {
    if (!stepsProblem(t)) return;
    const dir = [0, 4, 2, 6].find(d => !stepsProblem({...t, dir: d}));
    if (dir !== undefined) t.dir = dir;
  }
  // Rooms with a tile that has no floor: every raised tile needs one.
  const bareRaised = () => [...raised()].filter(k => !L.up[0].tiles.has(k)).length;
  // What a house on a foundation still needs before Sims can get in, in words, or "".
  function porchText() {
    if (!L.base || !raised().size) return "";
    const good = L.things.filter(t => isSteps(t) && !stepsProblem(t, true));
    if (good.length) return "";
    return "The house has no porch steps yet. Lay a floor outside its door for a porch, then add Porch steps with Things";
  }
  function foundationChecks() {
    if (!L.base) return [];
    const up = raised(), out = [], bare = bareRaised();
    if (!up.size) return ["A foundation goes under rooms: draw one, or choose None for Foundation."];
    if (bare) out.push(`${plural(bare, "tile in a room has", "tiles in rooms have")} no floor. Every room on a foundation needs one: lay it with Floor or Paint.`);
    for (const t of L.things) {
      if (isSteps(t)) { const why = stepsProblem(t, true); if (why) out.push(why); }
      else if (t.level === 0 && kindOf(t) === "door") {
        const ps = thingTiles(t).map(p => up.has(p.join(",")));
        if (ps.some(x => x) && !ps.every(x => x)) out.push("A door opens off the edge of the foundation. Lay a porch floor outside it.");
      }
    }
    return out;
  }
  function foundationField() {
    const now = L.base && L.base !== "brick" ? "wall" : L.base, name = L.walls.find(r => r.guid === (now === "wall" ? L.base : L.wall))?.name || "the walls above";
    return `<label class="lm-field">Foundation <select id="lmBase"><option value="">None</option><option value="brick"${now === "brick" ? " selected" : ""}>Brick sides</option>`
      + `<option value="wall"${now === "wall" ? " selected" : ""}>Sides in ${esc(name)}</option></select></label>`
      + (L.base ? say("The rooms rise 75 cm, with any floor that touches them, so a porch does too.") : "");
  }
  function foundationDraw(g, t) {   // (its edge, in brick, under the walls)
    const up = raised();
    if (!up.size || L.level) return;
    g.fillStyle = "rgba(150,84,58,.16)";
    for (const k of up) { const [x, y] = k.split(",").map(Number); g.fillRect(t + x * t, t + y * t, t, t); }
    g.strokeStyle = "#96543a"; g.lineWidth = Math.max(3, t / 2); g.beginPath();
    for (const k of up) {
      const [x, y] = k.split(",").map(Number), X = t + x * t, Y = t + y * t;
      if (!up.has(`${x},${y - 1}`)) { g.moveTo(X, Y); g.lineTo(X + t, Y); }
      if (!up.has(`${x},${y + 1}`)) { g.moveTo(X, Y + t); g.lineTo(X + t, Y + t); }
      if (!up.has(`${x - 1},${y}`)) { g.moveTo(X, Y); g.lineTo(X, Y + t); }
      if (!up.has(`${x + 1},${y}`)) { g.moveTo(X + t, Y); g.lineTo(X + t, Y + t); }
    }
    g.stroke();
  }
  function stepsDraw(g, t, th) {
    if (L.level) return;
    const [dx, dy] = FRONT[th.dir];
    for (const {step: [x, y]} of flights(th)) {
      const X = t + x * t, Y = t + y * t;
      g.fillStyle = "#a98a5c"; g.fillRect(X, Y, t, t);
      g.strokeStyle = "#5d4726"; g.lineWidth = Math.max(1, t / 12); g.beginPath();
      for (let k = 0; k <= 4; k++) { if (dx) { g.moveTo(X + k * t / 4, Y); g.lineTo(X + k * t / 4, Y + t); } else { g.moveTo(X, Y + k * t / 4); g.lineTo(X + t, Y + k * t / 4); } }
      g.stroke();
      const cx = X + t / 2, cy = Y + t / 2;   // (an arrow, the way down)
      g.fillStyle = "#f2efe6"; g.beginPath(); g.moveTo(cx + dx * t * .35, cy + dy * t * .35);
      g.lineTo(cx - dx * t * .25 + dy * t * .25, cy - dy * t * .25 + dx * t * .25); g.lineTo(cx - dx * t * .25 - dy * t * .25, cy - dy * t * .25 - dx * t * .25); g.closePath(); g.fill();
    }
  }
