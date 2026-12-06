/* Sims 2 Tracker Studio: the 3D maths Scene uses, in one place (plan R2). The same sums as the Photo studio's
   (f3dStudio in index.html) and face3d.py's: quaternions are [x, y, z, w]; a Sim's own space has x to its right,
   y to its front and z up. S3.check() runs the module's own tests (the Studio page checks call it). */
"use strict";
(() => {
  const qmul = (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
    a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]];
  const conj = q => [-q[0], -q[1], -q[2], q[3]];
  const qrot = (q, v) => {
    const [x, y, z, w] = q, tx = 2 * (y * v[2] - z * v[1]), ty = 2 * (z * v[0] - x * v[2]), tz = 2 * (x * v[1] - y * v[0]);
    return [v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx)];
  };
  const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const scale = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const len = v => Math.hypot(v[0], v[1], v[2]);
  const unit = v => { const n = len(v) || 1; return [v[0] / n, v[1] / n, v[2] / n]; };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const axisQ = (axis, ang) => { const h = ang / 2, sn = Math.sin(h); return [axis[0] * sn, axis[1] * sn, axis[2] * sn, Math.cos(h)]; };
  const deg = Math.PI / 180;
  const fromAxes = (x, y, z) => {   // the turn whose columns are x, y, z (face3d._q_from_axes)
    const tr = x[0] + y[1] + z[2];
    if (tr > 0) { const s = Math.sqrt(tr + 1) * 2; return [(y[2] - z[1]) / s, (z[0] - x[2]) / s, (x[1] - y[0]) / s, s / 4]; }
    if (x[0] > y[1] && x[0] > z[2]) { const s = Math.sqrt(1 + x[0] - y[1] - z[2]) * 2; return [s / 4, (y[0] + x[1]) / s, (z[0] + x[2]) / s, (y[2] - z[1]) / s]; }
    if (y[1] > z[2]) { const s = Math.sqrt(1 + y[1] - x[0] - z[2]) * 2; return [(y[0] + x[1]) / s, s / 4, (z[1] + y[2]) / s, (z[0] - x[2]) / s]; }
    const s = Math.sqrt(1 + z[2] - x[0] - y[1]) * 2; return [(z[0] + x[2]) / s, (z[1] + y[2]) / s, s / 4, (x[1] - y[0]) / s];
  };
  // a Sim's skeleton as the server sends it (face3d studio_json): names, parents, bone numbers, and its pose
  const skeleton = rows => ({names: rows.map(r => r[0]), parent: rows.map(r => r[1]), num: rows.map(r => r[2]),
                             q: rows.map(r => r.slice(3, 7)), t: rows.map(r => r.slice(7, 10)), at: Object.fromEntries(rows.map((r, i) => [r[0], i]))});
  const copySk = a => a && {...a, q: a.q.map(x => x.slice()), t: a.t.map(x => x.slice())};
  const world = a => {   // every bone's turn and place in the Sim's own space
    const W = [];
    a.q.forEach((q, i) => { const p = a.parent[i]; W[i] = p < 0 ? {q, t: a.t[i]} : {q: qmul(W[p].q, q), t: add(qrot(W[p].q, a.t[i]), W[p].t)}; });
    return W;
  };
  const bonesOf = (a, W) => { const out = []; a.num.forEach((n, i) => { if (n >= 0) out[n] = W[i]; }); return out; };
  // a bone turned about an axis in the Sim's own space, about its own joint
  const turnWorld = (a, i, axis, ang) => {
    const W = world(a), p = a.parent[i];
    a.q[i] = qmul(p < 0 ? [0, 0, 0, 1] : conj(W[p].q), qmul(axisQ(axis, ang), W[i].q));
  };
  const keepTurn = (a, i, q) => { const W = world(a), p = a.parent[i]; a.q[i] = qmul(p < 0 ? [0, 0, 0, 1] : conj(W[p].q), q); };
  // bend upper and mid (shoulder and elbow, hip and knee) so that end reaches target, the joint bending the way it
  // does now, end keeping its turn (face3d._two_bone). Too far away: as far as the limb goes, pointing at it.
  // pole (optional): a point the elbow or knee bends towards; without it the joint keeps the way it bends now
  const reach = (a, upper, mid, end, target, pole = null) => {
    const [U, M, E] = [upper, mid, end].map(n => a.at[n]);
    if ([U, M, E].some(i => i === undefined)) return false;
    let W = world(a);
    const R = W[U].t, J = W[M].t, P = W[E].t, endQ = W[E].q;
    const la = len(sub(J, R)), lb = len(sub(P, J)), to = sub(target, R);
    const dist = Math.max(Math.abs(la - lb) + 1e-4, Math.min(la + lb - 1e-4, len(to) || 1e-4)), u = unit(to);
    const pp = sub(pole || J, R), along = dot(pp, u);
    let v = sub(pp, scale(u, along));
    if (len(v) < 1e-6) v = cross(u, [1, 0, 0]);
    v = unit(v);
    const ca = Math.max(-1, Math.min(1, (la * la + dist * dist - lb * lb) / (2 * la * dist))), sa = Math.sqrt(1 - ca * ca);
    const joint = R.map((c, k) => c + la * (ca * u[k] + sa * v[k])), goal = R.map((c, k) => c + dist * u[k]);
    const y = unit(sub(joint, R)), g = sub(goal, R), k = dot(g, y), z = unit(sub(g, scale(y, k))), x = cross(y, z);
    a.q[U] = qmul(conj(W[a.parent[U]].q), fromAxes(x, y, z));
    const bend = Math.acos(Math.max(-1, Math.min(1, dot(y, unit(sub(goal, joint))))));
    a.q[M] = [Math.sin(bend / 2), 0, 0, Math.cos(bend / 2)];
    W = world(a);
    a.q[E] = qmul(conj(W[a.parent[E]].q), endQ);
    return true;
  };
  const wrap = a => { const t = (a + Math.PI) % (2 * Math.PI); return (t < 0 ? t + 2 * Math.PI : t) - Math.PI; };

  // ---- joint limits (step 3). Ours, not the game's: common human range-of-motion figures, measured from the body
  // pose's own start (the game's stance). [cone, twist]: how far (degrees) a bone may swing away from its start and
  // twist about its own length either way; {hinge: [min, max]}: elbows and knees, which bend about their own x axis
  // only and are straight at 0 (as face3d._two_bone and reach() bend them).
  const LIMITS = {spine0: [30, 20], spine1: [30, 20], spine2: [30, 20], neck: [45, 50], head: [40, 40],
    clavicle: [20, 10], upperarm: [150, 90], forearm: {hinge: [0, 150]}, wrist: [30, 80], hand: [70, 30],
    thigh: [110, 45], calf: {hinge: [0, 150]}, foot: [45, 20], toe: [40, 5],
    thumb0: [60, 20], thumb1: [80, 10], thumb2: [80, 10], index0: [90, 15], index1: [100, 5], mid0: [90, 15], mid1: [100, 5],
    pinky0: [90, 15], pinky1: [100, 5]};
  const limitOf = name => LIMITS[String(name).replace(/^[lr]_/, "")];
  const qnorm = q => { const n = Math.hypot(q[0], q[1], q[2], q[3]); return n < 1e-9 ? [0, 0, 0, 1] : q.map(c => c / n); };
  const angleOf = q => 2 * Math.acos(Math.min(1, Math.abs(q[3])));
  // a turn scaled down to at most `max` radians (keeping its axis)
  const capTurn = (q, max) => {
    const a = angleOf(q);
    if (a <= max) return q;
    const s = q[3] < 0 ? -1 : 1, v = [q[0] * s, q[1] * s, q[2] * s], n = Math.hypot(...v) || 1;
    return axisQ([v[0] / n, v[1] / n, v[2] / n], max);
  };
  // a bone's own length (towards its first child that has one), in its own frame; [0, 1, 0] at the tips
  const axisOf = (sk, i) => {
    for (let k = 0; k < sk.parent.length; k++) if (sk.parent[k] === i && len(sk.t[k]) > 1e-4) return unit(sk.t[k]);
    return [0, 1, 0];
  };
  // one bone back within its limit; true if it had to move
  function clampBone(sk, start, i) {
    const lim = limitOf(sk.names[i]);
    if (!lim) return false;
    const q = sk.q[i], q0 = start.q[i];
    // (untouched: within the rounding a saved scene or pose uses, so opening one doesn't count as a change)
    if (Math.abs(q[0] - q0[0]) + Math.abs(q[1] - q0[1]) + Math.abs(q[2] - q0[2]) + Math.abs(q[3] - q0[3]) < 1e-4) return false;
    if (lim.hinge) {   // (only a bend outside the range is brought back; a game pose's own small sideways part is kept)
      const ang = 2 * Math.atan2(q[0] * (q[3] < 0 ? -1 : 1), Math.abs(q[3])), lo = lim.hinge[0] * deg, hi = lim.hinge[1] * deg;
      if (ang >= lo - 1e-6 && ang <= hi + 1e-6) return false;
      sk.q[i] = axisQ([1, 0, 0], Math.max(lo, Math.min(hi, ang)));
      return true;
    }
    const d = qmul(conj(q0), q), a = axisOf(sk, i), p = d[0] * a[0] + d[1] * a[1] + d[2] * a[2];
    let twist = qnorm([a[0] * p, a[1] * p, a[2] * p, d[3]]);
    if (!isFinite(twist[3])) twist = [0, 0, 0, 1];
    let swing = qmul(d, conj(twist));
    const tw = 2 * Math.atan2(twist[0] * a[0] + twist[1] * a[1] + twist[2] * a[2], twist[3]);
    const twMax = lim[1] * deg, wrapTw = Math.atan2(Math.sin(tw), Math.cos(tw));
    const sw2 = capTurn(swing, lim[0] * deg), tw2 = Math.max(-twMax, Math.min(twMax, wrapTw));
    if (sw2 === swing && tw2 === wrapTw) return false;
    sk.q[i] = qnorm(qmul(q0, qmul(sw2, axisQ(a, tw2))));
    return true;
  }
  // every limited bone back within its limit (after a drag, a slider or a pose); how many had to move
  const clampPose = (sk, start) => { let n = 0; for (let i = 0; i < sk.q.length; i++) if (clampBone(sk, start, i)) n++; return n; };
  // a turn as three angles (radians) about the bone's own x, y and z, applied in that order, and back again
  const toAngles = q => {
    const [x, y, z, w] = q;
    const ax = Math.atan2(2 * (w * x - y * z), 1 - 2 * (x * x + y * y));
    const ay = Math.asin(Math.max(-1, Math.min(1, 2 * (w * y + x * z))));
    const az = Math.atan2(2 * (w * z - x * y), 1 - 2 * (y * y + z * z));
    return [ax, ay, az];
  };
  const fromAngles = ([ax, ay, az]) => qmul(qmul(axisQ([1, 0, 0], ax), axisQ([0, 1, 0], ay)), axisQ([0, 0, 1], az));
  // one side's arm, hand and leg posed as the other side's, mirrored across the Sim's middle (their x is to their
  // right, so a turn's y and z change sign): each bone's change from the start, in the Sim's own space
  const MIRRORED = ["clavicle", "upperarm", "forearm", "wrist", "hand", "thumb0", "thumb1", "thumb2", "index0", "index1",
                    "mid0", "mid1", "pinky0", "pinky1", "thigh", "calf", "foot", "toe"];
  // (each bone's own change from the start, against its parent, in the Sim's space: a turned or leaning back isn't
  // copied into the other arm)
  function mirror(sk, start, from) {
    const to = from === "l" ? "r" : "l", Ws = world(start), pw = (k, i) => { const p = sk.parent[i]; return p < 0 ? [0, 0, 0, 1] : Ws[p].q; };
    for (const b of MIRRORED) {
      const i = sk.at[from + "_" + b], j = sk.at[to + "_" + b];
      if (i === undefined || j === undefined) continue;
      const Pi = pw(0, i), Pj = pw(0, j);
      const C = qmul(qmul(Pi, qmul(sk.q[i], conj(start.q[i]))), conj(Pi)), Cm = [C[0], -C[1], -C[2], C[3]];
      sk.q[j] = qnorm(qmul(qmul(qmul(conj(Pj), Cm), Pj), start.q[j]));
    }
  }

  // ---- its own tests
  // (step 6) the turn part way from a to b, along the shorter way round (spherical, at an even speed)
  const slerp = (a, b, t) => {
    let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
    const s = d < 0 ? -1 : 1; d *= s;
    if (d > 0.9995) return qnorm(a.map((c, i) => c + (s * b[i] - c) * t));
    const th = Math.acos(d), k0 = Math.sin((1 - t) * th) / Math.sin(th), k1 = s * Math.sin(t * th) / Math.sin(th);
    return a.map((c, i) => k0 * c + k1 * b[i]);
  };
  const near = (a, b, e = 1e-6) => (Array.isArray(a) ? a.every((c, i) => Math.abs(c - b[i]) < e) : Math.abs(a - b) < e);
  function check() {
    const bad = [];
    const t = (ok, what) => { if (!ok) bad.push(what); };
    const q90 = axisQ([0, 0, 1], 90 * deg);
    t(near(qrot(q90, [1, 0, 0]), [0, 1, 0]), "a quarter turn about z takes x to y");
    t(near(qmul(q90, conj(q90)), [0, 0, 0, 1]), "a turn and its reverse cancel");
    t(near(qmul(q90, q90), axisQ([0, 0, 1], Math.PI)), "two quarter turns are a half turn");
    const f = fromAxes([0, 1, 0], [-1, 0, 0], [0, 0, 1]);
    t(near(qrot(f, [1, 0, 0]), [0, 1, 0]) && near(qrot(f, [0, 1, 0]), [-1, 0, 0]), "a turn made from its axes");
    for (const [x, y, z] of [[[1, 0, 0], [0, 0, 1], [0, -1, 0]], [[-1, 0, 0], [0, -1, 0], [0, 0, 1]], [[0, 0, 1], [0, 1, 0], [-1, 0, 0]]]) {
      const g = fromAxes(x, y, z);
      t(near(qrot(g, [1, 0, 0]), x) && near(qrot(g, [0, 1, 0]), y) && near(qrot(g, [0, 0, 1]), z), "every branch of fromAxes");
    }
    t(near(wrap(3 * Math.PI), Math.PI) || near(wrap(3 * Math.PI), -Math.PI), "angles wrap to one turn");
    // a straight arm, three bones of 0.3 m along y: its hand reaches a point it can reach, and keeps its turn
    const arm = skeleton([["root", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["upper", 0, 1, 0, 0, 0, 1, 0, 0, 0],
                          ["mid", 1, 2, 0, 0, 0, 1, 0, 0.3, 0], ["end", 2, 3, 0, 0, 0, 1, 0, 0.3, 0]]);
    const handQ = world(arm)[3].q;
    reach(arm, "upper", "mid", "end", [0.2, 0.3, 0.1]);
    const W = world(arm);
    t(near(W[3].t, [0.2, 0.3, 0.1], 1e-4), "a hand reaches a point within reach");
    t(near(len(sub(W[2].t, W[1].t)), 0.3, 1e-6) && near(len(sub(W[3].t, W[2].t)), 0.3, 1e-6), "reaching keeps the bones' lengths");
    t(near(W[3].q.map(Math.abs), handQ.map(Math.abs), 1e-6), "reaching keeps the hand's turn");
    reach(arm, "upper", "mid", "end", [0, 5, 0]);
    t(len(world(arm)[3].t) <= 0.6 + 1e-6, "a point out of reach: as far as the arm goes");
    const cp = copySk(arm); cp.q[1][0] = 9;
    t(arm.q[1][0] !== 9, "a copied skeleton is its own");
    // limits: an elbow can't bend past 150 degrees or backwards; a head can't turn past 40
    const body = skeleton([["root", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["l_forearm", 0, 1, 0, 0, 0, 1, 0, 0, 0], ["l_wrist", 1, 2, 0, 0, 0, 1, 0, 0.25, 0],
                           ["head", 0, 3, 0, 0, 0, 1, 0, 0, 0.5], ["head_top", 3, -1, 0, 0, 0, 1, 0, 0, 0.2]]);
    const start = copySk(body);
    body.q[1] = axisQ([1, 0, 0], 170 * deg); clampPose(body, start);
    t(near(2 * Math.atan2(body.q[1][0], body.q[1][3]), 150 * deg, 1e-6), "an elbow stops at 150 degrees");
    body.q[1] = axisQ([1, 0, 0], -30 * deg); clampPose(body, start);
    t(near(body.q[1], [0, 0, 0, 1], 1e-6), "an elbow doesn't bend backwards");
    body.q[3] = axisQ([1, 0, 0], 80 * deg); clampPose(body, start);
    t(near(angleOf(body.q[3]), 40 * deg, 1e-6), "a head nods no more than 40 degrees");
    body.q[3] = axisQ([0, 0, 1], 70 * deg); clampPose(body, start);   // (its length is z: a turn about z is a twist)
    t(near(angleOf(body.q[3]), 40 * deg, 1e-6), "a head turns no more than 40 degrees");
    body.q[3] = axisQ([1, 0, 0], 20 * deg); t(clampPose(body, start) === 0, "a turn within the limit isn't changed");
    for (const v of [[0.3, -0.7, 1.1], [-2, 0.4, 0.2], [0, 0, 0]]) t(near(toAngles(fromAngles(v)), v, 1e-9), "three angles and back");
    // mirroring: a left arm raised gives a right arm raised the same way on the other side
    const two = skeleton([["root", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["l_upperarm", 0, 1, 0, 0, 0, 1, -0.2, 0, 1.4], ["r_upperarm", 0, 2, 0, 0, 0, 1, 0.2, 0, 1.4],
                          ["l_forearm", 1, 3, 0, 0, 0, 1, 0, 0, -0.3], ["r_forearm", 2, 4, 0, 0, 0, 1, 0, 0, -0.3]]);
    const two0 = copySk(two);
    two.q[1] = axisQ([0, 1, 0], -60 * deg); mirror(two, two0, "l");
    const Wm = world(two);
    t(near(Wm[4].t, [-Wm[3].t[0], Wm[3].t[1], Wm[3].t[2]], 1e-6), "a mirrored arm reaches the mirrored place");
    // a twisted back isn't mirrored into the other arm
    const tw = skeleton([["root", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["spine2", 0, 1, 0, 0, 0, 1, 0, 0, 1.2], ["l_upperarm", 1, 2, 0, 0, 0, 1, -0.2, 0, 0.2], ["r_upperarm", 1, 3, 0, 0, 0, 1, 0.2, 0, 0.2]]);
    const tw0 = copySk(tw);
    tw.q[1] = axisQ([0, 0, 1], 30 * deg); mirror(tw, tw0, "l");
    t(near(tw.q[3], [0, 0, 0, 1], 1e-9), "turning the back alone leaves the other arm as it was");
    t(near(qnorm([0, 0, 0, 0]), [0, 0, 0, 1]), "a turn of nothing stays a turn of nothing");
    t(near(slerp([0, 0, 0, 1], axisQ([0, 0, 1], 90 * deg), 0.5), axisQ([0, 0, 1], 45 * deg)), "halfway between no turn and a quarter turn is an eighth");
    const qn = axisQ([0, 0, 1], 90 * deg).map(c => -c);   // (the same turn written the other way)
    t(near(slerp([0, 0, 0, 1], qn, 0.5).map(Math.abs), axisQ([0, 0, 1], 45 * deg)), "the shorter way round, however the turn is written");
    t(near(slerp(q90, q90, 0.3), q90), "between a turn and itself it stays");
    // an elbow sent towards a pole bends that way, and the hand still reaches
    const limb = skeleton([["root", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["up", 0, 1, 0, 0, 0, 1, 0, 0, 0], ["mid", 1, 2, 0, 0, 0, 1, 0, 0.3, 0], ["end", 2, 3, 0, 0, 0, 1, 0, 0.3, 0]]);
    reach(limb, "up", "mid", "end", [0, 0.4, 0], [0, 0.2, 1]);
    const Wa = world(limb);
    t(near(Wa[3].t, [0, 0.4, 0], 1e-4) && Wa[2].t[2] > 0.1, "an elbow bends towards its pole");
    return bad;
  }
  window.S3 = {qmul, conj, qrot, add, sub, scale, dot, len, unit, cross, axisQ, deg, fromAxes, skeleton, copySk, world, bonesOf,
               turnWorld, keepTurn, reach, wrap, slerp, LIMITS, limitOf, clampBone, clampPose, toAngles, fromAngles, mirror, MIRRORED, check};
})();
