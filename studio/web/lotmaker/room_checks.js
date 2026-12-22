  // ---------------------------------------------------------------- room checks (r29: what the game's own houses leave free)
  const FITTING = /toilet|shower|bath|tub|sink|basin|fridge|refrigerator|stove|cooker|oven|range|dishwasher|counter/i;
  const ROOM_NEEDS = [[/bath|shower|wc|toilet|en.?suite|cloak/i, "bathroom", 2, 2], [/master|principal|double/i, "double bedroom", 3, 4],
                      [/bed/i, "bedroom", 3, 3], [/kitchen/i, "kitchen", 3, 3], [/living|lounge|sitting|reception|family/i, "living room", 4, 4]];
  function roomChecks() {
    const out = [];
    for (let lev = 0; lev < STOREYS; lev++) {
      const segs = L.up[lev].segs, on = L.things.filter(t => t.level === lev);
      const shut = (a, b) => b[0] === a[0] + 1 ? segs.has(`${b[0]},${a[1]},v`) : b[0] === a[0] - 1 ? segs.has(`${a[0]},${a[1]},v`) : b[1] === a[1] + 1 ? segs.has(`${a[0]},${b[1]},h`) : segs.has(`${a[0]},${a[1]},h`);
      const free = (a, b) => b[0] >= 0 && b[1] >= 0 && b[0] < L.w && b[1] < L.d - STREET && !shut(a, b) && !takenAt(b[0], b[1], lev);
      const around = p => [[p[0] + 1, p[1]], [p[0] - 1, p[1]], [p[0], p[1] + 1], [p[0], p[1] - 1]];
      for (const t of on) {
        const what = plainName((L.offer || []).find(r => r.key === t.key));
        if (kindOf(t) === "door") {
          const pair = thingTiles(t);
          if (pair.some(p => !around(p).some(q => !pair.some(o => o[0] === q[0] && o[1] === q[1]) && free(p, q))))
            out.push(`A door${lev ? " upstairs" : ""} has no free tile to step onto on one side.`);
        } else if (kindOf(t) === "thing" && FITTING.test(what) && !around([t.x, t.y]).some(q => free([t.x, t.y], q)))
          out.push(`The ${what.toLowerCase()}${lev ? " upstairs" : ""} has no free side for a Sim to use it from.`);
      }
    }
    out.push(...foundationChecks());
    for (const t of L.things.filter(isStairs)) { const why = stairsProblem(t, true); if (why) out.push(why); }
    if (L.up[0].segs.size) {   // (rooms named on the plan, or holding a bathroom or kitchen fitting, at the smallest the game's own houses have)
      const {reg, outside} = regions(L.up[0].segs), tiles = new Map();
      for (const [k, id] of reg) if (id !== outside) { if (!tiles.has(id)) tiles.set(id, []); tiles.get(id).push(k.split(",").map(Number)); }
      const named = new Map();
      for (const f of G.found || []) {
        const x = Math.floor(G.x + (f.box[0] + f.box[2]) / 2 * G.s), y = Math.floor(G.y + (f.box[1] + f.box[3]) / 2 * G.s), id = reg.get(x + "," + y);
        const need = ROOM_NEEDS.find(n => n[0].test(f.name || ""));
        if (id !== undefined && id !== outside && need && !named.has(id)) named.set(id, [f.name, ...need.slice(1)]);
      }
      for (const t of L.things) if (t.level === 0 && kindOf(t) === "thing") {
        const id = reg.get(t.x + "," + t.y), name = plainName((L.offer || []).find(r => r.key === t.key));
        if (id === undefined || id === outside || named.has(id)) continue;
        if (/toilet|shower|bath|tub/i.test(name)) named.set(id, ["A bathroom", "bathroom", 2, 2]);
        else if (/fridge|refrigerator|stove|cooker|oven/i.test(name)) named.set(id, ["A kitchen", "kitchen", 3, 3]);
      }
      for (const [id, [name, kind, narrow, long]] of named) {
        const ts = tiles.get(id) || [], w = Math.max(...ts.map(p => p[0])) - Math.min(...ts.map(p => p[0])) + 1, d = Math.max(...ts.map(p => p[1])) - Math.min(...ts.map(p => p[1])) + 1;
        if (Math.min(w, d) < narrow || Math.max(w, d) < long)
          out.push(`${name} is ${w} × ${d} tiles: the game's own ${kind}s are at least ${narrow === long ? `${narrow} across` : `${narrow} × ${long}`}, so Sims can use everything in it.`);
      }
    }
    return out;
  }
  function checksText() {
    if (!anyBuilt()) return "Nothing built yet";
    const got = roomChecks();
    return got.length ? `<ul class="lm-found">${got.slice(0, 6).map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "No problems found";
  }

