  // ---------------------------------------------------------------- doing one thing with another (E8)
  // The right-click menu's Do list: "Read the newspaper", "Paint", "Play the guitar". Each finds what it needs in the
  // scene or on the lot (or adds it), puts the Sim to it and plays the game's own movement for it. What there is, and
  // which thing goes with which, is studio/server_parts/doing_with.py's.
  const DOING_SEATS = {sit: ["armchair"], dine: ["diningchair"], bed: ["doublebed"]};   // what's added when nothing in the scene suits
  // [[what (doThis reads it), its words, on now]] this Sim can do
  function doList(i) {
    const a = act(i), r = simRec(i), uses = a?.stage && !isPet(a) ? usesOf(a) : [], h = heldOf(r);
    return [...(uses.does || []).filter(([k]) => uses.some(u => u[0] === k)).map(([k, t]) => [`u|${k}`, t, r.stance === k]),
            ...(isKid(a) ? [] : uses.plays || []).map(([item, way, t]) => [`h|${item}|${way}`, t, !r.seat && h?.item === item && h.way === way])];
  }
  const doRows = i => doList(i).map(([k, t, on]) => ctxRow(`do:${k}`, t, on)).join("");
  const stationName = (i, model) => { const t = (usesOf(act(i)).adds || []).find(x => x[0] === model)?.[1]?.replace(/^An? /, "") || ""; return t && t[0].toUpperCase() + t.slice(1); };
  async function doThis(i, what) {
    const [kind, key, way] = what.split("|"), a = act(i);
    if (!sitAble(i) || S.playing?.rec) return;
    if (kind === "h") {
      await giveThing(i, key, "", way, true);
      if (act(i) === a && simRec(i).hold.startsWith(`${key}|`) && simRec(i).hold.endsWith(`|${way}`)) playMove([i], `hold:${key}|${way}`);
      return;
    }
    const use = usesOf(a).find(u => u[0] === key)?.[2], r = simRec(i);
    if (use === undefined) return;
    const after = async () => { if (r.hold) { r.hold = ""; handShape(a, r.hands || "", ["l", "r"]); await refresh(); } await tableFor(i); };   // (both hands are for this)
    const there = S.items[r.seat?.item]?.use === use ? {...r.seat, pk: key} : S.items.map((it, k) => it.use === use && !it.rec.hidden ? seatOn(i, k) : null).filter(Boolean).sort((x, y) => x.far - y.far)[0];
    const lot = there ? null : lotSeats(i).find(x => x[2] === use && x[3] < 8 && Math.abs(x[4]) < 1.5);   // (1695: on their own storey, or they went to a chair upstairs)
    if (!use || there) {
      await change(["items", "s" + i], async () => { if (use) sitIn(i, {...there, pk: key}); else { r.seat = null; r.stance = key; r.with = ""; a.pending = null; } await refresh(); await after(); });
      S.sel = ["s" + i]; draw(); sideAndTop();
    } else if (lot) {
      const from = {...r.place};
      await lotSit(i, lot[0], key, after);
      const d = Math.hypot(r.place.x - from.x, r.place.y - from.y);
      if (act(i) === a && r.seat && d >= 1) toast(`${who(i)} moved ${d.toFixed(1)} m, to ${{dine: "a dining chair", bed: "a bed", tub: "a hot tub"}[use] || (use === "sit" ? "a seat" : "the one")} on the lot.`, false, 8000, {one: "room"});   // (1702: to another room, without a word)
    }
    else {
      const add = (usesOf(a).adds || []).find(x => x[2] === use);
      if (!add && !DOING_SEATS[use]) return toast("Your game has no piece of furniture for that.");   // (1534: nothing happened, and nothing said)
      await addAndSit(i, add ? "plant" : DOING_SEATS[use][0], key, add ? add[0] : "", after);
      S.sel = ["s" + i]; draw(); sideAndTop();
    }
    if (use && act(i) === a && a.rec.stance === key) { showDoing(i); sideAndTop(); }
    if (act(i) === a && a.rec.stance === key && seatMoves(a)) playMove([i], "seat:" + key);
  }
  // (1572) A piece put where the Sim stands went through anyone beside them, (1642) or through a wall: the two go together to
  // the nearest place that's clear of everyone, of the scene's other pieces, and of the lot's walls and things (or the room's walls).
  const turnedBox = (p, [x0, y0, x1, y1]) => { const c = Math.cos(p.turn || 0), s = Math.sin(p.turn || 0); return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].map(([x, y]) => [p.x + c * x - s * y, p.y + s * x + c * y]); };
  // whether two of them overlap: they don't where a line along one's side parts them
  const boxesMeet = (A, B) => ![A, B].some(R => [0, 1].some(e => {
    const n = [R[e + 1][0] - R[e][0], R[e + 1][1] - R[e][1]], on = Q => Q.map(p => p[0] * n[0] + p[1] * n[1]), a = on(A), b = on(B);
    return Math.max(...a) <= Math.min(...b) || Math.max(...b) <= Math.min(...a);
  }));
  function makeRoom(i, it, sl, ahead, side = 0.3) {   // ahead: how far in front of the seat is theirs too (side: and to each side)
    const r = simRec(i), b = pieceBox(it.stage), f = [-Math.sin(sl[3] || 0), Math.cos(sl[3] || 0)];
    const mine = [[sl[0], sl[1]], [sl[0] + f[0] * ahead, sl[1] + f[1] * ahead]], here = {...it.rec.place};
    const box = [Math.min(b.x0, ...mine.map(p => p[0] - side)), Math.min(b.y0, ...mine.map(p => p[1] - 0.3)), Math.max(b.x1, ...mine.map(p => p[0] + side)), Math.max(b.y1, ...mine.map(p => p[1] + 0.3))];
    const by = roomBy(r.place, here, box, [i], it, S.items[r.seat?.item]);   // (1583: up from a hammock to a piano, the piano went through the hammock)
    if (by) {
      it.rec.place.x += by[0]; it.rec.place.y += by[1]; r.place.x += by[0]; r.place.y += by[1];
      const d = Math.hypot(...by);
      if (d >= 1) toast(`${who(i)} moved ${d.toFixed(1)} m, to the nearest clear place for it.`, false, 8000, {one: "room"});   // (1603: it was done without a word)
    }
    else toast(`There's no clear place near ${who(i)} for it, so something's in the way. Drag it, or them.`, false, 8000, {one: "room"});
  }
  // how far to move a box (as it is at `here`) for it to be clear, from where somebody stands: [x, y], or null where nowhere is
  // (left: the piece they're getting up from, if any, which is still there; only: just whether it's clear where it is, "walls" minding only the lot's walls)
  function roomBy(from, here, box, mine, it = null, left = null, only = false) {
    const z = from.z || 0, level = p => Math.abs((p.z || 0) - z) < 1.5;
    const people = S.scene.sims.filter((x, j) => !mine.includes(j) && !x.hidden && level(x.place)).map(x => turnedBox(x.place, [-0.25, -0.25, 0.25, 0.25]));
    const at = (dx, dy) => turnedBox({...here, x: here.x + dx, y: here.y + dy}, box), meets = (Q, all) => all.some(o => boxesMeet(Q, o));
    const inWay = o => { const q = pieceBox(o.stage); return !!o.stage.holes || q.z1 > 0.2 && q.z0 < 1; };   // (1653: not a rug, or a lamp or picture up above; as solidRound looks at the lot's own. A sunken hot tub is, low as its rim is)
    const boxOf = o => { const q = pieceBox(o.stage); return turnedBox(o.rec.place, [q.x0, q.y0, q.x1, q.y1]); }, there = o => o !== it && o?.stage && !o.rec.hidden && level(o.rec.place);
    const tucks = it?.use === "dine" || it?.key === "diningtable", under = tucks && (it.use === "dine" ? /diningtable/ : /diningchair/), others = S.items.filter(o => there(o) && inWay(o) && !(tucks && under.test(o.key) || only && o === left)).map(boxOf).concat(lotTubs(z));   // (a chair goes under a table)
    const FAR = 4, solid = solidRound(from, FAR + Math.hypot(box[2] - box[0], box[3] - box[1]), under);
    let doors = !only;   // (1741) a doorway is as good as a wall, unless nowhere else is clear: from just inside one, a piano went out into the next room
    const through = Q => [[0, 1], [1, 2], [2, 3], [3, 0], [0, 2], [1, 3]].some(([m, n]) => solid(Q[m], Q[n], only === "walls", doors));   // (its sides, and across it)
    // (1642: with nobody near, a new piece stayed where it was even through a wall or a bookcase; two people only mind people)
    const stays = () => !meets(at(0, 0), people) && (it ? !meets(at(0, 0), others) && !through(at(0, 0)) : !(there(left) && meets(at(0, 0), [boxOf(left)])));
    if (stays()) return [0, 0];
    if (only) return null;
    for (const shut of [true, false]) {
    doors = shut;
    if (!shut && stays()) return [0, 0];
    // (1694: then every 10 cm, twice as many ways round: a hammock fits a small room in few places)
    for (const [ways, far] of [[16, [0.2, 0.4, 0.6, 0.8, 1.2, 1.6, 2, 2.4, 2.8, 3.2, 3.6, FAR]], [32, [...Array(FAR * 10).keys()].map(n => (n + 1) / 10)]]) for (const d of far) for (let k = 0; k < ways; k++) {
      const dx = d * Math.cos(k * 2 * Math.PI / ways), dy = d * Math.sin(k * 2 * Math.PI / ways), Q = at(dx, dy);
      if (meets(Q, people) || meets(Q, others)) continue;
      // (the same side of any wall; round a table is fine. 1643: all of it, or it went out through a doorway)
      if ([[from.x + dx, from.y + dy], ...Q].some(q => solid([from.x, from.y], q, true, doors)) || through(Q)) continue;
      return [dx, dy];
    }
    }
    return null;
  }
  // (1741) the lot's doorways and archways, each as a wall across the opening, from its door's own triangles: the middle of its
  // narrow way, along its wide one. One set at a slant isn't there
  const DOORWAYS = new WeakMap();
  function doorways(st) {
    if (DOORWAYS.has(st)) return DOORWAYS.get(st);
    const ways = new Map((st.things || []).filter(t => /^(door|arch)/.test(t[1])).map(t => [t[0], [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity]]));
    if (ways.size) for (const [, v, , of] of lotSolid(st)) if (of) for (let i = 0; i < v.length; i++) { const b = ways.get(of[i / 9 | 0]), q = i % 3; if (b) { b[q] = Math.min(b[q], v[i]); b[q + 3] = Math.max(b[q + 3], v[i]); } }
    const out = [];
    for (const [x0, y0, z0, x1, y1, z1] of ways.values()) {
      const along = x1 - x0 > y1 - y0, [a, b, c, d] = along ? [x0, (y0 + y1) / 2, x1, (y0 + y1) / 2] : [(x0 + x1) / 2, y0, (x0 + x1) / 2, y1];
      if (Math.max(x1 - x0, y1 - y0) > 2 * Math.min(x1 - x0, y1 - y0)) out.push(a, b, z0, c, d, z0, c, d, z1, a, b, z0, c, d, z1, a, b, z1);
    }
    DOORWAYS.set(st, out);
    return out;
  }
  // whether anything of the lot, or of the room, is met between two spots, at knee or waist height; read for one place and how far round it
  // (under: what of the lot's own it can go under, or over: a chair and a table)
  function solidRound(p, far, under = null) {
    const pl = S.room?.stage && S.view?.places?.[S.room.slot];
    if (!pl) return () => false;
    const c = Math.cos(pl.turn || 0), s = Math.sin(pl.turn || 0), inside = ([x, y]) => [c * (x - (pl.x || 0)) + s * (y - (pl.y || 0)), -s * (x - (pl.x || 0)) + c * (y - (pl.y || 0))];
    const o = inside([p.x, p.y]), z = p.z || 0, near = [], made = !S.scene.lot;   // (1691: Studio's own room is all walls, and none was marked as one: a piano went out through it)
    const goes = new Set(under ? (S.room.stage.things || []).filter(t => under.test(t[2])).map(t => t[0]) : []);
    for (const [kind, v, , of] of [...lotSolid(S.room.stage), ["doorway", doorways(S.room.stage)]]) if (kind !== "roof" && kind !== "floor") for (let i = 0; i < v.length; i += 9) {
      if (of && goes.has(of[i / 9])) continue;
      const lo = q => Math.min(v[i + q], v[i + 3 + q], v[i + 6 + q]), hi = q => Math.max(v[i + q], v[i + 3 + q], v[i + 6 + q]);
      if (lo(2) < z + 1 && hi(2) > z + 0.2 && lo(0) < o[0] + far && hi(0) > o[0] - far && lo(1) < o[1] + far && hi(1) > o[1] - far) near.push([v, i, lo(0), hi(0), lo(1), hi(1), made || kind === "wall" || kind === "fence", kind === "doorway"]);
    }
    return (a, b, walls = false, doors = false) => {
      const A = inside(a), B = inside(b), x0 = Math.min(A[0], B[0]), x1 = Math.max(A[0], B[0]), y0 = Math.min(A[1], B[1]), y1 = Math.max(A[1], B[1]);
      return near.some(([v, i, a0, a1, b0, b1, wall, way]) => (way ? doors : wall || !walls) && a0 <= x1 && a1 >= x0 && b0 <= y1 && b1 >= y0 && [0.3, 0.9].some(h => { const t = triAt([...A, z + h], [B[0] - A[0], B[1] - A[1], 0], v, i); return t !== null && t > 0 && t < 1; }));
    };
  }
  // a table under what they're eating from, where the seat has none: one of its own places where the plate is, and
  // that side of it towards them
  async function tableFor(i) {
    const a = act(i), p = a?.useProp?.pieces?.find(x => x.table && x.at);
    if (!p || a.rec.stance !== a.useProp.key || tableNear(a) || a.sk?.at[p.bone] === undefined) return;
    const it = await newItem("diningtable");
    if (!it) return;
    const B = M.world(a.sk)[a.sk.at[p.bone]], m = M.qrot(B.q, p.at).map((v, k) => v + B.t[k]), q = a.rec.place, c = Math.cos(q.turn || 0), s = Math.sin(q.turn || 0);
    const at = [c * m[0] - s * m[1] + q.x, s * m[0] + c * m[1] + q.y], b = pieceBox(it.stage), mid = [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2];
    // (its eating places, from its file; the middle of its near edge where it has none)
    const eats = Object.entries(it.stage.points || {}).filter(([n]) => /^slot_table_eat_/.test(n)).map(([, v]) => v);
    const spots = (eats.length ? eats : [[mid[0], b.y0 + 0.2]]).map(eat => {
      const ex = (eat[0] - mid[0]) / (b.x1 - b.x0), ey = (eat[1] - mid[1]) / (b.y1 - b.y0), side = Math.abs(ex) > Math.abs(ey) ? [Math.sign(ex), 0] : [0, Math.sign(ey)];   // (the edge that place is at)
      const t = Math.atan2(-c, s) - Math.atan2(side[1], side[0]);   // (that edge faces them: they face [-s, c])
      return {x: at[0] - (Math.cos(t) * eat[0] - Math.sin(t) * eat[1]), y: at[1] - (Math.sin(t) * eat[0] + Math.cos(t) * eat[1]), turn: t};
    });
    // (1692) the first of its places that keeps it out of the walls and off anybody else; it went through both
    const free = only => spots.find(p => roomBy(q, {...p, z: q.z}, [b.x0, b.y0, b.x1, b.y1], [i], it, S.items[a.rec.seat?.item], only)), clear = free(true);   // (1702: and off the lot's own things)
    Object.assign(it.rec.place, clear || free("walls") || spots[0]); putUp(it.rec, q.z);
    if (!clear) toast(`There isn't room for a table in front of ${who(i)}, so it's in the way of something. Drag it, or them.`, false, 8000, {one: "room"});
    await refresh();
  }

  // the game's own movement for what they hold, standing: "hold:<thing>|<way>" as a move (scene/moves.js)
  const holdPlayUrl = (a, key, tick) => { const [item, way] = key.slice(5).split("|"); return `/api/studio/held.json?${holdKey(a, item, "r", way)}&play=1${tick === null ? "" : "&tick=" + tick.toFixed(1)}`; };
  const holdPlayKey = r => { const h = heldOf(r); return h ? `hold:${h.item}|${h.way}` : ""; };
  function holdPlayHtml(a, dis) {
    const r = a.rec, h = heldOf(r), key = holdPlayKey(r), on = !!key && S.playing?.move?.key === key;
    if (!h || r.seat || isKid(a) || !(usesOf(a).plays || []).some(([item, way]) => item === h.item && way === h.way)) return "";
    return `<div class="sc-tools">` + (on ? `<button type="button" class="btn small" data-sc-do="scMoveStop">Stop</button><button type="button" class="btn small primary" data-sc-do="scMoveHold" title="Keep the pose they're in now, to change by hand">Hold this moment</button>`
      : `<button type="button" class="btn small" data-sc-do="scHoldPlay" title="The game's own movement for this, round and round"${dis || S.playing ? " disabled" : ""}>See them move</button>`) + `</div>`;
  }
