/* Sims 2 Tracker Studio: the fixed set every change to the sitting rule (s3math.js: seatedFrames, seatFix) has to pass (1051 to 1056). The rule
   changed in five releases, and each mend opened a neighbouring case, so all the cases are kept here together, each marked sat or not:
   - made-up bodies, dancing and seated, filmed from six sides and six heights, held all the clip long or for part of it;
   - the real clips' own readings (sitting_real.json), marked by eye from the video.
   sittingSet(M, real) counts the clips read wrongly in each group. Put before the page checks by tests/test_studio_page.py. */
"use strict";
window.sittingSet = (M, real) => {
  const R = Math.PI / 180, N = 90, FROM = 27, TILL = 63, ASPECT = 16 / 9, dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  // a body: thighs forward, shins back and the back's lean, in degrees
  const body = (thigh, shin, lean) => {
    const p = Array.from({length: 33}, () => [0, 0, 0]);
    for (const [x, s, h, k, a] of [[-1, 11, 23, 25, 27], [1, 12, 24, 26, 28]]) {
      p[h] = [0.1 * x, 0, 0]; p[k] = [0.1 * x, 0.415 * Math.sin(thigh * R), -0.415 * Math.cos(thigh * R)];
      p[a] = [0.1 * x, p[k][1] - 0.4 * Math.sin(shin * R), p[k][2] - 0.4 * Math.cos(shin * R)]; p[s] = [0.18 * x, 0.5 * Math.sin(lean * R), 0.5 * Math.cos(lean * R)];
    }
    return p;
  };
  // that body as the reader gives it, filmed from `round` degrees round (0: from the front) and `up` degrees above, and its picture
  const film = (p, round, up) => {
    const c = [Math.sin(round * R), Math.cos(round * R), 0], h = [c[1], -c[0], 0], out = [], img = [];
    for (const v of p) {
      const a = dot(v, h), b = dot(v, c), b2 = b * Math.cos(up * R) + v[2] * Math.sin(up * R), z = v[2] * Math.cos(up * R) - b * Math.sin(up * R);
      out.push([h[0] * a + c[0] * b2, h[1] * a + c[1] * b2, z]); img.push([0.5 - a * 0.35 / ASPECT, 0.45 - z * 0.35]);
    }
    const across = M.sub(out[24], out[23]), l = Math.hypot(across[0], across[1]) || 1, X = [across[0] / l, across[1] / l, 0], F = [-X[1], X[0], 0], o = M.scale(M.add(out[23], out[24]), 0.5);
    return {P: out.map(v => [dot(M.sub(v, o), X), dot(M.sub(v, o), F), v[2] - o[2]]), img};
  };
  const wrong = {}, count = (group, name, P, legs, sure, want) => {
    const w = M.seatFix(P, 18, legs, sure); let bad = 0, n = 0;
    want.forEach((v, f) => { if (v === null || want[Math.max(0, f - 6)] !== want[Math.min(want.length - 1, f + 6)] && group !== "real") return; n++; if ((w[f] > 0.5) !== v) bad++; });
    const g = wrong[group] ||= {of: 0, wrong: [], share: {}}; g.of++; if (bad > 0.3 * n) g.wrong.push(name); if (group === "real") g.share[name] = Math.round(100 * bad / n);
  };
  const made = (group, name, sits, pose, round, up, {rest = null, legs, sure = 1} = {}) => {   // (rest: how they are at the start and the end)
    const [A, B] = [pose, rest || pose].map(p => film(p, round, up)), at = Array.from({length: N}, (_, f) => f >= FROM && f < TILL ? A : B);
    count(group, `${name}, ${round} round, ${up} up`, at.map(x => x.P.map(v => v.slice())), at.map(x => legs === undefined ? StudioScene.kit.legsSeen(x.img, ASPECT) : legs), at.map(() => sure), at.map(x => sits && (!rest || x === A)));
  };
  const SITS = {chair: [85, 0, 0], desk: [85, 0, 20], tucked: [85, 20, 0], sofa: [80, -10, -25], "leaning back": [85, 0, -25], "low seat": [70, 0, 0], "sloping thighs": [60, 0, 0], drummer: [80, 10, 35]};
  const stood = body(5, 0, 0), bent = body(30, 20, 0);
  for (const round of [0, 45, 90, 120, 135, 180]) for (const up of [-15, 0, 10, 20, 30, 40]) {
    for (const [t, s] of [[30, 20], [40, 20], [45, 20], [45, 25], [50, 25], [50, 30], [55, 25], [60, 20]]) for (const lean of [0, 20]) {
      const p = body(t, s, lean), name = `thighs ${t}, shins ${s}, lean ${lean}`;
      made("dancer, all through", name, false, p, round, up); made("dancer, for a while", name, false, p, round, up, {rest: bent});
      if (!lean) made("dancer, legs hard to see", name, false, p, round, up, {sure: 0.3});
    }
    for (const [name, v] of Object.entries(SITS)) {
      made("sitter, all through", name, true, body(...v), round, up); made("sitter, for a while", name, true, body(...v), round, up, {rest: stood});
      if (up === 0 || up === 20) { made("sitter, feet out of the picture", name, true, body(...v), round, up, {legs: null}); if (/^(chair|desk|tucked)$/.test(name)) made("sitter, legs hard to see", name, true, body(...v), round, up, {sure: 0.3, legs: null}); }
    }
  }
  // (every third frame, in centimetres; legs and sure in hundredths, legs null for feet out of the picture and "b" for from behind)
  const I = [11, 12, 23, 24, 25, 26, 27, 28], thrice = xs => xs.flatMap(x => [x, x, x]);
  for (const [name, c] of Object.entries(real)) {
    const P = thrice(c.P).map(v => { const p = Array.from({length: 33}, () => [0, 0, 0]); I.forEach((i, m) => { p[i] = v.slice(m * 3, m * 3 + 3).map(x => x / 100); }); return p; });
    count("real", name, P, thrice(c.legs).map(v => v === "b" ? NaN : v === null ? null : v / 100), thrice(c.sure).map(v => v / 100), thrice([...c.want]).map(v => v === "." ? null : v === "1"));
  }
  return wrong;
};
