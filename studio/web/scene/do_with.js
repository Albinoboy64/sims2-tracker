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
    const lot = there ? null : lotSeats(i).find(x => x[2] === use && x[3] < 8);
    if (!use || there) {
      await change(["items", "s" + i], async () => { if (use) sitIn(i, {...there, pk: key}); else { r.seat = null; r.stance = key; r.with = ""; a.pending = null; } await refresh(); await after(); });
      S.sel = ["s" + i]; draw(); sideAndTop();
    } else if (lot) { await lotSit(i, lot[0], key); }
    else {
      const add = (usesOf(a).adds || []).find(x => x[2] === use);
      await addAndSit(i, add ? "plant" : DOING_SEATS[use][0], key, add ? add[0] : "", after);
      S.sel = ["s" + i]; draw(); sideAndTop();
    }
    if (act(i) === a && a.rec.stance === key && seatMoves(a)) playMove([i], "seat:" + key);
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
    const eat = Object.entries(it.stage.points || {}).filter(([n]) => /^slot_table_eat_/.test(n)).map(([, v]) => v)[0] || [mid[0], b.y0 + 0.2];
    const ex = (eat[0] - mid[0]) / (b.x1 - b.x0), ey = (eat[1] - mid[1]) / (b.y1 - b.y0), side = Math.abs(ex) > Math.abs(ey) ? [Math.sign(ex), 0] : [0, Math.sign(ey)];   // (the edge that place is at)
    const t = Math.atan2(-c, s) - Math.atan2(side[1], side[0]);   // (that edge faces them: they face [-s, c])
    Object.assign(it.rec.place, {x: at[0] - (Math.cos(t) * eat[0] - Math.sin(t) * eat[1]), y: at[1] - (Math.sin(t) * eat[0] + Math.cos(t) * eat[1]), turn: t});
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
