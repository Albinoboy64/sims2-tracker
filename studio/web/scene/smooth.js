  // ---- (0.54) Smooth and fix: a pass over a finished copied movement, run by hand, without tracking it again.
  // Each step can be left out: turns-around undone (a jump of more than 2 rad in a frame, where the hips' left and
  // right swapped, is taken off), spikes removed and the movement smoothed (Hampel, then Savitzky-Golay, order 2),
  // stillness held (where everything barely moves for 0.4 s or more, held at its average, eased in and out), the floor
  // (the lowest part of the body, feet, knees, hips, hands, back or head, never under it, and put on it when they're
  // low: sitting, kneeling, lying), planted feet locked (a foot on the floor that barely moves stays where it was put
  // down, the body carried instead, with no creeping), and joints kept within a body's range. "Stay on the spot" takes
  // the travel out. Measured before and after: jitter, feet sliding, frames under the floor, turns-around.
  // (bone, how far its joint sits above whatever it rests on, for an adult: toes and feet are measured from the Sim's
  // own standing pose instead, and the rest scaled by their hip height, so a child's or a toddler's feet are on the floor too)
  const FIX_PARTS = [["l_toe", 0], ["r_toe", 0], ["l_foot", 0.07], ["r_foot", 0.07], ["l_calf", 0.06], ["r_calf", 0.06], ["pelvis", 0.1],
                     ["l_hand", 0.03], ["r_hand", 0.03], ["spine1", 0.12], ["spine2", 0.12], ["head", 0.1]];
  const fixParts = base => {
    const W = M.world(base), z = b => W[base.at[b]].t[2], feet = ["l_toe", "r_toe"].filter(b => base.at[b] !== undefined);
    const floor = feet.length ? Math.min(...feet.map(z)) : 0, k = base.at.pelvis !== undefined ? Math.max(0.3, Math.min(1.5, (z("pelvis") - floor) / 1.11)) : 1;
    return {floor, parts: FIX_PARTS.filter(([b]) => base.at[b] !== undefined).map(([b, r]) => [b, /_(toe|foot)$/.test(b) ? Math.max(0, z(b) - floor) : r * k])};
  };
  const sgWeights = (half, order = 2) => {   // (Savitzky-Golay smoothing weights for the middle of a window, by least squares)
    const n = 2 * half + 1, A = [];
    for (let i = -half; i <= half; i++) A.push(Array.from({length: order + 1}, (_, p) => i ** p));
    const AtA = Array.from({length: order + 1}, (_, r) => Array.from({length: order + 1}, (_, c) => A.reduce((t, row) => t + row[r] * row[c], 0)));
    const inv = (m => {   // (small matrix inverse, Gauss-Jordan)
      const k = m.length, a = m.map((row, r) => [...row, ...Array.from({length: k}, (_, c) => +(r === c))]);
      for (let c = 0; c < k; c++) { let p = c; for (let r = c + 1; r < k; r++) if (Math.abs(a[r][c]) > Math.abs(a[p][c])) p = r; [a[c], a[p]] = [a[p], a[c]]; const d = a[c][c]; for (let j = 0; j < 2 * k; j++) a[c][j] /= d; for (let r = 0; r < k; r++) if (r !== c) { const f = a[r][c]; for (let j = 0; j < 2 * k; j++) a[r][j] -= f * a[c][j]; } }
      return a.map(row => row.slice(k));
    })(AtA);
    return Array.from({length: n}, (_, i) => inv[0].reduce((t, v, p) => t + v * A[i][p], 0));
  };
  const smoothSeries = (xs, half, spikes = true) => {   // (spikes taken out, then smoothed; the ends kept by mirroring)
    const n = xs.length, h = Math.max(1, half);
    if (n < 5) return xs.slice();
    const y = xs.slice();
    if (spikes) for (let f = 0; f < n; f++) {   // (Hampel: a value far from the median round it, by three times their spread, is the median)
      const win = xs.slice(Math.max(0, f - 3), f + 4).sort((a, b) => a - b), med = win[win.length >> 1];
      const mad = win.map(v => Math.abs(v - med)).sort((a, b) => a - b)[win.length >> 1] * 1.4826;
      if (Math.abs(xs[f] - med) > 3 * Math.max(mad, 1e-9) && Math.abs(xs[f] - med) > 1e-6) y[f] = med;
    }
    const w = sgWeights(Math.min(h, (n - 1) >> 1)), H = (w.length - 1) / 2, at = f => y[f < 0 ? -f : f >= n ? 2 * (n - 1) - f : f];
    return y.map((_, f) => w.reduce((t, c, j) => t + c * at(f + j - H), 0));
  };
  // (1080) of a foot's speeds while it's near the floor, those it's really down for: a quick step of two or three frames goes by its stillest moment
  const whileDown = run => run.length > 2 ? run.slice(1, -1) : run.length ? [Math.min(...run)] : [];
  function fixMetrics(a, m) {   // ({jitter mm, slide cm/s of planted feet, planted: how many times one was, under frames, over: the share of frames clear of the floor, flips})
    const n = m.lift.length, P = [], base = a.start0 || a.sk, {floor: floorRest, parts} = fixParts(base);
    for (let f = 0; f < n; f++) { const sk = movedOne({...m, at: 0}, M.copySk(base), f / m.fps), W = M.world(sk); P.push(Object.fromEntries(parts.map(([b, r]) => [b, [W[sk.at[b]].t, r]]))); }
    let jit = 0, jn = 0, slide = 0, sn = 0, under = 0, flips = 0, over = 0;
    for (let f = 1; f + 1 < n; f++) if (!m.cuts?.includes(f) && !m.cuts?.includes(f + 1)) for (const b of ["l_hand", "r_hand", "l_foot", "r_foot", "head"]) {
      const p0 = P[f - 1][b]?.[0], p1 = P[f][b]?.[0], p2 = P[f + 1][b]?.[0];
      if (p0 && p1 && p2) { jit += Math.hypot(p2[0] - 2 * p1[0] + p0[0], p2[1] - 2 * p1[1] + p0[1], p2[2] - 2 * p1[2] + p0[2]); jn++; }
    }
    // (a planted foot: on the floor and still against the body, its turn taken off, so a step that brushes the floor
    // isn't counted, and a foot a spin turns on is)
    const onBody = (f, p) => { const h = -m.turn[f] / 1000, c = Math.cos(h), sn2 = Math.sin(h), d = M.sub(p, P[f].pelvis?.[0] || [0, 0, 0]); return [c * d[0] - sn2 * d[1], sn2 * d[0] + c * d[1]]; };
    // (632: the frames a foot lands and lifts off in left out. They were most of the figure, and there are more of them after smoothing,
    // which read as smoothing making planted feet slide)
    for (const b of ["l_toe", "r_toe"]) {
      let run = [];
      for (let f = 1; f <= n; f++) {
        const p0 = P[f - 1][b]?.[0], p1 = P[f]?.[b]?.[0];
        if (p0 && p1 && p1[2] - floorRest < 0.03 && p0[2] - floorRest < 0.03 && !m.cuts?.includes(f)) {
          const r0 = onBody(f - 1, p0), r1 = onBody(f, p1);
          if (Math.hypot(r1[0] - r0[0], r1[1] - r0[1]) * m.fps < 0.35) { run.push(Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * m.fps); continue; }
        }
        for (const v of whileDown(run)) { slide += v; sn++; }
        run = [];
      }
    }
    for (let f = 0; f < n; f++) { const low = Math.min(...Object.values(P[f]).map(([p, r]) => p[2] - r)) - floorRest; if (low < -0.02) under++; else if (low > 0.04) over++; }
    for (let f = 1; f < n; f++) if (Math.abs(m.turn[f] - m.turn[f - 1]) > 2000 && !m.cuts?.includes(f)) flips++;   // (0.55: a cut to a new angle may turn them)
    return {jitter: jn ? 1000 * jit / jn : 0, slide: sn ? 100 * slide / sn : 0, planted: sn, under, over: over / Math.max(1, n), flips};
  }
  // (671) how far each planted foot is moved onto its spot ([x, y, z] a frame, null when it isn't planted), eased: `spot`
  // says which spot it's on. In the air it comes to the next spot, and leaves the last, over about a quarter of a second;
  // from one spot straight to another, half the way before and half after. A foot on its spot otherwise stays exactly there.
  const PIN_EASE = 4;
  function easePins(off, spot, cuts = null) {
    const n = off.length, out = off.map(d => d && d.slice()), w = k => { const x = 1 - k / (PIN_EASE + 1); return x * x * (3 - 2 * x); }, air = {};
    if (!CAPTURE.easePins) return out;
    const cut = f => cuts && (cuts.has ? cuts.has(f) : cuts.includes(f));
    for (let f = 1; f < n; f++) {
      const a = off[f - 1], b = off[f];
      if (spot[f - 1] === spot[f] || !a && !b || cut(f)) continue;
      if (a && b) {
        for (let k = 0; k < PIN_EASE; k++) {
          const t = (PIN_EASE - k - 0.5) / (2 * PIN_EASE), h = t * t * (3 - 2 * t), l = f - 1 - k, r = f + k;
          if (l >= 0 && spot[l] === spot[f - 1] && off[l]) out[l] = out[l].map((v, c) => v + h * (b[c] - a[c])); else break;
          if (r < n && spot[r] === spot[f] && off[r]) out[r] = out[r].map((v, c) => v - h * (b[c] - a[c]));
        }
      } else for (let k = 1; k <= PIN_EASE; k++) {
        const g = a ? f - 1 + k : f - k;
        if (g < 0 || g >= n || off[g] || cut(a ? g : g + 1)) break;
        (air[g] ||= []).push([w(k), a || b]);
      }
    }
    for (const [g, xs] of Object.entries(air)) { const t = Math.max(1, xs.reduce((s, x) => s + x[0], 0)); out[g] = xs[0][1].map((_, c) => xs.reduce((s, x) => s + x[0] * x[1][c], 0) / t); }
    return out;
  }
  // (987) where an eased foot goes: moved by `d`, but never lower than a planted one stands because of it (it dipped about 3 cm under)
  const onFloor = (at, d, floor) => { const t = at.map((v, c) => v + d[c]); t[2] = Math.max(t[2], Math.min(at[2], floor)); return t; };
  // (633) a head turned fast kept nearly as fast: smoothing took about a third off its speed. soft: the smoothed turns, a list of n
  // for each of x, y, z, w; firm: the same with only the spikes out. Where the smoothed head is turning, the frames come from firm.
  // (1080: only a real turn, though. A head that wobbles 10 degrees goes as fast, and keeping that kept the shaking)
  const HEAD_FAST = [30, 90], HEAD_FAR = [15, 30];   // (degrees a second, and degrees within half a second: up to the first all smoothed, from the second none)
  function headTurns(soft, firm, fps, cuts = null) {
    const n = soft[0].length, at = f => { const q = soft.map(s => s[f]), l = Math.hypot(...q) || 1; return q.map(c => c / l); };
    const fast = soft[0].map((_, f) => {
      const a = Math.max(0, f - 1), b = Math.min(n - 1, f + 1);
      if (cuts?.includes(f) || cuts?.includes(b)) return 0;
      const p = at(a), q = at(b);
      return 2 * Math.acos(Math.min(1, Math.abs(p.reduce((t, c, j) => t + c * q[j], 0)))) / deg * fps / Math.max(1, b - a);
    });
    const apart = (f, g) => 2 * Math.acos(Math.min(1, Math.abs(at(f).reduce((t, c, j) => t + c * at(g)[j], 0)))) / deg, R = Math.max(2, Math.round(fps / 4));
    const far = f => { let a = f, b = f, most = 0; while (a > 0 && f - a < R && !cuts?.includes(a)) a--; while (b < n - 1 && b - f < R && !cuts?.includes(b + 1)) b++; for (let i = a; i <= b; i++) for (let j = i + 1; j <= b; j++) most = Math.max(most, apart(i, j)); return most; };
    const ramp = (v, [lo, hi]) => { const x = Math.max(0, Math.min(1, (v - lo) / (hi - lo))); return x * x * (3 - 2 * x); };
    const w = fast.map((_, f) => { const x = ramp(Math.max(...fast.slice(Math.max(0, f - 2), f + 3)), HEAD_FAST); return x ? x * ramp(far(f), HEAD_FAR) : 0; });
    return soft.map((s, c) => s.map((v, f) => v + ((w[f - 1] ?? w[f]) + 2 * w[f] + (w[f + 1] ?? w[f])) / 4 * (firm[c][f] - v)));
  }
  // Turns-around (mrad): more than 2 rad in one frame is no person's turn. One that jumps back within a second, in the same shot, was
  // misread, so the frames between are turned the right way. (1588) One that doesn't is a real turn, made while they were out of
  // sight or put right by the facing check: it was taken off everyone after it, so they danced the rest the wrong way round. It's
  // eased over 6 frames. (Longer misreads are the facing check's: two jumps 3 s apart were two real turns, on a lindy hop)
  function undoFlips(turn, cuts = null, fps = MOTION_FPS) {
    const n = turn.length, out = turn.slice(), HALF = 3141.59, cut = f => !!cuts?.includes(f);
    let js = [], shot = 0;
    for (let f = 1; f < n; f++) { if (cut(f)) shot++; else if (Math.abs(turn[f] - turn[f - 1]) > 2000) js.push({f, d: turn[f] - turn[f - 1], shot}); }
    for (;;) {   // (the two nearest first: the shortest stretch is the likeliest misread)
      let k = -1;
      for (let i = 1; i < js.length; i++) if (js[i].shot === js[i - 1].shot && js[i].f - js[i - 1].f <= fps && (k < 0 || js[i].f - js[i - 1].f < js[k].f - js[k - 1].f)) k = i;
      if (k < 0) break;
      const [a, b] = js.splice(k - 1, 2), ka = Math.sign(a.d) * HALF, kb = Math.sign(b.d) * HALF;
      for (let f = a.f; f < n; f++) out[f] -= f < b.f ? ka : ka + kb;
    }
    // (1814: fewer where the shot starts or ends sooner, so its first and last frames stay as they were)
    for (const {f, d} of js) {
      const h = Math.min(3, f - Math.max(0, ...(cuts || []).filter(c => c <= f)) - 1, Math.min(n, ...(cuts || []).filter(c => c > f)) - f - 1);
      for (let k = -h; k < h; k++) out[f + k] += d * ((k + h + 0.5) / (2 * h) - (k < 0 ? 0 : 1));
    }
    return out;
  }
  function smoothFix(a, m0, o) {
    const n = m0.lift.length, B = m0.bones.length, fps = m0.fps, base = a.start0 || a.sk;
    const m = {...m0, q: m0.q.slice(), lift: m0.lift.slice(), turn: m0.turn.slice(), ...(m0.x ? {x: m0.x.slice(), y: m0.y.slice()} : {})};
    const half = {light: 2, normal: 3, strong: 5}[o.smooth] || 0;
    if (o.flips) m.turn = undoFlips(m.turn, m.cuts, fps);
    if (o.stay) { delete m.x; delete m.y; }
    if (half) {
      const edges = [0, ...(m.cuts || []), n], byShot = (xs, h = half) => edges.slice(1).flatMap((e, k) => smoothSeries(xs.slice(edges[k], e), h));   // (0.55, 8.64: shot by shot, so a cut's change stays at the cut)
      for (const k of ["lift", "x", "y", "turn"]) if (m[k]) m[k] = byShot(m[k]);
      for (let b = 0; b < B; b++) {   // (each bone's turn: the same way round frame to frame, smoothed, made whole again)
        const Q = Array.from({length: n}, (_, f) => [0, 1, 2, 3].map(c => m.q[(f * B + b) * 4 + c]));
        for (let f = 1; f < n; f++) if (Q[f].reduce((t, c, j) => t + c * Q[f - 1][j], 0) < 0) Q[f] = Q[f].map(c => -c);
        let S2 = [0, 1, 2, 3].map(c => byShot(Q.map(q => q[c])));
        if (/^(head|neck)$/.test(m.bones[b])) S2 = headTurns(S2, [0, 1, 2, 3].map(c => byShot(Q.map(q => q[c]), 1)), fps, m.cuts);
        for (let f = 0; f < n; f++) { const q = S2.map(s => s[f]), l = Math.hypot(...q) || 1; for (let c = 0; c < 4; c++) m.q[(f * B + b) * 4 + c] = q[c] / l * 1e4; }
      }
    }
    if (o.still) {   // (where everything barely moves for 0.4 s or more: held at its average, eased in and out)
      const move = new Array(n).fill(0);
      for (let f = 1; f < n; f++) {
        let ang = 0;
        for (let b = 0; b < B; b++) { const o4 = b * 4, A = (f - 1) * B * 4 + o4, C = f * B * 4 + o4; ang += 2 * Math.acos(Math.min(1, Math.abs((m.q[A] * m.q[C] + m.q[A + 1] * m.q[C + 1] + m.q[A + 2] * m.q[C + 2] + m.q[A + 3] * m.q[C + 3]) / 1e8))); }
        const tr = Math.hypot((m.x?.[f] ?? 0) - (m.x?.[f - 1] ?? 0), (m.y?.[f] ?? 0) - (m.y?.[f - 1] ?? 0), m.lift[f] - m.lift[f - 1]) / 1000;
        move[f] = (ang / B) * fps * 0.3 + tr * fps + Math.abs(m.turn[f] - m.turn[f - 1]) / 1000 * fps * 0.3;   // (a mix of the joints' and the body's speed)
      }
      const quiet = move.map(v => v < 0.06), runs = [];
      for (let f = 0; f < n;) { if (!quiet[f]) { f++; continue; } let e = f; while (e < n && quiet[e]) e++; if (e - f >= Math.round(0.4 * fps)) runs.push([f, e]); f = e; }
      for (const [s, e] of runs) {
        const ease = f => Math.min(1, (f - s + 1) / 3, (e - f) / 3), avg = arr => arr.slice(s, e).reduce((t, v) => t + v, 0) / (e - s);
        for (const k of ["lift", "turn", "x", "y"]) if (m[k]) { const v = avg(m[k]); for (let f = s; f < e; f++) m[k][f] += (v - m[k][f]) * ease(f); }
        for (let b = 0; b < B; b++) {
          const mean = [0, 0, 0, 0], ref = [0, 1, 2, 3].map(c => m.q[(s * B + b) * 4 + c]);
          for (let f = s; f < e; f++) { const q = [0, 1, 2, 3].map(c => m.q[(f * B + b) * 4 + c]), sg = q.reduce((t, c, j) => t + c * ref[j], 0) < 0 ? -1 : 1; q.forEach((c, j) => { mean[j] += sg * c; }); }
          const l = Math.hypot(...mean) || 1;
          for (let f = s; f < e; f++) { const q = [0, 1, 2, 3].map(c => m.q[(f * B + b) * 4 + c] / 1e4), w = ease(f), out = M.slerp(q, mean.map(c => c / l), w), l2 = Math.hypot(...out) || 1; for (let c = 0; c < 4; c++) m.q[(f * B + b) * 4 + c] = out[c] / l2 * 1e4; }
        }
      }
    }
    if (o.limits && !S.scene.free && a.start0) {   // (joints within a body's range)
      for (let f = 0; f < n; f++) {
        const sk = movedOne({...m, at: 0}, M.copySk(base), f / fps);
        if (!M.clampPose(sk, a.start0)) continue;
        const root = M.bodyRoot(sk);   // (left alone: movedOne has already turned it by the movement's own turn)
        m.bones.forEach((nm, b) => { const i = sk.at[nm]; if (i !== undefined && i !== root) for (let c = 0; c < 4; c++) m.q[(f * B + b) * 4 + c] = sk.q[i][c] * 1e4; });
      }
    }
    const rest = M.world(base), {floor: floorRest, parts} = fixParts(base);
    const hip0 = base.at.pelvis !== undefined ? rest[base.at.pelvis].t[2] - floorRest : 1;
    const posAt = f => { const sk = movedOne({...m, at: 0}, M.copySk(base), f / fps), W = M.world(sk); return Object.fromEntries(parts.map(([b, r]) => [b, [W[sk.at[b]].t, r]])); };
    if (o.floor) {   // (never under the floor; on it when low)
      const lift = new Array(n).fill(0);
      for (let f = 0; f < n; f++) {
        const P = posAt(f), low = Math.min(...Object.values(P).map(([p, r]) => p[2] - r)) - floorRest, hipH = (P.pelvis?.[0][2] ?? hip0) - floorRest;
        if (low < -0.01) lift[f] = -low;
        else if (low > 0.01 && (hipH < 0.7 * hip0 || low < 0.06)) lift[f] = -low;   // (low down, or only just off the floor: on it; higher up, a jump is left alone)
      }
      // (smoothed so it eases in and out, but never less than each frame needs: a short dip is still lifted out, and
      // the first frame of a sit gets all of its lift)
      const sm = smoothSeries(lift, 2, false);
      for (let f = 0; f < n; f++) m.lift[f] = Math.max(-3000, Math.min(3000, m.lift[f] + Math.max(lift[f], sm[f]) * 1000));
    }
    const FEET = ["l_foot", "r_foot"].filter(b => base.at[b] !== undefined && LIMBS[b]?.every(n => base.at[n] !== undefined));
    if (o.feet && FEET.length) {   // (a planted foot stays where it was put down: the body carried, then the leg bent onto its spot)
      if (!o.stay && !m.x) { m.x = new Array(n).fill(0); m.y = new Array(n).fill(0); }
      const toeOf = b => b[0] + "_toe", ankle0 = Math.min(...FEET.map(b => rest[base.at[b]].t[2])) - floorRest;
      const down = (P, b) => Math.min(P[b][0][2] - floorRest - ankle0, P[toeOf(b)] ? P[toeOf(b)][0][2] - floorRest : 9) < 0.035;   // (heel or toe on the floor)
      // (whether a foot is still is judged against the body, its turn taken off: in a spin the whole body turns and
      // the foot it turns on sweeps round the hips, but it hasn't moved against them, so it stays planted and the body
      // is carried round it)
      const onBody = (P, f, p) => { const h = -m.turn[f] / 1000, c = Math.cos(h), sn = Math.sin(h), d = M.sub(p, P.pelvis?.[0] || [0, 0, 0]); return [c * d[0] - sn * d[1], sn * d[0] + c * d[1]]; };
      let ox = 0, oy = 0;
      const anchor = {}, pins = [], prev = {}, x0 = o.stay ? null : [m.x.slice(), m.y.slice()];
      for (let f = 0; f < n; f++) {
        if (!o.stay) { m.x[f] += ox * 1000; m.y[f] += oy * 1000; }
        const P = posAt(f), planted = [];
        pins.push({});
        for (const b of FEET) {
          const p = (P[toeOf(b)] || P[b])?.[0];   // (held at the ball of the foot, which a spin turns on)
          if (!p) continue;
          const r = onBody(P, f, p), v = prev[b] ? Math.hypot(r[0] - prev[b][0], r[1] - prev[b][1]) * fps : 0;
          prev[b] = r;
          // (planted while on the floor and still against the body; a foot dragged more than 10 cm, as in a slide, lets go)
          if (down(P, b) && (anchor[b] ? Math.hypot(r[0] - anchor[b][2], r[1] - anchor[b][3]) < 0.10 : v < 0.35)) {
            anchor[b] ||= [p[0], p[1], r[0], r[1]];
            planted.push([anchor[b][0] - p[0], anchor[b][1] - p[1]]);
            pins[f][b] = anchor[b];
          } else delete anchor[b];
        }
        if (planted.length && !o.stay) {
          const dx = planted.reduce((t, d) => t + d[0], 0) / planted.length, dy = planted.reduce((t, d) => t + d[1], 0) / planted.length;
          ox += dx; oy += dy; m.x[f] += dx * 1000; m.y[f] += dy * 1000;
        }
      }
      if (!o.stay) {
        // (671: how far the body is carried, eased over about half a second: it jumped up to 5 cm in a frame as the other foot landed or
        // lifted. The feet are bent back onto their spots below, so they don't slide for it)
        const E = CAPTURE.easePins ? 3 : 0, shot = new Array(n).fill(0);
        for (let f = 1; f < n; f++) shot[f] = shot[f - 1] + (m.cuts?.includes(f) ? 1 : 0);
        ["x", "y"].forEach((c, j) => {
          const by = m[c].map((v, f) => v - x0[j][f]);
          m[c] = smoothSeries(m[c].map((v, f) => { let t = 0, w = 0; for (let k = -E; k <= E; k++) if (shot[f + k] === shot[f]) { t += (E + 1 - Math.abs(k)) * by[f + k]; w += E + 1 - Math.abs(k); } return x0[j][f] + t / w; }), 1);
        });
      }
      // (then each planted foot bent onto its spot: the travel can only carry the body, not two feet apart)
      const at = Object.fromEntries(m.bones.map((nm, b) => [nm, b]));
      for (const b of FEET) {
        if (LIMBS[b].some(nm => at[nm] === undefined) || !pins.some(p => p[b])) continue;
        const ball = f => { const sk = movedOne({...m, at: 0}, M.copySk(base), f / fps), W = M.world(sk), ti = sk.at[toeOf(b)]; return {sk, p: W[sk.at[b]].t, tp: ti !== undefined ? W[ti].t : W[sk.at[b]].t}; };
        const off = easePins(pins.map((p, f) => { if (!p[b]) return null; const {tp} = ball(f); return [p[b][0] - tp[0], p[b][1] - tp[1], 0]; }), pins.map(p => p[b]), m.cuts);   // (671)
        for (let f = 0; f < n; f++) {
          if (!off[f] || Math.hypot(off[f][0], off[f][1]) < 0.004) continue;
          const {sk, p} = ball(f);
          if (!M.reach(sk, ...LIMBS[b], M.add(p, off[f]))) continue;
          for (const nm of LIMBS[b]) { const i = sk.at[nm], k = (f * B + at[nm]) * 4; for (let c = 0; c < 4; c++) m.q[k + c] = sk.q[i][c] * 1e4; }
        }
      }
    }
    const ints = (arr, lim) => arr.map(v => Math.max(-lim, Math.min(lim, Math.round(v))));
    const out = {...m, q: m.q.map(v => Math.max(-1e4, Math.min(1e4, Math.round(v)))), lift: ints(m.lift, 3000), turn: ints(m.turn, 63000), ...(m.x ? {x: ints(m.x, 100000), y: ints(m.y, 100000)} : {})};
    for (let k = 0; k < out.q.length; k += 4) {   // (each turn whole again after rounding)
      const l = Math.hypot(out.q[k], out.q[k + 1], out.q[k + 2], out.q[k + 3]) || 1;
      if (Math.abs(l - 1e4) > 50) for (let c = 0; c < 4; c++) out.q[k + c] = Math.round(out.q[k + c] / l * 1e4);
    }
    return out;
  }
  function movedFace(a, at) {
    const list = copiedMoves(a.rec);
    let seg = list.length - 1;
    while (seg > 0 && at < list[seg].at) seg--;
    while (seg > 0 && !list[seg].face && at - list[seg].at < JOIN) seg--;   // (0.34: no face in the next one: the last face eases out with the join)
    const m = list[seg], F = m?.face;
    if (!F || at < m.at) return null;
    const n = m.lift.length, f = Math.min(n - 1, (at - m.at) * m.fps), f0 = Math.floor(f), f1 = Math.min(n - 1, f0 + 1), w = f - f0, k = F.names.length, out = {};
    F.names.forEach((nm, j) => { out[nm] = (F.v[f0 * k + j] + (F.v[f1 * k + j] - F.v[f0 * k + j]) * w) / 1000; });
    return out;
  }
  function mvStop() {
    const end = MV.end; MV.end = null; end?.();   // (8.64: the copy box's own: its preview stopped, and people already found kept)
    MV.token = null;
    const bg = !!MV.job?.bg;   // (0.29: a search sent to the background carries on, with its video)
    if (MV.job && !bg) MV.job.off = true;
    if (MV.cutJob) MV.cutJob.off = true;
    MV.job = null; MV.cutJob = null;
    if (MV.url && !MV.used && !bg) URL.revokeObjectURL(MV.url);
    MV.url = ""; MV.used = false;
  }
  // (0.29) Scene closing: a search in the background stops, and found people not looked at are let go
  function mvStopAll() {
    mvStop();
    if (MV.bgJob) { MV.bgJob.off = true; toast(`Stopped finding the people in ${MV.bgJob.name || "the video"}: Scene was closed.`); MV.bgJob = null; }   // (8.35)
    if (MV.bgDone) { URL.revokeObjectURL(MV.bgDone.url); MV.bgDone = null; }
    MV.bgProg = "";
  }
  // (0.61) Smooth and fix suggested when a copy's own figures are poor. Thresholds from the test clips: copies that
  // look right shook 6-34 mm with at most one frame under the floor and no turns-around; the poor ones (Vroom Vroom,
  // You da One, the Lindy and club clips) shook 54-186 mm, sank in 26-168 frames, or turned around.
  const FIX_ADVICE = new WeakMap(), FIXED = new WeakSet();
  function fixAdvice(a, r) {
    const list = copiedMoves(r);
    let bad = false;
    try {
      bad = list.some(m => {
        if (FIXED.has(m)) return false;   // (already through Smooth and fix: not suggested again)
        if (!FIX_ADVICE.has(m)) { const x = fixMetrics(a, m); FIX_ADVICE.set(m, x.jitter > 45 || x.flips > 0 || x.under > Math.max(5, 0.1 * m.lift.length)); }
        return FIX_ADVICE.get(m);
      });
    } catch (e) { console.warn("fix advice:", e); }
    return bad ? `<p class="hint" id="scMvAdvice">It shakes, turns around or sinks into the floor in places: Smooth and fix should help.</p>` : "";
  }
  // (28 Dec 2026) how a copied movement was made, as the copy box kept it (nothing for one copied before that)
  const MADE_BY = new Map([["helper", "Copied with the capture helper"], ["window", "Copied in this window"]]);
  function madeBy(r) {
    const by = copiedMoves(r).map(m => MADE_BY.get(m.src) || ""), one = by.every(t => t === by[0]);
    const text = one ? by[0] || "" : by.map((t, k) => t && `Movement ${k + 1}: ${t.toLowerCase()}.`).filter(Boolean).join(" ");
    return text ? `<p class="hint" id="scMvBy">${text}${one ? "." : ""}</p>` : "";
  }
  function motionHtml(a, r, dis) {
    const m = r.motion, first = esc(a.sim?.first || r.name || "this Sim");
    return (m ? `<p class="sc-snd">${esc(m.name || "Copied from a video")}, ${((m.lift.length - 1) / m.fps).toFixed(1)} s</p>` + madeBy(r)
        + ((r.more || []).length ? `<p class="hint">Then ${r.more.length === 1 ? "1 more movement" : r.more.length + " more movements"}, each joined smoothly to the one before (${(copiedMoves(r).reduce((t, x) => Math.max(t, moveEnd(x)), 0) - m.at).toFixed(1)} s in all).</p>` : "")
        + field("Starts at (seconds)", `<input type="number" id="scMvAt" min="0" max="60" step="0.1" value="${m.at}"${dis ? " disabled" : ""}>`)
      : `<p class="hint">Copy how someone moves in a video onto ${first}.</p>`)
      + `<div class="sc-tools"><button type="button" class="btn small" id="scMvOpen"${dis ? " disabled" : ""}>${m ? "Another video…" : "Copy a dance or move from a video…"}</button>`
      + (m ? `<button type="button" class="btn small" id="scMvFix" title="Smooth it out, and keep feet on the floor"${dis ? " disabled" : ""}>Smooth and fix…</button><button type="button" class="btn small" id="scMvLoop" title="Trim it so the end meets the start"${dis || r.more?.length ? " disabled" : ""}>Make it loop</button><button type="button" class="btn small" id="scMvOff"${dis ? " disabled" : ""}>Remove</button>` : "") + `</div>`
      + (m && !S.anim ? `<p class="hint">It plays with the timeline: choose Timeline under Movement, at the top.</p>` : "")
      + (m && !dis ? fixAdvice(a, r) : "")
      + (m && MOTION_REPORTS.get(r.guid) ? hintMore(esc(reportHead(MOTION_REPORTS.get(r.guid))), esc(reportLine(MOTION_REPORTS.get(r.guid), S.scene.free))) : "");
  }
  // (0.75) the music video maker, in musicvideo.js: loaded the first time it's opened
  // (1.07) after mp4write.js, its MP4 writer, shared with the video editor (videoedit.js, loaded the same way)
  const jsOnce = new Map();
  const jsLoad = src => jsOnce.get(src) || jsOnce.set(src, new Promise((ok, no) => document.head.appendChild(Object.assign(document.createElement("script"), {src, onload: ok, onerror: () => { jsOnce.delete(src); no(new Error("its files didn't load")); }})))).get(src);
  const mvLoad = () => jsLoad("/studio/mp4write.js").then(() => jsLoad("/studio/musicvideo.js"));
  const veLoad = () => jsLoad("/studio/mp4write.js").then(() => jsLoad("/studio/colourpick.js")).then(() => Promise.all([jsLoad("/studio/videoedit.js"), jsLoad("/studio/videomake.js")]));   // (8.37, item 48: the titles' colour picker)
  // (1.05, plan A) the beat of a video copied in the Sims' style, as the music video maker finds a song's (its
  // beatsOf): poses then come to rest on the beat (gameStyle) in Scene's own copies too. Once a video; none when the
  // sound can't be read or has no clear beat.
  async function videoBeats(url) {
    if (!url) return null;
    if (MV.beatsFor?.url === url) return MV.beatsFor.got;
    let got = null;
    try { await mvLoad(); got = await window.StudioMusicVideo.beatsOf(url); } catch { got = null; }
    MV.beatsFor = {url, got};
    return got;
  }
  async function musicVideo(opts) {
    try {
      await mvLoad();
      window.StudioMusicVideo.open(opts);
    } catch (e) { toast(couldnt("open the music video maker", e.message || "it didn't load"), true); }
  }
  // (Part 7) Dance from a video: one box with two choices, a dance or a move (motionDialog) or a whole song as a
  // music video (musicvideo.js), and the music videos to carry on
  async function copyDialog() {
    const people = S.actors.map((a, k) => [k, a]).filter(([, a]) => a.sk && !isPet(a));
    if (!people.length) {   // (8.37, item 30: what it does, and the way to start, not a message alone)
      return dialog("Dance from a video", `<p>A dance or a move from a video, or a whole song as a music video, copied onto Sims in this scene. `
        + `The Sims dance where the scene is set, and a music video's camera follows the song's own shots.</p>`
        + `<p class="hint">Add the Sims who'll dance to the scene first.</p><div class="sc-dlg-end"><button type="button" class="btn primary" data-sc-add="any">Add…</button></div>`, box => {
        box.querySelector("[data-sc-add]").addEventListener("click", () => closeDialog());
      });
    }
    const si = selSims().filter(i => act(i)?.sk && !isPet(act(i))), first = si[0] ?? people[0][0];
    const onto = si.length ? andList(si.map(who)) : people.length === 1 ? who(people[0][0]) : "your Sims";
    let kept = [], gone = 0;
    try { const r = await api("/api/studio/mv/list"); kept = r.videos || []; gone = r.removed || 0; } catch { kept = []; }
    if (!S.open) return;
    const found = MV.bgDone;
    dialog("Dance from a video", (found ? `<div class="sc-note"><p>The people in ${esc(found.name || "the video")} are found.</p><button type="button" class="btn small primary" id="scCpFound">See them</button></div>` : "")
      + `<div class="sc-cards">`
      + `<section class="sc-card" aria-labelledby="scCpH1"><h4 id="scCpH1">A dance or a move</h4><p class="hint">A few seconds of someone moving, copied onto ${esc(onto)}.</p>`
      + `<div class="sc-tools"><button type="button" class="btn small primary" id="scCpMove">Choose a video or photo…</button></div>`
      + `<div class="sc-mvlink">${field("Or a link to a video file", `<input type="url" id="scCpUrl" maxlength="2000" placeholder="https://…/dance.mp4">`)}<button type="button" class="btn small" id="scCpGet">Get it</button></div></section>`
      + `<section class="sc-card" aria-labelledby="scCpH2"><h4 id="scCpH2">A whole song: a music video</h4><ul class="mv-what"><li><b>Dancers:</b> up to six people in the video, each played by a Sim here you choose.</li>`
      + `<li><b>Setting:</b> this scene as it is now, kept with the music video.</li><li><b>Camera:</b> it follows the video's own shots.</li>`
      + `<li><b>Song:</b> all of it. To use part, add the finished one to Videos and trim it there.</li></ul>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scCpSong">Choose the song's video…</button></div>`
      + `<input type="file" id="scCpSongIn" accept="video/mp4, video/webm, .mp4, .webm, .mov, .m4v, .avi, .wmv, .mkv" hidden>`
      + `<p class="hint">It often takes most of an hour, and you can stop and carry on later.</p></section></div>`
      + (kept.length ? `<h4>Carry on</h4><ul class="sc-list">${kept.map(r => `<li class="sc-row"><div><b>${esc(r.name || "A music video")}</b><small>${r.file ? "Made" : r.parts ? `${r.parts} pieces of movement kept` : "Started"}</small></div>`
        + `<button type="button" class="btn small" data-sc-cp-open="${esc(r.id)}">${r.file ? "Open" : "Carry on"}</button><button type="button" class="btn small" data-sc-cp-del="${esc(r.id)}" title="Move it to the tracker's removed folder">Remove</button></li>`).join("")}</ul>` : "") + `<div id="scCpGone"></div>`
      + hintMore("The video never leaves this PC.", "Sites such as YouTube don't allow downloading their videos; if you have the video file, choose it. Only the last three music videos are kept."), box => {
      window.Studio?.removedVideos?.(box.querySelector("#scCpGone"), gone);
      box.querySelector("#scCpFound")?.addEventListener("click", () => motionDialog(first));
      // (the dance or move: its own box, with the file chooser opened at once, or the link fetched)
      box.querySelector("#scCpMove").onclick = () => { motionDialog(first); $("#scMvFileIn")?.click(); };
      const getIt = () => {
        const url = box.querySelector("#scCpUrl").value.trim();
        if (!url) { box.querySelector("#scCpUrl").focus(); return toast("Paste a link to a video file first."); }
        motionDialog(first);
        const u = $("#scMvUrl"); if (u) { u.value = url; $("#scMvGet")?.click(); }
      };
      box.querySelector("#scCpGet").onclick = getIt;
      box.querySelector("#scCpUrl").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); getIt(); } };
      const fin = box.querySelector("#scCpSongIn");
      box.querySelector("#scCpSong").onclick = () => fin.click();
      fin.onchange = () => { const f = fin.files[0]; fin.value = ""; if (f) musicVideo({file: f}); };
      box.querySelectorAll("[data-sc-cp-open]").forEach(b => b.onclick = () => musicVideo({id: b.dataset.scCpOpen}));
      box.querySelectorAll("[data-sc-cp-del]").forEach(b => b.onclick = async () => {   // (8.35: asked first, and Undo)
        const id = b.dataset.scCpDel, name = kept.find(r => r.id === id)?.name || "this music video";
        // (8.37, item 51: it can be undone, so no question first: Undo on the message)
        try { await api("/api/studio/mv/delete", {id}); }
        catch (e) { return toast(couldnt("remove it", e), true); }
        const again = () => { if (S.open && $("#scCpH1")) copyDialog(); };
        const said = toast(`Removed “${name}”.`, false, 8000, {action: {label: "Undo", run: () => api("/api/studio/mv/restore", {id}).then(again).catch(e => toast(couldnt("put it back", e), true))}});
        addEventListener("studio-removed-cleared", () => said.remove(), {once: true});   // (521)
        again();
      });
    });
  }
  // (0.47) a video file to the tracker in pieces of about 3 MB: its id, or "" if stopped (off() says when)
  const REF_KEEP_MAX = 60e6;   // (a video from this PC is kept with the scene up to this size: 60 MB)
  const REF_LOCAL = new WeakMap();   // (a copy made in this visit -> its video as played then: Undo and Redo bring it back)
  async function sendVideo(file, say, off) {
    const PART = 2_900_000, parts = Math.max(1, Math.ceil(file.size / PART));
    let token, id = "";
    for (let k = 0; k < parts; k++) {
      if (off?.()) return "";
      say?.(Math.round(100 * k / parts));
      const buf = new Uint8Array(await file.slice(k * PART, (k + 1) * PART).arrayBuffer());
      let bin = ""; for (let q = 0; q < buf.length; q += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(q, q + 0x8000));
      const got = await api("/api/studio/video/part", {...(token ? {token} : {}), index: k, data: btoa(bin), last: k === parts - 1});
      token = got.token; if (got.id) id = got.id;
    }
    return id;
  }
  // (0.47) a scene opened with a kept video: fetched from the tracker once, to play beside the Sims again
  async function refVideoLoad() {
    const want = S.scene.refvideo, local = want && REF_LOCAL.get(want);
    const drop = () => { if (S.refVideo?.fetched) URL.revokeObjectURL(S.refVideo.url); S.refVideo = null; };   // (only one fetched here is let go: this visit's own stay with their copy)
    if (local) { if (S.refVideo !== local) { drop(); S.refVideo = local; } return; }
    if (S.refVideo && (S.refVideo.id || "") !== (want?.id || "")) drop();   // (another scene's, or one undone: not shown)
    if (!want?.id || S.refVideo?.id === want.id || S.refAsking === want.id || S.refGone?.has(want.id)) return;
    S.refAsking = want.id;
    try {
      const r = await fetch(`/api/studio/video?id=${want.id}`);
      if (!r.ok || !(r.headers.get("Content-Type") || "").startsWith("video/")) throw new Error("gone");
      const url = URL.createObjectURL(await r.blob());
      if (!S.open || S.scene.refvideo !== want) { URL.revokeObjectURL(url); return; }
      if (S.refVideo?.fetched) URL.revokeObjectURL(S.refVideo.url);
      S.refVideo = {url, fetched: true, id: want.id, from: want.from, at: want.at, speed: want.speed, who: [...want.who]};
    } catch { (S.refGone ||= new Set()).add(want.id); }   // (the tracker keeps the last five videos: an older one may be gone)
    finally { if (S.refAsking === want.id) S.refAsking = ""; }
  }
  // (the video beside the Sim while the timeline plays: copied in this visit, or kept with the scene)
  const refMotion = me => { const m = me.who.find(a => S.refVideo?.who.includes(a.rec.guid) && a.rec.motion)?.rec.motion; return m && S.refVideo?.at !== undefined ? {...m, at: S.refVideo.at} : m; };   // (0.34: where its own movement starts)
  function refVideoStart(me, at) {
    const R = S.refVideo, st = $("#scStage"), m = refMotion(me);
    if (!R || !st || !m) return;
    const v = document.createElement("video");
    v.className = "sc-refvid"; v.muted = true; v.playsInline = true; v.src = R.url; v.setAttribute("aria-hidden", "true");
    st.appendChild(v); me.refVid = v;
    const t = R.from + Math.max(0, at - m.at) * R.speed;
    v.addEventListener("loadedmetadata", () => { v.currentTime = t; v.playbackRate = R.speed; if (at >= m.at) v.play().catch(() => {}); }, {once: true});
  }
  function refVideoAt(me, at, jumped) {
    const v = me.refVid, R = S.refVideo, m = refMotion(me);
    if (!v || !R || !m || !v.duration) return;
    const want = R.from + (at - m.at) * R.speed;
    if (at < m.at) { if (!v.paused) v.pause(); if (jumped) v.currentTime = R.from; return; }
    if (jumped || Math.abs(v.currentTime - want) > 0.35) v.currentTime = want;
    if (v.paused && want < v.duration) v.play().catch(() => {});
  }

  const tl = () => (S.scene.timeline ||= {len: 4, loop: true, alive: true});
  const LENGTHS = [2, 4, 6, 8, 10, 15, 20, 30, 45, 60];
  const keysOf = i => simRec(i)?.keys || [];
  const ease = w => w * w * (3 - 2 * w);
  // (8.47) eased out of one pose and into the next, but not stopping at one a dance only passes through (its flow): at an even speed there
  const passing = (w, from, to) => { const a = from ? 1 : 0, b = to ? 1 : 0; return ((a + b - 2) * w + 3 - 2 * a - b) * w * w + a * w; };
  function poseAt(a, at) {
    const len = tl().len, keys = (a.rec.keys || []).filter(k => a.sk && k.q.length === a.sk.q.length && k.at <= len);   // (poses past a shortened end wait there)
    if (!keys.length) return null;
    const loop = tl().loop && keys.length > 1;
    let k0 = keys[keys.length - 1], k1 = keys[0], w = 0;
    if (keys.length === 1 || (!loop && at <= keys[0].at)) { k0 = k1 = keys[0]; }
    else if (!loop && at >= k0.at) { k1 = k0; }
    else {
      const next = keys.findIndex(k => k.at > at);
      if (next > 0) { k0 = keys[next - 1]; k1 = keys[next]; w = (at - k0.at) / Math.max(1e-6, k1.at - k0.at); }
      else {   // (round the end of the loop: from the last pose back to the first)
        const span = len - k0.at + k1.at, d = at >= k0.at ? at - k0.at : len - k0.at + at;
        w = d / Math.max(1e-6, span);
      }
    }
    w = passing(Math.min(1, Math.max(0, w)), k0.flow, k1.flow);
    const sk = M.copySk(a.sk);
    sk.q = k0.q.map((q, b) => M.slerp(q, k1.q[b], w));
    sk.t = k0.t.map((t, b) => t.map((c, j) => c + (k1.t[b][j] - c) * w));
    const p0 = k0.place, p1 = k1.place, dt = M.wrap((p1.turn || 0) - (p0.turn || 0));
    const z = (p0.z || 0) + ((p1.z || 0) - (p0.z || 0)) * w;   // (8.37, item 45: raised as each pose has it)
    return {sk, place: {x: p0.x + (p1.x - p0.x) * w, y: p0.y + (p1.y - p0.y) * w, turn: (p0.turn || 0) + dt * w, z}};
  }
  // breathing (ours): the chest rising and falling about every 3.6 seconds, a degree or so
  function breathe(sk, at, phase) {
    const b = Math.sin(2 * Math.PI * (at / 3.6 + phase));
    for (const [n, amt] of [["spine1", 0.6], ["spine2", 0.9], ["l_clavicle", 0.5], ["r_clavicle", 0.5]]) {
      const i = sk.at[n];
      if (i !== undefined) sk.q[i] = M.qmul(sk.q[i], M.axisQ([1, 0, 0], -b * amt * deg));
    }
  }
  // blinking (ours): eyes closed for 0.15 s, every 2 to 6 seconds, at each Sim's own times. (1.05) The times come from
  // the Sim's own id, so a Sim blinks at the same moments every time a scene or music video is made (it was a new
  // draw each time the scene opened); two of the same Sim in a scene differ by their place in it.
  const blinkSeed = a => { let h = 0x811C9DC5; for (const c of `${a.rec?.guid || a.rec?.photo || a.sim?.guid || ""}|${S.actors.indexOf(a)}`) { h ^= c.charCodeAt(0); h = Math.imul(h, 0x01000193) >>> 0; } return h % 100000 / 100; };
  function blinkAt(a, at) {
    a.blinks ||= {seed: blinkSeed(a)};
    const rnd = n => { const x = Math.sin(a.blinks.seed + n * 12.9898) * 43758.5453; return x - Math.floor(x); };
    let t = rnd(0) * 3, n = 1;
    while (t + 0.15 < at) { t += 2 + 4 * rnd(n++); if (n > 500) break; }
    const d = at - t;
    return d >= 0 && d < 0.15 ? Math.sin(Math.PI * d / 0.15) : 0;
  }
  // a Sim as they are at this moment of the timeline: their pose and place there, plus breathing and blinking
  function showAt(a, at, alive) {
    if (a.slot === undefined || !a.sk || !S.view) return;
    const got = poseAt(a, at);
    let sk = moved(a, got ? got.sk : M.copySk(a.sk), at);
    if (got) { Object.assign(a.rec.place, got.place); if (!a.rec.place.z) delete a.rec.place.z; }
    const look = a.rec.look ? looking({...a, sk}) : sk;
    sk = look;
    a.blinks ||= {seed: blinkSeed(a)};
    if (alive && !isPet(a)) breathe(sk, at, a.blinks.seed % 1);
    const bones = M.bonesOf(sk, M.world(sk));
    S.view.poseActor(a.slot, bones);
    const w = {...(faceWeights(a) || {}), ...(movedFace(a, at) || {})};   // (0.28: a face copied from a video, over the expression)
    const bl = alive && !isPet(a) ? blinkAt(a, at) : 0;
    // (0.30) where they look: the copied face's gaze, else towards what they look at
    const gz = a.rec.look && !isPet(a) ? eyesAt(a, sk) : [0, 0];
    if (w.look_x !== undefined || w.look_y !== undefined) { gz[0] = w.look_x || 0; gz[1] = w.look_y || 0; delete w.look_x; delete w.look_y; }
    S.view.gaze?.(a.slot, gz[0], gz[1]);
    const face = withLips(bl ? {...w, l_eye: Math.max(w.l_eye || 0, bl), r_eye: Math.max(w.r_eye || 0, bl)} : (Object.keys(w).length ? w : null), a, at);
    S.view.express(face, a.slot);
    a.shown = {sk, bones, face};   // (as a pair animation's: Photo draws what's shown)
  }
  // moving the time along by hand: the Sims with poses on the timeline take that moment's pose, ready to change
  // (8.37) a Sim's pose and place as moving the time last left them, to tell a change made since then
  const poseSnap = a => ({q: a.sk.q.map(x => x.slice()), t: a.sk.t.map(x => x.slice()), place: {x: a.rec.place.x, y: a.rec.place.y, turn: a.rec.place.turn || 0}});
  const poseDiffers = (a, p) => {
    const far = (u, v) => u.length !== v.length || u.some((x, b) => x.some((c, j) => Math.abs(c - v[b][j]) > 1e-4));
    const pl = a.rec.place;
    return far(a.sk.q, p.sk ? p.sk.q : p.q) || far(a.sk.t, p.sk ? p.sk.t : p.t) || Math.abs(pl.x - p.place.x) > 1e-4 || Math.abs(pl.y - p.place.y) > 1e-4 || Math.abs((pl.turn || 0) - (p.place.turn || 0)) > 1e-4;
  };
  function scrub(at) {
    const was = S.time, cam0 = {...cam(), pan: [...cam().pan]};
    // (8.37) a pose or place changed since the time last moved and not kept with Pose here would be replaced by the
    // timeline's: said, with Go back to have it again at the moment it was made
    const lost = S.actors.filter(a => a.sk && a.scrubbed && poseAt(a, Math.max(0, Math.min(tl().len, at))) && poseDiffers(a, a.scrubbed) && (!poseAt(a, was) || poseDiffers(a, poseAt(a, was))))
      .map(a => ({a, ...poseSnap(a)}));
    S.time = Math.max(0, Math.min(tl().len, at));
    const ca = camTrackAt(S.time) || camAt(S.time); if (ca) Object.assign(cam(), ca, {pan: [...ca.pan], yaw: M.wrap(ca.yaw), cas: null});   // (the camera as it is at that moment; a copied orbit's turns brought back within one round; B: camera points use the usual lens)
    for (const a of S.actors) {
      const got = poseAt(a, S.time);
      if (!got) continue;
      a.sk = got.sk; Object.assign(a.rec.place, got.place); if (!a.rec.place.z) delete a.rec.place.z; a.shown = null;
      a.scrubbed = poseSnap(a);
      posed(a); express(a);
    }
    if (S.anim) for (const a of S.actors) if (a.rec.motion && a.sk) showAt(a, S.time, false);   // (as their copied movement has them)
    draw(); timeBar();
    if (!lost.length) return;
    const back = () => {
      if (!S.open || lost.some(x => !S.actors.includes(x.a) || x.a.sk?.q.length !== x.q.length)) return;
      S.time = was; Object.assign(cam(), cam0);
      for (const x of lost) { x.a.sk.q = x.q; x.a.sk.t = x.t; Object.assign(x.a.rec.place, x.place); x.a.shown = null; posed(x.a); express(x.a); }
      draw(); timeBar();
    };
    toast(`The change at ${was.toFixed(1)} s wasn't kept: use Pose here to keep a pose.`, false, 0, {action: {label: "Go back", run: back}});
  }
  async function playTimeline(record = false) {
    if (S.soundWait) { S.soundWait.off = true; return; }   // (pressed again while the sounds load: not played)
    if (!S.view || S.playing) return;
    if (record && !await spaceFor(300, "this video")) return;
    if (record) S.time = 0;
    const wait = S.soundWait = {off: false};
    let bufs;
    try { bufs = await soundsReady(S.actors.filter(a => a.slot !== undefined && a.sk)); } finally { S.soundWait = null; }
    if (wait.off || !S.view || S.playing || !S.open) return;
    const who = S.actors.filter(a => a.slot !== undefined && a.sk);
    const len = tl().len, alive = tl().alive;
    const me = S.playing = {who, raf: 0, timeline: true, record: null, bufs, nodes: [], lips: new Map(), dest: null, at: 0};
    if (!record && !tl().loop && S.time >= len - 0.01) S.time = 0;   // (played to the end: from the start again)
    if (record) {
      try {
        let stream = recordFrom().captureStream(30);
        const chunks = [], voiced = bufs.size > 0;
        if (voiced) {   // (the Sims' sounds mixed into the video)
          me.dest = SND.ctx.createMediaStreamDestination();
          stream = new MediaStream([...stream.getVideoTracks(), ...me.dest.stream.getAudioTracks()]);
        }
        const rt = recType(voiced);
        const rec = new MediaRecorder(stream, {mimeType: rt.mime});
        rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
        rec.onstop = () => {
          if (!chunks.length) { S.err = "Couldn't record the clip: the recording stopped by itself. Try again."; sideAndTop(); return; }   // (0.33)
          const a = document.createElement("a");
          a.href = URL.createObjectURL(new Blob(chunks, {type: rt.type}));
          a.download = `${(sceneTitle() || "Scene").replace(/[^\p{L}\p{N} .'-]/gu, "")} video.${rt.ext}`;   // (8.35: one name, as recordLoop's)
          document.body.appendChild(a); a.click(); a.remove();
          setTimeout(() => URL.revokeObjectURL(a.href), 4000);
          toast(me.at < len - 0.05 ? savingNote(a.download, `the first ${me.at.toFixed(1)} s`) : savingNote(a.download));   // (8.35: stopped early)
        };
        rec.start(); me.record = rec;
      } catch (e) { S.playing = null; me.dest = null; S.err = typeof MediaRecorder === "undefined" ? "Couldn't record the clip: this window can't record one. Save picture still works." : couldnt("record the clip", e.message || "the recording didn't start"); return sideAndTop(); }
    }
    const start = performance.now() - (record ? 0 : S.time * 1000);
    let turn = -1;
    const tick = now => {
      if (S.playing !== me || !S.open || !S.view) return;
      let at = (now - start) / 1000;
      const end = at >= len && (record || !tl().loop);
      const round = Math.floor(at / len);
      at = end ? len : at % len;
      if (round !== turn && !end) { refVideoAt(me, at, turn >= 0); turn = round; soundsFrom(me, at); }   // (the sounds again at each turn of the loop)
      else refVideoAt(me, at, false);
      const c = S.playCam = camTrackAt(at) || camAt(at) || cam();   // (before the Sims: one looking at the camera follows it)
      for (const a of who) showAt(a, at, alive);
      S.time = me.at = at;
      if (record) hint();   // (8.35: how far the recording is)
      lightUp(S.view);   // (0.32: copied lighting changes as it plays; 3.3: the game's, and the weather)
      const t0 = performance.now();
      if (record || !S.gameFront) {
        S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan);
        if (!record) frameTime(performance.now() - t0);   // (0.33: Auto quality; a recording keeps its quality)
      }
      timeBar(true);
      if (end) { stopPlay(); return; }
      me.raf = requestAnimationFrame(tick);
    };
    place(); sideAndTop(); timeBar();
    refVideoStart(me, S.time);
    me.raf = requestAnimationFrame(tick);
  }
  // this moment's pose for the Sims selected (everyone with a pose on the timeline, if no one is)
  async function setKey() {
    const si = selSims().length ? selSims() : S.actors.map((_, i) => i).filter(i => keysOf(i).length);
    if (!si.length) return toast("Select the Sims to give a pose at this moment.");
    const at = Math.round(S.time * 100) / 100;
    const adds = si.filter(i => !keysOf(i).some(k => Math.abs(k.at - at) < 0.05));   // (the rest only change a pose they have)
    if (adds.some(i => keysOf(i).length >= 30)) return toast("A Sim can have up to 30 poses on the timeline.");
    if (S.scene.sims.reduce((n, r) => n + (r.keys || []).length, 0) + adds.length > 200) return toast("A scene can have up to 200 poses on its timeline.");
    await change(si.map(i => "s" + i), () => {
      for (const i of si) {
        const a = act(i), r = simRec(i);
        if (!a?.sk) continue;
        const key = {at, q: a.sk.q.map(q => q.map(c => Math.round(c * 1e5) / 1e5)), t: a.sk.t.map(t => t.map(c => Math.round(c * 1e5) / 1e5)), place: {...r.place}};
        r.keys = [...keysOf(i).filter(k => Math.abs(k.at - at) >= 0.05), key].sort((x, y) => x.at - y.at);
        a.scrubbed = poseSnap(a);   // (8.37: kept, so nothing to warn about)
      }
    });
    timeBar(); sideAndTop();
  }
  async function dropKey() {
    const at = S.time, si = (selSims().length ? selSims() : S.actors.map((_, i) => i)).filter(i => keysOf(i).some(k => Math.abs(k.at - at) < 0.05));
    if (!si.length) return;
    await change(si.map(i => "s" + i), () => { for (const i of si) simRec(i).keys = keysOf(i).filter(k => Math.abs(k.at - at) >= 0.05); });
    timeBar(); sideAndTop();
  }
  // (0.34) the kind of video a recording is made as: MP4 (H.264, with AAC for sound) where the browser can make one,
  // as every phone, editor and website plays it; else WebM as before
  function recType(voiced) {
    const tries = voiced ? [["video/mp4;codecs=avc1.640033,mp4a.40.2", "mp4"], ["video/mp4", "mp4"], ["video/webm;codecs=vp9,opus", "webm"], ["video/webm;codecs=vp8,opus", "webm"]]
                         : [["video/mp4;codecs=avc1.640033", "mp4"], ["video/mp4", "mp4"], ["video/webm;codecs=vp9", "webm"]];   // (High profile, level 5.1: pictures as big as Studio's)
    const got = tries.find(([m]) => MediaRecorder.isTypeSupported(m)) || ["video/webm", "webm"];
    return {mime: got[0], ext: got[1], type: got[1] === "mp4" ? "video/mp4" : "video/webm"};
  }
  // the bar under the picture while Animate is on
  function timeBar(onlyTime = false) {
    const el = $("#scTime"); if (!el) return;
    el.hidden = !S.anim;
    if (!S.anim) return;
    const T = tl(), playing = !!S.playing?.timeline, fmt = x => x.toFixed(1) + " s";
    if (onlyTime && el.firstChild) {
      const r = $("#scTimeAt"); if (r) r.value = S.time;
      const o = $("#scTimeNow"); if (o) o.textContent = `${fmt(S.time)} of ${+T.len.toFixed(1)} s`;
      return;
    }
    const si = selSims(), shownKeys = (si.length ? si : S.actors.map((_, i) => i)).flatMap(i => keysOf(i).map(k => k.at)).filter(at => at <= T.len);
    const here = shownKeys.some(at => Math.abs(at - S.time) < 0.05), camHere = camKeys().some(k => Math.abs(k.at - S.time) < 0.05);
    el.innerHTML = `<button type="button" class="btn small primary" id="scTPlay"${S.playing && !playing ? " disabled" : ""}>${playing ? "Stop" : "Play"}</button>`
      + `<div class="sc-tline"><input type="range" id="scTimeAt" min="0" max="${T.len}" step="0.05" value="${S.time}" aria-label="Moment on the timeline"${playing ? " disabled" : ""}>`
      // (8.37, item 45) each pose a marker: click to go to it, drag (or the arrow keys on it) to move it
      + `<div class="sc-tkeys">${[...new Set(shownKeys)].map(at => `<button type="button" class="sc-tk" data-sc-tk="${Math.round(at * 100) / 100}" style="left:${(100 * at / T.len).toFixed(2)}%" title="Pose at ${fmt(at)}: drag to move it" aria-label="Pose at ${fmt(at)}"${playing ? " disabled" : ""}></button>`).join("")}`
      + camKeys().filter(k => k.at <= T.len).map(k => `<i class="cam" aria-hidden="true" style="left:${(100 * k.at / T.len).toFixed(2)}%"></i>`).join("") + `</div></div>`
      + `<output id="scTimeNow">${fmt(S.time)} of ${+T.len.toFixed(1)} s</output>`
      + `<label class="sc-check"><input type="checkbox" id="scTLoop"${T.loop ? " checked" : ""}${playing ? " disabled" : ""}> Loop</label>`
      // (0.23) the second row: what's used most, then More for the rest
      + `<div class="sc-trow"><button type="button" class="btn small" id="scTKey" title="Keep the selected Sims' pose at this moment"${playing ? " disabled" : ""}>${here ? "Change this pose" : "Pose here"}</button>`
      + `<button type="button" class="btn small" id="scTCam" title="Keep the view as it is now at this moment"${playing ? " disabled" : ""}>${camHere ? "Change camera point" : "Camera point here"}</button>`
      + `<span class="sc-gap"></span>`
      + menu("scTMore", "More", "Length, breathing, and taking poses off",
          `<label class="sc-tfield sc-mrow">Length <select id="scTLen"${playing ? " disabled" : ""}>${(LENGTHS.includes(T.len) ? LENGTHS : [...LENGTHS, T.len].sort((x, y) => x - y)).map(n => `<option value="${n}"${n === T.len ? " selected" : ""}>${+n.toFixed(1)} s</option>`).join("")}</select></label>`
          + `<label class="sc-check sc-mrow" title="Breathing and blinking while it plays"><input type="checkbox" id="scTAlive"${T.alive ? " checked" : ""}${playing ? " disabled" : ""}> Breathing and blinking</label>`
          + `<button type="button" class="sc-mi" id="scTDrop" title="Take this moment's pose off the timeline"${here && !playing ? "" : " disabled"}>Remove this pose</button>`
          + `<button type="button" class="sc-mi" id="scTCamDrop"${camHere && !playing ? "" : " disabled"}>Remove this camera point</button>`
          + (S.scene.camtrack ? `<button type="button" class="sc-mi" id="scTCamTrackOff" title="The camera stops following the video's moves"${playing ? " disabled" : ""}>Remove the copied camera</button>` : "")) + `</div>`;
    wireKeyMarks(el.querySelector(".sc-tkeys"));
  }

  function shell() {
    if (S.view) { S.view.close(); S.view = null; }   // (its canvas goes with the old window: made again on the new one)
    S.viewKey = ""; S.viewSize = "";
    let el = $("#studioScene");
    if (!el) {
      el = document.createElement("div");
      el.id = "studioScene"; el.className = "studio-scene"; el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-labelledby", "scTitle");
      document.body.appendChild(el);
    }
    // (Part 7) the list of what's in the scene lives in the top bar's In the scene menu; the panel on the right is
    // always there (under the picture in a narrow window)
    el.innerHTML = `<header class="sc-top" id="scTop"></header>`
      + `<div class="sc-body">`
      + `<main class="sc-mid"><div class="sc-stage" id="scStage"><canvas id="scCv" tabindex="0" aria-label="The scene. Drag to look round or move, right-drag to slide the view, scroll to zoom, right-click for a menu. The ? key lists every key."></canvas>`
      + `<div id="scFrame" class="sc-frame" hidden aria-hidden="true"><i></i><i></i><i></i><i></i></div><div id="scLotMark" class="sc-lotmark" hidden aria-hidden="true"></div><div id="scSelMarks" class="sc-selmarks" aria-hidden="true"></div><div id="scBox" class="sc-boxsel" hidden aria-hidden="true"></div><div id="scCtx" class="sc-menu-pop sc-ctx" role="menu" aria-label="Actions" hidden></div><canvas id="scFx" class="sc-fx" hidden aria-hidden="true"></canvas><div id="scCaps" class="sc-caps"></div><svg id="scGizmo" class="sc-gizmo" tabindex="0" role="group" hidden></svg><div id="scHandles" class="f3d-handles"></div><div class="sc-busy" id="scBusy" hidden></div><div class="sc-empty" id="scEmpty" hidden></div></div>`
      + `<div class="sc-time" id="scTime" role="group" aria-label="Timeline" hidden></div>`
      + `<p class="sc-hint" id="scHint" aria-live="polite"></p></main>`
      + `<aside class="sc-right" id="scRight" aria-label="Selected"></aside></div>`
      + `<div class="sc-dialog" id="scDialog" hidden></div>`;
    el.hidden = false;
    document.body.classList.add("studio-scene-open");
    if (S.scene) top();   // (8.37, item 51: the top bar and its × straight away, even while Sims get ready)
    // (Phase 5, a11y) focus moves into Scene as it's drawn (opening, or drawn again), unless something in it has it
    setTimeout(() => { const w = $("#studioScene"); if (S.open && w && !w.contains(document.activeElement)) $("#scCv")?.focus({preventScroll: true}); }, 0);
  }
  function render() {
    if (!S.open || !$("#studioScene")) return;
    const fresh = build();
    if (!fresh) S.actors.forEach(a => { if (!a.shown) { posed(a); express(a); } });
    $("#scCv") && ($("#scCv").style.background = f3dBackdropCss(backdropStops()));
    if (fresh || S.view) draw();
    frame();
    sideAndTop();
  }
  function sideAndTop() {
    if (!S.open) return;
    top(); right(); hint(); timeBar();
    const empty = $("#scEmpty");
    if (empty) {
      const none = !S.scene.sims.length && !S.scene.items.length;
      if (!none || S.busy) hideEmpty(); else empty.hidden = false;
      if (none && !empty.querySelector("[data-sc-add]")) empty.innerHTML = `<p><b>An empty scene.</b> Add Sims, pets and furniture with Add… at the top, or open a saved scene.</p>`
        + `<div class="sc-tools"><button type="button" class="btn primary" data-sc-add="any">Add…</button><button type="button" class="btn" data-sc-open-dlg>Open a scene</button></div>`;
    }
    place();
  }
  const btn = (id, label, tip, extra = "", cls = "") => `<button type="button" class="btn small${cls ? " " + cls : ""}" id="${id}" title="${esc(tip)}"${extra}>${label}</button>`;
  // (0.23, Part 7) one row, in four groups since 28 Dec 2026 (the owner's choice): the scene (its name, with what File
  // had), who's in it, the tools with View, Undo and Redo, and Movement; then Save picture or video, ⋯ and Close. A
  // menu stays open across redraws (S.menu) and closes on a choice, a click elsewhere or Escape. cls "sc-wide": left
  // out of a narrow window, where ⋯ has it instead ("sc-narrow")
  const menu = (id, label, tip, items, cls = "", extra = "") => `<div class="sc-menu${cls ? " " + cls : ""}"><button type="button" class="btn small sc-menu-btn" id="${id}" data-sc-menu="${id}" aria-expanded="${S.menu === id}" aria-controls="${id}Pop" aria-haspopup="true" title="${esc(tip)}"${extra}>${label}</button>`
    + `<div class="sc-menu-pop" id="${id}Pop"${S.menu === id ? "" : " hidden"}>${items}</div></div>`;
  const mi = (attrs, label, tip) => `<button type="button" class="sc-mi" ${attrs} title="${esc(tip)}">${label}</button>`;
  const mi2 = (attrs, label, tip) => `<button type="button" class="sc-mi sc-mi2" ${attrs}><b>${label}</b><small>${esc(tip)}</small></button>`;   // (what it does, under its name)
  // (a menu closed where it is, nothing else drawn again: a list the player just opened elsewhere stays open)
  function closeMenus() {
    S.menu = "";
    document.querySelectorAll("#studioScene .sc-menu-pop").forEach(p => { p.hidden = true; });
    document.querySelectorAll("#studioScene [data-sc-menu]").forEach(b => b.setAttribute("aria-expanded", "false"));
  }
  // (1911, 1912) The bar on one row: its names and spaces get shorter in five steps until it fits, whatever the window's width and
  // the text's size, and at the last two ⋯ has the scene's menu, Movement and View. Room for "changed" is always kept, so it doesn't
  // change as the scene does. An open menu that would go past the window's edge is moved in.
  function fitTop(t) {
    const file = t.querySelector("#scFileMenu"), room = S.id && !file.querySelector("small") ? file.appendChild(Object.assign(document.createElement("small"), {textContent: " changed"})) : null;
    const pop = S.menu ? t.querySelector(`#${S.menu}Pop`) : null;
    if (pop) pop.style.display = "none";   // (2005: past the window's edge, it made the bar smaller while it was open)
    const mids = () => [...t.children].filter(c => c.offsetWidth).map(c => c.offsetTop + c.offsetHeight / 2);
    for (let n = 0; n < 6; n++) {
      t.dataset.fit = n;
      const m = mids();
      if (Math.max(...m) - Math.min(...m) < 12 && t.scrollWidth <= t.clientWidth) break;
    }
    room?.remove();
    if (pop) { pop.style.display = ""; pop.style.translate = ""; }
    const b = pop?.getBoundingClientRect();
    // (2023) again when the text's size changes with Scene open, which makes the bar taller or shorter
    if (!t.sized) (t.sized = new ResizeObserver(() => { const now = getComputedStyle(document.documentElement).fontSize; if (t.isConnected && t.textAt !== now) { t.textAt = now; requestAnimationFrame(() => t.isConnected && fitTop(t)); } })).observe(t);   // (a frame later: at once, the browser calls it an error)
    t.textAt = getComputedStyle(document.documentElement).fontSize;
    if (b?.width) pop.style.translate = (b.left < 6 ? 6 - b.left : Math.min(0, innerWidth - 6 - b.right)) + "px";
  }
  function top() {
    const t = $("#scTop"); if (!t) return;
    const fid = t.contains(document.activeElement) ? document.activeElement.id : "";
    queueMicrotask(() => { if (fid && !t.contains(document.activeElement)) t.querySelector("#" + CSS.escape(fid))?.focus({preventScroll: true}); });
    const n = S.scene.sims.length + S.scene.items.length, qual = store.get("scQuality", "auto");
    const views = VIEWS.map(([k, nm, tip]) => mi(`data-sc-view="${k}"`, k === "fit" ? "Fit everyone in" : nm, tip)).join("") + mi(`data-sc-view="reset"`, "Starting view", "Back to the starting view (Home)")
      + mi(`data-sc-follow="1" aria-pressed="${!!S.follow}"`, S.follow ? "Stop following" : "Follow the selected Sim", "The camera stays on them as they move");
    const one = (ids, id, label, tip, extra = "") => ids ? mi2(`id="${id}"${extra}`, label, tip) : mi(`data-sc-do="${id}"${extra}`, label, tip), sep = `<div class="sc-mi-sep"></div>`;
    const file = (ids = true) => one(ids, "scSave", "Save scene", "Keep this scene to open again later (Ctrl+S)")
      + one(ids, "scSaveNew", "Save as a new scene", "Keep a copy under another name; this one stays", S.id ? "" : " disabled") + sep
      + one(ids, "scNewScene", "New scene", "An empty scene; this one is kept if it isn't saved")
      + one(ids, "scOpen", "Open or start a scene", "Open a saved scene, or start a new one") + sep
      + one(ids, "scVideos", "Videos…", "Put clips, pictures and music together into a video");
    const move = (ids = true) => one(ids, "scCopy", "Dance from a video…", "A dance or move, or a whole music video, onto your Sims")
      + one(ids, "scAnim", S.anim ? "Hide the timeline" : "Timeline", "Poses on a timeline, played back smoothly", ` aria-pressed="${S.anim}"`);
    const qName = k => QUALITY.find(x => x[0] === k)[1] + (k === "auto" ? ` (${QUALITY.find(x => x[0] === Q.auto)[1]} now)` : ""), title = esc(sceneTitle());
    t.innerHTML = `<h2 class="sr" id="scTitle">${title}</h2>`
      + `<div class="sc-grp sc-wide" role="group" aria-label="The scene">` + menu("scFileMenu", `<span class="sc-title">${title}</span>${S.dirty && S.id ? ` <small>changed</small>` : ""}`, "Save this scene, or open another", file()) + `</div>`
      + `<div class="sc-grp" role="group" aria-label="Who's in it">` + btn("scAddTop", "Add…", "Add a Sim, household, photo Sim, pet or furniture", ` data-sc-add="any"`)   // (8.37, item 25: a button of its own)
      + menu("scListMenu", `In the scene (${n})`, "The Sims and furniture in this scene", sceneList()) + `</div>`
      + `<div class="sc-grp" role="group" aria-label="Tools and view"><div class="sc-seg" role="group" aria-label="Tool">` + TOOLS.map(([k, nm, tip]) => `<button type="button" class="chip-btn${S.tool === k ? " on" : ""}" id="scTool-${k}" data-sc-tool="${k}" aria-pressed="${S.tool === k}" title="${esc(tip)}">${nm}</button>`).join("") + `</div>`
      + menu("scViewMenu", "View", "Look from the front, side or above, or fit everyone in", views, "sc-wide") + `<i class="sc-grpline" aria-hidden="true"></i>`
      + btn("scUndo", ic("undo"), "Undo the last change (Ctrl+Z)", ` aria-label="Undo"${S.done.length ? "" : " disabled"}`) + btn("scRedo", ic("redo"), "Redo what was undone (Ctrl+Y)", ` aria-label="Redo"${S.undone.length ? "" : " disabled"}`) + `</div>`
      + `<div class="sc-grp sc-wide" role="group" aria-label="Movement">` + menu("scMoveMenu", "Movement", "A dance from a video, and the timeline", move()) + `</div>`
      + `<span class="sc-gap"></span>`
      + btn("scPhoto", S.playing?.rec || S.playing?.record ? "Recording…" : "Save picture or video", "Save this picture or a video of it", S.playing?.rec || S.playing?.record ? " disabled" : "", "primary")
      + menu("scMoreMenu", ic("more_horizontal"), "Guide, keys, the game and quality",
          `<div class="sc-narrow"><div class="sc-mi-head">The scene</div>` + file(false) + `<div class="sc-mi-head">Movement</div>` + move(false) + `<div class="sc-mi-head">View</div>` + views + sep + `</div>`
          + mi2(`data-studio-guide="scene"`, "Guide", "How to do each thing in Scene")
          + mi2(`id="scKeys"`, "Keys and help", "Every key Scene understands, and what's new (?)") + sep
          + mi2(`id="scGameSong"`, "Put a song in the game…", "Your own song on one of the game's radio stations")
          + mi2(`id="scRecolour"`, "Make for the game…", "New colours of hair, clothes, furniture and make-up, with Undo")
          + mi2(`id="scMts"`, "Add from Mod The Sims…", "An item from a Mod The Sims page, checked, with Undo")
          + mi2(`id="scMade"`, "Tracker's changes…", "What the tracker put in the game, each with Undo") + sep
          + `<details class="sc-mi-fold"><summary class="sc-mi sc-mi2"><b>Quality: ${qName(qual)}</b><small>High, Balanced or Light</small></summary>` + QUALITY.map(([k, nm]) => mi(`data-sc-quality="${k}" aria-pressed="${qual === k}"`, (qual === k ? "✓ " : "") + (qual === k ? qName(k) : nm),
            {auto: "Steps down by itself if playing can't keep up", high: "The sharpest picture, with floor shadows", balanced: "A little softer, for slower graphics", light: "Plainest and quickest: no floor shadows"}[k])).join("") + `</details>`, "", ` aria-label="More"`)
      + `<button type="button" class="x sc-close" id="scClose" aria-label="Close" title="Close Scene; the scene is kept">×</button>`;
    fitTop(t);
  }
  // (Part 7) the In the scene menu: each Sim and piece, to select (Shift+click for several), hide or lock, and one
  // Add… for every kind of thing
  function sceneList() {
    const row = (ref, name, sub, hidden, locked, label) => `<li class="sc-item${S.sel.includes(ref) ? " on" : ""}${hidden ? " off" : ""}">`
      + `<button type="button" class="sc-pick" id="scList-${ref}" data-sc-pick="${ref}" aria-pressed="${S.sel.includes(ref)}"><b>${esc(name)}</b>${sub ? `<small>${esc(sub)}</small>` : ""}</button>`
      + `<button type="button" class="sc-ico" id="scHide-${ref}" data-sc-hide="${ref}" title="${hidden ? "Show" : "Hide"} ${esc(label)}" aria-label="${hidden ? "Show" : "Hide"} ${esc(label)}">${hidden ? "Show" : "Hide"}</button>`
      + `<button type="button" class="sc-ico" id="scLock-${ref}" data-sc-lock="${ref}" title="${locked ? "Unlock" : "Lock"} ${esc(label)}: then it can't be moved, posed or removed" aria-label="${locked ? "Unlock" : "Lock"} ${esc(label)}">${locked ? "Unlock" : "Lock"}</button></li>`;   // (8.35: the button says what it does);
    const sims = S.scene.sims.map((r, i) => {
      const a = act(i);
      const sub = loading(a) ? "Getting ready…" : a.err ? (a.sim ? "Couldn't be drawn" : r.hood && r.hood !== S.scene.hood ? `Not in ${hoodLabel(r.hood)}` : "Not in this neighbourhood") : [r.age ? `${r.age} (shown younger or older)` : a.sim?.age, r.seat ? "on furniture" : "", r.hood && r.hood !== S.scene.hood ? hoodLabel(r.hood) : ""].filter(Boolean).join(" · ");   // (0.22: another neighbourhood's Sim says which)
      return row("s" + i, r.name || "A Sim", sub, r.hidden, r.locked, r.name.split(" ")[0] || "this Sim");
    }).join("");
    const items = S.scene.items.map((r, k) => row("i" + k, r.label || r.key, S.items[k]?.err ? "Couldn't be drawn" : "", r.hidden, r.locked, (r.label || "piece").toLowerCase())).join("");
    return `<div class="sc-list-pop" id="scLeft"><div class="sc-mi-head">Sims</div>` + (sims ? `<ul class="sc-items">${sims}</ul>` : `<p class="hint sc-none">None yet</p>`)
      + `<div class="sc-mi-head">Furniture</div>` + (items ? `<ul class="sc-items">${items}</ul>` : `<p class="hint sc-none">None yet</p>`)
      + `<div class="sc-mi-sep"></div><button type="button" class="sc-mi sc-add" id="scAddAny" data-sc-add="any"><b>Add…</b><small>A Sim, a household, a photo Sim, a pet or furniture</small></button>`
      + `<p class="hint sc-none">Ctrl+click selects several.</p></div>`;
  }
  const sec = (id, title, body, open = true) => body ? `<details class="sc-sec" data-sc-fold="${id}"${(store.get("scFolds", {})[id] ?? open) ? " open" : ""}><summary class="sc-h">${title}</summary>${body}</details>` : "";
  // (0.23) a fold inside a tab (kept open or shut as the player left it), and the selected Sim's tabs
  const fold = (id, title, body, open = true) => body ? `<details class="sc-more" data-sc-fold="${id}"${(store.get("scFolds", {})[id] ?? open) ? " open" : ""}><summary>${title}</summary>${body}</details>` : "";
  function tabsHtml(list, head = "") {
    // (a tab holding one section of its own name shows it without the fold)
    const lone = b => { const m = /^<details class="sc-sec"[^>]*><summary class="sc-h">[^<]*<\/summary>/.exec(b); return m && b.endsWith("</details>") && b.split('class="sc-sec"').length === 2 ? b.slice(m[0].length, -10) : b; };
    const first = b => /<details class="sc-sec"[^>]* open>/.test(b) ? b : b.replace(/<details class="sc-sec" data-sc-fold="([\w-]+)">/, (all, id) => store.get("scFolds", {})[id] === undefined ? all.slice(0, -1) + " open>" : all);
    const have = list.filter(([, , body]) => body).map(([k, t, body]) => [k, t, first(lone(body))]);
    if (!have.length) return "";
    const on = have.some(([k]) => k === S.rtab) ? S.rtab : have[0][0];
    // (Part 7) the selection's name and its tabs on one row where there's room
    return `<div class="sc-panhead">${head}<div class="sc-tabs" role="tablist" aria-label="Settings">` + have.map(([k, t]) => `<button type="button" role="tab" class="sc-tab${k === on ? " on" : ""}" id="scTab-${k}" data-sc-tab="${k}" aria-selected="${k === on}" aria-controls="scTabP-${k}" tabindex="${k === on ? 0 : -1}">${t}</button>`).join("") + `</div></div>`
      + have.map(([k, , body]) => `<div class="sc-tabp" role="tabpanel" id="scTabP-${k}" aria-labelledby="scTab-${k}"${k === on ? "" : " hidden"}>${body}</div>`).join("");
  }
  // (0.25) a hint is one sentence; the rest folds under "More about this" (the Words rules)
  const hintMore = (first, more) => `<div class="hint sc-hintmore">${first} <details class="sc-moreabout"><summary>More about this</summary><p>${more}</p></details></div>`;
  const field = (label, control) => `<label class="sc-field"><span>${label}</span>${control}</label>`;
  // (0.46) what a Sim holds, and in which hand
  function holdHtml(a, r, dis) {
    if (!S.heldList?.length) { heldList().then(l => { if (l.length && S.open) sideAndTop(); }); return ""; }
    const h = heldOf(r), ways = h ? waysToHold(h.item) : [], way = ways.find(w => w[0] === h.way);
    return `<div class="sc-two">` + field("Holding", `<select id="scHold"${dis ? " disabled" : ""}><option value="">Nothing</option>`
        + S.heldList.map(([k, t]) => `<option value="${esc(k)}"${h?.item === k ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`)
      + (ways.length ? field("How", `<select id="scHoldWay" class="sc-longer"${dis ? " disabled" : ""}><option value="own"${way ? "" : " selected"}>With their arms as posed</option>${ways.map(([k, t]) => `<option value="${esc(k)}"${k === h.way ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`) : "")
      + (h && way?.[2] !== "b" ? field("In their", `<select id="scHoldHand"${dis ? " disabled" : ""}><option value="r"${h.hand === "r" ? " selected" : ""}>Right hand</option><option value="l"${h.hand === "l" ? " selected" : ""}>Left hand</option></select>`) : "")
      + `</div>` + holdPlayHtml(a, dis);
  }
  const turnSlider = (id, turn, label, dis) => field("Turn", `<input type="range" id="${id}" min="-180" max="180" step="5" value="${Math.round(((turn || 0) / deg + 540) % 360 - 180)}" aria-label="${esc(label)}"${dis ? " disabled" : ""}>`);
  async function mirrorPose(from) {
    const i = selSims()[0], a = act(i);
    if (!a?.sk) return;
    a.pins = null;
    await change(["s" + i], () => { M.mirror(a.sk, a.start0, from); limit(a); });
    posed(a); draw(); sideAndTop();
  }
  function savePoseDialog() {
    const a = act(selSims()[0]);
    if (!a?.sk) return;
    dialog("Save this pose", field("Name", `<input type="text" id="scPoseName" maxlength="80" value="">`)
      + hintMore("Saved poses fit any Sim of the same age group, in any scene.", "They're kept in the tracker's data folder.")
      + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="scPoseGo">Save pose</button></div>`, box => {
      const go = async () => {
        if (saveBusy(box)) return;   // (8.35: a double click saves once; a missing name said under the box)
        const name = box.querySelector("#scPoseName").value.trim();
        if (!name) return nameAsk(box, "#scPoseName", "pose");
        saveBusy(box, true);
        try {
          const round = x => x.map(c => Math.round(c * 1e5) / 1e5);
          await api("/api/studio/pose", {pose: {name, bones: a.sk.names, pose: {q: a.sk.q.map(round), t: a.sk.t.map(round)}}});
          savedPoses = null; closeDialog(); toast("Saved"); sideAndTop();
        } catch (e) { toast(couldnt("save the pose", e.message), true); }
        saveBusy(box, false);
      };
      box.querySelector("#scPoseGo").onclick = go;
      box.querySelector("#scPoseName").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); go(); } };
    });
  }
  function posesDialog() {
    const list = savedPoses || [], a = selSims().length === 1 ? act(selSims()[0]) : null, sig = a?.sk?.names.join();
    const can = p => sig && p.bones.join() === sig && !a.busy && !a.rec.locked && !S.playing;
    const whyNot = p => p.bones.join() !== sig ? "Made for Sims of another age group" : S.playing ? "Stop what's playing first" : a.rec.locked ? `${who(selSims()[0])} is locked` : "Wait until they're ready";
    // (Part 7, problem 10) each pose that fits the selected Sim can be used from here too
    dialog("Saved poses", list.length ? `<ul class="sc-list">` + list.map(p => `<li class="sc-row"><div><b>${esc(p.name)}</b><small>${p.bones.length} joints${sig && !can(p) && p.bones.join() !== sig ? " · for another age" : ""}</small></div>`
        + (sig ? `<button type="button" class="btn small primary" data-sc-pose-use="${p.id}"${can(p) ? "" : " disabled"} title="${esc(can(p) ? "Pose " + who(selSims()[0]) + " like this" : whyNot(p))}">Use</button>` : "")
        + `<button type="button" class="btn small sq" data-sc-pose-del="${p.id}" aria-label="Delete ${esc(p.name)}" title="Delete this saved pose">✕</button></li>`).join("") + `</ul>`
      : `<p class="hint">No saved poses yet.</p>`, box => {
      box.querySelectorAll("[data-sc-pose-use]").forEach(b => b.onclick = async () => {
        const i = selSims()[0], p2 = (savedPoses || []).find(x => x.id === b.dataset.scPoseUse);
        if (!p2 || !act(i)?.sk || !can(p2)) return;
        closeDialog();
        await usePose(i, p2);
      });
      box.querySelectorAll("[data-sc-pose-del]").forEach(b => b.onclick = async () => {
        try {
          const r = await api("/api/studio/pose/delete", {id: b.dataset.scPoseDel});
          savedPoses = (savedPoses || []).filter(p => p.id !== b.dataset.scPoseDel);
          posesDialog(); sideAndTop();
          toast("Pose deleted", false, 8000, {action: {label: "Undo", run: () => api("/api/studio/pose", {pose: {name: r.pose.name, bones: r.pose.bones, pose: r.pose.pose}})
            .then(() => { savedPoses = null; sideAndTop(); }).catch(e => toast(couldnt("put it back", e.message), true))}});
        } catch (e) { toast(couldnt("delete the pose", e.message), true); }
      });
    });
  }
  // (0.21) the chosen joint's sliders, whichever points are shown: bend, side to side and twist (swing and twist about
  // the bone, so each moves on its own), in degrees from the body pose's start, with a number box each
  function jointHtml(a, dis) {
    const n = S.joint, i = n && a.sk?.at[n];
    if (i === undefined || i === null || !a.start0 || !jointsOf(a).some(([b]) => b === n))
      return `<p class="hint">${S.tool === "pose" ? "Click a part of the body to turn it with rings and sliders." : "Choose Pose, then click a part of the body to turn it."}</p>`;
    const pet = isPet(a), lim = pet ? null : M.limitOf(n), free = S.scene.free || pet, v = jointValues(a), L = jointLabels(n);   // (pets: no limits, ours are for people)
    const name = (pet ? PET_JOINT_NAME : JOINTS_BY_NAME)[n] || n;
    const sl = (k, label, lo, hi) => {
      const val = Math.max(lo, Math.min(hi, Math.round(v[k]))), id = "scJt" + k;
      return `<div class="field sc-jrow"><label for="${id}">${label}</label><span class="sc-jpair"><input type="range" id="${id}" min="${lo}" max="${hi}" step="1" value="${val}" data-sc-joint="${k}"${dis ? " disabled" : ""} title="Double-click to put it back">`
        + `<input type="number" class="sc-jnum" id="scJn${k}" min="${lo}" max="${hi}" step="1" value="${val}" data-sc-joint="${k}"${dis ? " disabled" : ""} aria-label="${esc(name)}: ${label} in degrees"></span></div>`;
    };
    const r = free ? 180 : (lim ? lim[0] : 90), tw = free ? 180 : (lim ? lim[1] : 90);
    const rows = lim?.hinge ? sl(0, "Bend", free ? -180 : lim.hinge[0], free ? 180 : lim.hinge[1]) : sl(0, L[0], -r, r) + sl(1, L[1], -r, r) + sl(2, L[2], -tw, tw);
    const side = /^[lr]_/.test(n) && a.sk.at[(n[0] === "l" ? "r" : "l") + n.slice(1)] !== undefined;
    return `<div class="sc-jointbox"><p class="sc-joint"><b>${esc(name)}</b></p>` + rows
      + `<div class="sc-tools"><button type="button" class="btn small" id="scJointReset" title="Put this joint back as the body pose has it (R)"${dis ? " disabled" : ""}>Reset joint</button>`
      + (side ? `<button type="button" class="btn small" id="scJointMirror" title="Turn the same joint on the other side the same way"${dis ? " disabled" : ""}>Same on the other side</button>` : "")
      + (lim?.hinge ? "" : `<button type="button" class="btn small" id="scRings" title="Rings in the joint's own directions, or the screen's (Q)">${ringsOwn() ? "Rings: the joint's own" : "Rings: the screen's"}</button>`)
      + `</div>` + (S.tool === "pose" ? `<p class="hint">${lim?.hinge ? "Drag the ring to bend it" : "Drag a ring, or the ball inside to turn it any way"}; Shift snaps to 15°.</p>` : "") + `</div>`;
  }
  // whether the Sim would topple: their middle (an average of their main joints) outside their feet, standing only
  function balanceHint(a) {
    // (Part 7, round 2: not for a baby, who lies or is held, or a pose sitting or lying on the floor)
    if (!a.sk || isPet(a) || ageCode(a) === 5 || a.rec.seat || /^(o-|c-|u-)/.test(a.rec.stance || "") || poseRest(a.sk) !== "stand") return "";
    const W = M.world(a.sk), at = b => W[a.sk.at[b]]?.t;
    const lf = at("l_foot"), rf = at("r_foot"), mid = ["pelvis", "spine1", "spine2", "neck", "head"].map(at).filter(Boolean);
    if (!lf || !rf || !mid.length) return "";
    const m = [0, 1].map(k => mid.reduce((s2, p) => s2 + p[k], 0) / mid.length);
    const x0 = Math.min(lf[0], rf[0]) - 0.12, x1 = Math.max(lf[0], rf[0]) + 0.12, y0 = Math.min(lf[1], rf[1]) - 0.1, y1 = Math.max(lf[1], rf[1]) + 0.16;
    return m[0] < x0 || m[0] > x1 || m[1] < y0 || m[1] > y1 ? "Their weight is outside their feet: standing like this, they'd fall over." : "";
  }
  // saved poses that fit this Sim's skeleton (the same bones: the same age group)
  let savedPoses = null;
  async function usePose(i, p2) {
    const a = act(i);
    if (!a?.sk || p2.bones.join() !== a.sk.names.join()) return;
    a.pins = null;
    await change(["s" + i], () => { a.sk.q = p2.pose.q.map(x => x.slice()); a.sk.t = p2.pose.t.map(x => x.slice()); delete a.sk.shut; limit(a); });
    express(a);
    posed(a); draw(); sideAndTop();
  }
  function posesHtml(a, dis) {
    if (!a.sk) return "";
    if (savedPoses === null) { savedPoses = []; api("/api/studio/poses").then(r => { savedPoses = r.poses || []; if (r.error) { S.err = couldnt("read the saved poses", r.error); } if (S.open) sideAndTop(); }).catch(() => { savedPoses = null; }); }
    const sig = a.sk.names.join(), fit = savedPoses.filter(p => p.bones.join() === sig);
    return field("Saved poses", `<select id="scPoseUse"${dis ? " disabled" : ""}><option value="">${fit.length ? "Choose a saved pose…" : "None saved for this age yet"}</option>`
      + fit.map(p => `<option value="${p.id}"${p.id === a.poseUsed ? " selected" : ""}>${esc(p.name)}</option>`).join("") + `</select>`)
      + `<div class="sc-tools"><button type="button" class="btn small" id="scPoseSave"${dis ? " disabled" : ""}>Save this pose…</button>`
      + (savedPoses.length ? `<button type="button" class="btn small" id="scPoseList">Saved poses…</button>` : "") + `</div>`;
  }
  // (step 4) several Sims arranged: in a row, two rows, a half circle, or a family portrait (tallest at the back,
  // shortest in front, from the middle out), round where they stand now, all facing the camera
  // (G3) Sims who have died, drawn as ghosts in the game's colour for how they died (The Sims Wiki's list for The Sims 2;
  // the shades are ours). The game keeps the cause on the Sim's grave, which the tracker doesn't read, so it's chosen
  // here, old age (white) first.
  const GHOSTS = [["oldage", "Old age", "#eef4ff"], ["drowning", "Drowning", "#3d7bff"], ["fire", "Fire", "#ff4636"],
    ["electrocution", "Electrocution", "#ffe640"], ["starvation", "Starvation", "#a8d2ff"], ["fright", "Fright", "#ff8ccf"],
    ["illness", "Illness", "#46ff66"], ["satellite", "Satellite", "#ff982c"], ["flies", "Flies", "#a062ff"],
    ["cowplant", "Cowplant", "#b6e448"], ["sunlight", "Sunlight (vampire)", "#a8d2ff"], ["rally", "Rally forth", "#ffc838"],
    ["hail", "Hail", "#ff38cc"], ["wishingwell", "Wishing well", "#eef4ff"], ["murphybed", "Murphy bed", "#a8d2ff"]];
  const ghostRgb = key => { const g = GHOSTS.find(x => x[0] === key); if (!g) return null; const h = parseInt(g[2].slice(1), 16); return [(h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255]; };
  const ghostOfActor = a => a?.sim?.dead && a.rec.ghost ? ghostRgb(a.rec.ghost) : null;
  const ghostAt = k => ghostOfActor(S.actors.find(x => x.slot === k));
  const LAYOUTS = [["row", "In a row"], ["rows", "Two rows"], ["arc", "Half circle"], ["family", "Rows by height"]];
  // (step 4, E6) ready-made group poses: a layout and a body pose for each Sim, from the game's own Create-a-Sim
  // idles and camera poses (face3d.STANCES), the first one each Sim's age has. A wedding puts a married couple
  // (or the first two chosen) in the middle in one of the game's couple portrait poses, the guests behind them.
  const GROUP_POSES = [["portrait", "Family portrait", "family", {back: ["neat", "nice", "photo1", "stand"], front: ["nice", "photo3", "neat", "stand"]}],
    ["wedding", "Wedding", "wedding", {back: ["nice", "neat", "photo2", "stand"], front: ["nice", "photo2", "stand"]}],
    ["team", "Team photo", "rows", {back: ["serious", "neat", "photo4", "stand"], front: ["thumbsup", "tadah", "photo6", "stand"]}],
    ["party", "Party", "arc", {back: ["waving", "tadah", "thumbsup", "photo5", "photo2", "stand"]}]];
  const GROUP_TIPS = {portrait: "Tallest at the back, everyone standing neatly", wedding: "The couple in the middle, guests behind",
    team: "Two rows: serious at the back, thumbs up in front", party: "A half circle, waving and cheering"};
  // a Sim already in the body pose chosen isn't fetched again: back to its start, as the rest of the group is
  const startAgain = i => { const a = act(i); if (a?.start && a.loaded === loadKey(a.rec)) a.sk = M.skeleton(a.start); };
  async function arrange(kind, poses = null) {
    const si = selSims().filter(i => !simRec(i).locked);
    if (si.length < 2) return;
    const height = i => { const a = act(i), h = a.sk && a.slot !== undefined && worldOf(a, "head"); return h ? h[2] : 1.6; };
    const mid = [0, 1].map(k => si.reduce((t, i) => t + [simRec(i).place.x, simRec(i).place.y][k], 0) / si.length);
    const face = -cam().yaw, c = Math.cos(face), sn = Math.sin(face), gap = 0.62;
    // places worked out facing +y (towards the starting camera), then turned to face the camera as it is now
    const out = new Map(), row = new Map();
    const lineUp = (list, y, off = 0, which = "front") => list.forEach((i, k) => { out.set(i, [(list.length - 1) * gap / 2 - k * gap + off, y]); row.set(i, which); });
    const fromMiddle = list => { const o = []; list.forEach((i, k) => { if (k % 2) o.push(i); else o.unshift(i); }); return o; };
    let pair = null, couple = "";
    if (kind === "row") lineUp(si, 0);
    else if (kind === "wedding") {
      const wed = (a, b) => (simRec(a).age || simRec(b).age) ? false
        : hoodOf(simRec(a)) === hoodOf(simRec(b)) && (whoOf(simRec(a).guid, hoodOf(simRec(a)))?.tree?.spouses || []).includes(simRec(b).guid);
      pair = si.flatMap((a, k) => si.slice(k + 1).map(b => [a, b])).find(([a, b]) => wed(a, b)) || si.slice(0, 2);
      const guests = si.filter(i => !pair.includes(i));
      couple = ["armonshoulder", "armbehindback", "kisscheek"].find(k => couplesFor(act(pair[0]), act(pair[1])).some(p => p[0] === k));
      // (the guests' faces between the couple's heads: half a place along when one would stand right behind. A
      // couple's heads are close together, so no guest stands between them; the line is moved onto their heads'
      // middle once the couple pose is on, below)
      lineUp(pair, 0); lineUp(fromMiddle([...guests].sort((a, b) => height(b) - height(a))), -0.6, (guests.length % 2) === (couple ? 1 : 0) ? gap / 2 : 0, "back");
    } else if (kind === "rows" || kind === "family") {
      const byH = kind === "family" ? [...si].sort((a, b) => height(b) - height(a)) : si;
      const back = byH.slice(0, Math.ceil(byH.length / 2)), front = byH.slice(back.length);
      // (the back row half a place along when the rows are the same length, so its faces show between the front's)
      const off = back.length === front.length ? gap / 2 : 0;
      lineUp(kind === "family" ? fromMiddle(back) : back, -0.55, off, "back"); lineUp(kind === "family" ? fromMiddle(front) : front, 0);
    } else {
      const r = Math.max(1.1, si.length * 0.32), span = Math.min(Math.PI * 0.8, si.length * 0.45);
      si.forEach((i, k) => { const t = si.length > 1 ? -span / 2 + span * k / (si.length - 1) : 0; out.set(i, [-r * Math.sin(t), r * (1 - Math.cos(t)) - r * 0.3]); row.set(i, "back"); });
    }
    const parts = si.map(i => "s" + i).concat(["bg"]);
    await change(parts, async () => {
      let n = 0;
      for (const [i, [x, y]] of out) {
        const r = simRec(i);
        const sat = !!r.seat;   // (a pose on furniture ends with the seat: they stand in the line-up)
        r.seat = null; if (/^(o-|c-)/.test(r.stance || "") || (sat && /^u-/.test(r.stance || ""))) { r.stance = ""; r.with = ""; act(i).pending = null; }
        Object.assign(r.place, {x: mid[0] + c * x - sn * y, y: mid[1] + sn * x + c * y, turn: face});
        if (!poses) continue;
        // each Sim the first pose on the list their age has, taking turns along a row so a group isn't all alike
        const list = (poses[row.get(i)] || poses.back).filter(k => k === "stand" || act(i).stage?.stances?.includes(k));
        const k = list.length > 2 ? list[n++ % (list.length - 1)] : list[0];
        if (k !== undefined) { r.stance = k === "stand" ? "" : k; r.with = ""; r.pose = null; act(i).pending = null; startAgain(i); }
      }
      // (a couple pose broken up here no longer counts as the scene's couple)
      if (!couple && S.scene.couple && !S.scene.sims.some(r => /^c-/.test(r.stance || ""))) S.scene.couple = "";
      if (couple) {
        const [i, j] = pair, a = simRec(i), b = simRec(j);
        S.scene.couple = couple;
        a.stance = `c-${couple}-a`; b.stance = `c-${couple}-b`; a.with = b.guid; b.with = a.guid; a.pose = b.pose = null;
        // (1.04) the couple on the game's marks either side of the middle, the second Sim on the first one's left
        const mx = (a.place.x + b.place.x) / 2, my = (a.place.y + b.place.y) / 2, ct = Math.cos(face), st = Math.sin(face);
        Object.assign(a.place, {x: mx + ct * GAP / 2, y: my + st * GAP / 2, turn: face});
        Object.assign(b.place, {x: mx - ct * GAP / 2, y: my - st * GAP / 2, turn: face});
        delete a.oneSpot; delete b.oneSpot;
        act(i).pending = act(j).pending = null; startAgain(i); startAgain(j);
        // (1.06 review) each half stands as made (1.04), so the couple's heads aren't either side of their middle
        // (measured for the arm on the shoulder: 0.26 m and 0.02 m to the first one's side, 0.28 m apart), and a lone
        // guest half a place along stood behind the first one's head: the guests are lined up on the middle of the
        // two heads once the couple pose is on, in the same step (one guest then 0.17 m clear of the nearer head)
        const guests = si.filter(k => k !== i && k !== j);
        if (guests.length) {
          await refresh();
          const ha = S.open && act(i) && worldOf(act(i), "head"), hb = S.open && act(j) && worldOf(act(j), "head");
          const alongOf = w => (w[0] - mid[0]) * c + (w[1] - mid[1]) * sn;
          if (ha && hb) for (const g of guests) {   // (each by their own head: a pose can lean it 0.1 m to one side)
            const r = simRec(g), hg = r && act(g) && worldOf(act(g), "head"), want = out.get(g)?.[0];
            if (!hg || want === undefined) continue;
            const by = (alongOf(ha) + alongOf(hb)) / 2 + want - alongOf(hg);
            if (Math.abs(by) < 0.6) { r.place.x += c * by; r.place.y += sn * by; }
          }
        }
      }
    });
    await refresh();
    si.forEach(i => posed(act(i))); draw();
    if (couple || poses) sideAndTop();
  }
  // several Sims selected: arranged round where they stand, and group poses (Together's Arrange them fold)
  const groupHtml = (si, open = true) => fold("group", "Arrange them", `<div class="sc-seg" role="group" aria-label="Arrange them">${LAYOUTS.map(([k, t]) => `<button type="button" class="chip-btn" id="scLay-${k}" data-sc-layout="${k}"${S.playing ? " disabled" : ""}>${t}</button>`).join("")}</div>`
    + `<div class="sc-seg" role="group" aria-label="Group poses">${GROUP_POSES.map(([k, t]) => `<button type="button" class="chip-btn" id="scGrp-${k}" data-sc-group="${k}" title="${GROUP_TIPS[k]}"${S.playing ? " disabled" : ""}>${t}</button>`).join("")}</div>`
    + `<div class="sc-tools"><button type="button" class="btn small" id="scAllLook"${S.playing ? " disabled" : ""}>Everyone looks at the camera</button></div>`
    + `<p class="hint">Arranged round where they stand now, facing the camera; group poses choose body poses too, and locked Sims stay put.</p>`, open);
  // the first one's pose onto the others (the bones they share)
  const copyHtml = si => fold("copypose", "Copy a pose between them", `<div class="sc-tools sc-copy"><button type="button" class="btn small" id="scCopyPose" title="The same pose for ${esc(si.slice(1).map(who).join(", "))}"${S.playing ? " disabled" : ""}>Copy ${esc(who(si[0]))}'s pose to the others</button></div>`
    + `<p class="hint">The first one selected is copied; select them in another order to change who.</p>`, false);
  const lookSel = (r, dis) => `<select id="scLook"${dis ? " disabled" : ""}><option value="">Ahead, as posed</option><option value="camera"${r.look === "camera" ? " selected" : ""}>The camera</option>`
    + S.scene.sims.map((x, j) => [x, j]).filter(([x]) => x.guid !== r.guid).map(([x, j]) => `<option value="${esc(x.guid)}"${r.look === x.guid ? " selected" : ""}>${esc(x.kid ? x.name || who(j) : who(j))}</option>`).join("")
    + (list => list.length ? `<optgroup label="Things">${list.map(([k, t]) => `<option value="${esc(k)}"${r.look === k ? " selected" : ""}>${esc(t)}</option>`).join("")}</optgroup>` : "")(lookThings(r)) + `</select>`;
  const andList = list => list.length < 3 ? list.join(" and ") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`;
  // (Part 7) the pieces On furniture can add and put a Sim on at once: a baby's crib; a sofa, bed or chair for the rest
  const ADD_SEATS = [["crib", "A crib", "crib"], ["sofa", "A sofa", "sit"], ["doublebed", "A double bed", "bed"], ["armchair", "An armchair", "sit"]];
  // (Part 7) Setting: one list for a plain colour, a picture, the player's own, a lot's picture, a room, and the
  // neighbourhood's lots (each used at once: in front of the buildings, as built, with the things on it)
  const PLAIN = ["dark", "light", "white"];
  // (read once a visit; a failure isn't kept as "no lots": it says why, with Try again, and A lot, choosing where and
  // turn… still reads them for itself)
  function lotList(again = false) {
    const h = S.scene.hood;
    if (S.lotList?.hood !== h || again) {
      const mine = S.lotList = {hood: h, lots: null, err: ""};
      api(`/api/studio/lots.json?hood=${encodeURIComponent(h)}`).then(r => { if (!Array.isArray(r?.lots)) throw new Error(r?.error || ""); mine.lots = r.lots; })
        .catch(e => { mine.err = why(e); })
        .finally(() => { if (S.open && S.lotList === mine) right(); });
    }
    return S.lotList.lots;
  }
  function settingNow() {
    const bg = S.scene.backdrop || "dark";
    return S.scene.lot?.made ? "made" : S.scene.lot ? "lot:" + S.scene.lot.id : S.scene.room ? "room" : bg.startsWith("pic:") ? "own" : bg.startsWith("lot:") ? "lotpic" : PLAIN.includes(bg) ? "plain" : "picture";
  }
  function sceneTabHtml() {
    const bg = S.scene.backdrop || "dark", booth = (S.extras || []).find(x => x.key === "photobooth"), now = settingNow(), lots = lotList();
    const pics = F3D_BACKDROPS.filter(([k]) => !PLAIN.includes(k)).concat(booth || bg === "photobooth" ? [["photobooth", "Photo booth backdrop"]] : []);
    const o = (v, t) => `<option value="${esc(v)}"${v === now ? " selected" : ""}>${esc(t)}</option>`;
    const hoodName = hoodLabel(S.scene.hood);
    const lotErr = S.lotList?.err || "";
    const lotsHere = lots?.some(l => "lot:" + l.id === now) || now === "made" ? lots : lots && S.scene.lot ? [...lots, {id: S.scene.lot.id, name: S.scene.lot.name || "A lot"}] : lots;
    // (8.37, item 32) the list holds only settings used at once; the ones that open a chooser are buttons under it, so
    // arrowing through the list never opens one
    const setting = `<select id="scSetting">` + o("plain", "A plain colour") + o("picture", "A picture: sky, garden, living room…")
      + (now === "own" ? o("own", "Your own picture") : "")
      + (now === "lotpic" ? o("lotpic", "A lot's picture") : "")
      + (now === "made" ? o("made", `${S.scene.lot.name} · from the Lot maker`) : "")
      + (now === "room" ? o("room", "A room with the game's floors and walls") : "")
      + (lotsHere === null ? `<optgroup label="Lots in ${esc(hoodName)}">${S.scene.lot && now !== "made" ? o(now, S.scene.lot.name || "A lot") : ""}${lotErr ? "" : `<option value="" disabled>Reading the lots…</option>`}</optgroup>`
        : lotsHere.length ? `<optgroup label="Lots in ${esc(hoodName)}">${lotsHere.map(l => o("lot:" + l.id, `${l.name}${l.kind ? " · " + l.kind : ""}${l.size ? " · " + l.size : ""}`)).join("")}</optgroup>` : "")
      + `</select>`;
    const sb = (v, t) => `<button type="button" class="btn small" data-sc-setting="${v}">${t}</button>`;
    const chooseRow = `<div class="sc-tools sc-setbtns" role="group" aria-label="Other settings">` + sb("+pic", now === "own" ? "Another picture of your own…" : "Your own picture…")
      + sb("+album", "A photo from the Album…") + sb("+lotpic", "A lot's picture…")
      + (now === "room" ? "" : sb("+room", "A room with the game's floors and walls…")) + sb("+lots", "A lot, choosing where and which way round…") + `</div>`;
    const colour = now === "plain" ? field("Colour", `<select id="scBg">${F3D_BACKDROPS.filter(([k]) => PLAIN.includes(k)).map(([k, t]) => `<option value="${k}"${k === bg ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      : now === "picture" ? field("Picture", `<select id="scBg">${pics.map(([k, t]) => `<option value="${k}"${k === bg ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      : now === "own" || now === "lotpic" ? `<div class="sc-tools"><button type="button" class="btn small" id="${now === "own" ? "scPicAgain" : "scLotPicAgain"}">Choose another…</button></div>`
      : field(S.scene.lot ? "Sky behind the lot" : "Behind the room", `<select id="scBg">${F3D_BACKDROPS.map(([k, t]) => `<option value="${k}"${k === bg ? " selected" : ""}>${t}</option>`).join("")}${booth || bg === "photobooth" ? `<option value="photobooth"${bg === "photobooth" ? " selected" : ""}>Photo booth backdrop</option>` : ""}${isPicture(bg) ? `<option value="${esc(bg)}" selected>${bg.startsWith("lot:") ? "A lot's picture" : "Your own picture"}</option>` : ""}</select>`);
    return `<div class="sc-sec">` + field("Setting", setting)
      + chooseRow
      + (lotErr ? `<p class="hint sc-err" role="alert">Couldn't list the lots: ${esc(lotErr)}. <button type="button" class="btn link small" id="scLotsAgain">Try again</button></p>` : "")
      + colour
      + (now === "room" ? `<div class="sc-tools"><button type="button" class="btn small" id="scRoom">Change the room…</button></div>` : "")
      + (!booth && S.extras && now === "picture" ? `<p class="hint">Nightlife adds the photo booth backdrop.</p>` : "")
      + `<input type="file" id="scPicFile" accept="image/png, image/jpeg, image/webp, image/gif, image/bmp" hidden>`
      + field("Light", `<select id="scLight">${LIGHTS.map(([k, t]) => `<option value="${k}"${k === (S.scene.light || "") ? " selected" : ""}>${t}</option>`).join("")}${S.scene.lighttrack ? `<option value="copied"${S.scene.light === "copied" ? " selected" : ""}>Copied from the video or photo</option>` : ""}</select>`)
      + field("Weather", `<select id="scWeather" title="Rain or snow falling, and snow lying on a lot">${WEATHER.map(([k, t]) => `<option value="${k}"${k === (S.scene.weather || "") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + `<label class="sc-check"><input type="checkbox" id="scShadows"${S.scene.noshadows ? "" : " checked"}> Shadows on the floor</label>`
      + `<div id="scGameLine">${gameLine()}</div>`
      + (S.scene.light && S.scene.light !== "game" ? `<p class="hint">Studio's own lighting, not the game's; it stays with the camera, as the game's portrait lights do.</p>` : "")
      + field("Frame", `<select id="scGuide">${GUIDES.map(([k, t]) => `<option value="${k}"${k === (S.scene.guide || "") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + `<label class="sc-check"><input type="checkbox" id="scGrid"${S.scene.grid ? " checked" : ""}> Rule-of-thirds grid</label>`
      + (S.scene.guide ? `<p class="hint">Save picture saves what's inside the frame.</p>` : "") + `</div>`
      + lotHtml()
      + fold("music", "Music", musicHtml(), !!S.scene.music)
      + fold("captions", "Captions and bubbles", captionsHtml(), false)
      + fold("fx", "Camera effects", effectsHtml(), false);
  }
  async function setSetting(v, sel) {
    const now = settingNow();
    const back = () => { if (sel) sel.value = now; };
    if (v === "+pic") { back(); return $("#scPicFile").click(); }
    if (v === "+album") { back(); return albumDialog(); }
    if (v === "+lotpic") { back(); return lotDialog(); }
    if (v === "+room") { back(); return roomDialog(); }
    if (v === "+lots") { back(); return lotSceneDialog(); }
    if (v.startsWith("lot:")) {
      const id = +v.slice(4), l = (S.lotList?.lots || []).find(x => x.id === id);
      if (S.scene.lot?.id === id) return;
      return useLot({id, name: (l?.name || "").slice(0, 120), where: "front", turn: 0, things: true});
    }
    if (v === now || !v) return back();
    // a plain colour or a picture: the room or lot goes (one step of Undo)
    const last = store.get("f3dBackdrop", "dark");
    const want = v === "plain" ? (PLAIN.includes(last) ? last : "dark") : v === "picture" ? (F3D_BACKDROPS.some(b => b[0] === last) && !PLAIN.includes(last) ? last : "sky") : S.scene.backdrop;
    await change(["bg"], async () => { S.scene.backdrop = want; S.scene.room = null; S.scene.lot = null; await loadRoom(); });
    render();
  }
  // a lot used for the scene (from Setting, the lot's controls or the box with where and turn); one that can't be
  // drawn isn't kept
  async function useLot(lot) {
    await change(["bg"], async () => {
      const was = S.scene.lot, wasRoom = S.scene.room;   // (what's kept for the same lot again is the caller's: the box with where and turn keeps the floor, walls and things taken off; a new Where starts on the ground)
      S.scene.lot = lot;
      if (lot) S.scene.room = null;   // (a lot or a room, not both)
      busy(lot ? "Reading the lot" : "");
      try { await loadRoom(true); } finally { busy(""); }
      if (lot && !S.room) { const said = S.err; S.scene.lot = was; S.scene.room = wasRoom; await loadRoom(); S.err ||= said; }   // (2283: why it went back, which drawing the lot before took away)
    });
    render(); fit();
  }
  // (Part 7) a selection's tabs, Scene first; the first of the rest opens when the selection changes, unless the tab
  // open fits the new selection too
  function chooseTab(have) {
    const keys = have.filter(([, , b]) => b).map(([k]) => k), sig = S.sel.join() + "|" + (S.lotSel ?? "");
    if (keys.length < 2) { S.tabSig = sig; return; }   // (only Scene: the tab chosen before is kept for the next selection)
    if (S.tabSig !== sig) { S.tabSig = sig; if (S.rtab === "scene" || !keys.includes(S.rtab)) S.rtab = keys[1] || "scene"; }
    else if (!keys.includes(S.rtab)) S.rtab = keys[1] || keys[0];
  }
  function right() {
    const el = $("#scRight"); if (!el) return;
    const si = selSims(), ii = selItems(), playing = !!S.playing;
    if (dlgSide && !(si.length === 1 && !ii.length && simRec(si[0])?.guid === dlgSide.who)) closeDialog();   // (E12)
    const err = S.err || S.actors.map(a => a.err).find(Boolean) || S.items.map(it => it.err).find(Boolean);
    let head = "";
    const tabs = [["scene", "Scene", sceneTabHtml()]];
    if (si.length === 1 && !ii.length) {
      const i = si[0], a = act(i), r = simRec(i), dis = a.busy || playing || r.locked;
      const uses = usesOf(a), standUses = uses.filter(u => !u[2]);
      // (Studio's "Relaxing in bed" has the hands resting; the photo studio's own has them straight out)
      const taken = (k, sl) => S.scene.sims.some((x, j) => j !== i && !x.hidden && x.seat?.item === k && (sl === null || x.seat.slot === sl || ALONG.has(x.stance)));   // (1403)
      const own = (isKid(a) ? [] : a.stage?.object_poses || []).filter(p => !(p[0] === "o-relax" && r.stance !== "o-relax" && uses.some(u => u[0] === "u-relax")));
      const seats = S.items.flatMap((it, k) => [...own, ...uses].filter(p => p[2] && p[2] === it.use && (!it.rec.hidden || r.seat?.item === k))
        .flatMap(([pk, pt]) => ALONG.has(pk)   // (lying along a sofa: once, from its middle seat; not on an armchair)
          ? (["sofa", "loveseat"].includes(it.key) && it.slots.length ? [[`${k}|${pk}|${Math.floor((it.slots.length - 1) / 2)}`, pt, k, taken(k, null)]] : [])
          : it.slots.map((_, sl) => [`${k}|${pk}|${sl}`, `${pt}${it.slots.length > 1 ? ` (${it.use === "bed" ? (sl ? "right side" : "left side") : "seat " + (sl + 1)})` : ""}`, k, taken(k, sl)])));
      // (Part 7) a piece to add and put them on in one step, in the first way they can use it: a crib for a baby
      const firstUse = use => [...own, ...uses].find(p => p[2] === use && !ALONG.has(p[0]));
      const adds = a.stage && !isPet(a) ? ADD_SEATS.filter(([k, , use]) => (ageCode(a) === 5) === (k === "crib") && firstUse(use)).map(([k, t, use]) => [`+add|${k}|${firstUse(use)[0]}`, t])
        .concat((uses.adds || []).filter(([, , use]) => firstUse(use)).map(([m, t, use]) => [`+add|plant|${firstUse(use)[0]}|${m}`, t])) : [];   // (E8: an easel, a piano and the like)
      // (Part 7, round 2) a baby's crib in each of the game's styles, as the crib's Style list has them (three with
      // every pack); the sofa, bed and armchair have 22 to 48 styles each, so they're added plain, to change in Style
      const cribs = adds.length && ageCode(a) === 5 ? styleList("crib") : null;
      const onLot = lotSeats(i).slice(0, 8);   // (E6: the lot's own, nearest first)
      const addGroups = cribs?.length > 1 ? [["Add a crib and lay them in it", cribs.map(([m, t], n) => [`${adds[0][0]}|${n ? m : ""}`, t])]]
        : adds.length ? [["Add one and put them on it", adds]] : [];
      // (Part 7) the game's camera poses and the rest of the old Poses list, as body poses (each a held moment)
      const mv = isPet(a) || isKid(a) ? null : movesOf(a), camPoses = (Array.isArray(mv) ? mv : []).filter(x => x[1] === "poses" && !(a.stage.stances || []).includes(SAME_POSE[x[0]]));
      const camGroups = [...new Set(camPoses.map(x => x[2]))], camNow = camPoseNow(a);
      // (0.23) the Pose tab: body pose and hands, the chosen joint, Turn; the rest folded underneath
      const tPose = a.stage ? (r.locked ? `<p class="hint">Locked: unlock them under In the scene to move or pose them.</p>` : "")
          // (round 2: Body pose and Hands one above the other, as side by side the column clipped their choices)
          + `<div class="sc-two one">` + (a.stage.stances?.length > 1 ? field("Body pose", `<select id="scStance"${dis ? " disabled" : ""}>`
            + (camNow ? "" : /^c-/.test(r.stance) ? `<option value="" selected>Couple pose</option>` : r.seat ? `<option value="" selected>On furniture</option>` : "")
            + a.stage.stances.map(k => `<option value="${esc(k)}"${!camNow && !/^c-/.test(r.stance) && !r.seat && k === (r.stance || "stand") ? " selected" : ""}>${esc((ageCode(a) === 5 && BABY_POSES[k]) || F3D_STANCES[k] || k)}</option>`).join("")
            + standUses.map(([k, t]) => `<option value="${esc(k)}"${!camNow && !r.seat && k === r.stance ? " selected" : ""}>${esc(t)}</option>`).join("")
            + camGroups.map(g => `<optgroup label="${esc(g)}">${camPoses.filter(x => x[2] === g).map(x => `<option value="move:${esc(x[0])}"${x[0] === camNow ? " selected" : ""}>${esc(x[3])}</option>`).join("")}</optgroup>`).join("") + `</select>`)
            + (isPet(a) || isKid(a) || ageCode(a) === 5 ? "" : `<div class="sc-tools"><button type="button" class="btn small" id="scPosePics" data-sc-do="scPosePics"${dis ? " disabled" : ""}>Choose by picture…</button></div>`) : "")
          + (isPet(a) ? "" : field("Hands", `<select id="scHands"${dis ? " disabled" : ""}>${F3D_HANDS.map(([k, t]) => `<option value="${k}"${k === (r.hands || "") ? " selected" : ""}>${t}</option>`).join("")}</select>`)) + `</div>`
          + (isPet(a) ? "" : holdHtml(a, r, dis))
          + (seats.length || addGroups.length || onLot.length ? field("On furniture", `<select id="scSeat"${dis ? " disabled" : ""}><option value="">Not on furniture</option>`
            + [...new Set(seats.map(x => x[2]))].map(k => `<optgroup label="${esc(S.items[k].label)}${S.items.filter(x => x.label === S.items[k].label).length > 1 ? " " + (S.items.filter((x, n) => n <= k && x.label === S.items[k].label).length) : ""}">`
              + seats.filter(x => x[2] === k).map(([v, t, , full]) => { const on = r.seat && v === `${r.seat.item}|${r.stance}|${r.seat.slot}`; return `<option value="${v}"${on ? " selected" : full ? " disabled" : ""}>${esc(t)}${full && !on ? ", taken" : ""}</option>`; }).join("") + `</optgroup>`).join("")
            + (onLot.length ? `<optgroup label="On the lot">${onLot.map(([n, t, , far]) => `<option value="+lot|${n}">${esc(t)} (${far < 1 ? "beside them" : Math.round(far) + " m away"})</option>`).join("")}</optgroup>` : "")
            + addGroups.map(([g, list]) => `<optgroup label="${esc(g)}">${list.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join("")}</optgroup>`).join("") + `</select>`)
            + (!seats.length && ageCode(a) === 5 ? `<p class="hint">No crib in the scene yet: choose ${cribs?.length > 1 ? "a crib style" : "A crib"} to add one and lay them in it.</p>` : "") : "")
          + seatPlayHtml(a)
          + field("With another Sim", `<select id="scWith"${playing ? " disabled" : ""}><option value="" selected>Hug, kiss, carry…</option>`
            + S.scene.sims.map((_, j) => j === i ? "" : `<option value="${j}">With ${esc(who(j))}</option>`).join("") + `<option value="+">Add someone…</option></select>`)
          + (S.tool === "look" ? `<p class="hint">Choose Select or Pose to drag the round handles.</p>` : "")
          + jointHtml(a, dis)
          + turnSlider("scTurn", r.place.turn, `Turn ${r.name}`, dis)
          + (balanceHint(a) ? `<p class="hint">${balanceHint(a)}</p>` : "")
          + quickHtml(a, dis)
          + (isPet(a) ? "" : fold("saved", "Saved poses", posesHtml(a, dis), false))
          + fold("posemore", "More", `<div class="sc-field"><span>Body handles</span><div class="sc-seg" role="group" aria-label="Body handles">${(isPet(a) ? [["main", "Head and paws"], ["joints", "Every joint"]] : POINTS).map(([k, t]) => `<button type="button" class="chip-btn${(S.scene.points || "main") === k ? " on" : ""}" id="scPts-${k}" data-sc-points="${k}" aria-pressed="${(S.scene.points || "main") === k}">${t}</button>`).join("")}</div></div>`
            + (isPet(a) ? "" : `<label class="sc-check"><input type="checkbox" id="scMirrorLive"${store.get("scMirrorLive", false) ? " checked" : ""}> Mirror as you pose</label>`
              + `<label class="sc-check"><input type="checkbox" id="scFree"${S.scene.free ? " checked" : ""}> Let joints bend further than a body can</label>`)
            + `<div class="sc-tools"><button type="button" class="btn small" id="scResetPose"${dis || !a.sk ? " disabled" : ""}>Reset pose</button>`
            + (isPet(a) ? "" : `<button type="button" class="btn small" id="scMirrorL" title="Pose the right arm, hand and leg as the left ones"${dis || !a.sk ? " disabled" : ""}>Copy left side to right</button>`
            + `<button type="button" class="btn small" id="scMirrorR" title="Pose the left arm, hand and leg as the right ones"${dis || !a.sk ? " disabled" : ""}>Copy right side to left</button>`) + `</div>`, false)
        : loading(a) ? loadingHtml(`Getting ${whoIn(i)} ready`) : "";
      const tMoves = (a.stage && !isPet(a) && !isKid(a) ? movesHtml(si) : "")
        + (a.stage ? fold("sound", "Sound", soundHtml(a, r, dis), !!r.sound) : "")
        + (a.stage && !isPet(a) ? fold("motion", "Copied from a video", motionHtml(a, r, dis), !!r.motion) : "");
      const tFace = ""
        + (isPet(a) ? (a.stage ? (petFaces(a).length ? field("Expression", `<select id="scExpr"${a.busy || playing ? " disabled" : ""}>`
            + [["", "Resting face"], ...petFaces(a)].map(([k, t]) => `<option value="${k}"${k === (r.expr || "") ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`) : "")
            + field("Look at", lookSel(r, dis)) : "") : "")
        + (!isPet(a) && a.stage && S.expressions && Object.keys(S.expressions).length ? field("Expression", `<select id="scExpr"${a.busy || playing ? " disabled" : ""}>`
            + F3D_EXPRESSIONS.filter(([k]) => !k || S.expressions[k]).map(([k, t]) => `<option value="${k}"${k === (r.expr || "") ? " selected" : ""}>${t}</option>`).join("") + `</select>`)
          + field("Look at", lookSel(r, dis))
          + fold("faces", "Face sliders", FACE_SLIDERS.map(([k, t, nm]) =>
            field(t, `<input type="range" id="scFace_${k}" min="-100" max="100" step="5" data-sc-face="${k}" value="${Math.round(100 * ((r.face || {})[nm[0]] || 0))}"${dis ? " disabled" : ""}>`)).join("")
          + `<div class="sc-tools"><button type="button" class="btn small" id="scFaceReset"${Object.keys(r.face || {}).length ? "" : " disabled"}>Back to the expression</button></div>`, false) : "");
      const tLooks = ""
        + (isKid(a) && a.stage ? field("Life stage", `<select id="scKidAge"${dis ? " disabled" : ""}>`
            + (a.family?.ages || []).map((t, n) => `<option value="${r.kid.k[0]}${n}"${r.kid.k === r.kid.k[0] + n ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`)
          + `<div class="sc-tools"><button type="button" class="btn small" id="scKidRoll" title="Another possible child of the same parents"${dis ? " disabled" : ""}>Another child</button>`
          + `<button type="button" class="btn small" id="scKidMore" title="Keep this child and add another beside them"${dis ? " disabled" : ""}>Keep, and add another</button>`
          + `<button type="button" class="btn small" id="scAges" title="This child at every age, side by side"${dis ? " disabled" : ""}>Through the ages</button></div>`
          + `<p class="hint">One of their possible children, as Babies rolled them; the game rolls its own at the birth.</p>` : "")
        + (a.sim?.photo ? fold("photo", "Photo Sim", `<div class="sc-tools"><button type="button" class="btn small" id="scPhEdit"${dis ? " disabled" : ""}>Change their face and colours…</button></div>`
            + `<p class="hint">Made from a photo; in the game only once you put them there.</p>`, true) : "")
        + (a.stage && !isPet(a) && !isKid(a) ? (a.sim?.dead ? field("Drawn as", `<select id="scGhost"${dis ? " disabled" : ""}><option value="">As they were in life</option>`
            + GHOSTS.map(([k, t]) => `<option value="${k}"${k === r.ghost ? " selected" : ""}>A ghost: ${esc(t)}</option>`).join("") + `</select>`)
            + `<p class="hint">The colour is for how they died${a.sim.death ? `: ${esc(a.sim.death)}` : ". No grave in this save says how"}.</p>` : "")
          + field("Life stage", `<select id="scAge"${dis ? " disabled" : ""}><option value="">Their own age (${esc(a.sim?.age || "")})</option>`
            + AGES.filter(k => k !== (a.sim?.age === "Young Adult" ? "Adult" : a.sim?.age)).map(k => `<option value="${k}"${k === r.age ? " selected" : ""}>${k}</option>`).join("") + `</select>`)
          + field("Outfit", `<select id="scOutfit"${dis ? " disabled" : ""}>${F3D_OUTFITS.map(([k, t]) => `<option value="${k}"${k === (r.outfit || "everyday") ? " selected" : ""}>${t}</option>`).join("")}</select>`)
          + `<div class="sc-tools"><button type="button" class="btn small" id="scWard" title="Any installed outfit or hairstyle, custom content too"${dis ? " disabled" : ""}>Try on…</button>`
          + `<button type="button" class="btn small" id="scDress" title="Another outfit of the same kind"${dis ? " disabled" : ""}>Other outfits</button>`
          + (r.oseed || r.wear?.outfit ? `<button type="button" class="btn small" id="scOwnOutfit"${dis ? " disabled" : ""}>Their own</button>` : "") + `</div>`
          + (r.wear && /^c-/.test(r.stance || "") ? `<p class="hint">In a couple pose they wear their own clothes and hair.</p>` : "")
          + `<div class="sc-tools"><button type="button" class="btn small" id="scAges" title="${esc(a.sim?.first || "")} at every life stage, side by side"${dis ? " disabled" : ""}>Through the ages</button></div>`
          + hintMore("A new life stage or outfit starts the body pose again.", "At another age they wear their own clothes for it if the game kept some, else the game's.") : "");
      head = esc(r.name || "A Sim") + (r.locked ? ` <small>locked</small>` : "");
      tabs.push(["pose", "Pose", tPose], ["face", isPet(a) ? "Head" : "Face", tFace], ["looks", "Clothes", tLooks], ["moves", "Moves", tMoves]);
    } else if (si.length > 1 && !ii.length) {
      const A = act(si[0]), B = act(si[1]);
      let tTog = "";
      const wait = si.filter(i => loading(act(i)));
      if (wait.length) {   // (Part 7, round 2: selected as they arrive; their choices once they're in)
        tTog = loadingHtml(`Getting ${andList(wait.map(whoIn))} ready`);
        head = esc(andList(si.map(whoIn)));
      } else if (si.length === 2) {
        const [i, j] = si, pairs = pairsFor(A, B), couples = couplesFor(A, B), busyAny = A.busy || B.busy || simRec(i).locked || simRec(j).locked;
        tTog = (couples.length ? field("Couple pose", `<select id="scCouple"${busyAny || playing ? " disabled" : ""}><option value="">None</option>`
            + couples.map(([k, t]) => `<option value="${k}"${k === S.scene.couple && simRec(i).stance === `c-${k}-a` ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`) : "")
          + (pairs.length ? field("Interaction", `<select id="scPair"${busyAny ? " disabled" : ""}><option value="">Choose one</option>`
            + pairs.map(([k, t]) => `<option value="${k}"${k === S.scene.pair ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`)
            + `<div class="sc-tools"><button type="button" class="btn small primary" id="scPlay"${S.scene.pair && !busyAny ? "" : " disabled"}>${playing ? "Play again" : "Play"}</button>`
            + `<button type="button" class="btn small" id="scStop"${playing ? "" : " disabled"}>Stop</button>`
            + `<button type="button" class="btn small" id="scPairHold" title="Keep them as they are now, to change by hand"${S.playing?.key ? "" : " disabled"}>Hold this moment</button>`
            + (pairs[0][4]?.pet || (pairs[0][4]?.kid && ageCode(A) !== ageCode(B) && !(grown(ageCode(A)) && grown(ageCode(B)))) ? "" : `<button type="button" class="btn small" id="scSwap" title="${esc(who(j))} leads instead"${busyAny ? " disabled" : ""}>Swap roles</button>`) + `</div>`
            + (pairs[0][4]?.swap ? `<p class="hint">${esc(who(j))} leads, ${esc(who(i))} answers.</p>` : `<p class="hint">${esc(who(i))} leads, ${esc(who(j))} answers.</p>`)
          : `<p class="hint">${isPet(A) && isPet(B) ? "Interactions between two pets aren't in Studio yet." : S.kidPairsErr && S.kidPairs === false ? esc(S.kidPairsErr) : "No interactions for these two yet."}</p>`)
          // (0.22) their possible child, whichever neighbourhoods they're from (the same roll Babies makes)
          + (kidsAble(A) && kidsAble(B) ? `<div class="sc-tools"><button type="button" class="btn small" id="scTheirKids" title="One of their possible children, added beside them"${playing ? " disabled" : ""}>Add their possible child</button></div>`
            + (hoodOf(A.rec) !== hoodOf(B.rec) ? `<p class="hint">From two neighbourhoods: ${esc(hoodLabel(hoodOf(A.rec)))} and ${esc(hoodLabel(hoodOf(B.rec)))}.</p>` : "") : "")
          + `<div class="sc-tools"><button type="button" class="btn small" id="scLookEach"${playing ? " disabled" : ""}>Look at each other</button></div>`
          + groupHtml(si, false) + copyHtml(si);
        head = `${esc(who(i))} and ${esc(who(j))}`;
      } else {
        tTog = groupHtml(si, true) + copyHtml(si);
        head = esc(andList(si.map(who)));
      }
      const able = si.filter(i => act(i)?.stage && !isPet(act(i)));
      const tPose = `<p class="hint">Choose one to pose them; the others stay as they are.</p><div class="sc-tools">`
        + si.map(i => `<button type="button" class="btn small" id="scPick-s${i}" data-sc-pick="s${i}" title="Select ${esc(who(i))} on their own">Pose ${esc(who(i))}</button>`).join("") + `</div>`;
      const tFace = (able.length && S.expressions && Object.keys(S.expressions).length ? field("Expression for everyone", `<select id="scExprAll"${playing ? " disabled" : ""}><option value="" selected>Choose one…</option>`
          + F3D_EXPRESSIONS.filter(([k]) => k && S.expressions[k]).map(([k, t]) => `<option value="${k}">${t}</option>`).join("") + `<option value="-">Their resting faces</option></select>`) : "")
        + `<div class="sc-tools"><button type="button" class="btn small" id="scAllLookFace" data-sc-do="scAllLook"${playing ? " disabled" : ""}>Everyone looks at the camera</button></div>`
        + `<p class="hint">Or one at a time:</p><div class="sc-tools">` + si.map(i => `<button type="button" class="btn small" id="scFacePick-s${i}" data-sc-pick="s${i}" title="Select ${esc(who(i))} on their own">${esc(who(i))}</button>`).join("") + `</div>`;
      const anyMoves = si.some(i => { const a = act(i); return a?.stage && !isPet(a) && !isKid(a); });
      tabs.push(["together", "Together", tTog], ["pose", "Pose", tPose], ["face", "Face", tFace], ["moves", "Moves", anyMoves ? movesHtml(si) : ""]);
    } else if (ii.length === 1 && !si.length) {
      const k = ii[0], r = S.scene.items[k];
      const styles = styleList(r.key);
      head = esc(r.label || r.key);
      tabs.push(["piece", "Furniture", (styles?.length > 1 && !/^cc[0-9a-f]{16}$/.test(r.model || "") && !LOT_MODEL.test(r.model || "") && (!r.model || styles.some(([m]) => m === r.model)) ? field("Style", `<select id="scModel"${r.locked || playing ? " disabled" : ""}>`
          + styles.map(([m, t], n) => `<option value="${n ? esc(m) : ""}"${(n ? m : "") === (r.model || "") ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select>`) : "")
        + thingColours(k)
        + turnSlider("scItemTurn", r.place.turn, `Turn the ${(r.label || "piece").toLowerCase()}`, r.locked || playing)
        // (0.35) who's on it: each a button that selects them
        + (() => { const on = S.scene.sims.map((x, i) => [x, i]).filter(([x]) => x.seat?.item === k);
            return on.length ? `<div class="sc-field"><span>Who's ${S.items[k]?.use === "tub" ? "in" : "on"} it</span><div class="sc-tools">${on.map(([x, i]) => `<button type="button" class="btn small" id="scOnPick-s${i}" data-sc-pick="s${i}" title="Select ${esc(who(i))}">${esc(x.name || who(i))}</button>`).join("")}</div></div>`
              : ""; })()
        + sitHereHtml(k)
        + (r.locked ? `<p class="hint">Locked: unlock it under In the scene to move it.</p>` : `<p class="hint">With Select, drag it round the floor; anyone ${S.items[k]?.use === "tub" ? "in" : "on"} it goes with it.</p>`)]);
    } else if (si.length || ii.length) {
      head = `${si.length + ii.length} selected`;
      tabs.push(["sel", "Selected", `<p class="hint">With Select, drag in the picture to move them all together.</p>` + (si.length > 1 ? groupHtml(si, true) + copyHtml(si) : "")]);
    } else if (lotThing(S.lotSel)) {   // (13e, 13f) a thing on the lot, clicked
      const t = lotThing(S.lotSel), use = ["sofa", "loveseat", "armchair", "diningchair", "doublebed", "singlebed"].includes(t[2]);
      head = esc(t[3]);
      tabs.push(["lotthing", "On the lot", `<div class="sc-tools">`
          + `<button type="button" class="btn small primary" id="scLotTake" title="Move, turn or remove it like the scene's furniture"${playing ? " disabled" : ""}>Make it a scene piece</button>`
          + `<button type="button" class="btn small" id="scLotDrop" title="Take it off the lot in this scene"${playing ? " disabled" : ""}>Take it away</button></div>`
          + (use ? sitHereHtml("t" + t[0]) : "")
          + `<p class="hint">${use ? "Sitting on it makes it a scene piece, to move or turn." : "As a scene piece, it can be moved and turned."} The lot file isn't changed.</p>`]);
    } else head = esc(sceneTitle()) + (S.dirty && S.id ? ` <small>changed</small>` : "");
    chooseTab(tabs);
    let html = tabsHtml(tabs, `<h3 class="sc-sel" id="scSelName">${head}</h3>`);
    if (si.length || ii.length) html += `<div class="sc-tools sc-end"><button type="button" class="btn small" id="scRemove" title="Take ${si.length + ii.length > 1 ? "them" : "it"} out of the scene (Delete)"${playing ? " disabled" : ""}>Remove from scene</button></div>`;
    else if (!lotThing(S.lotSel)) html += `<p class="hint sc-end">Select a Sim or a piece of furniture to change it.</p>`;
    if (err) html = `<p class="hint sc-err sc-errtop" role="alert">${esc(err)} <button type="button" class="btn link small" id="scErrX">Close</button></p>` + html;   // (829: at the top, where it's seen on a short window too)
    const ae = document.activeElement, fid = el.contains(ae) ? ae.id : "";   // (the box being typed in or slid keeps the focus, and where the typing was)
    const sel = fid && typeof ae.selectionStart === "number" ? [ae.selectionStart, ae.selectionEnd] : null;
    el.innerHTML = html;
    const back = fid && el.querySelector("#" + CSS.escape(fid));
    if (back) { back.focus({preventScroll: true}); if (sel && typeof back.selectionStart === "number") try { back.setSelectionRange(...sel); } catch {} }
  }
  function hint() {
    const h = $("#scHint"); if (!h) return;
    const m = S.playing?.move, all = m?.all || (m ? [m.i] : []), label = m && (movesOf(act(m.i)) || []).find?.(x => x[0] === m.key)?.[3];
    h.textContent = MV.bgProg ? MV.bgProg + "." : MV.bgDone ? `The people in ${MV.bgDone.name || "the video"} are found: choose Dance from a video to see them.`
      : S.playing?.record ? `Recording the timeline: ${S.time.toFixed(1)} of ${+tl().len.toFixed(1)} s. Keep this window in front.`   // (8.35)
      : label ? `Playing ${label} on ${all.length === 2 ? "both" : all.length > 2 ? `all ${all.length}` : who(all[0])}. Press Space to stop.`
      : S.playing ? "Playing. Stop it (or press Space) to pose them again."
      : S.tool === "pose" ? (selSims().length === 1 ? "Click a part of the body to turn it, or drag a round handle. Drag elsewhere to look round." : "Select one Sim to pose them.")
      : S.tool === "look" ? `${VIEW_HINT}. Right-drag slides the view.`   // (8.37, item 52: as every 3D view)
      : selSims().length === 1 ? "Drag a Sim to move them, or a round handle to pose them. Arrows nudge, R turns, right-click for more."
      : "Click to select, Ctrl+click for several, and drag to move them round the floor. Right-click for more; ? lists the keys.";
  }

