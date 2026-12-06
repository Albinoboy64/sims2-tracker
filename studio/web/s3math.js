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
  const reach = (a, upper, mid, end, target) => {
    const [U, M, E] = [upper, mid, end].map(n => a.at[n]);
    if ([U, M, E].some(i => i === undefined)) return false;
    let W = world(a);
    const R = W[U].t, J = W[M].t, P = W[E].t, endQ = W[E].q;
    const la = len(sub(J, R)), lb = len(sub(P, J)), to = sub(target, R);
    const dist = Math.max(Math.abs(la - lb) + 1e-4, Math.min(la + lb - 1e-4, len(to) || 1e-4)), u = unit(to);
    const pp = sub(J, R), along = dot(pp, u);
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

  // ---- its own tests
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
    return bad;
  }
  window.S3 = {qmul, conj, qrot, add, sub, scale, dot, len, unit, cross, axisQ, deg, fromAxes, skeleton, copySk, world, bonesOf,
               turnWorld, keepTurn, reach, wrap, check};
})();
