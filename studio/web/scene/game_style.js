  // (0.30) "Move like a Sims 2 animation": the upper body goes pose to pose (M.keyPoses, M.easeBetween), each move a
  // little bigger (12%, within the joint limits after). The legs and hips are left as copied, so planted feet stay put.
  // (0.72) Eased as the game's own moves are (M.gameEase), the biggest quarter carried 12.5% past and back.
  const STYLE_BONES = ["spine0", "spine1", "spine2", "neck", "head", "l_clavicle", "r_clavicle", "l_upperarm", "r_upperarm", "l_forearm", "r_forearm", "l_hand", "r_hand"];
  // (0.87) with the song's beats (frames), each pose comes to rest on the nearest beat or half beat, as a dance's do
  // (within a third of a beat, so in practice every pose between the first beat and the last; two in the same half
  // beat become one); a pose outside the song's beats stays where the person paused
  function onBeat(keys, beats, n) {
    if (!beats?.length || beats.length < 2) return keys;
    const marks = [];
    beats.forEach((b, j) => { marks.push(b); if (j + 1 < beats.length) marks.push(Math.round((b + beats[j + 1]) / 2)); });
    const gap = (beats[beats.length - 1] - beats[0]) / (beats.length - 1), reach = Math.max(1, Math.round(gap / 3));
    const out = keys.map((k, j) => {
      if (j === 0 || j === keys.length - 1) return k;
      let best = k, d = reach + 1;
      for (const m of marks) if (Math.abs(m - k) < d) { d = Math.abs(m - k); best = m; }
      return d <= reach ? Math.max(1, Math.min(n - 2, best)) : k;
    });
    return [...new Set(out)].sort((x, y) => x - y);
  }
  function gameStyle(P, base, cuts = null, beats = null) {
    const ids = STYLE_BONES.map(n => base.at[n]).filter(i => i !== undefined);
    if (P.length < 4 || !ids.length) return null;
    const ang = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3])));
    const raw = P.map((p, f) => f ? ids.reduce((s2, i) => s2 + ang(p.sk.q[i], P[f - 1].sk.q[i]), 0) : 0);
    raw[0] = raw[1] ?? 0;
    const speed = raw.map((_, f) => (raw[Math.max(0, f - 1)] + 2 * raw[f] + raw[Math.min(raw.length - 1, f + 1)]) / 4);
    const keys = [...new Set([...onBeat(M.keyPoses(speed), beats, P.length), ...[...(cuts || [])].flatMap(c => [c - 1, c]).filter(f => f > 0 && f < P.length)])].sort((x, y) => x - y);   // (a cut: the shots aren't eased into each other)
    // (1.06, CAPTURE.pace 0.5, the owner's choice: each move made in half its time, held at the pose before, so moves
    // come and go as briskly as the game's and the body is still about as often; 1, as before)
    for (const i of ids) {   // (0.72: the game's own ease, and a quarter of the big moves carried a little past, as the game's are)
      const seq = P.map(p => p.sk.q[i]), eased = M.easeBetween(seq, keys, M.gameEase, M.overshootMoves(seq, keys), CAPTURE.pace);
      P.forEach((p, f) => { p.sk.q[i] = M.exaggerate(eased[f], base.q[i], 1.12); });
    }
    return keys;
  }
  // (0.91) "Move like a Sims 2 animation" in the game's own moves, not only its timing: each move of the copy (key
  // pose to key pose, so beat to beat where the song has one) matched to the nearest stretch of the same length in
  // any of the game's dances (dance_library: the Dances menu, upper body only), and the Sim blended towards it, so the
  // dancer's rhythm and direction stay but the moves are the game's own. As motion matching does it: four moments of
  // each move compared bone by bone (1 - dot squared, arms weighted most), carrying on in the same dance from where
  // the last move ended costs nothing and changing dance costs MATCH.change, so moves flow as the game plays a dance
  // through. Where one dance gives way to another the two are faded across linearly over the game's own 233 ms
  // (anim_blend_dance_sit.md: a fixed 7-frame fade, centred on the switch). A move nothing in the game is near (the
  // dancer's own) is blended less: fully from MATCH.good, not at all past MATCH.poor. Legs and hips stay as copied.
  // P: the frames (changed in place); before: each frame's copied turns of lib.bones, before gameStyle's easing.
  // Gives {moves, near (median distance), blend (mean), dances: how many different, top: [[label, moves]...]} or null.
  const MATCH = {mix: 0.6, hands: 0.3, change: 0.01, good: 0.03, poor: 0.12, stretch: [0.8, 1, 1.25], pair: 0.02, near: 2.8};   // (0.95: stretch, a game move played this much faster or slower to fit the dancer's timing; 1.05: near 2.5 to 2.8, so Hiplet's front pair counts as a couple)
  const MATCH_W = {l_upperarm: 2, r_upperarm: 2, l_forearm: 2, r_forearm: 2, l_clavicle: 1, r_clavicle: 1, l_hand: 0.5, r_hand: 0.5, neck: 0.5, head: 0.5};
  function danceLibFrom(r) {
    if (!r?.clips?.length || !Array.isArray(r.bones) || r.fps !== MOTION_FPS) return null;
    const f32 = s => { const u = Uint8Array.from(atob(s), c => c.charCodeAt(0)); return new Float32Array(u.buffer); };
    const clips = r.clips.map(c => ({key: c.key, label: c.label, group: c.group, n: c.frames, q: f32(c.q)})).filter(c => c.n >= 2 && c.q.length === c.n * r.bones.length * 4);
    return clips.length ? {bones: r.bones.slice(), clips} : null;
  }
  const danceLibs = new Map();   // (per Sim and age: a promise of danceLibFrom's library or null)
  function danceLib(a) {
    if (!a?.sim?.guid || !a.rec) return Promise.resolve(null);
    const k = moveKey(a);
    // (1.05: nothing read, or nothing to read yet, isn't kept either: the next copy asks again)
    if (!danceLibs.has(k)) danceLibs.set(k, api(moveQuery(a, "dances=1")).then(danceLibFrom).then(lib => { if (!lib) danceLibs.delete(k); return lib; }, () => { danceLibs.delete(k); return null; }));
    return danceLibs.get(k);
  }
  // (0.95) every dance mirrored too (left and right swapped, as the pose tools mirror: each bone's change from where
  // it rests, reflected across the Sim's middle), so a dancer leading with their left can match a move the game
  // leads with the right. Worked out once per library, on the Sim's own resting skeleton.
  function withMirrors(lib, base) {
    if (lib.all) return lib.all;
    if (!base.parent || !base.q) return lib.clips;
    const nb = lib.bones.length, W = M.world(base), ids = lib.bones.map(n => base.at[n]);
    const other = lib.bones.map(n => { const m = /^([lr])_(.+)$/.exec(n), o = m ? (m[1] === "l" ? "r_" : "l_") + m[2] : n; return lib.bones.indexOf(o); });
    if (other.some(k => k < 0)) return (lib.all = lib.clips);
    const par = i => { const p = base.parent[i]; return p < 0 ? [0, 0, 0, 1] : W[p].q; };
    const mirrored = lib.clips.map(c => {
      const q = new Float32Array(c.q.length);
      for (let f = 0; f < c.n; f++) for (let bi = 0; bi < nb; bi++) {
        const o = (f * nb + bi) * 4, i = ids[bi], j = ids[other[bi]], Pi = par(i), Pj = par(j);
        const C = M.qmul(M.qmul(Pi, M.qmul([c.q[o], c.q[o + 1], c.q[o + 2], c.q[o + 3]], M.conj(base.q[i]))), M.conj(Pi));
        const r = M.qmul(M.qmul(M.qmul(M.conj(Pj), [C[0], -C[1], -C[2], C[3]]), Pj), base.q[j]), l = Math.hypot(...r) || 1;
        q.set(r.map(x => x / l), (f * nb + other[bi]) * 4);
      }
      return {...c, key: c.key + "|m", label: c.label + ", mirrored", q};
    });
    return (lib.all = [...lib.clips, ...mirrored]);
  }
  // the clips a Sim's moves are matched against: the library, mirrored too, partner dances as CAPTURE says
  function clipsFor(lib0, base) {
    const own = CAPTURE.mirrorMoves ? withMirrors(lib0, base) : lib0.clips;
    return CAPTURE.partnerMoves ? own : own.filter(c => c.group !== "Partner dances");
  }
  // how far a copied move (frames a + js of before) is from a clip's stretch starting at frame s, played r times as fast
  function moveDist(before, a, js, Q, F, s, r, w, nb, sw) {
    let d = 0;
    for (const j of js) {
      const src = before[a + j], o = (Math.round(s + j * r) % F) * nb * 4;
      for (let bi = 0; bi < nb; bi++) { const q = src[bi], p = o + bi * 4, dt = q[0] * Q[p] + q[1] * Q[p + 1] + q[2] * Q[p + 2] + q[3] * Q[p + 3]; d += w[bi] * (1 - dt * dt); }
    }
    return d / (sw * js.length);
  }
  const sampleAt = n => n <= 4 ? [...Array(n).keys()] : [0, 1, 2, 3].map(t => Math.round(t * (n - 1) / 3));   // (four moments of a move)
  // plan (1.00): a couple's moves chosen together (pairMoves), {keys, segs: [{c, s, r} or null for each move]}: those
  // moves are this half of the game's partner dance, the others matched on their own as before
  function gameMoves(P, base, keys, lib0, before, cuts = null, plan = null) {
    const lib = {...lib0, clips: clipsFor(lib0, base)};
    if (plan) keys = plan.keys;
    const nb = lib.bones.length, ids = lib.bones.map(n => base.at[n]);
    if (ids.some(i => i === undefined) || keys.length < 2 || before.some(r => r.some(q => !q))) return null;
    const w = lib.bones.map(n => MATCH_W[n] ?? 1), sw = w.reduce((s, x) => s + x, 0), cut = new Set(cuts || []);
    const segs = [];
    let prev = null;
    for (let k = 0; k + 1 < keys.length; k++) {
      const a = keys[k], b = keys[k + 1], n = b - a + 1;
      if (b - a === 1 && cut.has(b)) { segs.push({a, b, skip: true}); prev = null; continue; }   // (across a cut: nothing to match)
      const js = sampleAt(n), set = plan?.segs[k];
      let best = null;
      if (set && lib.clips[set.c]) { const c = lib.clips[set.c]; best = {c: set.c, s: set.s, r: set.r, d: moveDist(before, a, js, c.q, c.n, set.s, set.r, w, nb, sw), pair: true}; }
      else lib.clips.forEach((c, ci) => {
        const F = c.n, Q = c.q;
        for (const r of MATCH.stretch) for (let s = 0; s < F; s++) {   // (the game's dances loop: a stretch may run on past the end into the start)
          const d = moveDist(before, a, js, Q, F, s, r, w, nb, sw);
          const cost = d + (prev && prev.c === ci && prev.end === s ? 0 : MATCH.change);
          if (!best || cost < best.cost) best = {c: ci, s, r, d, cost};
        }
      });
      if (!best) { segs.push({a, b, skip: true}); prev = null; continue; }   // (no clips to match: partner dances only, and those off)
      best.a = a; best.b = b; best.end = Math.round(best.s + (n - 1) * best.r) % lib.clips[best.c].n;
      best.conf = Math.max(0, Math.min(1, (MATCH.poor - best.d) / (MATCH.poor - MATCH.good)));
      segs.push(best); prev = best;
    }
    // each frame's target: the matched stretches, each switch faded as the game fades one clip into the next (Part 2:
    // M.fadeMs, 233 ms or half the shorter move, a straight-line weight centred on the switch, each bone turned along
    // the shortest way): at 15 frames a second the frames either side of a switch get 21%, 50% and 79% of the next
    // move. (Before 1.05: a weighted sum over 4 frames, from 12.5% to 87.5%.)
    const dt = 1000 / MOTION_FPS, tgt = P.map(() => null);
    const fadeAt = k => (k <= 0 || k >= segs.length || segs[k - 1].skip || segs[k].skip) ? 0 : Math.min(M.fadeMs((segs[k - 1].b - segs[k - 1].a) * dt), M.fadeMs((segs[k].b - segs[k].a) * dt));
    segs.forEach((sg, k) => {
      if (sg.skip) return;
      const c = lib.clips[sg.c], F = c.n, Fa = fadeAt(k), Fb = fadeAt(k + 1);
      for (let f = Math.max(0, sg.a - Math.ceil(Fa / 2 / dt)); f <= Math.min(P.length - 1, sg.b + Math.ceil(Fb / 2 / dt)); f++) {
        const up = Fa ? Math.min(1, 0.5 + (f - sg.a) * dt / Fa) : (f >= sg.a ? 1 : 0), down = Fb ? Math.min(1, 0.5 - (f - sg.b) * dt / Fb) : (f <= sg.b ? 1 : 0), fade = Math.max(0, Math.min(up, down));
        if (fade <= 0) continue;
        const o = ((((Math.round(sg.s + (f - sg.a) * sg.r)) % F) + F) % F) * nb * 4, t = tgt[f] ||= [];
        t.push({fade, conf: sg.conf, q: lib.bones.map((_, bi) => { const p = o + bi * 4; return [c.q[p], c.q[p + 1], c.q[p + 2], c.q[p + 3]]; })});
      }
    });
    let blend = 0;
    tgt.forEach((t, f) => {
      if (!t?.length) return;
      // (on a switch both moves are here, their weights adding to 1; elsewhere one, whole)
      const tot = t.reduce((s, x) => s + x.fade, 0);
      if (tot <= 0) return;
      const m = MATCH.mix * t.reduce((s, x) => s + x.fade * x.conf, 0) / tot;
      blend += m;
      lib.bones.forEach((n, bi) => {
        let q = t[0].q[bi];
        if (t.length > 1) q = M.slerp(q, t[1].q[bi], t[1].fade / tot);
        const i = ids[bi], l = Math.hypot(...q);
        if (l < 1e-6) return;
        P[f].sk.q[i] = M.slerp(P[f].sk.q[i], q.map(x => x / l), /^[lr]_hand$/.test(n) ? m * MATCH.hands / MATCH.mix : m);
      });
    });
    const used = segs.filter(s => !s.skip), count = new Map();
    for (const s of used) count.set(lib.clips[s.c].label, (count.get(lib.clips[s.c].label) || 0) + 1);
    const ds = used.map(s => s.d).sort((x, y) => x - y);
    return {moves: used.length, near: ds.length ? +ds[ds.length >> 1].toFixed(4) : null, blend: +(blend / P.length).toFixed(3),
            dances: count.size, top: [...count].sort((x, y) => y[1] - x[1]).slice(0, 5), mirrored: used.filter(s => lib.clips[s.c].key.endsWith("|m")).length,
            partner: used.filter(s => lib.clips[s.c].group === "Partner dances").length, stretched: used.filter(s => s.r !== 1).length, paired: used.filter(s => s.pair).length};
  }
  // (1.00) two people dancing together, matched as a couple: each move (from both people's key poses) compared with
  // the two halves of each of the game's partner dances at the same moment (couples rave, slow dance, close dance,
  // either person as either half, the couple mirrored too), carrying on in the same dance costing nothing. A move is
  // danced as the couple's where that fits them both nearly as well as each person's own best match does (on
  // average within MATCH.pair), so the two stay in step in one game dance; other moves are matched one by one.
  // A, B: motionFrom's matching inputs (motion.pairing: lib, base, before, keys), the same frames. Gives
  // {keys, a: plan segs for A, b: for B, used: moves danced together, of, top: [[label, moves]...]} or null.
  function pairMoves(A, B, cuts = null) {
    if (!A || !B || A.before.length !== B.before.length || A.lib.bones.join() !== B.lib.bones.join()) return null;
    const ca = clipsFor(A.lib, A.base), cb = clipsFor(B.lib, B.base), nb = A.lib.bones.length;
    const half = new Map(cb.map((c, i) => [c.key, i])), other = k => k.replace(/-sim([ab])-/i, (m0, x) => m0.slice(0, 4) + ({a: "b", b: "a", A: "B", B: "A"})[x] + "-");
    const duos = [];
    ca.forEach((c, i) => { if (c.group !== "Partner dances") return; const j = half.get(other(c.key)); if (j !== undefined && j !== i && cb[j].n === c.n && other(c.key) !== c.key) duos.push([i, j]); });
    if (!duos.length) return null;
    const cut = new Set(cuts || []), w = A.lib.bones.map(n => MATCH_W[n] ?? 1), sw = w.reduce((s, x) => s + x, 0);
    const all = [...new Set([...A.keys, ...B.keys])].sort((x, y) => x - y);
    // (keys at least 3 frames from the last one kept, so two people's interleaved key poses don't thin each other out;
    // the last, and both sides of a cut, always kept)
    const keys = [];
    all.forEach((k, i) => { if (!keys.length || i === all.length - 1 || cut.has(k) || cut.has(k + 1) || k - keys.at(-1) >= 3) keys.push(k); });
    if (keys.length > 2 && keys.at(-1) - keys.at(-2) < 3 && !cut.has(keys.at(-2)) && !cut.has(keys.at(-2) + 1)) keys.splice(-2, 1);
    // (each person's own best for a move, kept with their matching inputs: a person close to two others is judged once)
    const ownBest = (X, clips, a, js, n) => {
      const memo = X.own ||= new Map(), key = `${a}+${n}`;
      if (memo.has(key)) return memo.get(key);
      let m = Infinity;
      for (const c of clips) for (const r of MATCH.stretch) for (let s = 0; s < c.n; s++) m = Math.min(m, moveDist(X.before, a, js, c.q, c.n, s, r, w, nb, sw));
      memo.set(key, m);
      return m;
    };
    const pa = [], pb = [], count = new Map();
    let prev = null, used = 0, of = 0;
    for (let k = 0; k + 1 < keys.length; k++) {
      const a = keys[k], b = keys[k + 1], n = b - a + 1;
      if (b - a === 1 && cut.has(b)) { pa.push(null); pb.push(null); prev = null; continue; }
      const js = sampleAt(n);
      let best = null;
      duos.forEach(([i, j], di) => {
        const F = ca[i].n;
        for (const r of MATCH.stretch) for (let s = 0; s < F; s++) {
          const d = (moveDist(A.before, a, js, ca[i].q, F, s, r, w, nb, sw) + moveDist(B.before, a, js, cb[j].q, F, s, r, w, nb, sw)) / 2;
          const cost = d + (prev && prev.di === di && prev.end === s ? 0 : MATCH.change);
          if (!best || cost < best.cost) best = {di, i, j, s, r, d, cost};
        }
      });
      of++;
      const alone = (ownBest(A, ca, a, js, n) + ownBest(B, cb, a, js, n)) / 2;
      if (best.d <= alone + MATCH.pair && best.d < MATCH.poor) {
        best.end = Math.round(best.s + (n - 1) * best.r) % ca[best.i].n; prev = best; used++;
        pa.push({c: best.i, s: best.s, r: best.r}); pb.push({c: best.j, s: best.s, r: best.r});
        const l = ca[best.i].label.replace(/ \([AB]\)/, ""); count.set(l, (count.get(l) || 0) + 1);
      } else { pa.push(null); pb.push(null); prev = null; }
    }
    return {keys, a: pa, b: pb, used, of, top: [...count].sort((x, y) => y[1] - x[1]).slice(0, 3)};
  }
  // (1.00) whether two followed people dance together: their hips within MATCH.near torso lengths (median) over the
  // frames where both are seen, and both seen in at least a third of the frames
  function closeTogether(A, B) {
    const d = apartOf(A, B);
    return d !== null && d <= MATCH.near;
  }
  // (median hip distance in torso lengths, or null when they're seen together in under a third of the frames)
  function apartOf(A, B) {
    const asp = A.aspect || 1, n = Math.min(A.f.length, B.f.length), ds = [];
    for (let f = 0; f < n; f++) {
      const p = A.f[f], q = B.f[f];
      if (!p?.img || !q?.img) continue;
      const hp = hipOf(p), hq = hipOf(q);
      ds.push(Math.hypot((hp[0] - hq[0]) * asp, hp[1] - hq[1]) / ((torsoOf(p) + torsoOf(q)) / 2));
    }
    if (!n || ds.length < n / 3) return null;
    return ds.sort((x, y) => x - y)[ds.length >> 1];
  }
  // (1.00) everyone copied at once (the music video maker's part, Scene's copy of several people): each made on their
  // own, then each couple dancing close together (closeTogether) with moves the game's partner dances fit (pairMoves)
  // made again with those moves, the couple with the most moves together first. list: [{pts, track, make(pts)}].
  // The page is let go between each piece of work (so it doesn't freeze with several people), and job.off (the Stop
  // button) ends it early: then what's made so far is given back and the caller stops.
  async function copyTogether(list, job = null) {
    const breath = () => new Promise(r => setTimeout(r, 0)), ms = [];
    for (const x of list) { ms.push(x.make(x.pts)); await breath(); if (job?.off) return ms; }
    if (!CAPTURE.match || !CAPTURE.partnerMoves || !CAPTURE.pairs || list.length < 2) return ms;
    const found = [];
    for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) {
      if (!ms[i]?.pairing || !ms[j]?.pairing || !list[i].track || !list[j].track || !closeTogether(list[i].track, list[j].track)) continue;
      const plan = pairMoves(ms[i].pairing, ms[j].pairing, list[i].pts.cuts);
      if (plan?.used) found.push({i, j, plan});
      await breath(); if (job?.off) return ms;
    }
    const taken = new Set();
    for (const {i, j, plan} of found.sort((x, y) => y.plan.used - x.plan.used)) {
      if (taken.has(i) || taken.has(j)) continue;
      taken.add(i); taken.add(j);
      for (const [k, segs, w] of [[i, plan.a, j], [j, plan.b, i]]) {
        const m = list[k].make(Object.assign(list[k].pts.slice(), list[k].pts, {pairPlan: {keys: plan.keys, segs}}));   // (the points are a list with fields: kept a list)
        if (m.report?.matched) m.report.matched.pair = {with: w, moves: plan.used, of: plan.of, top: plan.top};
        ms[k] = m;
        await breath(); if (job?.off) return ms;
      }
    }
    return ms;
  }
  // the hands as the game shapes them, the nearest to the person's, a new shape only once it's been nearer for three
  // frames (no flicker), then eased over 3 frames
  // (0.71) from the game's own hand library (the anthropometry session's survey of 6,019 clips, hand_poses.json: the
  // most used exact pose of each kind, right hand, degrees in F3D_HAND_SHAPES' layout: thumb [base swing, joint, tip],
  // the others [knuckle, finger]). The game has no thumbs up or peace sign, so the Sims style doesn't either; the
  // tracker's own hand menu (F3D_HAND_SHAPES) is unchanged.
  const GAME_HANDS = {open: {thumb: [0, 0, 0], index: [0, 0], mid: [0, 0], pinky: [0, 0]},
    slight: {thumb: [8, -6, -32], index: [4, 7], mid: [5, 13], pinky: [10, 13]},
    relaxed: {thumb: [24, -5, 0], index: [14, 32], mid: [29, 43], pinky: [40, 59]},
    grip: {thumb: [9, -4, -30], index: [14, 77], mid: [29, 77], pinky: [40, 77]},
    fist: {thumb: [44, -20, -83], index: [74, 98], mid: [86, 98], pinky: [86, 100]},
    point: {thumb: [13, 0, -10], index: [0, 0], mid: [77, 100], pinky: [100, 87]}};
  function gameHands(detail) {
    const names = Object.keys(GAME_HANDS), flat = h => [...h.thumb, ...h.index, ...h.mid, ...h.pinky];
    const shapes = names.map(k => flat(GAME_HANDS[k]));
    const out = detail.map(r => r && {...r});
    for (const sd of ["l", "r"]) {
      // (0.90) as the game's dances change hands (the anthropometry session's anim_dance_hands.json, 239 dance clips):
      // about 0.24 changes a second a hand, so a shape is held at least HAND_HOLD seconds; each change ramps over 167 ms
      // (5 frames at 30 a second, the median) on a Hermite with end slopes 0.4 (finger_ramp_10dec: progress 0.06, 0.14,
      // ... 0.94), not snapped
      let cur = -1, want = -1, run = 0, since = 0;
      const hold = Math.round(HAND_HOLD * MOTION_FPS);
      const pick = detail.map(r => {
        since++;
        if (!r?.[sd]) return cur;
        const v = flat(r[sd]), d = shapes.map(sh => sh.reduce((s2, x, k) => s2 + Math.abs(x - v[k]), 0)), best = d.indexOf(Math.min(...d));
        if (cur < 0) { cur = best; since = 0; }
        else if (best !== cur) { if (best === want) run++; else { want = best; run = 1; } if (run >= 3 && since >= hold) { cur = best; run = 0; since = 0; } }
        else run = 0;
        return cur;
      });
      const R = Math.max(2, Math.round(0.167 * MOTION_FPS)), ramp = s => { const k = 0.4; return s * s * (3 - 2 * s) + k * (s * s * s - 2 * s * s + s) + k * (s * s * s - s * s); };
      const vals = pick.map(k => k >= 0 ? shapes[k] : null);
      vals.forEach((v, f) => {
        if (!v || !out[f]) return;
        let sm = v;
        for (let j = 0; j < R; j++) {   // (a change at f - j, from the shape before it: this frame is j + 0.5 steps into the ramp)
          const c = f - j, a = vals[c - 1];
          if (c < 1 || !a || pick[c] === pick[c - 1]) continue;
          const t = ramp((j + 0.5) / R);
          sm = v.map((x, k) => a[k] + (x - a[k]) * t);
          break;
        }
        out[f][sd] = {thumb: sm.slice(0, 3), index: sm.slice(3, 5), mid: sm.slice(5, 7), pinky: sm.slice(7, 9)};
      });
    }
    return out;
  }
  // (0.87) the hands as the person's, but always a hand a Sim could make: each frame's reading laid on the game's own
  // hand shapes (GAME_HANDS), as a mix of the nearest ones (weights falling off with distance, so the nearest
  // dominates), the weights eased over about 0.2 s. A mix of real hand shapes is itself a natural hand, where the raw
  // reading of a small, blurred hand in a dance video curled fingers one way and the next the other way (claws).
  // A hand the reader didn't find keeps its last shape and eases to relaxed over about a second. Before, the reading
  // was copied as it came.
  const HAND_HOLD = 1;   // (0.90, seconds: the least a Sims-style hand shape is held; the game's dances change 0.24 a second)
  const HAND_MIX_T = 60;   // (degrees, summed over the nine bends: how fast a farther shape's weight falls off)
  function naturalHands(detail) {
    const names = Object.keys(GAME_HANDS), flat = h => [...h.thumb, ...h.index, ...h.mid, ...h.pinky];
    const shapes = names.map(k => flat(GAME_HANDS[k])), relaxed = names.indexOf("relaxed");
    const out = detail.map(r => r && {...r});
    for (const sd of ["l", "r"]) {
      let last = null, gone = 0;
      // (the pass fills the fingers in between the frames it found the hand: a gap of up to six frames keeps that
      // filling, a longer one counts as not found)
      const seen = detail.map(r => !!r?.[sd] && r[sd + "Seen"] !== false);
      const gapAt = seen.map((x, f) => { if (x) return 0; let a = f, b = f; while (a >= 0 && !seen[a]) a--; while (b < seen.length && !seen[b]) b++; return b - a - 1; });
      const W = detail.map((r, f) => {
        if (r?.[sd] && (seen[f] || gapAt[f] <= 6)) {
          const v = flat(r[sd]), d = shapes.map(sh => sh.reduce((s2, x, k) => s2 + Math.abs(x - v[k]), 0)), lo = Math.min(...d);
          const w = d.map(x => Math.exp(-(x - lo) / HAND_MIX_T)), sw = w.reduce((a, b) => a + b, 0);
          last = w.map(x => x / sw); gone = 0;
          return last;
        }
        if (!last) return null;
        gone++;   // (not found: towards relaxed, all the way after about a second)
        const k = Math.min(1, gone / 15);
        return last.map((x, j) => x * (1 - k) + (j === relaxed ? k : 0));
      });
      const firstSeen = W.findIndex(Boolean);
      if (firstSeen < 0) continue;
      for (let f = 0; f < firstSeen; f++) W[f] = W[firstSeen];
      // (eased both ways over neighbouring frames, so a shape comes in over about three frames each side)
      const E = W.map((w, f) => { const acc = w.map(() => 0); let sw = 0; for (let k = -3; k <= 3; k++) { const o = W[f + k]; if (!o) continue; const wt = 4 - Math.abs(k); o.forEach((x, j) => { acc[j] += wt * x; }); sw += wt; } return acc.map(x => x / sw); });
      E.forEach((w, f) => {
        if (!out[f]) return;
        const v = shapes[0].map((_, k) => shapes.reduce((s2, sh, j) => s2 + w[j] * sh[k], 0));
        out[f][sd] = {thumb: v.slice(0, 3), index: v.slice(3, 5), mid: v.slice(5, 7), pinky: v.slice(7, 9)};
      });
    }
    return out;
  }
  // (0.71) "Move like a Sims 2 animation" for the face too: each frame's face matched to the nearest of the game's own
  // expressions (S.expressions, read from the game) or none, on the shapes both have. A new one only once it's been
  // nearer for three frames, eased in over 0.4 s, and drawn as the game draws it (every shape the expression has) at
  // the person's strength. The jaw keeps the person's own opening (0.72: while they talk, the game's slow flap instead)
  // and where they look stays theirs.
  // Gives {names, rows} or null when the game's expressions aren't to hand.
  // Matched on the shapes the face reading sees: not the nose scrunch (never read on a Sim's face, though most of the
  // game's expressions use it), and the jaw counted twice (it's what tells a laugh from a smile, surprise from
  // interest). On the expression exam (8 game Sims wearing each of the 18 expressions and none, at full and 0.6
  // strength: StudioBench.exprExam) it picked the right one 85 times in 304 (all nine shapes alike: 47), kept 6 of 8
  // neutral faces neutral (2), and came closest to the game's own weights (0.364 a shape, the plain copy 0.425).
  const STYLE_FACE = ["l_brow", "r_brow", "l_eye", "r_eye", "l_ycorner", "r_ycorner", "zt_mouth", "zb_mouth"], STYLE_W = [1, 1, 1, 1, 1, 1, 1, 2];
  function gameFace(detail, ex = S.expressions) {
    const keys = Object.keys(ex || {}).filter(k => ex[k] && typeof ex[k] === "object");
    if (!keys.length || !detail?.some(r => r?.face)) return null;
    const names = [...new Set(["zb_mouth", ...keys.flatMap(k => Object.keys(ex[k]).filter(n => /^[a-z_]+$/.test(n)))])].sort().concat(["look_x", "look_y"]);
    const E = keys.map(k => STYLE_FACE.map(n => ex[k][n] || 0)), EE = E.map(e => e.reduce((t, x, i) => t + STYLE_W[i] * x * x, 0));
    const pickOf = fv => {   // [expression or -1, strength]: a face that has moved enough, and one that explains at least 40% of it at a quarter strength or more
      const v = STYLE_FACE.map(n => fv[n] || 0), n0 = v.reduce((t, x, i) => t + STYLE_W[i] * x * x, 0);
      let best = -1, bs = 0, be = n0 * 0.6;
      if (n0 < 0.3) return [-1, 0];
      E.forEach((e, k) => {
        if (!EE[k]) return;
        const sv = Math.max(0, Math.min(1.2, v.reduce((t, x, i) => t + STYLE_W[i] * x * e[i], 0) / EE[k])), err = v.reduce((t, x, i) => t + STYLE_W[i] * (x - sv * e[i]) ** 2, 0);
        if (sv >= 0.25 && err < be) { best = k; bs = sv; be = err; }
      });
      return [best, bs];
    };
    const raw = detail.map(r => r?.face ? pickOf(r.face) : null);
    let cur = null, want = null, run = 0;
    const held = raw.map(p => {   // (the same three-frame rule as the hands: no flicker between two near ones)
      if (!p) return cur;
      if (cur === null) cur = p[0];
      else if (p[0] !== cur) { if (p[0] === want) run++; else { want = p[0]; run = 1; } if (run >= 3) { cur = p[0]; run = 0; } }
      else run = 0;
      return cur;
    });
    const strength = held.map((k, f) => {   // (its strength over about half a second, among the frames that chose it)
      if (k === null || k < 0) return 0;
      let t = 0, n = 0;
      for (let o = -3; o <= 3; o++) { const p = raw[f + o]; if (p && p[0] === k) { t += p[1]; n++; } }
      return n ? Math.min(1, t / n) : 0.5;
    });
    const poseOf = (k, sv) => Object.fromEntries(names.map(n => [n, k !== null && k >= 0 ? (ex[keys[k]][n] || 0) * sv : 0]));
    const EASE = Math.round(0.4 * MOTION_FPS);
    // (0.72, C9) talking as the game does it: no lip sync (its 252 talk clips are keyed by hand), the jaw opening and
    // closing about 1.4 times a second (talk_face_channels.json) while the person talks, as wide as they open theirs.
    // Talking: their jaw moving over the half second round the frame; it flaps from shut, so it starts and stops closed.
    const jaw = detail.map(r => r?.face ? r.face.zb_mouth || 0 : null), HALF = Math.round(0.5 * MOTION_FPS);
    const talk = jaw.map((_, f) => {
      const w = []; for (let o = -HALF; o <= HALF; o++) if (jaw[f + o] != null) w.push(jaw[f + o]);
      if (w.length < HALF) return 0;
      const m = w.reduce((a, b) => a + b, 0) / w.length, sd = Math.sqrt(w.reduce((a, b) => a + (b - m) ** 2, 0) / w.length);
      return sd >= 0.05 ? Math.min(1, [...w].sort((a, b) => a - b)[Math.floor(0.9 * (w.length - 1))]) : 0;
    });
    // (when the talking stops, the flap opening at the time closes over the rest of its cycle, so the jaw doesn't snap)
    let phase = 0, amp = 0;
    const flap = talk.map(a => {
      if (a) amp = a;
      else if (phase % 1 === 0) return 0;
      phase += 1.4 / MOTION_FPS;
      if (!a && Math.floor(phase) !== Math.floor(phase - 1.4 / MOTION_FPS)) { phase = 0; return 0; }
      return amp * (0.5 - 0.5 * Math.cos(2 * Math.PI * phase));
    });
    let from = null, since = EASE, prevK, last = poseOf(-1, 0);
    const rows = detail.map((r, f) => {
      const k = held[f];
      if (k !== prevK) { from = last; since = 0; prevK = k; }
      const target = poseOf(k, strength[f]), w = since >= EASE ? 1 : (t => t * t * (3 - 2 * t))(++since / EASE);
      const out = Object.fromEntries(names.map(n => [n, from && w < 1 ? from[n] + (target[n] - from[n]) * w : target[n]]));
      const fv = r?.face;
      if (fv) { out.zb_mouth = Math.max(out.zb_mouth || 0, talk[f] || flap[f] ? flap[f] : fv.zb_mouth || 0); out.look_x = fv.look_x || 0; out.look_y = fv.look_y || 0; }
      else { out.zb_mouth = last.zb_mouth || 0; out.look_x = last.look_x || 0; out.look_y = last.look_y || 0; }
      last = out;
      return out;
    });
    return {names, rows, picks: held.map(k => k !== null && k >= 0 ? keys[k] : "")};
  }
  // (964) points made anew keep every note the clip's points carry (its cuts, path, beats and so on), whichever they are: each step here
  // named the ones it knew, and one added later (legs, for M.seatFix) was lost whenever hands or face were read
  function withNotes(out, pts) { for (const k of Object.keys(pts)) if (!/^\d+$/.test(k)) out[k] = pts[k]; return out; }
  function headFromFace(pts, detail) {
    const mid = (a, b) => a.map((v, k) => (v + b[k]) / 2), med = xs => xs.sort((x, y) => x - y)[xs.length >> 1] || 0;
    const halfW = med(pts.map(p => Math.hypot(p[7][0] - p[8][0], p[7][1] - p[8][1], p[7][2] - p[8][2]) / 2));
    const nose = med(pts.map(p => { const m = mid(p[7], p[8]); return Math.hypot(p[0][0] - m[0], p[0][1] - m[1], p[0][2] - m[2]); }));
    const out = pts.map((p, f) => {
      const h = detail[f]?.head;
      if (!h || detail[f].headSeen === false) return p;   // (the face not seen, as in a spin: the body model has the head)
      const ahead = M.unit(h.slice(0, 3)), left = M.unit(h.slice(3, 6)), m = mid(p[7], p[8]), q = p.map(v => v.slice());
      for (let k = 0; k < 3; k++) {
        q[7][k] = m[k] + left[k] * halfW; q[8][k] = m[k] - left[k] * halfW;   // (MediaPipe's 7 is the left ear)
        q[0][k] = m[k] + ahead[k] * nose;
      }
      return q;
    });
    return withNotes(out, pts);
  }
  // (0.87) the wrist's turn from the hand reader's palm where it found the hand: the body reader's index and little-
  // finger points (19/20 and 17/18) put on the lines the hand reader has from the wrist to those knuckles, at their own
  // distance from the wrist, so the hand turns as the palm does. The body reader's three hand points are rough (it
  // reads the whole body at once); its palm was often bent well off the person's.
  let PALM_MIX = 0.5;
  function palmFromHand(pts, detail) {
    const out = pts.map((p, f) => {
      const r = detail[f];
      if (!p || !r || !(r.lPalm || r.rPalm)) return p;
      const q = p.map(v => v.slice());
      for (const [s, wr, pk, ix] of [["l", 15, 17, 19], ["r", 16, 18, 20]]) {
        const pl = r[s + "Palm"];
        if (!pl) continue;
        const reach = (k, dir) => { const L = Math.hypot(p[k][0] - p[wr][0], p[k][1] - p[wr][1], p[k][2] - p[wr][2]) || 0.08, own = M.unit(M.sub(p[k], p[wr])), hd = M.unit(dir), u = M.unit(own.map((c, j) => (1 - PALM_MIX) * c + PALM_MIX * hd[j])); for (let c = 0; c < 3; c++) q[k][c] = p[wr][c] + u[c] * L; };
        reach(ix, pl[0]); reach(pk, pl[1]);
      }
      return q;
    });
    return withNotes(out, pts);
  }
  // ref (optional, for the measuring harness): other points to score against, so runs made different ways are
  // measured against the same thing
  // style (0.30): "game" moves it like a Sims 2 animation (gameStyle)
  function motionFrom(a, pts, feet, keepReport = true, quick = false, detail = null, ref = null, style = "") {
    const base = M.copySk(a.start0 || a.sk), frames = [];
    // (0.30) with the face copied, the head turns as the face model has it: the ears and nose are placed round where
    // the body model has the head, turned as the face is (its ahead and left), so the head's turn comes from it
    if (detail?.some(r => r?.head)) pts = headFromFace(pts, detail);
    if (CAPTURE.palm && detail?.some(r => r?.lPalm || r?.rPalm)) pts = palmFromHand(pts, detail);
    // (0.28) limbs pointing at the camera given their full length back first
    for (const p of (CAPTURE.depth && !quick ? M.fixDepth(pts) : pts)) frames.push(M.bodyFrame(p, frames.length ? frames[frames.length - 1].heading : null));
    // (0.87) a seated person's thighs, read sloping down from the front, raised to level so the Sim sits (M.seatFix)
    // (28 Dec) pts.sits: the player's word for it, "sit" or "stand" all through, in place of the guess
    const sits = CAPTURE.body && !quick ? pts.sits || "" : "";
    // (28 Dec) sat: how much of it was read as sitting; bent: how much of it both thighs are well forward in, as a slouching or low sitter's
    // are, and a squatter's. The two look the same to the rule, so the preview says so and leaves it to the player (sitWords).
    const thigh = (p, h, k) => { const t = M.sub(p[k], p[h]); return Math.acos(Math.max(-1, Math.min(1, -t[2] / Math.max(1e-6, M.len(t))))); };
    // (a wide straddle isn't: both legs straight, and still standing on them)
    const straight = (p, h, k, n) => { const a = M.sub(p[k], p[h]), b = M.sub(p[n], p[k]), la = M.len(a), lb = M.len(b); return M.dot(a, b) > 0.87 * la * lb && p[h][2] - p[n][2] > 0.45 * (la + lb); };
    const bent = frames.filter(({pts: p}) => Math.min(thigh(p, 23, 25), thigh(p, 24, 26)) > 0.7 && !(straight(p, 23, 25, 27) && straight(p, 24, 26, 28))).length / Math.max(1, frames.length);
    const sat = CAPTURE.seat && !quick && CAPTURE.body && sits !== "stand" ? M.seatFix(frames.map(f => f.pts), M.SIT_RUN, pts.legs, pts.sure, sits === "sit") : [];
    if (pts.guessed && CAPTURE.body && !quick) M.steadyBack(frames.map(f => f.pts), pts.guessed);
    // (0.30) the way they face at the start: from the first frame they're clearly seen (hips their usual width apart),
    // not a blur at the start of a shot, whose guessed facing turned the whole copy sideways
    const hipW = frames.map(fr => Math.hypot(fr.pts[23][0] - fr.pts[24][0], fr.pts[23][1] - fr.pts[24][1])), hipMed = hipW.slice().sort((x, y) => x - y)[hipW.length >> 1] || 0;
    const firstCut = Math.min(frames.length, ...[...(pts.cuts || [])].filter(c => c > 0)), clear0 = hipW.findIndex((w, f) => f < firstCut && w >= 0.6 * hipMed);
    const clear = Math.max(0, clear0);   // (in the first shot: nothing clear there, the first frame)
    const rest = M.headRest(frames.map(f => f.pts)), h0 = frames[clear].heading, body = CAPTURE.body && !quick;   // (quick: only the turn is wanted)
    const lean = body ? M.leanFix(frames.map(f => f.pts)) : null;   // (0.31: the model's usual forward lean taken off)
    const hasHands = !!detail?.some(r => r?.l || r?.r), hasFace = !!detail?.some(r => r?.face);
    const fingerBones = hasHands ? ["l", "r"].flatMap(sd => Object.values(M.FINGER_BONES).flat().map(b => sd + "_" + b)).filter(n => base.at[n] !== undefined) : [];
    const bones = MOTION_BONES.filter(n => base.at[n] !== undefined).concat(fingerBones), q = [], lift = [], turn = [], tx = [], ty = [], face = [];
    // pass 1: each frame's pose from the points, with the limits (0.27: eased into rather than stopped dead)
    let was = 0, hb = h0;
    const P = frames.map((fr0, f) => {
      const fr = f < clear ? frames[clear] : fr0;   // (0.30: before they're clearly seen, as they are when they first are)
      const got = M.fromPoints(base, fr.pts, {rest, feet, lean});
      const limits = S.scene.free ? 0 : body ? M.softClampPose(got.sk, base) : M.clampPose(got.sk, base);
      if (pts.cuts?.has(f)) hb = fr.heading - was;   // (0.29: a cut: the camera moved, not the person, so the turn carries on from where it was)
      was += M.wrap(M.wrap(fr.heading - hb) - was);   // (continuous: a full turn round keeps counting)
      return {sk: got.sk, lift: got.lift, fr, limits, h: was, hb, T: [0, 0]};
    });
    // (0.31) jumps in the body's turn and the hips' height put back now, before the feet and the travel use them
    if (body && P.length > 2) {
      const lifts = M.steadyNumbers(P.map(p => p.lift), 0.03), hs = M.steadyNumbers(P.map(p => p.h), 0.1);
      P.forEach((p, f) => {
        const pi = M.bodyRoot(p.sk);
        if (pi !== undefined && lifts[f] !== p.lift) { const Wd = M.world(p.sk), pp = p.sk.parent[pi]; p.sk.t[pi] = M.add(p.sk.t[pi], M.qrot(pp < 0 ? [0, 0, 0, 1] : M.conj(Wd[pp].q), [0, 0, lifts[f] - p.lift])); }
        p.lift = lifts[f]; p.h = hs[f];
      });
    }
    // (0.55) the way they face the camera, in every shot: the Sim faces the scene's camera as the person faces the
    // video's (their place's own turn is where the camera is). Before, the turn counted from the first clear frame and
    // carried on across each cut, so someone a little turned at the start, or a cut from a new angle, left the Sim facing
    // away while the person faced the camera (Vroom Vroom: 35 to 70 degrees off). Within a shot every turn is kept as it
    // was; each shot is moved as a whole, by how far its turns are from the camera-facing ones in the middle of the shot,
    // so a cut changes the Sim's facing as the video's camera changed.
    const FRONT = -Math.PI / 2;   // (bodyFrame's heading for someone facing the camera)
    if (P.length) {
      const shotOf = new Array(P.length).fill(0);
      for (let f = 1; f < P.length; f++) shotOf[f] = shotOf[f - 1] + (pts.cuts?.has(f) ? 1 : 0);
      for (let s0 = 0, f = 0; f < P.length; s0 = f) {
        while (f < P.length && shotOf[f] === shotOf[s0]) f++;
        const ds = [];
        for (let g = Math.max(s0, clear); g < f; g++) { const d = M.wrap(P[g].fr.heading - FRONT - P[g].h); ds.push(ds.length ? ds[0] + M.wrap(d - ds[0]) : d); }
        if (!ds.length) for (let g = s0; g < f; g++) ds.push(M.wrap(P[g].fr.heading - FRONT - P[g].h));
        ds.sort((x, y) => x - y);
        let off = ds[ds.length >> 1];
        if (s0 > 0) { const jump = P[s0].h + off - P[s0 - 1].h; off -= 2 * Math.PI * Math.round(jump / (2 * Math.PI)); }   // (the short way round at the cut)
        for (let g = s0; g < f; g++) P[g].h += off;
      }
    }
    // pass 1b (0.29): limbs out of view. A hand or foot out of the picture (the model only guesses at it there)
    // doesn't steer the limb: it keeps the pose it last had in view, easing to the Sim's own relaxed pose over a
    // second or so, and eases back into what the video shows when it comes back. With both legs out of view the hips'
    // rise and fall isn't taken from guessed ankles either: the last height seen is kept, easing back to standing
    // over a few seconds.
    const unseen = {}, footSeen = {};
    if (body && pts.length > 1) {
      const SETS = [["l_upperarm", "l_forearm", "l_hand", 13, 15], ["r_upperarm", "r_forearm", "r_hand", 14, 16], ["l_thigh", "l_calf", "l_foot", 25, 27], ["r_thigh", "r_calf", "r_foot", 26, 28]];
      // (out of view: outside the picture, which the anchoring marks as OUT_OF_VIEW. The model's own low "seen" score
      // inside the picture isn't enough: it gives one to crossed legs under a sari, which are plainly there.) Each
      // point eased over seven frames: the upper arm (thigh) goes by the elbow (knee), the rest by the hand (foot).
      const seenOf = i => { const raw = pts.map(f => f[i][3] > OUT_OF_VIEW / 2 ? 1 : 0); return raw.map((_, f) => { let s2 = 0, n = 0; for (let k = -3; k <= 3; k++) if (raw[f + k] !== undefined) { s2 += raw[f + k]; n++; } return s2 / n; }); };
      const sees = SETS.map(([, , , mi, en], k) => { if (sits === "sit" && k > 1) return {m: pts.map(() => 1), e: pts.map(() => 1)};   // (a sitter's legs are placed by M.seatFix, seen or not)
         const m = seenOf(mi), e = seenOf(en); return {m, e: e.map((x, f) => Math.min(x, m[f]))}; });
      SETS.forEach(([a1, b1, c1], k) => {
        const {m, e} = sees[k];
        unseen[a1] = e.filter(x => x < 0.5).length / e.length;
        if (e.every(x => x > 0.999)) return;
        for (const n of [a1, b1, c1]) {
          const b = base.at[n], w = n === a1 ? m : e;
          if (b === undefined || w.every(x => x > 0.999)) continue;
          let hold = null;
          // (0.86, pts.fresh: a music video's new shot is a new moment, so a limb out of view there starts from the
          // relaxed pose, not as last seen in the shot before: Vroom Vroom's singer sat down in a waist-up close-up)
          const fb = P.map((p, f) => { if (pts.fresh && pts.cuts?.has(f)) hold = null; return (hold = w[f] > 0.999 ? p.sk.q[b].slice() : hold ? M.slerp(hold, base.q[b], 0.06) : base.q[b].slice()); });
          P.forEach((p, f) => { if (w[f] < 0.999) p.sk.q[b] = M.slerp(fb[f], p.sk.q[b], w[f]); });
        }
      });
      footSeen.l_foot = sees[2].e; footSeen.r_foot = sees[3].e;
      const legs = sees[2].e.map((x, f) => Math.min(x, sees[3].e[f]));
      if (legs.some(x => x < 0.999)) {
        let hold = 0;
        P.forEach((p, f) => {
          if (pts.fresh && pts.cuts?.has(f)) hold = 0;   // (0.86: as above, a new shot starts standing)
          hold = legs[f] > 0.999 ? p.lift : hold * 0.98;   // (back to standing over about three seconds)
          if (legs[f] >= 0.999) return;
          const want = legs[f] * p.lift + (1 - legs[f]) * hold, Wd = M.world(p.sk), pi = M.bodyRoot(p.sk), pp = p.sk.parent[pi];
          p.sk.t[pi] = M.add(p.sk.t[pi], M.qrot(pp < 0 ? [0, 0, 0, 1] : M.conj(Wd[pp].q), [0, 0, want - p.lift]));
          p.lift = want;
        });
      }
    }
    const turned = (p, v) => { const c = Math.cos(p.h), sn = Math.sin(p.h); return [c * v[0] - sn * v[1], sn * v[0] + c * v[1], v[2]]; };
    const unturned = (p, v) => { const c = Math.cos(-p.h), sn = Math.sin(-p.h); return [c * v[0] - sn * v[1], sn * v[0] + c * v[1], v[2]]; };
    const FEET = ["l_foot", "r_foot"].filter(n => base.at[n] !== undefined && LIMBS[n]);
    // pass 2 (0.27): planted feet stay where they landed and the hips carry the body across the floor (travel), the
    // way a foot-skate clean-up does: a foot is planted while it's within 3.5 cm of the floor (the low tenth of the
    // clip's foot heights) for 2 frames or more; while planted, the travel is what keeps it on its spot
    // (0.31) the path from the picture (cleanTrack's root, the camera standing still), in the Sim's own terms: the
    // way the person faced at the start is the way the Sim faces, so their path turns with them; from the first
    // clear frame. Someone walking towards the camera comes forward, walking away goes back, sideways goes across.
    // (each step turned by its own shot's facing, hb: after a cut the camera looks from somewhere else)
    let path = null;
    if (body && pts.root) {
      let acc = [0, 0];
      path = pts.root.map((v, f) => {
        if (f <= clear) return [0, 0];
        // (0.55: the camera is at the front of the Sim's place, as the turn above has it, so across the picture is the
        // Sim's side to side and away from the camera is their back)
        const rot = Math.PI / 2 - FRONT, cr = Math.cos(rot), sr = Math.sin(rot), d = [v[0] - pts.root[f - 1][0], v[1] - pts.root[f - 1][1]];
        acc = [acc[0] + cr * d[0] - sr * d[1], acc[1] + sr * d[0] + cr * d[1]];
        return acc.slice();
      });
    }
    // (a path no one walks: faster than 2 m a second, or over 6 m deep, is a camera zooming or moving that the background
    // didn't show (a dark set): the planted feet carry the body instead, as before)
    if (path) {
      const fps = MOTION_FPS, ds = pts.root.map(v => v[1]);
      const across0 = !!pts.root.across, fast = path.some((v, f) => f > clear && Math.hypot(v[0] - path[f - 1][0], across0 ? 0 : v[1] - path[f - 1][1]) * fps > 2.0);
      if (fast || (!across0 && Math.max(...ds) - Math.min(...ds) > 6)) path = null;
    }
    const across = !!pts.root?.across;   // (0.55: a camera that moved: the picture gives only across, the planted feet the rest)
    if (path && !(feet && FEET.length && P.length > 2)) P.forEach((p, f) => { p.T = across ? [path[f][0], 0] : path[f].slice(); });
    if (body && feet && FEET.length && P.length > 2) {
      const footAt = (p, n) => turned(p, M.world(p.sk)[base.at[n]].t);
      const zs = P.flatMap(p => FEET.map(n => footAt(p, n)[2])).sort((x, y) => x - y), floor = zs[Math.floor(zs.length * 0.1)];
      const low = P.map(p => FEET.map(n => footAt(p, n)[2] < floor + 0.035));
      const down = low.map((row, f) => row.map((v, k) => v && ((low[f - 1]?.[k]) || (low[f + 1]?.[k]))));
      // (671: how fast each foot goes over the floor, m a second, as far as the picture's path can say: one dragged along isn't planted.
      // It stuck, let go after 18 cm and stuck again, a few times a second)
      const over = FEET.map(n => { const at = path && CAPTURE.easePins ? P.map((p, f) => { const v = footAt(p, n); return [v[0] + path[f][0], across ? 0 : v[1] + path[f][1]]; }) : null;
        return P.map((_, f) => { if (!at) return 0; const a = Math.max(0, f - 1), b = Math.min(P.length - 1, f + 1); return pts.cuts?.has(f) || pts.cuts?.has(b) ? 0 : Math.hypot(at[b][0] - at[a][0], at[b][1] - at[a][1]) / Math.max(1, b - a) * MOTION_FPS; }); });
      const lock = {};
      let cur = [0, 0];
      P.forEach((p, f) => {
        const cands = [];
        if (pts.cuts?.has(f)) for (const n in lock) delete lock[n];   // (0.29: a cut: planted feet plant again, the travel carrying on)
        if (path) cur = across ? [path[f][0], cur[1]] : path[f].slice();   // (0.31: the body goes where the picture has it; planted feet stay put on the floor meanwhile)
        FEET.forEach((n, k) => {
          const at = footAt(p, n);
          // (0.86, pts.fresh, a music video's: a foot out of view isn't planted, so it goes with the body. Held at
          // standing, it sat on the floor and was planted, and the hips' path, from hips the model only guessed in a
          // waist-up close-up, bent the leg out to keep it there: Vroom Vroom's singer splayed her legs)
          if (!down[f][k] || over[k][f] > (lock[n] ? 0.9 : 0.5) || (pts.fresh && footSeen[n] && footSeen[n][f] < 0.5)) { delete lock[n]; return; }
          // (a foot that slides more than 10 cm from its spot, as in a shuffle, lets go and plants again where it is;
          // following the picture's path, 18 cm: a longer hold crossed the legs of someone swaying on the spot)
          if (lock[n] && Math.hypot(at[0] + cur[0] - lock[n][0], at[1] + cur[1] - lock[n][1]) > (path ? 0.18 : 0.10)) delete lock[n];
          if (!lock[n]) lock[n] = [at[0] + cur[0], at[1] + cur[1], floor];
          cands.push([lock[n][0] - at[0], lock[n][1] - at[1]]);
        });
        if (cands.length && (!path || across)) { const y = cands.reduce((s2, c) => s2 + c[1], 0) / cands.length; cur = path ? [cur[0], y] : [cands.reduce((s2, c) => s2 + c[0], 0) / cands.length, y]; }
        p.T = cur.slice(); p.locks = {...lock};
      });
      // (the travel smoothed a little so a change of planted foot doesn't jolt; each planted foot then bent onto its spot)
      const Ts = P.map((_, f) => { let sx = 0, sy = 0, sw = 0; for (let k = -2; k <= 2; k++) { const o = P[f + k]; if (!o) continue; const w = 3 - Math.abs(k); sx += w * o.T[0]; sy += w * o.T[1]; sw += w; } return [sx / sw, sy / sw]; });
      P.forEach((p, f) => { p.T = Ts[f]; p.bent = {}; });
      for (const n of FEET) {   // (671: eased onto its spot while it's still in the air, and off it again: it used to jump there and back in one frame)
        const off = easePins(P.map(p => { const L = p.locks?.[n]; if (!L) return null; const at = footAt(p, n); return [L[0] - p.T[0] - at[0], L[1] - p.T[1] - at[1], L[2] - at[2]]; }), P.map(p => p.locks?.[n]), pts.cuts);
        P.forEach((p, f) => {
          if (!off[f]) return;
          p.bent[n] = true;
          if (M.len(off[f]) > 0.004) M.reach(p.sk, ...LIMBS[n], unturned(p, onFloor(footAt(p, n), off[f], floor)));
        });
      }
    }
    // (0.27) hands brought back out of the chest; then, for every frame, any joint a reach bent past its limit is put
    // back at it (a hard stop only for those: joints already within their range aren't touched again)
    // (0.28) each wrist turned so the palm lies as the person's does, and, from the closer pass, every finger bent
    // (0.87: otherwise a mix of the game's own shapes nearest the person's, naturalHands, and each wrist eased into the
    // bends the game's dances use)
    const hands = style === "game" && detail ? gameHands(detail) : detail && CAPTURE.natural ? naturalHands(detail) : detail;   // (0.30: the game's own hand shapes)
    const gface = style === "game" && hasFace ? gameFace(detail) : null, faceNames = gface ? gface.names : FACE_CHANNELS;   // (0.71: the game's own expressions)
    if (body) P.forEach((p, f) => {
      for (const sd of ["l", "r"]) { M.palmTurn(p.sk, sd, p.fr.pts); if (CAPTURE.wrist) M.easeWrist(p.sk, base, sd); if (hands?.[f]?.[sd]) M.fingerPose(p.sk, sd, hands[f][sd]); }
    });
    let matched = null, pairing = null;
    if (body && style === "game") {
      // (0.91) the moves matched to the game's own dances, on the copy as it was before the pose-to-pose easing
      const lib = CAPTURE.match ? pts.lib : null, before = lib ? P.map(p => lib.bones.map(n => base.at[n] === undefined ? null : p.sk.q[base.at[n]].slice())) : null;
      const keys = gameStyle(P, base, pts.cuts, pts.beats);
      if (lib && keys) { matched = gameMoves(P, base, keys, lib, before, pts.cuts, pts.pairPlan || null); pairing = {lib, base, before, keys}; }   // (1.00: pairing, for copyTogether)
    }
    if (body) for (const p of P) { M.pushOut(p.sk, LIMBS); if (!S.scene.free) p.limits += M.clampPose(p.sk, base); }
    // (0.31) steadied, last: twitches (a joint far off for a frame while the frames either side agree) put back in
    // every bone, the hands' turn (from three noisy points of the hand) smoothed over about five frames, and jumps in
    // the hips' height and the body's turn put back. On the owner's dance clips most of the twitching was the wrists.
    if (body && P.length > 2) {
      for (const n of bones) {
        const i = base.at[n];
        if (i === undefined) continue;
        const st = M.steadyTurns(P.map(p => p.sk.q[i]), /^[lr]_hand$/.test(n) ? 1.0 : 0), leg = /^([lr])_(thigh|calf|foot|toe)/.exec(n);
        P.forEach((p, f) => { if (!leg || !p.bent?.[leg[1] + "_foot"]) p.sk.q[i] = st[f]; });   // (a leg bent onto a planted foot stays as it is)
      }
    }
    // (0.26) how close it comes, frame by frame, on the pose the Sim plays: joint distance after the best fit (3D and
    // across the picture), joints at their limits, limbs through the body, feet sliding while planted, and jitter
    const rep = {err3: 0, err2: 0, n: 0, limits: 0, hits: 0, slide: 0, planted: 0, jitter: 0, jn: 0, frames: frames.length};
    let prevFeet = null, prevJ = null, prevJ2 = null;
    const downs = [[], []], footUp = k => { for (const v of whileDown(downs[k])) { rep.slide += v; rep.planted++; } downs[k] = []; };   // (1080: landing and lifting off left out, as in fixMetrics)
    for (const p of P) {
      const cam = [-Math.cos(p.fr.heading), Math.sin(p.fr.heading), 0];   // (the camera's direction in the person's own space)
      const sc = M.poseScore(p.sk, ref ? M.bodyFrame(ref[P.indexOf(p)], p.fr.heading).pts : p.fr.pts, cam);
      if (sc && isFinite(sc.err3) && isFinite(sc.err2)) { rep.err3 += sc.err3; rep.err2 += sc.err2; rep.n++; }
      rep.limits += p.limits;
      rep.hits += M.bodyHits(p.sk) ? 1 : 0;
      const Wg = M.world(p.sk), placed = v => { const w = turned(p, v); return [w[0] + p.T[0], w[1] + p.T[1], w[2]]; };   // (as the Sim stands: turned and carried)
      const ft = ["l_foot", "r_foot"].map(n => base.at[n] !== undefined ? placed(Wg[base.at[n]].t) : null);
      const lowest = Math.min(...ft.filter(Boolean).map(v => v[2]));
      if (prevFeet) ft.forEach((v, k) => { const u = prevFeet[k]; if (v && u && v[2] < lowest + 0.03 && u[2] < lowest + 0.03) downs[k].push(Math.hypot(v[0] - u[0], v[1] - u[1])); else footUp(k); });
      prevFeet = ft;
      const J = M.SCORE_JOINTS.map(([b]) => base.at[b] !== undefined ? placed(Wg[base.at[b]].t) : null);
      if (prevJ && prevJ2) J.forEach((v, k) => { if (v && prevJ[k] && prevJ2[k]) { rep.jitter += M.len(M.add(M.sub(v, M.scale(prevJ[k], 2)), prevJ2[k])); rep.jn++; } });
      prevJ2 = prevJ; prevJ = J;
      for (const n of bones) {
        const r = p.sk.q[base.at[n]], s2 = Math.hypot(...r) || 1;
        q.push(...r.map(c => Math.max(-10000, Math.min(10000, Math.round(c / s2 * 1e4)))));
      }
      lift.push(Math.max(-3000, Math.min(3000, Math.round(p.lift * 1000))));
      turn.push(Math.max(-63000, Math.min(63000, Math.round(p.h * 1000))));
      tx.push(Math.max(-100000, Math.min(100000, Math.round(p.T[0] * 1000)))); ty.push(Math.max(-100000, Math.min(100000, Math.round(p.T[1] * 1000))));
      if (hasFace) { const fi = P.indexOf(p), fv = (gface ? gface.rows[fi] : detail[fi]?.face) || {}; for (const n of faceNames) face.push(Math.max(-3000, Math.min(3000, Math.round((fv[n] || 0) * 1000)))); }
    }
    footUp(0); footUp(1);
    const report = {err3: rep.n ? rep.err3 / rep.n : null, err2: rep.n ? rep.err2 / rep.n : null, limits: rep.frames ? rep.limits / rep.frames : 0,
                    hits: rep.frames ? rep.hits / rep.frames : 0, slide: rep.planted ? rep.slide / rep.planted : 0, planted: rep.planted, jitter: rep.jn ? rep.jitter / rep.jn : 0, frames: rep.frames};
    if (keepReport) MOTION_REPORTS.set(a?.rec?.guid || "", report);
    const travels = tx.some(Boolean) || ty.some(Boolean);
    if (detail) report.hands = detail.handsSeen ?? null, report.face = detail.faceSeen ?? null;
    if (matched) report.matched = matched;
    report.unseenArms = Math.max(unseen.l_upperarm || 0, unseen.r_upperarm || 0); report.unseenLegs = Math.max(unseen.l_thigh || 0, unseen.r_thigh || 0);
    report.dimLegs = (pts.sure || []).filter(v => v < 0.5 && v > OUT_OF_VIEW / 2).length / Math.max(1, pts.length);   // (1032: in the picture, but guessed at)
    report.dimLeg = Math.max(...[25, 26].map(i => pts.filter(p => p[i][3] < 0.5 && p[i][3] > OUT_OF_VIEW / 2).length)) / Math.max(1, pts.length);   // (1057: one of them)
    report.feetOut = pts.feetOut || 0;
    if (!sits) report.sat = sat.filter(w => w > 0.5).length / Math.max(1, frames.length), report.bent = bent;
    const cutList = [...(pts.cuts || [])].filter(c => c > 0 && c < turn.length).sort((x, y) => x - y).slice(0, 400);   // (0.55: where the shots change, so nothing is blended across them)
    const res = {fps: MOTION_FPS, bones, q, lift, turn, ...(style === "game" ? {style: "game"} : {}), ...(travels ? {x: tx, y: ty} : {}), ...(cutList.length ? {cuts: cutList} : {}), ...(hasFace ? {face: {names: faceNames.slice(), v: face}} : {}), report};
    if (pairing) Object.defineProperty(res, "pairing", {value: pairing});   // (not kept: left out when the motion is copied or saved)
    return res;
  }
  // (0.28) the closer pass, for the people being copied: each frame, a square round each wrist for MediaPipe's hand model
  // (its 21 points give every finger's bend) and, if asked, one round the head for the face model (its 52 face
  // movements); then each value smoothed over the clip, gaps filled between the frames where it was seen
  async function handModel() {
    return mpAside("HandLandmarker",
      {baseOptions: {modelAssetPath: "/studio/lib/hand_landmarker.task", delegate: "CPU"}, runningMode: "IMAGE", numHands: 2, minHandDetectionConfidence: 0.3, minHandPresenceConfidence: 0.3});
  }
  async function faceMoveModel() {
    return mpAside("FaceLandmarker",
      {baseOptions: {modelAssetPath: "/studio/lib/face_landmarker.task", delegate: "CPU"}, runningMode: "IMAGE", numFaces: 1, minFaceDetectionConfidence: 0.3, outputFaceBlendshapes: true,
       outputFacialTransformationMatrixes: true});   // (0.30: the head's turn too)
  }
  // the face's movements as the Sim's own face shapes (-1 to 1; the same shapes the game's expressions and Face sliders
  // use), from MediaPipe's names (theirs are from the person's point of view, as ours are). Which way each shape goes
  // is the game's: its own expressions have surprise at brows -1 and frown at +0.7 (so up is negative), kiss and wink at
  // eyelids +1 (closed), laughing and yelling at jaw +1 (open), and pout at lips +1
  const faceFrom = b => {
    const g = n => b[n] || 0, c = v => Math.max(-1, Math.min(1, v));
    return {l_brow: c(g("browDownLeft") - g("browInnerUp") * 0.5 - g("browOuterUpLeft")), r_brow: c(g("browDownRight") - g("browInnerUp") * 0.5 - g("browOuterUpRight")),
            l_eye: c(g("eyeBlinkLeft") - 0.5 * g("eyeWideLeft")), r_eye: c(g("eyeBlinkRight") - 0.5 * g("eyeWideRight")),
            l_ycorner: c(g("mouthSmileLeft") - g("mouthFrownLeft")), r_ycorner: c(g("mouthSmileRight") - g("mouthFrownRight")),
            zb_mouth: c(g("jawOpen")), zt_mouth: c(0.5 * (g("mouthUpperUpLeft") + g("mouthUpperUpRight")) + 0.7 * g("mouthPucker")),
            l_cheekpuff: c(g("cheekPuff")), r_cheekpuff: c(g("cheekPuff")), l_scrunch: c(g("noseSneerLeft")), r_scrunch: c(g("noseSneerRight")),
            // (0.30) where they look: to their left (the left eye looking out, the right one in) and up; ours, not a
            // face shape, drawn by sliding the eye texture as the game does (s3view gaze)
            look_x: c(0.7 * (g("eyeLookOutLeft") + g("eyeLookInRight") - g("eyeLookInLeft") - g("eyeLookOutRight"))),
            look_y: c(0.7 * (g("eyeLookUpLeft") + g("eyeLookUpRight") - g("eyeLookDownLeft") - g("eyeLookDownRight")))};
  };
  const FACE_CHANNELS = ["l_brow", "r_brow", "l_eye", "r_eye", "l_ycorner", "r_ycorner", "zb_mouth", "zt_mouth", "l_cheekpuff", "r_cheekpuff", "l_scrunch", "r_scrunch", "look_x", "look_y"];
  // (0.58) A second, harder look at the frames of a chosen person that can't be right, before their movement is made.
  // Suspect (sizes taken shot by shot): the body collapsed, torso under 45% and the whole body under 60% of their
  // usual size in the picture (the model lost them and guessed; a bow only shrinks the torso); an arm or leg longer
  // than it can be (1.35 times its usual longest); a joint that leaps out and straight back (over 0.9 of a torso from
  // both frames either side while those agree); and short gaps inside a shot where they weren't found (up to 1.5 s). Each is looked at again with the heavy model, on a
  // square round where the frames either side put them: as it is, wider, brightened (dark clothes on a dark set),
  // and mirrored (the model's own second opinion on left and right). The answer kept is the one closest to what the
  // frames either side say (in torso lengths), if it's close enough; a suspect frame nothing explains is dropped,
  // and filled from either side like a frame where they weren't seen. The Golden run measured this (README 0.58).
  // Turned over: head down all of a sudden (turnedOver).
  const LIMB2D = [[11, 13], [13, 15], [12, 14], [14, 16], [23, 25], [25, 27], [24, 26], [26, 28]];
  const BODY12 = [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28];
  // (28 Dec) The frames someone is head down in by mistake, as when two dancers cross: the model takes the other one, or lays the body on the wrong
  // way up. A cartwheel, a deep bow or a handstand is turned into, and passes through sideways; a mistake is there from one frame to the next, or
  // comes out of nowhere after they were out of sight. (The back by the model's 3D points: in the picture alone, one bent towards the camera flips too)
  // Someone head down again and again in a shot (airflares, a second or more of it in all) does it on purpose: the model misses half of those fast turns.
  // f: each frame's points, good: the ones to go by, shot: each frame's shot. true for each such frame.
  // (1531) and it isn't passed through: a kicked handstand or a flip can turn over 600 degrees a second, and thrown out they were. The biggest step from
  // one frame to the next tells: 40 degrees at that speed, most of the way over for a mistake
  const OVER = {jump: 120 * Math.PI / 180, step: 75 * Math.PI / 180, within: 0.2, away: 0.5, lasts: 1, often: 0.15};
  function turnedOver(f, good, shot, step) {
    const n = f.length, out = new Array(n).fill(false), W = Math.max(1, Math.round(OVER.within / step)), AWAY = Math.round(OVER.away / step), LAST = Math.round(OVER.lasts / step);
    const back = f.map((p, k) => { if (!good[k] || !(p?.w?.length >= 29)) return null; const v = [0, 1, 2].map(c => p.w[11][c] + p.w[12][c] - p.w[23][c] - p.w[24][c]), l = Math.hypot(...v); return l > 1e-6 ? v.map(x => x / l) : null; });   // (y down)
    const turn = (a, b) => Math.acos(Math.max(-1, Math.min(1, back[a][0] * back[b][0] + back[a][1] * back[b][1] + back[a][2] * back[b][2])));
    const sudden = (x, y) => {
      let p = Math.min(x, y);
      for (let q = p + 1; q <= Math.max(x, y); q++) if (back[q]) { if (turn(p, q) > OVER.step * (q - p)) return true; p = q; }
      return false;
    };
    const headDown = k => f[k].w[0][1] > (f[k].w[11][1] + f[k].w[12][1]) / 2;
    const whole = k => { const w = f[k].w; return headDown(k) && (w[27][1] + w[28][1]) / 2 < (w[23][1] + w[24][1]) / 2; };   // (the head below the shoulders and the feet above the hips)
    const over = {}, had1 = {};
    back.forEach((v, k) => { if (v) { had1[shot[k]] = (had1[shot[k]] || 0) + 1; if (v[1] > 0.5 && headDown(k)) over[shot[k]] = (over[shot[k]] || 0) + 1; } });
    for (let a = 0; a < n; a++) {
      if (!back[a] || back[a][1] <= 0 || over[shot[a]] >= Math.max(LAST, OVER.often * had1[shot[a]])) continue;
      let b = a, whole1 = 0, had = 0;
      for (let k = a; k < n && shot[k] === shot[a] && k - b <= AWAY; k++) if (back[k]) { if (back[k][1] <= 0) { if (k - b > W) break; continue; } b = k; had++; if (whole(k)) whole1++; }   // (the odd frame read upright in the middle of a handstand doesn't end it)
      // (how it began, and how it ended: "jump", "away" (out of sight before), "edge" (the shot's), or turned into)
      const side = (k, d) => {
        let g = k + d;
        while (g >= 0 && g < n && shot[g] === shot[k] && !back[g]) g += d;
        if (g < 0 || g >= n || shot[g] !== shot[k]) return "edge";
        if (Math.abs(g - k) > AWAY) return "away";
        for (let x = g; x >= 0 && x < n && shot[x] === shot[k] && Math.abs(x - g) < W; x += d) if (back[x] && back[x][1] <= 0) for (let y = k; y >= a && y <= b && Math.abs(y - x) <= W; y -= d) if (back[y] && turn(x, y) > OVER.jump && sudden(x, y)) return "jump";
        return "turn";
      };
      const ends = [side(a, -1), side(b, 1)], long = b - a + 1 >= LAST && whole1 >= 0.7 * had;
      if (!long && !ends.includes("turn") && (ends.includes("jump") || ends[0] === "away" && ends[1] === "away")) for (let k = a; k <= b; k++) if (back[k]?.[1] > 0) out[k] = true;
      a = b;
    }
    return out;
  }
  // the frames that can't be right, and why ("collapsed", "alone", "limb", "leap", "turned", "leaving", "gap", "tail"), with what the second look needs
  // (W, H: the picture's size in pixels)
  function suspectFrames(tr, W, H, step = 1 / MOTION_FPS) {
    const n = tr.f.length, px = (p, i) => [p.img[i][0] * W, p.img[i][1] * H];
    const shot = new Array(n).fill(0);
    for (let f = 1; f < n; f++) shot[f] = shot[f - 1] + (tr.cuts?.has(f) ? 1 : 0);
    const torso = p => { const a = px(p, 11), b = px(p, 12), c = px(p, 23), d = px(p, 24); return Math.hypot((a[0] + b[0] - c[0] - d[0]) / 2, (a[1] + b[1] - c[1] - d[1]) / 2); };
    const med = arr => { const s2 = arr.filter(x => x > 0).sort((x, y) => x - y); return s2.length ? s2[s2.length >> 1] : 0; };
    const T = tr.f.map(p => p?.img?.length === 33 ? torso(p) : 0);
    if (!med(T)) return null;
    const pct = (arr, q) => { const s2 = arr.filter(x => x > 0).sort((x, y) => x - y); return s2.length ? s2[Math.min(s2.length - 1, Math.floor(q * s2.length))] : 0; };
    const limbLen = (p, a, b) => Math.hypot(px(p, a)[0] - px(p, b)[0], px(p, a)[1] - px(p, b)[1]);
    const tall = p => { const ys = BODY12.map(i => p.img[i][1] * H), xs = BODY12.map(i => p.img[i][0] * W); return Math.max(Math.max(...ys) - Math.min(...ys), Math.max(...xs) - Math.min(...xs)); };
    // (sizes shot by shot: a close-up and a wide shot of the same person differ several times over. A shot with too few
    // frames of them to say takes the whole clip's.)
    const sizes = frames => { const ps = frames.map(f => tr.f[f]).filter(p => p?.img?.length === 33);
      return {T: med(ps.map(torso)), tall: med(ps.map(tall)), top: LIMB2D.map(([a, b]) => pct(ps.map(p => limbLen(p, a, b)), 0.9)), n: ps.length}; };
    const all = sizes([...Array(n).keys()]), byShot = new Map();
    for (let f = 0; f < n; f++) { if (!byShot.has(shot[f])) byShot.set(shot[f], []); byShot.get(shot[f]).push(f); }
    const sz = new Map([...byShot].map(([k, fs]) => { const z = sizes(fs); return [k, z.n >= 6 && z.T ? z : all]; }));
    const mT = f => sz.get(shot[f]).T;
    const good = new Array(n).fill(false), why = new Array(n).fill(""), small = new Array(n).fill(false);
    // (634) found for a frame or two with nobody for a third of a second either side: usually the model's guess at something
    // else. One such frame, lying flat, had the JumpStyle Sim on the floor for the rest of the clip; it's looked at again,
    // and doesn't count as finding them for the frames round it
    const LONE = 5, alone = new Array(n).fill(false);
    for (let f = 0; f < n; f++) {
      if (!tr.f[f] || (f && tr.f[f - 1] && shot[f - 1] === shot[f])) continue;
      let e = f;
      while (e + 1 < n && tr.f[e + 1] && shot[e + 1] === shot[f]) e++;
      const none = (a, b) => { let k = 0; for (let g = a; g >= 0 && g < n && shot[g] === shot[f] && !tr.f[g]; g += b) k++; return k; };
      if (e - f < 2 && none(f - 1, -1) >= LONE && none(e + 1, 1) >= LONE) for (let g = f; g <= e; g++) alone[g] = true;
    }
    for (let f = 0; f < n; f++) {
      const p = tr.f[f];
      if (!p?.img || p.img.length !== 33) continue;
      // (a bow or a crouch shrinks the torso, so collapsed means the whole body shrank too)
      const z = sz.get(shot[f]), medT = z.T;
      // (634: nor does anyone shrink to under two fifths of their size, whatever the torso says)
      const fell = T[f] < 0.45 * medT && tall(p) < 0.6 * z.tall;
      if (fell || tall(p) < 0.4 * z.tall) { why[f] = "collapsed"; small[f] = T[f] >= 0.2 * tall(p); continue; }   // (902: small, but a body's own shape)
      if (alone[f]) { why[f] = "alone"; continue; }
      if (LIMB2D.some(([a, b], j) => z.top[j] > 0 && limbLen(p, a, b) > 1.35 * z.top[j])) { why[f] = "limb"; continue; }
      // (a leap: a joint far from both frames either side while they agree with each other: out and straight back, not
      // a fast arm swinging through)
      const q0 = tr.f[f - 1], q1 = tr.f[f + 1];
      if (q0?.img?.length === 33 && q1?.img?.length === 33 && shot[f - 1] === shot[f] && shot[f + 1] === shot[f]
          && BODY12.some(i => { const a = [q0.img[i][0] * W, q0.img[i][1] * H], b = [q1.img[i][0] * W, q1.img[i][1] * H], c = px(p, i);
            return Math.hypot(a[0] - b[0], a[1] - b[1]) < 0.5 * medT && Math.min(Math.hypot(c[0] - a[0], c[1] - a[1]), Math.hypot(c[0] - b[0], c[1] - b[1])) > 0.9 * medT; })) { why[f] = "leap"; continue; }
      good[f] = true;
    }
    turnedOver(tr.f, good, shot, step).forEach((bad, f) => { if (bad) { why[f] = "turned"; good[f] = false; } });
    // (931) the last frames before half a second or more without them, as when they go behind someone: a body turned over
    // from how it was in the second before is the other person or a guess, and its pose would be held until they're back
    const LAST = 5, AWAY = 8, up = p => { const q = [11, 12, 23, 24].map(i => px(p, i)); return [q[0][0] + q[1][0] - q[2][0] - q[3][0], q[0][1] + q[1][1] - q[2][1] - q[3][1]]; };
    for (let f = LAST; f < n - AWAY; f++) {
      if (!good[f] || shot[f + AWAY] !== shot[f] || tr.f.slice(f + 1, f + 1 + AWAY).some(Boolean)) continue;
      const was = [0, 0];
      for (let g = Math.max(0, f - LAST - 14); g <= f - LAST; g++) if (good[g] && shot[g] === shot[f]) up(tr.f[g]).forEach((x, i) => { was[i] += x; });
      for (let g = f; g > f - LAST; g--) if (good[g] && shot[g] === shot[f]) { const u = up(tr.f[g]); if (u[0] * was[0] + u[1] * was[1] < 0) { why[g] = "leaving"; good[g] = false; } }
    }
    // (902: really that small, perhaps, only where it lasts: for a frame or two among good ones it's a wrong guess)
    for (let f = 0, e; f < n; f = e + 1) { e = f; if (!small[f]) continue; while (e + 1 < n && small[e + 1] && shot[e + 1] === shot[f]) e++; if (e - f + 1 < SURE_RUN) small.fill(false, f, e + 1); }
    const todo = [], dir = new Array(n).fill(0);
    for (let f = 0; f < n; f++) {
      if (why[f]) todo.push(f);
      else if (!tr.f[f]) {   // (not found: a short gap inside the shot, with them found on both sides)
        let a = f - 1, b = f + 1;
        const has = g => tr.f[g] && !alone[g];
        while (a >= 0 && !has(a) && shot[a] === shot[f]) a--;
        while (b < n && !has(b) && shot[b] === shot[f]) b++;
        const inA = a >= 0 && has(a) && shot[a] === shot[f], inB = b < n && has(b) && shot[b] === shot[f];
        if (inA && inB && (b - a) * step <= 1.5) { why[f] = "gap"; todo.push(f); }
        // (lost at the start or end of a shot: looked for up to 2 s from where they were last seen, frame by frame, so
        // the Sim only eases to a relaxed stance if they've really gone)
        else if ((inA && !inB && (f - a) * step <= 2) || (inB && !inA && (b - f) * step <= 2)) { why[f] = "tail"; dir[f] = inA ? 1 : -1; todo.push(f); }
      }
    }
    return {todo, why, good, shot, mT, torso, tall, px, dir, small};
  }
  async function secondLook(v, tr, from, step, job = {off: false}, tick = null) {
    const n = tr.f.length, W = v.videoWidth, H = v.videoHeight, sf = suspectFrames(tr, W, H, step);
    if (!sf) return {suspect: 0, fixed: 0, dropped: 0, found: 0};
    const {todo, why, good, shot, mT, torso, tall, dir, small} = sf;
    // (where the frames either side put them: their 33 points straight between the nearest good frames in this shot)
    const expect = f => {
      let a = f - 1, b = f + 1;
      while (a >= 0 && !(good[a] && shot[a] === shot[f])) a--;
      while (b < n && !(good[b] && shot[b] === shot[f])) b++;
      const A = a >= 0 ? tr.f[a] : null, B = b < n ? tr.f[b] : null;
      if (!A && !B) return null;
      if (!A || !B) return {img: (A || B).img, span: Math.abs(f - (A ? a : b)), one: true};
      const w = (f - a) / (b - a);
      return {img: A.img.map((q, i) => [q[0] + (B.img[i][0] - q[0]) * w, q[1] + (B.img[i][1] - q[1]) * w]), span: Math.min(f - a, b - f), one: false};
    };
    const gap = (p, E, f) => BODY12.reduce((t, i) => t + Math.hypot((p.img[i][0] - E.img[i][0]) * W, (p.img[i][1] - E.img[i][1]) * H), 0) / BODY12.length / mT(f);
    const lost = f => why[f] === "gap" || why[f] === "tail";
    const res = {suspect: todo.filter(f => !lost(f)).length, fixed: 0, dropped: 0, found: 0, gaps: todo.filter(lost).length, frames: []};
    // (tails in order away from where they were last seen, so each frame found is the next one's guide; a tail stops at
    // the first frame where they aren't found)
    const order = [...todo.filter(f => why[f] !== "tail"), ...todo.filter(f => dir[f] === 1).sort((x, y) => x - y), ...todo.filter(f => dir[f] === -1).sort((x, y) => y - x)];
    const stopped = new Set(), key = f => shot[f] + ":" + dir[f];
    if (!todo.length) return res;
    let fine = null;
    // (902) a doubtful frame with no good one in its shot to go by, or someone much smaller for a while than in the rest
    // of it (further off, or curled up): looked at again where they were found, at the size they were found, and kept if
    // the heavy model sees the same body there and is sure of it
    const holdsUp = async f => {
      const p = tr.f[f], size = Math.max(torso(p), tall(p) / 3.2), hx = (p.img[23][0] + p.img[24][0]) / 2 * W, hy = (p.img[23][1] + p.img[24][1]) / 2 * H;
      await seekTo(v, from + f * step);
      let best = null, bd = 0.35;
      for (const sd of [3.4 * size, 5.1 * size]) for (const c of await lookClose(v, hx, hy - 0.2 * size, sd, fine)) {
        if (c.img.length !== 33 || !sanePose(c, W / H) || sureOf(c) < SURE) continue;
        const d = gap(c, p, f) * mT(f) / size;   // (in their own size there, not the shot's)
        if (d < bd) { bd = d; best = c; }
      }
      if (!best) return false;
      tr.f[f] = {...p, ...best, again: why[f]}; good[f] = true; res.fixed++;   // (the doubtful frames next to it now have one to go by)
      return true;
    };
    try {
      fine = await poseWorkers("IMAGE", 2, CAPTURE.heavy, 1).catch(() => poseModel("IMAGE", 2, false));
      for (let q = 0; q < order.length; q++) {
        if (job.off) return res;
        while (document.hidden && !job.off) await new Promise(r => setTimeout(r, 400));
        tick?.(q, order.length);
        const f = order[q];
        if (why[f] === "tail" && (stopped.has(key(f)) || !(tr.f[f - dir[f]] && shot[f - dir[f]] === shot[f]))) continue;   // (a tail goes one frame at a time from where they were)
        const E = expect(f);
        if (!E) { if (!lost(f) && !(await holdsUp(f))) { tr.f[f] = null; res.dropped++; } continue; }
        await seekTo(v, from + f * step);
        const medT = mT(f), hx = (E.img[23][0] + E.img[24][0]) / 2 * W, hy = (E.img[23][1] + E.img[24][1]) / 2 * H, side = 3.4 * medT;
        const cands = [];
        for (const [sd, lift, flip] of [[side, false, false], [side * 1.5, false, false], [side, true, false], [side, false, true]]) {
          for (const c of await lookClose(v, hx, hy - 0.2 * medT, sd, fine, sd, lift, flip)) if (c.img.length === 33 && sanePose(c, W / H)) cands.push(c);
        }
        const keepAt = (why[f] === "gap" ? 0.25 : why[f] === "tail" ? 0.3 : E.one ? 0.45 : 0.35) + 0.03 * Math.min(E.span, 5);   // (further from good frames: a little more room; a gap, found from nothing, less)
        const tE = torso({img: E.img});
        let best = null, bd = Infinity;
        for (const c of cands) { const d = gap(c, E, f), tc = torso(c); if (d < bd && tc >= 0.7 * tE && tc <= 1.4 * tE) { bd = d; best = c; } }   // (their own size there, not someone nearer or further away)
        const was = tr.f[f] && !lost(f) ? gap(tr.f[f], E, f) : Infinity;
        if (best && bd < keepAt && bd < was) {
          tr.f[f] = {...(tr.f[f] || {}), ...best, again: why[f]};
          if (why[f] === "tail") good[f] = true;   // (the next frame of the tail is guided by this one)
          res[lost(f) ? "found" : "fixed"]++;
        } else if (why[f] === "tail") stopped.add(key(f));
        else if (!lost(f) && !(small[f] && await holdsUp(f))) { tr.f[f] = null; res.dropped++; }
        res.frames.push([f, why[f], best ? +bd.toFixed(3) : null]);
      }
    } finally { if (fine) try { fine.close(); } catch {} }
    return res;
  }
  // (0.59) Back turned or facing? The pose model sometimes believes someone's back is to the camera while they face it:
  // then its depth and its left and right are both the wrong way round, and the Sim faces the wrong way with its knees
  // bending backwards. Its own points can't tell (they agree with its belief), so the face model is asked instead, on a
  // square round the head every third frame. Where the body says plainly it's a back (within 60 degrees of facing away)
  // and three looks in four find a face, that stretch is turned round properly: depth reversed and left and right swapped
  // (MIRROR_PT), which keeps every point where it is in the picture. Works on the copy of the track secondLook uses.
  // (1812) The other way about, someone facing the camera turned round because no face was found, is gone: a face against
  // the light, blurred, bowed or under a cap isn't found either, and in six parts of two freely licensed dances every
  // stretch it turned was facing the camera. Asking for hair where the face would be didn't cure it (a dark or bowed face
  // reads as hair): studio/README.md, 1812.
  // (B: what took the camera's turn out of this frame. The way they faced was read as the camera saw it, so it's turned about there, not in
  // the way the camera looked when the shot began: 2207, off by twice the turn)
  const otherWay = (p, B = null) => ({...p, w: p.w.map((_, i) => {
    const q = p.w[MIRROR_PT[i]]; if (!B) return [q[0], q[1], -q[2], q[3]];
    const far = 2 * (q[0] * B[0][2] + q[1] * B[1][2] + q[2] * B[2][2]); return [0, 1, 2].map(k => q[k] - far * B[k][2]).concat(q[3]);
  }), img: p.img?.map((_, i) => p.img[MIRROR_PT[i]]) ?? null, turned: true});
  // (1812) "Turn them round", the player's own word for it: frames a to b of a copy of the track the other way about, with the hands
  // already found there (d, detailPass's) given to the other side. The reading often turns about by itself for some frames, so each shot
  // is first split into its two ways (the split a body could really move through), and the way most of it is read is the one turned:
  // the rest is the right way already. An end put within 0.6 s of where the reading turned about is moved there.
  function turnRound(tr, d = null, a = 0, b = Infinity) {
    const n = tr.f.length, way = tr.f.map(p => p?.w?.length >= 33 ? M.bodyFrame(p.w).heading : null), as = tr.f.map((p, f) => way[f] === null ? null : [way[f], M.bodyFrame(otherWay(p, tr.back?.[f]).w).heading]);
    const split = (from, to) => {   // (each frame's way, 0 or 1, by the least turning; changing way costs 0.8 rad)
      const all = []; for (let f = from; f < to; f++) if (as[f]) all.push(f);
      // (only by frames that two of the three either side of them agree with: an odd one, side on, can lead from one way to the other)
      const agree = all.filter((f, k) => all.slice(Math.max(0, k - 3), k + 4).filter(g => g !== f && Math.abs(M.wrap(way[g] - way[f])) < 0.8).length >= 2), at = agree.length ? agree : all;
      const back = []; let cost = [0, 0];
      at.forEach((f, k) => { if (!k) return; const step = [0, 1].map(s => [0, 1].map(p => cost[p] + Math.abs(M.wrap(as[f][s] - as[at[k - 1]][p])) + (s === p ? 0 : 0.8))); back[k] = step.map(([x, y]) => +(y < x)); cost = step.map(c => Math.min(...c)); });
      const out = new Map(); let s = +(cost[1] < cost[0]);
      for (let k = at.length - 1; k >= 0; k--) { out.set(at[k], s); if (k) s = back[k][s]; }
      let q = 0;   // (the odd ones: whichever way is nearer the frame beside them)
      return all.map(f => { while (q < at.length - 1 && at[q + 1] <= f) q++; const g = at[q], by = as[g][out.get(g)]; return [f, out.get(f) ?? +(Math.abs(M.wrap(as[f][1] - by)) < Math.abs(M.wrap(as[f][0] - by)))]; });
    };
    const cuts = [0, ...[...(tr.cuts || [])].filter(c => c > 0 && c < n).sort((x, y) => x - y), n], ways = new Map(cuts.slice(1).flatMap((c, k) => split(cuts[k], c)));
    const turns = cuts.slice(); { let run = 0, was = null; for (const [f, s] of ways) { if (was !== null && s !== ways.get(was)) { if (run >= 8) turns.push(f); run = 0; } run++; was = f; } }
    const near = f => turns.filter(x => Math.abs(x - f) <= 9).sort((x, y) => Math.abs(x - f) - Math.abs(y - f))[0] ?? f;
    const a1 = a <= 0 ? 0 : near(a), b1 = b >= n - 1 ? n : near(b + 1);   // (b1: the first frame after it)
    [a, b] = b1 - a1 > MOTION_FPS ? [a1, b1] : [Math.max(0, a), Math.min(n, b + 1)];
    const turn = new Set();
    cuts.slice(1).forEach((c, k) => { const own = [...ways].filter(([f]) => f >= Math.max(a, cuts[k]) && f < Math.min(b, c)), most = +(2 * own.filter(x => x[1]).length > own.length); for (const [f, s] of own) if (s === most) turn.add(f); });
    const other = r => r && {...r, ...Object.fromEntries(["", "Seen", "Palm"].flatMap(k => [["l" + k, r["r" + k]], ["r" + k, r["l" + k]]]).filter(([, v]) => v !== undefined))};
    return {a, b, track: {...tr, f: tr.f.map((p, f) => turn.has(f) ? otherWay(p, tr.back?.[f]) : p), hands: tr.hands?.map((h, f) => turn.has(f) && h ? {...h, l: h.r, r: h.l} : h)},
            detail: d && Object.assign(d.map((r, f) => turn.has(f) ? other(r) : r), {handsSeen: d.handsSeen, faceSeen: d.faceSeen})};
  }
  async function facingCheck(v, tr, from, step, job = {off: false}) {
    const n = tr.f.length, W = v.videoWidth, H = v.videoHeight, res = {looked: 0, turned: 0, stretches: 0};
    const shot = new Array(n).fill(0);
    for (let f = 1; f < n; f++) shot[f] = shot[f - 1] + (tr.cuts?.has(f) ? 1 : 0);
    const belief = tr.f.map(p => { if (!p?.w || p.w.length < 33) return null; const a = M.wrap(M.bodyFrame(p.w).heading + Math.PI / 2); return Math.abs(a) < Math.PI / 3 ? "front" : Math.abs(a) > 2 * Math.PI / 3 ? "back" : null; });
    const saw = new Array(n).fill(null);   // ("face", "noface" or null: not asked, or the head too small to say)
    if (!belief.includes("back")) return res;
    let fm = null;
    const cv = document.createElement("canvas"); cv.width = cv.height = 256;
    const g = cv.getContext("2d", {willReadFrequently: true});
    try {
      fm = await faceModelOnce();
      for (let f = 0; f < n; f += 3) {
        if (job.off) return res;
        const p = tr.f[f];
        if (belief[f] !== "back" || !p?.img || p.img.length < 33) continue;
        // (the head in the picture and the model sure of it: a head cut off at the top, or behind someone, isn't a back)
        if ([0, 7, 8].some(i => p.img[i][0] < 0.02 || p.img[i][0] > 0.98 || p.img[i][1] < 0.02 || p.img[i][1] > 0.98 || (p.w?.[i]?.[3] ?? 1) < 0.5)) continue;
        const hx = [0, 7, 8].map(i => p.img[i][0] * W), hy = [0, 7, 8].map(i => p.img[i][1] * H);
        const ear = Math.hypot((p.img[7][0] - p.img[8][0]) * W, (p.img[7][1] - p.img[8][1]) * H), sh = Math.hypot((p.img[11][0] - p.img[12][0]) * W, (p.img[11][1] - p.img[12][1]) * H);
        const head = Math.max(ear, 0.45 * sh);
        if (head < 22) continue;   // (too small to say)
        const cx = hx.reduce((a, b) => a + b) / 3, cy = hy.reduce((a, b) => a + b) / 3, side = 2.8 * head;
        await seekTo(v, from + f * step);
        const look = async lift => {
          g.fillStyle = "#000"; g.fillRect(0, 0, 256, 256);
          if (lift) g.filter = "brightness(1.8) contrast(1.3)";
          g.drawImage(v, cx - side / 2, cy - side / 2, side, side, 0, 0, 256, 256);
          g.filter = "none";
          return ((await fm.detect(cv)).faceLandmarks || []).filter(L => { const x = L[1].x, y = L[1].y; return x > 0.2 && x < 0.8 && y > 0.15 && y < 0.85; });   // (a face round the middle: theirs, not a neighbour's)
        };
        saw[f] = (await look(false)).length || (await look(true)).length ? "face" : "noface"; res.looked++;   // (the second look brightened)
      }
    } catch (e) { console.warn("facing check:", e); return res; }
    // stretches inside a shot where the body's belief holds; turned round where the face plainly disagrees
    for (let a = 0; a < n;) {
      if (belief[a] !== "back") { a++; continue; }
      let b = a;
      // (through frames where they weren't found, or a moment side on of up to 3 frames: one stretch, not several
      // too short to say anything)
      for (;;) {
        let c = b + 1, side = 0;
        while (c < n && shot[c] === shot[a] && tr.f[c] && !belief[c] && side < 4) { c++; side++; }
        if (c < n && shot[c] === shot[a] && (belief[c] === belief[a] || !tr.f[c]) && side <= 3) {
          if (!tr.f[c]) { let e = c; while (e < n && !tr.f[e] && shot[e] === shot[a]) e++; if ((e - c) * step > 1) break; }   // (not across a long absence)
          b = c;
        } else break;
      }
      const looks = saw.slice(a, b + 1).filter(Boolean), against = looks.filter(x => x === "face").length;
      const found = tr.f.slice(a, b + 1).filter(Boolean).length;
      if (found * step >= 0.6 && looks.length >= 3 && against >= 0.75 * looks.length) {   // (0.6 s of them actually seen; three looks in four)
        for (let f = a; f <= b; f++) {
          const p = tr.f[f];
          if (!p?.w || !p.img) continue;
          tr.f[f] = otherWay(p, tr.back?.[f]);
          res.turned++;
        }
        res.stretches++;
      }
      a = b + 1;
    }
    return res;
  }
  async function detailPass(v, track, from, step, opts, job = {off: false}) {
    const W = v.videoWidth, H = v.videoHeight, cv = document.createElement("canvas"), out = [];
    cv.width = cv.height = 256;
    const g = cv.getContext("2d", {willReadFrequently: true});
    const crop = (cx, cy, side, bright = false) => { g.filter = bright ? "brightness(1.9) contrast(1.15)" : "none"; g.fillStyle = "#000"; g.fillRect(0, 0, 256, 256); g.drawImage(v, cx - side / 2, cy - side / 2, side, side, 0, 0, 256, 256); g.filter = "none"; };
    // (0.61 measuring: opts.tries, the looks taken at each hand and the face, in order, until one finds it:
    // {side: the square's size in hand spans (or eye spans), at: "pts" (the body's hand points) or "arm" (along the
    // forearm past the wrist), bright: brightened})
    // (0.61, measured on four clips: two looks along the forearm find 5-10 points more hands, and what they find sits
    // as close to the frames round it as the first looks' finds do; brightened looks and a wider face square added
    // almost nothing, so they're left out)
    const handTries = opts.handTries || [{side: 3.4, at: "pts"}, {side: 5.8, at: "pts"}, {side: 4, at: "arm"}, {side: 6.5, at: "arm"}];
    const faceTries = opts.faceTries || [{side: 2.6}];
    let hm = null, fm = null;
    try {
      if (opts.hands) hm = await handModel();
      if (opts.face) fm = await faceMoveModel();
      for (let k = 0; k < track.f.length; k++) {
        while (document.hidden && !job.off) await new Promise(r => setTimeout(r, 400));
        if (job.off) return null;
        const p = track.f[k], row = {l: null, r: null, face: null};
        out.push(row);
        if (!p?.img?.length) continue;
        await seekTo(v, from + k * step);
        const px = i => [p.img[i][0] * W, p.img[i][1] * H];
        if (hm) for (const [s, wr, ix, pk] of [["l", 15, 19, 17], ["r", 16, 20, 18]]) {
          // (670) the capture helper's own hand reader, where it found this hand; the look below for the rest
          const got = opts.given !== false && track.hands?.[k]?.[s];
          if (got) { row[s] = M.fingerAngles(got); row[s + "Palm"] = [M.sub(got[5], got[0]), M.sub(got[17], got[0])]; continue; }
          const a = px(wr), b = px(ix), c = px(pk), d = Math.hypot(b[0] - a[0], b[1] - a[1]);
          const el = px(s === "l" ? 13 : 14), fa = Math.hypot(a[0] - el[0], a[1] - el[1]);
          // a second, wider look when the first square misses (the body's hand points can lag a fast hand)
          for (const t of handTries) {
            if (t.at === "arm" && fa <= 4) continue;   // (no forearm to look along)
            const arm = t.at === "arm", hs = arm ? Math.max(d, 0.35 * fa) : d;   // (along the forearm: a hand is about a third of it)
            const cx = arm ? a[0] + (a[0] - el[0]) * 0.3 : (a[0] + b[0] + c[0]) / 3, cy = arm ? a[1] + (a[1] - el[1]) * 0.3 : (a[1] + b[1] + c[1]) / 3;
            const side = Math.max(t.side > 4 ? 96 : 48, t.side * hs);
            crop(cx, cy, side, !!t.bright);
            const r = await hm.detect(cv);
            // (the hand whose wrist is nearest the body's wrist point: the other hand may be in the square too)
            let best = -1, bd = Infinity;
            (r.landmarks || []).forEach((L, n) => { const wx = cx - side / 2 + L[0].x * side, wy = cy - side / 2 + L[0].y * side, dd = Math.hypot(wx - a[0], wy - a[1]); if (dd < bd) { bd = dd; best = n; } });
            // (a look along the forearm is wider, so its wrist must still be near the body's: the other hand, in a clap, isn't)
            const near = arm ? Math.min(side * 0.6, Math.max(2 * d, 0.5 * fa)) : Math.max(side * 0.6, 2 * d);
            if (best >= 0 && bd < near && r.worldLandmarks?.[best]) {
              const H = r.worldLandmarks[best].map(q => [q.x, q.y, q.z]);
              row[s] = M.fingerAngles(H); row[s + "Try"] = handTries.indexOf(t);
              // (0.87) the palm as the hand reader sees it, from the wrist to the index and little-finger knuckles, in
              // the same axes as the body points (across, down, away): for the wrist's turn (palmFromHand)
              row[s + "Palm"] = [M.sub(H[5], H[0]), M.sub(H[17], H[0])].map(v => v.map(c => +c.toFixed(4)));
              break;
            }
          }
        }
        if (fm) {
          const e1 = px(7), e2 = px(8), n0 = px(0);
          let r = null, bs = null;
          for (const t of faceTries) {
            const side = Math.max(48, t.side * Math.hypot(e1[0] - e2[0], e1[1] - e2[1]));
            crop((e1[0] + e2[0] + n0[0]) / 3, (e1[1] + e2[1] + n0[1]) / 3, side, !!t.bright);
            r = await fm.detect(cv); bs = r.faceBlendshapes?.[0]?.categories;
            if (bs) { row.faceTry = faceTries.indexOf(t); break; }
          }
          if (bs) row.face = faceFrom(Object.fromEntries(bs.map(c2 => [c2.categoryName, c2.score])));
          // (0.30) the head's turn: the face model's own (its matrix turns its face, +z out of the face, +x to the
          // person's left, in the camera's terms, y up), put in the body model's terms (y down, z away)
          const mt = r?.facialTransformationMatrixes?.[0]?.data;
          if (mt && mt.length === 16) row.head = [mt[8], -mt[9], -mt[10], mt[0], -mt[1], -mt[2]];   // (ahead, then their left: the matrix's third and first columns)
        }
        job.tick?.(k + 1, track.f.length);
      }
    } finally { hm?.close(); fm?.close(); }
    // smoothed over the clip, gaps filled: each number its own series
    const series = (get, set) => {
      const vals = out.map((_, f) => get(f)), has = vals.map((x, f) => x !== null && x !== undefined && isFinite(x) ? f : -1).filter(f => f >= 0);
      if (!has.length) return false;
      const filled = vals.map((x, f) => { if (x !== null && x !== undefined && isFinite(x)) return x; const b = has.findIndex(h => h > f), hi = b < 0 ? has.at(-1) : has[b], lo = b <= 0 ? (b < 0 ? hi : has[0]) : has[b - 1]; return hi === lo ? vals[hi] : vals[lo] + (vals[hi] - vals[lo]) * (f - lo) / (hi - lo); });
      filled.forEach((_, f) => { let sw = 0, sv = 0; for (let k = -2; k <= 2; k++) { const x = filled[f + k]; if (x === undefined) continue; const w = 3 - Math.abs(k); sv += w * x; sw += w; } set(f, sv / sw); });
      return true;
    };
    const res = out.map(() => ({l: null, r: null, face: null}));
    for (const s of ["l", "r"]) for (const [fing, bones] of Object.entries(M.FINGER_BONES)) bones.forEach((_, j) => {
      series(f => out[f][s]?.[fing]?.[j], (f, val) => { const h = res[f][s] ||= {thumb: [0, 0, 0], index: [0, 0], mid: [0, 0], pinky: [0, 0]}; h[fing][j] = val; });
    });
    for (const n of FACE_CHANNELS) series(f => out[f].face?.[n], (f, val) => { (res[f].face ||= {})[n] = val; });
    for (let j = 0; j < 6; j++) series(f => out[f].head?.[j], (f, val) => { (res[f].head ||= [0, 0, 0, 0, 0, 0])[j] = val; });   // (0.30: the head's turn, smoothed and filled)
    res.forEach((r, f) => { r.headSeen = !!(out[f].head || out[f - 1]?.head || out[f + 1]?.head); });   // (where the face itself was seen, or a frame from it)
    // (0.87) where each hand itself was found (the fingers are filled in between), and its palm, smoothed as the rest,
    // only at the frames found and the two either side of them (elsewhere the body reader's hand points turn the wrist)
    for (const s of ["l", "r"]) {
      res.forEach((r, f) => { r[s + "Seen"] = !!out[f][s]; });
      const near = f => [-2, -1, 0, 1, 2].some(o => out[f + o]?.[s + "Palm"]);
      for (const [v, c] of [[0, 0], [0, 1], [0, 2], [1, 0], [1, 1], [1, 2]]) series(f => out[f][s + "Palm"]?.[v]?.[c], (f, val) => { if (near(f)) ((res[f][s + "Palm"] ||= [[0, 0, 0], [0, 0, 0]])[v][c] = val); });
    }
    res.handsSeen = opts.hands ? ["l", "r"].map(s => out.filter(r => r[s]).length / Math.max(1, out.length)) : null;
    res.faceSeen = opts.face ? out.filter(r => r.face).length / Math.max(1, out.length) : null;
    if (opts.raw) res.raw = out;   // (0.61 measuring: each frame's own finding, before smoothing and filling)
    return res;
  }
  // (0.26) the measuring harness: a video clip copied onto Sim i exactly as the dialog does it (people found and
  // followed, the longest-seen person used), with the accuracy report and how long each part took; for the test pages
  // and scratch runs, never shown to players
  async function captureBench(url, i, from = 0, dur = 4, opts = {hands: true, face: false}) {
    const a = act(i);
    if (!a?.sk && !opts.detailVariants) throw new Error("no Sim to copy onto");
    if (opts.helperId) return helperBench(a, url, from, dur, opts);
    const v = document.createElement("video");
    v.muted = true; v.playsInline = true; v.preload = "auto"; v.src = url;
    await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open")); });
    const step = 1 / MOTION_FPS, n = Math.max(2, Math.min(MOTION_MAX * MOTION_FPS, Math.floor(dur / step) + 1)), t0 = performance.now();
    const cutFrames = (opts.cuts || []).filter(c => c > from && c < from + dur).map(c => Math.ceil((c - from) / step - 1e-6));   // (0.29: cuts, in seconds into the video)
    // (0.57: opts.pins [{t seconds into the part, x, y, who}]: clicks, placed as Pick who to follow places them)
    const pinK = t => { const x = t / step, k = Math.max(0, Math.min(n - 1, Math.round(x))); return cutFrames.includes(k) && x < k - 1e-6 ? k - 1 : k; };   // (a click before a cut stays in its own shot)
    const pins = (opts.pins || []).map(p => ({who: p.who || 0, k: pinK(p.t), x: p.x, y: p.y}));
    const frames = await bodyPoints(v, from, n, step, {off: false, tick() {}}, cutFrames, !!opts.cuts, pins);
    const t1 = performance.now(), tracks = clearOnes(follow(frames));
    if (!tracks.length) throw new Error("no one was found");
    tracks.forEach(t => { t.aspect = frames.vw / frames.vh; t.cuts = frames.cuts; t.stillCamera = stillCamera(frames, t); });
    // (0.57: opts.lead {t seconds into the part, x, y 0-1}: the person whose hips are nearest that point then, as a
    // click picks them; else the one seen longest)
    const off = p => { const L = opts.lead, im = p.f[Math.max(0, Math.min(n - 1, Math.round(L.t / step)))]?.img; return im ? Math.hypot((im[23][0] + im[24][0]) / 2 - L.x, (im[23][1] + im[24][1]) / 2 - L.y) : 9; };
    const lead = (pins.length && tracks.find(t => t.pick === Math.min(...pins.map(p => p.who)))) || (opts.lead ? tracks.slice().sort((x, y) => off(x) - off(y))[0] : tracks.slice().sort((x, y) => y.f.filter(Boolean).length - x.f.filter(Boolean).length)[0]);
    const looked = {...lead, f: lead.f.slice()};   // (0.58: on a copy, as the dialog does: track stays the pose model's own)
    const t1a = performance.now(), second = opts.second === false || !CAPTURE.second ? null : await secondLook(v, looked, from, step);
    const t1f = performance.now(), facing = CAPTURE.facing ? await facingCheck(v, looked, from, step) : null;   // (0.59)
    if (opts.detailVariants) {   // (0.61 measuring: the hands and face found with each set of looks, on the same track)
      const res = [];
      for (const dv of opts.detailVariants) { const t = performance.now(), d = await detailPass(v, looked, from, step, {hands: true, face: true, raw: true, ...dv}); res.push({name: dv.name, secs: (performance.now() - t) / 1000, raw: d.raw, track: looked.f.map(p => p ? {img: p.img} : null)}); }
      v.removeAttribute("src"); v.load();
      return {variants: res, frames: n, seen: looked.f.filter(Boolean).length / n};
    }
    const t1b = performance.now(), detail = opts.hands || opts.face ? await detailPass(v, looked, from, step, opts) : null, t1c = performance.now();
    const ct = cleanTrack(looked);
    if (opts.style === "game" && CAPTURE.match) ct.lib = await danceLib(a);   // (0.91)
    // (1.00 measuring: opts.pair, a second Sim, copies the person dancing nearest the first onto them, the two
    // copied together as copyTogether does; gives motion2)
    let m, m2 = null;
    const other = opts.pair === undefined ? null : tracks.filter(t => t !== lead && t.f.filter(Boolean).length > n / 3).map(t => [t, apartOf(lead, t) ?? 99]).sort((x, y) => x[1] - y[1])[0]?.[0];
    if (other && act(opts.pair)?.sk) {
      const b = act(opts.pair), looked2 = {...other, f: other.f.slice()};
      if (opts.second !== false && CAPTURE.second) await secondLook(v, looked2, from, step);
      if (CAPTURE.facing) await facingCheck(v, looked2, from, step);
      const detail2 = opts.hands || opts.face ? await detailPass(v, looked2, from, step, opts) : null, ct2 = cleanTrack(looked2);
      if (opts.style === "game" && CAPTURE.match) ct2.lib = await danceLib(b);
      [m, m2] = await copyTogether([{pts: ct, track: looked, make: p => motionFrom(a, p, true, false, false, detail, null, opts.style || "")},
                              {pts: ct2, track: looked2, make: p => motionFrom(b, p, true, false, false, detail2, null, opts.style || "")}]);
    } else m = motionFrom(a, ct, true, false, false, detail, null, opts.style || "");
    const t2 = performance.now();
    v.removeAttribute("src"); v.load();
    return {report: m.report, people: tracks.length, seen: lead.f.filter(Boolean).length / n, frames: n,
            secTrack: (t1 - t0) / 1000, secSecond: (t1f - t1a) / 1000, secFacing: (t1b - t1f) / 1000, secDetail: (t1c - t1b) / 1000, secRetarget: (t2 - t1c) / 1000, motion: m, motion2: m2, apart: other ? apartOf(lead, other) : null, track: lead, looked, tracks, detail, second, facing};
  }
  // (0.60) the same through the capture helper (GVHMR on the graphics card), as the dialog's Use the capture helper
  // does it: opts.helperId (a kept video's id), opts.still (the camera stood still), opts.pins and opts.cuts (as above:
  // seconds into the part, and into the video). For the Golden run's comparison of the two.
  // (Phase 5, D17) a capture helper job, waited for: its result, or null once stillWanted() is false (the job is
  // stopped). An error the helper reports has .helper set; limit (ms) stops a job that runs too long.
  async function helperWait(job, stillWanted = () => true, onStatus = null, limit = 0) {
    const t0 = performance.now(), stop = () => api("/api/studio/helper/cancel", {job}).catch(() => {});
    for (;;) {
      if (!stillWanted()) { stop(); return null; }
      await new Promise(r => setTimeout(r, 1000));
      const s = await api(`/api/studio/helper/status?job=${encodeURIComponent(job)}`);
      if (s.state === "error") throw Object.assign(new Error(s.error || "it stopped"), {helper: true});
      onStatus?.(s);
      if (s.state === "done") return s.result;
      if (limit && performance.now() - t0 > limit) { stop(); throw new Error("the capture helper took over 30 minutes"); }
    }
  }
  // the helper's answer as the people followed: n frames, step seconds of the video apart; still: whether the camera was said to
  // stand still (its answer knows better where it turned). Its hands (670) are read on every second frame
  // of the video, so one between two takes the reading before it
  function helperTracks(res, n, step, still) {
    return res.people.map(({who, frames: F}, id) => {
      const at = Array.from({length: n}, (_, k) => Math.min(F.length - 1, Math.round(k * step * res.fps))), f = at.map(j => F[j] && {w: F[j].w, img: F[j].img || null, id});
      return {f, seen: f.filter(Boolean).length / n, metric: true, helper: true, stillCamera: still && res.still, root: at.map(j => F[j]?.root || null), hands: at.map(j => F[j]?.hands || (F[j] && j % 2 && F[j - 1]?.hands) || null), ...(res.back ? {back: at.map(j => res.back[j])} : {}), doubts: (res.doubts || []).filter(d => d.k === id).map(d => ({k: Math.min(n - 1, Math.round(d.t / step)), lost: d.lost})), ...(who === null ? {} : {pick: who})};
    }).filter(t => t.f.some(Boolean));
  }
  async function helperBench(a, url, from, dur, opts) {
    const v = document.createElement("video");
    v.muted = true; v.playsInline = true; v.preload = "auto"; v.src = url;
    await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open")); });
    const step = 1 / MOTION_FPS, to = from + dur, t0 = performance.now();
    const pins = (opts.pins || []).filter(p => (p.who || 0) === Math.min(...opts.pins.map(q => q.who || 0))).map(p => ({t: Math.round(p.t * 1000) / 1000, x: p.x, y: p.y}));
    const cutsIn = (opts.cuts || []).filter(c => c > from && c < to).map(c => Math.round((c - from) * 1000) / 1000);
    const st = await api("/api/studio/helper/start", {id: opts.helperId, from, length: dur, still: !!opts.still, ...(cutsIn.length ? {cuts: cutsIn} : {}), ...(pins.length ? {picks: pins} : {})});
    let res;
    try { res = await helperWait(st.job, undefined, null, 30 * 60000); }
    catch (e) { throw e.helper ? new Error("the capture helper: " + e.message) : e; }
    const n = Math.max(2, Math.min(MOTION_MAX * MOTION_FPS, Math.floor(dur / step + 1e-6) + 1));
    const cutSet = new Set((opts.cuts || []).filter(c => c > from && c < from + (n - 1) * step).map(c => Math.ceil((c - from) / step - 1e-6)).filter(k => k > 0 && k < n));
    const tr = {...helperTracks(res, n, step, !!opts.still)[0], aspect: v.videoWidth / v.videoHeight, cuts: cutSet};
    // (964: hands and face too when asked for, as the window does. Left out, films of its copies had stiff hands the window's don't)
    const t1 = performance.now(), detail = opts.hands || opts.face ? await detailPass(v, tr, from, step, opts) : null, t1b = performance.now();
    const m = motionFrom(a, cleanTrack(tr), true, false, false, detail, null, opts.style || ""), t2 = performance.now();
    v.removeAttribute("src"); v.load();
    return {report: m.report, people: 1, seen: 1, frames: n, secTrack: (t1 - t0) / 1000, secSecond: 0, secFacing: 0, secDetail: (t1b - t1) / 1000, secRetarget: (t2 - t1b) / 1000, motion: m, track: tr, looked: tr, tracks: [tr], detail, second: null, facing: null};
  }
  // (0.26) each Sim's last copy's accuracy (kept while the page is open, not saved with the scene)
  const MOTION_REPORTS = new Map();
  const reportHead = r => !r || r.err3 === null ? "" : `On average each joint is ${(r.err3 * 100).toFixed(1)} cm from the video's.`;
  // (28 Dec) sitting, where the player hasn't said: what was worked out, and which choice puts it right
  const sitWords = r => !r || r.sat === undefined ? "" : r.sat >= 0.05 ? `Read as sitting for ${Math.round(r.sat * 100)}% of it. If that's wrong, choose Standing all through.`
    : r.bent >= 0.6 ? "Their knees stay well bent. If they're sitting, choose Sitting all through." : "";
  // (1036) alone: not beside fixFigures, which gives the shaking and the sliding too, worked out its own way
  const reportLine = (r, free, alone = true) => !r || r.err3 === null ? "" : `Across the picture it's ${(r.err2 * 100).toFixed(1)} cm. `
    + (free ? "" : `${r.limits ? r.limits.toFixed(1) + " joints a frame were held at their limits" : "No joint went past its limit"}. `)
    + `${r.hits ? Math.round(r.hits * 100) + "% of frames had a limb through the body" : "No limbs passed through the body"}.`
    + (alone ? (r.planted === 0 ? ` No foot stayed planted, and` : ` Planted feet slid ${(r.slide * 100 * MOTION_FPS).toFixed(0)} cm a second, and`) + ` joints shook ${(r.jitter * 100).toFixed(1)} cm.` : "")   // (996)
    // (0.28) how much of the clip the closer pass could see: the rest is filled in from the frames either side
    + (r.hands ? ` Their left hand was clear in ${Math.round(r.hands[0] * 100)}% of frames and their right in ${Math.round(r.hands[1] * 100)}%.` : "")
    + (r.face !== null && r.face !== undefined ? ` Their face was clear in ${Math.round(r.face * 100)}%.` : "")
    + (r.hands || (r.face !== null && r.face !== undefined) ? " Frames in between are filled from the ones either side." : "")
    // (0.29) limbs out of the picture: held steady rather than guessed
    + (r.unseenLegs >= 0.05 ? ` Their legs were out of view in ${Math.round(r.unseenLegs * 100)}% of it, so the Sim's legs stay as last seen, easing to standing.` : "")
    + (r.feetOut >= 0.1 && r.feetOut - (r.unseenLegs || 0) >= 0.1 ? ` Their feet were out of the picture in ${Math.round(r.feetOut * 100)}% of it, so the Sim's legs may not match.` : "")   // (1057)
    + (r.dimLegs >= 0.1 ? ` Their legs were hard to see in ${Math.round(r.dimLegs * 100)}% of it, so the Sim's legs may not match.`
      : r.dimLeg >= 0.25 ? ` One leg was hard to see in ${Math.round(r.dimLeg * 100)}% of it, so that leg may not match.` : "")
    + (r.unseenArms >= 0.05 ? ` An arm was out of view in ${Math.round(r.unseenArms * 100)}% of it and is held as last seen.` : "");
  // a Sim as their copied movement has them at this moment of the timeline (before it starts: as posed; after it
  // ends: its last frame). sk is a copy, changed in place.
  // (0.34) a Sim's movements, one after another: the first, then the more after it. Each starts where the last ended;
  // for its first JOIN seconds it eases from the last one's final pose into its own along a cosine S-curve, so one
  // move flows into the next. (1.05) Two movements copied in the Sims' style join as the game fades one clip into the
  // next instead (Part 2: M.fadeMs, 233 ms or half the shorter, a straight-line weight centred on the join); the
  // cosine was thought to be the game's, but the game's fade is a straight line.
  const JOIN = 0.4;
  const gameJoin = (list, k) => k > 0 && list[k].style === "game" && list[k - 1].style === "game"
    ? Math.min(M.fadeMs((moveEnd(list[k - 1]) - list[k - 1].at) * 1000), M.fadeMs((moveEnd(list[k]) - list[k].at) * 1000)) / 1000 : 0;
  const copiedMoves = r => [r?.motion, ...(r?.more || [])].filter(Boolean);
  const moveEnd = m => m.at + (m.lift.length - 1) / m.fps;
  function moved(a, sk, at) {
    const list = copiedMoves(a.rec);
    if (!list.length || !sk || at < list[0].at) return sk;
    let k = list.length - 1;
    while (k > 0 && at < list[k].at) k--;
    // (1.05: a Sims-style join starts half its fade before the next movement, which holds its first frame till then)
    if (k + 1 < list.length && gameJoin(list, k + 1) && at > list[k + 1].at - gameJoin(list, k + 1) / 2) k++;
    const G = gameJoin(list, k);
    if (G ? Math.abs(at - list[k].at) < G / 2 : k > 0 && at - list[k].at < JOIN) {   // (the join: from the last one's final pose into this one)
      const A = movedOne(list[k - 1], M.copySk(sk), at), B = movedOne(list[k], M.copySk(sk), Math.max(at, list[k].at));
      const w = G ? 0.5 + (at - list[k].at) / G : 0.5 - 0.5 * Math.cos(Math.PI * (at - list[k].at) / JOIN);
      for (let i = 0; i < sk.q.length; i++) { sk.q[i] = M.slerp(A.q[i], B.q[i], w); const s = Math.hypot(...sk.q[i]) || 1; sk.q[i] = sk.q[i].map(c => c / s); }
      for (let i = 0; i < sk.t.length; i++) sk.t[i] = A.t[i].map((c, j) => c + (B.t[i][j] - c) * w);
      return sk;
    }
    return movedOne(list[k], sk, at);
  }
  function movedOne(m, sk, at) {
    if (!m || !sk || at < m.at) return sk;
    const n = m.lift.length, f = Math.min(n - 1, (at - m.at) * m.fps), f0 = Math.floor(f), f1 = Math.min(n - 1, f0 + 1), w = f - f0, B = m.bones.length;
    // (0.30) a smooth curve through the frames (Catmull-Rom, through each frame and the ones either side), not a
    // straight line from one to the next: 15 frames a second played at 60 changed speed at every frame, which looked
    // mechanical
    // (0.55) a cut: the new shot from its first frame, and no curve reaching across it
    const C = m.cuts;
    if (C && f1 > f0 && C.includes(f1)) return movedOne({...m, cuts: null}, sk, m.at + f0 / m.fps);
    const fm = C?.includes(f0) ? f0 : Math.max(0, f0 - 1), f2 = C?.includes(f1 + 1) ? f1 : Math.min(n - 1, f1 + 1), w2 = w * w, w3 = w2 * w;
    const cr = (p0, p1, p2, p3) => 0.5 * (2 * p1 + (p2 - p0) * w + (2 * p0 - 5 * p1 + 4 * p2 - p3) * w2 + (3 * p1 - p0 - 3 * p2 + p3) * w3);
    const qa = (fr, b) => { const o = (fr * B + b) * 4; return [m.q[o] / 1e4, m.q[o + 1] / 1e4, m.q[o + 2] / 1e4, m.q[o + 3] / 1e4]; };
    m.bones.forEach((nm, b) => {
      const i = sk.at[nm];
      if (i === undefined) return;
      const Q = [qa(fm, b), qa(f0, b), qa(f1, b), qa(f2, b)];
      for (let k = 1; k < 4; k++) if (Q[k][0] * Q[k - 1][0] + Q[k][1] * Q[k - 1][1] + Q[k][2] * Q[k - 1][2] + Q[k][3] * Q[k - 1][3] < 0) Q[k] = Q[k].map(c => -c);   // (the same way round, so the curve doesn't take the long way)
      const r = [0, 1, 2, 3].map(c => cr(Q[0][c], Q[1][c], Q[2][c], Q[3][c])), s = Math.hypot(...r) || 1;
      sk.q[i] = r.map(c => c / s);
    });
    const curve = arr => cr(arr[fm], arr[f0], arr[f1], arr[f2]);
    const pi = M.bodyRoot(sk);   // (0.27: the whole body, not the legs alone)
    if (pi !== undefined) {
      const lift = curve(m.lift) / 1000, turn = curve(m.turn) / 1000;
      const pp = sk.parent[pi], W = M.world(sk);
      // (0.27) travel across the floor, when planted feet carried the body
      const gx = m.x ? curve(m.x) / 1000 : 0, gy = m.y ? curve(m.y) / 1000 : 0;
      if (lift || gx || gy) sk.t[pi] = M.add(sk.t[pi], M.qrot(pp < 0 ? [0, 0, 0, 1] : M.conj(W[pp].q), [gx, gy, lift]));
      if (turn) M.turnWorld(sk, pi, [0, 0, 1], turn);
    }
    return sk;
  }
