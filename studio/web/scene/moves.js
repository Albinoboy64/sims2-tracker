  // ---------------------------------------------------------------- poses, dances and moves (step 7)
  // The game's own animations for the selected Sim, from Studio's catalogue for their age and sex (studio_server
  // MOVE_FAMILIES): choosing one plays it on them; "Hold this moment" keeps the pose they're in, to change by hand.
  const lc = t => String(t || "").charAt(0).toLowerCase() + String(t || "").slice(1);   // (a reason after "Couldn't X:")
  const moveFrames = new Map();   // (the last few animations played, so going back to one is instant)
  let moveReq = 0, moveTimer = 0, moveFetching = 0;
  const movesBy = new Map();
  function movesOf(a) {
    if (!a?.sim || isPet(a) || isKid(a) || !a.stage) return null;
    const k = `${hoodOf(a.rec)}|${a.sim.guid}|${a.rec.age || ""}`;
    if (!movesBy.has(k)) {
      movesBy.set(k, null);
      api(`/api/studio/moves/${encodeURIComponent(hoodOf(a.rec))}/${a.sim.guid}.json${a.rec.age ? "?age=" + encodeURIComponent(a.rec.age) : ""}`)
        .then(r => {
          if (r?.moves) movesBy.set(k, r.moves);
          else { movesBy.set(k, {error: r?.error || "the tracker didn't answer"}); setTimeout(() => movesBy.delete(k), 15000); }   // (asked again a little later)
          if (S.open) right();
        }).catch(e => { movesBy.set(k, {error: e.message || "the tracker didn't answer"}); setTimeout(() => movesBy.delete(k), 15000); if (S.open) right(); });
    }
    return movesBy.get(k);
  }
  const moveQuery = (a, extra = "") => `/api/studio/move/${encodeURIComponent(hoodOf(a.rec))}/${a.sim.guid}.json?${a.rec.age ? "age=" + encodeURIComponent(a.rec.age) + "&" : ""}${extra}`;
  // (E7) "seat:<the way they're sitting>": the game's loop of it, by Studio's furniture route
  const moveUrl = (a, key, tick = null) => key.startsWith("seat:")
    ? `/api/studio/use/${encodeURIComponent(hoodOf(a.rec))}/${a.sim.guid}.json?play=1&use=${encodeURIComponent(key.slice(5))}${a.rec.age ? "&age=" + encodeURIComponent(a.rec.age) : ""}${tick === null ? "" : "&tick=" + tick.toFixed(1)}`
    : key.startsWith("hold:") ? holdPlayUrl(a, key, tick)   // (E8: the game's loop for what they hold)
    : moveQuery(a, `name=${encodeURIComponent(key)}${tick === null ? "" : "&tick=" + tick.toFixed(1)}`);
  const moveKey = a => `${moveQuery(a)}|${readOf(hoodOf(a.rec), a.sim)}`;   // (Part 9: what a Sim's moves are kept by)
  function playMove(si, key) {   // (moving through the list with the arrow keys asks only for the one it stops on)
    clearTimeout(moveTimer);   // (0.40: one of our dances chosen a moment ago is let go too)
    const req = ++moveReq;
    moveTimer = setTimeout(() => playMoveNow(si, key, req), 250);
  }
  // (Part 7) who a move plays on: every Sim selected who can (not a pet, a child of Babies' or a locked Sim)
  const movers = si => (Array.isArray(si) ? si : [si]).filter(i => { const a = act(i); return a?.sk && a.sim && !isPet(a) && !isKid(a) && !simRec(i).locked && !a.busy; });
  // (1402) said to someone on a seat, with the way to go on: up off it, then what was asked for
  const standFirst = (sat, why, then) => toast(`${andList(sat.map(i => who(i)))} ${sat.length === 1 ? "is" : "are"} ${sat.every(i => S.items[simRec(i).seat.item]?.use === "tub") ? "in a hot tub" : "on a seat"}, and ${why}.`, false, 10000, {one: "seated", action: {label: "Stand them up", run: async () => {
    if (!S.open || sat.some(i => !simRec(i)?.seat)) return;
    if (await change(sat.map(i => "s" + i), async () => { sat.forEach(offSeat); await refresh(); })) then();
  }}});
  async function playMoveNow(si, key, req) {
    // (1.06 review) what plays now goes on while the move loads, and the move fades in from the moment it reached
    // once it's here: taken before the wait, the moment was drawn over meanwhile and the Sim snapped back to it.
    // (Part 7) every Sim selected plays it, in step: each their own version of it (their age and sex), all started
    // at the same moment
    let list = movers(si).filter(i => act(i).slot !== undefined);
    const sat = key.startsWith("seat:") ? [] : list.filter(i => simRec(i).seat);   // (1402: they stood up inside the sofa)
    if (sat.length) {
      standFirst(sat, "that's played standing", () => playMove(si, key));
      list = list.filter(i => !sat.includes(i));
      if (!list.length) return sideAndTop();
    }
    if (!list.length || !S.view) return stopPlay();
    const want = list.map(i => { const a = act(i); return [i, a, `${moveKey(a)}|${key}`, who(i)]; });   // (named now: an index can name someone else after an Undo)
    const ask = want.filter(([, , ck]) => !moveFrames.has(ck));
    if (!ask.length && S.busy === "Getting the animation ready") busy("");   // (0.74: an earlier fetch still under way doesn't keep its progress up)
    if (ask.length) busy("Getting the animation ready");
    const got = await Promise.all(want.map(async ([i, a, ck, nm]) => {
      let g = moveFrames.get(ck);
      if (!g) {
        moveFetching++;
        try { g = await api(moveUrl(a, key)); } catch (e) { g = {error: e.message}; }
        if (!--moveFetching && S.busy === "Getting the animation ready") busy("");   // (0.74: the last fetch out clears it, stale or not)
      }
      return [i, a, ck, g, nm];
    }));
    if (req !== moveReq || !S.open) return;   // (another was chosen meanwhile, or the scene closed)
    // (Part 7 review) Sims removed or swapped by an Undo meanwhile are left out quietly; only those still here count
    const here = got.filter(([i, a]) => act(i) === a && a.slot !== undefined);
    if (!here.length) return;
    const ok = here.filter(([, , , g]) => g?.anim);
    if (!ok.length) { stopPlay(); S.err = couldnt("play that", here.map(x => x[3]?.error).find(Boolean) || "the tracker didn't answer"); return sideAndTop(); }
    for (const [, , ck, g] of ok) { moveFrames.delete(ck); moveFrames.set(ck, g); }
    while (moveFrames.size > Math.max(6, ok.length * 2)) moveFrames.delete(moveFrames.keys().next().value);
    if (!S.view) return stopPlay();
    const them = ok.map(x => x[1]), spots = spotsOf(them);
    const from = new Map(them.map(a => [a, shownBones(a)]));   // (1.04: faded in from what the Sim shows, another move's moment or its pose)
    stopPlay();   // (what played meanwhile stops now)
    for (const a of them) if (spots.get(a) !== spotOf(a)) from.set(a, null);   // (a crib's hand-over that moved them: not faded from where they were)
    const runs = ok.map(([i, a, , g]) => [i, a, frameReader(g.anim)]), t0 = performance.now();
    const missed = here.filter(x => !ok.includes(x)).map(x => x[4]);
    const me = S.playing = {who: them, raf: 0, move: {key, i: ok[0][0], all: ok.map(x => x[0]), cks: new Map(ok.map(x => [x[0], x[2]])), ms: 0, at: new Map(), len: new Map(runs.map(([i, , r]) => [i, r.frames * 1000 / r.fps]))}, loopMs: Math.max(...runs.map(([, , r]) => r.frames / r.fps * 1000))};
    place(); sideAndTop();
    if (missed.length) toast(`${missed.join(" and ")} can't do that one.`);
    const tick = now => {
      if (S.playing !== me || !S.open || !S.view) return;
      const ms = now - t0;
      for (const [i, a, r] of runs) {
        if (a.slot === undefined) continue;
        const at = r.frameAt(ms), face = r.faceAt(at), fadeMs = M.fadeMs(r.frames * 1000 / r.fps), f = from.get(a);
        let bones = r.bonesAt(at);
        if (key.startsWith("seat:")) bones = holdFrame(a, bones);   // (1401)
        if (f && ms < fadeMs) bones = M.fadePose(f, bones, ms / fadeMs, r.tree);
        if (face) S.view.express(face, a.slot);
        S.view.poseActor(a.slot, bones);
        a.shown = {bones, face};
        me.move.at.set(i, at * 1000 / r.fps);
      }
      me.move.ms = me.move.at.get(me.move.i) || 0;
      const c = cam();
      if (!S.gameFront || me.rec) S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan);   // (a recording keeps drawing)
      me.raf = requestAnimationFrame(tick);
    };
    me.raf = requestAnimationFrame(tick);
  }
  // the moment it's at, as each Sim's own pose (one step of Undo for them all), to change by hand from there
  async function holdMove() {
    const m = S.playing?.move;
    if (!m) return;
    const all = (m.all || [m.i]).filter(i => !simRec(i)?.locked), was = new Map(all.map(i => [i, act(i)])), at = new Map(all.map(i => [i, Math.max(0, m.at?.get(i) ?? m.ms)]));   // (its first frame can be a hair before the start)
    stopPlay();
    const got = await Promise.all(all.map(async i => {
      const a = was.get(i);
      if (a) a.pins = null;
      try { return [i, await api(moveUrl(a, m.key, at.get(i)))]; } catch (e) { return [i, {error: e.message}]; }
    }));
    const bad = got.find(([, g]) => !g?.studio);
    if (bad) { S.err = couldnt("keep that pose", bad[1]?.error || "the tracker didn't answer"); return sideAndTop(); }
    const sks = got.map(([i, g]) => [i, M.skeleton(g.studio)]).filter(([i, sk]) => act(i) === was.get(i) && act(i).sk && sk.q.length === act(i).sk.q.length);
    if (!sks.length) return;
    await change(sks.map(([i]) => "s" + i), () => { for (const [i, sk] of sks) { const a = act(i); a.sk.q = sk.q; a.sk.t = sk.t; delete a.sk.shut; simRec(i).hands = ""; if (m.key.startsWith("seat:")) holdStill(a); } });
    for (const [i] of sks) posed(act(i));
    draw(); sideAndTop();
  }
  // (Part 7, round 2) where a pose's first moment has the Sim: "stand" (on their feet, crouching too), "floor"
  // (sitting or lying on the floor) or "seat" (hips at a chair's height, feet on the floor in front). The game's
  // poses don't say, so it's read from the pose itself: the hips' height over the leg's length (1.1 standing, 0.9
  // and up crouching, about 0.5 on a chair, under 0.2 on the floor), and for a seat the feet out in front, not under
  // the hips as in a squat. Measured on the game's own 48 (12 Dec): "Sitting cross-legged" and "Lying on the floor"
  // are on the floor and the rest stand; none sits on a chair, which pose packs can.
  function poseRest(sk) {
    const W = M.world(sk), at = n => sk.at[n] !== undefined ? W[sk.at[n]]?.t : null;
    const th = ["l_thigh", "r_thigh"].map(at), ca = ["l_calf", "r_calf"].map(at), ft = ["l_foot", "r_foot"].map(at);
    if (![...th, ...ca, ...ft].every(Boolean)) return "stand";
    const d = (p, q) => M.len(M.sub(p, q)), leg = (d(th[0], ca[0]) + d(ca[0], ft[0]) + d(th[1], ca[1]) + d(ca[1], ft[1])) / 2;
    if (leg < 0.05) return "stand";
    const hips = (th[0][2] + th[1][2]) / 2 / leg, out = Math.hypot((ft[0][0] + ft[1][0] - th[0][0] - th[1][0]) / 2, (ft[0][1] + ft[1][1] - th[0][1] - th[1][1]) / 2) / leg;
    // (round 2 review) knees up, as in a chair: kneeling has the feet out behind and the knees near the floor
    const knees = (ca[0][2] + ca[1][2]) / 2 / leg;
    return hips < 0.3 ? "floor" : hips < 0.75 && out > 0.3 && knees > 0.3 ? "seat" : "stand";
  }
  // (round 2) the seat a seated pose goes on: the one they're on if it's a seat, else the nearest free seat in the
  // scene (a sofa's, loveseat's or armchair's before a dining chair), with the first way of sitting there their age
  // has; null if there's none
  function seatFor(i) {
    const a = act(i), r = simRec(i), ways = [...(isKid(a) ? [] : a.stage?.object_poses || []), ...usesOf(a)];
    const way = use => (r.seat && S.items[r.seat.item]?.use === use && ways.some(p => p[0] === r.stance && p[2] === use && !ALONG.has(p[0])) ? r.stance : "")
      || ways.find(p => p[2] === use && !ALONG.has(p[0]))?.[0];
    const fits = it => it && it.stage && !it.rec.hidden && ["sit", "dine"].includes(it.use) && way(it.use);
    if (r.seat && fits(S.items[r.seat.item])) return {item: r.seat.item, slot: r.seat.slot, pk: way(S.items[r.seat.item].use)};
    let best = null;
    S.items.forEach((it, k) => {
      if (!fits(it)) return;
      const p = it.rec.place, t = p.turn || 0, c = Math.cos(t), sn = Math.sin(t);
      it.slots.forEach((sl, n) => {
        // (round 2 review: a Sim lying along a sofa takes every seat on it, though they're recorded on the middle one)
        if (S.scene.sims.some((x, j) => j !== i && x.seat?.item === k && (x.seat.slot === n || ALONG.has(x.stance)))) return;
        const far = Math.hypot(p.x + c * sl[0] - sn * sl[1] - r.place.x, p.y + sn * sl[0] + c * sl[1] - r.place.y) + (it.use === "dine" ? 100 : 0);
        if (!best || far < best.far) best = {item: k, slot: n, pk: way(it.use), far};
      });
    });
    return best;
  }
  // the camera pose a Sim is in, while their pose is still as it put them (to show it chosen in Body pose)
  const camPoseNow = a => a?.camPose && a.sk && a.camPose.sig === JSON.stringify(a.sk.q) ? a.camPose.key : "";
  // (Part 7) a camera pose (or another from the old Poses list) chosen in Body pose: its first moment as the Sim's
  // own pose. (Round 2) with the seat or stance it was taken in: a seated one on a seat in the scene, if there's a
  // free one; standing and floor ones off furniture, a step in front of the seat they were on. One step of Undo.
  async function cameraPose(i, key, sel) {
    const a = act(i);
    if (sel) sel.selectedIndex = [...sel.options].findIndex(o => o.defaultSelected);
    if (!a?.sk || a.busy || simRec(i).locked || held()) return;
    busy("Getting the pose ready");
    let got;
    try { got = await api(moveQuery(a, `name=${encodeURIComponent(key)}&tick=0`)); } catch (e) { got = {error: e.message}; }
    busy("");
    if (!got?.studio) { S.err = couldnt("use that pose", got?.error || "the tracker didn't answer"); return sideAndTop(); }
    const sk = M.skeleton(got.studio);
    if (act(i) !== a || !a.sk || sk.q.length !== a.sk.q.length || simRec(i).locked) return sideAndTop();
    const rest = poseRest(sk), seat = rest === "seat" ? seatFor(i) : null;
    a.pins = null;
    const ok = await change(["s" + i], async () => {
      const r = simRec(i), stance = seat ? seat.pk : "";
      const same = r.stance === stance && (seat ? r.seat?.item === seat.item && r.seat?.slot === seat.slot : !r.seat);
      if (!same) {
        if (r.seat && !seat) offSeat(i);
        r.stance = stance; r.with = ""; r.seat = seat ? {item: seat.item, slot: seat.slot} : null; a.pending = null;
        if (seat) seatPlace(i, true);
        await refresh();
      }
      if (act(i) !== a || !a.sk || a.sk.q.length !== sk.q.length) return;
      // (on a seat, the hips where the seat's own way of sitting has them, so they sit on it)
      const rt = sk.at.root_trans;
      if (seat && rt !== undefined && a.start0?.t[rt]) sk.t[rt] = a.start0.t[rt].slice();
      a.sk.q = sk.q; a.sk.t = sk.t; delete a.sk.shut; r.hands = "";
      a.camPose = {key, sig: JSON.stringify(a.sk.q)};
    });
    if (!S.open || act(i) !== a) return;
    posed(a); draw(); sideAndTop();
    if (ok && rest === "seat" && !seat) toast("No free seat in the scene, so they're posed where they stand. Add one under On furniture.");
  }
  // (Part 7) On furniture, "Add one and put them on it": the piece added under where they stand, turned their way,
  // and the Sim on it in its first seat, all one step of Undo
  async function addAndSit(i, key, pk, model = "", then = null) {
    const r0 = simRec(i);
    if (!r0 || r0.locked) return sideAndTop();
    let ok = false;
    await change(["items", "s" + i], async () => {
      const it = await newItem(key, model, key === "plant" ? stationName(i, model) : "");   // (round 2: a crib in the style chosen)
      if (!it) return;
      const r = simRec(i), k = S.scene.items.length - 1, sl = it.slots?.[0];
      if (S.items[r.seat?.item]?.use === "tub") climbOut(r);   // (2022: looked for from in the water, there was no clear place, so a piano stood in it)
      upFrom(r);   // (1941: from a sunken hot tub, or the new piece went in under the floor with them)
      if (sl) {   // (its first seat where the Sim stands, so they stay put and face the same way)
        const t = (r.place.turn || 0) - (sl[3] || 0), c = Math.cos(t), sn = Math.sin(t);
        Object.assign(it.rec.place, {x: r.place.x - (c * sl[0] - sn * sl[1]), y: r.place.y - (sn * sl[0] + c * sl[1]), turn: t}); putUp(it.rec, r.place.z);
        makeRoom(i, it, sl, key === "diningchair" ? 1.4 : 0.4, key === "diningchair" && then ? 0.6 : 0.3);   // (a table may come in front of a dining chair; 1692: and is wider than it)
      }
      r.seat = {item: k, slot: 0}; r.stance = pk; r.with = ""; act(i).pending = null;
      seatPlace(i, true); moveOff(i);
      await refresh();
      if (then) await then();
      ok = true;
    });
    if (ok) { render(); fit(); } else sideAndTop();   // (a piece added: the view takes it in, as Add… does)
  }
  // (0.39) a timeline started from a game animation: up to eight of its moments (spread over it, a quarter of a second
  // apart at least) as each Sim's timeline poses, from the playhead on; the timeline then plays them smoothly.
  // (Part 7) for every Sim it's playing on, in one step of Undo
  async function moveToKeys() {
    const m = S.playing?.move;
    if (!m) return;
    const all = (m.all || [m.i]).filter(i => !simRec(i)?.locked).map(i => [i, act(i)]).map(([i, a]) => [i, a, moveFrames.get(m.cks?.get(i) ?? `${moveKey(a)}|${m.key}`)])
      .filter(([, a, got]) => a?.sk && typeof got?.ticks === "number");
    if (!all.length) return;
    stopPlay();
    const at0 = Math.round(S.time * 100) / 100;
    const plan = all.map(([i, a, got]) => {
      const ms = got.ticks, n = ms > 0 ? Math.max(2, Math.min(8, Math.floor(ms / 250) + 1)) : 1;   // (a still pose: one)
      return [i, a, ms, [...Array(n).keys()].map(j => n > 1 ? j * ms / (n - 1) : 0).filter(t => at0 + t / 1000 <= 60)];
    });
    const room = () => {   // (asked again when the poses are written: the timeline may have changed meanwhile)
      const keep = new Map();
      for (const [i, , ms, ticks] of plan) {
        const have = keysOf(i).filter(k => k.at < at0 - 0.05 || k.at > at0 + ms / 1000 + 0.05);
        if (have.length + ticks.length > 30) return [null, "A Sim can have up to 30 poses on the timeline."];
        keep.set(i, have);
      }
      const total = S.scene.sims.reduce((t, r, j) => t + (keep.has(j) ? keep.get(j).length : (r.keys || []).length), 0) + plan.reduce((t, p) => t + p[3].length, 0);
      if (total > 200) return [null, "A scene can have up to 200 poses on its timeline."];
      return [keep, ""];
    };
    { const [ok, why] = room(); if (!ok) return toast(why, true); }
    busy("Putting it on the timeline");
    const poses = new Map();
    try {
      for (const [i, a, , ticks] of plan) {
        const list = [];
        for (const t of ticks) {
          const r = await api(moveUrl(a, m.key, t));
          if (!r?.studio) throw new Error(r?.error || "the tracker didn't answer");
          list.push([t, M.skeleton(r.studio)]);
        }
        poses.set(i, list);
      }
    } catch (e) { busy(""); S.err = couldnt("put it on the timeline", e.message); return sideAndTop(); }
    busy("");
    if (plan.some(([i, a]) => act(i) !== a || !a.sk || poses.get(i).some(([, sk]) => sk.q.length !== a.sk.q.length))) return;
    const round = v => Math.round(v * 1e5) / 1e5;
    let why = "";
    const done = await change([...plan.map(([i]) => "s" + i), "bg"], () => {   // ("bg": the timeline's length comes back with Undo too)
      const [keep, no] = room();
      if (!keep) { why = no; return false; }
      for (const [i, , ms] of plan) {
        const r = simRec(i);
        r.keys = [...keep.get(i), ...poses.get(i).map(([t, sk]) => ({at: Math.round((at0 + t / 1000) * 100) / 100, q: sk.q.map(q => q.map(round)), t: sk.t.map(x => x.map(round)), place: {...r.place}}))].sort((x, y) => x.at - y.at);
        const end = at0 + ms / 1000;
        if (tl().len < end) tl().len = LENGTHS.find(x => x >= end) || 60;
      }
    });
    if (why) return toast(why, true);
    if (!done || !S.open) return;
    const opened = !S.anim;
    S.anim = true; S.time = at0; scrub(at0); timeBar(); sideAndTop();   // (shown at the playhead, in the first new pose)
    if (opened) onResize();
    const n = [...poses.values()].reduce((t, l) => t + l.length, 0);
    toast(n === 1 ? "Added a pose to the timeline." : `Added ${n} poses to the timeline.`);
  }
  // ---------------------------------------------------------------- (1.05, plan A) dance as the game does
  // The game's own dance choosers (gamedance.js decides each move; the clips come from studio_server's
  // game_dance_anim and game_dance_pair). Each selected Sim dances (a partner dance: the first selected leads the
  // second; a slap dance: everyone in step), each move faded into the next as the game does it when one clip runs
  // into the next (Part 2: 233 ms, a straight-line weight, centred on the end of the clip, so it starts 117 ms
  // before), fingers and bounce straight from the clips. Where a move ends somewhere else (a special's quarter turn
  // or its step to the next tile, a slap dance's turn, the slow dance's turn and step), the next move carries on from
  // there, as the game snaps the Sim to their new tile and facing: worked out from the clips themselves, the next
  // clip's start laid on the last one's end (a turn of 30 degrees or more, to the nearest eighth of a turn, or a
  // shift of a quarter of a tile or more; less is left to the fade). Stop plays the dance's own ending (Stop again
  // ends it at once); then the Sims fade back to where they stand. Nothing is saved but a partner's place.
  const GD = {clips: new Map(), mix: 0};   // (clips fetched, by Sim and name: the latest 80)
  const GD_SNAP = {turn: 30 * deg, step: 0.25};
  // (1.06 review) what a dancer's seed is made from: a second copy of one Sim gets one of its own (its count after the
  // first), so two copies don't dance in step; the first copy, and every Sim who's there once, keep the one they had
  const gdSeedKey = (a, all, key, mix) => { const n = all.filter(b => b.rec.guid === a.rec.guid).indexOf(a); return `${a.rec.guid}|${key}|${mix}${n > 0 ? "|" + n : ""}`; };
  const gdFam = () => GameDance.family(store.get("scGdFam", "rave")) || GameDance.FAMILIES[0];
  const gdMax = f => f.skill === "own" ? 3 : 10;
  // (phase 3.3) the dance skill setting: "save" (each Sim's own, the save's hidden dance skill, for the families that use
  // dance skill; the default) or one number for everyone, the override. The families with a skill of their own (fire,
  // poplocking) keep their number: the save's tokens for those aren't on the game's 0-3 scale as far as is known.
  const gdSetting = f => f.skill === "own" ? Math.max(0, Math.min(3, Math.round(+store.get("scGdOwn", 1) || 0)))
    : (v => v === null || v === "save" ? "save" : Math.max(0, Math.min(10, Math.round(+v || 0))))(store.get("scGdSkill", null));
  // a Sim's own dance skill from the save: 0 when they've never danced (no token), 5 when the save wasn't read for it
  const ownDance = a => { const h = a?.sim?.hidden; return h && typeof h === "object" ? Math.max(0, Math.min(10, Math.round(+h.dance || 0))) : 5; };
  const gdSkill = (f, a) => { const v = gdSetting(f); return v === "save" ? ownDance(a) : v; };
  // (phase 3.3, research E7) the game lays its tired face over a rave or couples rave when the Sim's Energy is under
  // 25 on its -100 to 100 scale (BHAV 0x2003, BCON 0x2005): taken from the Live link while the game plays them
  const GD_TIRED = new Set(["rave", "couples"]), TIRED_BELOW = 25;
  const LV = {got: null, at: 0, asking: null};
  const liveReading = () => {   // the Live link's reading (at most every 3 s), or null when the game isn't on a lot
    if (performance.now() - LV.at > 3000 && !LV.asking) {
      LV.asking = api("/api/live").then(r => { LV.got = r?.live || null; }).catch(() => { LV.got = null; }).finally(() => { LV.at = performance.now(); LV.asking = null; });
    }
    return LV.got;
  };
  const energyOf = a => { const lv = liveReading(), e = lv && lv.hood === S.scene.hood ? lv.sims?.[a.rec.guid]?.needs?.energy : undefined; return typeof e === "number" ? e : null; };
  const tiredFace = (face, a, f) => {
    const t = S.expressions?.tired, e = GD_TIRED.has(f.key) ? energyOf(a) : null;
    if (!t || e === null || e >= TIRED_BELOW) return face;
    const w = {...(face || {})};
    for (const [k, v] of Object.entries(t)) w[k] = (w[k] || 0) + v;
    return w;
  };
  // (each Sim's bone numbers for where a clip stands and which way it faces)
  const gdNums = a => { const n = k => (a.sk.at[k] !== undefined ? a.sk.num[a.sk.at[k]] : -1); return {root: n("root_trans") >= 0 ? n("root_trans") : n("pelvis"), l: n("l_thigh"), r: n("r_thigh")}; };
  // where a clip's root is at a frame (in the clip's own space) and which way it faces (the angle of the line from
  // the left thigh to the right: 0 when facing ahead)
  function gdRoot(r, at, nums) {
    const b = r.bonesAt(at), R = b[nums.root], L = b[nums.l], Rt = b[nums.r];
    return {x: R ? R.t[0] : 0, y: R ? R.t[1] : 0, th: L && Rt ? Math.atan2(Rt.t[1] - L.t[1], Rt.t[0] - L.t[0]) : 0};
  }
  const gdRun = (a, anim) => { const r = frameReader(anim), nums = gdNums(a); return {r, len: r.frames / r.fps * 1000, first: gdRoot(r, 0, nums), last: gdRoot(r, r.frames - 1, nums)}; };
  async function gdClip(a, name, mirror) {
    const k = `${moveKey(a)}|${name}|${mirror ? 1 : 0}`;
    if (!GD.clips.has(k)) {
      GD.clips.set(k, api(moveQuery(a, `game=1&name=${encodeURIComponent(name)}${mirror ? "&mirror=1" : ""}`)).then(got => {
        if (!got?.anim) throw new Error(got?.error || "the tracker didn't answer");
        return got.anim;
      }));
      while (GD.clips.size > 80) GD.clips.delete(GD.clips.keys().next().value);
    }
    try { return gdRun(a, await GD.clips.get(k)); } catch (e) { GD.clips.delete(k); throw e; }
  }
  async function gdPairClip(A, B, na, nb) {
    const k = `pair|${ageCode(A)}${sexOf(A)}|${ageCode(B)}${sexOf(B)}|${na}|${nb}`;
    if (!GD.clips.has(k)) {
      GD.clips.set(k, api(`/api/studio/gamedancepair.json?${new URLSearchParams({a: na, b: nb, aa: ageCode(A), sa: sexOf(A), ab: ageCode(B), sb: sexOf(B)})}`).then(got => {
        if (!got?.a || !got?.b) throw new Error(got?.error || "the tracker didn't answer");
        return got;
      }));
      while (GD.clips.size > 80) GD.clips.delete(GD.clips.keys().next().value);
    }
    try { const got = await GD.clips.get(k); return {runs: [gdRun(A, got.a), gdRun(B, got.b)], dist: got.dist}; } catch (e) { GD.clips.delete(k); throw e; }
  }
  // a clip's bones carried to where the dance has taken the Sim (T: a turn about their up direction and a shift, in
  // their own space)
  function gdPlaced(bones, T) {
    if (!T.yaw && !T.x && !T.y) return bones;
    const q = M.axisQ([0, 0, 1], T.yaw), out = [];
    bones.forEach((b, n) => { if (b) { const t = M.qrot(q, b.t); out[n] = {q: M.qmul(q, b.q), t: [t[0] + T.x, t[1] + T.y, t[2]]}; } });
    return out;
  }
  // the next clip laid on where the last one ended (see above): T for the next clip, from the last one's T. The turn
  // is the last clip's own, start to end (the stance differs from pose to pose, so a hip line is only compared
  // within one clip); the place is the next clip's start root laid on the last one's end.
  function gdSnap(T, prev, start) {
    const end = prev.last;
    let rel = M.wrap(end.th - prev.first.th);
    rel = Math.abs(rel) >= GD_SNAP.turn ? Math.round(rel / (Math.PI / 4)) * Math.PI / 4 : 0;
    const c0 = Math.cos(T.yaw), s0 = Math.sin(T.yaw), pe = [c0 * end.x - s0 * end.y + T.x, s0 * end.x + c0 * end.y + T.y];
    const yaw = M.wrap(T.yaw + rel), c = Math.cos(yaw), s = Math.sin(yaw), rs = [c * start.x - s * start.y, s * start.x + c * start.y];
    if (!rel && Math.hypot(pe[0] - rs[0] - T.x, pe[1] - rs[1] - T.y) < GD_SNAP.step) return T;
    return {yaw, x: pe[0] - rs[0], y: pe[1] - rs[1]};
  }
  // where a dancing Sim is in the room and which way they face (radians, 0 along x), as their move ends
  function gdWhere(u, k) {
    const a = u.who[k], seg = u.segs[u.segs.length - 1], run = seg?.runs[k], p = a.rec.place, T = run?.T || {yaw: 0, x: 0, y: 0};
    const e = run ? run.last : {x: 0, y: 0, th: 0}, c0 = Math.cos(T.yaw), s0 = Math.sin(T.yaw);
    const lx = c0 * e.x - s0 * e.y + T.x, ly = s0 * e.x + c0 * e.y + T.y, c = Math.cos(p.turn || 0), s = Math.sin(p.turn || 0);
    return {x: p.x + c * lx - s * ly, y: p.y + s * lx + c * ly, face: (p.turn || 0) + T.yaw + Math.PI / 2};   // (facing as the game has the Sim: snapped)
  }
  // what a solo rave's specials see (gamedance.js ctx): the other Sims dancing the same dance within 2 tiles (the
  // game counts tiles: here the larger of the two room distances, rounded), by direction clockwise from ahead
  function gdCtx(u, units) {
    const me = gdWhere(u, 0), around = Array(8).fill(0), tile = d => Math.max(Math.abs(d[0]), Math.abs(d[1]));
    for (const v of units) {
      if (v === u || v.fam.key !== u.fam.key) continue;
      v.who.forEach((_, k) => {
        const o = gdWhere(v, k), d = [o.x - me.x, o.y - me.y];
        if (tile(d) >= 2.5 || Math.hypot(...d) < 1e-3) return;
        around[((Math.round(-M.wrap(Math.atan2(d[1], d[0]) - me.face) / (Math.PI / 4)) % 8) + 8) % 8]++;
      });
    }
    const side = s => { const x = me.x + Math.cos(me.face - s * Math.PI / 2), y = me.y + Math.sin(me.face - s * Math.PI / 2);   // (the tile a step goes to: free of every Sim)
      return S.actors.some(b => b !== u.who[0] && b.rec?.place && Math.hypot(b.rec.place.x - x, b.rec.place.y - y) < 0.6); };
    const turn = ((me.face % (Math.PI / 2)) + Math.PI / 2) % (Math.PI / 2);
    return {around, cardinal: Math.min(turn, Math.PI / 2 - turn) < 6 * deg, blockedRight: side(1), blockedLeft: side(-1), outgoing: u.who[0].sim?.personality?.outgoing ?? null};
  }
  // the next move of a unit (gamedance.js), its queue first; null when the dance is over
  function gdPick(u, units) {
    if (u.queue.length) { u.marks = null; return u.queue.shift(); }
    if (u.done) return null;
    if (u.stopping) { u.done = true; return null; }
    u.marks = u.chs.map(c => c.mark?.());   // (each chooser's state before this pick: Stop drops it and ends from here)
    const mv = u.kind === "group" ? u.chs.map(c => c.next()) : u.chs[0].next(u.fam.key === "rave" ? gdCtx(u, units) : null);
    if (!mv || (Array.isArray(mv) && mv.some(m => !m))) { u.stopping = true; u.queue = gdEnd(u); return gdPick(u, units); }
    if ([mv].flat().some(m => m.ends)) u.done = true;
    return mv;
  }
  const gdEnd = (u, marks = null) => u.kind === "group" ? (e => (e[0]?.length ? e[0].map((_, j) => e.map(x => x[j] || x[0])) : []))(u.chs.map((c, j) => c.end(marks?.[j])))
    : u.chs[0].end(marks?.[0]);
  // a move's clips for each of the unit's Sims, ready to play: {len, runs: [{r, len, first, last}]}
  async function gdLoad(u, mv) {
    if (u.kind === "pair") { const got = await gdPairClip(u.who[0], u.who[1], mv.a, mv.b); return {runs: got.runs, len: Math.max(...got.runs.map(x => x.len)), mv}; }
    const ms = u.kind === "group" ? mv : [mv], runs = await Promise.all(u.who.map((a, k) => gdClip(a, ms[k].a, ms[k].mirror)));
    return {runs, len: Math.max(...runs.map(x => x.len)), mv};   // (a group in step: the longest sets the pace, the rest hold)
  }
  function gdQueueNext(u, units, me) {
    const mv = gdPick(u, units);
    if (!mv) { u.next = null; return; }
    const p = u.next = {mv, ready: null, err: null};
    gdLoad(u, mv).then(x => { p.ready = x; }).catch(e => { p.err = e; if (S.playing === me && u.next === p) { u.done = true; u.next = null; S.err = couldnt("play that dance", e.message || "the tracker didn't answer"); sideAndTop(); } });
  }
  async function gameDance() {
    const f = gdFam(), si = selSims(), ok = si.filter(i => { const a = act(i); return a?.sk && a.slot !== undefined && a.sim && !isPet(a) && !isKid(a) && grown(ageCode(a)) && !a.rec.locked && !a.busy; });
    const no = msg => { toast(msg, true); sideAndTop(); };
    if (!ok.length) return no("Select a teen or older to dance.");
    const sat = ok.filter(i => seated(act(i)));
    if (sat.length && sat.every(i => simRec(i).seat)) {   // (as the Moves list does)
      standFirst(sat, "dances are done standing", () => gameDance());
      return sideAndTop();
    }
    if (sat.length) return no("Stand them up to dance: they're seated or in a couple pose.");
    if (ok.some(i => copiedMoves(simRec(i)).length)) return no("A Sim has a movement copied from a video, which would play instead: remove it to dance.");
    if (f.pair && ok.length !== 2) return no(`${f.label} is for two Sims: select two, the first to lead.`);
    if (f.same && ageCode(act(ok[0])) !== ageCode(act(ok[1]))) return no("The classic dance is for two Sims of the same age, as in the game.");
    clearTimeout(moveTimer); ++moveReq;
    const from = new Map(ok.map(i => [act(i), shownBones(act(i))])), spots = spotsOf(ok.map(act));
    stopPlay();
    const mix = ++GD.mix;
    liveReading();   // (asked now, so the first moves already know who's tired)
    // (phase 3.3) each Sim at their own skill (a couple at the lead's, who chooses the moves)
    const mk = (a, extra = {}) => f.make({seed: GameDance.seedOf(gdSeedKey(a, ok.map(act), f.key, mix)), skill: gdSkill(f, a), personality: a.sim?.personality || null, isChild: ageCode(a) === 1, ...extra});
    let units;
    if (f.pair) {
      const [i, j] = ok, A = act(i), B = act(j);
      // (the second Sim faces the first the game's social distance away, sized to the two, as the partner dances
      // start: kept, with Undo; the first move is fetched first, which gives the distance)
      const ch = mk(A), m0 = ch.first()[0] || null;
      let dd = 0.7;
      if (m0) {
        busy(`Getting ${A.sim.first} and ${B.sim.first} ready`);
        try { dd = (await gdPairClip(A, B, m0.a, m0.b)).dist; } catch (e) { busy(""); return no(couldnt("play that dance", e.message || "the tracker didn't answer")); }
        busy("");
      }
      // (1.06 review) the scene can change while the first move loads (an Undo takes away a Sim before these two, so
      // their places in the list move): the same two, as playPair checks, or nobody is moved
      if (act(i) !== A || act(j) !== B || !S.open) return sideAndTop();
      const pa = simRec(i).place, t = pa.turn || 0;
      if (typeof dd !== "number") dd = 0.7;
      await change(["s" + j], () => { simRec(j).seat = null; Object.assign(simRec(j).place, {x: pa.x - dd * Math.sin(t), y: pa.y + dd * Math.cos(t), turn: M.wrap(t + Math.PI)}); putUp(simRec(j), pa.z); });
      if (act(i) !== A || act(j) !== B || !S.open) return;
      unmoved(from, spots);   // (the partner brought to face the lead)
      render();
      units = [{fam: f, kind: "pair", who: [A, B], chs: [ch]}];
    } else if (f.key === "slap") {
      const group = GameDance.seedOf(`slap|${mix}|${ok.map(i => simRec(i).guid).join(",")}`);
      units = [{fam: f, kind: "group", who: ok.map(act), chs: ok.map(i => mk(act(i), {group}))}];
    } else units = ok.map(i => ({fam: f, kind: "solo", who: [act(i)], chs: [mk(act(i))]}));
    for (const u of units) { u.segs = []; u.queue = [...(u.kind === "group" ? (e => e[0].map((_, j) => e.map(x => x[j] || x[0])))(u.chs.map(c => c.first())) : u.chs[0].first())]; u.done = false; u.stopping = false; u.next = null; }
    const who = units.flatMap(u => u.who), t0 = performance.now();
    const me = S.playing = {who, raf: 0, gd: {units, fam: f}, loopMs: 0};
    for (const u of units) gdQueueNext(u, units, me);
    place(); sideAndTop();
    const tick = now => {
      if (S.playing !== me || !S.open || !S.view) return;
      const ms = now - t0;
      let live = 0;
      for (const u of units) {
        // the next move starts as this one is about to end (centred on its end), or as soon as it's ready
        const cur = u.segs[u.segs.length - 1], n = u.next;
        if (n?.ready) {
          const F = cur ? Math.min(M.fadeMs(cur.len), M.fadeMs(n.ready.len)) : M.fadeMs(n.ready.len), due = cur ? cur.t0 + cur.len - F / 2 : 0;
          if (ms >= due) {
            const runs = n.ready.runs.map((x, k) => { const was = cur?.runs[k]; return {...x, T: was ? gdSnap(was.T, was, x.first) : {yaw: 0, x: 0, y: 0}}; });
            u.segs.push({t0: cur && ms - due < 50 ? due : ms, len: n.ready.len, F, runs, mv: n.mv});   // (late: from now, the last move held meanwhile)
            if (u.segs.length > 3) u.segs.shift();
            gdQueueNext(u, units, me);
          }
        }
        const last = u.segs[u.segs.length - 1];
        if (u.next || (last && ms < last.t0 + last.len)) live++;
        u.who.forEach((a, k) => {
          if (a.slot === undefined) return;
          let s = u.segs.length - 1;
          while (s > 0 && u.segs[s].t0 > ms) s--;
          const seg = u.segs[s];
          let bones = null, face = null;
          if (seg) {
            const run = seg.runs[k], at = Math.min(Math.max(0, ms - seg.t0) * run.r.fps / 1000, run.r.frames - 1);
            bones = gdPlaced(run.r.bonesAt(at), run.T); face = run.r.faceAt(at);
            const w = (ms - seg.t0) / seg.F;
            if (w < 1) {
              const pr = s > 0 ? u.segs[s - 1] : null, prun = pr?.runs[k];
              const fromB = prun ? gdPlaced(prun.r.bonesAt(Math.min(Math.max(0, ms - pr.t0) * prun.r.fps / 1000, prun.r.frames - 1)), prun.T) : (s === 0 && u.segs.length <= 1 ? from.get(a) : null);
              if (fromB) bones = M.fadePose(fromB, bones, w, run.r.tree);
            }
          } else bones = from.get(a);   // (the first move still on its way: as they stood)
          if (!bones) return;
          face = tiredFace(face, a, f);
          if (face) S.view.express(face, a.slot);
          S.view.poseActor(a.slot, bones);
          a.shown = {bones, face};
        });
      }
      const c = cam();
      if (!S.gameFront || me.rec) S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan);
      if (!live) { stopPlay(true); sideAndTop(); return; }   // (the dance is over: back to where they stand)
      me.raf = requestAnimationFrame(tick);
    };
    me.raf = requestAnimationFrame(tick);
    const shyOnes = units.filter(u => u.kind === "solo" && u.chs[0].shy).map(u => u.who[0].sim?.first || "This Sim");
    if (shyOnes.length) toast(`${shyOnes.join(" and ")} ${shyOnes.length > 1 ? "are" : "is"} shy, so ${shyOnes.length > 1 ? "they dance" : "dances"} only the shy moves, as in the game.`);
  }
  // Stop: the dance's own ending after the move playing (the one waiting is dropped); pressed again, at once
  function gameDanceStop() {
    const g = S.playing?.gd;
    if (!g) return;
    if (g.stopping) { stopPlay(true); return sideAndTop(); }
    g.stopping = true;
    // (the move waiting is dropped: the ending is chosen from the state before it was picked, not after)
    for (const u of g.units) { if (u.done) continue; u.stopping = true; u.queue = gdEnd(u, u.next ? u.marks : null); gdQueueNext(u, g.units, S.playing); }
    sideAndTop();
  }
  function gdHtml(a) {
    const f = gdFam(), g = S.playing?.gd, dis = a.rec.locked || a.busy || (S.playing && !g);
    const set = f.skill ? gdSetting(f) : null, own = f.skill === "own";
    const skill = f.skill ? `<label class="sc-field"><span>${own ? "Skill at this dance" : "Dance skill"}</span><select id="scGdSkill" title="${own ? "This dance's own skill, 0 to 3" : "Each Sim's own from the save, or one for everyone"}"${dis ? " disabled" : ""}>`
      + (own ? "" : `<option value="save"${set === "save" ? " selected" : ""}>Each Sim's own, from the save</option>`)
      + [...Array(gdMax(f) + 1).keys()].map(v => `<option value="${v}"${v === set ? " selected" : ""}>${own ? v : v + " for everyone"}</option>`).join("") + `</select></label>` : "";
    const why = (f.pair ? "Select two Sims: the first leads." : f.key === "slap" ? "Everyone selected dances in step." : f.key === "rave" ? "Dancers near each other turn and step as in the game." : "Each selected Sim dances.")
      + (GD_TIRED.has(f.key) ? " A Sim whose Energy is under 25 in the game looks tired." : "");
    return `<details class="sc-more" data-sc-fold="gamedance"${(store.get("scFolds", {}).gamedance ?? true) ? " open" : ""}><summary>Dance as the game does</summary>`
      + `<label class="sc-field"><span>Dance</span><select id="scGdFam"${dis ? " disabled" : ""}>${GameDance.FAMILIES.map(x => `<option value="${x.key}"${x.key === f.key ? " selected" : ""}>${esc(x.label)}</option>`).join("")}</select></label>`
      + skill
      + `<div class="sc-tools"><button type="button" class="btn small primary" id="scGdGo"${dis ? " disabled" : ""} title="The game's own moves, chosen as the game chooses them">Dance</button>`
      + `<button type="button" class="btn small" id="scGdStop"${g ? "" : " disabled"} title="${g?.stopping ? "Stop at once" : "Finish with the dance's own ending"}">${g?.stopping ? "Stop now" : "Stop"}</button></div>`
      + `<p class="hint">${why}</p></details>`;
  }

  // (0.40) Our own dances, not the game's (dances.js; made again in 8.47): each a run of beats, every beat the whole body, scaled to the Sim.
  // Choosing one puts its beats on the timeline from the playhead, as timeline poses to change by hand, and plays it.
  const OUR_DANCES = StudioDances.LIST;
  function chooseOurDance(si, kind) {   // (as the game's are chosen: arrowing past one doesn't put it on the timeline)
    clearTimeout(moveTimer);
    const req = ++moveReq;
    busy("");
    moveTimer = setTimeout(() => { if (req === moveReq) ourDance(si, kind); }, 250);
  }
  // one Sim's poses for one of our dances, from the playhead: [poses, the times], or a reason they can't
  function ourPoses(i, kind, at0) {
    const a = act(i), r = simRec(i), d = OUR_DANCES.find(x => x[0] === kind);
    if (!a?.sk || !d || isPet(a) || r.locked || a.busy) return "";
    if (seated(a)) return `Stand ${who(i)} up to dance: they're seated or in a couple pose.`;
    if (copiedMoves(r).length) return `${who(i)} has a movement copied from a video, which would play instead: remove it to dance.`;
    const beats = StudioDances.beats(kind);
    let t = at0;
    const ats = beats.map(b => { const was = Math.round(t * 100) / 100; t += b.s; return was; }), end = Math.round((at0 + StudioDances.length(beats)) * 100) / 100;
    if (end > 60) return "Start earlier on the timeline so the dance fits in the 60 seconds.";
    const poses = beats.map(b => { const sk = StudioDances.pose(M, a.sk, b); if (sk) limit({...a, sk}); return sk; });
    return poses.every(Boolean) ? {poses, ats, end, flow: beats.map(b => !!b.flow), head: true} : "";
  }
  // (Part 7) every Sim selected who can dance it: the same beats from the same moment, in one step of Undo
  async function ourDance(si, kind) {
    const d = OUR_DANCES.find(x => x[0] === kind), list = Array.isArray(si) ? si : [si];
    if (!d) return;
    const no = msg => { toast(msg, true); sideAndTop(); };   // (the list drawn again, so the same dance can be chosen again)
    stopPlay();
    const at0 = Math.round(S.time * 100) / 100;
    const made = list.map(i => [i, ourPoses(i, kind, at0)]), go = made.filter(([, m]) => typeof m === "object");
    const why0 = made.map(([, m]) => m).find(m => typeof m === "string" && m);
    if (!go.length) return why0 ? no(why0) : undefined;
    const round = v => Math.round(v * 1e5) / 1e5;
    let why = "";
    // (nothing else on the timeline: it's made as long as the dance, so the dance goes round without a wait)
    const alone = at0 < 0.05 && !S.scene.music && S.scene.sims.every((x, j) => !x.sound && !x.motion && !(x.more || []).length && (go.some(([i]) => i === j) || !(x.keys || []).length));
    const done = await change([...go.map(([i]) => "s" + i), "bg"], () => {
      const keep = new Map();
      for (const [i, m] of go) {
        const have = keysOf(i).filter(x => x.at < at0 - 0.05 || x.at >= m.end - 0.01);   // (what was in its span makes way for it)
        if (have.length + m.poses.length > 30) { why = "A Sim can have up to 30 poses on the timeline."; return false; }
        keep.set(i, have);
      }
      if (S.scene.sims.reduce((t, x, j) => t + (keep.has(j) ? keep.get(j).length : (x.keys || []).length), 0) + go.reduce((t, [, m]) => t + m.poses.length, 0) > 200) { why = "A scene can have up to 200 poses on its timeline."; return false; }
      for (const [i, m] of go) {
        const r = simRec(i);
        if (m.head) r.look = "";   // (a head turned by the dance no longer looks at anything)
        r.keys = [...keep.get(i), ...m.poses.map((sk, j) => ({at: m.ats[j], q: sk.q.map(q => q.map(round)), t: sk.t.map(x => x.map(round)), place: {...r.place}, ...(m.flow[j] ? {flow: true} : {})}))].sort((x, y) => x.at - y.at);
        if (tl().len < m.end || alone) tl().len = LENGTHS.find(x => x >= m.end - 0.01) || 60;
      }
    });
    if (why) return no(why);
    if (!done || !S.open) return sideAndTop();
    const opened = !S.anim;
    S.anim = true; S.time = at0; scrub(at0); timeBar(); sideAndTop();
    if (opened) onResize();
    const n = go[0][1].poses.length;
    toast(go.length > 1 ? `${d[1]} is on the timeline for ${go.map(([i]) => who(i)).join(" and ")}, ${n} poses each.` : `${d[1]} is on the timeline as ${n} poses.`);
    if (why0) toast(why0, true);
    playTimeline();
  }
  // (Part 7) the Moves tab: Dances (first) and Other moves, a Find box and one list; a choice plays on every Sim
  // selected who can, in step
  const MOVE_TABS = [["dances", "Dances"], ["moves", "Other moves"]];
  function movesHtml(si) {
    const able = si.filter(i => { const a = act(i); return a?.sim && a.stage && !isPet(a) && !isKid(a); }), a = act(able[0]);
    if (!a) return "";
    const list = movesOf(a);
    if (!list) return loadingHtml("Reading the game's dances and moves");
    if (list.error) return `<p class="hint">Couldn't list the game's dances and moves: ${esc(lc(list.error).replace(/\.$/, ""))}. Try again in a moment.</p>`;
    const tab = MOVE_TABS.some(x => x[0] === S.moveTab) ? S.moveTab : "dances", find = S.moveFind.trim().toLowerCase();
    const ours = tab === "dances" ? OUR_DANCES.map(([k, t]) => ["ours:" + k, "dances", "Made in Studio", t]) : [];
    const shown = [...list, ...ours].filter(x => x[1] === tab && (!find || (x[2] + " " + x[3]).toLowerCase().includes(find)));
    const groups = [...new Set(shown.map(x => x[2]))];
    const playing = S.playing?.move, mine = playing && able.some(i => (playing.all || [playing.i]).includes(i));
    const can = movers(able).length, several = able.length > 1;
    const dis = !can || (S.playing && !playing && !S.playing.gd);
    return (a.rec.seat && !several ? seatPlayHtml(a) : "") + `<div class="sc-seg" role="group" aria-label="Dances and moves">${MOVE_TABS.map(([k, t]) => `<button type="button" class="chip-btn${tab === k ? " on" : ""}" id="scMoveTab-${k}" data-sc-movetab="${k}" aria-pressed="${tab === k}">${t}</button>`).join("")}</div>`
      + (tab === "dances" ? gdHtml(a) : "")
      + `<label class="sc-field"><span class="sr">Find</span><input type="search" id="scMoveFind" placeholder="${tab === "dances" ? "Find a dance" : "Find a move"}" value="${esc(S.moveFind)}" aria-label="${tab === "dances" ? "Find a dance" : "Find a move"}"></label>`
      + (shown.length ? `<select id="scMove" size="8" aria-label="${tab === "dances" ? "Dances" : "Other moves"}"${dis ? " disabled" : ""}>`
        + groups.map(g => `<optgroup label="${esc(g)}">${shown.filter(x => x[2] === g).map(x => `<option value="${esc(x[0])}"${playing?.key === x[0] ? " selected" : ""}>${esc(x[3])}</option>`).join("")}</optgroup>`).join("") + `</select>`
        : `<p class="hint">Nothing here matches.</p>`)
      + (several ? `<p class="hint">Everyone selected ${tab === "dances" ? "dances" : "moves"}, in step.</p>` : "")
      + `<div class="sc-tools"><button type="button" class="btn small" id="scMovePlay" title="Plays the one chosen; so do Enter and a double-click"${dis || !shown.length ? " disabled" : ""}>Play</button>`
      + `<button type="button" class="btn small" id="scMoveStop"${playing || S.playing?.gd ? "" : " disabled"}>Stop</button>`
      + `<button type="button" class="btn small primary" id="scMoveHold"${mine ? "" : " disabled"} title="Keep the pose they're in now, to change by hand">Hold this moment</button>`
      + `<button type="button" class="btn small" id="scMoveKeys" title="Its poses as timeline poses, from the current time on"${mine ? "" : " disabled"}>Put it on the timeline</button></div>`
      + (several ? "" : `<p class="hint">The game's own animations, and any in your Downloads; Play, Enter or a double-click plays one.</p>`);
  }


  // ---------------------------------------------------------------- own animations (step 6, E4)
  // Each Sim can have poses at points on a timeline (rec.keys: [{at: seconds, q, t: their skeleton's turns and
  // places, place}]); Scene moves smoothly between them (each bone turned the shorter way round, eased in and out of
  // every pose), once or round and round. A Sim with no poses on the timeline stays as posed. While it plays, Sims
  // can look alive (G13): breathing in their chest and blinking now and then (ours: the game's "kBlinkOnTime" and
  // "kBlinkOffTime", read at Code.c:1177375, turned out to be its interface's flashing, kBlinkOnTime=500 in the
  // UI package, not Sims' eyes; the game blinks with its face animations, "Natural, blinking" and so on).
  // Sound (step 9): one sound for each Sim on the timeline, from the game's own (voices, music, effects) or the
  // player's (a file or the microphone), with lip sync from how loud it is and where its sound sits (ours)
  const SND = {ctx: null, bufs: new Map(), sizes: new Map(), sets: null, own: null, hear: null, hearN: 0, rec: null};
  const SOUND_KEEP = 24e6;   // (decoded sounds kept: about 24 million samples, 96 MB, a few minutes of music)
  const audioCtx = () => (SND.ctx ||= new (window.AudioContext || window.webkitAudioContext)());
  const soundUrl = src => src.startsWith("own:") ? `/api/studio/mysound?id=${src.slice(4)}`
    : src.startsWith("radio:") ? `/api/studio/radiosong?id=${src.slice(6)}`   // (Phase 5, P9: a song on the game's radio)
    : src.startsWith("voice:") ? (([, code, mood, secs, seed]) => `/api/studio/voicerun.wav?code=${code}&mood=${mood}&secs=${secs}&seed=${seed}`)(src.split(":"))
    : `/api/studio/sound/${src.split(":")[1]}/${src.split(":")[2]}.wav`;
  const SOUND_GROUPS = [["voice", "Voices"], ["music", "Music and radio"], ["sfx", "Sound effects"], ["other", "Other sounds"]];
  function soundBuf(src) {
    if (SND.bufs.has(src)) return SND.bufs.get(src);
    const p = (async () => {
      let r;
      try { r = await apiRaw(soundUrl(src)); }   // (D14)
      catch (e) { throw new Error(String(e.message).replace(/^The tracker isn't answering.*$/, "the tracker isn't answering").replace(/^Couldn't play that sound: /, "").replace(/\. Try again\.$|\.$/, "")); }
      try { return await audioCtx().decodeAudioData(await r.arrayBuffer()); }
      catch { throw new Error("this window can't play that kind of sound"); }
    })();
    SND.bufs.set(src, p);
    p.then(buf => {
      SND.sizes.set(src, buf.length * buf.numberOfChannels);
      let total = [...SND.sizes.values()].reduce((x, y) => x + y, 0);
      for (const k of [...SND.sizes.keys()]) {   // (the oldest go first; the one just made stays)
        if (total <= SOUND_KEEP || k === src) continue;
        total -= SND.sizes.get(k); SND.sizes.delete(k); SND.bufs.delete(k);
      }
    }, () => { SND.bufs.delete(src); SND.sizes.delete(src); });
    return p;
  }
  // hearing one sound on its own (the picker's Play, the Sound section's Hear it); a second click stops it
  // (8.35: the button reads Stop, and is pressed, while it sounds)
  function hearing(btn, on) {
    if (!btn) return;
    btn.classList.toggle("on", on); btn.setAttribute("aria-pressed", on);
    if (on && !("was" in btn.dataset)) { btn.dataset.was = btn.textContent; btn.textContent = "Stop"; }
    else if (!on && "was" in btn.dataset) { btn.textContent = btn.dataset.was; delete btn.dataset.was; }
  }
  async function hear(src, btn) {
    const was = SND.hear, n = ++SND.hearN; SND.hear = null;
    if (was) { try { was.node.stop(); } catch {} hearing(was.btn, false); if (was.src === src && was.btn === btn) return; }
    const ctx = audioCtx(); ctx.resume?.();
    let buf;
    try { buf = await soundBuf(src); } catch (e) { return n === SND.hearN && toast(couldnt("play that sound", e.message), true); }
    if (n !== SND.hearN || !S.open) return;   // (another was asked for meanwhile, or Scene closed)
    const node = ctx.createBufferSource(); node.buffer = buf; node.connect(ctx.destination);
    const me = SND.hear = {src, btn, node};
    hearing(btn, true);
    node.onended = () => { if (SND.hear === me) { SND.hear = null; hearing(btn, false); } };
    node.start();
  }
  function hush() { SND.hearN++; const was = SND.hear; SND.hear = null; if (was) { try { was.node.stop(); } catch {} hearing(was.btn, false); } }
  // everything the picker started: the sound being heard, and a recording (thrown away, never saved unasked)
  function soundStop() { hush(); const r = SND.rec; if (r) { r.keep = false; try { r.stop(); } catch {} } }
  // the sounds of the Sims playing on the timeline, from this moment (again at each turn of the loop)
  function soundsFrom(me, at) {
    soundsOff(me);
    const ctx = SND.ctx, len = tl().len;
    if (!ctx || !me.bufs) return;
    for (const a of me.who) {
      const s = a.rec.sound, buf = s && me.bufs.get(s.src);
      if (!buf) continue;
      const off = at - s.at;
      if (off >= buf.duration || s.at >= len) continue;
      const node = ctx.createBufferSource(); node.buffer = buf;
      const out = node;
      if (s.lips && !isPet(a)) me.lips.set(a, lipTrack(buf));   // (1.05: worked out before it plays)
      out.connect(ctx.destination);
      if (me.dest) out.connect(me.dest);
      const when = ctx.currentTime + Math.max(0, -off);
      node.start(when, Math.max(0, off));
      node.stop(ctx.currentTime + (len - at));   // (the end of the timeline cuts it off)
      me.nodes.unshift(node);
    }
    // (0.47) the whole scene's music, under the Sims' own sounds
    const mu = S.scene.music, mbuf = mu && me.bufs.get(mu.src), moff = mu ? at - mu.at : 0;
    if (mbuf && moff < mbuf.duration && mu.at < len) {
      const node = ctx.createBufferSource(), gain = ctx.createGain(); node.buffer = mbuf;
      gain.gain.value = mu.vol ?? 0.8; node.connect(gain); gain.connect(ctx.destination);
      if (me.dest) gain.connect(me.dest);
      node.start(ctx.currentTime + Math.max(0, -moff), Math.max(0, moff));
      node.stop(ctx.currentTime + (len - at));
      me.nodes.unshift(node); me.nodes.push(gain);
    }
  }
  function soundsOff(me) {
    for (const n of me.nodes || []) {
      try { n.stop?.(); } catch {}
      try { n.disconnect(); } catch {}
    }
    me.nodes = []; me.lips?.clear();
  }
  // lip sync (ours): the jaw opens with how loud the voice is; bright sounds (ee, s) widen the mouth, dark ones
  // (oo, o) round it. (1.05, plan A) Worked out from the whole sound before it plays, 60 steps a second, as the
  // page's live reading did it (a 1,024-sample window, its loudness, and the level of 200-900 Hz against 1.8-5 kHz,
  // smoothed as the browser's analyser smooths), so a Sim mouths a sound the same way every time it plays or is
  // recorded, whatever the frame rate; read live, it differed with each run.
  const LIP_FPS = 60, LIP_N = 1024;
  const lipCache = new WeakMap();
  function lipTrack(buf) {
    if (lipCache.has(buf)) return lipCache.get(buf);
    const sr = buf.sampleRate, len = buf.length, mono = new Float32Array(len);
    for (let c = 0; c < buf.numberOfChannels; c++) { const d = buf.getChannelData(c); for (let i = 0; i < len; i++) mono[i] += d[i] / buf.numberOfChannels; }
    const frames = Math.ceil(buf.duration * LIP_FPS), open = new Float32Array(frames), wide = new Float32Array(frames);
    const win = Float32Array.from({length: LIP_N}, (_, i) => 0.42 - 0.5 * Math.cos(2 * Math.PI * i / LIP_N) + 0.08 * Math.cos(4 * Math.PI * i / LIP_N));   // (Blackman, as the analyser's)
    const re = new Float32Array(LIP_N), im = new Float32Array(LIP_N), mag = new Float32Array(LIP_N / 2), hz = sr / LIP_N;
    const bits = Math.log2(LIP_N), rev = Uint16Array.from({length: LIP_N}, (_, i) => { let r = 0; for (let b = 0; b < bits; b++) r |= ((i >> b) & 1) << (bits - 1 - b); return r; });
    const fft = () => {
      for (let i = 0; i < LIP_N; i++) { const j = rev[i]; if (j > i) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; } }
      for (let size = 2; size <= LIP_N; size *= 2) {
        const half = size / 2, step = -2 * Math.PI / size;
        for (let s = 0; s < LIP_N; s += size) for (let k = 0; k < half; k++) {
          const c = Math.cos(step * k), sn = Math.sin(step * k), a = s + k, b = a + half;
          const tr = re[b] * c - im[b] * sn, ti = re[b] * sn + im[b] * c;
          re[b] = re[a] - tr; im[b] = im[a] - ti; re[a] += tr; im[a] += ti;
        }
      }
    };
    const band = (lo, hi) => { let t = 0, n = 0; for (let k = Math.floor(lo / hz); k < Math.min(mag.length, hi / hz); k++) { t += Math.max(0, Math.min(255, Math.floor(255 / 70 * (20 * Math.log10(mag[k] + 1e-12) + 100)))); n++; } return n ? t / n : 0; };
    let o = 0, w = 0;
    for (let f = 0; f < frames; f++) {
      const end = Math.min(len, Math.round((f + 1) * sr / LIP_FPS)), start = end - LIP_N;
      let sum = 0;
      for (let i = 0; i < LIP_N; i++) { const v = start + i >= 0 ? mono[start + i] : 0; sum += v * v; re[i] = v * win[i]; im[i] = 0; }
      fft();
      for (let k = 0; k < mag.length; k++) mag[k] = 0.3 * mag[k] + 0.7 * Math.hypot(re[k], im[k]) / LIP_N;
      const db = 10 * Math.log10(sum / LIP_N + 1e-10), op = Math.max(0, Math.min(1, (db + 48) / 30));
      const lo = band(200, 900), hi = band(1800, 5000), wd = op > 0.05 ? Math.max(-1, Math.min(1, (hi - lo * 0.55) / 60)) : 0;
      o += (op - o) * (op > o ? 0.6 : 0.35);   // (opens quickly, closes a little slower)
      w += (wd - w) * 0.3;
      open[f] = o; wide[f] = w;
    }
    const got = {open, wide};
    lipCache.set(buf, got);
    return got;
  }
  // a Sim's mouth at a moment of the timeline, while their sound plays with lip sync on: {open, wide} or null
  function lipsOf(a, at) {
    const tr = S.playing?.lips?.get(a), s = a.rec.sound;
    if (!tr || !s) return null;
    const f = Math.floor((at - s.at) * LIP_FPS);
    return f >= 0 && f < tr.open.length ? {open: tr.open[f], wide: tr.wide[f]} : null;
  }
  const LIP = {jaw: 0.85, lips: 0.35, corner: 0.3};   // (how far each blend shape goes at a full voice: jaw + opens, lips + lifts the upper lip, - rounds it; checked by eye)
  const withLips = (face, a, at) => mouthTo(face, lipsOf(a, at));
  function mouthTo(face, l) {   // (l: {open, wide}; also a music video's singer, musicvideo.js)
    if (!l || l.open < 0.01) return face;
    const f = {...(face || {})}, add = (k, v) => { f[k] = Math.max(-1, Math.min(1, (f[k] || 0) + v)); };
    add("zb_mouth", LIP.jaw * l.open);
    add("zt_mouth", LIP.lips * l.open * l.wide);
    add("l_ycorner", LIP.corner * l.open * l.wide); add("r_ycorner", LIP.corner * l.open * l.wide);
    return f;
  }
  async function soundSets() {
    if (SND.sets) return SND.sets;
    const got = await api("/api/studio/sounds");
    return (SND.sets = got.sets || []);
  }
  async function ownSounds(again = false) {
    if (SND.own && !again) return SND.own;
    const got = await api("/api/studio/mysounds");
    return (SND.own = got.sounds || []);
  }
  async function setSound(i, sound) {
    if (i === "music") { await change(["bg"], () => { S.scene.music = sound ? {src: sound.src, at: sound.at, vol: sound.vol ?? S.scene.music?.vol ?? 0.8, name: sound.name} : null; }); sideAndTop(); timeBar(); return; }
    await change(["s" + i], () => { simRec(i).sound = sound; });
    sideAndTop(); timeBar();
  }
  // (0.47) the whole scene's music: one sound under everyone's, from the timeline's start or later
  function musicHtml() {
    const m = S.scene.music;
    if (!m) return `<p class="hint">A song, the game's music or your own recording, played under the whole timeline.</p>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scMusPick">Choose music…</button></div>`;
    return `<p class="sc-snd">${esc(m.name || "Music")}</p>`
      + `<div class="sc-two">` + field("Starts at (seconds)", `<input type="number" id="scMusAt" min="0" max="60" step="0.1" value="${m.at}">`)
      + field("Volume", `<input type="range" id="scMusVol" min="0" max="100" step="5" value="${Math.round(100 * (m.vol ?? 0.8))}">`) + `</div>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scMusHear">Hear it</button>`
      + `<button type="button" class="btn small" id="scMusPick">Change…</button>`
      + `<button type="button" class="btn small" id="scMusOff">Remove</button></div>`
      + (S.anim ? "" : `<p class="hint">It plays with the timeline: choose Timeline under Movement, at the top.</p>`);
  }
  function soundHtml(a, r, dis) {
    const s = r.sound, first = esc(a.sim?.first || r.name || "this Sim");
    if (!s) return `<p class="hint">A voice, music or your own recording for ${first}, played with the timeline.</p>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scSndPick"${dis ? " disabled" : ""}>Choose a sound…</button></div>`;
    return `<p class="sc-snd">${esc(s.name || "A sound")}</p>`
      + field("Starts at (seconds)", `<input type="number" id="scSndAt" min="0" max="60" step="0.1" value="${s.at}"${dis ? " disabled" : ""}>`)
      + (isPet(a) ? "" : `<label class="sc-check"><input type="checkbox" id="scSndLips"${s.lips ? " checked" : ""}${dis ? " disabled" : ""}> Lip sync</label>`)
      + `<div class="sc-tools"><button type="button" class="btn small" id="scSndHear">Hear it</button>`
      + `<button type="button" class="btn small" id="scSndPick"${dis ? " disabled" : ""}>Change…</button>`
      + `<button type="button" class="btn small" id="scSndOff"${dis ? " disabled" : ""}>Remove</button></div>`
      + (S.anim ? "" : `<p class="hint">It plays with the timeline: choose Timeline under Movement, at the top.</p>`);
  }
  // one of the player's own sounds sent to the tracker (plan 261: the video editor adds them too)
  async function keepSound(blob, name) {
    if (blob.size > 2_900_000) throw Object.assign(new Error("it's bigger than about 3 MB, so it needs to be shorter"), {body: {final: true}});
    const data = await new Promise((ok, no) => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(",")[1] || ""); rd.onerror = () => no(new Error("the file couldn't be read")); rd.readAsDataURL(blob); });
    await api("/api/studio/mysound", {data, name});
    SND.own = null;
  }
  // the sound picker: the game's sounds by set, or the player's own
  const PAGE = 40;
  async function soundDialog(i) {
    const music = i === "music", r = music ? {name: "the scene"} : simRec(i), want = store.get(music ? "scMusTab" : "scSndTab", music ? "game" : "voice");
    let sets;
    try { sets = await soundSets(); } catch (e) { return toast(couldnt("list the game's sounds", e.message), true); }
    const choose = async (src, name) => { closeDialog(); await setSound(i, {src, at: music ? 0 : S.time >= tl().len - 0.05 ? 0 : Math.round(S.time * 10) / 10, ...(music ? {} : {lips: !isPet(act(i))}), name: name.slice(0, 120)}); };
    dialog(music ? "Music for the scene" : `A sound for ${esc(act(i)?.sim?.first || r.name || "this Sim")}`,
      (music ? `<div id="scRadio"></div>` : "") + `<div class="sc-seg" role="group" aria-label="Where the sound comes from">${music ? "" : `<button type="button" class="chip-btn" data-snd-tab="voice">Their voice</button>`}<button type="button" class="chip-btn" data-snd-tab="game">The game's</button><button type="button" class="chip-btn" data-snd-tab="own">Your own</button></div>`
      + `<div id="scSndBody"></div>`, box => {
      const body = box.querySelector("#scSndBody");
      const tab = async which => {
        store.set(music ? "scMusTab" : "scSndTab", which);
        box.querySelectorAll("[data-snd-tab]").forEach(b => { const on = b.dataset.sndTab === which; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });   // (8.35: chips, as Moves' tabs; no panels)
        if (which === "game") return gameTab();
        if (which === "voice") return voiceTab();
        body.innerHTML = loadingHtml("Loading your sounds");
        let own;
        try { own = await ownSounds(); } catch (e) { body.innerHTML = `<p class="err">${esc(couldnt("list your sounds", e.message))}</p>`; return; }
        body.innerHTML = `<div class="sc-sndlist">${own.length ? own.map(x => `<div class="sc-sndrow"><button type="button" class="btn small" data-snd-hear="own:${x.id}">Play</button><span>${esc(x.name)}</span><button type="button" class="btn small primary" data-snd-use="own:${x.id}" data-snd-name="${esc(x.name)}">Use</button></div>`).join("") : `<p class="hint">None yet.</p>`}</div>`
          + `<div class="sc-tools"><button type="button" class="btn small" id="scSndFile">Add a sound file…</button><button type="button" class="btn small${SND.rec ? " on" : ""}" id="scSndMic">${SND.rec ? "Stop recording" : "Record with the microphone"}</button></div>`
          + `<p class="hint">Up to 30 seconds. Closing this box throws the recording away.</p>`
          + `<input type="file" id="scSndFileIn" accept="audio/wav, audio/mpeg, audio/ogg, audio/mp4, audio/webm, .wav, .mp3, .ogg, .m4a, .webm" hidden>`
          + hintMore("WAV, MP3, OGG or M4A, about 3 MB at most.", "They're kept in the tracker's data folder, never in the game.");
        const fin = body.querySelector("#scSndFileIn");
        body.querySelector("#scSndFile").onclick = () => fin.click();
        fin.onchange = async () => { const f = fin.files[0]; fin.value = ""; if (f) await upload(f, f.name.replace(/\.[^.]+$/, "")); };
        body.querySelector("#scSndMic").onclick = e => mic(e.currentTarget);
      };
      const upload = async (blob, name) => {
        try { await keepSound(blob, name); } catch (e) { return toast(couldnt("add that sound", e), true); }
        toast("Added"); tab("own");
      };
      // the microphone: up to 30 seconds, stopped by the same button
      const mic = async btn => {
        if (SND.rec) { SND.rec.keep = true; SND.rec.stop(); return; }
        if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") return toast("Couldn't record: this window can't use a microphone. Try a sound file.", true);
        let stream;
        try { stream = await navigator.mediaDevices.getUserMedia({audio: true}); } catch { return toast("Couldn't record: the microphone wasn't allowed or isn't there. Allow it, or plug one in, then try again.", true); }
        const chunks = [], rec = SND.rec = new MediaRecorder(stream);
        rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
        rec.onstop = () => {
          stream.getTracks().forEach(t => t.stop()); clearTimeout(rec.cut); clearInterval(rec.count); if (SND.rec === rec) SND.rec = null;
          const now = document.querySelector("#scSndMic");   // (the button as drawn now: the tab may have been drawn again)
          if (now) { now.textContent = "Record with the microphone"; now.classList.remove("on"); }
          if (!rec.keep || !document.querySelector("#scSndBody")) return;   // (kept unless the box was closed)
          const stamp = new Date().toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"});
          if (chunks.length) upload(new Blob(chunks, {type: rec.mimeType || "audio/webm"}), `Recording at ${stamp}`);
        };
        rec.start(); rec.cut = setTimeout(() => { if (rec.state !== "inactive") { rec.keep = true; rec.stop(); } }, 30000);
        const t0 = performance.now(), count = () => { const now = document.querySelector("#scSndMic"); if (now) now.textContent = `Stop recording (${Math.round((performance.now() - t0) / 1000)} s)`; };   // (8.35)
        rec.count = setInterval(count, 1000);
        btn.classList.add("on"); count();
      };
      // (0.84) the game's voices by who is speaking and the mood of the line (studio/voices.py)
      const voiceTab = async (code = store.get("scVoSpk:" + (r.guid || ""), "") || speakerOf(act(i), r), moodKey = store.get("scVoMood", "talk"), page = 0) => {
        body.innerHTML = progHtml(null, "Naming the game's voices. The first time takes about half a minute");
        let got;
        try { got = await voiceLines(code); } catch (e) { got = {error: couldnt("list the voices", e.message)}; }
        if (!body.isConnected || box.querySelector("[data-snd-tab=voice]:not(.on)")) return;
        if (got.error) { body.innerHTML = `<p class="err">${esc(got.error)}</p>`; return; }
        const own = speakerOf(act(i), r), moods = got.moods || [];
        if (moodKey !== "any" && !moods.some(m => m[0] === moodKey)) moodKey = "any";
        const lines = (got.lines || []).filter(l => moodKey === "any" || l[1] === moodKey);
        const pages = Math.max(1, Math.ceil(lines.length / PAGE)), pg = Math.max(0, Math.min(pages - 1, page));
        const secs = Math.max(1, Math.min(60, +store.get("scVoSecs", 6) || 6));
        const mood = moodKey === "any" ? "any mood" : (moods.find(m => m[0] === moodKey)?.[1] || "").toLowerCase();
        body.innerHTML = hintMore(act(i)?.sim?.photo ? "Sims you've made have no voice of their own yet: choose one here." : "The game's own voice for this Sim, by mood.",
            "Adults have one of two voices, set when they're born or made. Teens, elders and children have one each; University students use the teen voice, and ghosts have their own. Each line plays one of the game's clips for it at random, as the game does.")
          + `<div class="sc-two">` + field("Voice", `<select id="scVoSpk">${VOICES.map(([c, t]) => `<option value="${c}"${c === code ? " selected" : ""}>${esc(t)}${c === own ? " (theirs)" : ""}</option>`).join("")}</select>`)
          + field("Mood", `<select id="scVoMood"><option value="any">Any mood</option>${moods.map(([k, t, n]) => `<option value="${k}"${k === moodKey ? " selected" : ""}>${esc(t)}: ${n}</option>`).join("")}</select>`) + `</div>`
          + `<div class="sc-tools">` + field("Talk for (seconds)", `<input type="number" id="scVoSecs" min="1" max="60" step="1" value="${secs}">`)
          + `<button type="button" class="btn small" id="scVoHear" title="A different run of lines each time">Play</button>`
          + `<button type="button" class="btn small primary" id="scVoUse">Use</button></div>`
          + `<h4>Lines${lines.length ? `: ${lines.length.toLocaleString("en-GB")}` : ""}</h4>`
          + `<div class="sc-sndlist" id="scVoLines">${lines.slice(pg * PAGE, pg * PAGE + PAGE).map((l, k) => { const n = pg * PAGE + k;
              return `<div class="sc-sndrow"><button type="button" class="btn small" data-vo-hear="${n}">Play</button><span>${esc(l[0])}</span><button type="button" class="btn small primary" data-vo-use="${n}">Use</button></div>`; }).join("") || `<p class="hint">None for this voice.</p>`}</div>`
          + (pages > 1 ? `<div class="sc-tools sc-sndpages"><button type="button" class="btn small" data-vo-page="${pg - 1}"${pg ? "" : " disabled"}>Earlier</button><span>${pg + 1} of ${pages}</span><button type="button" class="btn small" data-vo-page="${pg + 1}"${pg < pages - 1 ? "" : " disabled"}>Later</button></div>` : "");
        const run = () => `voice:${code}:${moodKey}:${Math.max(1, Math.min(60, Math.round(+body.querySelector("#scVoSecs").value || 6)))}:${Math.floor(Math.random() * 1e9)}`;
        const clipOf = n => { const c = lines[n][2][Math.floor(Math.random() * lines[n][2].length)]; return `game:${c[0]}:${c[1]}`; };
        body.querySelector("#scVoSpk").onchange = e => { store.set("scVoSpk:" + (r.guid || ""), e.target.value === own ? "" : e.target.value); voiceTab(e.target.value, moodKey); };
        body.querySelector("#scVoMood").onchange = e => { store.set("scVoMood", e.target.value); voiceTab(code, e.target.value); };
        body.querySelector("#scVoSecs").onchange = e => store.set("scVoSecs", Math.max(1, Math.min(60, Math.round(+e.target.value || 6))));
        body.querySelector("#scVoHear").onclick = e => hear(run(), e.currentTarget);
        body.querySelector("#scVoUse").onclick = () => { const src = run(); choose(src, `${got.name}, ${mood}, ${src.split(":")[3]} seconds`); };
        body.querySelector("#scVoLines").onclick = e => {
          const h = e.target.closest("[data-vo-hear]"), u = e.target.closest("[data-vo-use]");
          if (h) return hear(clipOf(+h.dataset.voHear), h);
          if (u) return choose(clipOf(+u.dataset.voUse), `${got.name}: ${lines[+u.dataset.voUse][0]}`);
        };
        body.querySelectorAll("[data-vo-page]").forEach(b => { b.onclick = () => voiceTab(code, moodKey, +b.dataset.voPage); });
      };
      const gameTab = () => {
        if (!sets.length) { body.innerHTML = `<p class="hint">The tracker didn't find the game's sound files.</p>`; return; }
        const pick = store.get(music ? "scMusSet" : "scSndSet", ""), cur = sets.find(x => x.key === pick) || sets.find(x => x.group === (music ? "music" : "voice")) || sets[0];
        body.innerHTML = field("Sounds", `<select id="scSndSet">${SOUND_GROUPS.map(([k, t]) => sets.some(x => x.group === k) ? `<optgroup label="${t}">${sets.filter(x => x.group === k).map(x => `<option value="${esc(x.key)}"${x === cur ? " selected" : ""}>${esc(x.label)}: ${x.count.toLocaleString("en-GB")}</option>`).join("")}</optgroup>` : "").join("")}</select>`)
          + `<div id="scSndClips" class="sc-sndlist">${loadingHtml()}</div>`
          + `<p class="hint">The game doesn't name its ${music ? "music" : "voice clips"}, so they're numbered; play a few to find one.</p>`;
        const sel = body.querySelector("#scSndSet");
        sel.onchange = () => { store.set(music ? "scMusSet" : "scSndSet", sel.value); clips(sets.find(x => x.key === sel.value), 0); };
        clips(cur, 0);
      };
      const clips = async (set, page) => {
        const el = body.querySelector("#scSndClips"); if (!el || !set) return;
        let got = set.clips;
        if (!got) {
          try { const j = await api(`/api/studio/sounds/${set.key}.json`); if (j.error) throw new Error(j.error); got = set.clips = j.clips || []; }
          catch (e) { el.innerHTML = `<p class="err">${esc(couldnt("list those sounds", e.message))}</p>`; return; }
        }
        if (!body.querySelector("#scSndClips")) return;
        const pages = Math.max(1, Math.ceil(got.length / PAGE)), pg = Math.max(0, Math.min(pages - 1, page));
        const name = n => `${set.label}, number ${n + 1}`;
        el.innerHTML = got.slice(pg * PAGE, pg * PAGE + PAGE).map(([c], k) => { const n = pg * PAGE + k, src = `game:${set.key}:${c}`;
            return `<div class="sc-sndrow"><button type="button" class="btn small" data-snd-hear="${src}">Play</button><span>Number ${n + 1}</span><button type="button" class="btn small primary" data-snd-use="${src}" data-snd-name="${esc(name(n))}">Use</button></div>`; }).join("")
          + (pages > 1 ? `<div class="sc-tools sc-sndpages"><button type="button" class="btn small" data-snd-page="${pg - 1}"${pg ? "" : " disabled"}>Earlier</button><span>${pg + 1} of ${pages}</span>`
            + `<button type="button" class="btn small" data-snd-page="${pg + 1}"${pg < pages - 1 ? "" : " disabled"}>Later</button><button type="button" class="btn small" data-snd-page="?">Any one</button></div>` : "");
        el.onclick = e => {
          const b = e.target.closest("[data-snd-page]"); if (!b) return;
          if (b.dataset.sndPage !== "?") return clips(set, +b.dataset.sndPage);
          const n = Math.floor(Math.random() * got.length);
          clips(set, Math.floor(n / PAGE)).then(() => { const row = el.querySelectorAll(".sc-sndrow")[n % PAGE]; row?.classList.add("on"); row?.querySelector("[data-snd-hear]")?.click(); row?.scrollIntoView({block: "nearest"}); });
        };
      };
      box.addEventListener("click", e => {
        const t = e.target.closest("[data-snd-tab], [data-snd-hear], [data-snd-use]"); if (!t) return;
        if (t.dataset.sndTab) return tab(t.dataset.sndTab);
        if (t.dataset.sndHear) return hear(t.dataset.sndHear, t);
        if (t.dataset.sndUse) return choose(t.dataset.sndUse, t.dataset.sndName || "A sound");
      });

      tab(want === "own" ? "own" : want === "voice" && !music ? "voice" : "game");
      if (music) radioSongs(box.querySelector("#scRadio"));
    });
  }
  // (Phase 5, P9) songs the player put on the game's radio (Make for the game, Songs), listed first in the music
  // picker: played from the station's folder as they are ("radio:<id>", read only)
  async function radioSongs(el) {
    let got;
    try { got = await api(`/api/studio/gamesongs?hood=${encodeURIComponent(S.scene?.hood || current)}`); } catch { return; }
    const songs = (got.songs || []).filter(x => x.id);
    if (!el.isConnected || !songs.length) return;
    const nameOf = x => x.file.replace(/\.(mp3|wav)$/i, "").replace(/^Sims 2 Tracker /, "");
    el.innerHTML = `<h4>On the game's radio</h4><div class="sc-sndlist">${songs.map(x => `<div class="sc-sndrow"><button type="button" class="btn small" data-snd-hear="radio:${x.id}">Play</button>`
      + `<span>${esc(nameOf(x))} <small>${esc(x.station_name)}</small></span><button type="button" class="btn small primary" data-snd-use="radio:${x.id}" data-snd-name="${esc(nameOf(x))}">Use</button></div>`).join("")}</div>`;
  }
  // (0.84) the game's speakers (studio/voices.py SPEAKERS) and the one a Sim has (speakerOf, below)
  const VOICES = [["afa", "Adult woman, voice A"], ["afb", "Adult woman, voice B"], ["ama", "Adult man, voice A"], ["amb", "Adult man, voice B"],
    ["tfa", "Teenage girl"], ["tma", "Teenage boy"], ["efa", "Elderly woman"], ["ema", "Elderly man"], ["ca", "Child"], ["p", "Toddler"], ["b", "Baby"],
    ["afg", "Ghost, adult woman"], ["amg", "Ghost, adult man"], ["tfg", "Ghost, teenage girl"], ["tmg", "Ghost, teenage boy"], ["efg", "Ghost, elderly woman"],
    ["emg", "Ghost, elderly man"], ["cg", "Ghost, child"], ["sev", "Servo the robot"], ["nda", "Large dog"], ["nla", "Small dog"], ["nka", "Cat"],
    ["ndg", "Ghost large dog"], ["nlg", "Ghost small dog"], ["nkg", "Ghost cat"], ["sk", "Skunk"]];
  // as the game builds it (voices.speaker): University students talk with the teen voice, ghosts with the ghost one,
  // and an adult's Voice Type picks A (even) or B (odd)
  function speakerOf(a, r) {
    const tail = a?.sim?.dead && r?.ghost ? "g" : "a", sp = String(a?.sim?.species || "").toLowerCase();
    if (sp) return `n${{"large dog": "d", "small dog": "l", cat: "k"}[sp] || "d"}${tail}`;
    const age = r?.age || a?.sim?.age, sex = a?.sim?.gender === "Female" ? "f" : "m";
    if (age === "Baby") return "b";
    if (age === "Toddler") return "p";
    if (age === "Child") return "c" + tail;
    if (age === "Teen" || age === "Young Adult") return `t${sex}${tail}`;
    if (age === "Elder") return `e${sex}${tail}`;
    const v = a?.sim?.voice;
    return `a${sex}${tail === "g" ? "g" : Number.isInteger(v) && v % 2 ? "b" : "a"}`;
  }
  const VOICE_LINES = new Map();
  async function voiceLines(code) {
    if (VOICE_LINES.has(code)) return VOICE_LINES.get(code);
    const got = await api(`/api/studio/voices.json?code=${encodeURIComponent(code)}`);
    if (!got.error) VOICE_LINES.set(code, got);
    return got;
  }
  // (sounds for the timeline: ready before it plays, so they start in time)
  async function soundsReady(who) {
    const want = [...new Set([...who.map(a => a.rec.sound?.src), S.scene.music?.src].filter(Boolean))], bufs = new Map();
    if (!want.length) return bufs;
    try { await audioCtx().resume?.(); } catch {}
    busy("Getting the sounds ready");
    try {
      for (const src of want) {
        try { bufs.set(src, await soundBuf(src)); }
        catch (e) { toast(couldnt(`play ${src === S.scene.music?.src ? "the scene's music" : "a Sim's sound"}`, e.message), true); }
      }
    } finally { busy(""); }
    return bufs;
  }

  // ---------------------------------------------------------------- Try on (step 12a: your mod collection, read only)
  // Every outfit and hairstyle installed for the Sim's age and sex, the game's and your Downloads folder's (custom
  // content first, with what the custom content checker found in its file); one tried on is kept with the scene.
  const WARD = {lists: new Map(), cc: null, pics: new Map(), seen: new WeakMap()};
  // (1150) back in this window, perhaps after copying files into Downloads: the lists are asked for again, and one that's open drawn again if it's different
  addEventListener("focus", () => { const was = new Map(WARD.lists); WARD.lists.clear(); if (was.size) WARD.again?.(was); });
  const wearQuery = r => r.wear ? `${r.wear.outfit ? "&wear=" + r.wear.outfit + (r.wear.bottom ? "&wbottom=" + r.wear.bottom : "") : ""}${r.wear.hair ? "&whair=" + r.wear.hair : ""}` : "";
  // the game's part names in plain words: as the server sent them with the list they're in (1176), else a little plainer:
  // "afbodydressformallong_whitewedding" -> "Dressformallong, whitewedding"
  const WEAR_LABELS = new Map(), wearLabels = got => { for (const [n, said] of Object.entries(got?.labels || {})) WEAR_LABELS.set(n, said); return got; };
  const wearName = n => {
    if (WEAR_LABELS.has(n)) return WEAR_LABELS.get(n);
    const m = String(n).replace(/^casie_/, "").replace(/_clone$/, "").match(/^[a-z][mfu](?:body|top|bottom|hair)?(.*?)(?:_([a-z0-9]+))?$/);
    const stem = (m?.[1] || n).replace(/_/g, " ").trim() || n, col = m?.[2];
    return stem.charAt(0).toUpperCase() + stem.slice(1) + (col ? ", " + col : "");
  };
  async function ccFindings() {   // (the last check of this game folder's Downloads: {file: [finding...]})
    if (WARD.cc && WARD.ccHood === S.scene.hood) return WARD.cc;
    const by = {};
    WARD.ccHood = S.scene.hood;
    try {
      const got = await api(`/api/ccscan?instance=${parseInt(S.scene.hood, 10)}`);
      for (const f of got.report?.findings || []) for (const file of f.files || []) (by[String(file).replace(/\//g, "\\").toLowerCase()] ||= []).push(f);
      WARD.checked = !!got.report;
    } catch {}
    return (WARD.cc = by);
  }
  // The kinds listed: a top and a bottom are chosen apart (O1), as in the game, or a full outfit instead of both.
  const WARD_KINDS = [["top", "Tops", 4], ["bottom", "Bottoms", 16], ["full", "Full outfits", 8], ["hair", "Hair", 0]];
  async function wardItems(age, sex, kind, hood = S.scene.hood, under = false) {   // ([key, name, file, part, categories]..., read once; under: underwear, a list of its own)
    const ask = under ? "underwear" : kind === "hair" || kind === "bottom" ? kind : "outfit", lk = `${hood}|${age}|${sex}|${ask}`;
    let items = WARD.lists.get(lk);
    if (!items) {
      const got = wearLabels(await api(`/api/studio/wardrobe.json?hood=${encodeURIComponent(hood)}&age=${encodeURIComponent(age)}&sex=${sex}&kind=${ask}`));
      if (got.error) throw new Error(got.error);
      items = got.items || []; WARD.lists.set(lk, items);
    }
    const part = WARD_KINDS.find(k => k[0] === kind)?.[2];
    return (ask === "outfit" || under) && part ? items.filter(x => x[3] === part) : items;
  }
  const wardWait = tries => Math.min(60, 3 * 1.6 ** tries);   // (1010: seconds till a picture that couldn't be drawn yet is asked for again)
  function wardPics(list) {   // (819: each picture asked for once its row scrolls into view, four at a time)
    WARD.seen.get(list)?.disconnect();   // (one a list: another window's, drawn late, mustn't stop this one's)
    const imgs = [...list.querySelectorAll("img[data-ward-pic]:not([src])")];
    if (!imgs.length || typeof IntersectionObserver !== "function") return;
    const queue = [], hood = S.scene.hood;
    let running = 0;
    const next = () => {
      while (running < 4 && queue.length) {
        const img = queue.shift(), key = img.dataset.wardPic, at = hood + "|" + key;
        if (!img.isConnected) continue;
        if (WARD.pics.has(at)) { if (WARD.pics.get(at)) img.src = WARD.pics.get(at); continue; }
        running++;
        api(`/api/studio/wardrobe/pic.json?hood=${encodeURIComponent(hood)}&key=${encodeURIComponent(key)}`)
          .then(r => {
            if (!r.error) WARD.pics.set(at, r.png || "");
            else if (img.isConnected) {   // (988: the 3D files aren't read yet: asked again while it's in view; 1010: a little later each time, up to a minute)
              img.wardTries = (img.wardTries ?? -1) + 1;
              setTimeout(() => { if (img.isConnected) seen.observe(img); }, wardWait(img.wardTries) * 1000);
            }
            if (r.png && img.isConnected) img.src = r.png;
          })
          .catch(() => {}).finally(() => { running--; next(); });
      }
    };
    const seen = new IntersectionObserver(es => {
      for (const e of es) if (e.isIntersecting) { seen.unobserve(e.target); queue.push(e.target); }
      next();
    }, {root: list, rootMargin: "120px"});
    WARD.seen.set(list, seen);
    imgs.forEach(i => seen.observe(i));
  }
  // What they wear once this is put on (O1). was: what was put on them before ({outfit, bottom, hair...}); body: what
  // they're drawn in ({keys: [top or outfit, bottom], part, own_bottom}); item null: the bottom picked by the tracker.
  // A new top keeps the bottom chosen for them, or their own when it's for the same kind of wear; a new bottom keeps the
  // top they have on, and somebody in a full outfit gets a top to go with it (picked: true).
  function wornWith(was, kind, item, body, tops, bottoms) {
    const w = {...was}, cut = s => String(s).slice(0, 120), keys = body?.keys || [], bare = () => { delete w.bottom; delete w.bname; };
    if (kind === "hair") { w.hair = item[0]; w.hname = cut(item[1]); return {wear: w}; }
    if (kind === "full") { w.outfit = item[0]; w.oname = cut(item[1]); bare(); return {wear: w}; }
    if (kind === "top") {
      const own = !w.bottom && body?.part === 4 && body.own_bottom ? bottoms.find(x => x[0] === keys[1] && x[4] & item[4]) : null;
      w.outfit = item[0]; w.oname = cut(item[1]);
      if (own) { w.bottom = own[0]; w.bname = cut(own[1]); }
      return {wear: w};
    }
    let top = body?.part === 4 ? tops.find(x => x[0] === keys[0]) || [keys[0], body.outfit] : null, picked = false;   // (a townie's own top may not be one Create-a-Sim lists)
    if (!top) {
      if (!item) return {wear: w};
      const colour = /_([a-z0-9]+)$/.exec(item[1])?.[1], can = tops.filter(x => x[4] & item[4]), plain = can.filter(x => !x[2]);
      top = plain.find(x => colour && x[1].endsWith("_" + colour)) || plain[0] || can[0] || tops[0]; picked = true;
      if (!top) return null;
    }
    w.outfit = top[0]; w.oname = cut(top[1]);
    if (item) { w.bottom = item[0]; w.bname = cut(item[1]); } else bare();   // (null: only offered for a top the lists have)
    return {wear: w, picked};
  }
  // (1096) what clothes of these categories are worn for in the game: "everyday", else the first of F3D_OUTFITS' others that they're made
  // for (as studio/savedsim.py's wear_kind, which puts them in that place on a Sim)
  const WEAR_BITS = [["formal", 32], ["swimwear", 8], ["pyjamas", 16], ["athletic", 512], ["outerwear", 4096]];
  const wearKind = cats => (!cats || cats & 7 ? null : WEAR_BITS.find(([, bit]) => cats & bit))?.[0] || "everyday";
  const wearWord = kind => (F3D_OUTFITS.find(([k]) => k === kind)?.[1] || "").toLowerCase();
  // whether an item of wardItems is listed under this kind of wear (a bottom goes with any it's made for)
  const wearListed = (x, wear) => wear === "everyday" ? !x[4] || !!(x[4] & 7) : x[3] === 16 ? !!(x[4] & WEAR_BITS.find(([k]) => k === wear)[1]) : wearKind(x[4]) === wear;
  // The lists themselves, for Try on and the photo window. o: {age, sex, kinds, byWear (one kind of wear at a time: this one first),
  // wear(): what's put on them, body(): what they're drawn in, put(wear): puts it on, own: the text of the button that
  // takes it all off, fixed (N3): one of OCCASIONS only, with everything that's made for it, whatever else that's for}
  function wardrobePanel(host, o) {
    const kinds = WARD_KINDS.filter(k => o.kinds.includes(k[0]));
    const under = o.fixed === "underwear", bit = o.fixed ? OCCASIONS.find(k => k[0] === o.fixed)[2] : 0, list_ = k => wardItems(o.age, o.sex, k, S.scene.hood, under);
    const forIt = x => bit ? !!(x[4] & bit) : wearListed(x, wear);
    let kind = store.get("scWardKind", ""), only = false, find = "", drawn = 0, wear = o.fixed || o.byWear || "", chose = false;   // (chose: Tops, Bottoms or Full outfits was pressed since the wear was chosen)
    if (!kinds.some(k => k[0] === kind)) kind = kinds[0][0];
    host.innerHTML = `<div class="sc-seg" role="group" aria-label="What to try on">${kinds.map(([k, t]) => `<button type="button" class="chip-btn" data-ward-kind="${k}">${t}</button>`).join("")}</div>`
      + `<div class="sc-mvrow">${wear && !o.fixed ? field("Worn for", `<select id="scWardWear" title="Where the game puts them on a Sim">${F3D_OUTFITS.map(([k, t]) => `<option value="${k}"${k === wear ? " selected" : ""}>${t}</option>`).join("")}</select>`) : ""}${field("Find", `<input type="search" id="scWardFind" maxlength="60" placeholder="Part of a name">`)}</div>`
      + `<label class="sc-check"><input type="checkbox" id="scWardCC"> Only custom content</label>`
      + `<div id="scWardList" class="sc-sndlist">${loadingHtml()}</div>`
      + `<p class="hint" id="scWardSay" role="status"></p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn" id="scWardOwn">${esc(o.own)}</button></div>`
      + `<p class="hint">Custom content is from your Downloads folder; what the Downloads check found is shown beside it.</p>`;
    const list = host.querySelector("#scWardList"), say = host.querySelector("#scWardSay");
    const draw = async () => {
      const n = ++drawn, name = kinds.find(k => k[0] === kind)[1].toLowerCase();
      host.querySelectorAll("[data-ward-kind]").forEach(b => { const on = b.dataset.wardKind === kind; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
      host.querySelector("#scWardOwn").disabled = !!host.dataset.wearing || !o.wears();
      let items, cc, tops, full = [];
      try {
        items = await list_(kind); tops = kind === "bottom" || wear ? await list_("top") : []; cc = await ccFindings();
        if (wear) full = await list_("full");
      }
      catch (e) { if (n === drawn) list.innerHTML = `<p class="err">${esc(couldnt("list them", e))}</p>`; return; }
      if (n !== drawn || !host.isConnected) return;   // (another list was asked for meanwhile)
      if (wear) {   // (only the kinds of wear there's something for: the game's sportswear is all for every day too, and most of the rest full outfits)
        for (const op of host.querySelector("#scWardWear")?.options || []) op.hidden = op.disabled = op.value !== "everyday" && op.value !== wear && ![...tops, ...full].some(x => wearListed(x, op.value));
        tops = tops.filter(forIt); full = full.filter(forIt);
        items = kind === "bottom" && !tops.length ? [] : items.filter(forIt);
        if (!items.length && full.length && !chose) { kind = "full"; return draw(); }
      }
      const f = find.toLowerCase(), w = o.wear(), body = o.body() || {};
      const own = body.part === 4 && !w.bottom && body.own_bottom, picks = kind === "bottom" && body.part === 4 && !only && !f && tops.some(x => x[0] === body.keys?.[0]);
      let cur = kind === "hair" ? w.hair : kind === "bottom" ? w.bottom || (own ? body.keys?.[1] : "") : w.outfit || body.keys?.[0];
      // (1133: the game has some clothes in several packs, listed once, and a Sim saved earlier may have another pack's copy)
      const named = kind === "bottom" ? w.bname : kind === "hair" ? w.hname : w.oname;
      if (cur && named && !items.some(x => x[0] === cur)) cur = items.find(x => !x[2] && x[1] === named)?.[0] || cur;
      const shown = items.filter(([, nm, file]) => (!only || file) && (!f || wearName(nm).toLowerCase().includes(f) || nm.toLowerCase().includes(f) || file.toLowerCase().includes(f)));
      const row = (key, nm, text, file, on) => {
        const finds = file ? cc[file.toLowerCase()] || [] : [];
        const said = finds.slice(0, 2).map(x => `${x.level === "problem" ? "Problem" : "Note"}: ${esc(String(x.detail || "").slice(0, 160))}`).join("; ");
        const got = key && kind !== "hair" ? WARD.pics.get(S.scene.hood + "|" + key) : "";
        const pic = key && kind !== "hair" ? `<img class="sc-wardpic" data-ward-pic="${esc(key)}" alt="" width="56" height="56"${got ? ` src="${got}"` : ""}>` : "";
        return `<div class="sc-sndrow${on ? " on" : ""}">${pic}<span${nm ? ` title="${esc(nm)}"` : ""}>${esc(text)}${file ? `<small class="sc-wardfile">${esc(file)}${said ? " · " + said : WARD.checked ? " · nothing found in the last check" : ""}</small>` : ""}</span>`
          + `<button type="button" class="btn small${on ? "" : " primary"}" data-ward-wear="${esc(key)}"${on ? " disabled" : ""}>${on ? "Wearing" : "Wear"}</button></div>`;
      };
      list.innerHTML = (picks ? row("", "", "Picked to go with the top", "", !cur) : "")
        + (shown.length ? shown.slice(0, 300).map(([key, nm, file]) => row(key, nm, wearName(nm), file, key === cur)).join("")
           + (shown.length > 300 ? `<p class="hint">The first 300 shown; type part of a name to find others.</p>` : "")
          : `<p class="hint">${f && items.length ? "Nothing matches." : wear && wear !== "everyday" ? `No ${only ? "custom " : ""}${name} for ${bit ? occWord(wear) : wearWord(wear)} at this age and sex.${kind !== "full" && full.length ? " Look in Full outfits." : ""}` : only ? "No custom content for this age and sex." : `There are no ${name} for this age and sex.`}</p>`);
      wardPics(list);
    };
    const putOn = async (fn, b, text) => {   // (8.35: one at a time, said on the button until it's on)
      if (host.dataset.wearing) return;
      host.dataset.wearing = "1"; say.textContent = "";
      if (text) b.textContent = text;
      host.querySelectorAll("[data-ward-wear], #scWardOwn").forEach(x => { x.disabled = true; });
      try { await fn(); } catch (e) { toast(couldnt("put that on them", e), true); } finally { host.dataset.wearing = ""; }
      if (host.isConnected) draw();
    };
    host.onclick = e => {
      const k = e.target.closest("[data-ward-kind]");
      if (k) { kind = k.dataset.wardKind; chose = true; store.set("scWardKind", kind); say.textContent = ""; list.scrollTop = 0; return draw(); }
      const w = e.target.closest("[data-ward-wear]");
      if (w) return putOn(async () => {
        const key = w.dataset.wardWear, k0 = kind;
        const [tops, bottoms] = k0 === "top" || k0 === "bottom" ? await Promise.all([list_("top"), list_("bottom")]) : [[], []];
        const item = key ? (await list_(k0)).find(x => x[0] === key) : null;
        const was = o.wear(), body = o.body(), forNow = bit ? !!(body?.cats & bit) : wearKind(body?.cats) === wear, on = k0 === "bottom" && wear && item && !forNow ? null : body;   // (1096: a bottom for another kind of wear gets a top for it too)
        const got = wornWith(was, k0, item, on, wear ? tops.filter(forIt) : tops, bottoms);
        if (!got) throw new Error("there's no top for this age and sex to go with it");
        if (wear && k0 === "top" && got.wear.bottom && !bottoms.some(x => x[0] === got.wear.bottom && forIt(x))) { delete got.wear.bottom; delete got.wear.bname; }   // (nor does a chosen bottom go with a top for another)
        await o.put(got.wear, k0);
        if (got.picked) say.textContent = `${body?.part !== 4 ? "They were in a full outfit" : wear === "everyday" ? "Their top isn't for every day" : `Their top isn't ${bit ? occWord(wear) : wearWord(wear)}`}, so ${body?.part !== 4 ? "a top" : "another"} was picked to go with it (${wearName(got.wear.oname)}). Choose another under Tops.`;
      }, w, "Putting it on…");
      if (e.target.closest("#scWardOwn")) return putOn(() => o.put(null, ""), e.target);
    };
    let ft = 0;
    host.querySelector("#scWardFind").addEventListener("input", e => { find = e.target.value.trim(); clearTimeout(ft); ft = setTimeout(draw, 200); });
    host.querySelector("#scWardCC").addEventListener("change", e => { only = e.target.checked; draw(); });
    host.querySelector("#scWardWear")?.addEventListener("change", e => { wear = e.target.value; chose = false; list.scrollTop = 0; draw(); });
    WARD.again = async was => {
      if (!host.isConnected) return;
      try { for (const k of new Set([kind, "top"])) await list_(k); } catch { return; }
      if (host.isConnected && !host.dataset.wearing && [...WARD.lists].some(([k, v]) => JSON.stringify(v) !== JSON.stringify(was.get(k)))) { const at = list.scrollTop; await draw(); list.scrollTop = at; }
    };
    draw();
  }
  function wardrobeDialog(i) {
    const a = act(i), r = simRec(i), rec = () => S.scene.sims.find(x => x.guid === r.guid && hoodOf(x) === hoodOf(r) && (x.age || "") === (r.age || "")) || r;   // (Undo, pressed meanwhile, copies the records)
    if (!a?.sim) return;
    const age = r.age || (a.sim.age === "Young Adult" ? "Adult" : a.sim.age), sex = a.sim.gender === "Male" ? "m" : "f";
    dialog(`Try on: ${esc(a.sim.first || r.name || "this Sim")}`, `<div id="scWard"></div>`, box => wardrobePanel(box.querySelector("#scWard"), {
      age, sex, kinds: ["top", "bottom", "full", "hair"], own: "Their own", wears: () => !!rec().wear, wear: () => rec().wear || {}, body: () => a.stage?.body,
      put: async w => { const n = S.scene.sims.indexOf(rec()); if (n < 0) return; await change(["s" + n], async () => { rec().wear = w; act(n).pending = null; await refresh(); }); sideAndTop(); }}), {side: true, who: r.guid});
  }

