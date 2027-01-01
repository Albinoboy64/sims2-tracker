  // ---------------------------------------------------------------- feet on the bed
  // (2398) The game's sleeping clips are made for under the covers, and Scene's beds stay made, so the feet were inside the mattress: 12 cm down for
  // grown-ups, 22 for a child. Each leg is raised from the hip until its foot rests on the bed, pressed in a little; the foot keeps its turn.
  const BED_TOP = 0.718, BED_GIVE = 0.02;   // (m: every bed of the game's has its top at just this height, and made ones keep the game's mattress)
  const IN_BED = /^(o-sleepback|u-sleepside)$/;
  const FEET = new WeakMap();   // (a stage's own: the points on its feet, each side's as [bone's number, where it is from that bone])
  function feetOf(stage, sk) {
    if (FEET.has(stage)) return FEET.get(stage);
    const out = {l: [], r: []}, side = {};
    sk.names.forEach((n, i) => { const m = /^([lr])_(foot|toe)/.exec(n); if (m && sk.num[i] >= 0) side[sk.num[i]] = m[1]; });
    for (const {mesh: m} of stage.body?.parts || []) {
      if (!m?.rig) continue;
      const [P, W, J] = [m.pos, m.rig.w, m.rig.joints].map(x => b64(x, Float32Array)), B = b64(m.rig.idx, Uint8Array);
      for (let v = 0; v < P.length / 3; v++) {
        const k = [0, 1, 2, 3].reduce((x, y) => W[4 * v + y] > W[4 * v + x] ? y : x), b = B[4 * v + k], j = 7 * b;
        if (!side[b] || W[4 * v + k] < 0.5) continue;
        out[side[b]].push([b, M.add(M.qrot([...J.slice(j, j + 4)], [...P.slice(3 * v, 3 * v + 3)]), [...J.slice(j + 4, j + 7)])]);
      }
    }
    FEET.set(stage, out);
    return out;
  }
  // a pose with its feet up out of the bed it's made for (sk itself, changed); one whose feet are on it already is left alone
  function feetUp(sk, stage) {
    for (const [s, pts] of Object.entries(stage ? feetOf(stage, sk) : {})) {
      const W = M.world(sk), B = M.bonesOf(sk, W), low = Math.min(...pts.map(([b, p]) => M.qrot(B[b].q, p)[2] + B[b].t[2])), up = BED_TOP - BED_GIVE - low;
      if (pts.length && up > 0.005) M.reach(sk, s + "_thigh", s + "_calf", s + "_foot", M.add(W[sk.at[s + "_foot"]].t, [0, 0, up]));
    }
    return sk;
  }
  // the pose a Sim starts in, as their drawing arrives
  function startIn(a, stage, rows) {
    a.lain = null;
    const s = a.rec.stance || "", posed = s[0] === "u" || stage.object_poses?.some(p => p[0] === s);   // (a stance their age hasn't is left as it was)
    if (posed && IN_BED.test(s)) { a.lain = M.skeleton(rows).q; const sk = feetUp(M.skeleton(rows), stage); rows = rows.map((r, i) => [...r.slice(0, 3), ...sk.q[i], ...r.slice(7)]); }
    a.stage = stage; a.start = rows; a.sk = M.skeleton(rows); a.start0 = M.skeleton(rows);
  }
  // a scene saved before this keeps the pose as it was: legs nobody has moved since come up out of the bed as well
  const lainBefore = a => { if (a.lain && sameLegs(a.sk, a.sk.q, a.lain)) feetUp(a.sk, a.stage); };
