  // ---------------------------------------------------------------- who is who, by how they look (29 Dec 2026)
  // Two small models that describe how someone looks (OSNet-AIN and OSNet, vendor/onnx: LICENSE-osnet.txt), run in workers by
  // ONNX Runtime Web. The music video maker finds its performers with them; here they say who is who after a cut, by the capture
  // helper's rule and bars (studio/capture_helper/studio_who.py, where they're explained; tests/test_studio.py holds the two alike).
  const WHO = {every: 5, same: 0.77, clear: 0.06, hidden: 0.35, swap: 0.82, again: 0.87};   // (every: frames between looks, MOTION_FPS a second; again: found again in the same shot)
  let reidP = null;
  const reidModels = () => (reidP ||= Promise.all(["osnet_ain_x1_0.onnx", "osnet_x1_0_market.onnx"].map(n => ortModel("/studio/lib/" + n)))
    .then(([ain, market]) => ({ain, market}), e => { reidP = null; throw e; }));
  const crop128 = document.createElement("canvas"); crop128.width = 128; crop128.height = 256;
  const unitLook = v => { const n = Math.hypot(...v) || 1; return v.map(x => x / n); };
  // both models' 512 numbers for one person: their box (0 to 1) squeezed to 128 by 256, as the models were trained
  async function bodyFeatures(src, box) {
    const {ain, market} = await reidModels(), W = src.videoWidth || src.width, H = src.videoHeight || src.height, mean = [0.485, 0.456, 0.406], sd = [0.229, 0.224, 0.225];
    const g = crop128.getContext("2d", {willReadFrequently: true});
    g.fillStyle = "#000"; g.fillRect(0, 0, 128, 256);
    g.drawImage(src, box[0] * W, box[1] * H, Math.max(1, (box[2] - box[0]) * W), Math.max(1, (box[3] - box[1]) * H), 0, 0, 128, 256);
    const d = g.getImageData(0, 0, 128, 256).data, N = 128 * 256, raw = new Float32Array(3 * N), norm = new Float32Array(3 * N);
    for (let q = 0; q < N; q++) for (let c = 0; c < 3; c++) { const v = d[4 * q + c] / 255; raw[c * N + q] = v; norm[c * N + q] = (v - mean[c]) / sd[c]; }
    const [a, m] = await Promise.all([ain.run(norm, [1, 3, 256, 128]), market.run(raw, [1, 3, 256, 128])]);
    return {ain: unitLook(a), market: unitLook(m)};
  }
  // how alike two people look, 1 the same: the middle of each one's looks ([numbers]) against the other's; null where either was never looked at
  function lookAlike(a, b) {
    if (!a?.length || !b?.length) return null;
    const mid = L => { const s = new Float64Array(L[0].length); for (const v of L) for (let q = 0; q < s.length; q++) s[q] += v[q]; return s; }, dot = (x, y) => { let s = 0; for (let q = 0; q < x.length; q++) s += x[q] * y[q]; return s; };
    const x = mid(a), y = mid(b);
    return dot(x, y) / Math.max(1e-9, Math.sqrt(dot(x, x) * dot(y, y)));
  }
  // studio_who.py's settled(): known: Map(person -> [[their looks, [the looks of each one seen beside them]] a shot]); faces: Map(number -> looks) of
  // those there now. {took: [[person, number, plain]], left: Map(person -> Map(number -> more like them than anyone beside them))}
  function settled(known, faces) {
    const best = (t, those) => Math.max(0, ...those.map(x => lookAlike(x, faces.get(t)) ?? 0)), like = [];
    for (const [k, shots] of known) for (const t of faces.keys()) { const v = best(t, shots.map(s => s[0])); if (v) like.push([v, v - best(t, shots.flatMap(s => s[1])), k, t]); }
    const took = [], left = new Set(like.map(x => x[2])), free = new Set(faces.keys());
    for (const [v, more, k, t] of like.sort((x, y) => y[0] - x[0])) if (left.has(k) && free.has(t) && v >= WHO.same && more >= 0) { took.push([k, t, more >= WHO.clear]); left.delete(k); free.delete(t); }
    return {took, left: new Map([...left].map(k => [k, new Map(like.filter(x => x[2] === k && free.has(x[3])).map(x => [x[3], x[1] >= 0]))]))};
  }
  // (2306, 2307) the cuts put on the very frame the picture changes most, one either side of where they were worked out to be, as studio_body.py's
  // sharpest(): a cut's time is where it falls between the video's own frames, and the browser may show either there. pics: Map(frame -> its lights).
  // (2318: one is never moved beside another it was further from, as two put in by hand close together were: that left a shot of one frame, or made them one)
  function sharpestCuts(starts, pics) {
    const change = f => { const a = pics.get(f), b = pics.get(f - 1); if (!a || !b) return -1; let s = 0; for (let q = 0; q < a.length; q++) s += Math.abs(a[q] - b[q]); return s / a.length; };
    const own = [...starts].sort((x, y) => x - y), out = own.map(c => [c, c - 1, c + 1].filter(f => f > 0).reduce((x, f) => change(f) > change(x) ? f : x));
    const once = (f, a, b) => change(f) >= 2 * Math.max(change(a), change(b));   // (one plain change, marked twice)
    const crowded = (c, k) => out[k] !== c && [k - 1, k + 1].some(j => Math.abs(own[j] - c) > 1 && (Math.abs(out[j] - out[k]) === 1 || out[j] === out[k] && !once(out[k], c, own[j])));
    for (let k; (k = own.findIndex(crowded)) >= 0;) out[k] = own[k];   // (each put back may crowd the one before)
    return [...new Set(out)].sort((x, y) => x - y);
  }
  async function cutsToTheFrame(v, from, n, step, job, cuts) {
    const own = cuts.filter(c => c > 0 && c < n), pics = new Map(), cv = document.createElement("canvas"), g = cv.getContext("2d", {willReadFrequently: true});
    if (!own.length) return cuts;
    cv.width = 80; cv.height = Math.max(8, Math.round(80 * v.videoHeight / Math.max(1, v.videoWidth)));
    for (const f of [...new Set(own.flatMap(c => [c - 2, c - 1, c, c + 1]))].filter(f => f >= 0 && f < n).sort((x, y) => x - y)) {
      while (document.hidden && !job.off) await new Promise(r => setTimeout(r, 400));
      if (job.off) return cuts;
      await seekTo(v, from + f * step);
      g.drawImage(v, 0, 0, cv.width, cv.height);
      const d = g.getImageData(0, 0, cv.width, cv.height).data;
      pics.set(f, Uint8Array.from({length: d.length >> 2}, (_, q) => (d[4 * q] * 77 + d[4 * q + 1] * 150 + d[4 * q + 2] * 29) >> 8));
    }
    return sharpestCuts(own, pics);
  }
  // (2317) a click names whoever was being followed there from the shot's start on, not only from the click on: one near the shot's end left too little
  // after it to know them again by. was: their number till then; who: the one clicked for. Not where either number was clicked earlier in the shot
  // (2320): then the two changed places somewhere between, and what came before that was right
  function sameBefore(out, start, k, was, who) {
    for (let f = start; f < k; f++) if ([was, who].some(x => out.pinned.get(f)?.includes(x))) return;
    for (let f = k - 1; f >= start; f--) if (out[f].some(p => p.id === was)) for (const p of out[f]) p.id = p.id === was ? who : p.id === who ? was : p.id;
  }
  // the people in one of bodyPoints' frames looked at (a look kept on each, as p.look): not someone too small, or mostly behind someone else
  async function lookAtPeople(v, found) {
    const size = b => (b[2] - b[0]) * (b[3] - b[1]), all = found.map(p => { const b = boxOf(p.img).map(x => Math.max(0, Math.min(1, x))); return {p, b}; });
    await Promise.all(all.map(async ({p, b}) => {
      if ((b[2] - b[0]) * v.videoWidth < 20 || (b[3] - b[1]) * v.videoHeight < 60) return;
      if (all.some(o => o.p !== p && Math.max(0, Math.min(b[2], o.b[2]) - Math.max(b[0], o.b[0])) * Math.max(0, Math.min(b[3], o.b[3]) - Math.max(b[1], o.b[1])) > WHO.hidden * size(b))) return;
      const {ain, market} = await bodyFeatures(v, b);
      p.look = Float32Array.from([...ain, ...market], x => x * Math.SQRT1_2);
    }));
  }
  // one shot's people (Map(number -> {at: its frames, looks: [[frame, look]]})), a number that went from one person to another made two, and then those who
  // are never there together and look the same made one. clicked: Map(number -> the frame the player clicked them in): that piece keeps the number
  function putTogether(here, clicked, next) {
    const all = [];
    for (const [t, h] of here) {
      const todo = [h];
      while (todo.length) {
        const x = todo.pop(), L = x.looks.map(q => q[1]);
        let low = 1, j = 0;
        for (let q = 2; q < L.length - 1; q++) { const v = lookAlike(L.slice(Math.max(0, q - 5), q), L.slice(q, q + 5)); if (v < low) { low = v; j = q; } }
        if (low >= WHO.swap) { all.push({t, own: false, ...x}); continue; }
        const at = Math.ceil((x.looks[j - 1][0] + x.looks[j][0]) / 2), part = late => ({at: new Set([...x.at].filter(f => f >= at === late)), looks: late ? x.looks.slice(j) : x.looks.slice(0, j)});
        todo.push(part(true), part(false));
      }
    }
    for (const x of all) x.own = clicked.has(x.t) && x.at.has(clicked.get(x.t));
    const meet = (x, y) => { let n = 0; for (const f of x.at) if (y.at.has(f)) n++; return n; }, like = (x, y) => x.looks.length < 2 || y.looks.length < 2 || meet(x, y) > 1 || x.own && y.own ? 0 : lookAlike(x.looks.map(q => q[1]), y.looks.map(q => q[1])) ?? 0;
    for (;;) {
      let best = null, bv = WHO.again;
      all.forEach((x, a) => all.forEach((y, b) => {
        if (b <= a) return;
        const v = like(x, y);
        if (v < bv || all.some(o => o !== x && o !== y && (meet(o, x) > 1 && like(o, y) > v || meet(o, y) > 1 && like(o, x) > v))) return;   // (not when someone there with one of them looks more like the other)
        bv = v; best = [a, b];
      }));
      if (!best) break;
      const [x, y] = [all[best[0]], all[best[1]]];
      all.splice(best[1], 1);
      all[best[0]] = {t: y.own || !x.own && y.at.size > x.at.size ? y.t : x.t, own: x.own || y.own, at: new Set([...x.at, ...y.at]), looks: [...x.looks, ...y.looks].sort((p, q) => p[0] - q[0]), was: [...x.was || [[x.t, x.at]], ...y.was || [[y.t, y.at]]]};
    }
    const out = new Map(), moves = [];   // (moves: [a number, its frames, its new number])
    for (const x of all.sort((p, q) => q.own - p.own || q.at.size - p.at.size)) {
      const id = out.has(x.t) || clicked.has(x.t) && !x.own ? next() : x.t;
      out.set(id, {at: x.at, looks: x.looks});
      for (const [t, at] of x.was || [[x.t, x.at]]) if (t !== id) moves.push([t, at, id]);
    }
    return {here: out, moves};
  }
  // bodyPoints' frames with everyone's number put right after each cut, by how they look over the whole shot (at the cut itself they're only matched
  // by their clothes). Leaves out.doubts: [{k (frame), who, lost}] where it isn't plain: perhaps someone else, or not found from there
  function whoIsWho(out) {
    const known = new Map(), before = new Set(), doubts = [], starts = [0, ...[...out.cuts].filter(c => c > 0 && c < out.length).sort((x, y) => x - y)];
    let fresh = Math.max(99, ...out.flatMap(ppl => ppl.map(p => p.id))) + 1;
    starts.forEach((a, s) => {
      const b = starts[s + 1] ?? out.length, clicked = new Map();
      let here = new Map();
      for (let f = a; f < b; f++) {
        for (const p of out[f]) { if (!here.has(p.id)) here.set(p.id, {at: new Set(), looks: []}); const h = here.get(p.id); h.at.add(f); if (p.look) h.looks.push([f, p.look]); }
        for (const who of out.pinned.get(f) || []) clicked.set(who, f);
      }
      const parts = putTogether(here, clicked, () => fresh++), change = [];
      here = parts.here;
      for (const [t, at, id] of parts.moves) for (const f of at) for (const p of out[f]) if (p.id === t) change.push([p, id]);
      for (const [p, id] of change) p.id = id;   // (all at once: two may have changed places)
      if (s) {
        const {took, left} = settled(new Map([...known].filter(([k]) => !clicked.has(k))), new Map([...here].filter(([t, h]) => !clicked.has(t) && h.looks.length).map(([t, h]) => [t, h.looks.map(x => x[1])])));
        const to = new Map(took.map(([k, t]) => [t, k])), has = new Set(took.map(x => x[0])), free = [...here.keys()].filter(t => !clicked.has(t) && !to.has(t) && here.get(t).at.size >= Math.min(8, (b - a) / 3)), waiting = [...left.keys()];
        const maybe = new Set(waiting.filter(k => free.some(t => left.get(k).get(t) ?? true)));   // (who could be one of them)
        for (const [k, , plain] of took) if (!plain) doubts.push({k: a, who: k, lost: false});
        for (const k of waiting) {   // (no one plainly them: as their clothes had it, only where there's no choice to make and they aren't more like someone else)
          const gone = free.length > maybe.size || !maybe.has(k) || !here.has(k) || to.has(k);
          if (free.length) doubts.push({k: a, who: k, lost: gone});
          if (gone && here.has(k) && !to.has(k)) to.set(k, fresh++);
        }
        for (const k of out.picked) if (before.has(k) && !clicked.has(k) && !has.has(k) && !left.has(k) && free.length) doubts.push({k: a, who: k, lost: !here.has(k)});   // (never looked at, or no one here was: by their clothes alone)
        for (const t of here.keys()) if (!to.has(t) && has.has(t)) to.set(t, fresh++);   // (their number is someone else's now)
        for (let f = a; f < b; f++) for (const p of out[f]) p.id = to.get(p.id) ?? p.id;
        const now = new Map([...here].map(([t, h]) => [to.get(t) ?? t, h])); here.clear(); for (const [t, h] of now) here.set(t, h);
      }
      for (const t of here.keys()) before.add(t);
      for (const [t, h] of here) if (h.looks.length) {
        if (!known.has(t)) known.set(t, []);
        known.get(t).push([h.looks.map(x => x[1]), [...here].filter(([o]) => o !== t).map(([, o]) => o.looks.filter(([f]) => h.at.has(f)).map(x => x[1])).filter(x => x.length > 1)]);
      }
    });
    for (const ppl of out) for (const p of ppl) delete p.look;
    out.byLooks = true;
    out.doubts = doubts.filter(d => !out.picked.size || out.picked.has(d.who));
    return out;
  }
