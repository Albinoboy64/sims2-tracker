/* The writing in a photo turned into made-up lettering in the spirit of Simlish (owner, 28 Dec 2026). Opened by maker.js for a picture
   the player has chosen: StudioSimlish.open(canvas) gives the new picture as a canvas, or null. Everything happens on this page.
   A small text finder says where writing is (PaddleOCR's PP-OCRv4 detection model, Apache 2.0, vendor/onnx; it can't read it); the
   letters' own strokes are painted out from what's round them; and as many letters of our own alphabet go in their place, the same
   height, weight, colour and slope. It isn't a translation: Simlish has no meanings. The alphabet is ours: neither the game's
   lettering nor any font. Good on screens, printed signs and plain lettering; poor on crowded shop fronts, carved letters and
   writing over a busy background, so the player can leave any piece as it was. */
"use strict";
(() => {
  if (window.StudioSimlish) return;
  const canvasOf = (w, h) => Object.assign(document.createElement("canvas"), {width: w, height: h});
  const wait = ms => new Promise(r => setTimeout(r, ms));
  // ---- the alphabet: 26 letters in a 1 by 1 box, y down. A stroke is a list of points, an arc (a: cx, cy, rx, ry, from, to in degrees) or a dot (d)
  const a = (...v) => ({a: v}), d = (x, y) => ({d: [x, y]});
  const LETTERS = [
    [[[.15, 1], [.15, 0]], a(.15, .3, .6, .3, -90, 90)],
    [a(.5, .5, .4, .5, 40, 320), [[.5, .3], [.5, .7]]],
    [[[.1, 0], [.9, 0]], [[.5, 0], [.5, 1]], [[.2, 1], [.8, 1]]],
    [[[.1, 1], [.5, 0], [.9, 1]], [[.5, .45], [.5, 1]]],
    [a(.5, .3, .35, .3, 0, 360), [[.5, .6], [.5, 1]]],
    [[[.15, 0], [.15, 1], [.85, 1]], [[.5, .2], [.85, .55]]],
    [[[.1, 0], [.9, 0], [.1, 1], [.9, 1]], [[.3, .5], [.7, .5]]],
    [a(.5, .5, .4, .5, -90, 90), [[.5, 0], [.15, 0]], [[.5, 1], [.15, 1]], [[.15, .5], [.6, .5]]],
    [[[.2, 0], [.2, 1]], [[.8, 0], [.8, 1]], [[.2, .25], [.8, .75]]],
    [a(.5, .65, .38, .35, 0, 360), [[.5, 0], [.5, .3]]],
    [[[.1, 0], [.5, 1], [.9, 0]], [[.3, .2], [.7, .2]]],
    [a(.5, 0, .4, .7, 0, 180), [[.1, 1], [.9, 1]]],
    [[[.15, 1], [.15, 0], [.85, 0], [.85, .55]], d(.5, .6)],
    [a(.5, .28, .32, .28, 90, 360), a(.5, .75, .35, .25, -90, 180)],
    [[[.1, .5], [.9, .5]], [[.5, 0], [.5, 1]], a(.5, .5, .4, .5, 180, 270)],
    [[[.15, 0], [.15, 1]], [[.15, .5], [.85, 0]], [[.15, .5], [.85, 1]], d(.75, .5)],
    [a(.5, .5, .4, .5, 130, 410)],
    [[[.1, 1], [.1, .3]], a(.5, .3, .4, .3, 180, 360), [[.9, .3], [.9, 1]], [[.5, .4], [.5, 1]]],
    [[[.1, 0], [.9, 0], [.5, .5], [.9, 1], [.1, 1]]],
    [[[.5, 0], [.5, 1]], a(.5, .35, .38, .3, 180, 360), [[.25, 1], [.75, 1]]],
    [[[.15, 0], [.15, .6]], a(.5, .6, .35, .4, 180, 0), [[.85, .6], [.85, 0]], d(.5, .25)],
    [[[.1, 0], [.9, 1]], [[.9, 0], [.1, 1]], [[.1, 0], [.9, 0]]],
    [a(.35, .5, .25, .5, 0, 360), [[.6, .5], [.95, .5]]],
    [[[.1, 1], [.5, 0], [.9, 1], [.1, 1]]],
    [[[.85, 0], [.15, 0], [.15, 1]], [[.15, .45], [.7, .45]], a(.7, .72, .2, .27, -90, 90)],
    [[[.15, .15], [.85, .15]], a(.5, .6, .38, .4, 0, 360)]];
  const WIDE = .62, GAP = .16, SPACE = .45;   // (a letter, the gap after it and a space, in heights)
  const pointsOf = s => Array.isArray(s) ? s : Array.from({length: 15}, (_, k) => { const [cx, cy, rx, ry, f, t] = s.a, r = (f + (t - f) * k / 14) * Math.PI / 180; return [cx + rx * Math.cos(r), cy + ry * Math.sin(r)]; });
  // the same numbers every time for the same seed, so a preview is the picture that's used
  const chance = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  // letters (0 to 25, -1 a space) for a line `long` heights long: words of three to eight
  function wording(long, seed) {
    const r = chance(seed), n = Math.max(1, Math.round((long + GAP) / (WIDE + GAP))), out = [];
    let left = n, word = 0, most = 3 + Math.floor(r() * 6);
    while (left > 0) {
      if (word >= most && left > 2) { out.push(-1); word = 0; most = 3 + Math.floor(r() * 6); left -= .6; continue; }
      out.push(Math.floor(r() * 26)); word++; left--;
    }
    return out;
  }

  // ---- where the writing is
  let model = null;
  async function finder() {   // (the model in a worker, kept for the next picture; a failure isn't)
    return model ||= (async () => {
      const w = new Worker("/studio/ortworker.js", {type: "module"}), pend = new Map();
      let n = 0;
      const ask = (msg, move = []) => new Promise((ok, no) => { pend.set(++n, [ok, no]); w.postMessage({id: n, ...msg}, move); });
      w.onmessage = e => { const p = pend.get(e.data?.id); pend.delete(e.data?.id); if (p) e.data.err ? p[1](new Error(e.data.err)) : p[0](e.data); };
      w.onerror = e => { e.preventDefault?.(); for (const p of pend.values()) p[1](new Error("the text finder stopped")); pend.clear(); model = null; };
      try { await ask({op: "init", model: "/studio/lib/ppocr_v4_det.onnx"}); } catch (e) { w.terminate(); throw e; }
      return async (data, dims) => (await ask({op: "run", data, dims}, [data.buffer])).out;
    })().catch(e => { model = null; throw e; });
  }
  // the smallest rectangle round some points, at any slope: {cx, cy, w, h, t (radians, w's direction)}
  function tightBox(pts) {
    pts = [...pts].sort((p, q) => p[0] - q[0] || p[1] - q[1]);
    const side = list => { const o = []; for (const p of list) { while (o.length > 1 && (o.at(-1)[0] - o.at(-2)[0]) * (p[1] - o.at(-2)[1]) - (o.at(-1)[1] - o.at(-2)[1]) * (p[0] - o.at(-2)[0]) <= 0) o.pop(); o.push(p); } o.pop(); return o; };
    const hull = pts.length < 3 ? pts : [...side(pts), ...side([...pts].reverse())];
    let best = null;
    for (let k = 0; k < hull.length; k++) {
      const p = hull[k], q = hull[(k + 1) % hull.length], t = Math.atan2(q[1] - p[1], q[0] - p[0]), c = Math.cos(t), s = Math.sin(t);
      let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (const [x, y] of hull) { const u = x * c + y * s, v = y * c - x * s; if (u < x0) x0 = u; if (u > x1) x1 = u; if (v < y0) y0 = v; if (v > y1) y1 = v; }
      const w = x1 - x0, h = y1 - y0;
      if (!best || w * h < best.w * best.h) { const u = (x0 + x1) / 2, v = (y0 + y1) / 2; best = {cx: u * c - v * s, cy: u * s + v * c, w, h, t}; }
    }
    return best;
  }
  // the finder's map (how likely each point is to be in the middle of writing) as boxes in the picture's own pixels: {x, y (its top left), w, h, t}
  function boxesFrom(map, nw, nh, W, H) {
    const seen = new Uint8Array(nw * nh), out = [], ON = .3, SURE = .5, GROW = 1.6;
    for (let start = 0; start < map.length; start++) {
      if (seen[start] || map[start] <= ON) continue;
      const heap = [start], edge = [];
      let sum = 0, n = 0;
      seen[start] = 1;
      while (heap.length) {
        const k = heap.pop(), x = k % nw, y = (k - x) / nw;
        let rim = false;
        sum += map[k]; n++;
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          const u = x + dx, v = y + dy, j = v * nw + u;
          if (u < 0 || v < 0 || u >= nw || v >= nh || map[j] <= ON) { rim = true; continue; }
          if (!seen[j]) { seen[j] = 1; heap.push(j); }
        }
        if (rim) edge.push([x, y]);
      }
      if (sum / n < SURE || edge.length < 3) continue;
      const b = tightBox(edge);
      if (Math.min(b.w, b.h) < 3) continue;
      const grow = b.w * b.h * GROW / (b.w + b.h);   // (the finder marks the middle of a line: out to its edges again)
      const c = Math.cos(b.t), s = Math.sin(b.t), sx = W / nw, sy = H / nh, hw = (b.w + grow) / 2, hh = (b.h + grow) / 2;
      // (its two sides in the picture's own pixels; the long one along the writing, left to right, or upward if it stands on end)
      let e = [c * hw * sx, s * hw * sy], f = [-s * hh * sx, c * hh * sy];
      if (Math.hypot(...e) < Math.hypot(...f)) [e, f] = [f, e];
      if (e[0] < 0 && Math.abs(e[0]) > .2 * Math.abs(e[1]) || Math.abs(e[0]) <= .2 * Math.abs(e[1]) && e[1] > 0) e = e.map(v => -v);
      const w = 2 * Math.hypot(...e), h = 2 * Math.hypot(...f), t = Math.atan2(e[1], e[0]), X = (b.cx + .5) * sx, Y = (b.cy + .5) * sy, C = Math.cos(t), D = Math.sin(t);
      out.push({x: X - C * w / 2 + D * h / 2, y: Y - D * w / 2 - C * h / 2, w, h, t, sure: sum / n});
    }
    return out;
  }
  // a see-through picture on what its writing shows up against: white, or black when what's in it is light
  function flat(cv) {
    const out = canvasOf(cv.width, cv.height), g = out.getContext("2d", {willReadFrequently: true}), px = cv.getContext("2d").getImageData(0, 0, cv.width, cv.height).data;
    let light = 0, n = 0, clear = false;
    for (let k = 0; k < px.length; k += 4) if (px[k + 3] < 128) clear = true; else { n++; light += .299 * px[k] + .587 * px[k + 1] + .114 * px[k + 2]; }
    g.fillStyle = clear && light > 170 * n ? "#000" : "#fff"; g.fillRect(0, 0, cv.width, cv.height); g.drawImage(cv, 0, 0);
    return out;
  }
  async function find(cv) {
    const f = Math.min(1, 960 / Math.max(cv.width, cv.height)), nw = Math.max(32, Math.round(cv.width * f / 32) * 32), nh = Math.max(32, Math.round(cv.height * f / 32) * 32);
    const small = canvasOf(nw, nh), g = small.getContext("2d", {willReadFrequently: true});
    g.imageSmoothingQuality = "high"; g.drawImage(cv, 0, 0, nw, nh);
    const px = g.getImageData(0, 0, nw, nh).data, N = nw * nh, x = new Float32Array(3 * N), M = [.485, .456, .406], D = [.229, .224, .225];
    for (let k = 0; k < N; k++) for (let c = 0; c < 3; c++) x[c * N + k] = (px[4 * k + 2 - c] / 255 - M[c]) / D[c];   // (blue first, as it was taught)
    return boxesFrom(await (await finder())(x, [1, 3, nh, nw]), nw, nh, cv.width, cv.height);
  }

  // ---- one piece of writing: which of its points are letters, and what they're like. null: too faint to tell from what's behind it;
  // false: not writing at all
  function lettersIn(px, W, H, b) {
    const w = Math.max(8, Math.round(b.w)), h = Math.max(6, Math.round(b.h)), c = Math.cos(b.t), s = Math.sin(b.t), grey = new Uint8Array(w * h), at = new Int32Array(w * h);
    for (let v = 0; v < h; v++) for (let u = 0; u < w; u++) {
      const x = Math.max(0, Math.min(W - 1, Math.round(b.x + c * (u + .5) - s * (v + .5) - .5))), y = Math.max(0, Math.min(H - 1, Math.round(b.y + s * (u + .5) + c * (v + .5) - .5))), k = y * W + x;
      at[v * w + u] = k; grey[v * w + u] = .299 * px[4 * k] + .587 * px[4 * k + 1] + .114 * px[4 * k + 2] + .001;
    }
    const hist = new Uint32Array(256), n = w * h;
    let all = 0;
    for (const v of grey) { hist[v]++; all += v; }
    let cut = 0, best = -1, n0 = 0, s0 = 0;   // (Otsu's way: the brightness that parts the two best)
    for (let t = 0; t < 256; t++) {
      n0 += hist[t]; s0 += t * hist[t];
      if (!n0 || n0 === n) continue;
      const m = s0 / n0 - (all - s0) / (n - n0), k = n0 * (n - n0) * m * m;
      if (k > best) { best = k; cut = t; }
    }
    let rim = 0, light = 0, dark = 0;
    for (let v = 0; v < h; v++) for (let u = 0; u < w; u++) { const k = v * w + u; if (grey[k] <= cut) dark++; if (!v || v === h - 1 || !u || u === w - 1) { rim++; light += grey[k] > cut; } }
    // (what's behind them is the box's edge and what's a little way outside it: heavy letters fill most of the edge)
    let ring = 0, bright = 0;
    for (const v of [-.35 * h - 1, 1.35 * h]) for (let u = 0; u < w; u++) {
      const x = Math.round(b.x + c * (u + .5) - s * (v + .5) - .5), y = Math.round(b.y + s * (u + .5) + c * (v + .5) - .5), k = 4 * (y * W + x);
      if (x >= 0 && y >= 0 && x < W && y < H) { ring++; bright += Math.floor(.299 * px[k] + .587 * px[k + 1] + .114 * px[k + 2] + .001) > cut; }
    }
    let ink = .8 * light / rim + 1.25 * (ring > w / 2 ? bright / ring : light / rim) + 1.2 * ((n - dark) / n - .5) > 1 ? 0 : 1;   // (0: the letters are the dark ones)
    const many = i => i ? n - dark : dark;
    if ((many(ink) > .92 * n || many(ink) < 8) && many(1 - ink) >= 8 && many(1 - ink) <= .6 * n) ink = 1 - ink;
    if (many(ink) < 8 || many(ink) > .92 * n) return false;
    const on = new Uint8Array(n), cols = new Uint32Array(w), rows = new Uint32Array(h), vals = [[], [], []], sides = [[], []];
    for (let k = 0; k < n; k++) {
      const is = (grey[k] > cut) === !!ink;
      sides[is ? 0 : 1].push(grey[k]);
      if (!is) continue;
      on[k] = 1; cols[k % w]++; rows[Math.floor(k / w)]++;
      for (let q = 0; q < 3; q++) vals[q].push(px[4 * at[k] + q]);
    }
    const mid = (l, f = .5) => l.sort((p, q) => p - q)[Math.min(l.length - 1, Math.floor(l.length * f))];
    const apart2 = Math.abs(mid(sides[0]) - mid(sides[1])), step = Math.max(2, Math.round(.04 * h)), edge = [];
    // (how sharp its edges are: how much of the way from its colour to what's behind it they go within a few points)
    for (let v = 0; v < h; v++) for (let u = step; u < w - step; u++) { const k = v * w + u; if (on[k] !== on[k - 1]) edge.push(Math.abs(grey[k + step - 1] - grey[k - step])); }
    const sharp = edge.length ? mid(edge) / Math.max(1, apart2) : 1;
    // how thick the strokes are: how far each point of a letter is from its edge
    const far = new Float32Array(n);
    for (let k = 0; k < n; k++) { if (!on[k]) continue; const x = k % w, y = (k - x) / w; far[k] = Math.min(x && y ? far[k - w - 1] + 1.41 : 1, y ? far[k - w] + 1 : 1, x ? far[k - 1] + 1 : 1, y && x < w - 1 ? far[k - w + 1] + 1.41 : 1); }
    const depth = [];
    for (let k = n - 1; k >= 0; k--) { if (!on[k]) continue; const x = k % w, y = (k - x) / w; far[k] = Math.min(far[k], x < w - 1 && y < h - 1 ? far[k + w + 1] + 1.41 : 1, y < h - 1 ? far[k + w] + 1 : 1, x < w - 1 ? far[k + 1] + 1 : 1, x && y < h - 1 ? far[k + w - 1] + 1.41 : 1); depth.push(far[k]); }
    const span = (l, least) => { let p = l.findIndex(v => v > least), q = l.length - 1; while (q > p && l[q] <= least) q--; return p < 0 ? [0, l.length - 1] : [p, q]; };
    const [left, right] = span(cols, .02 * h);
    // (up and down: the band of rows with plenty of ink round the middle one, so a line above or below that leans into the box isn't counted)
    const plenty = .15 * mid([...rows], .85);
    let top = Math.floor(h / 2), foot = top;
    for (let r = 0; r < h / 3 && rows[top] <= plenty; r++) { const up = Math.floor(h / 2) - r, down = Math.floor(h / 2) + r; top = foot = rows[up] > plenty ? up : down; }
    while (top > 0 && rows[top - 1] > plenty) top--;
    while (foot < h - 1 && rows[foot + 1] > plenty) foot++;
    const high = Math.max(5, foot - top + 1), thick = 2 * mid(depth, .8);
    // (one solid shape, as a sun in the sky: the heaviest lettering's strokes are about a quarter of its height. Soft small print runs together to
    // half of it or more, so a row much longer than it's high has to be solid nearly all through: 2257)
    if (thick > (right - left < 1.8 * high ? .45 : .7) * high && h > 16) return false;
    // (2247: a plain shaded picture isn't faint writing; 2278: a crisp row of thin strokes is, however faint)
    if (apart2 < 45) return sharp < .5 || apart2 < 20 && !(right - left > 2.5 * high && thick < .28 * high) ? false : null;
    return {w, h, on, top, left, high, long: Math.max(5, right - left + 1), thick, colour: vals.map(l => mid(l)), cut, ink, sharp};
  }
  // (2210, 2246) the finder can take a face for writing, so the photo Sims' own models say where the heads are: [{x, y, r}], in the picture's points.
  // Each in a worker that's closed after; one that can't start finds none
  async function heads(cv) {
    const look = async (first, then) => {
      const w = new Worker("/studio/mpworker.js", {type: "module"});
      const ask = (msg, give = []) => new Promise((ok, no) => {
        const tm = setTimeout(() => no(new Error("no answer")), 20000), done = f => v => { clearTimeout(tm); f(v); };
        w.onmessage = e => done(e.data.err ? no : ok)(e.data.err ? new Error(e.data.err) : e.data); w.onerror = e => { e.preventDefault?.(); done(no)(new Error("it stopped")); }; w.postMessage({id: 1, ...msg}, give);
      });
      try { await ask(first); const bmp = await createImageBitmap(cv); return await ask({...then, bmp}, [bmp]); }
      catch (e) { console.warn("Simlish, looking for heads:", e); return {}; } finally { w.terminate(); }
    };
    const [f, p] = await Promise.all([
      look({op: "make", kind: "FaceLandmarker", options: {baseOptions: {modelAssetPath: "/studio/lib/face_landmarker.task", delegate: "CPU"}, runningMode: "IMAGE", numFaces: 5, minFaceDetectionConfidence: .4}}, {op: "run", fn: "detect"}),
      look({op: "init", mode: "IMAGE", numPoses: 6, heavy: false}, {op: "detect"})]);
    const round = (pts, by, least = 0) => { const xs = pts.map(q => q[0] * cv.width), ys = pts.map(q => q[1] * cv.height), x = (Math.min(...xs) + Math.max(...xs)) / 2, y = (Math.min(...ys) + Math.max(...ys)) / 2; return {x, y, r: Math.max(least, by * Math.max(...xs.map((v, k) => Math.hypot(v - x, ys[k] - y))))}; };
    return [...(f.got?.faceLandmarks || []).map(L => round(L.map(q => [q.x, q.y]), 1.05)),
      ...(p.img || []).map(L => round(L.slice(0, 11), 1.7, .45 * Math.hypot((L[11][0] - L[12][0]) * cv.width, (L[11][1] - L[12][1]) * cv.height)))];   // (nose, eyes, ears and mouth, or by the shoulders for a side view)
  }
  // (2209) the finder marks large letters short, leaving their tops outside: the box made taller, or longer, line by line for as long as
  // the letters' strokes go on into it. As it was on a side where they don't stop (they run into something of their own colour)
  function whole(px, W, H, b, L) {
    if (!L) return b;
    const c = Math.cos(b.t), s = Math.sin(b.t), wide = b.w / L.w, tall = b.h / L.h;
    const inkAt = (u, v) => {
      const x = Math.round(b.x + c * (u + .5) * wide - s * (v + .5) * tall - .5), y = Math.round(b.y + s * (u + .5) * wide + c * (v + .5) * tall - .5), j = 4 * (y * W + x);
      return x >= 0 && y >= 0 && x < W && y < H && (Math.floor(.299 * px[j] + .587 * px[j + 1] + .114 * px[j + 2] + .001) > L.cut) === !!L.ink;
    };
    // side: how many points along it; at(p, k): point p, k lines out from its edge (0 the last one inside); far: at most; most: more ink than this and it isn't letters
    const more = (side, at, far, most) => {
      let was = Uint8Array.from({length: side}, (_, p) => +inkAt(...at(p, 0)));
      for (let k = 1; k <= far; k++) {
        const now = new Uint8Array(side);
        let n = 0;
        for (let p = 0; p < side; p++) if (!now[p] && (was[p] || p && was[p - 1] || p < side - 1 && was[p + 1]) && inkAt(...at(p, k))) { let q = p; while (q && !now[q - 1] && inkAt(...at(q - 1, k))) q--; for (; q < side && inkAt(...at(q, k)); q++) if (!now[q]) { now[q] = 1; n++; } }
        if (!n) return k > 1 ? k : 0;   // (and one line of what's behind them)
        if (n > most) return 0;
        was = now;
      }
      return 0;
    };
    const w = L.w - 1, h = L.h - 1, up = more(L.w, (p, k) => [p, -k], .6 * L.h, .97 * L.w), down = more(L.w, (p, k) => [p, h + k], .6 * L.h, .97 * L.w);
    const left = more(L.h, (p, k) => [-k, p], .5 * L.h, L.h), right = more(L.h, (p, k) => [w + k, p], .5 * L.h, L.h);
    return up || down || left || right ? {...b, x: b.x + s * up * tall - c * left * wide, y: b.y - c * up * tall - s * left * wide, w: b.w + (left + right) * wide, h: b.h + (up + down) * tall} : b;
  }

  // ---- the letters painted out: each point filled from the known ones round it, the nearest counting most (coarse to fine), with the
  // grain of what's round it put back, so a patch on wood or paper doesn't look polished
  function paintOut(px, W, H, hide) {
    const levels = [];
    let w = W, h = H, col = new Float32Array(3 * W * H), know = new Float32Array(W * H);
    const solid = new Uint8Array(W * H).fill(1), thin = new Uint8Array(W * H);   // (2208: a see-through picture's points: filled as see-through as those beside them)
    for (let k = 0; k < W * H; k++) if (!hide[k]) { know[k] = 1; for (let c = 0; c < 3; c++) col[3 * k + c] = px[4 * k + c]; if (px[4 * k + 3] < 128) solid[k] = 0; }
    if (solid.includes(0)) {
      const near = [];   // (nearest known point first: whether it's see-through)
      for (let k = 0; k < W * H; k++) if (!hide[k]) { const x = k % W; if (x && hide[k - 1] || x < W - 1 && hide[k + 1] || k >= W && hide[k - W] || k < W * (H - 1) && hide[k + W]) near.push(k); }
      const got = new Uint8Array(W * H);
      for (let q = 0; q < near.length; q++) { const k = near[q], x = k % W; for (const j of [x ? k - 1 : -1, x < W - 1 ? k + 1 : -1, k - W, k + W]) if (j >= 0 && j < W * H && hide[j] && !got[j]) { got[j] = 1; thin[j] = hide[k] ? thin[k] : +!solid[k]; near.push(j); } }
    }
    levels.push({w, h, col, know});
    while (Math.max(w, h) > 1) {
      const p = levels.at(-1), nw = Math.ceil(w / 2), nh = Math.ceil(h / 2), nc = new Float32Array(3 * nw * nh), nk = new Float32Array(nw * nh);
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        const k = y * w + x, j = (y >> 1) * nw + (x >> 1), a1 = p.know[k];
        if (!a1) continue;
        nk[j] += a1; for (let c = 0; c < 3; c++) nc[3 * j + c] += a1 * p.col[3 * k + c];
      }
      for (let j = 0; j < nw * nh; j++) if (nk[j]) { for (let c = 0; c < 3; c++) nc[3 * j + c] /= nk[j]; nk[j] = Math.min(1, nk[j]); }
      levels.push({w: nw, h: nh, col: nc, know: nk}); w = nw; h = nh;
    }
    for (let l = levels.length - 2; l >= 0; l--) {
      const f = levels[l], g = levels[l + 1];
      for (let y = 0; y < f.h; y++) for (let x = 0; x < f.w; x++) {
        const k = y * f.w + x, a1 = f.know[k];
        if (a1 >= 1) continue;
        const u = Math.max(0, Math.min(g.w - 1, (x - .5) / 2)), v = Math.max(0, Math.min(g.h - 1, (y - .5) / 2)), x0 = Math.floor(u), y0 = Math.floor(v), x1 = Math.min(g.w - 1, x0 + 1), y1 = Math.min(g.h - 1, y0 + 1), fu = u - x0, fv = v - y0;
        for (let c = 0; c < 3; c++) {
          const t = (g.col[3 * (y0 * g.w + x0) + c] * (1 - fu) + g.col[3 * (y0 * g.w + x1) + c] * fu) * (1 - fv) + (g.col[3 * (y1 * g.w + x0) + c] * (1 - fu) + g.col[3 * (y1 * g.w + x1) + c] * fu) * fv;
          f.col[3 * k + c] = a1 * f.col[3 * k + c] + (1 - a1) * t;
        }
      }
    }
    const f = levels[0].col, r = chance(7), soft = new Float32Array(W * H);
    // (the grain: how far known points are from the mean of those beside them, carried into the patch as it was found nearby)
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const k = y * W + x;
      if (hide[k]) { soft[k] = x ? soft[k - 1] * .98 : 0; continue; }
      const l = x ? k - 1 : k, q = x < W - 1 ? k + 1 : k, e = hide[l] || hide[q] ? null : Math.abs(px[4 * k + 1] - (px[4 * l + 1] + px[4 * q + 1]) / 2);
      soft[k] = (x ? soft[k - 1] : e || 0) * .95 + (e === null ? (x ? soft[k - 1] : 0) : Math.min(e, 12)) * .05;
    }
    for (let k = 0; k < W * H; k++) if (hide[k]) { if (thin[k]) { px[4 * k + 3] = 0; continue; } const g = (r() + r() - 1) * 1.6 * soft[k]; for (let c = 0; c < 3; c++) px[4 * k + c] = Math.max(0, Math.min(255, f[3 * k + c] + g)); }
  }

  // ---- the whole picture. pieces: find's boxes with what's in them (`read`); those with `keep` are left as they are
  function redraw(cv, pieces, seed = 1) {
    const W = cv.width, H = cv.height, out = canvasOf(W, H), g = out.getContext("2d", {willReadFrequently: true});
    g.drawImage(cv, 0, 0);
    const go = pieces.filter(p => p.letters && !p.keep);
    if (!go.length) return out;
    const img = g.getImageData(0, 0, W, H), hide = new Uint8Array(W * H);
    for (const {box: b, letters: L} of go) {   // (the strokes and a little round them)
      const c = Math.cos(b.t), s = Math.sin(b.t), more = Math.max(2, Math.round(b.h * .11)), m2 = more * more, near = new Uint8Array(L.w * L.h);
      for (let k = 0; k < L.on.length; k++) {
        if (!L.on[k]) continue;
        const x = k % L.w, y = (k - x) / L.w;
        if (x && x < L.w - 1 && y && y < L.h - 1 && L.on[k - 1] && L.on[k + 1] && L.on[k - L.w] && L.on[k + L.w]) { near[k] = 1; continue; }
        for (let v = Math.max(0, y - more); v <= Math.min(L.h - 1, y + more); v++) for (let u = Math.max(0, x - more); u <= Math.min(L.w - 1, x + more); u++) if ((u - x) ** 2 + (v - y) ** 2 <= m2) near[v * L.w + u] = 1;
      }
      const xs = [b.x, b.x + c * b.w, b.x - s * b.h, b.x + c * b.w - s * b.h], ys = [b.y, b.y + s * b.w, b.y + c * b.h, b.y + s * b.w + c * b.h];
      for (let y = Math.max(0, Math.floor(Math.min(...ys))); y <= Math.min(H - 1, Math.ceil(Math.max(...ys))); y++) for (let x = Math.max(0, Math.floor(Math.min(...xs))); x <= Math.min(W - 1, Math.ceil(Math.max(...xs))); x++) {
        const dx = x + .5 - b.x, dy = y + .5 - b.y, u = Math.floor((c * dx + s * dy) * L.w / b.w), v = Math.floor((c * dy - s * dx) * L.h / b.h);
        if (u >= 0 && v >= 0 && u < L.w && v < L.h && near[v * L.w + u]) hide[y * W + x] = 1;
      }
    }
    paintOut(img.data, W, H, hide); g.putImageData(img, 0, 0);
    g.lineCap = g.lineJoin = "round";
    go.forEach(({box: b, letters: L}, k) => {
      const thick = Math.max(.07, Math.min(.2, L.thick / L.high)) * L.high, high = L.high - thick, words = wording(L.long / L.high, seed * 7919 + pieces.indexOf(go[k]) * 131 + 17);
      const long = words.reduce((t, q) => t + (q < 0 ? SPACE : WIDE + GAP), -GAP) * high, sx = Math.max(1, L.long - thick) / long;
      g.save(); g.translate(b.x, b.y); g.rotate(b.t); g.scale(b.w / L.w, b.h / L.h);
      g.strokeStyle = g.fillStyle = `rgb(${L.colour.join()})`; g.lineWidth = thick;
      let x = L.left + thick / 2;
      for (const q of words) {
        if (q < 0) { x += SPACE * high * sx; continue; }
        for (const st of LETTERS[q]) {
          g.beginPath();
          if (st.d) { g.arc(x + st.d[0] * WIDE * high * sx, L.top + thick / 2 + st.d[1] * high, thick * .75, 0, 7); g.fill(); continue; }
          pointsOf(st).forEach(([u, v], j) => g[j ? "lineTo" : "moveTo"](x + u * WIDE * high * sx, L.top + thick / 2 + v * high)); g.stroke();
        }
        x += (WIDE + GAP) * high * sx;
      }
      g.restore();
    });
    return out;
  }
  async function read(cv, them = null) {   // (them: where the heads are, looked for when not given)
    const W = cv.width, H = cv.height, on = flat(cv), boxes = await find(on), px = on.getContext("2d").getImageData(0, 0, W, H).data;
    them ||= boxes.length ? await heads(on) : [];
    return apart(boxes.sort((p, q) => p.y - q.y || p.x - q.x).map(b => {
      const x = b.x + (Math.cos(b.t) * b.w - Math.sin(b.t) * b.h) / 2, y = b.y + (Math.sin(b.t) * b.w + Math.cos(b.t) * b.h) / 2, over = them.some(h => Math.hypot(h.x - x, h.y - y) < h.r);
      const L = lettersIn(px, W, H, b), box = whole(px, W, H, b, L);
      const all = box === b ? L : lettersIn(px, W, H, box);
      const got = all === null ? L : all;
      // (its middle on someone's head, large with soft edges, or large, less than crisp and touching a head: it may be skin, hair or cloth, so it's
      // left as it is until it's clicked, 2246. On a head, soft edges are the face's own, and a crisp row much longer than it's high is a title, 2256)
      // (2277: a soft one is held back too, not left out, when the finder is as sure of it as it is of plain words, and it's a row, at least twice as wide as it's high; or surer still, whatever its shape: "OK", "Gym")
      const row = got && (got.sharp >= .5 || b.sure >= .97 && b.w > 2 * b.h || b.sure >= .993), face = over && !row, title = got && got.sharp >= .75 && got.long > 2.5 * got.high && b.h >= 30 && b.w > 2 * b.h;   // (its box too: a cheek's was square)
      const touches = them.some(h => { const x = h.x - b.x, y = h.y - b.y, u = Math.cos(b.t) * x + Math.sin(b.t) * y, v = Math.cos(b.t) * y - Math.sin(b.t) * x; return b.h > .5 * h.r && Math.hypot(u - Math.max(0, Math.min(b.w, u)), v - Math.max(0, Math.min(b.h, v))) < h.r; });
      return {box: all === null ? b : box, letters: face ? false : got, keep: !!got && (over && !title || touches && got.sharp < .75 || b.h >= 60 && got.sharp < .5)};
    }).filter(p => p.letters !== false));
  }
  // lines close together: each no taller than leaves a gap to the next
  function apart(pieces) {
    const mid = ({box: b, letters: L}) => { const u = b.w / 2, v = (L.top + L.high / 2) * b.h / L.h; return [b.x + Math.cos(b.t) * u - Math.sin(b.t) * v, b.y + Math.sin(b.t) * u + Math.cos(b.t) * v]; };
    const all = pieces.filter(p => p.letters), at = all.map(mid);
    const room = all.map((p, k) => { const c = Math.cos(p.box.t), s = Math.sin(p.box.t); let least = 1e9;
      all.forEach((q, j) => { if (j === k) return; const x = at[j][0] - at[k][0], y = at[j][1] - at[k][1], along = Math.abs(c * x + s * y), off = Math.abs(c * y - s * x); if (Math.cos(q.box.t - p.box.t) > .9 && along < (p.box.w + q.box.w) * .45 && off > .35 * Math.min(p.box.h, q.box.h)) least = Math.min(least, off); });
      return least; });
    all.forEach((p, k) => { const L = p.letters, most = Math.max(5, .72 * room[k] * L.h / p.box.h); if (L.high > most) { L.top += (L.high - most) / 2; L.high = most; } });
    return pieces;
  }

  // ---- the window: the picture as it would be, each piece of writing a button that puts the real writing back
  // changed: the picture has Simlish in it now, so using it with every piece real is a change too (2248)
  async function open(cv, changed = false) {
    let pieces = null, seed = 1, now = null, err = "";
    const asked = window.ask({title: "Writing into Simlish", ok: "Use it", html: `<div id="slBody"><p class="hint" role="status">${progHtml(null, "Looking for writing")}</p></div>`});
    const body = document.querySelector("#slBody"), ok = document.querySelector("#askOk");
    if (ok) ok.disabled = true;
    const draw = () => {
      const show = body.querySelector("canvas"), g = show.getContext("2d");
      now = redraw(cv, pieces, seed); g.clearRect(0, 0, show.width, show.height); g.drawImage(now, 0, 0);
      const n = pieces.filter(p => p.letters && !p.keep).length;
      ok.disabled = !n && !changed;
      body.querySelector("#slSay").textContent = n ? `${n} piece${n === 1 ? "" : "s"} of writing changed. Click one to put its real writing back.` : `${changed ? "All the real writing is back" : "Nothing is changed"}. Click a piece to change it.`;
      const left = unsure.filter(p => p.keep).length, said = body.querySelector("#slUnsure");   // (2268: not those clicked since)
      said.hidden = !left; said.textContent = `${left} ${left === 1 ? "piece" : "pieces"} may not be writing, so ${left === 1 ? "it's" : "they're"} left as ${left === 1 ? "it is" : "they are"}. Click ${left === 1 ? "it" : "one"} to change it.`;
      body.querySelectorAll("[data-sl]").forEach(b => { const p = pieces[+b.dataset.sl]; b.setAttribute("aria-pressed", String(!p.keep)); });
    };
    try { pieces = await read(cv); await wait(0); } catch (e) { err = String(e?.message || e); }
    if (!body.isConnected) return null;   // (closed meanwhile)
    const can = (pieces || []).map((p, k) => [p, k]).filter(([p]) => p.letters), faint = (pieces || []).length - can.length, unsure = can.map(([p]) => p).filter(p => p.keep);
    if (err || !can.length) {
      body.innerHTML = `<p${err ? ' class="err" role="alert"' : ""}>${err ? `Couldn't look for writing: ${esc(err.replace(/\.$/, ""))}. Try again.` : faint ? "There's writing here, but it's too faint to change." : "No writing was found in this picture."}</p>`;
      await asked; return null;
    }
    const pc = v => (100 * v).toFixed(2) + "%";
    body.innerHTML = `<div class="sl-pic" style="aspect-ratio:${cv.width}/${cv.height};max-width:min(100%, ${Math.round(56 * cv.width / cv.height)}vh)"><canvas width="${cv.width}" height="${cv.height}" role="img" aria-label="Your picture with its writing changed"></canvas>`
      + can.map(([{box: b}, k], j) => `<button type="button" data-sl="${k}" aria-pressed="true" aria-label="Piece ${j + 1} of writing in Simlish" style="left:${pc(b.x / cv.width)};top:${pc(b.y / cv.height)};width:${pc(b.w / cv.width)};height:${pc(b.h / cv.height)};transform:rotate(${b.t.toFixed(4)}rad)"></button>`).join("") + `</div>`
      + `<p class="hint" id="slSay" role="status"></p>` + (faint ? `<p class="hint">${faint} more ${faint === 1 ? "is" : "are"} too faint to change.</p>` : "")
      + `<p class="hint" id="slUnsure" hidden></p>`
      + `<p><button type="button" class="btn small" id="slOther">Different letters</button></p>`
      + `<p class="hint">Screens, printed signs and plain lettering come out best. Crowded shop fronts, curved or carved letters and writing over a busy background come out rough. The letters are the tracker's own, not the game's.</p>`;
    body.onclick = e => {
      const b = e.target.closest("[data-sl]");
      if (b) { const p = pieces[+b.dataset.sl]; p.keep = !p.keep; draw(); }
      else if (e.target.closest("#slOther")) { seed++; draw(); }
    };
    draw();
    return await asked ? pieces.some(p => p.letters && !p.keep) ? now : cv : null;   // (cv itself: all of it real)
  }
  window.StudioSimlish = {open, read, redraw, boxesFrom, apart, lettersIn, whole, find, heads, wording, LETTERS};
})();
