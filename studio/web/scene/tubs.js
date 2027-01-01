  // ---------------------------------------------------------------- sunken hot tubs
  // A sunken tub's seats are below the floor, and the soaks and the interactions in one are made at the raised tub's height, so its stage
  // says how far down a Sim in it goes ("sink", studio_server.sunken_tub; pieceUp adds it as they sit down). However they leave it, they
  // come up again by as much, or they'd stand with only their head above the floor. The floor left out under it is s3view.js's ("holes").
  const sinkOf = r => S.items[r.seat?.item]?.stage?.sink || 0;
  // the middle of a piece, for the camera: a sunken tub's own spot is its corner (1946)
  const midOf = it => { const h = it.stage?.holes?.[0]; return h ? [(h[4] + h[6]) / 2, (h[5] + h[7]) / 2, 0.1] : [0, 0, 0.4]; };
  // up out of the one they're in, as they stand up (nobody raised or lowered by hand since)
  function upFrom(r) {
    const it = S.items[r.seat?.item];
    if (sinkOf(r) && Math.abs((r.place.z || 0) - pieceUp(it)) < 0.002) putUp(r, r.place.z - sinkOf(r));
  }
  // (1944) out of a tub, raised or sunken, over its nearest side with nothing in the way, nor anybody (2002), facing away from it
  function climbOut(r) {
    const it = S.items[r.seat.item], q = pieceBox(it.stage), OUT = 0.4, {x, y} = r.place, z = (it.rec.place.z || 0), solid = solidRound({x, y, z}, 4);
    const level = o => o && !o.hidden && Math.abs((o.place.z || 0) - z) < 1.5, mine = p => turnedBox({x: p[0], y: p[1], turn: 0}, [-0.25, -0.25, 0.25, 0.25]);
    const taken = S.scene.sims.filter(o => o !== r && level(o)).map(o => mine([o.place.x, o.place.y]))
      .concat(S.items.filter(o => o !== it && o.stage && level(o.rec) && (b => b.z1 > 0.2 && b.z0 < 1)(pieceBox(o.stage))).map(o => { const b = pieceBox(o.stage); return turnedBox(o.rec.place, [b.x0, b.y0, b.x1, b.y1]); }));
    const sides = turnedBox(it.rec.place, [q.x0 - OUT, q.y0 - OUT, q.x1 + OUT, q.y1 + OUT]).flatMap(([ax, ay], k, all) => {
      const [bx, by] = all[(k + 1) % 4], w = [bx - ax, by - ay], len = Math.hypot(...w), near = Math.max(OUT, Math.min(len - OUT, ((x - ax) * w[0] + (y - ay) * w[1]) / len));
      return [near, near - 0.6, near + 0.6, near - 1.2, near + 1.2].filter(d => d >= OUT && d <= len - OUT).map(d => [ax + d / len * w[0], ay + d / len * w[1]]);
    }).sort((a, b) => Math.hypot(a[0] - x, a[1] - y) - Math.hypot(b[0] - x, b[1] - y));
    const free = sides.filter(p => !solid([x, y], p)), clear = free.find(p => !taken.some(b => boxesMeet(mine(p), b))), [tx, ty] = clear || free[0] || sides[0];
    if (!clear) toast(`There's no clear place beside ${theThing(it.label)}, so ${who(S.scene.sims.indexOf(r))} ${free[0] ? "is standing where something else is" : "had to come out through a wall"}. Move them, or make some room.`, false, 9000, {one: "tubout"});
    Object.assign(r.place, {x: tx, y: ty, turn: Math.atan2(x - tx, ty - y)});
  }
  // (1973) a saved scene's sunken tub that can't be fetched: whoever's in it is shown at the floor's height, or they'd be down in the ground with
  // nothing round them. The height they had is what's saved (sceneDoc), so they're right again once the tub is there
  function upFromMissing() {
    for (const r of S.scene.sims) {
      const it = S.items[r.seat?.item], z = r.place.z || 0, up = it?.rec.place.z || 0;
      if (it?.err && !it.stage && SEAT_KEYS[it.key] === "tub" && z < up - 0.5) { putUp(r, up); r.place.deep = {was: z, now: r.place.z || 0}; }
    }
  }
  const deepOf = r => r.place.deep && r.seat && (r.place.z || 0) === r.place.deep.now ? {z: r.place.deep.was} : {};
  // (1823) one whose pose in it couldn't be read, so they stand instead: seen to once the furniture's here, as a saved scene's comes after its Sims
  function upFromLost(a) {
    const {it, z} = a.lostSeat || {}, sink = it?.stage?.sink;
    delete a.lostSeat;
    if (sink && !a.rec.seat && a.rec.place.z === z && Math.abs((z || 0) - pieceUp(it)) < 0.002) putUp(a.rec, z - sink);
  }
  // who's sat down before a change, and after it each who isn't in a sunken tub any more, or whose tub has been made a sunken one or a
  // raised one, put at the height they should be (into one from another seat, they were put down in it as they sat)
  const inTubs = () => S.scene.sims.filter(r => r.seat).map(r => ({r, z: r.place.z, sink: sinkOf(r), it: S.items[r.seat.item]}));
  function outOfTubs(was) {
    const moved = was.filter(w => sinkOf(w.r) !== w.sink && w.r.place.z === w.z && S.scene.sims.includes(w.r) && (w.sink || S.items[w.r.seat?.item] === w.it));
    for (const w of moved) putUp(w.r, (w.z || 0) - w.sink + sinkOf(w.r));
    if (moved.length) draw();
  }
  // (2213) a sunken tub moved on a lot lies on the highest of the ground (or floor) under it, with whoever's in it: left at the height it had,
  // the ground of a slope came up through the water, or was cut away behind it. Another storey's floor, a metre or more above, isn't under it
  // it. Nearest the height it had as this drag began (2255: dragged past an upstairs floor's edge and back, it stayed on the ground under the house).
  // floor: with no lot, down on the scene's own floor
  function bedTub(k, floor = false) {
    const it = S.items[k];
    if (it?.stage?.holes && floor && !S.scene.lot) return bedAt(k, 0);
    bedStart(k);
    return bedHere(k);
  }
  // one dragged, or moved by the keys, by mx and my
  function bedMove(k, mx, my) {
    const p = S.items[k].rec.place;
    bedStart(k); p.x += mx; p.y += my; bedHere(k);
  }
  // as a drag begins: the height it has, and whether that's a floor's. (2276) Dropped off that floor, it goes back up on it when it's next dragged
  // under it: it stayed out of sight under the house. Forgotten once it's back up there, or is raised or lowered; it only counts on the lot, and the part
  // of it, it was dropped on (2281, 2291: a rule by the floors and walls alone sent tubs on the lawn up onto balconies, or left them downstairs). (2295) Kept with its place, as "off", so Undo and Esc have it too; what's
  // saved doesn't (sceneDoc: an older tracker refuses a place with anything new in it)
  const tubLot = () => { const l = S.scene.lot; return l ? JSON.stringify([l.id, l.made?.key, l.where || "front"]) : ""; };
  function bedStart(k) {
    const it = S.items[k], p = it?.rec.place, z = p?.z || 0;
    if (!it?.stage?.holes || dragStep && it.bedStep === dragStep) return;
    const lies = bedOf(k, z);
    it.bedStep = dragStep; it.bedFrom = z; it.bedOn = !!lies && lies.onFloor && Math.abs(lies.z - z) < 0.3;
    if (p.off && (p.off.now !== z || it.bedOn && z > p.off.was - 1)) delete p.off;
  }
  function bedHere(k) {
    const it = S.items[k], p = it?.rec.place, lies = bedOf(k, it?.bedFrom, p?.off?.lot === tubLot() ? p.off.was : undefined);
    if (!lies) return;
    if (it.bedOn && it.bedFrom - lies.z > 1) p.off = {was: it.bedFrom, lot: tubLot()};
    const moved = bedAt(k, lies.z);
    if (p.off) p.off = {...p.off, now: p.z || 0};   // (a new one each time: Undo's copies share it)
    return moved;
  }
  // where a sunken tub lies at its place, nearest the height `by`: {z, onFloor}; undefined off the lot, or for anything else
  function bedOf(k, by, back) {
    const it = S.items[k], h = it?.stage?.holes?.[0], pl = S.scene.lot && S.room?.stage && (S.room.rec?.place || S.view?.places?.[S.room.slot]);
    if (!h || !pl) return;
    const p = it.rec.place;
    const a = pl.turn || 0, w = (p.turn || 0) + h[3] - a, c = Math.cos(w), s = Math.sin(w), [x0, y0, x1, y1] = h.slice(4, 8);
    const cp = Math.cos(p.turn || 0), sp = Math.sin(p.turn || 0), ox = p.x + cp * h[0] - sp * h[1] - (pl.x || 0), oy = p.y + sp * h[0] + cp * h[1] - (pl.y || 0);
    const lx = Math.cos(a) * ox + Math.sin(a) * oy, ly = Math.cos(a) * oy - Math.sin(a) * ox, lz = pl.z || 0;   // (where it is in the lot's own space)
    const edges = [[0, x0, 1], [0, x1, -1], [1, y0, 1], [1, y1, -1]], under = [], mid = [];
    for (const [isFloor, v] of lotTris(S.room.stage)) for (let i = 0; i < v.length; i += 9) {
      if (Math.min(v[i], v[i + 3], v[i + 6]) > lx + 4 || Math.max(v[i], v[i + 3], v[i + 6]) < lx - 4 || Math.min(v[i + 1], v[i + 4], v[i + 7]) > ly + 4 || Math.max(v[i + 1], v[i + 4], v[i + 7]) < ly - 4) continue;
      let pts = [0, 3, 6].map(n => { const dx = v[i + n] - lx, dy = v[i + n + 1] - ly; return [c * dx + s * dy, c * dy - s * dx, v[i + n + 2] + lz]; });
      for (const [e, at, way] of edges) pts = pts.flatMap((q, n) => {   // (what of it is inside the tub's edges)
        const r = pts[(n + 1) % pts.length], dq = way * (q[e] - at), dr = way * (r[e] - at), cut = dq * dr < 0 ? [q.map((o, j) => o + dq / (dq - dr) * (r[j] - o))] : [];
        return dq >= 0 ? [q, ...cut] : cut;
      });
      if (pts.length) under.push(...pts.map(q => [q[2], isFloor]));
      const m = triAt([lx + c * (x0 + x1) / 2 - s * (y0 + y1) / 2, ly + s * (x0 + x1) / 2 + c * (y0 + y1) / 2, 100], [0, 0, -1], v, i);
      if (m !== null) mid.push([100 - m + lz, isFloor]);
    }
    if (!mid.length) return;
    // not the ground closed in under a floor less than 1.5 m above it (2294: a house or gazebo on a raised base). back: the floor it was dropped off, if that's over it here
    const open = mid.filter(([z, isFloor]) => isFloor || !mid.some(([f, fl]) => fl && f > z && f < z + 1.5));
    const from = (back !== undefined && mid.some(([z, fl]) => fl && Math.abs(z - h[2] - back) < 0.3) ? back : by) + h[2], [near, onFloor] = open.reduce((b, m) => Math.abs(m[0] - from) < Math.abs(b[0] - from) ? m : b);
    // (2265) on the ground, a house's floor that only just reaches over it isn't under it: half a metre into the wall, it jumped up to that floor
    const ground = under.reduce((t, [z, fl]) => !fl && z < near + 1 ? Math.max(t, z) : t, near);
    return {z: under.reduce((t, [z, fl]) => z < near + 1 && (onFloor || !fl || z < ground + 0.3) ? Math.max(t, z) : t, ground) - h[2], onFloor};
  }
  // (2265) a scene saved before 9.02, or by hand: a tub that has never been put at a height lies on the ground under it as the scene opens
  function bedOpened() {
    const kept = JSON.stringify(sceneDoc()) === S.lastAuto;
    if (!S.items.map((it, k) => it.stage?.holes && it.rec.place.z === undefined && bedTub(k)).some(Boolean)) return;
    if (kept) S.lastAuto = JSON.stringify(sceneDoc());
    draw();
  }
  function bedAt(k, z) {   // (true when it moved, with whoever's in it)
    const r = S.scene.items[k], by = z - (r.place.z || 0);
    if (Math.abs(by) < 0.02) return false;   // (a floor's own thickness)
    putUp(r, z); carrySeated(k, by);
    return true;
  }
  const carrySeated = (k, by) => { for (const r of S.scene.sims) if (r.seat?.item === k) putUp(r, (r.place.z || 0) + by); };
  // (2258, 2259) and after a change: one just made sunken, and every one when the setting, or how the lot lies, isn't what it was. was: tubsNow()
  // before it. True when any moved; more: what Undo has to put back for it, beside the change's own parts
  const tubsNow = parts => {
    const l = S.scene.lot, whole = parts.includes("sims");
    return {sunk: new Set(S.items.filter(it => it.stage?.holes)), own: whole || parts.includes("items"), at: JSON.stringify(l ? [l.id, l.made?.key, l.where || "front", l.turn || 0, l.at, l.level || 1] : 0),
      more: whole || !parts.includes("bg") || !S.items.some(it => it.stage?.holes) ? [] : ["items", ...S.scene.sims.map((r, i) => r.seat ? "s" + i : "")].filter(p => p && !parts.includes(p))};
  };
  function bedAfter(was) {
    const other = tubsNow([]).at !== was.at;
    const moved = S.items.map((it, k) => it.stage?.holes && (other || was.own && !was.sunk.has(it)) && bedTub(k, other)).some(Boolean);
    if (moved) draw();
    return moved;
  }
  // (1822) one that's hidden with Sims still in it: its floor stays open, or it would close over them
  const hiddenTubs = () => S.items.filter((it, n) => it.stage?.holes && it.rec.hidden && onPiece(n).length).map(it => [it.stage.holes, it.rec.place]);
  // the ground a lot's own sunken tubs take up, near this height, for finding a clear place: what's drawn of one is too low to be met at the knee
  function lotTubs(z) {
    const pl = S.room?.stage && S.view?.places?.[S.room.slot];
    return !pl ? [] : (S.room.stage.holes || []).filter(h => Math.abs(h[2] - z) < 1.5).map(([x, y, , turn, ...box]) => {
      const [at] = turnedBox({x: pl.x || 0, y: pl.y || 0, turn: pl.turn}, [x, y, x, y]);
      return turnedBox({x: at[0], y: at[1], turn: (pl.turn || 0) + turn}, box);
    });
  }
