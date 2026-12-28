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
  const dot4 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];   // (1 or -1: the same turn)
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
  // pole (optional): a point the elbow or knee bends towards; without it the joint keeps the way it bends now.
  // (8.47) Nearly straight, the joint is a centimetre or two off the line from upper to end, and which side of it is chance: hips swayed
  // 7 cm with the feet planted turned the whole thigh on its side, and a copied dance's straight legs rolled with the video's noise. There
  // the way the bone itself faces is kept instead, carried round with the limb, giving way to the joint or pole as the limb bends (bendWay).
  // upper as [hip, upper] (Studio 1.04, part D: a pet's back leg, three bones above the paw): the hip swings first so
  // the line from it to the end points at the target, then upper and mid bend for the distance; the end keeps its turn
  const off = (v, u) => sub(v, scale(u, dot(v, u)));   // (v without what lies along u)
  const over = (x, lo, hi) => { const w = Math.max(0, Math.min(1, (x - lo) / (hi - lo))); return w * w * (3 - 2 * w); };
  // which way the elbow or knee points for a limb now along u: Q the upper bone's turn, R, J, P its joints, pp the pole from R, or null
  const bendWay = (Q, R, J, P, u, pp) => {
    const la = len(sub(J, R)) || 1, was = unit(sub(P, R)), blend = (from, to, w) => { const n = add(scale(from, 1 - w), scale(to, w)); return len(n) > 0.05 ? unit(n) : w < 0.5 ? from : to; };
    let faces = off(scale(qrot(Q, [0, 0, 1]), -1), was);   // (these bones bend about their own x, away from their own z)
    const bent = off(sub(J, R), was), now = pp ? off(pp, u) : [0, 0, 0];
    if (len(faces) < 1e-3) faces = len(bent) > 1e-6 ? bent : cross(was, [1, 0, 0]);
    if (len(faces) < 1e-6) faces = cross(was, [0, 0, 1]);
    faces = unit(faces);
    if (len(bent) > 1e-6) faces = blend(faces, unit(bent), over(len(bent) / la, 0.05, 0.2));
    const ax = cross(was, u), s = len(ax);
    if (s > 1e-6) faces = qrot(axisQ(scale(ax, 1 / s), Math.atan2(s, dot(was, u))), faces);
    faces = unit(off(faces, u));
    return len(now) > 1e-6 ? blend(faces, unit(now), over(len(now) / la, 0.08, 0.25)) : faces;
  };
  const reach = (a, upper, mid, end, target, pole = null) => {
    if (Array.isArray(upper)) {
      const [hip, up] = upper, H = a.at[hip], E0 = a.at[end];
      if (H === undefined || E0 === undefined) return reach(a, up, mid, end, target, pole);
      const W0 = world(a), endQ0 = W0[E0].q, from = unit(sub(W0[E0].t, W0[H].t)), to = unit(sub(target, W0[H].t));
      const ax = cross(from, to), s = len(ax);
      if (s > 1e-6) turnWorld(a, H, scale(ax, 1 / s), Math.atan2(s, dot(from, to)));
      const ok = reach(a, up, mid, end, target, pole);
      keepTurn(a, E0, endQ0);
      return ok;
    }
    const [U, M, E] = [upper, mid, end].map(n => a.at[n]);
    if ([U, M, E].some(i => i === undefined)) return false;
    let W = world(a);
    const R = W[U].t, J = W[M].t, P = W[E].t, endQ = W[E].q;
    const la = len(sub(J, R)), lb = len(sub(P, J)), to = sub(target, R);
    const dist = Math.max(Math.abs(la - lb) + 1e-4, Math.min(la + lb - 1e-4, len(to) || 1e-4)), u = unit(to);
    const v = unit(off(bendWay(W[U].q, R, J, P, u, pole && sub(pole, R)), u));
    const ca = Math.max(-1, Math.min(1, (la * la + dist * dist - lb * lb) / (2 * la * dist))), sa = Math.sqrt(1 - ca * ca);
    const joint = R.map((c, k) => c + la * (ca * u[k] + sa * v[k])), goal = R.map((c, k) => c + dist * u[k]);
    const y = unit(sub(joint, R)), g = sub(goal, R), k = dot(g, y);
    let zz = sub(g, scale(y, k));
    if (len(zz) < 1e-6) zz = scale(sub(v, scale(y, dot(v, y))), -1);   // (a limb straight at its full length: bent towards the pole, not nowhere)
    const z = unit(zz), x = cross(y, z);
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
  // (0.27) for copied movement: a joint near its limit eases into it instead of stopping dead (the last fifth of the
  // range is squeezed with tanh, so nothing pins or pops from frame to frame); how many joints went past their limit
  const soften = (a, L, knee = 0.8) => { const k = knee * L, sgn = a < 0 ? -1 : 1, x = Math.abs(a); return x <= k ? a : sgn * (k + (L - k) * Math.tanh((x - k) / Math.max(1e-6, L - k))); };
  function softClampBone(sk, start, i) {
    const lim = limitOf(sk.names[i]);
    if (!lim) return false;
    const q = sk.q[i], q0 = start.q[i];
    if (lim.hinge) {   // (only the bent end eases: a straight elbow or knee is left exactly as it is, sideways part and all)
      const ang = 2 * Math.atan2(q[0] * (q[3] < 0 ? -1 : 1), Math.abs(q[3])), lo = lim.hinge[0] * deg, hi = lim.hinge[1] * deg, k = hi - 0.2 * (hi - lo);
      if (ang >= lo - 1e-6 && ang <= k) return false;
      sk.q[i] = axisQ([1, 0, 0], ang < lo ? lo : k + (hi - k) * Math.tanh((ang - k) / Math.max(1e-6, hi - k)));
      return ang < lo - 1e-6 || ang > hi + 1e-6;
    }
    const fr = boneFrame(sk, i), d = qmul(conj(q0), q), v = swingTwist(d, fr), sw = Math.hypot(v[0], v[1]), L = lim[0] * deg, T = lim[1] * deg;
    const sw2 = soften(sw, L), k = sw > 1e-9 ? sw2 / sw : 1;
    sk.q[i] = qmul(q0, fromSwingTwist([v[0] * k, v[1] * k, soften(v[2], T)], fr));
    return sw > L + 1e-6 || Math.abs(v[2]) > T + 1e-6;
  }
  const softClampPose = (sk, start) => { let n = 0; for (let i = 0; i < sk.q.length; i++) if (softClampBone(sk, start, i)) n++; return n; };
  // (0.27) a hand that has gone into the chest is brought back out to its surface (the arm bent to reach it)
  // (0.29) the body's cross-section is an oval, wider than deep (a chest is about half as deep as it is wide), so a
  // hand resting on the chest or belly isn't taken for one inside it. side and front: the oval's half-widths.
  function torsoOval(sk) {
    const W = world(sk), at = n => sk.at[n] !== undefined ? W[sk.at[n]].t : null;
    const lh = at("l_thigh"), rh = at("r_thigh"), chest = at("spine2"), pel = at("pelvis");
    if (!lh || !rh || !chest || !pel) return null;
    const r = Math.max(0.05, 0.85 * len(sub(lh, rh))), ab = sub(chest, pel), axis = unit(ab);
    let side = sub(rh, lh); side = sub(side, scale(axis, dot(side, axis)));
    side = len(side) > 1e-6 ? unit(side) : unit(cross(axis, [0, 1, 0]));
    const front = cross(axis, side);
    // where p sits against the oval: c (the spine's nearest point), its offsets across and front-back, and how far
    // out it is (1 = on the oval's edge)
    const place = p => {
      const t = Math.max(0, Math.min(1, dot(sub(p, pel), ab) / Math.max(1e-9, dot(ab, ab)))), c = add(pel, scale(ab, t)), off = sub(p, c);
      const x = dot(off, side), y = dot(off, front);
      return {c, x, y, e: Math.hypot(x / (0.8 * r), y / (0.5 * r))};
    };
    return {r, side, front, place, at};
  }
  function pushOut(sk, limbs) {
    const T = torsoOval(sk);
    if (!T) return 0;
    let moved = 0;
    for (const s of ["l", "r"]) {
      const h = T.at(s + "_hand"), chain = limbs[s + "_hand"];
      if (!h || !chain) continue;
      const {c, x, y, e} = T.place(h);
      if (e >= 1) continue;
      // (out along the same line from the spine, just past the oval's edge; dead centre: out to the side it's on)
      const k = e > 1e-6 ? 1.06 / e : 0, nx = e > 1e-6 ? x * k : (s === "l" ? -1 : 1) * 0.85 * T.r, ny = e > 1e-6 ? y * k : 0;
      if (reach(sk, ...chain, add(c, add(scale(T.side, nx), scale(T.front, ny))))) moved++;
    }
    // (0.29) a foot inside the other leg (crossed legs that pass through each other) moved out sideways, the shorter
    // way (the side of the other leg it's already on), just far enough to touch rather than overlap. Legs touching
    // side by side are further apart than this, so a real cross isn't undone.
    const seg = (p, a, b) => { const ab = sub(b, a), t = Math.max(0, Math.min(1, dot(sub(p, a), ab) / Math.max(1e-9, dot(ab, ab)))); return add(a, scale(ab, t)); };
    for (const [sd, o] of [["l", "r"], ["r", "l"]]) {
      const W2 = world(sk), at2 = n => sk.at[n] !== undefined ? W2[sk.at[n]].t : null;
      const f = at2(sd + "_foot"), a = at2(o + "_thigh"), b = at2(o + "_calf"), c2 = at2(o + "_foot"), chain = limbs[sd + "_foot"];
      if (!f || !a || !b || !c2 || !chain) continue;
      const near = [seg(f, a, b), seg(f, b, c2)].sort((x, y) => len(sub(f, x)) - len(sub(f, y)))[0], d = len(sub(f, near)), need = T.r * 0.36;
      if (d >= need) continue;
      const across = dot(sub(f, near), T.side), dir = Math.abs(across) > 1e-4 ? Math.sign(across) : (sd === "l" ? -1 : 1);
      if (reach(sk, ...chain, add(f, scale(T.side, dir * (need - Math.abs(across)))))) moved++;
    }
    return moved;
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
  // (0.21) a joint's turn as swing and twist: how far the bone swings off its start about two lines across it (b1, b2)
  // and how far it twists about its own length (a), each its own slider that doesn't change the others (unlike three
  // angles applied one after another). The same split clampBone limits by: d = swing * twist.
  function boneFrame(sk, i) {
    const a = axisOf(sk, i), k = [0, 1, 2].reduce((m, j) => Math.abs(a[j]) > Math.abs(a[m]) ? j : m, 0);
    const [j1, j2] = [0, 1, 2].filter(j => j !== k), e = j => [0, 1, 2].map(c => c === j ? 1 : 0);
    const b1 = unit(sub(e(j1), scale(a, a[j1]))), b2 = cross(a, b1);
    return {a, b1, b2: dot(b2, e(j2)) < 0 ? scale(b2, -1) : b2};   // (b2 kept pointing the way of the bone's own axis)
  }
  function swingTwist(d, fr) {
    const {a, b1, b2} = fr, p = d[0] * a[0] + d[1] * a[1] + d[2] * a[2];
    let tw = qnorm([a[0] * p, a[1] * p, a[2] * p, d[3]]);
    const twist = 2 * Math.atan2(tw[0] * a[0] + tw[1] * a[1] + tw[2] * a[2], tw[3]);
    const sw = qmul(d, conj(tw)), s = sw[3] < 0 ? -1 : 1, v = [sw[0] * s, sw[1] * s, sw[2] * s], n = Math.hypot(...v);
    const ang = 2 * Math.atan2(n, Math.abs(sw[3])), r = n < 1e-12 ? [0, 0, 0] : scale(v, ang / n);
    return [dot(r, b1), dot(r, b2), Math.atan2(Math.sin(twist), Math.cos(twist))];
  }
  function fromSwingTwist([s1, s2, twist], fr) {
    const r = add(scale(fr.b1, s1), scale(fr.b2, s2)), ang = len(r);
    const swing = ang < 1e-12 ? [0, 0, 0, 1] : axisQ(scale(r, 1 / ang), ang);
    return qnorm(qmul(swing, axisQ(fr.a, twist)));
  }
  // (0.26) how closely a Sim's pose matches a person's points (from S3.bodyFrame: their own space, metres): the
  // Sim's joints and the person's matched up, the best fit of size, turn and place between them (Umeyama), then the
  // distance left at each joint, in 3D and across the picture (seen from the camera, `camDir` in the person's space)
  const SCORE_JOINTS = [["l_upperarm", "lsh"], ["r_upperarm", "rsh"], ["l_forearm", "lel"], ["r_forearm", "rel"], ["l_hand", "lwr"], ["r_hand", "rwr"],
                        ["l_thigh", "lhip"], ["r_thigh", "rhip"], ["l_calf", "lkn"], ["r_calf", "rkn"], ["l_foot", "lank"], ["r_foot", "rank"]];
  function jacobiEig3(A) {   // eigenvalues and vectors of a symmetric 3x3 (columns of V), for the best-fit turn
    const a = A.map(r => r.slice()), V = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
    for (let it = 0; it < 50; it++) {
      let p = 0, q = 1;
      for (const [i, j] of [[0, 1], [0, 2], [1, 2]]) if (Math.abs(a[i][j]) > Math.abs(a[p][q])) { p = i; q = j; }
      if (Math.abs(a[p][q]) < 1e-12) break;
      const th = 0.5 * Math.atan2(2 * a[p][q], a[q][q] - a[p][p]), c = Math.cos(th), sn = Math.sin(th);
      for (let k = 0; k < 3; k++) { const x = a[k][p], y = a[k][q]; a[k][p] = c * x - sn * y; a[k][q] = sn * x + c * y; }
      for (let k = 0; k < 3; k++) { const x = a[p][k], y = a[q][k]; a[p][k] = c * x - sn * y; a[q][k] = sn * x + c * y; }
      for (let k = 0; k < 3; k++) { const x = V[k][p], y = V[k][q]; V[k][p] = c * x - sn * y; V[k][q] = sn * x + c * y; }
    }
    return {vals: [a[0][0], a[1][1], a[2][2]], V};
  }
  // the turn R, scale s and shift t that best put points X onto points Y (least squares, never a mirror image; Umeyama):
  // R = U0 V0' + U1 V1' + (U0 x U1)(V0 x V1)' from the two largest singular directions, which is always a proper turn
  // and stays exact for flat point sets; null when the points are all in a line (no turn can be told)
  function bestFit(X, Y) {
    const n = X.length, mx = scale(X.reduce(add, [0, 0, 0]), 1 / n), my = scale(Y.reduce(add, [0, 0, 0]), 1 / n);
    const Xc = X.map(v => sub(v, mx)), Yc = Y.map(v => sub(v, my)), C = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
    let vx = 0;
    for (let k = 0; k < n; k++) { vx += dot(Xc[k], Xc[k]); for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) C[i][j] += Yc[k][i] * Xc[k][j]; }
    if (!(vx > 1e-12) || !C.flat().every(Number.isFinite)) return null;
    const CtC = [0, 1, 2].map(i => [0, 1, 2].map(j => C[0][i] * C[0][j] + C[1][i] * C[1][j] + C[2][i] * C[2][j]));
    const {vals, V} = jacobiEig3(CtC), order = [0, 1, 2].sort((a, b) => vals[b] - vals[a]);
    const Vc = order.map(k => [V[0][k], V[1][k], V[2][k]]), sv = order.map(k => Math.sqrt(Math.max(0, vals[k])));
    if (!(sv[1] > 1e-6 * sv[0])) return null;
    const Cv = v => [0, 1, 2].map(i => C[i][0] * v[0] + C[i][1] * v[1] + C[i][2] * v[2]);
    const U0 = unit(Cv(Vc[0])), u1 = Cv(Vc[1]), U1 = unit(sub(u1, scale(U0, dot(u1, U0))));
    const V0 = Vc[0], V1 = unit(sub(Vc[1], scale(V0, dot(Vc[1], V0)))), U2 = cross(U0, U1), V2 = cross(V0, V1);
    const rot = v => add(add(scale(U0, dot(V0, v)), scale(U1, dot(V1, v))), scale(U2, dot(V2, v)));
    const detC = C[0][0] * (C[1][1] * C[2][2] - C[1][2] * C[2][1]) - C[0][1] * (C[1][0] * C[2][2] - C[1][2] * C[2][0]) + C[0][2] * (C[1][0] * C[2][1] - C[1][1] * C[2][0]);
    const s = (sv[0] + sv[1] + (detC < 0 ? -1 : 1) * sv[2]) / vx;
    return {rot, s, apply: v => add(scale(rot(sub(v, mx)), s), my)};
  }
  function poseScore(sk, pts, camDir = [0, 1, 0]) {
    const W = world(sk), X = [], Y = [];
    for (const [b, m] of SCORE_JOINTS) if (sk.at[b] !== undefined && pts[MPP[m]]) { X.push(W[sk.at[b]].t); Y.push(pts[MPP[m]]); }
    if (X.length < 6) return null;
    const fit = bestFit(X, Y), c = unit(camDir);
    if (!fit) return null;
    let e3 = 0, e2 = 0;
    X.forEach((v, k) => { const r = sub(fit.apply(v), Y[k]); e3 += len(r); e2 += len(sub(r, scale(c, dot(r, c)))); });
    return {err3: e3 / X.length, err2: e2 / X.length};
  }
  // limbs passing through the body: a hand or elbow inside the chest, or a knee or foot inside the other leg (simple
  // round capsules sized from the Sim's hips)
  function bodyHits(sk) {
    const W = world(sk), at = n => sk.at[n] !== undefined ? W[sk.at[n]].t : null;
    const lh = at("l_thigh"), rh = at("r_thigh"), chest = at("spine2"), pel = at("pelvis");
    if (!lh || !rh || !chest || !pel) return 0;
    const T = torsoOval(sk), r = T.r;
    const segDist = (p, a, b) => { const ab = sub(b, a), t = Math.max(0, Math.min(1, dot(sub(p, a), ab) / Math.max(1e-9, dot(ab, ab)))); return len(sub(p, add(a, scale(ab, t)))); };
    let hits = 0;
    for (const n of ["l_hand", "r_hand", "l_forearm", "r_forearm"]) { const p = at(n); if (p && T.place(p).e < 0.95) hits++; }   // (0.29: the oval, a little inside its edge)
    for (const [s, o] of [["l", "r"], ["r", "l"]]) {
      const a = at(o + "_thigh"), b = at(o + "_calf"), c2 = at(o + "_foot");
      for (const n of [s + "_calf", s + "_foot"]) { const p = at(n); if (p && a && b && c2 && Math.min(segDist(p, a, b), segDist(p, b, c2)) < r * 0.35) hits++; }
    }
    return hits;
  }
  // (0.28) a hand's bends in degrees from MediaPipe's 21 hand points (wrist 0; thumb 1-4; index 5-8; middle 9-12; ring
  // 13-16; little 17-20), shaped as the game's hand poses are (F3D_HAND_SHAPES: thumb [turn in, base, tip], the others
  // [knuckle, finger]); the Sims' middle finger stands for the middle and ring fingers together
  function fingerAngles(H) {
    const bend = (a, b, c) => { const u = sub(H[b], H[a]), v = sub(H[c], H[b]), nu = len(u), nv = len(v); return nu < 1e-6 || nv < 1e-6 ? 0 : Math.acos(Math.max(-1, Math.min(1, dot(u, v) / (nu * nv)))) / deg; };
    const clampD = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
    const finger = (m, p, d, t) => [clampD(bend(0, m, p), 0, 90), clampD(0.65 * bend(m, p, d) + 0.35 * bend(p, d, t), 0, 100)];
    const ix = finger(5, 6, 7, 8), md = finger(9, 10, 11, 12), rg = finger(13, 14, 15, 16), pk = finger(17, 18, 19, 20);
    const th0 = clampD(Math.acos(Math.max(-1, Math.min(1, dot(unit(sub(H[2], H[1])), unit(sub(H[5], H[0])))))) / deg - 35, 0, 60);
    return {thumb: [th0, -clampD(bend(1, 2, 3), 0, 80), -clampD(bend(2, 3, 4), 0, 80)], index: ix, mid: [(md[0] + rg[0]) / 2, (md[1] + rg[1]) / 2], pinky: pk};
  }
  // the fingers of one hand ("l" or "r") set to those bends, as the game's hand poses set them
  const FINGER_BONES = {thumb: ["thumb0", "thumb1", "thumb2"], index: ["index0", "index1"], mid: ["mid0", "mid1"], pinky: ["pinky0", "pinky1"]};
  function fingerPose(sk, s, ang) {
    const sign = s === "r" ? 1 : -1;
    for (const [f, bones] of Object.entries(FINGER_BONES)) bones.forEach((b, j) => {
      const i = sk.at[s + "_" + b], v = ang[f]?.[j];
      if (i === undefined || v === undefined || !isFinite(v)) return;
      if (f !== "thumb") sk.q[i] = axisQ([0, 0, 1], sign * v * deg);
      else if (j === 0) sk.q[i] = qmul([0.3827, 0, 0, 0.9239], axisQ([0, 0, 1], sign * v * deg));
      else sk.q[i] = axisQ([1, 0, 0], v * deg);
    });
  }
  // (0.28) the hand turned so its palm lies as the person's does: the line from the wrist to the knuckles and the line
  // across the knuckles (little finger to index), from the body points (person's space, as bodyFrame gives them)
  function palmTurn(sk, s, P) {
    const h = sk.at[s + "_hand"], i0 = sk.at[s + "_index0"], p0 = sk.at[s + "_pinky0"];
    const w = P[MPP[s + "wr"]], ix = P[MPP[s + "ix"]], pk = P[MPP[s + "pi"]];
    if (h === undefined || i0 === undefined || p0 === undefined || !w || !ix || !pk) return false;
    const W = world(sk), frame = (wr, a, b) => { const f = unit(sub(mid(a, b), wr)), x = unit(sub(sub(a, b), scale(f, dot(sub(a, b), f)))); return fromAxes(f, x, cross(f, x)); };
    if (len(sub(ix, pk)) < 1e-4 || len(sub(mid(ix, pk), w)) < 1e-4) return false;
    const Fp = frame(w, ix, pk), Fs = frame(W[h].t, W[i0].t, W[p0].t);
    keepTurn(sk, h, qnorm(qmul(qmul(Fp, conj(Fs)), W[h].q)));
    return true;
  }
  // (0.87) a copied wrist kept to the bends the game's own dances use: measured on 30 of its dance clips (300 moments,
  // hand against forearm), the bend's median is 22-25 degrees, its 90th percentile about 50 and its 99th 71-76; a copy
  // from a dance video bent one wrist 46 degrees most of the time (the hand's turn read from three rough points),
  // which creases the Sim's skin into a hard edge at the wrist. The swing off the start pose is left alone up to
  // `knee` degrees and eased (tanh) towards `most` past it; the twist stays as it is (clampPose limits it).
  function easeWrist(sk, start, s, knee = 40, most = 70) {
    const i = sk.at[s + "_hand"];
    if (i === undefined) return false;
    const q = sk.q[i], q0 = start.q[i], d = qmul(conj(q0), q), a = axisOf(sk, i), p = d[0] * a[0] + d[1] * a[1] + d[2] * a[2];
    let twist = qnorm([a[0] * p, a[1] * p, a[2] * p, d[3]]);
    if (!isFinite(twist[3])) twist = [0, 0, 0, 1];
    const swing = qmul(d, conj(twist)), ang = angleOf(swing);
    if (ang <= knee * deg) return false;
    const want = soften(ang, most * deg, knee / most);
    sk.q[i] = qnorm(qmul(q0, qmul(capTurn(swing, want), twist)));
    return true;
  }
  // one side's arm, hand and leg posed as the other side's, mirrored across the Sim's middle (their x is to their
  // right, so a turn's y and z change sign): each bone's change from the start, in the Sim's own space
  const MIRRORED = ["clavicle", "upperarm", "forearm", "wrist", "hand", "thumb0", "thumb1", "thumb2", "index0", "index1",
                    "mid0", "mid1", "pinky0", "pinky1", "thigh", "calf", "foot", "toe"];
  // (each bone's own change from the start, against its parent, in the Sim's space: a turned or leaning back isn't
  // copied into the other arm)
  function mirror(sk, start, from, only = MIRRORED) {
    const to = from === "l" ? "r" : "l", Ws = world(start), pw = (k, i) => { const p = sk.parent[i]; return p < 0 ? [0, 0, 0, 1] : Ws[p].q; };
    for (const b of only) {
      const i = sk.at[from + "_" + b], j = sk.at[to + "_" + b];
      if (i === undefined || j === undefined) continue;
      const Pi = pw(0, i), Pj = pw(0, j);
      const C = qmul(qmul(Pi, qmul(sk.q[i], conj(start.q[i]))), conj(Pi)), Cm = [C[0], -C[1], -C[2], C[3]];
      sk.q[j] = qnorm(qmul(qmul(qmul(conj(Pj), Cm), Pj), start.q[j]));
    }
  }

  // ---- (step 10) a pose from body points, ours: MediaPipe's 33 "world" points of a person (metres from the middle of
  // their hips; x to the picture's right, y down, z away from the camera) as bone turns on a Sim's skeleton. The back
  // and head turn to match; each hand and foot is sent where the person's is, from the shoulder or hip, scaled to the
  // Sim's own limb, elbows and knees bending towards the person's; the hips drop so the lower foot stays on the floor.
  const MPP = {nose: 0, lear: 7, rear: 8, lsh: 11, rsh: 12, lel: 13, rel: 14, lwr: 15, rwr: 16, lpi: 17, rpi: 18, lix: 19, rix: 20, lth: 21, rth: 22,
               lhip: 23, rhip: 24, lkn: 25, rkn: 26, lank: 27, rank: 28};
  const mid = (a, b) => scale(add(a, b), 0.5);
  const angleOfQ = q => 2 * Math.acos(Math.min(1, Math.abs(q[3])));
  // the turn whose z is `up` and whose x is `right` (made square to up)
  const frameOf = (up, right) => { const z = unit(up), x = unit(sub(right, scale(z, dot(right, z)))); return fromAxes(x, cross(z, x), z); };
  // the points in the person's own space (x to their right, y to their front, z up, from the middle of the hips), and
  // which way they face (radians about the up direction, against the camera)
  // prev: the heading of the frame before, kept when the hips are one above the other (lying on one side, a cartwheel)
  function bodyFrame(raw, prev = null) {
    const p = raw.map(v => [v[0], v[2], -v[1]]);
    const hr = sub(p[MPP.rhip], p[MPP.lhip]), flat = Math.hypot(hr[0], hr[1]) < 0.02 && prev !== null;
    const R = flat ? cross([Math.cos(prev), Math.sin(prev), 0], [0, 0, 1]) : unit([hr[0], hr[1], 0]), F = cross([0, 0, 1], R), o = mid(p[MPP.lhip], p[MPP.rhip]);
    return {pts: p.map(v => { const d = sub(v, o); return [dot(d, R), dot(d, F), d[2]]; }), heading: Math.atan2(F[1], F[0])};
  }
  // (0.28) depth from bone length. One camera can't see how far a limb points towards it, and the pose model often
  // guesses too little: arms held straight out at the camera come back bent, the upper arm shrunk to half. A person's
  // bones keep their length, so over a clip each limb bone's true length is known (its longer showings, or the torso's
  // usual proportions if the clip never shows it side on); a bone seen shorter than that has the rest of its length
  // pointing towards or away from the camera, on the side the model put it. Across the picture nothing moves.
  // frames: each frame's raw points [x, y, z (depth), sure]; changed copies are returned, the frames themselves aren't
  const DEPTH_BONES = [[MPP.lsh, MPP.lel, 0.58, [13, 15, 17, 19, 21]], [MPP.lel, MPP.lwr, 0.5, [15, 17, 19, 21]],
                       [MPP.rsh, MPP.rel, 0.58, [14, 16, 18, 20, 22]], [MPP.rel, MPP.rwr, 0.5, [16, 18, 20, 22]],
                       [MPP.lhip, MPP.lkn, 0.83, [25, 27, 29, 31]], [MPP.lkn, MPP.lank, 0.8, [27, 29, 31]],
                       [MPP.rhip, MPP.rkn, 0.83, [26, 28, 30, 32]], [MPP.rkn, MPP.rank, 0.8, [28, 30, 32]]];
  function fixDepth(frames) {
    const ok = frames.filter(f => f && f.length >= 33);
    if (ok.length < 2) return frames;
    const pct = (xs, q) => { const s = xs.filter(isFinite).sort((a, b) => a - b); return s.length ? s[Math.min(s.length - 1, Math.floor(q * s.length))] : 0; };
    const dist = (f, i, j) => Math.hypot(f[j][0] - f[i][0], f[j][1] - f[i][1], f[j][2] - f[i][2]);
    const torso = pct(ok.map(f => len(sub(mid(f[MPP.lsh], f[MPP.rsh]).slice(0, 3), mid(f[MPP.lhip], f[MPP.rhip]).slice(0, 3)))), 0.5);
    // each bone's length: the longer of its 90th-percentile showing on either side (left and right match), and never
    // less than 90% of the usual share of the torso
    const L = DEPTH_BONES.map(([i, j, share], k) => {
      const twin = DEPTH_BONES[k ^ 2];   // (the same bone on the other side)
      return Math.max(pct(ok.map(f => dist(f, i, j)), 0.9), pct(ok.map(f => dist(f, twin[0], twin[1])), 0.9), 0.9 * share * torso);
    });
    const out = frames.map(f => f && f.map(v => v.slice()));
    // (0.59) the torso first: upright and at its full length in the picture, it can't lean far back or forward. The
    // model's depth sometimes laid it back by 60 degrees while the dancer stood straight (the Lindy hop clip), and the
    // Sim lay back with it. Depth beyond what the torso's length in the picture allows is taken off the upper body
    // (eased over neighbouring frames, as below).
    {
      const hipM = f => mid(f[MPP.lhip], f[MPP.rhip]), shM = f => mid(f[MPP.lsh], f[MPP.rsh]);
      const T = Math.max(torso, pct(ok.map(f => Math.hypot(shM(f)[0] - hipM(f)[0], shM(f)[1] - hipM(f)[1])), 0.9));
      const shW = f => Math.hypot(f[MPP.lsh][0] - f[MPP.rsh][0], f[MPP.lsh][1] - f[MPP.rsh][1]), wide = pct(ok.map(shW), 0.9);
      const shift = out.map(f => {
        if (!f) return 0;
        if (shW(f) < 0.75 * wide) return 0;   // (side or three-quarter on: the torso's length in the picture is the ruler's, not a sign it's upright)
        const a = hipM(f), b = shM(f), flat2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2, z = b[2] - a[2], most = Math.sqrt(Math.max(0, T * T - flat2));
        return Math.abs(z) > most + 0.05 ? Math.sign(z) * most - z : 0;
      });
      out.forEach((f, n) => {
        if (!f) return;
        let sw = 0, sv = 0;
        for (let m = -3; m <= 3; m++) { if (!out[n + m]) continue; const w = 4 - Math.abs(m); sv += w * shift[n + m]; sw += w; }
        const d = sv / sw;
        if (d) for (let c = 0; c <= 22; c++) f[c][2] += d;   // (the head, shoulders and arms move with the chest)
      });
    }
    DEPTH_BONES.forEach(([i, j, , kids], k) => {
      // which way the bone points along the camera, steadied over a few frames (a lone frame doesn't flip it)
      const dz = out.map(f => f ? f[j][2] - f[i][2] : 0);
      const shift = out.map((f, n) => {
        if (!f) return 0;
        const x = f[j][0] - f[i][0], y = f[j][1] - f[i][1], z = dz[n], flat2 = x * x + y * y;
        const r = Math.sqrt(flat2) / Math.max(1e-6, L[k]), part = Math.max(0, Math.min(1, (0.92 - r) / 0.12));
        // (0.59) seen at nearly its full length, a bone can't point far towards or away from the camera: depth the
        // model added beyond what its length allows is taken back off (only ever less, never more)
        if (!part) { const most = Math.sqrt(Math.max(0, L[k] * L[k] - flat2)); return Math.abs(z) > most + 0.05 ? Math.sign(z) * most - z : 0; }
        let side = 0;
        for (let m = -2; m <= 2; m++) side += dz[n + m] || 0;
        if (Math.abs(z) < 0.03 && Math.abs(side) < 0.1) return 0;   // (no clear side: left as the model has it)
        return part * (Math.sign(side || z) * Math.sqrt(L[k] * L[k] - flat2) - z);
      });
      // (the change eased over neighbouring frames, so it never jumps from one frame to the next: a jump would shake
      // the limb and make planted feet slide)
      out.forEach((f, n) => {
        if (!f) return;
        let sw = 0, sv = 0;
        for (let m = -3; m <= 3; m++) { if (!out[n + m]) continue; const w = 4 - Math.abs(m); sv += w * shift[n + m]; sw += w; }
        const d = sv / sw;
        if (d) for (const c of kids) f[c][2] += d;
      });
    });
    return out;
  }
  // (0.87) sitting. Seen from the front, a seated person's thighs point at the camera, and the pose model reads them
  // sloping down: on the chair-stand clip (CDC, Commons) the knees came 0.28 m in front of the hips and 0.19 m below,
  // a thigh 34 degrees below level, so the hips dropped a quarter of a metre and the Sim stood with bent knees. A sit is
  // told apart by both legs at once, held for 1.2 s or more: the knee well in front of the hip, the thigh at
  // least 35 degrees off straight down, the shin hanging (more down than forward) and the foot not behind the hips (a
  // crouch keeps the feet under the hips; a knee lift is one leg). Then each thigh is raised to the game's 7 degrees below level about the
  // hip (keeping its length; eased in and out over the frames round it), the shin keeping its slant, so the hips come
  // down onto the seat as the feet go to the floor.
  // P: each frame's points in the person's space (bodyFrame's pts: x their right, y their front, z up), changed in place;
  // gives each frame's seat weight (0 standing to 1 seated)
  const LEG_PTS = [[MPP.lhip, MPP.lkn, [MPP.lank, 29, 31]], [MPP.rhip, MPP.rkn, [MPP.rank, 30, 32]]];
  // (0.90) the game's seated thighs: 5-9 degrees below level (dining chair -9, living chair and sofa -5, stool -7;
  // the anthropometry session's anim_sitting.json), so 7 below rather than level
  const SEAT_THIGH = 83 * deg;
  // (1051 to 1056) Sitting or a dancer's bent knees? Every change to this has to pass the fixed set in studio/tests/sitting_set.js: made-up
  // bodies filmed from every side and height, and the real clips' own readings.
  // tilt: a camera looking down (or up) tips the whole reading, and a dancer's half squat tipped 25 degrees is the very shape of someone on a
  // chair. So it's measured from the moments they stand (the hips straight above the ankles), and taken off. In a clip where they never stand,
  // the back's usual lean stands for it: that's a guess, so there a tilted shape counts only with the knees bent past SEAT.knee.
  // legs (legsSeen): how far the knees are below the hips in the picture, against the ankles below the knees: 0.3 to 0.55 for someone seated,
  // 0.69 to 0.79 for the Hiplet dancer up on her toes. Low, it's the best sign there is, as the reader makes thighs that point at the camera slope
  // down. null: the feet are out of the picture, so the thighs alone decide; NaN: seen from behind.
  // (1074) A frame counts as standing only with the hips open too (within SEAT.open): a seated body whose thighs read sloping isn't upright.
  // (1102) Or with the knees SEAT.more degrees straighter than they get in the clip: a dancer whose stance is bent over goes on down from it,
  // and that sitter, much the same shape, doesn't. (1105) Their thighs come down by as much too: a sitter who only straightens their knees isn't up.
  // (1073, 1103) Someone who never stands, whose knees move by SEAT.moves degrees or more over six seconds and their thighs by SEAT.thighs, is dancing:
  // real dancers' thighs go through 12 to 118, real sitters' 0 to 14, whatever their feet do. With the knees well bent they have to go up and down
  // as well (SEAT.turns): someone who sits down moves as much, once.
  // (1105, 1131) Shins that swing by SEAT.swing or more while the thighs keep still (SEAT.still) are a sitter's: nobody standing can do that with both legs.
  // (1076) Thighs near level with the feet well tucked back are a sitter's: no dancer's thighs come up that far.
  // sure: how sure the model is of the surer knee; under half, only level thighs count, and out of view (below 0) no one is sat.
  // Not told apart: someone who holds one squat, hardly moving, the whole clip long reads just as someone seated filmed from above or below.
  const SEAT = {stood: 55, open: 30, more: 8, moves: 36, thighs: 16, turns: 3, swing: 24, still: 10, stands: 10, spread: 25, down: 28, up: 12, away: 40, legs: 0.55, legsTilt: 0.6, legsUp: 0.4, thigh: 55, low: 42, level: 72, ahead: 0.22, aheadLow: 0.08, shin: 55, knee: 76};
  const between = (a, b) => Math.acos(Math.max(-1, Math.min(1, dot(a, b) / Math.max(1e-6, len(a) * len(b))))) / deg;
  const kneesOf = p => LEG_PTS.map(([h, k, [a]]) => between(sub(p[k], p[h]), sub(p[a], p[k])));   // (degrees, 0 for a straight leg)
  const hipsOf = p => 180 - between(sub(mid(p[MPP.lsh], p[MPP.rsh]), mid(p[MPP.lhip], p[MPP.rhip])), LEG_PTS.reduce((t, [h, , [a]]) => add(t, sub(p[a], p[h])), [0, 0, 0]));   // (the back against the legs' line, 0 for upright)
  // {seated: true or false a frame, tilt, known}: before the runs too short for a sit are left out
  function seatedFrames(P, legs = null, sure = null) {
    const middle = xs => { const s = xs.filter(v => v != null && !Number.isNaN(v)).sort((a, b) => a - b); return s.length ? s[s.length >> 1] : null; };
    const round = (xs, f) => xs.slice(Math.max(0, f - 7), f + 8), clear = f => !sure || sure[f] >= 0.5;
    const folds = P.filter(Boolean).map(p => Math.max(...kneesOf(p))).sort((x, y) => x - y), most = folds[Math.floor(0.95 * (folds.length - 1))] || 0;
    const thighs = (p, q = [0, 0, 0, 1]) => LEG_PTS.reduce((t, [h, k]) => t + between(qrot(q, sub(p[k], p[h])), [0, 0, -1]), 0) / 2;   // (degrees off straight down)
    const offs = P.filter(Boolean).map(p => thighs(p)).sort((x, y) => x - y), high = offs[Math.floor(0.95 * (offs.length - 1))] || 0;
    const down = P.map((p, f) => { if (!p || !clear(f) || legs && legs[f] !== null && legs[f] <= SEAT.legs || Math.max(...kneesOf(p)) >= SEAT.stood || hipsOf(p) > SEAT.open && (Math.max(...kneesOf(p)) > most - SEAT.more || thighs(p) > high - SEAT.more)) return null; const v = LEG_PTS.reduce((t, [h, , [a]]) => add(t, sub(p[a], p[h])), [0, 0, 0]); return Math.atan2(-v[1], -v[2]) / deg; }).filter(v => v !== null).sort((a, b) => a - b);
    const known = down.length >= SEAT.stands && down[down.length * 3 >> 2] - down[down.length >> 2] < SEAT.spread;
    const away = !!legs && legs.filter(v => Number.isNaN(v)).length * 2 > legs.filter(v => v !== null).length;
    const lean = middle(P.map(p => { if (!p) return null; const u = sub(mid(p[MPP.lsh], p[MPP.rsh]), mid(p[MPP.lhip], p[MPP.rhip])); return Math.atan2(u[1], u[2]) / deg; })) || 0;
    const tilt = known ? Math.max(-45, Math.min(45, middle(down))) : Math.max(-(away ? SEAT.away : SEAT.up), Math.min(SEAT.down, lean));
    const level = axisQ([1, 0, 0], tilt * deg);
    const bends = P.map(p => p ? kneesOf(p).reduce((a, b) => a + b) / 2 : null);
    const highs = P.map(p => p ? thighs(p, level) : null), six = (xs, f) => { const a = Math.max(0, Math.min(P.length - 91, f - 45)); return xs.slice(a, a + 91).filter(v => v !== null); };   // (the six seconds round a frame)
    const span = (xs, f) => { const b = six(xs, f).sort((x, y) => x - y), n = b.length - 1; return [b[Math.ceil(0.05 * n)], b[Math.floor(0.95 * n)] - b[Math.ceil(0.05 * n)]]; };
    const turns = f => { const [lo, by] = span(highs, f); let up = null, n = 0; for (const v of six(highs, f)) { const now = v > lo + 0.75 * by ? true : v < lo + 0.25 * by ? false : up; if (up !== null && now !== up) n++; up = now; } return n; };
    const moving = (f, bent) => span(bends, f)[1] > SEAT.moves && span(highs, f)[1] > SEAT.thighs && (!bent || turns(f) >= SEAT.turns);
    const swings = f => span(bends, f)[1] > SEAT.swing && span(highs, f)[1] < SEAT.still;
    const shaped = (p, q, L, dim) => {
      const g = LEG_PTS.map(([h, k, [a]]) => { const th = qrot(q, sub(p[k], p[h])), s = qrot(q, sub(p[a], p[k])), lt = len(th), ls = len(s); return {off: between(th, [0, 0, -1]), fore: th[1] / Math.max(1e-6, lt), shin: Math.abs(Math.atan2(-s[1], -s[2])) / deg, ahead: (th[1] + s[1]) / Math.max(1e-6, lt + ls)}; });
      const off = (g[0].off + g[1].off) / 2, least = Math.min(g[0].off, g[1].off), ahead = (g[0].ahead + g[1].ahead) / 2;
      if (Math.min(g[0].fore, g[1].fore) < 0.3) return false;
      if ((L === null || dim) && least > SEAT.level && off < 110) return true;   // (the feet out of the picture, or hidden: level thighs)
      if (dim) return false;
      const low = L !== null && !Number.isNaN(L) && L <= (tilt < -8 ? SEAT.legsUp : known ? SEAT.legsTilt : SEAT.legs);
      if (Math.max(g[0].shin, g[1].shin) > (low ? 75 : SEAT.shin)) return false;
      const tucked = least > SEAT.level;
      if (low) return least > SEAT.low - 8 && off > SEAT.low && ahead > (known && !tucked ? SEAT.ahead : SEAT.aheadLow);
      return least > SEAT.thigh - 8 && off > SEAT.thigh && ahead > (tucked ? SEAT.aheadLow : SEAT.ahead);
    };
    const seated = P.map((p, f) => {
      if (!p) return false;
      const dim = sure ? middle(round(sure, f)) : 1, near = legs ? round(legs, f) : [], L = near.some(v => v != null && !Number.isNaN(v)) ? middle(near) : near.some(v => Number.isNaN(v)) ? NaN : legs ? null : NaN;
      if (dim < 0) return false;
      const least = Math.min(...kneesOf(p)), plain = L <= SEAT.legs;
      if (!known && (least < SEAT.knee && !plain && (away || Math.abs(tilt) > 15) && !swings(f) || moving(f, least >= SEAT.knee))) return false;
      return shaped(p, level, L, dim < 0.5);
    });
    return {seated, tilt, known};
  }
  // a clip's usual forward lean of the back (the hips to the shoulders, in the person's own space), as an angle; null past most, or for none
  function usualLean(frames, most) {
    let y = 0, z = 0;
    for (const P of frames) { if (!P) continue; const u = unit(sub(mid(P[MPP.lsh], P[MPP.rsh]), mid(P[MPP.lhip], P[MPP.rhip]))); y += u[1]; z += u[2]; }
    const a = Math.atan2(y, z);
    return z > 0 && Math.abs(a) <= most ? a : null;
  }
  // (28 Dec) all: the player says this person sits all through, so nothing is guessed. Thighs that point down, or back, are brought up ahead of them, and
  // legs out of the picture (someone at a desk) hang from the seat rather than as the model guessed.
  function seatAll(P, sure) {
    P.forEach((p, f) => {
      if (!p) return;
      const unseen = !!sure && sure[f] < 0;
      for (const [h, k, ends] of LEG_PTS) {
        const t = sub(p[k], p[h]), s = sub(p[ends[0]], p[k]), lt = len(t), ls = len(s), side = h === MPP.rhip ? 1 : -1;
        const off = Math.acos(Math.max(-1, Math.min(1, -t[2] / Math.max(1e-6, lt))));
        if (!unseen && off >= SEAT_THIGH && t[1] > 0) continue;
        const flat = Math.hypot(t[0], t[1]), ahead = !unseen && t[1] > 0.5 * flat && flat > 0.2 * lt ? [t[0] / flat, t[1] / flat] : [side * 0.12, 0.993];
        const k2 = add(p[h], [lt * Math.sin(SEAT_THIGH) * ahead[0], lt * Math.sin(SEAT_THIGH) * ahead[1], -lt * Math.cos(SEAT_THIGH)]);
        const mv = unseen ? sub(add(k2, [0, 0, -ls]), p[ends[0]]) : sub(k2, p[k]);
        for (let c = 0; c < 3; c++) p[k][c] = k2[c];
        ends.forEach((e, n) => { if (p[e]) { const at = unseen && n ? add(p[ends[0]], n === 1 ? [0, -0.05, -0.03] : [0, 0.14, -0.05]) : add(p[e], mv); for (let c = 0; c < 3; c++) p[e][c] = at[c]; } });
      }
    });
    return P.map(p => p ? 1 : 0);
  }
  const SIT_RUN = 12;   // (650, 28 Dec 2026: 0.8 s at 15 a second, was 18, so a quick sit is copied; at 9, hundreds of made-up dancers read as sitting)
  function seatFix(P, minRun = SIT_RUN, legs = null, sure = null, all = false) {
    if (all) return seatAll(P, sure);
    const {seated} = seatedFrames(P, legs, sure);
    // (only runs of minRun frames or more: a sit is held; a stride or a jump isn't)
    // A few frames read otherwise in the middle of one don't end it, and one the clip starts or ends in needn't be all there
    const keep = seated.slice(), n = P.length;
    for (let f = 1; f < n; f++) if (!keep[f] && keep[f - 1]) { let e = f; while (e < n && !keep[e]) e++; if (e < n && e - f <= 4) keep.fill(true, f, e); f = e; }
    for (let f = 0; f < n;) { if (!keep[f]) { f++; continue; } let e = f; while (e < n && keep[e]) e++; if (e - f < (n >= 2 * minRun && (f === 0 || e === n) ? minRun * 2 / 3 : minRun)) keep.fill(false, f, e); f = e; }
    const w = keep.map((_, f) => { let sw = 0, sv = 0; for (let m = -4; m <= 4; m++) { if (keep[f + m] === undefined) continue; const k = 5 - Math.abs(m); sv += k * (keep[f + m] ? 1 : 0); sw += k; } return sv / sw; });
    P.forEach((p, f) => {
      if (!p || w[f] <= 0) return;
      for (const [h, k, ends] of LEG_PTS) {
        const t = sub(p[k], p[h]), off = Math.acos(Math.max(-1, Math.min(1, -t[2] / Math.max(1e-6, len(t)))));
        if (off >= SEAT_THIGH) continue;
        // (turned about the hip's side-to-side line, in the leg's own up-and-forward plane)
        const side = unit(cross(t, [0, 0, -1])), q = axisQ(side, -(SEAT_THIGH - off) * w[f]);
        const k2 = add(p[h], qrot(q, t)), mv = sub(k2, p[k]);
        for (let c = 0; c < 3; c++) p[k][c] = k2[c];
        for (const e of ends) if (p[e]) for (let c = 0; c < 3; c++) p[e][c] += mv[c];
      }
    });
    return w;
  }
  const chestOf = P => frameOf(sub(mid(P[MPP.lsh], P[MPP.rsh]), mid(P[MPP.lhip], P[MPP.rhip])), sub(P[MPP.rsh], P[MPP.lsh]));
  // (0.30) the head's turn from the ears and the nose: across from ear to ear, ahead from between the ears to the nose.
  // Before, "up" was from the shoulders to the ears, which hardly moves when someone nods, so nods weren't copied.
  const headOf = P => {
    const right = sub(P[MPP.rear], P[MPP.lear]), ahead = sub(P[MPP.nose], mid(P[MPP.lear], P[MPP.rear]));
    const up = cross(right, ahead);
    return len(up) > 1e-6 ? frameOf(up, right) : frameOf(sub(mid(P[MPP.lear], P[MPP.rear]), mid(P[MPP.lsh], P[MPP.rsh])), right);
  };
  // the head's usual turn against the chest over a whole clip (its average): the head moves from this, so a person who
  // holds their head a little forward doesn't give the Sim a bowed head
  // (0.31) the turn that takes off a clip's usual forward or backward lean of the chest (from the hips to the
  // shoulders, in the person's own space as bodyFrame gives it: y ahead, z up): its average, about the person's
  // left-right line only, so a sideways lean (which comes from the picture itself) and every change in the lean stay
  function leanFix(frames) {
    const a = usualLean(frames, 30 * deg);   // (a clip mostly bowing, lying or crawling has no upright to go back to: left as it is)
    return a !== null ? axisQ([1, 0, 0], Math.max(-25 * deg, Math.min(25 * deg, a))) : null;
  }
  // (1051) where the legs are only guessed at, the hips are too, and the back tipped 40 to 57 degrees with them (the Lindy hop clip): there it leans
  // up to 20 degrees and no more. P: bodyFrame's points, changed in place; guessed: true for each such frame
  function steadyBack(P, guessed, most = 20 * deg) {
    P.forEach((p, f) => {
      if (!p || !guessed[f]) return;
      const c = mid(p[MPP.lhip], p[MPP.rhip]), up = unit(sub(mid(p[MPP.lsh], p[MPP.rsh]), c)), a = Math.acos(Math.max(-1, Math.min(1, up[2])));
      if (!(a > most)) return;
      const ax = cross(up, [0, 0, 1]), q = len(ax) > 1e-6 ? axisQ(unit(ax), a - most) : axisQ([1, 0, 0], a - most);
      for (let i = 0; i < 23; i++) p[i] = add(c, qrot(q, sub(p[i], c)));
    });
  }
  // (0.31) a turn series steadied: seq, each frame's [x, y, z, w]. Spikes (a frame far from the in-between of the
  // frames either side while those two are close: a twitch, not a fast move) are put back on that in-between; then,
  // with sigma > 0, a light smoothing over the frames round each (quaternions made the same way round first)
  function steadyTurns(seq, sigma = 0) {
    const n = seq.length, out = seq.map(q => q.slice());
    const ang = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3])));
    for (let f = 1; f < n - 1; f++) {
      const midq = qnorm(slerp(out[f - 1], out[f + 1], 0.5)), gap = ang(out[f - 1], out[f + 1]);
      if (ang(out[f], midq) > 0.6 * gap + 8 * deg) out[f] = midq;
    }
    if (!(sigma > 0)) return out;
    const R = Math.ceil(2 * sigma), kern = Array.from({length: 2 * R + 1}, (_, k) => Math.exp(-((k - R) ** 2) / (2 * sigma * sigma)));
    return out.map((q, f) => {
      const acc = [0, 0, 0, 0];
      for (let k = -R; k <= R; k++) { const g = out[f + k]; if (!g) continue; const s = g[0] * q[0] + g[1] * q[1] + g[2] * q[2] + g[3] * q[3] < 0 ? -1 : 1; for (let c = 0; c < 4; c++) acc[c] += kern[k + R] * s * g[c]; }
      return qnorm(acc);
    });
  }
  // the same for a number series (the hips' height, the body's turn): a frame far from the in-between of its
  // neighbours, while they're close, put back on it
  function steadyNumbers(xs, tol) {
    const out = xs.slice();
    for (let f = 1; f < out.length - 1; f++) { const m = (out[f - 1] + out[f + 1]) / 2, gap = Math.abs(out[f + 1] - out[f - 1]); if (Math.abs(out[f] - m) > 0.6 * gap + tol) out[f] = m; }
    return out;
  }
  function headRest(frames) {
    const sum = [0, 0, 0, 0];
    for (const P of frames) {
      const r = qmul(conj(chestOf(P)), headOf(P)), sg = dot([sum[0], sum[1], sum[2]], [r[0], r[1], r[2]]) + sum[3] * r[3] < 0 ? -1 : 1;
      for (let k = 0; k < 4; k++) sum[k] += sg * r[k];
    }
    return qnorm(sum);
  }
  // a turn (in the Sim's space) about bone i's own joint
  const turnBy = (sk, i, q) => {
    const ang = angleOfQ(q);
    if (ang < 1e-7) return;
    const s = q[3] < 0 ? -1 : 1;
    turnWorld(sk, i, unit([q[0] * s, q[1] * s, q[2] * s]), ang);
  };
  const part = (q, t) => slerp([0, 0, 0, 1], q, t);
  // (0.27) the joint the whole body hangs from: the Sims' skeleton has the spine and the pelvis side by side under
  // root_rot, so raising, carrying or turning only the pelvis moved the legs alone and kinked the waist
  const bodyRoot = sk => sk.at.root_rot ?? sk.at.root_trans ?? sk.at.pelvis;
  // which way a knee bends towards in the Sim's own space (its shin is square to it), and how far, from straight
  const kneeWay = (sk, sd) => {
    const W = world(sk), [H, K, F] = ["thigh", "calf", "foot"].map(n => W[sk.at[sd + n]]), shin = unit(sub(F.t, K.t));
    return {way: unit(cross(shin, qrot(K.q, [1, 0, 0]))), bend: Math.acos(Math.max(-1, Math.min(1, dot(unit(sub(K.t, H.t)), shin))))};
  };
  // (8.47) A copied foot turned out (or in) as far as its knee is: the points say little about the foot itself, and left facing dead ahead
  // under a knee turned to the side the whole shin looked twisted (the game's own dances keep the two within about 26 degrees).
  const TOES = {share: 0.85, most: 70 * deg};
  function toesAfterKnee(sk, base, sd) {
    const now = kneeWay(sk, sd), was = kneeWay(base, sd), flat = v => Math.hypot(v[0], v[1]);
    if (flat(now.way) < 0.3 || flat(was.way) < 0.3) return;   // (a shin lying level: its knee points up or down)
    const yaw = wrap(Math.atan2(now.way[1], now.way[0]) - Math.atan2(was.way[1], was.way[0]));
    turnWorld(sk, sk.at[sd + "foot"], [0, 0, 1], Math.max(-TOES.most, Math.min(TOES.most, yaw * TOES.share)) * over(now.bend, 5 * deg, 20 * deg));
  }
  // {sk, lift}: the Sim's skeleton (base, not changed) posed as the person's points P (in bodyFrame's space).
  // opts.feet (true unless false): hips lowered or raised so the lower foot stays on the floor; opts.rest: headRest's
  function fromPoints(base, P, opts = {}) {
    const sk = copySk(base), at = n => sk.at[n], has = n => at(n) !== undefined;
    let W = world(sk);
    const T = n => (has(n) ? W[at(n)].t : null);
    let lift = 0;
    const legs = ["l_thigh", "l_calf", "l_foot", "r_thigh", "r_calf", "r_foot"].every(has);
    if (opts.feet !== false && legs && has("pelvis")) {
      const legS = (len(sub(T("l_calf"), T("l_thigh"))) + len(sub(T("l_foot"), T("l_calf"))) + len(sub(T("r_calf"), T("r_thigh"))) + len(sub(T("r_foot"), T("r_calf")))) / 2;
      const legP = (len(sub(P[MPP.lkn], P[MPP.lhip])) + len(sub(P[MPP.lank], P[MPP.lkn])) + len(sub(P[MPP.rkn], P[MPP.rhip])) + len(sub(P[MPP.rank], P[MPP.rkn]))) / 2;
      const floor = Math.min(T("l_foot")[2], T("r_foot")[2]), hipS = mid(T("l_thigh"), T("r_thigh"))[2] - floor;
      const hipP = -Math.min(P[MPP.lank][2], P[MPP.rank][2]) * legS / Math.max(0.05, legP);
      lift = Math.max(-hipS * 0.8, Math.min(0.3, hipP - hipS));
      const pi = bodyRoot(sk), pp = sk.parent[pi];
      sk.t[pi] = add(sk.t[pi], qrot(pp < 0 ? [0, 0, 0, 1] : conj(W[pp].q), [0, 0, lift]));
      W = world(sk);
    }
    const spine = ["spine0", "spine1", "spine2"].filter(has);
    const torso = spine.length && ["l_upperarm", "r_upperarm", "l_thigh", "r_thigh"].every(has);
    if (torso) {   // (the back: hips-to-shoulders line and shoulder line, shared out along the spine)
      const Q0 = frameOf(sub(mid(T("l_upperarm"), T("r_upperarm")), mid(T("l_thigh"), T("r_thigh"))), sub(T("r_upperarm"), T("l_upperarm")));
      // (0.31) opts.lean: the clip's usual forward lean taken off (leanFix): the model guesses how far the chest is
      // in front of the hips, and its guess leaned an upright dancer 22 degrees
      const each = part(qmul(opts.lean ? qmul(opts.lean, chestOf(P)) : chestOf(P), conj(Q0)), 1 / spine.length);
      for (const n of spine) turnBy(sk, at(n), each);
      W = world(sk);
    }
    if (has("head") && opts.rest && torso) {   // (the head: its change from the clip's usual, against the chest)
      const d = qmul(qmul(conj(chestOf(P)), headOf(P)), conj(opts.rest));
      const C = frameOf(sub(mid(T("l_upperarm"), T("r_upperarm")), mid(T("l_thigh"), T("r_thigh"))), sub(T("r_upperarm"), T("l_upperarm")));
      const dw = qmul(qmul(C, d), conj(C));
      if (has("neck")) turnBy(sk, at("neck"), part(dw, 0.4));
      turnBy(sk, at("head"), part(dw, has("neck") ? 0.6 : 1));
      W = world(sk);
    }
    // (0.29) each bone points the way the person's does, at the Sim's own length: the elbow (knee) where the upper arm
    // (thigh) points, the hand (foot) where the forearm (calf) points from there. Before, the whole shoulder-to-wrist
    // line was stretched by one factor from the person's arm length, so an arm the model saw short (pointing at the
    // camera) threw the hand far past where it was: a hand on the chest ended up beyond the other shoulder.
    // (8.58, item 136) The Sim's limbs start hanging down. Carried from there to straight up, a limb can go round by any side, and
    // which one was chance: arms held overhead rolled to and fro with the video's noise. So one going well past level is first turned
    // out and forwards a little, more the higher it goes, and carried on from there, as a person raises an arm.
    // (520) out and forwards by their own chest and hips, not the room: leaning far over, lying down or in a handstand too
    const ways = has("l_upperarm") && has("r_upperarm") ? sub(T("r_upperarm"), T("l_upperarm")) : [1, 0, 0];
    const chest = torso ? (opts.lean ? qmul(opts.lean, chestOf(P)) : chestOf(P)) : frameOf([0, 0, 1], ways);
    const rightward = qrot(chest, [1, 0, 0]), front = qrot(chest, [0, 1, 0]);
    const wayRound = (sd, a, A, C, to) => {
      const was = unit(sub(C, A)), w = over(Math.acos(Math.max(-1, Math.min(1, dot(was, unit(to))))), 100 * deg, 150 * deg);
      if (!w) return;
      const m = unit(add(scale(rightward, sd === "r_" ? 1 : -1), front)), ax = cross(was, m), s = len(ax);
      if (s > 1e-6) { turnWorld(sk, at(sd + a), scale(ax, 1 / s), w * Math.atan2(s, dot(was, m))); W = world(sk); }
    };
    const limb = (sd, a, b, c, pa, pb, pc) => {
      const A = T(sd + a);
      if (!A || !T(sd + b) || !T(sd + c)) return;
      if (!opts.chain) wayRound(sd, a, A, T(sd + c), sub(P[pc], P[pa]));
      const B = T(sd + b), C = T(sd + c);
      const u1 = sub(P[pb], P[pa]), u2 = sub(P[pc], P[pb]);
      if (opts.chain || len(u1) < 1e-6 || len(u2) < 1e-6) {   // (as before 0.29, kept for comparing)
        const k = (len(sub(B, A)) + len(sub(C, B))) / Math.max(0.05, len(u1) + len(u2));
        reach(sk, sd + a, sd + b, sd + c, add(A, scale(sub(P[pc], P[pa]), k)), add(A, scale(u1, k)));
      } else {
        const E = add(A, scale(unit(u1), len(sub(B, A))));
        reach(sk, sd + a, sd + b, sd + c, add(E, scale(unit(u2), len(sub(C, B)))), E);
      }
      W = world(sk);
    };
    limb("l_", "upperarm", "forearm", "hand", MPP.lsh, MPP.lel, MPP.lwr);
    limb("r_", "upperarm", "forearm", "hand", MPP.rsh, MPP.rel, MPP.rwr);
    limb("l_", "thigh", "calf", "foot", MPP.lhip, MPP.lkn, MPP.lank);
    limb("r_", "thigh", "calf", "foot", MPP.rhip, MPP.rkn, MPP.rank);
    if (legs) for (const sd of ["l_", "r_"]) toesAfterKnee(sk, base, sd);
    return {sk, lift};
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
  // (Studio 1.04, plan 2b) changing from one animation or pose to another as the game does: over 233 ms (half the
  // clip if it's shorter than 467 ms), a straight-line weight, each bone's turn and place blended relative to its
  // parent (slerp, a plain blend when the turns are nearly the same), so limbs keep their length on the way. bones:
  // [bone number] = {q, t}; a tree gives each bone's nearest drawn parent (treeOf: face3d's "parents" with the frames;
  // treeOfSk: a skeleton). The same sums as the tracker's F3D_FADE (index.html).
  const FADE_MS = 700 / 3;
  const fadeMs = clipMs => Math.max(1, Math.min(FADE_MS, (clipMs || 0) / 2 || FADE_MS));
  const treeOf = anim => {
    if (!anim?.parents || anim.parents.length !== anim.bones?.length) return null;
    const parent = {}, order = [], seen = new Set(), put = k => {
      if (seen.has(k)) return;
      seen.add(k);
      if (anim.parents[k] >= 0) put(anim.parents[k]);
      order.push(anim.bones[k]);
    };
    anim.bones.forEach((b, k) => { parent[b] = anim.parents[k] >= 0 ? anim.bones[anim.parents[k]] : -1; });
    anim.bones.forEach((b, k) => put(k));
    return {order, parent};
  };
  const treeOfSk = sk => {
    if (!sk?.num) return null;
    const parent = {}, order = [];
    sk.num.forEach((n, i) => {
      if (n < 0) return;
      let p = sk.parent[i];
      while (p >= 0 && sk.num[p] < 0) p = sk.parent[p];
      parent[n] = p >= 0 ? sk.num[p] : -1; order.push(n);
    });
    return {order, parent};
  };
  const fadePose = (from, to, w, tree) => {
    if (!from || !to || w >= 1) return to;
    w = Math.max(0, w);
    const out = [], order = tree?.order || to.map((x, b) => b).filter(b => to[b]);
    const local = (P, X) => { const c = conj(P.q); return {q: qmul(c, X.q), t: qrot(c, sub(X.t, P.t))}; };
    const lerp = (a, b) => add(a, scale(sub(b, a), w));
    for (const b of order) {
      const f = from[b], g = to[b];
      if (!g) continue;
      if (!f) { out[b] = g; continue; }
      const p = tree ? tree.parent[b] : -1;
      if (p === undefined || p < 0 || !from[p] || !to[p] || !out[p]) { out[b] = {q: slerp(f.q, g.q, w), t: lerp(f.t, g.t)}; continue; }
      const lf = local(from[p], f), lg = local(to[p], g), P = out[p];
      out[b] = {q: qmul(P.q, slerp(lf.q, lg.q, w)), t: add(qrot(P.q, lerp(lf.t, lg.t)), P.t)};
    }
    to.forEach((g, b) => { if (g && !out[b]) out[b] = g; });
    return out;
  };
  const near = (a, b, e = 1e-6) => (Array.isArray(a) ? a.every((c, i) => Math.abs(c - b[i]) < e) : Math.abs(a - b) < e);
  // (0.30) "move like a Sims 2 animation": the game's own animations go pose to pose, each move easing out of one
  // pose and into the next, where a person's movement is full of small shakes and drifts. seq: each frame's turns of
  // one bone ([x, y, z, w]); speed: each frame's total movement (all the bones it's done for). The poses kept are where
  // the movement slows to a stop (its lowest points), at least minGap frames apart and at most maxGap, with the first
  // and last; between two, the bone eases from one to the other (smoothstep). Gives the frames the poses are at.
  function keyPoses(speed, minGap = 3, maxGap = 12) {
    const n = speed.length, keys = [0];
    for (let f = 1; f < n - 1; f++) {
      const last = keys[keys.length - 1];
      if (f - last >= maxGap) { keys.push(f); continue; }
      if (f - last >= minGap && speed[f] <= speed[f - 1] && speed[f] <= speed[f + 1]) keys.push(f);
    }
    if (n > 1 && keys[keys.length - 1] !== n - 1) {
      if (n - 1 - keys[keys.length - 1] < minGap && keys.length > 1) keys[keys.length - 1] = n - 1; else keys.push(n - 1);
    }
    return keys;
  }
  // (0.72, C9) the game's own ease across a move (the anthropometry session's survey, anim_style_stats.json: 21,549
  // turns of 10 degrees or more in the game's dance and social clips, speed in ten equal parts of each, mean 1): a
  // soft start and end and a flatter top than smoothstep (peak 1.34 against 1.49), highest just before the middle
  const GAME_SPEED = [0.341, 0.74, 1.156, 1.269, 1.336, 1.327, 1.249, 1.013, 0.701, 0.308];
  const GAME_POS = GAME_SPEED.reduce((acc, v) => (acc.push(acc[acc.length - 1] + v), acc), [0]).map((x, _, a) => x / a[a.length - 1]);
  const gameEase = t => { const x = Math.max(0, Math.min(1, t)) * 10, i = Math.min(9, Math.floor(x)); return GAME_POS[i] + (GAME_POS[i + 1] - GAME_POS[i]) * (x - i); };
  const smoothstep = t => t * t * (3 - 2 * t);
  // ease: how far along a move is at time t (0-1); over (0.72): the moves (by number) that go past where they stop by
  // a little and come back, as the game's keyed moves do (OVERSHOOT_SHARE of them, by OVERSHOOT, within half a
  // second): the last fifth of the move is the way back
  // span (1.06, plan A trial): the share of the time between two poses that the move takes, the pose held for the rest
  // first, so the move still arrives on its key (a beat, in a dance); 1, the move takes the whole time, as before
  function easeBetween(seq, keys, ease = smoothstep, over = null, span = 1) {
    const out = seq.map(q => q.slice());
    for (let k = 0; k + 1 < keys.length; k++) {
      const a = keys[k], b = keys[k + 1], past = over && over.has(k) ? OVERSHOOT : 0;
      for (let f = a + 1; f < b; f++) {
        const t0 = (f - a) / (b - a), t = span >= 1 ? t0 : Math.max(0, (t0 - (1 - span)) / span), w = past ? (t < 0.8 ? (1 + past) * ease(t / 0.8) : 1 + past - past * ease((t - 0.8) / 0.2)) : ease(t);
        out[f] = qnorm(slerp(seq[a], seq[b], w));
      }
    }
    return out;
  }
  // (1.05, plan A) the research recount (anim_dance_sit_hands.md): the game's timed channels, keys with their own
  // curves as Studio's key poses are, overshoot in 15.7% of moves, by a median 8%; the 25% at 12.5% (0.72's figures)
  // was the frame-by-frame channels', which are captured motion rather than keys
  const OVERSHOOT = 0.08, OVERSHOOT_SHARE = 0.157;
  // the moves of one bone's turns (seq) between keys that the game would carry past (0.72): of the moves of 10 degrees
  // or more, the biggest OVERSHOOT_SHARE
  function overshootMoves(seq, keys) {
    const big = [];
    for (let k = 0; k + 1 < keys.length; k++) {
      const d = angleOfQ(qmul(conj(seq[keys[k]]), seq[keys[k + 1]]));
      if (d >= 10 * deg) big.push([d, k]);
    }
    big.sort((x, y) => y[0] - x[0]);
    return new Set(big.slice(0, Math.round(big.length * OVERSHOOT_SHARE)).map(x => x[1]));
  }
  // a turn made bigger (by k, 1.12 = 12% more) away from where the bone rests
  const exaggerate = (q, rest, k) => qnorm(slerp(rest, q, k));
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
    // (1.04) a pet's back leg, three bones above the paw: the hip swings and the paw still lands, keeping its turn
    const leg = skeleton([["root", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["thigh", 0, 1, 0, 0, 0, 1, 0, 0, 0], ["knee", 1, 2, 0, 0, 0, 1, 0, 0.2, 0],
                          ["calf", 2, 3, 0.2, 0, 0, 0.98, 0, 0.2, 0], ["foot", 3, 4, 0, 0, 0, 1, 0, 0.2, 0]]);
    const pawQ = world(leg)[4].q, thighQ = leg.q[1].slice();
    reach(leg, ["thigh", "knee"], "calf", "foot", [0.25, 0.4, 0.05]);
    t(near(world(leg)[4].t, [0.25, 0.4, 0.05], 1e-4), "a back paw reaches its point");
    t(!near(leg.q[1], thighQ, 1e-3), "the hip swings with the paw");
    t(near(world(leg)[4].q.map(Math.abs), pawQ.map(Math.abs), 1e-6), "the paw keeps its turn");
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
    // (0.21) swing and twist: each slider on its own, and back again
    const st = skeleton([["root", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["l_upperarm", 0, 1, 0, 0, 0, 1, 0, 0, 0], ["l_forearm", 1, 2, 0, 0, 0, 1, 0.05, 0.3, 0]]);
    const fr1 = boneFrame(st, 1);
    t(near(fr1.a, unit([0.05, 0.3, 0]), 1e-12) && Math.abs(dot(fr1.a, fr1.b1)) < 1e-12 && Math.abs(dot(fr1.b1, fr1.b2)) < 1e-12, "a joint's own lines are square to each other");
    for (const v of [[0.4, -0.2, 0.9], [-1.2, 0.3, -2.5], [0, 0, 0], [0, 0.8, 0]]) t(near(swingTwist(fromSwingTwist(v, fr1), fr1), v, 1e-9), "swing and twist and back");
    const twOnly = fromSwingTwist([0, 0, 0.7], fr1);
    t(near(qrot(twOnly, fr1.a), fr1.a, 1e-9), "a twist alone leaves the bone pointing the same way");
    const a1 = qrot(fromSwingTwist([0.5, 0, 0], fr1), fr1.a), a2 = qrot(fromSwingTwist([0.5, 0, 1.1], fr1), fr1.a);
    t(near(a1, a2, 1e-9), "twisting doesn't change where a bent bone points");
    // (0.27) the whole body is raised from root_rot when the spine hangs beside the pelvis, not the legs alone
    const rr = skeleton([["root_trans", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["root_rot", 0, 1, 0, 0, 0, 1, 0, 0, 1], ["pelvis", 1, 2, 0, 0, 0, 1, 0, 0, 0], ["spine0", 1, 3, 0, 0, 0, 1, 0, 0, 0.1]]);
    t(bodyRoot(rr) === 1, "the body's root is root_rot when there is one");
    // (0.27) soft limits: inside the easy part nothing changes; past the limit it lands just inside, never beyond
    t(soften(0.5, 1) === 0.5 && soften(3, 1) < 1 && soften(3, 1) > 0.99 && soften(-3, 1) > -1, "a joint eases into its limit");
    const el = copySk(body); el.q[1] = axisQ([1, 0, 0], 170 * deg);
    t(softClampBone(el, start, 1) && 2 * Math.atan2(el.q[1][0], el.q[1][3]) <= 150 * deg + 1e-9, "a soft elbow still stops by 150 degrees");
    const st0 = copySk(body); st0.q[1] = axisQ([1, 0, 0], 3 * deg); const was0 = st0.q[1].slice();
    t(!softClampBone(st0, start, 1) && near(st0.q[1], was0, 1e-12), "a nearly straight elbow is left exactly as it is");
    // (0.28) a flat hand bends nothing; a fist bends every finger a long way
    const flatH = [[0, 0, 0], [0.02, 0.02, 0], [0.04, 0.035, 0], [0.055, 0.045, 0], [0.07, 0.055, 0]];
    for (const x of [0.01, 0.0, -0.01, -0.02]) for (let k = 1; k <= 4; k++) flatH.push([x, 0.06 + 0.025 * k, 0]);
    const fa = fingerAngles(flatH);
    t(fa.index[0] < 15 && fa.index[1] < 5 && fa.mid[1] < 5 && fa.pinky[1] < 5, "a flat hand bends almost nothing");
    const fist = flatH.map((v, k) => k >= 6 && (k - 5) % 4 !== 1 ? [v[0], 0.085, -0.03 * ((k - 5) % 4 || 4)] : v);
    t(fingerAngles(fist).index[1] > 40, "a curled finger bends a long way");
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
    // (1.04) a fade between two poses: the ends are the poses, and an arm keeps its length half way
    const fArm = skeleton([["root", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["up", 0, 1, 0, 0, 0, 1, 0, 0, 1.4], ["fore", 1, 2, 0, 0, 0, 1, 0.3, 0, 0], ["hand", 2, 3, 0, 0, 0, 1, 0.3, 0, 0]]);
    const fDown = copySk(fArm), fUp = copySk(fArm);
    fDown.q[1] = axisQ([0, 1, 0], 80 * deg); fUp.q[1] = axisQ([0, 1, 0], -80 * deg); fUp.q[2] = axisQ([0, 0, 1], 60 * deg);
    const Bd = bonesOf(fDown, world(fDown)), Bu = bonesOf(fUp, world(fUp)), tr = treeOfSk(fArm);
    t(near(fadePose(Bd, Bu, 0, tr)[3].t, Bd[3].t, 1e-9) && near(fadePose(Bd, Bu, 1, tr)[3].t, Bu[3].t, 1e-9), "a fade starts and ends on its poses");
    const fMid = fadePose(Bd, Bu, 0.5, tr);
    t(Math.abs(len(sub(fMid[2].t, fMid[1].t)) - 0.3) < 1e-9 && Math.abs(len(sub(fMid[3].t, fMid[2].t)) - 0.3) < 1e-9, "half way through a fade the arm keeps its length");
    t(near(fadeMs(5000), FADE_MS) && near(fadeMs(300), 150), "a fade takes 233 ms, or half a short clip");
    const tf = treeOf({bones: [3, 1, 2], parents: [2, -1, 1]});
    t(tf.order.join() === "1,2,3" && tf.parent[3] === 2 && tf.parent[1] === -1, "the frames' parents put each bone after its parent");
    // an elbow sent towards a pole bends that way, and the hand still reaches
    const limb = skeleton([["root", -1, 0, 0, 0, 0, 1, 0, 0, 0], ["up", 0, 1, 0, 0, 0, 1, 0, 0, 0], ["mid", 1, 2, 0, 0, 0, 1, 0, 0.3, 0], ["end", 2, 3, 0, 0, 0, 1, 0, 0.3, 0]]);
    reach(limb, "up", "mid", "end", [0, 0.4, 0], [0, 0.2, 1]);
    const Wa = world(limb);
    t(near(Wa[3].t, [0, 0.4, 0], 1e-4) && Wa[2].t[2] > 0.1, "an elbow bends towards its pole");
    // (step 10) a person standing with arms out to the sides, facing the camera: the Sim's hands go out sideways at
    // shoulder height, the feet stay on the floor; crouching lowers the hips; turning round only changes the heading
    const man = (() => {
      const down = axisQ([1, 0, 0], -90 * deg), r = [];
      const row = (n, p, q, t) => r.push([n, p, r.length, ...q, ...t]);
      row("pelvis", -1, [0, 0, 0, 1], [0, 0, 1]); row("spine0", 0, [0, 0, 0, 1], [0, 0, 0.1]); row("spine1", 1, [0, 0, 0, 1], [0, 0, 0.15]);
      row("spine2", 2, [0, 0, 0, 1], [0, 0, 0.15]); row("neck", 3, [0, 0, 0, 1], [0, 0, 0.15]); row("head", 4, [0, 0, 0, 1], [0, 0, 0.1]);
      for (const [sd, x] of [["l", -1], ["r", 1]]) {
        const u = r.length; row(sd + "_upperarm", 3, down, [x * 0.18, 0, 0.12]); row(sd + "_forearm", u, [0, 0, 0, 1], [0, 0.3, 0]); row(sd + "_hand", u + 1, [0, 0, 0, 1], [0, 0.25, 0]);
        const g = r.length; row(sd + "_thigh", 0, down, [x * 0.1, 0, -0.05]); row(sd + "_calf", g, [0, 0, 0, 1], [0, 0.45, 0]); row(sd + "_foot", g + 1, [0, 0, 0, 1], [0, 0.45, 0]);
      }
      return skeleton(r);
    })();
    const person = (o = {}) => {   // (MediaPipe's layout: x to the picture's right, y down, z away; the person's left is on the right)
      const p = Array.from({length: 33}, () => [0, 0, 0, 1]), put = (i, x, y, z = 0) => { p[i] = [x, y, z, 1]; };
      const ank = o.crouch ? 0.6 : 0.9, kz = o.crouch ? -0.3 : 0;
      put(MPP.lhip, 0.1, 0); put(MPP.rhip, -0.1, 0); put(MPP.lkn, 0.1, ank / 2, kz); put(MPP.rkn, -0.1, ank / 2, kz); put(MPP.lank, 0.1, ank); put(MPP.rank, -0.1, ank);
      put(MPP.lsh, 0.18, -0.5); put(MPP.rsh, -0.18, -0.5); put(MPP.lel, 0.46, -0.5); put(MPP.rel, -0.46, -0.5); put(MPP.lwr, 0.7, -0.5); put(MPP.rwr, -0.7, -0.5);
      put(MPP.lear, 0.07, -0.68); put(MPP.rear, -0.07, -0.68); put(MPP.nose, 0, -0.65, -0.08);
      if (o.turn) for (const v of p) { const [x, z] = [v[0], v[2]]; v[0] = x * Math.cos(o.turn) - z * Math.sin(o.turn); v[2] = x * Math.sin(o.turn) + z * Math.cos(o.turn); }
      return p;
    };
    const fr = bodyFrame(person()), rest = headRest([fr.pts]);
    t(near(fr.heading, -90 * deg, 1e-9), "a person facing the camera faces towards it");
    const got = fromPoints(man, fr.pts, {rest}), Wg = world(got.sk), Wb = world(man), ix = n => man.at[n];
    t(Math.abs(Wg[ix("l_hand")].t[2] - Wg[ix("l_upperarm")].t[2]) < 0.03 && Wg[ix("l_hand")].t[0] < Wg[ix("l_upperarm")].t[0] - 0.45, "arms out: the left hand out to the left at shoulder height");
    t(Wg[ix("r_hand")].t[0] > Wg[ix("r_upperarm")].t[0] + 0.45, "arms out: the right hand out to the right");
    const straight = copySk(man);   // (an arm reaching as far as it goes, straight out along x)
    reach(straight, "l_upperarm", "l_forearm", "l_hand", add(world(straight)[ix("l_upperarm")].t, [-2, 0, 0]));
    t(world(straight).every(b => b.t.every(Number.isFinite) && b.q.every(Number.isFinite)) && world(straight)[ix("l_hand")].t[0] < -0.7, "a limb reaching straight out at full length stays a limb");
    t(Math.abs(Wg[ix("l_foot")].t[2] - Wb[ix("l_foot")].t[2]) < 0.02 && Math.abs(got.lift) < 0.03, "standing: the feet stay where they were");
    t(near(Wg[ix("head")].q.map(Math.abs), Wb[ix("head")].q.map(Math.abs), 1e-6), "a head held as usual isn't turned");
    t(near(man.q[ix("l_upperarm")], axisQ([1, 0, 0], -90 * deg), 1e-12), "the Sim's own skeleton isn't changed");
    const low = fromPoints(man, bodyFrame(person({crouch: true})).pts, {rest}), Wl = world(low.sk);
    t(low.lift < -0.15 && Math.abs(Math.min(Wl[ix("l_foot")].t[2], Wl[ix("r_foot")].t[2]) - Wb[ix("l_foot")].t[2]) < 0.04, "crouching: the hips drop and the feet stay on the floor");
    t(Wl[ix("l_calf")].t[1] > 0.1, "crouching: the knees go forward");
    // (8.47) hips swayed with the feet planted: a nearly straight leg keeps facing the front, however far its joint is off the line
    const angle = (u, v) => Math.acos(Math.max(-1, Math.min(1, dot(unit(u), unit(v))))) / deg, soft = copySk(man);
    for (const sd of ["l_", "r_"]) reach(soft, sd + "thigh", sd + "calf", sd + "foot", add(world(soft)[ix(sd + "foot")].t, [0, 0, 0.004]), [0, 1, 0.5]);
    for (const by of [-0.12, -0.05, 0.05, 0.12]) {
      const sway = copySk(soft), spots = world(soft);
      sway.t[ix("pelvis")] = add(sway.t[ix("pelvis")], [by, 0, -0.02]);
      for (const sd of ["l_", "r_"]) {
        reach(sway, sd + "thigh", sd + "calf", sd + "foot", spots[ix(sd + "foot")].t);
        t(angle(kneeWay(sway, sd).way, kneeWay(soft, sd).way) < 15, "hips swayed: the knee still faces the front");
      }
    }
    const out = person({crouch: true}), turnedOut = 0.24;   // (a copied knee turned out: the foot goes with it)
    out[MPP.lkn][0] = 0.1 + turnedOut; out[MPP.lkn][2] = -0.18;
    const kn = fromPoints(soft, bodyFrame(out).pts, {rest}).sk, heading = q => { const v = qrot(qmul(q, conj(world(soft)[ix("l_foot")].q)), [0, 1, 0]); return Math.atan2(v[0], v[1]) / deg; };
    t(heading(world(kn)[ix("l_foot")].q) < -20 && Math.abs(heading(world(kn)[ix("r_foot")].q)) < 15, "a knee turned out takes its foot with it, and only its own");
    {   // (8.58, item 136) arms held straight up, the video's points a centimetre out from frame to frame: the arm keeps its roll
      const up = (dx, dz, lean = 0) => { const p = person(); for (const [s, e, w, sg] of [[MPP.lsh, MPP.lel, MPP.lwr, 1], [MPP.rsh, MPP.rel, MPP.rwr, -1]]) {
        const L = Math.hypot(...sub(p[e], p[s]).slice(0, 3)), F = Math.hypot(...sub(p[w], p[e]).slice(0, 3));
        p[e] = [p[s][0] + dx + sg * lean * L, p[s][1] - L, p[s][2] + dz, 1]; p[w] = [p[e][0] - dx + sg * lean * F, p[e][1] - F, p[e][2] - dz, 1]; } return p; };
      const rolls = (lean, sd) => [[0.01, 0], [-0.01, 0.004], [0, -0.01], [0.004, 0.01], [-0.008, -0.008]].map(([x, z]) => { const s = fromPoints(man, bodyFrame(up(x, z, lean)).pts, {}).sk; return world(s)[ix(sd + "upperarm")].q; });
      for (const lean of [0, 0.15, -0.1]) for (const sd of ["l_", "r_"]) {
        const q = rolls(lean, sd), most = Math.max(...q.flatMap(a => q.map(b => angleOfQ(qmul(conj(a), b))))) / deg;
        t(most < 20, `arms held up (leaning ${lean}) keep their roll: ${sd} turned ${most.toFixed(0)} degrees`);
      }
      // (520) a cartwheel: the same pose tipped over sideways, the shoulder line passing upright. The arm turns with the body and no more
      const tipped = a => { const c = Math.cos(a), s = Math.sin(a); return up(0.01, 0.004).map(([x, y, z, v]) => [c * x - s * y, s * x + c * y, z, v]); };
      const against = a => { const w = world(fromPoints(man, bodyFrame(tipped(a), 0).pts, {feet: false}).sk), f = w[ix("spine2")].q;
        return ["l_", "r_"].map(sd => qmul(conj(f), w[ix(sd + "upperarm")].q)); };
      const level = against(0);
      for (const a of [60, 80, 88, 92, 100, 130]) against(a * deg).forEach((x, k) => { const d = angleOfQ(qmul(conj(level[k]), x)) / deg;
        t(d < 15, `a cartwheel at ${a} degrees: the ${k ? "right" : "left"} arm turned ${d.toFixed(0)} degrees against the chest`); });
    }
    const turned = bodyFrame(person({turn: 60 * deg}));
    t(near(wrap(turned.heading - fr.heading), 60 * deg, 1e-9), "turning round changes the heading");
    const side = person(); side[MPP.rhip] = [0.1, -0.2, 0, 1];   // (hips one above the other: the heading of the frame before)
    t(near(bodyFrame(side, 0.5).heading, 0.5, 1e-9), "lying on one side keeps the heading");
    t(turned.pts.every((v, i) => near(v, fr.pts[i], 1e-9)), "turning round doesn't change the pose");
    // (0.26) the accuracy score: a Sim's own pose scores nothing against its own joints, and a moved wrist shows
    const sk2 = copySk(man), Wm2 = world(sk2), pts2 = Array.from({length: 33}, () => null);
    for (const [b, m] of SCORE_JOINTS) pts2[MPP[m]] = scale(Wm2[man.at[b]].t, 1.7).map((v, k) => v + [0.3, -0.2, 1][k]);   // (bigger and moved: the fit takes that out)
    const sc0 = poseScore(sk2, pts2);
    t(sc0 && sc0.err3 < 1e-6 && sc0.err2 < 1e-6, "a pose scores nothing against its own joints, whatever the size and place");
    const turnQ = qmul(axisQ([0, 0, 1], 40 * deg), axisQ([1, 0, 0], 20 * deg)), pts3 = pts2.map(v => v && qrot(turnQ, v));
    const sc2 = poseScore(sk2, pts3);
    t(sc2 && sc2.err3 < 1e-6, "turned round as well: still nothing (" + (sc2 && sc2.err3.toExponential(1)) + ")");
    pts2[MPP.lwr] = add(pts2[MPP.lwr], [0, 0, 0.3]);
    const sc1 = poseScore(sk2, pts2);
    t(sc1.err3 > 0.01 && sc1.err3 < 0.05, "a wrist 30 cm away shows as about 2.5 cm on average over 12 joints (" + (sc1 && sc1.err3.toFixed(3)) + ")");
    // (0.28) depth from bone length: an arm held out at the camera, shrunk by the model, comes back at its length
    {
      const stand = () => { const f = Array.from({length: 33}, () => [0, 0, 0, 1]);
        f[MPP.lsh] = [0.2, -0.5, 0, 1]; f[MPP.rsh] = [-0.2, -0.5, 0, 1]; f[MPP.lhip] = [0.1, 0, 0, 1]; f[MPP.rhip] = [-0.1, 0, 0, 1];
        f[MPP.lel] = [0.2, -0.2, 0, 1]; f[MPP.lwr] = [0.2, 0.06, 0, 1]; f[MPP.rel] = [-0.2, -0.2, 0, 1]; f[MPP.rwr] = [-0.2, 0.06, 0, 1];
        for (const [a, b] of [[MPP.lkn, MPP.lhip], [MPP.rkn, MPP.rhip]]) f[a] = [f[b][0], 0.42, 0, 1];
        for (const [a, b] of [[MPP.lank, MPP.lkn], [MPP.rank, MPP.rkn]]) f[a] = [f[b][0], 0.82, 0, 1];
        return f; };
      const out = stand(); out[MPP.lel] = [0.2, -0.45, -0.12, 1]; out[MPP.lwr] = [0.2, -0.42, -0.2, 1];   // (arm out at the camera, too short)
      const clip = [...Array.from({length: 6}, stand), ...Array.from({length: 12}, () => out.map(v => v.slice()))], fixed = fixDepth(clip);
      const up = Math.hypot(...sub(fixed[12][MPP.lel], fixed[12][MPP.lsh]).slice(0, 3));
      t(Math.abs(up - 0.3) < 0.01 && fixed[12][MPP.lwr][2] < -0.45, "an arm out at the camera comes back at its length (" + up.toFixed(3) + ")");
      t(near(fixed[12][MPP.lwr].slice(0, 2), out[MPP.lwr].slice(0, 2), 1e-12), "and nothing moves across the picture");
      const moved = n => fixed[n][MPP.lwr][2] - clip[n][MPP.lwr][2];
      t(fixed.every((f, n) => n === 0 || Math.abs(moved(n) - moved(n - 1)) < 0.12), "the change is eased in, not jumped to");
      t(fixed[0].every((v, i) => near(v, stand()[i], 1e-12)), "a limb seen at full length isn't touched");
    }
    // (0.30) pose to pose: the stops in a movement are kept as poses, and the bone eases between them
    {
      const sp = [5, 4, 1, 3, 6, 6, 2, 0.5, 4, 5, 5, 1, 3];
      const keys = keyPoses(sp);
      t(keys[0] === 0 && keys[keys.length - 1] === sp.length - 1 && keys.includes(7) && keys.every((k, i) => !i || k - keys[i - 1] >= 3), "the stops are kept as poses, three frames apart at least (" + keys + ")");
      const qa = axisQ([0, 0, 1], 0), qb = axisQ([0, 0, 1], 90 * deg), seq = Array.from({length: 5}, (_, f) => axisQ([0, 0, 1], (f % 2 ? 60 : 20) * deg));
      seq[0] = qa; seq[4] = qb;
      const e = easeBetween(seq, [0, 4]);
      t(near(e[0], qa, 1e-9) && near(e[4], qb, 1e-9) && near(e[2], qnorm(slerp(qa, qb, 0.5)), 1e-9), "eased between the poses, the shakes between them gone");
      const half = easeBetween(seq, [0, 4], smoothstep, null, 0.5);   // (1.06: a move in half the time, held first, still arriving on its key)
      t(near(half[1], qa, 1e-9) && near(half[2], qa, 1e-9) && near(half[3], qnorm(slerp(qa, qb, 0.5)), 1e-9) && near(half[4], qb, 1e-9), "a quicker move held first, arriving on its key");
      t(Math.abs(angleOfQ(exaggerate(axisQ([1, 0, 0], 50 * deg), [0, 0, 0, 1], 1.2)) - 60 * deg) < 1e-6, "a turn made a fifth bigger");
      // (0.72) the game's ease: a move's speed in ten parts is the game's measured one, and a carried-past move goes 12.5% beyond and back
      const sp10 = Array.from({length: 10}, (_, i) => (gameEase((i + 1) / 10) - gameEase(i / 10)) * 10);
      t(sp10.every((v, i) => Math.abs(v - GAME_SPEED[i] * 10 / GAME_SPEED.reduce((s, x) => s + x, 0)) < 1e-9) && gameEase(0) === 0 && Math.abs(gameEase(1) - 1) < 1e-12, "the game's own ease");
      const long = Array.from({length: 21}, (_, f) => axisQ([0, 0, 1], (f < 11 ? 0 : 80) * deg));
      const over = easeBetween(long, [0, 20], gameEase, new Set([0])), peak = Math.max(...over.map(q => angleOfQ(q)));
      t(Math.abs(peak - 80 * (1 + OVERSHOOT) * deg) < 1e-6 && near(over[20], long[20], 1e-9), "a move carried OVERSHOOT past and back");
      t(overshootMoves([axisQ([0, 0, 1], 0), axisQ([0, 0, 1], 50 * deg), axisQ([0, 0, 1], 45 * deg), axisQ([0, 0, 1], 5 * deg), axisQ([0, 0, 1], 25 * deg), axisQ([0, 0, 1], 60 * deg)], [0, 1, 2, 3, 4, 5]).has(0), "the biggest moves are carried past");
    }
    // (0.31) a twitch in a turn series is put back; a steady fast turn isn't
    {
      const tw = [0, 10, 20, 55, 40, 50].map(a => axisQ([0, 0, 1], a * deg)), st = steadyTurns(tw);
      t(Math.abs(angleOfQ(qmul(st[3], conj(axisQ([0, 0, 1], 30 * deg))))) < 1e-6 && near(st[2], tw[2], 1e-9), "a one-frame twitch is put back, the frames round it kept");
      const fast = [0, 30, 60, 90, 120].map(a => axisQ([0, 0, 1], a * deg)), sf = steadyTurns(fast);
      t(sf.every((q, i) => near(q, fast[i], 1e-9)), "a steady fast turn is left alone");
      t(near(steadyNumbers([0, 0, 50, 0, 0], 10)[2], 0), "a jump in a number for a frame is put back");
    }
    t(bodyHits(man) === 0, "arms by the sides pass through nothing");
    // the best fit never mirrors, and stays exact for flat points; points in a line give no fit
    const flat = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0], [0.5, 2, 0]], tq = axisQ(unit([1, 2, 3]), 0.7);
    const fitF = bestFit(flat, flat.map(v => qrot(tq, v)));
    t(fitF && flat.every(v => near(fitF.apply(v), qrot(tq, v), 1e-9)), "a flat set of points is fitted exactly");
    const mir = flat.map(v => [-v[0], v[1], v[2] + 0.1 * v[0] * v[1]]), fitM = bestFit(flat.map(v => [v[0], v[1], 0.1 * v[0] * v[1]]), mir);
    const Rx = fitM && fitM.rot([1, 0, 0]), Ry = fitM && fitM.rot([0, 1, 0]), Rz = fitM && fitM.rot([0, 0, 1]);
    t(fitM && dot(cross(Rx, Ry), Rz) > 0.999, "a mirror image is fitted with a proper turn, never a mirror");
    t(bestFit([[0, 0, 0], [1, 0, 0], [2, 0, 0]], [[0, 0, 0], [0, 1, 0], [0, 2, 0]]) === null, "points in a line give no fit");
    return bad;
  }
  window.S3 = {SIT_RUN, dot4, qmul, conj, qrot, add, sub, scale, dot, len, unit, cross, axisQ, deg, fromAxes, skeleton, copySk, world, bonesOf,
               FADE_MS, fadeMs, treeOf, treeOfSk, fadePose,
               turnWorld, keepTurn, reach, kneeWay, wrap, slerp, LIMITS, limitOf, clampBone, clampPose, toAngles, fromAngles, boneFrame, swingTwist, fromSwingTwist, poseScore, bodyHits, bestFit, SCORE_JOINTS, softClampPose, pushOut, bodyRoot, fixDepth, leanFix, steadyBack, steadyTurns, steadyNumbers, keyPoses, easeBetween, gameEase, overshootMoves, exaggerate, fingerAngles, fingerPose, palmTurn, easeWrist, seatFix, seatedFrames, FINGER_BONES, mirror, MIRRORED, MPP, bodyFrame, headRest, fromPoints, check};
})();
