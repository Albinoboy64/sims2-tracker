  // ---------------------------------------------------------------- sheds and mansards on the plan (8.45)
  // A part of lotmaker.js. A shed slopes up across its shorter side to one long high edge, which can only be at the back
  // or front of a roof wider than it's deep, and at the left or right of one deeper than it's wide (lotwalls.gable_ends).
  const SHED_SHAPES = [["shed", "Shed, high at the back or left"], ["shed2", "Shed, high at the front or right"],
                       ["hipshed", "Shed with sloping ends, high at the back or left"], ["hipshed2", "Shed with sloping ends, high at the front or right"],
                       ["mansard", "Mansard: steep sides, flat top"]];
  const MANSARD_LEAST = 7;   // (lotwalls.MANSARD_LEAST: the game makes one only from 7 tiles each way)
  ROOF_SHAPES.push(...SHED_SHAPES);
  const newRoof = shape => SHED_SHAPES.some(x => x[0] === shape);
  const roofFits = ([x0, y0, x1, y1, shape]) => shape !== "mansard" || Math.min(x1 - x0, y1 - y0) + 1 >= MANSARD_LEAST;
  const roofShapes = r => ROOF_SHAPES.map(x => x[0]).filter(s => roofFits([...r.slice(0, 4), s]));   // (what R goes round)
  function shedLines([x0, y0, x1, y1, shape]) {   // (the lines drawn on the plan's tiles, [from, to, heavy])
    const A = [x0, y0], B = [x1 + 1, y1 + 1], w = B[0] - A[0], h = B[1] - A[1];
    if (shape === "mansard") {
      const a = [x0 + 3, y0 + 3], b = [B[0] - 3, B[1] - 3];
      return [[a, [b[0], a[1]]], [[b[0], a[1]], b], [b, [a[0], b[1]]], [[a[0], b[1]], a], [A, a], [[B[0], A[1]], [b[0], a[1]]], [B, b], [[A[0], B[1]], [a[0], b[1]]]];
    }
    const across = w > h, second = shape.endsWith("2"), len = across ? w : h, deep = across ? h : w;
    const at = (along, up) => across ? [A[0] + along, second ? A[1] + up : B[1] - up] : [second ? A[0] + up : B[0] - up, A[1] + along];   // (up: tiles from the low edge)
    if (!shape.startsWith("hip")) return [[at(0, deep), at(len, deep), true]];
    const n = Math.min(deep, len / 2);
    return [[at(0, deep), at(len, deep), true], [at(0, 0), at(n, n)], [at(len, 0), at(len - n, n)], ...(n < deep ? [[at(n, n), at(n, deep)]] : [])];
  }

  // (E36) Roof over the whole house, as the game's own auto-roof: every closed room with no storey over it, in as few
  // roofs as cover them, each the biggest rectangle that fits, so a wing's roof runs into the main one.
  function roofRects(want) {   // want: the tiles to roof, "x,y". [[x0, y0, x1, y1]]
    const left = new Set(want), out = [];
    while (left.size && out.length <= ROOFS_MOST) {   // (1368: one more than fit, so a house that needs more is refused rather than left part roofed)
      let best = null;
      for (let y0 = 0; y0 < L.d; y0++) {
        const all = new Array(L.w).fill(true), got = new Array(L.w).fill(0);   // (each column from y0 down: roofable all the way, and how many still to cover)
        for (let y1 = y0; y1 < L.d; y1++) {
          for (let x = 0; x < L.w; x++) { all[x] &&= want.has(x + "," + y1); got[x] += left.has(x + "," + y1) ? 1 : 0; }
          if (!all.includes(true)) break;
          for (let x = 0; x < L.w; x++) {
            if (!all[x] || x && all[x - 1]) continue;
            let x1 = x, n = got[x];
            while (x1 + 1 < L.w && all[x1 + 1]) n += got[++x1];
            const size = (x1 - x + 1) * (y1 - y0 + 1);
            if (n && (!best || n > best.n || n === best.n && size > best.size)) best = {n, size, at: [x, y0, x1, y1]};
          }
        }
      }
      if (!best) break;
      out.push(best.at);
      for (let x = best.at[0]; x <= best.at[2]; x++) for (let y = best.at[1]; y <= best.at[3]; y++) left.delete(x + "," + y);
    }
    return out;
  }
  function roofAll() {
    const level = L.level, before = save(), roofs = [];
    let steep = false;
    try {
      const inside = L.up.map(u => { const {reg, outside} = regions(u.segs); return new Set([...reg].filter(([, r]) => r !== outside).map(([k]) => k)); });
      for (let i = 0; i < L.up.length; i++) {
        L.level = i;   // (okTile asks about the storey being worked on)
        const over = L.up[i + 1], want = new Set();
        for (const k of inside[i]) {
          if (over && (inside[i + 1].has(k) || over.tiles.has(k))) continue;
          if (okTile(...k.split(",").map(Number))) want.add(k); else steep = true;
        }
        for (const r of roofRects(want)) roofs.push([...r, roofFits([...r, L.roofShape]) ? L.roofShape : "gable", i]);
      }
    } finally { L.level = level; }
    if (!roofs.length) { L.note = "There's no closed room to roof yet. Draw all of a room's walls first."; return draw(); }
    if (roofs.length > ROOFS_MOST) { L.note = `That house would need more than ${ROOFS_MOST} roofs. Drag them one at a time instead.`; return draw(); }
    const had = L.roofs.length;
    L.roofs = roofs; L.note = steep ? "Some rooms couldn't be roofed: they aren't on the clear part of the plan." : "";
    changed(before);
    toast(`Put on ${plural(roofs.length, "roof", "roofs")}. ${had ? `${had === 1 ? "The one" : `The ${had}`} there before ${had === 1 ? "is" : "are"} gone; Undo brings ${had === 1 ? "it" : "them"} back.` : "Each is drawn on the plan of the storey under it."}`);
  }
