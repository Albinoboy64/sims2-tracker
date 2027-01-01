  // ---------------------------------------------------------------- furniture that moves with the Sims on it
  // A living-room seat's cushions go down under whoever's on it, and in time with them as they bounce; a hot tub's water bubbles and
  // ripples while someone's in it. The shapes are the game's own, in the piece's file (studio_server.piece_shapes), and so is how they move (piece_moves). They're put
  // on as each picture is drawn, so what's saved has them as Scene does.
  const PM = {moves: null, asking: false, raf: 0, last: 0};
  const waterStill = () => quality() === "light" || matchMedia("(prefers-reduced-motion: reduce)").matches;   // (Light quality, or Windows set to show less movement; a movement played or a video still has it)
  const onPiece = n => S.actors.map((a, i) => [a, i]).filter(([a]) => a.stage && !a.rec.hidden && a.rec.seat?.item === n);
  function pieceMoves() {
    if (PM.moves && !PM.moves.again || PM.asking) return PM.moves;   // (again: part of it couldn't be read just then)
    PM.asking = true;
    api("/api/studio/piecemoves.json").then(r => { if (r?.fps) { PM.moves = r; if (S.open) draw(); } }).catch(() => {}).finally(() => setTimeout(() => { PM.asking = false; }, 15000));   // (none yet: asked again in a while)
    return null;
  }
  const between = (list, at) => { const n = list.length, f = Math.floor(at), w = at - f; return list[f % n] * (1 - w) + list[(f + 1) % n] * w; };
  // how far down a bouncing Sim has the cushion: as far through its loop as they are through theirs (a child's is longer), else as in the pose
  // they're held in
  function bounceOf(i, place) {
    const b = pieceMoves()?.bounce, m = S.playing?.move, ms = m?.key === "seat:u-bounce" ? m.at.get(i) : undefined;
    return !b?.seats[place] ? 1 : ms === undefined ? b.still : between(b.seats[place], ms / m.len.get(i) * b.seats[place].length);
  }
  // the place beside theirs that a Sim lying along the seat is over: the one nearest their feet
  function lyingOver(a, it) {
    const p = a.rec.place, q = it.rec.place, foot = a.sk?.at.l_foot, was = a.rec.seat.slot;
    if (foot === undefined || !it.slots[was]) return -1;
    const b = M.world(a.sk)[foot].t, t = (p.turn || 0) - (q.turn || 0), c = Math.cos(q.turn || 0), s = Math.sin(q.turn || 0), dx = p.x - q.x, dy = p.y - q.y;
    const x = c * dx + s * dy + Math.cos(t) * b[0] - Math.sin(t) * b[1], y = c * dy - s * dx + Math.sin(t) * b[0] + Math.cos(t) * b[1];   // (their foot, in the seat's own space)
    const far = it.slots.map(([u, v]) => Math.hypot(u - x, v - y));
    return far.reduce((best, d, k) => k !== was && (best < 0 || d < far[best]) ? k : best, -1);
  }
  // (1947) while the timeline has a Sim: how far they're sitting at this moment (1 to 0 as they rise), and where they are, so the cushion goes with
  // the pose, not with the seat they have when it stops. null for one it doesn't have
  function sittingNow(a) {
    if (!a.rec.keys?.length || !a.sk || !S.playing?.timeline && !S.anim) return null;
    const got = S.playing?.timeline && poseAt(a, S.playing.at) || {sk: a.sk, place: a.rec.place}, W = M.world(got.sk), at = n => W[got.sk.at[n]]?.t, d = (p, q) => M.len(M.sub(p, q));
    const [th, ca, ft] = ["thigh", "calf", "foot"].map(b => ["l_", "r_"].map(s => at(s + b)));
    if (![...th, ...ca, ...ft].every(Boolean)) return null;
    const leg = (d(th[0], ca[0]) + d(ca[0], ft[0]) + d(th[1], ca[1]) + d(ca[1], ft[1])) / 2;   // (as poseRest reads it: hips at about half a leg on a chair, 1.1 standing)
    return {place: got.place, down: Math.max(0, Math.min(1, (0.85 - (th[0][2] + th[1][2]) / 2 / leg) / 0.15))};
  }
  // the seats of a piece that Sims on the timeline are on just now: {place: how far down}
  function timedSeats(it) {
    const q = it.rec.place, c = Math.cos(q.turn || 0), s = Math.sin(q.turn || 0), out = {};
    for (const a of S.actors) {
      const now = a.stage && !a.rec.hidden && sittingNow(a);
      if (!now?.down || Math.abs((now.place.z || 0) - pieceUp(it)) > 0.3) continue;
      const dx = now.place.x - q.x, dy = now.place.y - q.y, x = c * dx + s * dy, y = c * dy - s * dx;
      const far = it.slots.map(([u, v]) => Math.hypot(u - x, v - y)), k = far.indexOf(Math.min(...far));
      if (far[k] < 0.35) out[k] = Math.max(out[k] || 0, now.down);
    }
    return out;
  }
  // {blend shape: weight} for a piece now; secs: the time its water is drawn at
  function shapesNow(it, n, secs) {
    const out = {}, timed = it.stage.dents ? timedSeats(it) : {}, on = it.stage.dents || it.stage.ripples ? onPiece(n) : [];
    for (const k of Object.keys(timed)) if (it.stage.dents[k]) out[it.stage.dents[k]] = timed[k];
    if (!on.length) return out;
    if (it.stage.ripples) {
      const w = pieceMoves()?.water;
      if (w) w.names.forEach((nm, k) => { out[nm] = between(w.rows.map(r => r[k]), secs * PM.moves.fps % w.rows.length); });
      return out;
    }
    for (const [a, i] of on) {
      const mine = it.stage.dents[a.rec.seat.slot];
      if (!mine) continue;
      const now = sittingNow(a);
      if (!now) out[mine] = a.rec.stance === "u-bounce" ? bounceOf(i, +mine.split("_")[1]) : 1;
      const over = /^u-(lounge|nap|remote)$/.test(a.rec.stance) ? it.stage.dents[lyingOver(a, it)] : "";
      if (over && now?.down !== 0) out[over] ??= now ? now.down : 1;
    }
    return out;
  }
  // a view that puts each piece's shapes on as it draws (slotOf: the piece's slot in it)
  function shapeFollow(view, slotOf) {
    const told = new Map(), {draw: raw, addStage, swapStage} = view;
    if (addStage) view.addStage = (...a) => { const k = addStage(...a); told.delete(k); return k; };   // (a new drawing starts flat)
    if (swapStage) view.swapStage = (k, ...a) => { told.delete(k); return swapStage(k, ...a); };
    view.draw = (...a) => {
      if (view === S.view) PM.last = performance.now();
      const secs = view.clock ?? (view === S.view && !S.playing && waterStill() ? 0 : performance.now() / 1000);
      S.items.forEach((it, n) => {
        const k = it.stage?.dents || it.stage?.ripples ? slotOf(it) : undefined;
        if (k === undefined || k < 0) return;
        if (it.stage.ripples) view.used[onPiece(n).length ? "add" : "delete"](k);   // (bubbling water in place of the still)
        const w = shapesNow(it, n, secs), say = JSON.stringify(w);
        if ((told.get(k) || "{}") !== say) { told.set(k, say); view.express(w, k); }
      });
      return raw.apply(view, a);
    };
  }
  // someone's in a hot tub: drawn again 30 times a second while nothing else is drawing
  const rippling = () => S.open && S.view && !waterStill() && S.items.some((it, n) => it.stage?.ripples && !it.rec.hidden && onPiece(n).length);
  function waterLoop() {
    if (PM.raf || !rippling()) return;
    PM.raf = requestAnimationFrame(now => {
      PM.raf = 0;
      if (!rippling()) return;
      if (!document.hidden && !S.playing && !fading && now - PM.last >= 1000 / 30 - 2) { const c = cam(); S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan); }
      waterLoop();
    });
  }
  // a plain piece (no style chosen) comes from the tracker's own 3D files, so its shapes are fetched beside it
  async function giveShapes(key, stage) {
    try {
      const got = await api(`/api/studio/pieceshapes.json?piece=${encodeURIComponent(key)}`), parts = [...stage.body.parts, ...(stage.hair?.more || [])];
      if (got?.shapes?.length !== parts.length) return;
      parts.forEach((p, k) => { const m = got.shapes[k]; if (m) Object.assign(p.mesh, {morph: m}, got.bubbles?.length ? {when: "idle"} : {}); });
      stage.hair?.more?.push(...(got.bubbles || []));
      Object.assign(stage, {dents: got.dents, ripples: got.ripples});
    } catch {}   // (it's drawn still)
  }
