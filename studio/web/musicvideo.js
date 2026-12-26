/* Sims 2 Tracker Studio: the music video maker (0.75), opened from Scene's File menu.

   A whole song (up to 5 minutes) copied onto the scene's Sims and saved as an MP4:
   1. The song: a video file, kept by the tracker (studio/musicvideo.py) so a long job can carry on another day. Its
      cuts are found as Copy movement finds them (findCuts).
   2. Cast once: the player clicks each performer once and says which Sim plays them.
   3. Found in every shot by their look: three frames of each shot, the people in them (the photo pose model), linked
      from frame to frame, and each described by two person re-identification models (OSNet-AIN and OSNet, in
      vendor/onnx: LICENSE-osnet.txt), the colours of their clothes and hair (colourOf, as light-free shares of red,
      green and blue) and their face where it's big enough (SFace). Measured on two hand-labelled music videos
      (STAGE_LEDGER.md, 0.75): any one of these alone is wrong too often; together, with the bar for "sure" set from
      each song's own spread of scores between people seen in the same frame (always different people), no more than
      about one choice in fifty is wrong or missed, and between a quarter and a half are asked.
   4. Asked only where it's unsure: the player clicks the person, or says they aren't in that shot.
   5. Made in parts of up to 24 seconds, ending at cuts where it can: each part's people found with the clicks and
      the sure picks as pins (bodyPoints), then each performer's movement (motionFrom) and the camera (cameraFrom,
      from the shot's first performer), each kept by the tracker as it's done. Stopped or closed: it carries on from
      the next part.
   6. Drawn at 720 or 1080 lines, 30 frames a second, in a view of its own (S3View, with a performer who isn't in a
      shot left out, and from 1.05 the scene's camera effects and captions over it; cuts between shots, or cross-fades
      if chosen: fadeAt), encoded in the page (WebCodecs, H.264) and written by the tracker as it goes, also carrying on
      where it stopped. The song's own sound goes in: from an MP4, its AAC samples copied exactly; from a WebM, its
      sound encoded as AAC.
   Everything happens on this PC; the video and the Sims never leave it. */
(() => {
  "use strict";
  const K = () => window.StudioScene.kit;
  // (STAGE_LEDGER 0.75: the setting measured on the page's own finds in both hand-labelled songs, the most sure picks
  // with no more than 2 choices in 100 wrong or missed on either; q95 is used when a song has too few people side by
  // side to measure its own)
  const MATCH = {ain: 0.7, market: 0.5, chroma: 0.5, chromaOff: 0.75, face: 0.25, faceOff: 0.3, above: 0, band: 0.3, margin: 0.05, q95: 1.1, minPairs: 20};
  const SAMPLES = [0.25, 0.5, 0.75], SHORT_SHOT = 0.4, PART_MAX = 24, PART_MIN = 4, OUT_FPS = 30, KEY_EVERY = 2 * OUT_FPS, PIECE = 2_000_000;
  const SIZES = {"720": [1280, 720], "1080": [1920, 1080]}, MAX_CAST = 6;
  const MAX_SECONDS = 300;
  const st = {p: null, id: "", blob: null, url: "", feats: null, job: null, box: null};

  // ---------------------------------------------------------------- small helpers
  const $q = s => st.box?.querySelector(s);
  // (8.37, item 30) the scene it's made in is kept with it as it starts, once the dancers are found and as it's made,
  // so Carry on can open its setting and dancers again; a scene the tracker won't keep never stops the music video
  const sceneNow = () => { try { return K().sceneDoc(); } catch { return null; } };
  const save = withScene => {
    const scene = withScene ? sceneNow() : null, plain = () => api("/api/studio/mv/save", {id: st.id, project: st.p});
    return scene ? api("/api/studio/mv/save", {id: st.id, project: st.p, scene}).catch(plain) : plain();
  };
  const b64 = u8 => { let s = ""; for (let q = 0; q < u8.length; q += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(q, q + 0x8000)); return btoa(s); };
  const why = e => errWhy(e) || "the tracker didn't answer";   // (D13: the page's own wording of a reason)
  const fmt = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
  const dot = (a, b) => { let s = 0; for (let k = 0; k < a.length; k++) s += a[k] * b[k]; return s; };
  const unit = v => { const n = Math.hypot(...v) || 1; return Float32Array.from(v, x => x / n); };
  const nameOf = w => { const c = st.p.cast[w], i = simIndex(c); return i >= 0 ? (K().act(i)?.sim?.first || K().simRec(i).name.split(" ")[0] || c.name) : c.name; };
  const simIndex = c => K().S.scene.sims.findIndex(r => r.guid === c.sim);
  const people = () => K().S.actors.map((a, i) => [i, a]).filter(([, a]) => a.sk && !K().isPet(a));
  // (8.37) the answers given since Find them, each kept as every shot's answers before it, for Back
  const askSnap = () => JSON.stringify(st.p.shots.map(sh => [sh.ans || null, sh.who || null]));
  async function askBack() {
    const was = st.answered?.pop();
    if (!was) return;
    JSON.parse(was).forEach(([ans, who], s) => { const sh = st.p.shots[s]; if (!sh) return; if (ans) sh.ans = ans; else delete sh.ans; if (who) sh.who = who; else delete sh.who; });
    st.p.stage = "ask";
    await save().catch(() => {});
    askStep();
  }
  const backBtn = () => st.answered?.length ? `<button type="button" class="btn" id="mvAskBack" title="Take back the last answer">Back</button>` : "";
  const shotAt = t => { const S2 = st.p.shots; let lo = 0, hi = S2.length - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (S2[m].t0 <= t) lo = m; else hi = m - 1; } return lo; };

  // ---------------------------------------------------------------- the look models (ONNX Runtime Web, as SFace)
  let reidP = null;
  const reidModels = () => (reidP ||= Promise.all(["osnet_ain_x1_0.onnx", "osnet_x1_0_market.onnx"].map(n => K().ortModel("/studio/mp/" + n)))
    .then(([ain, market]) => ({ain, market}), e => { reidP = null; throw e; }));   // (audit of 8.47, item 49: each in a worker)
  const MEAN = [0.485, 0.456, 0.406], SD = [0.229, 0.224, 0.225];
  const crop128 = document.createElement("canvas"); crop128.width = 128; crop128.height = 256;
  // both models' 512 numbers for one person: their box squeezed to 128 by 256, as the models were trained
  async function bodyFeatures(src, box) {
    const {ain, market} = await reidModels(), W = src.width, H = src.height;
    const g = crop128.getContext("2d", {willReadFrequently: true});
    g.fillStyle = "#000"; g.fillRect(0, 0, 128, 256);
    g.drawImage(src, box[0] * W, box[1] * H, Math.max(1, (box[2] - box[0]) * W), Math.max(1, (box[3] - box[1]) * H), 0, 0, 128, 256);
    const d = g.getImageData(0, 0, 128, 256).data, N = 128 * 256, raw = new Float32Array(3 * N), norm = new Float32Array(3 * N);
    for (let q = 0; q < N; q++) for (let c = 0; c < 3; c++) { const v = d[4 * q + c] / 255; raw[c * N + q] = v; norm[c * N + q] = (v - MEAN[c]) / SD[c]; }
    const [a, m] = await Promise.all([ain.run(norm, [1, 3, 256, 128]), market.run(raw, [1, 3, 256, 128])]);
    return {ain: unit(a), market: unit(m)};
  }
  // the face's features where it's big enough to tell (its head looked at close, as findFaces does), else null
  async function faceOf(src, img) {
    const W = src.width, H = src.height, head = img.slice(0, 11), xs = head.map(q => q[0] * W), ys = head.map(q => q[1] * H);
    const span = Math.max(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
    if (span < 24) return null;   // (a face under about 28 pixels across: too small to tell, as measured)
    const side = span * 2.6, cx = (Math.max(...xs) + Math.min(...xs)) / 2, cy = (Math.max(...ys) + Math.min(...ys)) / 2;
    const headCv = document.createElement("canvas"); headCv.width = headCv.height = 256;   // (its own: the answer about it comes later)
    const g = headCv.getContext("2d", {willReadFrequently: true});
    g.fillStyle = "#000"; g.fillRect(0, 0, 256, 256);
    g.drawImage(src, cx - side / 2, cy - side / 2, side, side, 0, 0, 256, 256);
    try {
      const fl = await K().faceModelOnce(), L = ((await fl.detect(headCv)).faceLandmarks || [])[0];
      return L ? await K().faceFeatures(headCv, L) : null;
    } catch { return null; }
  }
  // colours as shares of red, green and blue (the light on them left out), and how alike two people's are: 1 the same
  const chroma = col => col ? col.map(c => c ? (s => c.map(v => v / s))(Math.max(1, c[0] + c[1] + c[2])) : null) : null;
  const WT = [1, 0.6, 1, 0.7];
  const chromaAlike = (a, b) => {
    if (!a || !b) return null;
    const ds = [];
    for (let k = 0; k < 4; k++) if (a[k] && b[k]) ds.push(WT[k] * Math.hypot(a[k][0] - b[k][0], a[k][1] - b[k][1], a[k][2] - b[k][2]));
    return ds.length ? 1 - 4 * (0.75 * ds.reduce((x, y) => x + y, 0) / ds.length + 0.25 * Math.max(...ds)) : null;
  };
  // how alike two people look: the two body models, then colour and face where both show them (STAGE_LEDGER 0.75)
  function alike(A, B) {
    let v = MATCH.ain * dot(A.ain, B.ain) + MATCH.market * dot(A.market, B.market);
    const c = chromaAlike(A.chroma, B.chroma);
    if (c !== null) v += MATCH.chroma * (c - MATCH.chromaOff);
    if (A.face && B.face) v += MATCH.face * (dot(A.face, B.face) - MATCH.faceOff);
    return v;
  }

  // ---------------------------------------------------------------- the people in one frame
  // [{img (33 points 0-1), box (0-1, padded to the whole body), hip}], each at least 15% of the picture's height.
  // The pose model looks at a square picture, so in a wide frame it finds two or three of a row of five dancers: the
  // whole frame is looked at, then three overlapping squares across it (or down a tall one), and someone found twice
  // is kept once.
  // how tall someone would stand, in frame heights, from their points (0.86). Each part that keeps its length
  // whatever the pose gives a height by its usual share of a person's: the torso 0.302, shoulders 0.191, thigh and
  // shin 0.239 each, upper arm 0.153, nose above the shoulders 0.106, ear to ear 0.080 (measured on Vroom Vroom's
  // dancers where they stand straight and wholly in view, the upper quarter, as a part turned towards the camera only
  // looks shorter). The second largest is taken, so one stray point doesn't carry it; with the whole body in view,
  // its height over 0.93 (eyes to heels) counts as one more. Before, it was the box, which shrank as someone crouched,
  // so the camera drew back. Points outside view (the picture inside any black bars) are left out: the model only
  // guesses at them. On Vroom Vroom, half as unsteady within a shot, and within 6% of a standing height on average.
  function stature(img, asp, view = st.p?.view) {
    const [x0, y0, x1, y1] = view || [0, 0, 1, 1], in_ = (...ix) => ix.every(i => img[i] && img[i][0] >= x0 && img[i][0] <= x1 && img[i][1] >= y0 && img[i][1] <= y1);
    const d = (a, b) => Math.hypot((img[a][0] - img[b][0]) * asp, img[a][1] - img[b][1]);
    const mid = (a, b) => [(img[a][0] + img[b][0]) / 2, (img[a][1] + img[b][1]) / 2];
    const ys = img.map(q => q[1]), bh = Math.max(...ys) - Math.min(...ys), est = [];
    if (in_(11, 12)) {
      est.push(d(11, 12) / 0.191);
      if (in_(0)) est.push(Math.abs(mid(11, 12)[1] - img[0][1]) / 0.106);
      if (in_(23, 24)) { const s = mid(11, 12), h = mid(23, 24); est.push(Math.hypot((s[0] - h[0]) * asp, s[1] - h[1]) / 0.302); }
      if (in_(13, 14)) est.push(Math.max(d(11, 13), d(12, 14)) / 0.153);
    }
    if (in_(7, 8)) est.push(d(7, 8) / 0.080);
    if (in_(23, 24, 25, 26)) est.push(Math.max(d(23, 25), d(24, 26)) / 0.239);
    if (in_(25, 26, 27, 28)) est.push(Math.max(d(25, 27), d(26, 28)) / 0.239);
    if (in_(0, 27, 28, 29, 30, 31, 32)) est.push(bh / 0.93);
    const e = est.filter(x => isFinite(x) && x > 0).sort((a, b) => b - a);
    return e.length ? e[Math.min(1, e.length - 1)] : bh / 0.93;
  }
  // the picture inside any black bars, [x0, y0, x1, y1] in 0-1 (0.86): rows and columns lit in at least 15% of 24
  // frames across the song that show anything at all. A film shown wide (Vroom Vroom: 0.136 to 0.864 of the height)
  // otherwise has its performers' legs "seen" in the bars, where the pose model only guessed them.
  async function barsOf(v, dur) {
    const k = K(), W = 192, H = Math.max(8, Math.round(W * (v.videoHeight || 9) / (v.videoWidth || 16))), cv = document.createElement("canvas");
    cv.width = W; cv.height = H;
    const g = cv.getContext("2d", {willReadFrequently: true}), rows = new Array(H).fill(0), cols = new Array(W).fill(0);
    let lit = 0;
    for (let i = 0; i < 24; i++) {
      await k.seekTo(v, dur * (0.02 + 0.96 * i / 23));
      g.drawImage(v, 0, 0, W, H);
      const px = g.getImageData(0, 0, W, H).data, r = new Array(H).fill(false), c = new Array(W).fill(false);
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const o = 4 * (y * W + x); if (0.3 * px[o] + 0.59 * px[o + 1] + 0.11 * px[o + 2] > 32) { r[y] = true; c[x] = true; } }
      if (!r.some(Boolean)) continue;
      lit++; r.forEach((b, y) => { if (b) rows[y]++; }); c.forEach((b, x) => { if (b) cols[x]++; });
    }
    if (lit < 4) return [0, 0, 1, 1];
    const span = (a, n) => { const on = a.map(x => x >= 0.15 * lit); let lo = on.indexOf(true), hi = on.lastIndexOf(true) + 1; if (lo < 0) return [0, 1]; if (lo < 0.03 * n) lo = 0; if (hi > 0.97 * n) hi = n; return hi - lo < 0.5 * n ? [0, 1] : [lo / n, hi / n]; };
    const [a, b] = span(cols, W), [c, d] = span(rows, H), r3 = x => Math.round(x * 1000) / 1000;
    return [r3(a), r3(c), r3(b), r3(d)];
  }
  async function peopleIn(cv) {
    const pm = await K().photoPoseOnce(), W = cv.width, H = cv.height, side = Math.min(W, H), out = [];
    const looks = [[0, 0, W, H], ...(Math.max(W, H) > 1.2 * side ? [0, 0.5, 1].map(f => W > H ? [Math.round(f * (W - side)), 0, side, side] : [0, Math.round(f * (H - side)), side, side]) : [])];
    const tileCv = document.createElement("canvas"); tileCv.width = tileCv.height = Math.min(side, 720);
    for (const [x0, y0, w0, h0] of looks) {
      let src = cv;
      if (w0 !== W || h0 !== H) { tileCv.getContext("2d").drawImage(cv, x0, y0, w0, h0, 0, 0, tileCv.width, tileCv.height); src = tileCv; }
      for (const L of (await pm.detect(src)).landmarks || []) {
        const img = L.map(q => [(x0 + q.x * w0) / W, (y0 + q.y * h0) / H]), bx = K().boxOf(img), w = bx[2] - bx[0], h = bx[3] - bx[1];
        const box = [Math.max(0, bx[0] - 0.12 * w), Math.max(0, bx[1] - 0.12 * h), Math.min(1, bx[2] + 0.12 * w), Math.min(1, bx[3] + 0.04 * h)];
        if (box[3] - box[1] < 0.15 || box[2] - box[0] < 0.02) continue;
        const hip = [(img[23][0] + img[24][0]) / 2, (img[23][1] + img[24][1]) / 2];
        if (out.some(o => iou(o.box, box) > 0.4 || Math.hypot((o.hip[0] - hip[0]) * W / H, o.hip[1] - hip[1]) < 0.2 * Math.max(h, o.box[3] - o.box[1]))) continue;   // (found already)
        out.push({img, box, hip, sz: stature(img, W / H)});
      }
    }
    return out;
  }
  // a frame's look at each of them
  async function describe(cv, list) {
    const small = document.createElement("canvas"); small.width = 160; small.height = Math.max(1, Math.round(160 * cv.height / cv.width));
    small.getContext("2d").drawImage(cv, 0, 0, small.width, small.height);
    for (const p of list) {
      Object.assign(p, await bodyFeatures(cv, p.box));
      p.col = K().colourOf({img: p.img}, small);
      p.face = await faceOf(cv, p.img);
    }
    return list;
  }
  const frameCv = document.createElement("canvas");
  function grab(v) {
    const k = Math.min(1, 1280 / Math.max(1, v.videoWidth));
    frameCv.width = Math.round(v.videoWidth * k); frameCv.height = Math.round(v.videoHeight * k);
    frameCv.getContext("2d", {willReadFrequently: true}).drawImage(v, 0, 0, frameCv.width, frameCv.height);
    return frameCv;
  }
  const iou = (a, b) => {
    const iw = Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])), ih = Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
    const u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - iw * ih;
    return u > 0 ? iw * ih / u : 0;
  };
  // one person across a shot's frames: their looks averaged, their largest face kept
  function summary(dets) {
    const mean = k => unit(dets.reduce((s, d) => s.map((v, q) => v + d[k][q]), new Float32Array(512)));
    const parts = [0, 1, 2, 3].map(j => { const vs = dets.map(d => d.col?.[j]).filter(Boolean); return vs.length ? [0, 1, 2].map(c => vs.reduce((s, v) => s + v[c], 0) / vs.length) : null; });
    const faced = dets.filter(d => d.face);
    return {ain: mean("ain"), market: mean("market"), chroma: parts.some(Boolean) ? chroma(parts) : null, face: faced.length ? faced[0].face : null};
  }

  // ---------------------------------------------------------------- 3. finding the cast in every shot
  // st.feats[s] = [{look, dets: [{t, box, hip}]}]; the project keeps the boxes and times (not the looks)
  async function findAll(v, job, say) {
    const P = st.p, feats = [];
    for (let s = 0; s < P.shots.length; s++) {
      const sh = P.shots[s];
      feats.push([]);
      if (sh.t1 - sh.t0 < SHORT_SHOT) { sh.people = []; continue; }
      const times = sh.t1 - sh.t0 < 1 ? [0.5] : SAMPLES, asp = (st.p.vw || 16) / (st.p.vh || 9);
      let tracks = [];
      for (const [fi, q] of times.entries()) {
        if (job.off) return false;
        const t = Math.round((sh.t0 + q * (sh.t1 - sh.t0)) * 1000) / 1000;
        await K().seekTo(v, t);
        const cv = grab(v), found = await describe(cv, await peopleIn(cv));
        // (linked to the frame before by how much their boxes overlap, as measured, or by their hips being close)
        const near = (a, d) => Math.max(iou(a.box, d.box), 1 - Math.hypot((a.hip[0] - d.hip[0]) * asp, a.hip[1] - d.hip[1]) / (0.5 * (a.box[3] - a.box[1])));
        const pairs = [];
        tracks.forEach((tr, ti) => found.forEach((d, j) => { const o = near(tr.at(-1), d); if (o > 0.3) pairs.push([o, ti, j]); }));
        const usedT = new Set(), used = new Set();
        for (const [, ti, j] of pairs.sort((a, b) => b[0] - a[0])) if (!usedT.has(ti) && !used.has(j)) { usedT.add(ti); used.add(j); tracks[ti].push({...found[j], t, fi}); }
        found.forEach((d, j) => { if (!used.has(j)) tracks.push([{...found[j], t, fi}]); });
      }
      // (one person in two pieces, never in the same frame and looking alike: put back together)
      for (let a = 0; a < tracks.length; a++) for (let b = a + 1; b < tracks.length; b++) {
        const A = tracks[a], B = tracks[b];
        if (!A || !B || A.some(x => B.some(y => y.fi === x.fi))) continue;
        const sa = summary(A), sb = summary(B);
        if (0.5 * dot(sa.ain, sb.ain) + 0.5 * dot(sa.market, sb.market) >= 0.8) { tracks[a] = [...A, ...B].sort((x, y) => x.fi - y.fi); tracks[b] = null; b = a; }
      }
      tracks = tracks.filter(Boolean);
      sh.people = tracks.map(dets => ({dets: dets.map(d => ({t: d.t, box: d.box.map(x => Math.round(x * 1000) / 1000), hip: d.hip.map(x => Math.round(x * 1000) / 1000), sz: Math.round(d.sz * 1000) / 1000}))}));
      feats[s] = tracks.map(dets => ({...summary(dets), fis: dets.map(d => d.fi)}));
      say(Math.round(100 * (s + 1) / P.shots.length), `Looking through shot ${s + 1} of ${P.shots.length}`);
    }
    st.feats = feats;
    return true;
  }
  // each performer's clicked look, matched to the person in their shot nearest the click
  function castShots() {
    const P = st.p;
    for (const c of P.cast) {
      const s = shotAt(c.t), list = P.shots[s].people || [];
      let best = -1, bd = 1e9;
      list.forEach((p, i) => { const d = Math.min(...p.dets.map(q => Math.hypot(q.hip[0] - c.x, q.hip[1] - c.y) + (c.x >= q.box[0] && c.x <= q.box[2] && c.y >= q.box[1] && c.y <= q.box[3] ? 0 : 0.3))); if (d < bd) { bd = d; best = i; } });
      c.shot = s; c.person = bd < 0.5 ? best : -1;
    }
  }
  // the bar for "sure", from this song's own scores between people seen in the same frame (always different people)
  function calibrate() {
    const neg = [];
    st.feats.forEach(list => { for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) if (list[i].fis.some(f => list[j].fis.includes(f))) neg.push(alike(list[i], list[j])); });
    neg.sort((a, b) => a - b);
    const q95 = neg.length >= MATCH.minPairs ? neg[Math.min(neg.length - 1, Math.floor(0.95 * (neg.length - 1) + 0.5))] : MATCH.q95;
    const hi = q95 + MATCH.above;
    return {q95, hi, lo: hi - MATCH.band, pairs: neg.length};
  }
  // every shot in order, each performer given out one to one, best first: sure where the score clears the bar and
  // beats the next best for them by the margin; absent where no one comes close; asked otherwise. Picks (and the
  // player's answers) join that performer's looks for the shots after.
  function assign() {
    const P = st.p, F = st.feats, cal = P.cal = calibrate(), gal = P.cast.map((c, w) => [c.look]);
    P.cast.forEach((c, w) => { if (c.person >= 0 && F[c.shot]?.[c.person]) gal[w].push(F[c.shot][c.person]); });
    P.shots.forEach((sh, s) => {
      const list = F[s] || [], ans = sh.ans || {};
      sh.who = {};
      if (!list.length && !(sh.t1 - sh.t0 < SHORT_SHOT)) { P.cast.forEach((_, w) => { sh.who[w] = {i: -1, how: "none"}; }); return; }
      if (!list.length) return;
      const leftI = new Set(list.map((_, i) => i)), leftW = new Set();
      P.cast.forEach((c, w) => {
        const fixed = c.shot === s && c.person >= 0 ? {i: c.person, how: "click"} : ans[w] !== undefined && ans[w] < list.length ? {i: ans[w], how: "asked"} : null;
        if (fixed) { sh.who[w] = fixed; if (fixed.i >= 0) { leftI.delete(fixed.i); if (fixed.how === "asked") gal[w].push(list[fixed.i]); } }
        else leftW.add(w);
      });
      const sc = new Map();
      for (const w of leftW) for (const i of leftI) sc.set(w + ":" + i, Math.max(...gal[w].map(g => alike(g, list[i]))));
      while (leftW.size) {
        let best = null;
        for (const w of [...leftW].sort((a, b) => a - b)) for (const i of [...leftI].sort((a, b) => a - b)) { const v = sc.get(w + ":" + i); if (best === null || v > best[0]) best = [v, w, i]; }
        if (!best) { for (const w of leftW) sh.who[w] = {i: -1, how: "absent"}; break; }
        const [v, w, i] = best, others = [...leftI].filter(j => j !== i).map(j => sc.get(w + ":" + j)), next = others.length ? Math.max(...others) : -1;
        if (v < cal.lo) { for (const w2 of leftW) sh.who[w2] = {i: -1, how: "absent"}; break; }
        if (v >= cal.hi && v - next >= MATCH.margin) { sh.who[w] = {i, how: "sure", v: Math.round(v * 1000) / 1000}; gal[w].push(list[i]); leftI.delete(i); leftW.delete(w); continue; }
        sh.who[w] = {i: -1, how: "ask", guess: i, v: Math.round(v * 1000) / 1000};
        leftW.delete(w);
      }
    });
  }
  // (0.81) who the camera follows in a shot: the performer who stands tallest in the video there (the main one in a
  // close-up or a solo), not just whoever was cast first; null where none of the cast is found in the shot itself
  function leadOf(s) {
    const sh = st.p.shots[s];
    let best = null, top = 0;
    for (const [w, d] of Object.entries(sh?.who || {})) {
      const dets = d.i >= 0 ? sh.people[d.i]?.dets || [] : [];
      if (!dets.length) continue;
      const tall = dets.reduce((a, q) => a + (q.sz || q.box[3] - q.box[1]), 0) / dets.length;
      if (tall > top) { top = tall; best = +w; }
    }
    return best;
  }
  // a part's camera track at time t
  function camAt(T, t) {
    const n = T.zoom.length, f = Math.max(0, Math.min(n - 1, (t - T.at) * T.fps)), f0 = Math.floor(f), f1 = Math.min(n - 1, f0 + 1), w = f - f0, mix = q => T[q][f0] + (T[q][f1] - T[q][f0]) * w;
    return {yaw: mix("yaw"), pitch: T.pitch, zoom: mix("zoom"), lift: mix("lift"), pan: [mix("px"), mix("py")]};
  }
  // who the camera follows in shot s: the one leadOf picks if they're in it, else the first in it with a camera
  // (ms: each cast member's part, here: who's in the shot)
  function leadIn(s, ms, here) {
    const ok = w => here[w] && ms[w] && !ms[w].absent && ms[w].cam, want = leadOf(s);
    return want !== null && ok(want) ? want : st.p.cast.findIndex((_, w) => ok(w));
  }
  // (0.86) each shot's line-up: the Sims stood round the one the camera follows as their performers stand round that
  // performer in the video, across the picture and nearer or further (by how tall each looks against them). Before,
  // they stood at their places in the scene, so a row of five dancers came out bunched or partly out of the picture
  // (on Vroom Vroom's 18 group shots, the middle of the group was a quarter of the picture's width off, and 10 ran off
  // its edge; now 3% and 1). One move per Sim per shot (the middle of what each moment of the shot asks for), added
  // to their travel for that shot only; whoever the camera follows stays where they are. n: the part; ms: each cast
  // member's part, changed in place; placeOf(w): their place in the scene; dist: the scene camera's distance, m.
  // A performer's place in the picture says where they stand: across, at their distance, by a 1.7 m person's height
  // in the picture (as the camera's framing goes), and further by how much shorter they look than the lead.
  function lineUp(n, ms, placeOf, dist) {
    const P = st.p, [p0, p1] = P.parts[n], asp = (P.vw || 16) / (P.vh || 9);
    const tall = q => q.sz || (q.box[3] - q.box[1]) / 1.16, med = xs => xs.slice().sort((a, b) => a - b)[xs.length >> 1];
    const where = (w, f) => {   // (their hips' place on the floor, m: their place, plus their travel at frame f)
      const pl = placeOf(w), m = ms[w].motion, c = Math.cos(pl.turn || 0), sn = Math.sin(pl.turn || 0), x = (m.x?.[f] || 0) / 1000, y = (m.y?.[f] || 0) / 1000;
      return [(pl.x || 0) + c * x - sn * y, (pl.y || 0) + sn * x + c * y];
    };
    // (a very short shot with no one found in it shows who the shot before showed, as present() has it: so it's lined
    // up as that one was)
    const srcOf = s => { for (let j = s; j >= 0; j--) { const x = P.shots[j]; if (x.who && Object.keys(x.who).length) return j; if (x.t1 - x.t0 >= SHORT_SHOT) break; } return -1; };
    P.shots.forEach((sh, s) => {
      if (sh.t1 <= p0 || sh.t0 >= p1) return;
      const src = srcOf(s), here = present(s), L = leadIn(s, ms, here), from = P.shots[src], dL = from?.who?.[L];
      if (L < 0 || !dL || dL.i < 0) return;
      const lead = from.people[dL.i].dets, T = {...ms[L].cam, at: p0}, fps = ms[L].motion.fps || K().MOTION_FPS, nf = ms[L].motion.lift.length;
      const fOf = t => Math.max(0, Math.min(nf - 1, Math.round((t - p0) * fps)));
      P.cast.forEach((_, w) => {
        const d = from.who?.[w];
        if (w === L || !here[w] || !ms[w] || ms[w].absent || !d || d.i < 0) return;
        const asks = [];
        for (const q of from.people[d.i].dets) {
          const qL = lead.reduce((a, x) => Math.abs(x.t - q.t) < Math.abs(a.t - q.t) ? x : a);   // (the lead's nearest in the shot: the search looks only every 0.4 s or so)
          const sw = tall(q), sL = tall(qL), yaw = camAt(T, q.t).yaw, f = fOf(q.t);
          const across = 1.7 * asp * ((q.hip[0] - 0.5) / sw - (qL.hip[0] - 0.5) / sL), back = dist * (Math.max(0.5, Math.min(2.5, sL / sw)) - 1);
          // (s3view: the picture's right is (-cos yaw, sin yaw) on the floor, away from the camera (-sin yaw, -cos yaw))
          const want = [-across * Math.cos(yaw) - back * Math.sin(yaw), across * Math.sin(yaw) - back * Math.cos(yaw)];
          const a = where(w, f), b = where(L, f);
          asks.push([want[0] - (a[0] - b[0]), want[1] - (a[1] - b[1])]);
        }
        if (!asks.length) return;
        const mv = [med(asks.map(v => v[0])), med(asks.map(v => v[1]))], pl = placeOf(w), c = Math.cos(pl.turn || 0), sn = Math.sin(pl.turn || 0);
        const own = [(c * mv[0] + sn * mv[1]) * 1000, (-sn * mv[0] + c * mv[1]) * 1000];   // (into their own turn, in mm, as their travel is)
        const m = ms[w] = {...ms[w], motion: {...ms[w].motion}}, len = m.motion.lift.length;
        m.motion.x = (m.motion.x || new Array(len).fill(0)).slice(); m.motion.y = (m.motion.y || new Array(len).fill(0)).slice();
        for (let f = 0; f < len; f++) { const t = p0 + f / fps; if (t >= sh.t0 - 1e-6 && t < sh.t1 - 1e-6) { m.motion.x[f] += own[0]; m.motion.y[f] += own[1]; } }
      });
    });
  }
  const asks = () => st.p.shots.flatMap((sh, s) => Object.entries(sh.who || {}).filter(([, d]) => d.how === "ask").map(([w]) => [s, +w]));
  // who's in each shot (a very short one: as the shot before it)
  function present(s) {
    const P = st.p;
    for (let k = s; k >= 0; k--) {
      const sh = P.shots[k];
      if (sh.who && Object.keys(sh.who).length) return P.cast.map((_, w) => (sh.who[w]?.i ?? -1) >= 0);
      if (sh.t1 - sh.t0 >= SHORT_SHOT) break;
    }
    return P.cast.map(() => false);
  }

  // ---------------------------------------------------------------- the dialog
  // (Part 7) opened from Dance from a video: with the song's video chosen there (file), or one to carry on (id)
  function open(opts = {}) {
    const k = K();
    if (!people().length) return toast("Add the Sims who'll dance to the scene first.", true);
    if (k.S.playing) k.stopPlay();
    st.job && (st.job.off = true);
    k.dialog("Make a music video", `<div id="mvBody">${loadingHtml("Looking for music videos you started")}</div>`, box => {
      st.box = box; box.classList.add("sc-mvdlg");
      // (closed, or another dialog opened over it: the song, up to 200 MB, let go)
      new MutationObserver((_, ob) => { if (!box.isConnected) { ob.disconnect(); if (st.box === box) release(); } }).observe($q("#scDialog") || document.body, {childList: true});
    });
    // (Part 7 review) a song's video that can't be used says why and leaves the usual choices, not the placeholder
    if (opts.file) return newSong(opts.file).then(used => used || listKept());
    if (opts.id) return reopen(opts.id);
    listKept();
  }
  const listKept = () => api("/api/studio/mv/list").then(r => start(r.videos || [], r.removed || 0)).catch(() => start([]));
  function release() {
    if (st.job) st.job.off = true;
    if (st.url) URL.revokeObjectURL(st.url);
    st.url = null; st.blob = null; st.feats = null; st.looks = new Map(); st.box = null; st.answered = [];
  }
  const body = html => { const b = $q("#mvBody"); if (b) b.innerHTML = html; return b; };
  // (8.35) an error or a stop says what's next with a button: Try again runs the step again, Back to the cast once
  // there's a cast, Carry on after a stop (they were one line and the dialog's ×)
  function stuck(text, again, {cast = false, stopped = false} = {}) {
    if (!st.box?.isConnected) return;
    body(`<p class="${stopped ? "hint" : "err"}">${esc(text)}</p><div class="sc-dlg-end">`
      + (cast ? `<button type="button" class="btn" id="mvToCast">Back to the cast</button>` : "")
      + (again ? `<button type="button" class="btn primary" id="mvRetry">${stopped ? "Carry on" : "Try again"}</button>` : "") + `</div>`);
    if ($q("#mvToCast")) $q("#mvToCast").onclick = () => castStep();
    if ($q("#mvRetry")) $q("#mvRetry").onclick = () => again();
  }
  function start(kept, gone = 0) {
    const k = K();
    const b = body(`<ul class="mv-what"><li><b>Dancers:</b> up to six people in the song's video, each played by a Sim in this scene you choose.</li>`
        + `<li><b>Setting:</b> this scene, as it is now: its lot or background, light and furniture. It's kept with the music video.</li>`
        + `<li><b>Camera:</b> it follows the video's own shots, cutting where the video cuts.</li>`
        + `<li><b>Song:</b> the whole song. To use part of it, add the finished music video to Videos and trim it there.</li></ul>`
        + k.hintMore("Choose the song's video. Then click each dancer once, and Studio finds them in every shot.",
        "A whole song takes a long time to copy, often most of an hour, and it's kept as it goes, so you can stop and carry on later. Only the last three music videos are kept. The video never leaves this PC.")
      + `<div class="sc-tools"><button type="button" class="btn small primary" id="mvFile">Choose the song's video…</button></div>`
      + `<input type="file" id="mvFileIn" accept="video/mp4, video/webm, .mp4, .webm, .mov, .m4v, .avi, .wmv, .mkv" hidden>`
      + (kept.length ? `<h4>Carry on</h4><ul class="sc-list">${kept.map(r => `<li><span>${esc(r.name || "A music video")}${r.file ? " (made)" : r.parts ? ` (${r.parts} pieces of movement kept)` : ""}</span>`
        + `<button type="button" class="btn small" data-mv-open="${esc(r.id)}">${r.file ? "Open" : "Carry on"}</button><button type="button" class="btn small" data-mv-del="${esc(r.id)}" title="Move it to the tracker's removed folder">Remove</button></li>`).join("")}</ul>` : "") + `<div id="mvGone"></div>`);
    if (!b) return;
    window.Studio?.removedVideos?.($q("#mvGone"), gone);
    const fin = $q("#mvFileIn");
    $q("#mvFile").onclick = () => fin.click();
    fin.onchange = () => { const f = fin.files[0]; fin.value = ""; if (f) newSong(f).then(used => used || listKept()); };
    b.querySelectorAll("[data-mv-open]").forEach(x => x.onclick = () => reopen(x.dataset.mvOpen));
    b.querySelectorAll("[data-mv-del]").forEach(x => x.onclick = async () => {   // (8.35: asked first, and Undo)
      const id = x.dataset.mvDel, name = kept.find(r => r.id === id)?.name || "this music video";
      // (8.37, item 51: it can be undone, so no question first: Undo on the message)
      try { await api("/api/studio/mv/delete", {id}); }
      catch (e) { return toast(couldnt("remove it", e), true); }
      const again = () => { if ($q("#mvFile")) listKept(); };
      const said = toast(`Removed “${name}”.`, false, 0, {action: {label: "Undo", run: () => api("/api/studio/mv/restore", {id}).then(again).catch(e => toast(couldnt("put it back", e), true))}});
      addEventListener("studio-removed-cleared", () => said.remove(), {once: true});   // (521)
      again();
    });
  }
  // ---- 1. the song
  async function newSong(file) {
    const k = K();
    // (8.47) one this window can't read: Windows can make a copy it can
    const convert = async why2 => { const g = await window.StudioConvert?.offer(file, `${file.name} can't be used as it is: ${why2}.`); return g ? newSong(g) : false; };
    if (!/\.(mp4|webm)$/i.test(file.name) && !/^video\/(mp4|webm)/.test(file.type)) { if (window.StudioConvert?.could(file)) return convert("it isn't an MP4 or WebM video"); toast("Couldn't use that file: it isn't an MP4 or WebM video. Try another.", true); return false; }
    const url = URL.createObjectURL(file), v = document.createElement("video");
    v.muted = true; v.preload = "metadata"; v.src = url;
    let dur = await new Promise(ok => { v.onloadedmetadata = () => ok(v.duration); v.onerror = () => ok(0); });
    if (dur === Infinity) {   // (a WebM recorded live doesn't say how long it is: a seek to the end tells)
      dur = await new Promise(ok => { const t = setTimeout(() => ok(0), 15000); v.ondurationchange = () => { if (Number.isFinite(v.duration)) { clearTimeout(t); ok(v.duration); } }; v.currentTime = 1e7; });
    }
    const vw = v.videoWidth, vh = v.videoHeight;
    v.removeAttribute("src"); v.load();
    if (!dur || !vw) { URL.revokeObjectURL(url); if (window.StudioConvert?.could(file)) return convert("its picture couldn't be read"); toast("Couldn't open that video: its picture couldn't be read. Try it saved as an MP4 (H.264).", true); return false; }
    if (dur > MAX_SECONDS + 1) { URL.revokeObjectURL(url); toast("Couldn't use that video: it's over 5 minutes long. Try a shorter one.", true); return false; }
    // (8.35) a fourth one sets the oldest aside: asked first, naming it (it went quietly)
    const aside = await api("/api/studio/mv/list").then(r => (r.videos || []).filter(x => x.aside)).catch(() => []);
    if (aside.length && !await ask({title: "Start a new music video?", ok: "Start it",
        html: `<p>Only three are kept, so ${aside.map(x => `“${esc(x.name || "A music video")}”`).join(" and ")} ${aside.length === 1 ? "is" : "are"} set aside in the tracker's removed folder.</p>`})) { URL.revokeObjectURL(url); return false; }
    if (!await k.spaceFor(Math.ceil(file.size / 1e6) * 3 + 300, "this music video")) { URL.revokeObjectURL(url); return false; }
    const job = st.job = {off: false};
    body(`<div id="mvProg">${progHtml(0, "Sending the video to the tracker")}</div>`);
    try {
      const vid = await k.sendVideo(file, pct => { const e = $q("#mvProg"); if (e) e.innerHTML = progHtml(pct, "Sending the video to the tracker"); }, () => job.off || !st.box?.isConnected);
      if (!vid) { URL.revokeObjectURL(url); return false; }
      st.p = {v: 1, name: file.name.replace(/\.[^.]+$/, "").slice(0, 80) || "Music video", dur: Math.round(dur * 1000) / 1000, vw, vh, kind: /webm/i.test(file.type) || /\.webm$/i.test(file.name) ? "webm" : "mp4",
              stage: "cuts", cuts: [], shots: [], cast: [], opts: null, parts: []};
      st.id = (await api("/api/studio/mv/save", {project: st.p, video: vid})).id;
      await save(true).catch(() => {});
      if (st.url) URL.revokeObjectURL(st.url);
      st.blob = file; st.url = url; st.feats = null; st.looks = new Map();
      await cutsStep();
      return true;
    } catch (e) { URL.revokeObjectURL(url); toast(couldnt("start the music video", e), true); return false; }
  }
  // the song fetched from the tracker, and its performers' Sims checked to be in this scene
  async function songAndSims() {
    const missing = st.p.cast.filter(c => simIndex(c) < 0).map(c => c.name);
    if (missing.length) throw Object.assign(new Error(`${missing.join(" and ")} ${missing.length === 1 ? "isn't" : "aren't"} in this scene. Open the scene it was made in`), {notHere: true});
    if (st.url) return;
    let r;
    try { r = await apiRaw(`/api/studio/mv/video?id=${encodeURIComponent(st.id)}`); } catch { throw new Error("its video isn't kept any more"); }
    st.blob = await r.blob(); st.url = URL.createObjectURL(st.blob);
  }
  async function reopen(id) {
    body(`<div id="mvProg">${progHtml(null, "Opening it")}</div>`);
    try {
      const got = await api(`/api/studio/mv/project?id=${encodeURIComponent(id)}`);
      if (st.url) URL.revokeObjectURL(st.url);
      st.id = id; st.p = got.project; st.feats = null; st.looks = new Map(); st.url = null; st.blob = null;
      st.scene = got.scene || null;   // (8.37, item 30: the scene it was made in, when it was kept)
      if (got.out?.file) return doneStep(got.out.file);   // (saving it needs neither the scene's Sims nor the song)
      await songAndSims();
      if (st.p.stage === "cuts") return cutsStep();
      if (st.p.stage === "cast" || st.p.stage === "find") return castStep();
      if (st.p.stage === "ask") return askStep();
      return makeStep(got.parts || [], got.out);
    } catch (e) {
      if (e.notHere && st.scene) return sceneBack(id, e.message);
      stuck(couldnt("open that music video", e), () => reopen(id));
    }
  }
  // (8.37, item 30) its dancers aren't in this scene: the scene it was made in opens again, setting, Sims and all
  function sceneBack(id, said) {
    const scene = st.scene;
    body(`<p class="hint">${esc(said)}.</p><div class="sc-dlg-end"><button type="button" class="btn primary" id="mvSceneBack">Open the scene it was made in</button></div>`);
    $q("#mvSceneBack").onclick = async () => {
      $q("#mvSceneBack").disabled = true;
      if (!await K().openDoc(scene)) { stuck("Couldn't open the scene it was made in: the scene is still busy. Try again.", () => sceneBack(id, said)); return; }
      body(`<div id="mvProg">${progHtml(null, "Getting the dancers ready")}</div>`);
      for (let n = 0; n < 300 && K().S.actors.some(a => !a.sk && !a.err); n++) await new Promise(ok => setTimeout(ok, 100));   // (each Sim's 3D body, up to 30 s)
      window.StudioScene.musicVideo({id});
    };
  }
  async function cutsStep() {
    const k = K(), job = st.job = {off: false, tick: (a, n) => { const e = $q("#mvProg"); if (e) e.innerHTML = progHtml(100 * a / n, "Finding where the video cuts between shots"); }};
    body(`<div id="mvProg">${progHtml(0, "Finding where the video cuts between shots")}</div>`);
    try {
      const cuts = await k.findCuts(st.url, 0, st.p.dur, job, st.p.kind === "mp4" ? st.blob : null);
      if (!cuts) return;
      const P = st.p, b = [0, ...cuts.filter(c => c > 0.05 && c < P.dur - 0.05), P.dur];
      P.cuts = b.slice(1, -1);
      P.shots = b.slice(0, -1).map((t0, i) => ({t0, t1: b[i + 1]}));
      P.view = await viewOf();
      P.stage = "cast";
      await save();
      castStep();
    } catch (e) { stuck(couldnt("find the video's cuts", e), cutsStep); }
  }
  // the song's picture inside any black bars (barsOf), from its own video
  // (0.87) the song's beat, for "Move like a Sims 2 animation": the copy's poses come to rest on it, as a dance does.
  // The sound at 11,025 a second, one channel; how much new sound starts in each 12 ms (the rise in each frequency's
  // loudness, summed: spectral flux), less its local average; the tempo is the step (60-200 a minute) at which that
  // repeats most, leaning towards 120 a minute as songs mostly do; then the beats are the best chain of onsets that
  // steps about that far each time (dynamic programming, as Ellis's beat tracker does: a chain pays for each step's
  // distance from the tempo). Gives {bpm, beats: [seconds]} or null when the sound can't be read.
  // samples: a Float32Array of the sound at `rate` (tests give clicks)
  function beatsFrom(samples, rate) {
    const N = 512, hop = 128, fr = rate / hop, nF = Math.floor((samples.length - N) / hop);
    if (nF < fr * 4) return null;
    const win = Float32Array.from({length: N}, (_, i) => 0.5 - 0.5 * Math.cos(2 * Math.PI * i / N));
    const re = new Float32Array(N), im = new Float32Array(N), half = N / 2;
    let prev = new Float32Array(half), cur = new Float32Array(half);
    const flux = new Float32Array(nF);
    const fft = () => {   // (in place, radix 2)
      for (let i = 1, j = 0; i < N; i++) { let b = N >> 1; for (; j & b; b >>= 1) j ^= b; j ^= b; if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; } }
      for (let len = 2; len <= N; len <<= 1) {
        const a = -2 * Math.PI / len, wr = Math.cos(a), wi = Math.sin(a);
        for (let i = 0; i < N; i += len) { let cr = 1, ci = 0; for (let j = 0; j < len / 2; j++) { const u = i + j, v = u + len / 2, tr = re[v] * cr - im[v] * ci, ti = re[v] * ci + im[v] * cr; re[v] = re[u] - tr; im[v] = im[u] - ti; re[u] += tr; im[u] += ti; const nr = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = nr; } }
      }
    };
    for (let f = 0; f < nF; f++) {
      for (let i = 0; i < N; i++) { re[i] = samples[f * hop + i] * win[i]; im[i] = 0; }
      fft();
      let s = 0;
      for (let k = 1; k < half; k++) { cur[k] = Math.log1p(100 * Math.hypot(re[k], im[k])); if (f) s += Math.max(0, cur[k] - prev[k]); }
      flux[f] = s; [prev, cur] = [cur, prev];
    }
    // (less its average over about half a second round it, and scaled)
    const W = Math.round(fr * 0.25), env = new Float32Array(nF), cum = new Float64Array(nF + 1);
    for (let f = 0; f < nF; f++) cum[f + 1] = cum[f] + flux[f];
    let sd = 0;
    for (let f = 0; f < nF; f++) { const a = Math.max(0, f - W), b = Math.min(nF, f + W + 1); env[f] = Math.max(0, flux[f] - (cum[b] - cum[a]) / (b - a)); sd += env[f] * env[f]; }
    sd = Math.sqrt(sd / nF) || 1;
    for (let f = 0; f < nF; f++) env[f] /= sd;
    // the tempo: the autocorrelation's best lag between 60 and 200 a minute, weighted towards 120 (log-normal, an octave wide)
    const lo = Math.floor(fr * 60 / 200), hi = Math.ceil(fr * 60 / 60);
    const ac = L => { let s = 0; for (let f = L; f < nF; f++) s += env[f] * env[f - L]; return s / (nF - L); };
    const all = [];
    let best = lo, bestV = -Infinity;
    for (let L = lo; L <= hi; L++) {
      const a = ac(L), v = a * Math.exp(-0.5 * Math.log2(60 * fr / L / 120) ** 2);
      all.push(a);
      if (v > bestV) { bestV = v; best = L; }
    }
    // (no clear beat, as in a live recording with a crowd: the chosen step's repeat under twice the typical one's.
    // Measured: two dance tracks 6 and 22 times, a 14 s live swing band 1.1)
    // (Part 9: and none in silence, where every value is 0 and "under twice" never holds)
    if (!(ac(best) > 1e-9) || ac(best) < 2 * all.slice().sort((x, y) => x - y)[all.length >> 1]) return null;
    // (the lag refined between its neighbours, so a tempo between two whole frames isn't rounded)
    const y0 = ac(best - 1), y1 = ac(best), y2 = ac(best + 1), den = y0 - 2 * y1 + y2, period = best + (den < 0 ? 0.5 * (y0 - y2) / den : 0);
    const score = new Float32Array(nF), from = new Int32Array(nF).fill(-1);
    for (let f = 0; f < nF; f++) {
      let bs = 0, bp = -1;
      for (let p = Math.max(0, Math.round(f - 2 * period)); p <= f - Math.round(period / 2); p++) { const s = score[p] - 100 * Math.log((f - p) / period) ** 2; if (bp < 0 || s > bs) { bs = s; bp = p; } }
      score[f] = env[f] + (bp >= 0 ? bs : 0); from[f] = bp;
    }
    let end = nF - 1;
    for (let f = Math.max(0, nF - Math.ceil(period)); f < nF; f++) if (score[f] > score[end]) end = f;
    const beats = [];
    for (let f = end; f >= 0; f = from[f]) beats.unshift(+((f * hop + N / 2) / rate).toFixed(3));
    return {bpm: +(60 * fr / period).toFixed(2), beats};
  }
  async function beatsOf(url) {
    const buf = await (await fetch(url)).arrayBuffer(), ac = new (window.AudioContext || window.webkitAudioContext)();
    try {
      const a = await ac.decodeAudioData(buf), rate = 11025, off = new OfflineAudioContext(1, Math.ceil(a.duration * rate), rate), src = off.createBufferSource();
      src.buffer = a; src.connect(off.destination); src.start();
      return beatsFrom((await off.startRendering()).getChannelData(0), rate);
    } finally { ac.close(); }
  }
  async function viewOf() {
    const v = document.createElement("video");
    v.muted = true; v.playsInline = true; v.preload = "auto"; v.src = st.url;
    try { await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open")); }); return await barsOf(v, st.p.dur); }
    finally { v.removeAttribute("src"); v.load(); }
  }
  // ---- 2. cast once
  function castStep() {
    const k = K(), P = st.p, at = $q("#mvVid")?.currentTime || 0;
    st.answered = [];   // (8.37: answers about another cast aren't taken back)
    // (Part 7) each dancer's row says who plays them, to change there
    const sims = people(), taken = new Set(P.cast.map(c => c.sim));
    const rows = P.cast.map((c, w) => `<li><span>Dancer ${w + 1}, clicked at ${fmt(c.t)}</span>`
      + `<label class="sc-field sc-inline"><span>Played by</span><select data-mv-recast="${w}">${sims.filter(([i]) => k.simRec(i).guid === c.sim || !taken.has(k.simRec(i).guid)).map(([i, a]) => `<option value="${i}"${k.simRec(i).guid === c.sim ? " selected" : ""}>${esc(a.sim?.first || k.simRec(i).name)}</option>`).join("")}</select></label>`
      + `<button type="button" class="btn small" data-mv-uncast="${w}" aria-label="Remove dancer ${w + 1}">Remove</button></li>`).join("");
    const b = body(`<p class="hint">${P.shots.length === 1 ? "The video is one shot." : `The video has ${P.shots.length} shots.`} Pause on a dancer and click them: the next free Sim plays them, and you can change who. Up to ${MAX_CAST}.</p>`
      + `<div class="sc-mvview"><video id="mvVid" muted playsinline controls preload="auto"></video><canvas id="mvDots" aria-hidden="true"></canvas></div>`
      + `<div id="mvPick"></div>`
      + (rows ? `<ul class="sc-list">${rows}</ul>` : "")
      + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="mvFind"${P.cast.length ? "" : " disabled"}>Find them in every shot</button></div>`);
    if (!b) return;
    const v = $q("#mvVid"), dots = $q("#mvDots");
    // (plan 132) drawn again after each dancer: the song stays at the moment they were clicked
    if (at > 0) v.addEventListener("loadedmetadata", () => { v.currentTime = Math.min(at, v.duration || at); }, {once: true});
    v.src = st.url;
    b.querySelectorAll("[data-mv-uncast]").forEach(x => x.onclick = async () => {
      if (!await okToDrop(`Remove ${nameOf(+x.dataset.mvUncast)}`)) return;
      P.cast.splice(+x.dataset.mvUncast, 1); P.stage = "cast"; P.parts = [];
      P.shots.forEach(sh => { delete sh.ans; delete sh.who; });   // (kept by place in the cast, which has just changed)
      await api("/api/studio/mv/drop", {id: st.id}).catch(() => {});
      await save().catch(() => {}); castStep();
    });
    b.querySelectorAll("[data-mv-recast]").forEach(x => x.onchange = async () => {
      const w = +x.dataset.mvRecast, c = P.cast[w], rec = k.simRec(+x.value);
      if (!c || !rec || rec.guid === c.sim) return;
      if (!await okToDrop(`Change who plays dancer ${w + 1}`)) { x.value = String(simIndex(c)); return; }
      const look = st.looks?.get(c.sim);
      if (look) { st.looks.delete(c.sim); st.looks.set(rec.guid, look); }
      c.sim = rec.guid; c.name = (k.act(+x.value)?.sim?.first || rec.name.split(" ")[0] || "Sim").slice(0, 60);
      P.stage = "cast"; P.parts = [];
      await api("/api/studio/mv/drop", {id: st.id}).catch(() => {});
      await save().catch(() => {}); castStep();
    });
    $q("#mvFind").onclick = () => findStep();
    // a click on the picture: the person there (as the photo pose model finds them), then whose Sim plays them
    v.addEventListener("click", async e => {
      if (P.cast.length >= MAX_CAST) return toast(`Up to ${MAX_CAST} dancers.`);
      e.preventDefault();
      v.pause();
      const r = v.getBoundingClientRect(), sc = Math.min(r.width / v.videoWidth, r.height / v.videoHeight), ox = (r.width - v.videoWidth * sc) / 2, oy = (r.height - v.videoHeight * sc) / 2;
      const x = (e.clientX - r.left - ox) / (v.videoWidth * sc), y = (e.clientY - r.top - oy) / (v.videoHeight * sc);
      if (x < 0 || y < 0 || x > 1 || y > 1 || y > 0.9) return;   // (the controls along the bottom stay the video's)
      const t = v.currentTime, cv = grab(v), pick = $q("#mvPick");
      pick.innerHTML = loadingHtml("Finding who's there");
      let found;
      try { found = await peopleIn(cv); } catch (err) { pick.innerHTML = `<p class="err">${esc(couldnt("find anyone there", err))}</p>`; return; }
      const near = found.map(p => [p, (x >= p.box[0] && x <= p.box[2] && y >= p.box[1] && y <= p.box[3] ? 0 : 1) + Math.hypot(p.hip[0] - x, p.hip[1] - y)]).sort((a2, b2) => a2[1] - b2[1])[0];
      if (!near || near[1] > 1.3) { pick.innerHTML = `<p class="hint">No one was found there. Try a frame where they're clearer.</p>`; return; }
      const p = near[0], g = dots.getContext("2d");
      dots.width = r.width; dots.height = r.height;
      g.strokeStyle = "#4fc3f7"; g.lineWidth = 3;
      g.strokeRect(ox + p.box[0] * v.videoWidth * sc, oy + p.box[1] * v.videoHeight * sc, (p.box[2] - p.box[0]) * v.videoWidth * sc, (p.box[3] - p.box[1]) * v.videoHeight * sc);
      const taken = new Set(P.cast.map(c => c.sim)), free = people().filter(([i]) => !taken.has(k.simRec(i).guid));
      if (!free.length) { pick.innerHTML = `<p class="hint">Every Sim in the scene has a dancer. Add another Sim to the scene first.</p>`; return; }
      // (Part 7) the dancer clicked joins the cast at once, played by the next free Sim (changed on their row)
      {
        const i = free[0][0], rec = k.simRec(i);
        if (P.parts?.length && !await okToDrop("Add a dancer")) { pick.innerHTML = ""; return; }
        pick.innerHTML = loadingHtml("Taking their look");
        try {
          const [d] = await describe(cv, [p]);
          P.cast.push({sim: rec.guid, name: (k.act(i)?.sim?.first || rec.name.split(" ")[0] || "Sim").slice(0, 60), t: Math.round(t * 1000) / 1000, x: Math.round(p.hip[0] * 1000) / 1000, y: Math.round(p.hip[1] * 1000) / 1000,
                       box: p.box.map(q => Math.round(q * 1000) / 1000), look: null});
          st.looks ||= new Map(); st.looks.set(rec.guid, summary([d]));
          P.stage = "cast"; P.parts = [];
          await save();
          castStep();
        } catch (err) { pick.innerHTML = `<p class="err">${esc(couldnt("take their look", err))}</p>`; }
      }
    });
  }
  // ---- 3. find them, then 4. ask
  async function findStep() {
    const k = K(), P = st.p, job = st.job = {off: false};
    // (a performer clicked in an earlier visit: their look taken again from the frame they were clicked in)
    const v = document.createElement("video");
    v.muted = true; v.playsInline = true; v.preload = "auto"; v.src = st.url;
    body(`<div id="mvProg">${progHtml(0, "Looking at the dancers")}</div><div class="sc-dlg-end"><button type="button" class="btn" id="mvStop">Stop</button></div>`);
    $q("#mvStop").onclick = () => { job.off = true; castStep(); };
    const say = (pct, text) => { const e = $q("#mvProg"); if (e) e.innerHTML = progHtml(pct, text); if (!st.box?.isConnected) job.off = true; };
    try {
      await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open")); });
      st.looks ||= new Map();
      for (const c of P.cast) {
        if (st.looks.has(c.sim)) continue;
        await k.seekTo(v, c.t);
        const cv = grab(v), found = await peopleIn(cv);
        const p = found.sort((a, b) => Math.hypot(a.hip[0] - c.x, a.hip[1] - c.y) - Math.hypot(b.hip[0] - c.x, b.hip[1] - c.y))[0];
        if (!p) throw Object.assign(new Error(`${c.name} couldn't be found where they were clicked. Remove them in the cast and click them again.`), {whole: true});
        st.looks.set(c.sim, summary(await describe(cv, [p])));
      }
      P.cast.forEach(c => { c.look = null; });
      const t0 = performance.now();
      if (!await findAll(v, job, say)) return;
      P.cast.forEach(c => { c.look = st.looks.get(c.sim); });
      castShots();
      assign();
      P.findSecs = Math.round((performance.now() - t0) / 100) / 10;
      P.stage = "ask"; st.answered = [];
      const looks = P.cast.map(c => c.look);
      P.cast.forEach(c => { c.look = null; });   // (the looks stay in the page: the tracker keeps the boxes and choices)
      try { await save(true); } finally { P.cast.forEach((c, w) => { c.look = looks[w]; }); }
      askStep();
    } catch (e) { if (!job.off) stuck(e.whole ? e.message : couldnt("find the dancers", e), e.whole ? null : findStep, {cast: true}); }
    finally { v.removeAttribute("src"); v.load(); }
  }
  function askStep() {
    const k = K(), P = st.p, left = asks(), sure = P.shots.reduce((n, sh) => n + Object.values(sh.who || {}).filter(d => d.how === "sure").length, 0);
    const answered = P.shots.reduce((n, sh) => n + Object.keys(sh.ans || {}).length, 0);
    if (!left.length) return optionsStep();
    const [s, w] = left[0], sh = P.shots[s], list = sh.people || [];
    const b = body(`<p class="hint">Found by their look ${sure === 1 ? "once" : sure + " times"}. ${answered ? `You've answered ${answered}. ` : ""}${left.length === 1 ? "One question left." : `${left.length} questions left.`}</p>`
      + `<h4>Which one is ${esc(nameOf(w))}?</h4><p class="hint">At ${fmt(sh.t0)}, in a shot of ${(sh.t1 - sh.t0).toFixed(1)} s.</p>`
      + `<div class="sc-mvview"><canvas id="mvAskCv" style="position:static;display:block;width:100%;height:auto" role="img" aria-label="A frame from that shot, each person numbered"></canvas></div>`
      + `<div class="sc-tools">${list.map((_, i) => `<button type="button" class="btn small" data-mv-ans="${i}" aria-label="The one marked ${i + 1}" title="The one marked ${i + 1}">${i + 1}</button>`).join("")}`
      + `<button type="button" class="btn small" data-mv-ans="-1">Not in this shot</button></div>`
      + `<div class="sc-dlg-end">${backBtn()}<button type="button" class="btn" id="mvSkipAll" title="Leave them out of the shots still asked about">Leave the rest out</button></div>`);
    if (!b) return;
    const cv = $q("#mvAskCv"), v = document.createElement("video");
    v.muted = true; v.preload = "auto"; v.src = st.url;
    const mid = list[0]?.dets[Math.floor(list[0].dets.length / 2)]?.t ?? (sh.t0 + sh.t1) / 2;
    v.onloadeddata = async () => {
      await k.seekTo(v, mid);
      const sc = Math.min(1, 960 / v.videoWidth);
      cv.width = Math.round(v.videoWidth * sc); cv.height = Math.round(v.videoHeight * sc);
      const g = cv.getContext("2d");
      g.drawImage(v, 0, 0, cv.width, cv.height);
      v.removeAttribute("src"); v.load();
      g.lineWidth = 3; g.font = `bold ${Math.round(cv.height / 14)}px system-ui, sans-serif`;
      list.forEach((p, i) => {
        const d = p.dets.reduce((a, q) => Math.abs(q.t - mid) < Math.abs(a.t - mid) ? q : a, p.dets[0]), x = d.box[0] * cv.width, y = d.box[1] * cv.height;
        g.strokeStyle = "#4fc3f7"; g.strokeRect(x, y, (d.box[2] - d.box[0]) * cv.width, (d.box[3] - d.box[1]) * cv.height);
        g.fillStyle = "rgba(0,0,0,0.6)"; g.fillRect(x, y, cv.height / 10, cv.height / 10);
        g.fillStyle = "#fff"; g.fillText(String(i + 1), x + cv.height / 40, y + cv.height / 13);
      });
    };
    if ($q("#mvAskBack")) $q("#mvAskBack").onclick = askBack;
    b.querySelectorAll("[data-mv-ans]").forEach(x => x.onclick = async () => {
      (st.answered ||= []).push(askSnap());
      (sh.ans ||= {})[w] = +x.dataset.mvAns;
      if (st.feats) assign();   // (the answer joins their looks: later shots may be sure now)
      else sh.who[w] = {i: +x.dataset.mvAns, how: "asked"};
      await save().catch(() => {});
      askStep();
    });
    $q("#mvSkipAll").onclick = async () => { (st.answered ||= []).push(askSnap()); for (const [s2, w2] of asks()) { (P.shots[s2].ans ||= {})[w2] = -1; P.shots[s2].who[w2] = {i: -1, how: "asked"}; } await save().catch(() => {}); optionsStep(); };
  }
  // ---- 5. choices, then made in parts
  // how one shot meets the next: cut straight to it (as before, and the usual), or a cross-fade (fadeAt)
  const joinsField = joins => K().field("Joins between shots", `<select id="mvJoins" title="Cross-fades blend each shot into the next over half a second">`
    + `<option value="cut"${joins === "fade" ? "" : " selected"}>Cuts</option><option value="fade"${joins === "fade" ? " selected" : ""}>Cross-fades</option></select>`);
  function optionsStep() {
    const k = K(), P = st.p, o = P.opts || {hands: store.get("scMvHands", true), face: store.get("scCopyFace", true), game: store.get("scMvGame", false), feet: store.get("mvFeet", true), camera: store.get("mvCam", true), size: "720", joins: store.get("scMvJoins", "cut")};
    const seen = P.cast.map((_, w) => P.shots.filter(sh => (sh.who?.[w]?.i ?? -1) >= 0).length);
    const b = body(`<p class="hint">${P.cast.map((c, w) => `${esc(nameOf(w))} is in ${seen[w] === 1 ? "1 shot" : seen[w] + " shots"}`).join(", ")}.</p>`
      + `<h4>How they're copied</h4><label class="sc-check"><input type="checkbox" id="mvHands"${o.hands ? " checked" : ""}> Their hands</label>`
      + `<label class="sc-check"><input type="checkbox" id="mvFace"${o.face ? " checked" : ""}> Their faces</label>`
      + `<label class="sc-check" title="Whoever each shot is about mouths along with the song"><input type="checkbox" id="mvLips"${o.lips && !o.face ? " checked" : ""}${o.face ? " disabled" : ""}> Mouth the words, when their faces aren't copied</label>`
      + `<label class="sc-check" title="Pose to pose, as the game's own animations move"><input type="checkbox" id="mvGame"${o.game ? " checked" : ""}> Move like a Sims 2 animation</label>`
      + `<label class="sc-check"><input type="checkbox" id="mvFeet"${o.feet ? " checked" : ""}> Keep feet on the floor</label>`
      + `<label class="sc-check" title="Each shot's camera follows the video's"><input type="checkbox" id="mvCam"${o.camera ? " checked" : ""}> Copy the camera's moves</label>`
      + k.field("Size", `<select id="mvSize"><option value="720"${o.size === "720" ? " selected" : ""}>720p (1280 by 720)</option><option value="1080"${o.size === "1080" ? " selected" : ""}>1080p (1920 by 1080)</option></select>`)
      + joinsField(o.joins)
      + k.hintMore("The Sims perform where they stand in the scene, with its background or lot behind them.", "Set up the scene's camera as you'd like the video's usual shot: closer shots in the video come closer from there. Cross-fades blend each shot into the next over half a second instead of cutting straight to it. Copying the movement takes a long time, often most of an hour for a whole song; it's kept as it goes, so you can stop and carry on later.")
      + `<div class="sc-dlg-end">${backBtn()}<button type="button" class="btn" id="mvBack">Change the cast</button><button type="button" class="btn primary" id="mvGo">Make the video</button></div>`);
    if (!b) return;
    if ($q("#mvAskBack")) $q("#mvAskBack").onclick = askBack;
    $q("#mvFace").onchange = () => { const l = $q("#mvLips"); l.disabled = $q("#mvFace").checked; if (l.disabled) l.checked = false; };
    $q("#mvBack").onclick = async () => { if (!await okToDrop("Change the cast")) return; P.stage = "cast"; P.parts = []; await api("/api/studio/mv/drop", {id: st.id}).catch(() => {}); await save().catch(() => {}); castStep(); };
    $q("#mvGo").onclick = async () => {
      const now = {hands: $q("#mvHands").checked, face: $q("#mvFace").checked, game: $q("#mvGame").checked, feet: $q("#mvFeet").checked, camera: $q("#mvCam").checked, size: $q("#mvSize").value === "1080" ? "1080" : "720",
                   joins: $q("#mvJoins").value === "fade" ? "fade" : "cut", lips: $q("#mvLips").checked && !$q("#mvFace").checked};
      // (the joins and mouthing only change how it's drawn, not the movement: a half-drawn video with other joins starts again, renderAll)
      const changed = P.opts && ["hands", "face", "game", "feet", "camera"].some(x => P.opts[x] !== now[x]);
      if (changed && !await okToDrop("Copy again with these options")) return;
      store.set("scMvHands", now.hands); store.set("scCopyFace", now.face); store.set("mvFeet", now.feet); store.set("mvCam", now.camera); store.set("scMvGame", now.game); store.set("scMvJoins", now.joins);
      if (changed) await api("/api/studio/mv/drop", {id: st.id}).catch(() => {});
      P.opts = now; P.parts = partsOf(); P.stage = "make";
      try { await save(true); } catch (e) { return toast(couldnt("keep the choices", e), true); }
      makeStep(changed ? [] : null);
    };
  }
  // stretches of up to 24 seconds, each ending at a cut where there's one after the first 4 seconds
  function partsOf() {
    const P = st.p, out = [];
    let a = 0;
    while (a < P.dur - 1e-3) {
      let b = Math.min(P.dur, a + PART_MAX);
      if (b < P.dur) { const c = P.cuts.filter(x => x > a + PART_MIN && x <= b); if (c.length) b = c.at(-1); }
      out.push([Math.round(a * 1000) / 1000, Math.round(b * 1000) / 1000]);
      a = b;
    }
    return out;
  }
  // the framing the camera copy starts from: how tall a Sim stands in the finished picture with the scene's own camera
  // (s3view's project: a 1.7 m Sim, the frame's scale times the zoom, over the lens distance, at the video's width to
  // height), so each Sim is drawn as tall in the picture as their performer is in the video, close-ups included
  function framing() {
    // (1.06 review: Create-a-Sim's camera as the usual lens draws it, as the video does; k.camUsual)
    const k = K(), [W, H] = SIZES[st.p.opts?.size] || SIZES["720"], fr = k.S.view?.frame || {s: 1}, u = k.camUsual(k.S.view), c = k.S.scene.camtrack ? {zoom: k.S.scene.camtrack.zoom[0]} : u;
    return {hgt: Math.max(0.05, 1.7 * fr.s * (c.zoom || 1) * (W / H) / u.dist / 2), fromMid: [0, 0], centre: true};
  }
  // (1.04) copied movement can take most of an hour: ask before a change throws it away
  async function okToDrop(what) {
    let n = 0;
    try { n = ((await api(`/api/studio/mv/project?id=${encodeURIComponent(st.id)}`)).parts || []).length; } catch { n = 1; }   // (not known: ask)
    return !n || sure(`${what}?`, "The movement copied so far is thrown away, and copying starts again when you make the video.", what, true);
  }
  async function makeStep(have = null) {
    const k = K(), P = st.p, job = st.job = {off: false};
    if (have === null) { try { have = (await api(`/api/studio/mv/project?id=${encodeURIComponent(st.id)}`)).parts || []; } catch { have = []; } }
    const done = new Set(have);
    const todo = P.parts.map((_, n) => n).filter(n => P.cast.some((_, w) => !done.has(`${n}-${w}`)));
    if (!todo.length) return renderStep();
    if (!P.view) { try { P.view = await viewOf(); await save(); } catch { P.view = null; } }   // (a song cast before 0.86)
    if (P.opts.game && P.beat === undefined) { try { P.beat = await beatsOf(st.url); } catch { P.beat = null; } await save(); }   // (0.87: once a song)
    body(`<div id="mvProg">${progHtml(100 * (P.parts.length - todo.length) / P.parts.length, "Copying the movement")}</div><p class="hint" id="mvEta"></p>`
      + `<p class="hint">Keep the tracker's window open while it copies: it rests while the window is minimised.</p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn" id="mvStop">Stop</button></div>`);
    $q("#mvStop").onclick = () => { job.off = true; };
    const v = document.createElement("video");
    v.muted = true; v.playsInline = true; v.preload = "auto"; v.src = st.url;
    const t0 = performance.now();
    try {
      await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open")); });
      // (the time left goes by each part's length times how many performers are in it: a crowded part takes far
      // longer than one with a single dancer: on Vroom Vroom, about 10 minutes for a 23-second part with five)
      const work = n => { const [a, b] = P.parts[n], on = new Set(); P.shots.forEach(sh => { if (sh.t1 > a && sh.t0 < b) for (const [w, d] of Object.entries(sh.who || {})) if (d.i >= 0) on.add(w); }); return (b - a) * (0.2 + on.size); };
      let done = 0;
      for (const [j, n] of todo.entries()) {
        const say = (frac, text) => {
          if (!st.box?.isConnected) job.off = true;
          const e = $q("#mvProg"); if (e) e.innerHTML = progHtml(100 * (P.parts.length - todo.length + j + frac) / P.parts.length, text);
        };
        await makePart(v, n, job, say);
        if (job.off) break;
        done += work(n);
        const rate = (performance.now() - t0) / 1000 / done, left = todo.slice(j + 1).reduce((s, m) => s + work(m), 0) * rate;
        // (no guess until there's been real work to go by: a part with nobody in it takes no time)
        const e = $q("#mvEta"), mins = Math.max(1, Math.round(left / 60));
        if (e && performance.now() - t0 > 20000) e.textContent = `About ${mins} minute${mins === 1 ? "" : "s"} left for the movement, then the video is drawn.`;
      }
    } catch (e) { if (!job.off) stuck(couldnt("copy the movement", e), () => makeStep(), {cast: true}); return; }
    finally { v.removeAttribute("src"); v.load(); }
    if (job.off) return stuck("Stopped. What's been copied is kept.", () => makeStep(), {stopped: true});
    renderStep();
  }
  // what the camera follows: each frame, their hips and how tall they'd stand (stature, so a close-up comes in close),
  // as a few points; where the pose model lost them (often a close-up, only a head and shoulders showing), from where
  // the people search found them in that shot
  function camTrack(f, w, t0, step) {
    const P = st.p, asp = (P.vw || 16) / (P.vh || 9);
    const pts = (hip, h) => { const img = Array.from({length: 33}, () => [hip[0], hip[1]]); img[0] = [hip[0], hip[1] - 0.52 * h]; img[31] = [hip[0] - 0.1 * h / asp, hip[1] + 0.48 * h]; img[32] = [hip[0] + 0.1 * h / asp, hip[1] + 0.48 * h]; return {img}; };
    const raw = f.map((p, k) => {
      if (p) return [(p.img[23][0] + p.img[24][0]) / 2, (p.img[23][1] + p.img[24][1]) / 2, stature(p.img, asp)];
      const t = t0 + k * step, sh = P.shots[shotAt(t)], d = sh?.who?.[w];
      if (!d || d.i < 0 || !sh.people?.[d.i]) return null;
      const q = sh.people[d.i].dets.reduce((a2, x) => Math.abs(x.t - t) < Math.abs(a2.t - t) ? x : a2);
      return [q.hip[0], q.hip[1], q.sz || (q.box[3] - q.box[1]) / 1.16];
    });
    // (0.86) a frame that jumps from the ones round it (the pose model's slip, or a glance at someone else) is put
    // back to the middle of the five frames round it in the same shot, so the camera doesn't lurch for a frame
    const shot = raw.map((_, k) => shotAt(t0 + k * step)), med = xs => xs.slice().sort((a, b) => a - b)[xs.length >> 1];
    return raw.map((r, k) => {
      if (!r) return null;
      const near = []; for (let j = k - 2; j <= k + 2; j++) if (raw[j] && shot[j] === shot[k]) near.push(raw[j]);
      return pts([med(near.map(x => x[0])), med(near.map(x => x[1]))], med(near.map(x => x[2])));
    });
  }
  async function makePart(v, n, job, say) {
    const k = K(), P = st.p, [t0, t1] = P.parts[n], step = 1 / k.MOTION_FPS;
    const N = Math.max(2, Math.min(k.MOTION_MAX * k.MOTION_FPS, Math.floor((t1 - t0) / step + 1e-6) + 1));
    const cutFrames = P.cuts.filter(c => c > t0 && c < t0 + (N - 1) * step).map(c => Math.ceil((c - t0) / step - 1e-6));
    const pinK = t => { const x = (t - t0) / step, q = Math.max(0, Math.min(N - 1, Math.round(x))); return cutFrames.includes(q) && x < q - 1e-6 ? q - 1 : q; };
    const pins = [];
    P.shots.forEach(sh => {
      if (sh.t1 <= t0 || sh.t0 >= t1) return;
      P.cast.forEach((_, w) => { const d = sh.who?.[w]; if (d && d.i >= 0) for (const q of sh.people[d.i].dets) if (q.t >= t0 && q.t < t1) pins.push({who: w, k: pinK(q.t), x: q.hip[0], y: q.hip[1]}); });
    });
    const inPart = new Set(pins.map(p => p.who));
    const keep = (w, data) => api("/api/studio/mv/part", {id: st.id, n, who: w, data});
    if (!inPart.size) { for (const w of P.cast.keys()) await keep(w, {absent: true}); return; }
    say(0, `Finding the dancers in ${fmt(t0)} to ${fmt(t1)}`);
    const live = {get off() { return job.off; }, tick: (a, m) => say(0.6 * a / m, `Finding the dancers in ${fmt(t0)} to ${fmt(t1)}`)};   // (stopped when the player stops)
    const frames = await window.StudioScene.bodyPoints(v, t0, N, step, live, cutFrames, true, pins);
    if (job.off) return;
    if (!frames) throw new Error("the people in it couldn't be followed");
    const tracks = window.StudioScene.follow(frames);
    // (0.86: view, the picture inside any black bars, so limbs in the bars count as out of view; fresh, each shot's
    // unseen limbs start from standing rather than as last seen in the shot before)
    tracks.forEach(t => { t.aspect = frames.vw / frames.vh; t.cuts = frames.cuts; t.stillCamera = k.stillCamera(frames, t); if (P.view) t.view = P.view; t.fresh = true; });
    const ready = [];
    for (const w of P.cast.keys()) {
      if (job.off) return;
      const i = simIndex(P.cast[w]), a = k.act(i), tr = inPart.has(w) && tracks.find(t => t.pick === w);
      if (!tr || !a?.sk) { await keep(w, {absent: true}); continue; }
      const what = `Copying ${nameOf(w)}'s movement in ${fmt(t0)} to ${fmt(t1)}`, span = 0.4 / P.cast.length, at = 0.6 + span * w;
      say(at, what);
      // (the closer looks report as they go: the second look the first fifth of this Sim's share, the hands and face the rest)
      const looked = {...tr, f: tr.f.slice()}, sub = {get off() { return job.off; }, tick: (a2, m2) => say(at + span * (0.2 + 0.8 * a2 / Math.max(1, m2)), what)};
      if (k.CAPTURE.second) await k.secondLook(v, looked, t0, step, sub, (a2, m2) => say(at + span * 0.2 * a2 / Math.max(1, m2), what));
      if (k.CAPTURE.facing) await k.facingCheck(v, looked, t0, step, sub);
      const detail = P.opts.hands || P.opts.face ? await k.detailPass(v, looked, t0, step, {hands: P.opts.hands, face: P.opts.face}, sub) : null;
      if (job.off) return;
      const pts = window.StudioScene.cleanTrack(looked);
      // (0.87) the song's beats in this part, as frames: "Move like a Sims 2 animation" comes to rest on them
      if (P.opts.game && P.beat?.beats) pts.beats = P.beat.beats.filter(b => b >= t0 && b <= t0 + (N - 1) * step).map(b => Math.round((b - t0) / step));
      if (P.opts.game && k.CAPTURE.match) { const lib = await k.danceLib(a); if (job.off) return; if (lib) pts.lib = lib; }   // (0.91: moves matched to the game's dances)
      ready.push({w, a, looked, pts, track: looked, make: p2 => window.StudioScene.motionFrom(a, p2, P.opts.feet, false, false, detail, null, P.opts.game ? "game" : "")});
    }
    // (1.00) everyone's movement made together: two performers dancing as a couple can share one of the game's
    // partner dances (copyTogether)
    const made = await k.copyTogether(ready, job);
    if (job.off) return;
    for (const [q, {w, a, looked}] of ready.entries()) {
      if (job.off) return;
      const {report, ...motion} = made[q];
      const cam = P.opts.camera ? window.StudioScene.cameraFrom(camTrack(looked.f, w, t0, step), frames, motion, false, t0, a, framing()) : null;
      await keep(w, {motion, cam, seen: Math.round(1000 * looked.f.filter(Boolean).length / N) / 1000});
    }
  }

  // (0.81) a shot longer than a part is split inside the shot: there each Sim carries on from where the part before
  // left them, instead of their travel across the floor starting again (each part's path starts at its own 0).
  // carry(n, w, part) gives the [x, y] in mm to add to part n's path for performer w; getPart(n, w) fetches a part.
  function travelCarry(P, getPart) {
    const ends = new Map();   // `${n}-${w}`: where part n left performer w, after its own carry, or null
    const split = n => n > 0 && !P.cuts.some(c => Math.abs(c - P.parts[n][0]) < 0.05);
    // (1.03: a part copied without travel, its path rejected, stays where it is: x and y 0 throughout, carried as such,
    // so the Sim doesn't jump back to their place mid-shot)
    const at0 = (m, f) => [m.motion.x?.at(f) || 0, m.motion.y?.at(f) || 0];
    const carry = async (n, w, m) => {
      if (!split(n) || !m || m.absent || !m.motion?.lift?.length) return [0, 0];
      const key = `${n - 1}-${w}`;
      if (!ends.has(key)) {
        const pm = await getPart(n - 1, w);
        if (!pm || pm.absent || !pm.motion?.lift?.length) ends.set(key, null);
        else { const o = await carry(n - 1, w, pm), e = at0(pm, -1); ends.set(key, [e[0] + o[0], e[1] + o[1]]); }
      }
      const e = ends.get(key), s0 = at0(m, 0);
      return e ? [e[0] - s0[0], e[1] - s0[1]] : [0, 0];
    };
    return carry;
  }

  // (1.02) the facing across a split shot: each part sets it from its own clearest frame, so where a shot runs on into
  // the next part the Sim would snap round. Instead the part's turn starts where the part before left it (as that one
  // was drawn, its own carry included) and eases into the part's own over TURN_EASE seconds, linearly; not across a
  // cut. turns(n, w, part) gives part n's turn for performer w as drawn (milliradians), or null to leave it as it is.
  const TURN_EASE = 1.5;
  function turnCarry(P, getPart) {
    const split = n => n > 0 && !P.cuts.some(c => Math.abs(c - P.parts[n][0]) < 0.05);
    const drawn = new Map();   // `${n}-${w}`: part n's turn as drawn, or null if unchanged
    const turns = async (n, w, m) => {
      const key = `${n}-${w}`;
      if (drawn.has(key)) return drawn.get(key);
      let out = null;
      const t = m?.motion?.turn;
      if (split(n) && !m.absent && t?.length) {
        const pm = await getPart(n - 1, w);
        if (pm && !pm.absent && pm.motion?.turn?.length) {
          const before = (await turns(n - 1, w, pm)) || pm.motion.turn, wrap = x => x - 2000 * Math.PI * Math.round(x / (2000 * Math.PI));
          // (eased only up to the part's first cut: the next shot has its own facing)
          const d = wrap(before.at(-1) - t[0]), L = Math.max(1, Math.min(Math.round(TURN_EASE * (m.motion.fps || 15)), ...(m.motion.cuts || []).filter(c => c > 0)));
          if (Math.abs(d) >= 1) out = t.map((v, f) => Math.max(-63000, Math.min(63000, Math.round(v + d * Math.max(0, 1 - f / L)))));
        }
      }
      drawn.set(key, out);
      return out;
    };
    return turns;
  }

  // ---------------------------------------------------------------- 6. drawing it and writing the MP4
  // ISO base media file boxes (ISO/IEC 14496-12), in mp4write.js (1.07: shared with the video editor)
  const {enc, cat, u32, u64, box, runs} = window.StudioMp4;
  // the song's sound as samples to copy: {ts, sizes, durs, data (one array), stsd (its sample description, exactly
  // as the song has it, or made for AAC encoded here), elst (the song's own start trim, if any)}
  async function soundOf() {
    const buf = new Uint8Array(await st.blob.arrayBuffer());
    if (st.p.kind === "mp4") {
      const MP4Box = await K().mp4box(), file = MP4Box.createFile();
      let info = null;
      file.onReady = i => { info = i; };
      const ab = buf.buffer.slice(0); ab.fileStart = 0; file.appendBuffer(ab); file.flush();
      const tr = info?.audioTracks?.[0];
      if (!tr) return null;
      const trk = file.getTrackById(tr.id), sd = trk.mdia.minf.stbl.stsd, samples = trk.samples || [];
      if (!samples.length || !(sd.start >= 0)) return null;
      const stsd = buf.slice(sd.start, sd.start + sd.size);   // (the song's own sample description, byte for byte)
      const data = cat(samples.map(s => buf.subarray(s.offset, s.offset + s.size)));
      // (the song's own edits, in the file's thousandths: a silent start kept as one, then where the sound starts;
      // a length of 0, as fragmented files have, means "to the end")
      const E = trk.edts?.elst?.entries || [], mts = info.timescale || 1000, aDur = samples.reduce((t, x) => t + x.duration, 0), edits = [];
      if (E[0] && E[0].media_time < 0 && E[0].segment_duration > 0) edits.push({media: -1, dur: Math.round(E[0].segment_duration * 1000 / mts)});
      const e = E.find(x => x.media_time >= 0);
      if (e) edits.push({media: e.media_time, dur: e.segment_duration > 0 ? Math.round(e.segment_duration * 1000 / mts) : Math.max(0, Math.round((aDur - e.media_time) * 1000 / tr.timescale))});
      return {ts: tr.timescale, sizes: samples.map(s => s.size), durs: samples.map(s => s.duration), data, stsd, elst: edits.length ? edits : null, copied: true};
    }
    // (a WebM: its sound decoded and encoded as AAC, two channels, 192 kbit/s: mp4write.js)
    if (typeof AudioEncoder === "undefined") return null;
    const pcm = await new OfflineAudioContext(2, 1, 48000).decodeAudioData(buf.buffer.slice(0));
    return window.StudioMp4.aacFrom(pcm);
  }
  // (8.47) Mouthing the words with no face to copy: an estimate from the song alone. A singer is usually in the middle of a stereo
  // recording, so what both sides share, less what differs, is taken in a voice's range (250 to 3,500 Hz), and the mouth opens as it rises
  // above that stretch of the song's usual level. It can't tell words from an instrument that sounds like a voice.
  const SING_FPS = 30;
  function singTrack(buf) {
    const sr = buf.sampleRate, L = buf.getChannelData(0), R = buf.numberOfChannels > 1 ? buf.getChannelData(1) : L, len = L.length, n = Math.max(1, Math.ceil(len / sr * SING_FPS));
    const biquad = (type, hz) => {   // (a second-order filter, Butterworth's shape)
      const w = 2 * Math.PI * Math.min(hz, sr * 0.45) / sr, al = Math.sin(w) / Math.SQRT2, c = Math.cos(w), b1 = type === "low" ? 1 - c : -(1 + c), b0 = Math.abs(b1) / 2, a0 = 1 + al;
      let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
      return x => { const y = (b0 * x + b1 * x1 + b0 * x2 + 2 * c * y1 - (1 - al) * y2) / a0; x2 = x1; x1 = x; y2 = y1; y1 = y; return y; };
    };
    const voice = [biquad("high", 250), biquad("low", 3500)], apart = [biquad("high", 250), biquad("low", 3500)], bright = biquad("high", 1500);
    const mid = new Float64Array(n), side = new Float64Array(n), high = new Float64Array(n);
    for (let i = 0; i < len; i++) {
      const f = Math.min(n - 1, Math.floor(i * SING_FPS / sr)), m = voice[1](voice[0]((L[i] + R[i]) / 2)), s = apart[1](apart[0]((L[i] - R[i]) / 2)), h = bright(m);
      mid[f] += m * m; side[f] += s * s; high[f] += h * h;
    }
    const per = sr / SING_FPS, db = Float64Array.from(mid, (m, f) => 10 * Math.log10(Math.max(0, m - 1.2 * side[f]) / per + 1e-9)), top = Math.max(...db.filter((_, f) => f % 5 === 0), -90);
    const open = new Float32Array(n), wide = new Float32Array(n), span = 3 * SING_FPS;
    let lo = 0, hi = 0, o = 0, w = 0;
    for (let f = 0; f < n; f++) {
      if (f % 6 === 0) { const near = Array.from(db.subarray(Math.max(0, f - span), Math.min(n, f + span + 1))).sort((a, b) => a - b); lo = near[Math.floor(near.length * 0.4)]; hi = Math.max(near[Math.floor(near.length * 0.95)], lo + 6); }
      const to = db[f] < top - 32 ? 0 : Math.max(0, Math.min(1, (db[f] - lo) / (hi - lo))), wd = to > 0.05 ? Math.max(-1, Math.min(1, 4 * high[f] / (mid[f] + 1e-12) - 1)) : 0;
      o += (to - o) * (to > o ? 0.65 : 0.45); w += (wd - w) * 0.4;
      open[f] = 0.8 * o; wide[f] = w;
    }
    return {open, wide};
  }
  const singAt = (tr, t) => { const f = Math.floor(t * SING_FPS); return f >= 0 && f < tr.open.length ? {open: tr.open[f], wide: tr.wide[f]} : null; };
  // Cross-fades between shots, when chosen: half a second, a quarter either side of the cut (shorter where a shot is
  // under a second, so two fades never meet). At time t: null away from a join, else {out, in} (the shots either side),
  // a (how far through, 0 to 1, never either end) and the times each is drawn at. Each side moves on while it's in its
  // own shot and holds its nearest frame outside it: past its cut, its movement, line-up, facing and camera are the
  // next shot's (lineUp, turnCarry, camTrack), so drawn on they'd jump.
  const FADE = 0.5;
  function fadeAt(t) {
    const S2 = st.p.shots, s = shotAt(t), len = j => S2[j].t1 - S2[j].t0;
    const join = j => {   // (the join at shot j's start)
      if (j <= 0 || j >= S2.length) return null;
      const b = S2[j].t0, h = Math.min(FADE / 2, len(j - 1) / 2, len(j) / 2);
      if (!(h > 0) || Math.abs(t - b) >= h) return null;
      let fIn = Math.ceil(b * OUT_FPS - 1e-6);   // (the first frame of the video drawn in shot j)
      if (fIn / OUT_FPS < b) fIn++;
      return {out: j - 1, in: j, a: (t - b + h) / (2 * h), tOut: Math.min(t, (fIn - 1) / OUT_FPS), tIn: Math.max(t, fIn / OUT_FPS)};
    };
    return join(s) || join(s + 1);
  }
  function renderStep() {
    const P = st.p;
    body(`<div id="mvProg">${progHtml(0, "Drawing the video")}</div><p class="hint" id="mvEta"></p><div class="sc-dlg-end"><button type="button" class="btn" id="mvStop">Stop</button></div>`);
    const job = st.job = {off: false};
    $q("#mvStop").onclick = () => { job.off = true; };
    renderAll(job).catch(e => e?.restart ? renderAll(job, true) : Promise.reject(e)).then(name => {
      if (job.off || !name) return stuck("Stopped. What's been drawn is kept.", renderStep, {stopped: true});
      P.stage = "done"; save().catch(() => {});
      doneStep(name);
    }).catch(e => stuck(couldnt("draw the video", e), renderStep, {cast: true}));
  }
  function doneStep(name) {
    body(`<p>The music video is made: ${esc(name)}.</p>${st.p?.opts ? joinsField(st.p.opts.joins) : ""}<div class="sc-dlg-end"><button type="button" class="btn" id="mvRadio" title="Play this song on a station in the game">Put this song on the radio…</button><button type="button" class="btn" id="mvAgain" title="Draw it again with the scene as it is now">Draw it again</button><button type="button" class="btn primary" id="mvGet" title="It goes where your browser keeps downloads">Save the video…</button></div>`);
    $q("#mvRadio").onclick = e => toRadio(e.currentTarget);
    // (the joins can change here too, for Draw it again: they change only the drawing, not the movement)
    const jn = $q("#mvJoins");
    if (jn) jn.onchange = () => { st.p.opts = {...st.p.opts, joins: jn.value === "fade" ? "fade" : "cut"}; store.set("scMvJoins", st.p.opts.joins); save().catch(e => toast(couldnt("keep the choice", e), true)); };
    $q("#mvGet").onclick = e => { if (e.detail > 1) return; const a = document.createElement("a"); a.href = `/api/studio/mv/file?id=${encodeURIComponent(st.id)}`; a.download = name; document.body.appendChild(a); a.click(); a.remove(); toast(`Saving “${name}” where your browser keeps downloads.`); };   // (8.35: not the game's Downloads)
    $q("#mvAgain").onclick = async () => {
      try { await songAndSims(); } catch (e) { return toast(couldnt("draw it again", e), true); }
      renderStep();
    };
  }
  // (Phase 5, P9) the song of a finished music video onto the game's radio: its sound made into a WAV the game plays
  // (16-bit, two channels, 44.1 kHz), then Scene's own Put a song in the game box, with its station, confirm and Undo
  const RADIO_RATE = 44100, RADIO_MAX = 60_000_000;
  function wavOf(buf) {
    const n = buf.length, ch = [buf.getChannelData(0), buf.getChannelData(Math.min(1, buf.numberOfChannels - 1))];
    const out = new DataView(new ArrayBuffer(44 + n * 4)), str = (o, s) => { for (let i = 0; i < 4; i++) out.setUint8(o + i, s.charCodeAt(i)); };
    str(0, "RIFF"); out.setUint32(4, 36 + n * 4, true); str(8, "WAVE"); str(12, "fmt ");
    out.setUint32(16, 16, true); out.setUint16(20, 1, true); out.setUint16(22, 2, true); out.setUint32(24, RADIO_RATE, true);
    out.setUint32(28, RADIO_RATE * 4, true); out.setUint16(32, 4, true); out.setUint16(34, 16, true); str(36, "data"); out.setUint32(40, n * 4, true);
    for (let i = 0, o = 44; i < n; i++) for (const c of ch) { const v = Math.max(-1, Math.min(1, c[i])); out.setInt16(o, v < 0 ? v * 32768 : v * 32767, true); o += 2; }
    return out.buffer;
  }
  async function toRadio(btn) {
    btn.disabled = true;
    try {
      if (!st.blob) await songAndSims();
      const pcm = await new OfflineAudioContext(2, 1, RADIO_RATE).decodeAudioData(await st.blob.arrayBuffer()).catch(() => { throw new Error("its sound couldn't be read"); });
      if (44 + pcm.length * 4 > RADIO_MAX) throw new Error("as a song for the game it would be bigger than 60 MB");
      const title = String(st.p?.name || "Music video").normalize("NFKD").replace(/[\u0300-\u036f'\u2018\u2019.!]/g, "").replace(/[^A-Za-z0-9 _-]+/g, " ").replace(/ {2,}/g, " ").trim().slice(0, 50) || "Music video";
      K().songDialog({file: new File([wavOf(pcm)], title + ".wav", {type: "audio/wav"})});
    } catch (e) { toast(couldnt("put the song on the radio", e), true); }
    finally { btn.disabled = false; }
  }
  // the video, frame by frame: carried on from where the tracker's copy got to, if it matches
  async function renderAll(job, fresh = false) {
    const k = K(), P = st.p, [W, H] = SIZES[P.opts?.size] || SIZES["720"], N = Math.max(1, Math.round(P.dur * OUT_FPS));
    if (typeof VideoEncoder === "undefined") throw new Error("this window can't encode video");
    let codec = "avc1.640028", cfg = {codec, width: W, height: H, bitrate: W >= 1920 ? 10_000_000 : 6_000_000, framerate: OUT_FPS, avc: {format: "avc"}, latencyMode: "quality"};
    if (!(await VideoEncoder.isConfigSupported(cfg).catch(() => ({}))).supported) { cfg = {...cfg, codec: codec = "avc1.42E028"}; if (!(await VideoEncoder.isConfigSupported(cfg).catch(() => ({}))).supported) throw new Error("this window can't encode H.264 video"); }
    const say = (pct, text) => { if (!st.box?.isConnected) job.off = true; const e = $q("#mvProg"); if (e) e.innerHTML = progHtml(pct, text); };
    // where the tracker's copy got to
    const got = await api(`/api/studio/mv/project?id=${encodeURIComponent(st.id)}`);
    let S0 = got.out?.state, at = got.out?.size || 0;
    // (cross-fades or cuts: a stopped video carries on only with the same joins; one stopped before there was a choice had cuts)
    const joins = P.opts?.joins === "fade" ? "fade" : "cut", lips = !!P.opts?.lips && !P.opts.face;   // (8.47: and the same mouthing)
    const ok0 = S0 && S0.v === 1 && S0.w === W && S0.h === H && S0.codec === codec && S0.n === N && (S0.joins || "cut") === joins && !!S0.lips === lips && S0.at <= at && S0.frames > 0;
    if (!ok0 || fresh) S0 = null; else at = S0.at;
    // the scene's view of its own, as Photo makes one
    const have = k.shown(), its = k.drawnItems(), cast = P.cast.map(c => simIndex(c));
    const slots = cast.map(i => have.indexOf(k.act(i)));
    if (slots.some(x => x < 0)) throw new Error("a dancer's Sim is hidden in the scene");
    const ids = new Set(), walk = o => { if (Array.isArray(o)) o.forEach(walk); else if (o && typeof o === "object") for (const [key, val] of Object.entries(o)) {
      if (key === "tex" || key === "coat") (Array.isArray(val) ? val.flat(2) : [val]).forEach(t => typeof t === "string" ? ids.add(t) : walk(t));
      else if (key === "alpha" && typeof val === "string") ids.add(val);   // (Part 9: a coat's see-through map, and a lot's ground layers)
      else if (key === "terr" && val && typeof val === "object") [val.detail, ...(Array.isArray(val.paints) ? val.paints.flat() : [])].forEach(t => typeof t === "string" && ids.add(t));
      else if (key !== "pos" && key !== "uv" && key !== "tri") walk(val); } };
    walk([have.map(a => a.stage), its.map(it => it.stage)]);
    say(0, "Getting the Sims ready");
    await Promise.all([...ids].map(f3dTex));
    const big = document.createElement("canvas"), hidden = new Set();
    let lost = false;
    big.addEventListener("webglcontextlost", () => { lost = true; });
    big.addEventListener("webglcontextrestored", () => { lost = false; });
    let ready; const isReady = new Promise(r => { ready = r; });
    const view = S3View(big, [...have.map(a => a.stage), ...its.map(it => it.stage)], {backdrop: k.backdropOf, size: [W, H], onReady: () => ready(), shadows: () => !k.S.scene.noshadows,
      ghost: q => q < have.length ? k.ghostOfActor(have[q]) : null, hidden: q => hidden.has(q), places: [...have.map(a => a.rec.place), ...its.map(it => it.rec.place)], lot: k.lotView, wide: k.lotWide});   // (328)
    if (!view) throw new Error("3D isn't available");
    k.heldFollow(view, q => { const j = have[q] ? its.indexOf(have[q].held) : -1; return j >= 0 ? have.length + j : undefined; });
    const before = cast.map(i => k.act(i)?.shown || null);   // (the scene's own view as it was, put back after)
    const proxies = cast.map(i => { const a = k.act(i); a.blinks ||= {seed: k.blinkSeed(a)}; return {...a, rec: {...a.rec, keys: [], motion: null, more: []}, blinks: a.blinks}; });
    let enc2 = null;
    try {
      await Promise.race([isReady, new Promise(r => setTimeout(r, 6000))]);
      if (k.lightUp) k.lightUp(view); else view.setLights(k.lights());
      have.forEach((a, q) => {   // (everyone else as they are in the scene)
        if (a.shown) { if (a.shown.face) view.express(a.shown.face, q); view.poseActor(q, a.shown.bones); return; }
        if (a.sk) view.poseActor(q, k.M.bonesOf(a.sk, k.M.world(a.sk)));
      });
      // the sound first (all of it, right after the file's start), then the pictures as they're made
      let snd, avcC = S0 ? Uint8Array.from(S0.avcC) : null, sizes = S0 ? S0.sizes.slice() : [], keys = S0 ? S0.keys.slice() : [];
      const ftyp = box("ftyp", enc.encode("isom"), u32(0x200), enc.encode("isomiso2avc1mp41"));
      const mdatAt = ftyp.length;
      if (!S0) {
        say(0, "Copying the song's sound");
        snd = await soundOf();
        const head = cat([ftyp, u32(1), enc.encode("mdat"), u64(0)]);
        await api("/api/studio/mv/out", {id: st.id, op: "start", data: b64(head)});
        at = head.length;
        const aState = snd ? {ts: snd.ts, sizes: snd.sizes, durs: runs(snd.durs), stsd: Array.from(snd.stsd), elst: snd.elst, copied: snd.copied, at} : null;
        if (snd) for (let p = 0; p < snd.data.length; p += PIECE) {
          const piece = snd.data.subarray(p, p + PIECE);
          await api("/api/studio/mv/out", {id: st.id, op: "add", at, data: b64(piece)});
          at += piece.length;
        }
        S0 = {v: 1, w: W, h: H, codec, n: N, fps: OUT_FPS, joins, lips, frames: 0, at, video0: at, sizes: [], keys: [], avcC: [], sound: aState};
        await api("/api/studio/mv/out", {id: st.id, op: "add", at, data: "", state: S0});
      }
      const state = S0, first = state.frames;
      // the encoder: its pieces gathered and sent about 2 MB at a time, with what's needed to carry on
      let pend = [], pendBytes = 0, sentFrames = first, outFrames = first, encErr = null, lastTs = -1;
      enc2 = new VideoEncoder({
        output: (c, md) => {
          const d = new Uint8Array(c.byteLength); c.copyTo(d);
          if (md?.decoderConfig?.description) { const desc = new Uint8Array(md.decoderConfig.description); if (avcC && avcC.join() !== desc.join()) encErr = Object.assign(new Error("the picture's settings changed"), {restart: true}); avcC = desc; }
          // (the file has no reordering table: frames must come out in order, as Chromium's H.264 encoder gives them)
          if (c.timestamp < lastTs) encErr = new Error("the video encoder put frames out of order");
          lastTs = c.timestamp;
          if (c.type === "key") keys.push(outFrames + 1);
          sizes.push(d.length); pend.push(d); pendBytes += d.length; outFrames++;
        },
        error: e => { encErr = e; }});
      enc2.configure(cfg);
      const flush = async () => {
        if (!pend.length) return;
        const data = cat(pend), n = pend.length;
        pend = []; pendBytes = 0;
        // (in slices the tracker takes; what's needed to carry on goes with the last, so a stop between slices
        // carries on from the last whole send)
        const s2 = {...state, frames: sentFrames + n, at: at + data.length, sizes: sizes.slice(0, sentFrames + n), keys: keys.filter(x => x <= sentFrames + n), avcC: Array.from(avcC || [])};
        for (let p = 0; p < data.length; p += PIECE) {
          const last = p + PIECE >= data.length, piece = data.subarray(p, p + PIECE);
          await api("/api/studio/mv/out", {id: st.id, op: "add", at: at + p, data: b64(piece), ...(last ? {state: s2} : {})});
        }
        at += data.length; sentFrames += n;
      };
      let sing = null;
      if (lips) {
        say(0, "Listening for the words");
        try { sing = singTrack(await new OfflineAudioContext(2, 1, 22050).decodeAudioData(await st.blob.arrayBuffer())); }
        catch (e) { console.warn("music video: the song's sound couldn't be read for mouthing", e); }
      }
      // each frame: its part's movement, who's in the shot, and that shot's camera
      const partOf = t => { const ps = P.parts; let q = 0; while (q < ps.length - 1 && t >= ps[q][1] - 1e-6) q++; return q; };
      // (each part's performers kept while it's drawn; with cross-fades the part before too, as a fade across a part's
      // end draws from both)
      const loaded = new Map(), keepParts = joins === "fade" ? 2 : 1;
      const partData = async (n, w) => { const r = await fetch(`/api/studio/mv/part?id=${encodeURIComponent(st.id)}&n=${n}&who=${w}`); return r.ok ? r.json() : {absent: true}; };
      const carry = travelCarry(P, partData), turns = turnCarry(P, partData);
      const load = async n => {
        if (loaded.has(n)) return loaded.get(n);
        const ms = await Promise.all(P.cast.map(async (_, w) => {
          const m = await partData(n, w), o = await carry(n, w, m), tn = await turns(n, w, m);
          if (!o[0] && !o[1] && !tn) return m;
          return {...m, motion: {...m.motion, ...(o[0] || o[1] ? {x: (m.motion.x || m.motion.lift.map(() => 0)).map(v => v + o[0]), y: (m.motion.y || m.motion.lift.map(() => 0)).map(v => v + o[1])} : {}), ...(tn ? {turn: tn} : {})}};
        }));
        if (P.opts.camera) lineUp(n, ms, placeOf, k.camUsual(k.S.view).dist);
        loaded.set(n, ms);
        while (loaded.size > keepParts) loaded.delete(loaded.keys().next().value);
        return ms;
      };
      const placeOf = w => have[slots[w]]?.rec?.place || {x: 0, y: 0, turn: 0};
      const alive = k.tl().alive !== false, t0 = performance.now();
      const fx = k.fxOn() ? (cv => ({cv, ctx: cv.getContext("2d")}))(Object.assign(document.createElement("canvas"), {width: W, height: H})) : null;
      // (1.07) a frame taken straight from the 3D canvas can be an old picture while the window isn't on screen (the
      // video came out still), so without effects each frame is copied onto a plain canvas first, as the effects do
      const flat = fx ? null : (cv => ({cv, ctx: cv.getContext("2d")}))(Object.assign(document.createElement("canvas"), {width: W, height: H}));
      // (cross-fades) the shot going out is kept here while the one coming in is drawn, then the two are blended here
      const mix = joins === "fade" ? (cv => ({cv, ctx: cv.getContext("2d")}))(Object.assign(document.createElement("canvas"), {width: W, height: H})) : null;
      const gone = () => { if (lost || view.gl.isContextLost()) throw new Error("the 3D picture was lost. What's drawn so far is kept: open it again from Dance from a video to carry on, or try again"); };
      // one picture, as shot s has it at time `at` (from part n, its performers ms): who's in that shot, their movement
      // then, and its lead's camera; the clock (a flame) at the video's own time t. Who's hidden and posed is set
      // afresh each time, so two pictures can be drawn for one frame.
      const drawShot = (s, at, t, n, ms) => {
        const here = present(s), want = leadOf(s);
        hidden.clear();
        let lead = -1;
        P.cast.forEach((_, w) => {
          const part = ms[w], q = slots[w];
          if (!here[w] || !part || part.absent) {
            hidden.add(q);
            const j = its.indexOf(have[q].held); if (j >= 0) hidden.add(have.length + j);   // (and what they hold)
            return;
          }
          if (part.cam && (lead < 0 || w === want)) lead = w;
          const px = proxies[w];
          px.rec.motion = {...part.motion, at: P.parts[n][0]};
          k.showAt(px, at, alive);
          if (px.shown) { view.poseActor(q, px.shown.bones); view.express(sing && w === want ? k.mouthTo(px.shown.face, singAt(sing, at)) : px.shown.face, q); }
        });
        const c = P.opts.camera && lead >= 0 ? camAt({...ms[lead].cam, at: P.parts[n][0]}, at) : k.camUsual(view);   // (1.06 review: Create-a-Sim's camera as this view's usual lens draws it)
        view.clock = t;   // (1.06 review: a flame moves with the video's own time, however long a frame takes to make)
        view.draw(c.yaw, -c.pitch * k.deg, c.zoom, c.lift, c.pan);
      };
      for (let f = first; f < N; f++) {
        if (job.off || encErr) break;
        if (lost) throw new Error("the 3D picture was lost. What's drawn so far is kept: open it again from Dance from a video to carry on, or try again");
        const t = f / OUT_FPS, fade = mix ? fadeAt(t) : null;
        if (fade) {   // (the shot going out at 1 - a, the one coming in at a)
          const nO = partOf(fade.tOut), mO = await load(nO);
          drawShot(fade.out, fade.tOut, t, nO, mO);
          gone();
          mix.ctx.globalAlpha = 1; mix.ctx.drawImage(big, 0, 0, W, H);
          const nI = partOf(fade.tIn), mI = await load(nI);
          drawShot(fade.in, fade.tIn, t, nI, mI);
          gone();
          mix.ctx.globalAlpha = fade.a; mix.ctx.drawImage(big, 0, 0, W, H); mix.ctx.globalAlpha = 1;
        } else {
          const n = partOf(t), ms = await load(n);
          drawShot(shotAt(t), t, t, n, ms);
        }
        const pic = fade ? mix.cv : big;
        // (1.05, plan A) the scene's camera effects, captions and bubbles, drawn over each frame as Photo and Scene's
        // videos draw them; a bubble points at its Sim's head in this frame, and at nothing while they're out of the shot
        // (in a cross-fade, the shot coming in)
        if (fx) k.compose(pic, fx.ctx, W, H, {headShare: g => {
          const q = have.findIndex(a => a.rec.guid === g), w = slots.indexOf(q), a = have[q];
          if (q < 0 || hidden.has(q) || !a?.sk || a.sk.at.head === undefined) return null;
          const b = (w >= 0 ? proxies[w].shown : a.shown)?.bones?.[a.sk.num[a.sk.at.head]], p = b && view.project([b.t[0], b.t[1], b.t[2] + 0.12], q);
          return p && p.depth > 0.01 ? {x: p.x / W, y: p.y / H} : null;   // (Part 9: a head behind the camera has no place on the picture)
        }});
        // (Part 9) asked of the picture itself just before it's taken: the "lost" event only comes in a later task,
        // and a lost picture draws nothing, so a blank frame would go into the file
        if (lost || view.gl.isContextLost()) throw new Error("the 3D picture was lost. What's drawn so far is kept: open it again from Dance from a video to carry on, or try again");
        if (flat) flat.ctx.drawImage(pic, 0, 0, W, H);
        const vf = new VideoFrame(fx ? fx.cv : flat.cv, {timestamp: Math.round(f * 1e6 / OUT_FPS), duration: Math.round(1e6 / OUT_FPS)});
        enc2.encode(vf, {keyFrame: f === first || f % KEY_EVERY === 0});
        vf.close();
        while (enc2.encodeQueueSize > 3 && !encErr) await new Promise(r => { enc2.addEventListener("dequeue", r, {once: true}); setTimeout(r, 100); });
        if (pendBytes >= PIECE) await flush();
        if (f % 15 === 0) {
          const rate = (performance.now() - t0) / 1000 / Math.max(1, f - first + 1);
          say(100 * f / N, `Drawing the video: ${fmt(t)} of ${fmt(P.dur)}`);
          const e = $q("#mvEta"), mins = Math.max(1, Math.round((N - f) * rate / 60)); if (e) e.textContent = `About ${mins} minute${mins === 1 ? "" : "s"} left.`;
        }
      }
      if (encErr) throw encErr;
      await enc2.flush();
      await flush();
      if (job.off) return null;
      // the index at the end, then the media box's length put in at the start, then renamed
      say(100, "Finishing the file");
      const {moov, mdatEnd} = window.StudioMp4.moovFor({W, H, fps: OUT_FPS, durMs: Math.round(P.dur * 1000), sizes, keys, video0: state.video0, avcC, sound: state.sound, mdatAt});
      await api("/api/studio/mv/out", {id: st.id, op: "add", at: mdatEnd, data: b64(moov)});
      await api("/api/studio/mv/out", {id: st.id, op: "patch", at: mdatAt + 8, data: b64(u64(mdatEnd - mdatAt))});
      const fin = await api("/api/studio/mv/out", {id: st.id, op: "end", name: P.name});
      P.renderSecs = Math.round((performance.now() - t0) / 100) / 10;
      return fin.file;
    } finally {
      try { enc2?.close(); } catch {}
      view.close();
      cast.forEach((i, j) => {
        const a = k.act(i), was = before[j];
        if (!a) return;
        a.shown = was;
        if (was && a.slot !== undefined && k.S.view) { k.S.view.poseActor(a.slot, was.bones); k.S.view.express(was.face, a.slot); }
        else { k.posed(a); k.express(a); }
      });
      k.draw();
    }
  }

  // ---------------------------------------------------------------- for the measuring scripts (scratch trackers only)
  // findBench({blob, kind, clicks: [{t, x, y, sim}]}): the cuts, the people in each shot and who was found where, as
  // the dialog would have them, without the dialog
  async function findBench(o) {
    const k = K(), t0 = performance.now();
    st.blob = o.blob; st.url = URL.createObjectURL(o.blob);
    const v = document.createElement("video");
    v.muted = true; v.preload = "auto"; v.src = st.url;
    await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open")); });
    st.p = {v: 1, name: "bench", dur: v.duration, vw: v.videoWidth, vh: v.videoHeight, kind: o.kind || "mp4", cuts: [], shots: [], cast: [], parts: []};
    const cuts = o.cuts || await k.findCuts(st.url, 0, v.duration, {off: false}, o.kind === "webm" ? null : o.blob);
    const b = [0, ...cuts.filter(c => c > 0.05 && c < v.duration - 0.05), v.duration];
    st.p.cuts = b.slice(1, -1); st.p.shots = b.slice(0, -1).map((x, i) => ({t0: x, t1: b[i + 1]}));
    const t1 = performance.now();
    st.looks = new Map();
    for (const c of o.clicks) {
      await k.seekTo(v, c.t);
      const cv = grab(v), found = await peopleIn(cv);
      const p = found.sort((a, b2) => Math.hypot(a.hip[0] - c.x, a.hip[1] - c.y) - Math.hypot(b2.hip[0] - c.x, b2.hip[1] - c.y))[0];
      st.p.cast.push({sim: c.sim, name: c.sim, t: c.t, x: p ? p.hip[0] : c.x, y: p ? p.hip[1] : c.y});
      if (p) st.looks.set(c.sim, summary(await describe(cv, [p])));
    }
    await findAll(v, {off: false}, () => {});
    st.p.cast.forEach(c => { c.look = st.looks.get(c.sim); });
    castShots(); assign();
    const secs = (performance.now() - t1) / 1000;
    st.p.cast.forEach(c => { c.look = null; });
    v.removeAttribute("src"); v.load(); URL.revokeObjectURL(st.url);
    const project = st.p;
    return {cutSecs: (t1 - t0) / 1000, findSecs: secs, cal: project.cal, cast: project.cast, shots: project.shots, project};
  }
  // asks the bench answers by a function ask(shot, who) -> person index or -1, as the player would; the counts
  function answerBench(ask) {
    let asked = 0;
    for (;;) {
      const left = asks();
      if (!left.length) break;
      const [s, w] = left[0];
      (st.p.shots[s].ans ||= {})[w] = ask(s, w);
      asked++;
      assign();
    }
    return {asked, shots: st.p.shots};
  }

  window.StudioMusicVideo = {open, stuck, castStep: () => castStep(), findBench, answerBench, partsOf: () => partsOf(), askStep: () => askStep(), get state() { return st; }, alike, calibrate, travelCarry, turnCarry, leadOf, stature, barsOf, lineUp, beatsFrom, beatsOf, fadeAt, singTrack, singAt, wavOf, toRadio};
})();
