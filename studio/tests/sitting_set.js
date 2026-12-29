/* Sims 2 Tracker Studio: the fixed set every change to the sitting rule (s3math.js: seatedFrames, seatFix) has to pass (1051 to 1056). The rule
   changed in five releases, and each mend opened a neighbouring case, so all the cases are kept here together, each marked sat or not:
   - made-up bodies, dancing and seated, filmed from six sides and six heights, held all the clip long or for part of it;
   - (1073, 1076) the same between those: other leans, sides, heights and seats, and dancers who move, as every real one does;
   - (1102) dancers whose own stance is bent over at the hips, and ones going slowly down and up;
   - the real clips' own readings (sitting_real.json), marked by eye from the video.
   sittingSet(M, real) names the clips read wrongly in each group; the ones known of are in sitting_known.json. Put before the page checks by tests/test_studio_page.py. */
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
    const w = M.seatFix(P, M.SIT_RUN, legs, sure); let bad = 0, n = 0;
    want.forEach((v, f) => { if (v === null || want[Math.max(0, f - 6)] !== want[Math.min(want.length - 1, f + 6)] && group !== "real") return; n++; if ((w[f] > 0.5) !== v) bad++; });
    const g = wrong[group] ||= {of: 0, wrong: [], share: {}}; g.of++; if (bad > 0.3 * n) g.wrong.push(name); if (group === "real") g.share[name] = Math.round(100 * bad / n);
  };
  const made = (group, name, sits, pose, round, up, {rest = null, legs, sure = 1} = {}) => {   // (rest: how they are at the start and the end; pose: one, or one a frame)
    const [A, B] = [pose, rest || pose].map(p => typeof p === "function" ? null : film(p, round, up)), at = Array.from({length: N}, (_, f) => A ? f >= FROM && f < TILL ? A : B : film(pose(f), round, up));
    count(group, `${name}, ${round} round, ${up} up`, at.map(x => x.P.map(v => v.slice())), at.map(x => legs === undefined ? StudioScene.kit.legsSeen(x.img, ASPECT) : legs), at.map(() => sure), at.map(x => sits && (!rest || x === A)));
  };
  const SITS = {chair: [85, 0, 0], desk: [85, 0, 20], tucked: [85, 20, 0], sofa: [80, -10, -25], "leaning back": [85, 0, -25], "high stool": [70, 0, 0], "sloping thighs": [60, 0, 0], drummer: [80, 10, 35]};
  const SEATS = {"chair, thighs level": [90, 0, 0], "thighs 75": [75, 0, 0], perched: [65, 10, 0], "feet tucked well back": [85, 35, 0], "deep seat": [85, -30, -30], "low sofa": [100, -10, -20], "over a desk": [85, 0, 35]};
  const DANCES = [[30, 20], [40, 20], [45, 20], [45, 25], [50, 25], [50, 30], [55, 25], [60, 20]], stood = body(5, 0, 0), bent = body(30, 20, 0), over = [25, 35, 45].map(lean => body(30, 20, lean));
  // (a real dancer's knees go through 36 degrees or more over a clip, from the 5th to the 95th hundredth; a sitter's 5 to 31: here 40, once a second)
  const moving = (t, s, lean) => f => { const a = Math.sin(f * 2 * Math.PI / 15); return body(t + 12 * a, s + 8 * a, lean); };
  const slowly = (t, s, lean) => f => { const a = Math.sin(f * 2 * Math.PI / 45); return body(t + 18 * a, s + 12 * a, lean); };   // (60 degrees, once in 3 s)
  for (const round of [0, 45, 90, 120, 135, 180]) for (const up of [-15, 0, 10, 20, 30, 40]) {
    for (const [t, s] of DANCES) for (const lean of [0, 20]) {
      const p = body(t, s, lean), name = `thighs ${t}, shins ${s}, lean ${lean}`;
      made("dancer, all through", name, false, p, round, up); made("dancer, for a while", name, false, p, round, up, {rest: bent});
      if (!lean) made("dancer, legs hard to see", name, false, p, round, up, {sure: 0.3});
      made("dancer, moving", name, false, moving(t, s, lean), round, up); made("dancer, slowly down and up", name, false, slowly(t, s, lean), round, up);
      if (!lean) over.forEach((rest, i) => made("dancer, bent over, for a while", `${name}, from a lean of ${25 + 10 * i}`, false, p, round, up, {rest}));
    }
    for (const [t, s] of DANCES) for (const lean of [5, 10, 15]) made("dancer, leaning a little, all through", `thighs ${t}, shins ${s}, lean ${lean}`, false, body(t, s, lean), round, up);
    // (1103) dancers whose knees go through less, or through as much more slowly; (1105, 1131) sitters who swing their legs or slouch and never stand
    for (const [t, s] of DANCES) for (const [swing, secs] of [[36, 1], [32, 1], [24, 1], [40, 2], [40, 3], [40, 4], [60, 2], [60, 3], [60, 6]]) {
      made("dancer, other movements", `thighs ${t}, shins ${s}, lean 20, knees through ${swing} in ${secs} s`, false, f => { const a = Math.sin(f * 2 * Math.PI / (15 * secs)); return body(t + 0.3 * swing * a, s + 0.2 * swing * a, 20); }, round, up);
    }
    for (const t of [70, 75, 85]) for (const swing of [30, 50, 70]) made("sitter, swinging their legs", `thighs ${t}, shins through ${swing}`, true, f => body(t, swing / 2 * (Math.sin(f * 2 * Math.PI / 15) - 1), 0), round, up);
    made("sitter, slouching down and up", "every 4 s", true, f => { const a = 0.5 - 0.5 * Math.cos(f * 2 * Math.PI / 60); return body(85 - 20 * a, -25 * a, -20 * a); }, round, up);
    for (const [name, v] of Object.entries(SEATS)) { made("other seats, all through", name, true, body(...v), round, up); made("other seats, for a while", name, true, body(...v), round, up, {rest: stood}); }
    for (const [name, v] of Object.entries(SITS)) {
      made("sitter, all through", name, true, body(...v), round, up); made("sitter, for a while", name, true, body(...v), round, up, {rest: stood});
      if (up === 0 || up === 20) { made("sitter, feet out of the picture", name, true, body(...v), round, up, {legs: null}); if (/^(chair|desk|tucked)$/.test(name)) made("sitter, legs hard to see", name, true, body(...v), round, up, {sure: 0.3, legs: null}); }
    }
  }
  for (const round of [20, 70, 105, 160]) for (const up of [5, 15, 25, 35]) {   // (sides and heights between those above)
    for (const [t, s] of DANCES) for (const lean of [5, 10, 15]) {
      const name = `thighs ${t}, shins ${s}, lean ${lean}`;
      made("dancer, in between, all through", name, false, body(t, s, lean), round, up); made("dancer, in between, for a while", name, false, body(t, s, lean), round, up, {rest: bent});
      made("dancer, moving", name, false, moving(t, s, lean), round, up);
    }
    for (const [name, v] of Object.entries(SITS)) { made("sitter, in between, all through", name, true, body(...v), round, up); made("sitter, in between, for a while", name, true, body(...v), round, up, {rest: stood}); }
  }
  // (every third frame, in centimetres; legs and sure in hundredths, legs null for feet out of the picture and "b" for from behind)
  const I = [11, 12, 23, 24, 25, 26, 27, 28], thrice = xs => xs.flatMap(x => [x, x, x]);
  for (const [name, c] of Object.entries(real)) {
    const P = thrice(c.P).map(v => { const p = Array.from({length: 33}, () => [0, 0, 0]); I.forEach((i, m) => { p[i] = v.slice(m * 3, m * 3 + 3).map(x => x / 100); }); return p; });
    count("real", name, P, thrice(c.legs).map(v => v === "b" ? NaN : v === null ? null : v / 100), thrice(c.sure).map(v => v / 100), thrice([...c.want]).map(v => v === "." ? null : v === "1"));
  }
  return wrong;
};
