  // ---------------------------------------------------------------- the camera copied from a video (0.20)
  // Ours, measured two ways. (a) The framing of the person the Sim copies: how big they are in the picture gives the
  // zoom, where they are gives the pan and height (in their own body heights, so it holds whatever the zoom). (b) How
  // the background moves (a small grey copy of each frame, the person left out, matched shift by shift): a sudden
  // jump is a cut, where the smoothing starts again; a background sliding while they turn suggests the camera went
  // round them. Every channel smoothed with a One Euro filter (Casiez et al.), which keeps quick moves and calms jitter.
  const SIM_HEIGHT = 1.7;
  function oneEuro(fps, mincut = 1, beta = 0.3, dcut = 1) {
    let x = null, dx = 0;
    const alpha = c => { const te = 1 / fps, tau = 1 / (2 * Math.PI * c); return 1 / (1 + tau / te); };
    return {reset() { x = null; dx = 0; }, f(v) {
      if (x === null) { x = v; return v; }
      const d = (v - x) * fps, ad = alpha(dcut);
      dx = ad * d + (1 - ad) * dx;
      const a = alpha(mincut + beta * Math.abs(dx));
      return (x = a * v + (1 - a) * x);
    }};
  }
  // the background's shift from one small grey frame to the next (pixels), and how different they still are after it;
  // the person's box (a little bigger) left out
  function bgShift(a, b, w, h, box) {
    const R = 6, step = 3;
    const out = (x, y) => box && x >= (box[0] - 0.05) * w && x <= (box[2] + 0.05) * w && y >= (box[1] - 0.05) * h && y <= (box[3] + 0.05) * h;
    const sadAt = (dx, dy) => {
      let sum = 0, n = 0;
      for (let y = R; y < h - R; y += step) for (let x = R; x < w - R; x += step) {
        if (out(x, y)) continue;
        sum += Math.abs(a[y * w + x] - b[(y + dy) * w + x + dx]); n++;
      }
      return n < 60 ? NaN : sum / n;   // (too little background to tell: the person fills the frame)
    };
    // (every second shift first, then the eight round the best: about a third of the work of trying them all)
    let best = {dx: 0, dy: 0, sad: Infinity};
    const tryAt = (dx, dy) => { const v = sadAt(dx, dy); if (v < best.sad) best = {dx, dy, sad: v}; return v; };
    if (isNaN(tryAt(0, 0))) return {dx: 0, dy: 0, sad: NaN};
    for (let dy = -R; dy <= R; dy += 2) for (let dx = -R; dx <= R; dx += 2) if (dx || dy) tryAt(dx, dy);
    const c = best;
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
      const x = c.dx + dx, y = c.dy + dy;
      if ((dx || dy) && Math.abs(x) <= R && Math.abs(y) <= R) tryAt(x, y);
    }
    return best;
  }
  // [{dx, dy, sad, cut}] for every frame (the first: no move), from bodyPoints' small grey frames
  // (0.31) whether the camera stood still behind someone (its background moved less than a twentieth of the picture
  // in all, cuts aside): only then is their place in the picture where they are on the floor. A photo stands still.
  function stillCamera(frames, track) {
    if (frames.length <= 2) return true;
    const bg = backgroundMoves(frames, track.f), w = frames.gw || 1, h = frames.gh || 1;
    let x = 0, y = 0, x0 = 0, x1 = 0, y0 = 0, y1 = 0, moved = 0;
    bg.forEach(b => {
      if (b.cut || !isFinite(b.dx)) { x = y = 0; return; }   // (each shot from where it starts)
      x += b.dx; y += b.dy; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
      if (Math.abs(b.dx) + Math.abs(b.dy) >= 2) moved++;
    });
    // (the background's drift in all, and how often it really moved: a tripod's shake and noise of a pixel either way
    // doesn't add up to a moving camera)
    return (x1 - x0) / w < 0.05 && (y1 - y0) / h < 0.05 && moved < 0.1 * bg.length;
  }
  function backgroundMoves(frames, track) {
    frames._bgs ||= new Map();
    if (frames._bgs.has(track)) return frames._bgs.get(track);   // (worked out once for each person followed)
    const g = frames.grey, w = frames.gw, h = frames.gh, out = [{dx: 0, dy: 0, sad: 0, cut: false}];
    if (!g?.length) return frames.map(() => ({dx: 0, dy: 0, sad: 0, cut: false}));
    for (let f = 1; f < g.length; f++) {
      const p = track?.[f] || track?.[f - 1];
      out.push(bgShift(g[f - 1], g[f], w, h, p ? boxOf(p.img) : null));
    }
    const sads = out.map(o => o.sad).filter(isFinite).sort((x, y) => x - y), med = sads[Math.floor(sads.length / 2)] || 0;
    out.forEach((o, k) => { o.cut = (!frames.cutsKnown && o.sad > Math.max(30, 4 * med)) || !!frames.cuts?.has(k); });   // (a cut: one the cut search found or one marked; 0.51: only where it hasn't looked, far more different than frames usually are, which a flash can be too)
    frames._bgs.set(track, out);
    return out;
  }
  // whether the camera looks to have gone round them while they turned: the background sliding sideways in the
  // frames where their facing changes
  function orbitLikely(frames, track, motion) {
    const bg = backgroundMoves(frames, track);
    let slide = 0, n = 0;
    for (let f = 1; f < motion.turn.length; f++) {
      if (Math.abs(motion.turn[f] - motion.turn[f - 1]) < 20 || bg[f].cut) continue;   // (turning: 0.02 rad a frame or more)
      slide += Math.abs(bg[f].dx); n++;
    }
    return n >= 4 && slide / n > 1.2;
  }
  // the camera track: each frame's turn, zoom, pan and height, from the scene's camera as it is now
  // (a copy made again starts from the scene's own camera, not from wherever the last copy had left it: a track's
  // first frame is that camera; in orbit mode the camera looks at the lead Sim's hips, so it goes round them)
  function cameraFrom(track, frames, motion, orbit, at, lead, ref0 = null) {
    const T = S.scene.camtrack, now = cam();
    const c0 = T ? {yaw: T.yaw[0], pitch: T.pitch, zoom: T.zoom[0], lift: T.lift[0], pan: [T.px[0], T.py[0]]} : {...now, pan: [...now.pan]};
    // (0.75: ref0.centre, a music video's: the camera centred on the lead Sim, as in orbit mode, since several Sims
    // stand apart and the scene's camera looks at none of them in particular)
    const hip0 = (orbit || ref0?.centre) && lead && worldOf(lead, "pelvis"), b = S.view?.camera?.base;
    if (hip0 && b) { c0.pan = [hip0[0] - b[0], hip0[1]]; c0.lift = hip0[2] - b[1]; }
    const n = motion.lift.length, W = frames.vw || 1, H = frames.vh || 1, bg = backgroundMoves(frames, track);
    const lt = lead?.rec?.place?.turn || 0, lc = Math.cos(lt), ls = Math.sin(lt);   // (the lead's travel, from their own space into the room's)
    const travelAt = f => motion.x && !orbit ? [(lc * motion.x[f] - ls * motion.y[f]) / 1000, (ls * motion.x[f] + lc * motion.y[f]) / 1000] : [0, 0];
    const fe = {zoom: oneEuro(MOTION_FPS, 0.8, 0.2), px: oneEuro(MOTION_FPS, 0.8, 0.2), py: oneEuro(MOTION_FPS, 0.8, 0.2), lift: oneEuro(MOTION_FPS, 0.8, 0.2), yaw: oneEuro(MOTION_FPS, 1, 0.3)};
    const out = {at, fps: MOTION_FPS, pitch: c0.pitch, yaw: [], zoom: [], px: [], py: [], lift: []};
    let ref = ref0 ? {hgt: ref0.hgt, fromMid: [...ref0.fromMid]} : null, last = null;   // (0.75: ref0, the music video's: one framing for every part of a song)
    for (let f = 0; f < n; f++) {
      const p = track[f] || last;
      if (bg[f]?.cut) for (const k in fe) fe[k].reset();   // (a cut: no smoothing across it)
      if (!p) { for (const k of ["yaw", "zoom", "px", "py", "lift"]) out[k].push(out[k].length ? out[k].at(-1) : (k === "yaw" ? c0.yaw : k === "zoom" ? c0.zoom : k === "px" ? c0.pan[0] : k === "py" ? c0.pan[1] : c0.lift)); continue; }
      last = p;
      const bx = boxOf(p.img), hgt = Math.max(0.05, bx[3] - bx[1]), hip = hipOf(p);
      // (where they are from the middle of the picture, in their own body heights, so a zoom alone doesn't move them)
      const fromMid = [(hip[0] - 0.5) * W / H / hgt, (hip[1] - 0.5) / hgt];
      ref ||= {hgt, fromMid};
      const yaw = c0.yaw + (orbit ? (motion.turn[f] - motion.turn[0]) / 1000 : 0);   // (0.55: from the scene's camera as it is)
      const zr = ref0?.centre ? [0.1, 30] : [0.25, 4];   // (0.75: a music video's close-ups come in far closer than one clip's steps)
      const zoom = Math.max(ZOOM[0], Math.min(ZOOM[1], c0.zoom * Math.max(zr[0], Math.min(zr[1], hgt / ref.hgt))));
      const dxb = fromMid[0] - ref.fromMid[0], dyb = fromMid[1] - ref.fromMid[1];
      out.yaw.push(fe.yaw.f(yaw)); out.zoom.push(fe.zoom.f(zoom));
      // (0.27) a Sim that travels across the floor is followed, and the person's place in the picture is laid on top: a
      // camera that tracked the dancer keeps them where they were in shot, a still one lets them cross it
      const tw = travelAt(f);
      out.px.push(fe.px.f(c0.pan[0] + tw[0] + dxb * SIM_HEIGHT * Math.cos(yaw))); out.py.push(fe.py.f(c0.pan[1] + tw[1] - dxb * SIM_HEIGHT * Math.sin(yaw)));
      out.lift.push(fe.lift.f(c0.lift + dyb * SIM_HEIGHT + (ref0?.centre ? (motion.lift[f] || 0) / 1000 : 0)));   // (0.75: centred on the lead, so their hips' rise and fall is followed as their travel is)
    }
    for (const k of ["yaw", "zoom", "px", "py", "lift"]) out[k] = out[k].map(v => Math.round(v * 1000) / 1000);
    return out;
  }
  // the scene's camera as its copied track has it at this moment (before it starts and after it ends: none, so camera
  // points and the camera moved by hand work there)
  function camTrackAt(at) {
    const T = S.scene.camtrack;
    if (!T || at < T.at || at > T.at + (T.zoom.length - 1) / T.fps + 1e-6) return null;
    const n = T.zoom.length, f = Math.min(n - 1, (at - T.at) * T.fps), f0 = Math.floor(f), f1 = Math.min(n - 1, f0 + 1), w = f - f0, mix = k => T[k][f0] + (T[k][f1] - T[k][f0]) * w;
    return {yaw: mix("yaw"), pitch: T.pitch, zoom: mix("zoom"), lift: mix("lift"), pan: [mix("px"), mix("py")]};
  }

  // ---------------------------------------------------------------- Copy movement from a video (step 10)
  // MediaPipe's pose model (studio/vendor/mediapipe, Apache 2.0) finds the people in each frame, in the page: the video
  // never leaves the PC. S3.fromPoints turns one person's points into bone turns on the chosen Sim, kept as that Sim's
  // copied movement on the timeline (15 frames a second, up to 30 seconds).
  const MOTION_FPS = 15, MOTION_MAX = 30;
  const MOTION_BONES = ["pelvis", "spine0", "spine1", "spine2", "neck", "head", "l_upperarm", "l_forearm", "l_hand", "r_upperarm", "r_forearm", "r_hand",
                        "l_thigh", "l_calf", "l_foot", "r_thigh", "r_calf", "r_foot"];
  const SPEEDS = [[0.5, "Half speed"], [1, "As filmed"], [1.5, "One and a half times"], [2, "Twice as fast"]];
  const MV = {job: null, url: "", used: false, token: null, end: null};   // (end: the open copy box's own closing: copy_box.js)
  // (0.19) thresholds of 0.3, as MediaPipe's own guidance suggests for small or unusual poses; the picture model for
  // close looks at a small person is a second one, in IMAGE mode
  // (0.27) how the analysis runs (the measuring harness switches these to compare)
  const CAPTURE = {heavy: true, smooth: true, body: true, depth: true, anchor: true, second: true, ease: true, facing: true,   // (0.58: second, the second look; ease, lost limbs easing to a relaxed stance)
                   palm: true, natural: true, wrist: true, seat: true, match: true, mirrorMoves: true, partnerMoves: true, pairs: true, easePins: true, pace: 0.5};   // (0.87: the wrist turned by the hand reader's palm, hands as a mix of the game's shapes, wrists eased into the game's range)
  const MAX_SCENE_MOTION = 400000;   // (numbers in all the Sims' copied movement: studio_server.py's MAX_SCENE_MOTION)
  // (0.27) heavy: MediaPipe's most accurate pose model, for each person's own close look (slower; the search for people
  // keeps the full one)
  const poseOptions = (mode, numPoses, heavy = false) => (
      {baseOptions: {modelAssetPath: `/studio/lib/pose_landmarker_${heavy ? "heavy" : "full"}.task`, delegate: "CPU"}, runningMode: mode, numPoses,   // (CPU: no extra 3D context next to Scene's own)
       minPoseDetectionConfidence: 0.3, minPosePresenceConfidence: 0.3, minTrackingConfidence: 0.3});
  const poseModel = async (mode = "VIDEO", numPoses = 4, heavy = false) => mpTask("PoseLandmarker", poseOptions(mode, numPoses, heavy));
  // one worker of ours, started with `first`: {ask, waiting(): how many answers it owes, close, dead(): it stopped}
  async function mpWorker(first) {
    const w = new Worker("/studio/mpworker.js", {type: "module"}), pend = new Map();
    let seq = 0, gone = false;
    const end = why => { gone = true; w.terminate(); for (const p of pend.values()) p.no(new Error(why)); pend.clear(); };
    w.onmessage = e => { const p = pend.get(e.data.id); if (p) { pend.delete(e.data.id); e.data.err ? p.no(new Error(e.data.err)) : p.ok(e.data); } };
    w.onerror = e => { e.preventDefault?.(); end(e.message || "the worker stopped"); };
    // (a worker that stops without a word, as one the browser closes for memory can, mustn't leave the search
    // waiting for ever: each answer has a time limit)
    const ask = (msg, give = [], ms = 60000) => new Promise((ok, no) => {
      if (gone) return no(new Error("the worker stopped"));
      const id = ++seq, tm = setTimeout(() => { if (pend.delete(id)) { no(new Error("the model stopped answering")); end("the model stopped answering"); } }, ms);
      pend.set(id, {ok: v => { clearTimeout(tm); ok(v); }, no: e => { clearTimeout(tm); no(e); }});
      w.postMessage({...msg, id}, give);
    });
    const one = {ask, waiting: () => pend.size, close: () => end("closed"), dead: () => gone};
    try { await ask(first); } catch (e) { one.close(); throw e; }
    return one;
  }
  // (0.35) the pose model in workers (mpworker.js): finding people runs off the page, and several looks run at once,
  // one worker each (count of them; VIDEO mode keeps to one, as its frames must come in order). Each detect takes a
  // picture (canvas or video, copied as it is when called) and answers {landmarks, worldLandmarks} as MediaPipe does.
  // Where a worker can't start, the page's own model does the same, so nothing else changes.
  async function poseWorkers(mode, numPoses, heavy = false, count = 1) {
    const kind = mode + (heavy ? "-heavy" : "");
    poseWorkers.bad ||= new Set();   // (the kinds that couldn't start in a worker this visit: the page's model for those)
    if (typeof Worker === "function" && !poseWorkers.bad.has(kind)) {
      const ws = [];
      try {
        for (let i = 0; i < (mode === "VIDEO" ? 1 : count); i++) ws.push(await mpWorker({op: "init", mode, numPoses, heavy}));
        const pts = list => list.map(L => L.map(([x, y, z, v]) => ({x, y, z, visibility: v})));
        const run = async (img, ts) => {
          const bmp = await createImageBitmap(img), one = ws.reduce((a, b) => (b.waiting() < a.waiting() ? b : a));   // (the least busy)
          const r = await one.ask({op: "detect", bmp, ts}, [bmp], 30000);
          return {landmarks: pts(r.img), worldLandmarks: pts(r.world)};
        };
        return {detect: img => run(img), detectForVideo: (img, ts) => run(img, ts), close: () => ws.forEach(x => x.close()), workers: ws.length};
      } catch (e) {
        ws.forEach(x => x.close());
        poseWorkers.bad.add(kind);   // (not here: the page's own model for this kind from now on)
      }
    }
    const m = await poseModel(mode, numPoses, heavy);
    return {detect: async img => m.detect(img), detectForVideo: async (img, ts) => m.detectForVideo(img, ts), close: () => m.close(), workers: 0};
  }
  // a frame: seeked (the frame is ready to draw then; requestVideoFrameCallback doesn't come for a paused video that
  // isn't painted, so it isn't waited for)
  const seekTo = (v, t) => new Promise(ok => {
    if (v instanceof HTMLCanvasElement) return ok();   // (0.30: a photo, read as a video that stands still)
    let done = false;
    const end = () => { if (!done) { done = true; clearTimeout(tm); ok(); } };
    const tm = setTimeout(end, 4000);
    v.addEventListener("seeked", end, {once: true});
    v.currentTime = t;
  });
  // (0.51) The cuts in an edited video. Every frame where the browser can decode the file itself (an MP4, through
  // WebCodecs and mp4box.js: several times quicker than moving a video along, and to the frame); else a frame every
  // tenth of a second as before. Each frame is a small grey copy with its light evened out (its average and spread made
  // the same), so a flash, strobe or lighting change doesn't look like a new picture; black frames between shots are
  // left out. A cut is a change far bigger than round it, the largest near it, where the few frames before and the few
  // after differ on average too (lightning inside one shot averages out), and the picture doesn't come back a moment
  // later (a flash). Tried on the owner's Vroom Vroom video against hand-checked frames (scratch notes): 21 of 23
  // disputed real cuts found (the old way 3), 12 of 30 lighting changes taken for cuts (the old way 19), and all 81
  // cuts both ways agreed on kept. Seconds into the video, to a hundredth; null if stopped.
  const CUT = {min: 0.35, rel: 3, win: 0.5, avg: 0.2, peak: 0.08, avgMin: 0.35, flash: 0.3, flashAbs: 0.45, flashRel: 0.5, w: 64};   // (avg, peak, win, flash: seconds)
  const greyOf = d => {   // (RGBA to light, evened out: null for a black frame)
    const N = d.length >> 2, g = new Float32Array(N);
    let s = 0, s2 = 0;
    for (let q = 0; q < N; q++) { const y = (d[4 * q] * 77 + d[4 * q + 1] * 150 + d[4 * q + 2] * 29) / 256; g[q] = y; s += y; s2 += y * y; }
    const m = s / N, sd = Math.sqrt(Math.max(0, s2 / N - m * m));
    if (m < 12 && sd < 4) return null;
    const k = 1 / Math.max(sd, 4);
    for (let q = 0; q < N; q++) g[q] = (g[q] - m) * k;
    return g;
  };
  const meanAbs = (a, b) => { let s = 0; for (let q = 0; q < a.length; q++) s += Math.abs(a[q] - b[q]); return s / a.length; };
  const evened = xs => {   // (the average of several evened-out frames, evened out again)
    const n = xs[0].length, o = new Float32Array(n);
    for (const x of xs) for (let q = 0; q < n; q++) o[q] += x[q] / xs.length;
    let s = 0, s2 = 0; for (let q = 0; q < n; q++) { s += o[q]; s2 += o[q] * o[q]; }
    const m = s / n, sd = Math.sqrt(Math.max(1e-6, s2 / n - m * m));
    for (let q = 0; q < n; q++) o[q] = (o[q] - m) / sd;
    return o;
  };
  // the cuts among frames [{t, x (evened-out grey, or null if black)}], in order
  function cutsFrom(fr) {
    const ks = fr.map((f, k) => (f.x ? k : -1)).filter(k => k >= 0);
    if (ks.length < 3) return [];
    const fps = (ks.length - 1) / Math.max(1e-3, fr[ks[ks.length - 1]].t - fr[ks[0]].t);
    const d = new Map();
    for (let i = 1; i < ks.length; i++) d.set(ks[i], [meanAbs(fr[ks[i]].x, fr[ks[i - 1]].x), ks[i - 1]]);
    const kd = ks.slice(1), W = Math.max(5, Math.round(CUT.win * fps)), L = Math.round(CUT.flash * fps), out = [];
    const AV = Math.max(3, Math.round(CUT.avg * fps)), PK = Math.max(1, Math.round(CUT.peak * fps));
    kd.forEach((k, i) => {
      const [dk, a] = d.get(k);
      const near = kd.slice(Math.max(0, i - W), i + W + 1).filter(j => j !== k).map(j => d.get(j)[0]).sort((x, y) => x - y), med = near.length ? near[near.length >> 1] : 0;
      if (!(dk > Math.max(CUT.min, CUT.rel * med))) return;
      if (kd.slice(Math.max(0, i - PK), i + PK + 1).some(j => j !== k && d.get(j)[0] > dk)) return;   // (the largest near it)
      const ii = i + 1, A = ks.slice(Math.max(0, ii - AV), ii).map(j => fr[j].x), B = ks.slice(ii, ii + AV).map(j => fr[j].x);
      if (A.length && B.length && meanAbs(evened(A), evened(B)) < CUT.avgMin) return;   // (the same on average: lightning, not a new shot)
      let later = null;
      for (let j = k + L; j < Math.min(fr.length, k + L + 4) && !later; j++) later = fr[j].x;
      if (later && meanAbs(later, fr[a].x) < Math.min(CUT.flashAbs, CUT.flashRel * dk)) return;   // (back as it was: a flash)
      out.push(Math.round((fr[k].t - 0.001) * 1000) / 1000);   // (just before the new shot's first frame, to a thousandth)
    });
    return out;
  }
  // (0.51) mp4box.js (GPAC, BSD-3-Clause; vendored and pinned as the pose model's files are): reads an MP4's video
  // samples for the browser's own decoder. mp4File: a new file to read into, keeping its video data (since 2.0 mp4box
  // lets it go as it's read unless asked, and the samples then come out empty). boxBytes: a box's own bytes as the file has them,
  // without its 8-byte head (never written out again by mp4box: 2.6.0 clears four bits of an HEVC video's settings that are meant to be set)
  let mp4boxP = null;
  const mp4box = () => (mp4boxP ||= import("/studio/lib/mp4box.all.mjs").catch(() => { mp4boxP = null; throw new Error("its reader didn't load"); }));
  const mp4File = async () => (await mp4box()).createFile(true);
  const boxBytes = (buf, box) => new Uint8Array(buf.slice(box.start + 8, box.start + box.size));
  // every frame from t0 to t1 of an MP4 (a File, or the tracker's own copy by its address), small and with its light
  // evened out, decoded by the browser (WebCodecs); null if that can't be done here (WebM, an odd file, an old
  // browser): the caller then moves a video along instead
  async function framesDecoded(src, t0, t1, job) {
    if (typeof VideoDecoder === "undefined" || !src) return null;
    let buf;
    try { buf = src instanceof Blob ? await src.arrayBuffer() : /^\/api\/studio\/video\?/.test(src) ? await (await fetch(src)).arrayBuffer() : null; } catch { return null; }
    if (!buf || job.off) return null;
    if (buf.byteLength < 8 || new DataView(buf).getUint32(0) === 0x1A45DFA3) return null;   // (a WebM: not one of mp4box's)
    const file = await mp4File().catch(() => null);
    if (!file) return null;
    let info = null, bad = false;
    file.onReady = i => { info = i; }; file.onError = () => { bad = true; };
    try { buf.fileStart = 0; file.appendBuffer(buf); file.flush(); } catch { return null; }
    const tr = info?.videoTracks?.[0];
    if (bad || !tr) return null;
    const entry = file.getTrackById(tr.id)?.mdia?.minf?.stbl?.stsd?.entries?.[0], box = entry && (entry.avcC || entry.hvcC || entry.vpcC || entry.av1C);
    const description = box && boxBytes(buf, box);
    const config = {codec: tr.codec, codedWidth: tr.video.width, codedHeight: tr.video.height, ...(description ? {description} : {})};
    try { if (!(await VideoDecoder.isConfigSupported(config)).supported) return null; } catch { return null; }
    // (the file's own times start where its edit list says: as the video shows them, its first frame at 0)
    const trak = file.getTrackById(tr.id), shift = (trak?.edts?.elst?.entries || []).find(e => e.media_time >= 0)?.media_time || 0;
    const samples = [];
    file.onSamples = (id, user, got) => { for (const x of got) samples.push(x); };
    try { file.setExtractionOptions(tr.id, null, {nbSamples: 1e9}); file.start(); file.flush(); } catch { return null; }
    if (!samples.length) return null;
    const ts = x => (x.cts - shift) / x.timescale;
    let first = 0;   // (from the key frame at or before t0)
    for (let k = 0; k < samples.length; k++) { if (samples[k].is_sync && ts(samples[k]) <= t0 + 1e-6) first = k; if (ts(samples[k]) > t0) break; }
    const w = CUT.w, h = Math.max(8, Math.round(w * tr.video.height / Math.max(1, tr.video.width)));
    const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
    const g = cv.getContext("2d", {willReadFrequently: true}), out = [];
    let failed = false;
    const dec = new VideoDecoder({
      output: f => {
        try {
          const t = f.timestamp / 1e6;
          if (t >= t0 - 1e-3 && t <= t1 + 1e-3) { g.drawImage(f, 0, 0, w, h); out.push({t, x: greyOf(g.getImageData(0, 0, w, h).data)}); }
        } finally { f.close(); }
      },
      error: () => { failed = true; },
    });
    try {
      dec.configure(config);
      const last = samples.findIndex(x => ts(x) > t1 + 1);   // (a second past the end: frames come out of order)
      const end = last < 0 ? samples.length : last;
      for (let k = first; k < end; k++) {
        if (job.off) return null;
        if (failed) return null;
        while (dec.decodeQueueSize > 12 && !failed) await new Promise(r => { dec.addEventListener("dequeue", r, {once: true}); setTimeout(r, 50); });   // (its own dequeue event: timers alone are slowed to once a second in a hidden window)
        const x = samples[k];
        dec.decode(new EncodedVideoChunk({type: x.is_sync ? "key" : "delta", timestamp: Math.round(1e6 * ts(x)), duration: Math.round(1e6 * x.duration / x.timescale), data: x.data}));
        x.data = null;   // (let go: the decoder has its own copy)
        if (k % 30 === 0) job.tick?.(k - first + 1, end - first);
      }
      await dec.flush();
    } catch { return null; }
    finally { try { dec.close(); } catch {} }
    if (failed || job.off) return null;
    return out.sort((a, b) => a.t - b.t);
  }
  async function findCuts(url, t0, t1, job, src = null) {
    const fast = await framesDecoded(src, t0, t1, job).catch(() => null);
    if (job.off) return null;
    if (fast?.length > 2) return cutsFrom(fast);
    // (where the browser can't decode the file itself: a copy of the video of its own, moved along a tenth of a second
    // at a time, then a closer look round each cut at a fortieth)
    const v = document.createElement("video");
    v.muted = true; v.preload = "auto"; v.src = url;
    try {   // (0.74: a time limit, and the copy let go if it never opens)
      await new Promise((ok, no) => {
        v.onloadeddata = ok; v.onerror = () => no(new Error("the video wouldn't open"));
        setTimeout(() => no(new Error("the video took too long to open")), 20000);
      });
    } catch (e) { v.removeAttribute("src"); v.load(); throw e; }
    if (job.off) { v.removeAttribute("src"); v.load(); return null; }
    const STEP = 0.1, w = CUT.w, h = Math.max(8, Math.round(w * v.videoHeight / Math.max(1, v.videoWidth)));
    const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
    const g = cv.getContext("2d", {willReadFrequently: true});
    const grab = () => { g.drawImage(v, 0, 0, w, h); return greyOf(g.getImageData(0, 0, w, h).data); };
    const n = Math.max(2, Math.floor((t1 - t0) / STEP) + 1), fr = [];
    try {
      for (let k = 0; k < n; k++) {
        while (document.hidden && !job.off) await new Promise(r => setTimeout(r, 400));
        if (job.off) return null;
        const t = t0 + k * STEP;
        await seekTo(v, t);
        fr.push({t, x: grab()});
        job.tick?.(k + 1, n);
      }
      const out = [];
      for (const c of cutsFrom(fr)) {   // (each to within a frame: the biggest change in a closer look at the tenth of a second before it, where the cut is, and a little either side; it started after some of them, which came out two frames late, 2306)
        if (job.off) return null;
        let prevF = null, best = c, bestD = -1;
        for (let j = 0; j <= 7; j++) {
          const t = Math.max(0, c - 0.15 + j * 0.025);
          await seekTo(v, t);
          const cur = grab();
          if (prevF && cur) { const dd = meanAbs(cur, prevF); if (dd > bestD) { bestD = dd; best = t - 0.001; } }
          if (cur) prevF = cur;
        }
        out.push(Math.round(best * 1000) / 1000);
      }
      return out;
    } finally { v.removeAttribute("src"); v.load(); }
  }
  const boxOf = img => {   // (a person's box in the picture, 0 to 1, from their points)
    const xs = img.map(q => q[0]), ys = img.map(q => q[1]);
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  };
  // a square of the frame looked at close, drawn bigger: every pose in it, put back in the frame's own terms (the world
  // points are about the hips, so they stand as they are)
  const CROP = 384, MAX_PEOPLE = 6, PERSON_COLOURS = ["#4fc3f7", "#ffb74d", "#aed581", "#f06292", "#ce93d8", "#fff176"];   // (0.29: six people followed at once, up from four: a crowd of five had one left out and the others swapping)
  // (0.35) the place looked at can be an upright box (sw by sh), not only a square: drawn in the middle of the square
  // crop with black either side, so a tall person's look isn't widened to take in the people beside them
  // (0.35: answers a promise; each look has its own small canvas, as several run at once)
  async function lookClose(v, cx, cy, side, model, sh = side, lift = false, flip = false) {
    const cv = document.createElement("canvas"); cv.width = cv.height = CROP;
    const W = v.videoWidth, H = v.videoHeight, sw = side, big = Math.max(sw, sh), x0 = cx - big / 2, y0 = cy - big / 2, g = cv.getContext("2d");
    g.fillStyle = "#000"; g.fillRect(0, 0, CROP, CROP);
    const k = CROP / big, ax = cx - sw / 2, ay = cy - sh / 2;
    if (lift) g.filter = "brightness(2.2) contrast(1.3)";   // (0.52: brightened: dark clothes on a dark background show up)
    if (flip) { g.translate(CROP, 0); g.scale(-1, 1); }   // (0.58: the picture mirrored, its answer mirrored back: a second opinion on left and right)
    g.drawImage(v, ax, ay, sw, sh, (ax - x0) * k, (ay - y0) * k, sw * k, sh * k);
    g.setTransform(1, 0, 0, 1, 0, 0); g.filter = "none";
    const r = await model.detect(cv);
    const back = arr => flip ? arr.map((_, i) => arr[MIRROR_PT[i]]) : arr;
    return (r.landmarks || []).map((L, j) => r.worldLandmarks?.[j] && {w: back(r.worldLandmarks[j].map(q => [flip ? -q.x : q.x, q.y, q.z, q.visibility ?? 1])),
      img: back(L.map(q => [(x0 + (flip ? 1 - q.x : q.x) * big) / W, (y0 + q.y * big) / H]))}).filter(Boolean);
  }
  // (0.58) each of the pose model's 33 points and its other-side partner (left eye and right eye, and so on)
  const MIRROR_PT = Array.from({length: 33}, (_, i) => i);
  [[1, 4], [2, 5], [3, 6], [7, 8], [9, 10], [11, 12], [13, 14], [15, 16], [17, 18], [19, 20], [21, 22], [23, 24], [25, 26], [27, 28], [29, 30], [31, 32]].forEach(([a, b]) => { MIRROR_PT[a] = b; MIRROR_PT[b] = a; });
  const hipOf = p => [(p.img[23][0] + p.img[24][0]) / 2, (p.img[23][1] + p.img[24][1]) / 2];
  // (what they're wearing tells people apart when they're close together: the average colour of nine points on the
  // torso, between the shoulders and the hips, from a small copy of the frame)
  // (0.29) and four places, not one: the torso, the hair (above the face), the thighs and the shins, so two people in
  // the same top are still told apart by their hair, trousers or shoes. [torso, hair, thighs, shins], each an
  // [r, g, b] or null where that part is out of the picture.
  function colourOf(p, fc) {
    if (!fc || p.img.length < 29) return null;
    const g = fc.getContext("2d", {willReadFrequently: true}), d = fc._px || (fc._px = g.getImageData(0, 0, fc.width, fc.height).data);
    const avg = pts => {
      const out = [0, 0, 0]; let n = 0;
      for (const [px, py] of pts) {
        const x = Math.round(px * fc.width), y = Math.round(py * fc.height);
        if (x < 0 || y < 0 || x >= fc.width || y >= fc.height) continue;
        const o = 4 * (y * fc.width + x);
        out[0] += d[o]; out[1] += d[o + 1]; out[2] += d[o + 2]; n++;
      }
      return n >= Math.max(2, pts.length / 3) ? out.map(c => c / n) : null;
    };
    const lerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], I = p.img, torso = [];
    for (const u of [0.25, 0.5, 0.75]) for (const w of [0.25, 0.5, 0.75]) torso.push(lerp(lerp(I[11], I[12], u), lerp(I[23], I[24], u), w));
    const sh = lerp(I[11], I[12], 0.5), up = [I[0][0] - sh[0], I[0][1] - sh[1]];   // (from the shoulders' middle to the nose, and on past it: the hair)
    const hair = [0.6, 0.8].flatMap(t => [-0.15, 0, 0.15].map(o => [I[0][0] + up[0] * t + o * (I[8][0] - I[7][0]), I[0][1] + up[1] * t + o * (I[8][1] - I[7][1])]));
    const thighs = [[23, 25], [24, 26]].flatMap(([a, b]) => [0.3, 0.6].map(t => lerp(I[a], I[b], t)));
    const shins = [[25, 27], [26, 28]].flatMap(([a, b]) => [0.4, 0.7].map(t => lerp(I[a], I[b], t)));
    const handsUp = I[15][1] < I[0][1] || I[16][1] < I[0][1];   // (a hand above the face covers the hair: not sampled then)
    const out = [avg(torso), handsUp ? null : avg(hair), avg(thighs), avg(shins)];
    return out.some(Boolean) ? out : null;
  }
  // how different two people's colours are (0 the same; over 90 clearly someone else): the parts both show, mostly
  // their average, the most different part counting a quarter (it tells apart people in the same top, but one part
  // caught wrongly, as hair against the wall behind, mustn't decide). A plain [r, g, b] is a torso.
  const colourGap = (a, b) => {
    if (!a || !b) return null;   // (unknown: not the same as identical)
    const A = typeof a[0] === "number" ? [a] : a, B = typeof b[0] === "number" ? [b] : b, wt = [1, 0.6, 1, 0.7], ds = [];
    for (let k = 0; k < Math.min(A.length, B.length); k++) if (A[k] && B[k]) ds.push(wt[k] * Math.hypot(A[k][0] - B[k][0], A[k][1] - B[k][1], A[k][2] - B[k][2]));
    return ds.length ? 0.75 * ds.reduce((x, y) => x + y, 0) / ds.length + 0.25 * Math.max(...ds) : null;
  };
  // a person's colours kept up to date: each part blended in as it's seen (a part out of the picture keeps its last)
  const blendColour = (old, now, k = 0.2) => {
    if (!now) return old; if (!old) return now;
    const O = typeof old[0] === "number" ? [old] : old, N = typeof now[0] === "number" ? [now] : now;
    return Array.from({length: Math.max(N.length, O.length)}, (_, j) => N[j] && O[j] ? O[j].map((v, q) => (1 - k) * v + k * N[j][q]) : N[j] || O[j] || null);
  };
  // (0.29) a pose that can't be a body: a limb in the picture far longer than the torso (a stray line to the floor
  // when the model has half a person). asp: the picture's width over its height, so lengths across and up-down are
  // measured alike (in a tall video, 0.1 across is far shorter than 0.1 up)
  const sanePose = (p, asp, torso = 0) => {
    const I = p.img, d = (a, b) => Math.hypot((a[0] - b[0]) * asp, a[1] - b[1]);
    const t = Math.max(torso, d([(I[11][0] + I[12][0]) / 2, (I[11][1] + I[12][1]) / 2], [(I[23][0] + I[24][0]) / 2, (I[23][1] + I[24][1]) / 2]),
      1.4 * d(I[11], I[12]), d(I[23], I[25]), d(I[24], I[26]), 0.02);   // (or the shoulders, or a thigh: a bow shrinks the torso, not those)
    return [[11, 13], [13, 15], [12, 14], [14, 16], [23, 25], [25, 27], [24, 26], [26, 28]].every(([a, b]) => d(I[a], I[b]) < 1.3 * t);
  };
  // each frame's people: [{id, w: 33 points in metres [x, y, z, how sure], img: the same 33 in the picture [x, y], 0 to 1}]
  // (0.19) The model alone finds only one of several people close together, and not the same one each frame. So once
  // someone is found they get a close look of their own in every frame (a square round where they're heading, the pose
  // nearest its middle kept), which holds who is who through crowds and crossings; the whole frame, and every two
  // seconds a sweep of overlapping squares, find anyone new (up to 4 at once).
  // cuts (0.29): frame numbers where the video cuts to another shot. Where it does, no one is looked for where they
  // were (they may be anywhere now): the whole frame is searched again, and someone found is the person from before
  // the cut whose clothes they match, if anyone's do.
  const STOPPED = Symbol("stopped");
  // (0.52) pins: the player's clicks, [{who (0 to 5), k (frame), x, y (0 to 1 in the picture)}]. At a pinned frame
  // the person clicked takes that number (whoever had it gives it up), so they keep it across cuts and swaps; if no
  // one is found there, the spot is looked at close (brightened as well). A clicked person is looked at brightened
  // too whenever the ordinary look misses them. Their numbers are 0 to 5; everyone else's start at 100.
  // byLooks (29 Dec): who's who is settled by how they look, not only by their clothes and place (looks.js), once there's a cut or a second person;
  // the music video maker does its own.
  async function bodyPoints(v, from, n, step, job, cuts = [], cutsKnown = false, pins = [], byLooks = true) {
    let looking = null, tellApart = byLooks;
    cuts = await cutsToTheFrame(v, from, n, step, job, cuts);
    if (job.off) return null;
    const anyCut = cuts.some(c => c > 0 && c < n), noLooks = e => { console.warn("telling people apart:", e); looking = null; tellApart = false; };
    let full = null, near = null, fine = null;
    const cutSet = new Set(cuts), before = [];
    const W = v.videoWidth, H = v.videoHeight, people = [], keep = Math.max(2, Math.round(1.5 / step));
    const fc = document.createElement("canvas"); fc.width = 160; fc.height = Math.max(1, Math.round(160 * H / W));
    let nextId = pins.length ? 100 : 0;
    const pinsAt = new Map();
    for (const p of pins) if (p.k >= 0 && p.k < n) { if (!pinsAt.has(p.k)) pinsAt.set(p.k, []); pinsAt.get(p.k).push(p); }
    const shotOf = k => { let s = 0; for (const c of cutSet) if (c <= k && c > s) s = c; return s; };
    const shotPinned = (k, who) => pins.some(p => p.who === who && shotOf(p.k) === shotOf(k));   // (a click for them in this shot: it decides, not the clothes)
    const applyPins = async (k, list, found, out) => {
      const taken = new Set();   // (two clicks here on one person: the first has them)
      const forget = who => { for (let j = before.length - 1; j >= 0; j--) if (before[j].id === who) before.splice(j, 1); };   // (no longer waiting to come back after the cut)
      for (const pin of list) {
        let best = null, bd = 1e9;
        for (const p of found) {   // (only someone the click is on: their outline, a little wider; else the spot is looked at)
          if (taken.has(p)) continue;
          const b = boxOf(p.img), mx = 0.1 * (b[2] - b[0]), my = 0.05 * (b[3] - b[1]);
          if (pin.x < b[0] - mx || pin.x > b[2] + mx || pin.y < b[1] - my || pin.y > b[3] + my) continue;
          const h = hipOf(p), d = Math.abs(h[0] - pin.x) / Math.max(0.02, torsoOf(p));
          if (d > 0.9) continue;   // (beside them, not on them: someone their box overlaps)
          if (d < bd) { bd = d; best = p; }
        }
        if (!best) {   // (no one there: a close look at the spot, the ordinary one and a brightened one)
          const tall = people.length ? Math.max(...people.map(P => (P.box[3] - P.box[1]) * H)) : 0.7 * H, side = Math.max(96, Math.min(H, 1.3 * tall));
          for (const lift of [false, true]) {
            const got = await lookClose(v, pin.x * W, pin.y * H, Math.max(64, 0.3 * side), fine, side, lift);   // (narrow: the one clicked, not the clearer one beside them)
            if (job.off) return STOPPED;
            const ok = got.filter(p => p.img.length === 33 && sanePose(p, W / H));
            let bd2 = 1.2;
            for (const p of ok) { const h = hipOf(p), d = Math.abs(h[0] - pin.x) / Math.max(0.02, torsoOf(p)); if (d < bd2 && !found.some(f => Math.abs(hipOf(f)[0] - h[0]) < 0.5 * torsoOf(p))) { bd2 = d; best = p; } }
            if (best) break;
          }
          if (!best) { (out.missed ||= []).push({k, who: pin.who}); forget(pin.who); continue; }   // (no one found there: offered to check again)
          best.col = colourOf(best, fc);
          const P = {id: nextId++, hip: hipOf(best), vel: [0, 0], box: boxOf(best.img), torso: torsoOf(best), lastK: k, col: best.col};
          people.push(P); best = {...best, id: P.id}; found.push(best);
        }
        const was = best.id, P = people.find(Q => Q.id === was), other = people.find(Q => Q.id === pin.who && Q !== P);
        taken.add(best); forget(pin.who);
        if (was === pin.who) { best.pinned = true; continue; }
        if (other) { other.id = was; for (const f of found) if (f.id === pin.who) f.id = was; }   // (whoever had the number gives it up)
        if (P) P.id = pin.who;
        for (const f of found) if (f === best || (f.id === was && f.img === best.img)) f.id = pin.who;
        best.id = pin.who; best.pinned = true;
        sameBefore(out, shotOf(k), k, was, pin.who);
      }
      out.pinned.set(k, list.map(p => p.who));
    };
    try {
      // (0.35: in workers, the close looks three at a time on a PC with 12 or more threads, else two or one)
      const many = Math.max(1, Math.min(3, Math.floor((navigator.hardwareConcurrency || 4) / 4)));
      const pools = await Promise.allSettled([poseWorkers("VIDEO", 4), poseWorkers("IMAGE", 3, false, Math.min(2, many))]);
      [full, near] = pools.map(p => p.value || null);   // (each that started, so the end closes it even if the other didn't)
      const failed = pools.find(p => p.status === "rejected");
      if (failed) throw failed.reason;
      fine = CAPTURE.heavy ? await poseWorkers("IMAGE", 2, true, many).catch(() => near) : near;   // (the heavy model not starting: the full one does it)
      const out = [];
      out.grey = []; out.gw = fc.width; out.gh = fc.height; out.vw = W; out.vh = H;   // (0.20: for the background's moves)
      out.cuts = cutSet; out.cutsKnown = cutsKnown;   // (0.51: the cut search's, which tells a flash from a cut, where it ran)
      out.picked = new Set(pins.map(p => p.who)); out.pinned = new Map();   // (0.52: who was picked, and the frames where (frame -> [who]))
      for (let k = 0; k < n; k++) {
        while (document.hidden && !job.off) await new Promise(r => setTimeout(r, 400));   // (0.25: resting while the page is hidden)
        if (job.off) return null;
        const t = from + k * step;
        await seekTo(v, t);
        // (0.35) the whole frame, the sweep and everyone's close look asked for at once (each from where people were
        // last frame), then sorted out in order as before
        const whole = full.detectForVideo(v, Math.round(t * 1000) + 1);
        const cut = cutSet.has(k), sweeping = k % Math.max(1, Math.round(3 / step)) === 0 || (!people.length && k % 8 === 0) || cut;
        const sweepLooks = [];
        if (sweeping) {   // (the sweep: squares of 75% of the short side, a quarter overlapping)
          const side = 0.75 * Math.min(W, H), sx = Math.max(1, Math.ceil((W - side) / (side * 0.75)) + 1), sy = Math.max(1, Math.ceil((H - side) / (side * 0.75)) + 1);
          for (let i = 0; i < sx; i++) for (let j = 0; j < sy; j++)
            sweepLooks.push(lookClose(v, side / 2 + (sx > 1 ? i * (W - side) / (sx - 1) : (W - side) / 2), side / 2 + (sy > 1 ? j * (H - side) / (sy - 1) : (H - side) / 2), side, near));
          // (0.35) and the two edges on their own: someone half out of the picture at the side is missed in a square
          // that also holds a whole person (the model takes the whole one); a strip of the edge, the full height,
          // finds them (on the three-dancer clip, the one at the left edge went from rarely to about half the time)
          if (W < 1.2 * H) for (const ex of [0.225, 0.775]) sweepLooks.push(lookClose(v, ex * W, H / 2, 0.45 * W, near, H));
          else for (const ex of [0.15, 0.85]) sweepLooks.push(lookClose(v, ex * W, H / 2, 0.3 * W, near, H));
        }
        const goodPose = p => p.img.length === 33 && sanePose(p, W / H);
        const lookAt = cut ? [] : people.map(P => {   // (each one known: looked at close where they're heading)
          const gap = k - P.lastK, h = [P.hip[0] + P.vel[0] * gap, P.hip[1] + P.vel[1] * gap];
          // (0.29: missed for a frame or two, the box is a little bigger, as they may have moved further)
          // (0.35: an upright box round them, not a square as wide as they're tall: in a tall video a square round a
          // standing person took in their neighbours, and the model, picking the clearest, lost the one at the edge)
          const grow = 1 + 0.12 * Math.min(gap - 1, 5), bw = (P.box[2] - P.box[0]) * W, bh = Math.max((P.box[3] - P.box[1]) * H, out.picked.has(P.id) ? (P.tall || 0) * H : 0);   // (0.52: someone clicked: looked at their usual size)
          const lh = Math.max(48, 1.5 * bh * grow), lw = out.picked.has(P.id)
            ? Math.max(48, Math.min(0.6 * bh, Math.max(1.4 * bw, 0.3 * bh)) * grow)   // (0.52: someone clicked: just their own width, so a clearer neighbour isn't taken instead)
            : Math.max(48, Math.min(lh, Math.max(1.8 * bw, 0.6 * bh) * grow));
          return {P, gap, h, lw, lh};
        });
        const closeLooks = lookAt.map(L => lookClose(v, L.h[0] * W, L.h[1] * H, L.lw, fine, L.lh).then(got => got.filter(goodPose)));
        // (stopped while the looks are out: answered at once, without waiting for them)
        const orStop = p => new Promise((ok, no) => { const tm = setInterval(() => { if (job.off) { clearInterval(tm); ok(STOPPED); } }, 250); p.then(v => { clearInterval(tm); ok(v); }, e => { clearInterval(tm); no(e); }); });
        const all3 = await orStop(Promise.all([whole, Promise.all(sweepLooks), Promise.all(closeLooks)]));
        if (all3 === STOPPED) return null;
        const [r, swept, close1] = all3;
        // (0.27: the heavy model missed them in a blur: the full one has a look too)
        let close2 = fine === near ? close1 : await orStop(Promise.all(close1.map((got, q) => got.length ? got : lookClose(v, lookAt[q].h[0] * W, lookAt[q].h[1] * H, lookAt[q].lw, near, lookAt[q].lh).then(g => g.filter(goodPose)))));
        if (close2 === STOPPED) return null;
        if (out.picked.size && close2.some((got, q) => !got.length && out.picked.has(lookAt[q].P.id))) {   // (0.52: someone picked, missed: brightened)
          close2 = await orStop(Promise.all(close2.map((got, q) => got.length || !out.picked.has(lookAt[q].P.id) ? got : lookClose(v, lookAt[q].h[0] * W, lookAt[q].h[1] * H, lookAt[q].lw, fine, lookAt[q].lh, true).then(g => g.filter(goodPose)))));
          if (close2 === STOPPED) return null;
        }
        fc.getContext("2d", {willReadFrequently: true}).drawImage(v, 0, 0, fc.width, fc.height); fc._px = null;
        {
          const d = fc.getContext("2d", {willReadFrequently: true}).getImageData(0, 0, fc.width, fc.height).data, gr = new Uint8Array(fc.width * fc.height);
          for (let q = 0; q < gr.length; q++) gr[q] = (d[4 * q] * 77 + d[4 * q + 1] * 150 + d[4 * q + 2] * 29) >> 8;
          out.grey.push(gr); fc._px = d;
        }
        let dets = (r.worldLandmarks || []).map((w, p) => ({w: w.map(q => [q.x, q.y, q.z, q.visibility ?? 1]), img: (r.landmarks?.[p] || []).map(q => [q.x, q.y])}))
          .filter(p => p.img.length === 33);
        if (cut) { before.push(...people.filter(P => P.col)); people.length = 0; }   // (a cut: start looking afresh, remembering their clothes)
        for (const s of swept) dets.push(...s);
        const found = [];
        for (const [q, {P, gap, h}] of lookAt.entries()) {
          const got = close2[q];
          let best = null, bd = out.picked.has(P.id) ? 1.6 : 0.9;   // (0.52: someone clicked, looked at only their own width: a little further from where they were guessed to be)
          for (const p of got) {
            if (found.some(f => Math.hypot(hipOf(f)[0] - hipOf(p)[0], hipOf(f)[1] - hipOf(p)[1]) < 0.5 * Math.max(torsoOf(f), torsoOf(p)))) continue;   // (already someone's)
            if (out.picked.has(P.id) && P.tall && (boxOf(p.img)[3] - boxOf(p.img)[1]) < 0.5 * P.tall) continue;   // (0.52: a squashed half of them, the whole body crammed into the top: not taken)
            p.col = colourOf(p, fc);
            const cg = colourGap(p.col, P.col), mine = out.picked.has(P.id);
            if (cg > 90 && !mine) continue;   // (clearly someone else's clothes; 0.52: not for someone clicked, whose close look is only their own width, and whose colours a change of background shifts)
            const d = Math.hypot(hipOf(p)[0] - h[0], hipOf(p)[1] - h[1]) / Math.max(0.02, P.torso) + (mine ? Math.min(cg, 90) / 240 : cg / 120);
            if (d < bd) { bd = d; best = p; }
          }
          // (0.29) missed: their guessed place slows down rather than running on at their last speed, which carried the
          // next look further away each frame until they were lost for good
          if (!best) { P.vel = [P.vel[0] * 0.4, P.vel[1] * 0.4]; continue; }
          P.col = blendColour(P.col, best.col);
          const hp = hipOf(best);
          P.vel = [0.5 * P.vel[0] + 0.5 * (hp[0] - P.hip[0]) / gap, 0.5 * P.vel[1] + 0.5 * (hp[1] - P.hip[1]) / gap];
          Object.assign(P, {hip: hp, box: boxOf(best.img), torso: torsoOf(best), lastK: k});
          const bh2 = P.box[3] - P.box[1]; P.tall = Math.max(bh2, 0.97 * (P.tall || 0));   // (0.52: their usual height, slowly let go)
          found.push({...best, id: P.id});
        }
        for (const p of dets) {   // (anyone not already one of them: one of those missed a moment ago, else someone new)
          if (!sanePose(p, W / H)) continue;
          if (found.some(f => Math.hypot(hipOf(f)[0] - hipOf(p)[0], hipOf(f)[1] - hipOf(p)[1]) < 0.7 * Math.max(torsoOf(f), torsoOf(p)))) continue;
          const hp = hipOf(p);
          p.col ||= colourOf(p, fc);
          let back = null, bd = 1.5;
          for (const P of people) {
            if (P.lastK === k || (colourGap(p.col, P.col) > 90 && !out.picked.has(P.id))) continue;
            const gap = k - P.lastK, d = Math.hypot(hp[0] - (P.hip[0] + P.vel[0] * gap), hp[1] - (P.hip[1] + P.vel[1] * gap)) / Math.max(P.torso, torsoOf(p)) + colourGap(p.col, P.col) / 120;
            if (d < bd) { bd = d; back = P; }
          }
          if (back) {
            Object.assign(back, {hip: hp, box: boxOf(p.img), torso: torsoOf(p), lastK: k, col: blendColour(back.col, p.col)});
            found.push({...p, id: back.id});
            continue;
          }
          if (people.filter(P => k - P.lastK <= keep).length >= MAX_PEOPLE) continue;
          // (someone new: after a cut, the person from before it whose clothes they match, if anyone's do)
          let was = -1, wd = 55;
          before.forEach((B, j) => { if (people.some(Q => Q.id === B.id) || shotPinned(k, B.id)) return; const d = colourGap(p.col, B.col); if (d !== null && d < wd) { wd = d; was = j; } });
          const P = {id: was >= 0 ? before[was].id : nextId++, hip: hipOf(p), vel: [0, 0], box: boxOf(p.img), torso: torsoOf(p), lastK: k, col: was >= 0 ? blendColour(before[was].col, p.col) : p.col};
          if (was >= 0) before.splice(was, 1);
          people.push(P); found.push({...p, id: P.id});
        }
        if (pinsAt.has(k)) {   // (0.52: the player's clicks here)
          const pinned = await applyPins(k, pinsAt.get(k), found, out);
          if (pinned === STOPPED) return null;
        }
        if (tellApart && (anyCut || looking || found.length > 1) && (k - shotOf(k)) % WHO.every === 1 && !cutSet.has(k + 1) && found.length) {   // (from a shot's second frame, and not its last: those may be half the other shot's)
          try { if (await orStop((looking ||= reidModels()).then(() => lookAtPeople(v, found))) === STOPPED) return null; } catch (e) { noLooks(e); }
        }
        for (let q = people.length - 1; q >= 0; q--) if (k - people[q].lastK > keep && !(out.picked.has(people[q].id) && k - people[q].lastK <= 3 * keep)) people.splice(q, 1);   // (0.52: someone picked is waited for longer)
        (out.light ||= []).push(lightOf(fc, found));   // (0.32: the frame's light, for Copy the lighting too)
        out.push(found);
        job.tick?.(k + 1, n);
      }
      return looking ? whoIsWho(out) : out;
    } finally { full?.close(); near?.close(); if (fine && fine !== near) fine.close(); }
  }
  // (0.32) a frame's light, from its small copy (fc) and the biggest person in it: where the main light comes from
  // (the torso's halves: brighter on the right means lit from the right), its
  // colour (the brighter side's), and the light all round (the whole picture's colour). [key x (screen right),
  // key y (towards the viewer), key z (up), key r, g, b, all-round r, g, b], colours 0 to 2 as Scene's lights are; or
  // null when no one's there.
  function lightOf(fc, ppl) {
    const d = fc?._px, w = fc?.width, h = fc?.height;
    if (!d || !ppl.length) return null;
    const p = ppl.reduce((a, b) => (boxOf(b.img)[3] - boxOf(b.img)[1] > boxOf(a.img)[3] - boxOf(a.img)[1] ? b : a));
    const I = p.img, xs = [11, 12, 23, 24].map(i => I[i][0]), ys = [11, 12, 23, 24].map(i => I[i][1]);
    const x0 = Math.max(0, Math.floor(Math.min(...xs) * w)), x1 = Math.min(w - 1, Math.ceil(Math.max(...xs) * w)), y0 = Math.max(0, Math.floor(Math.min(...ys) * h)), y1 = Math.min(h - 1, Math.ceil(Math.max(...ys) * h));
    if (x1 - x0 < 4 || y1 - y0 < 4) return null;
    const side = (ax, bx, ay, by) => { let s = [0, 0, 0], n = 0; for (let y = ay; y <= by; y++) for (let x = ax; x <= bx; x++) { const o = 4 * (y * w + x); s[0] += d[o]; s[1] += d[o + 1]; s[2] += d[o + 2]; n++; } return n ? s.map(c => c / n) : [0, 0, 0]; };
    const lum = c => 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2], mx = (x0 + x1) >> 1;
    const L = side(x0, mx, y0, y1), Rr = side(mx + 1, x1, y0, y1), all = side(0, w - 1, 0, h - 1);
    const lx = (lum(Rr) - lum(L)) / Math.max(1, lum(Rr) + lum(L));
    // (only across: top against bottom is fooled by clothes, a dark top over bare legs reading as light from below, so
    // the light's height is a ceiling's)
    const dir = M.unit([Math.max(-0.9, Math.min(0.9, 3 * lx)), 0.6, 0.55]);
    const bright = lum(Rr) > lum(L) ? Rr : L, scale = c => { const m = Math.max(1, ...c); return c.map(v => v / m); };
    const level = Math.min(1.2, lum(all) / 128);   // (a dark picture: dimmer all round)
    return [...dir, ...scale(bright).map(v => +(v * (0.9 + 0.8 * level)).toFixed(3)), ...scale(all).map(v => +(v * (0.25 + 0.45 * level)).toFixed(3))].map(v => +(+v).toFixed(3));
  }
  // the light over a stretch of frames, steadied: each number smoothed over about a second, gaps filled
  function lightTrack(list, n, cuts = null) {
    const has = list.map((v, f) => v ? f : -1).filter(f => f >= 0);
    if (!has.length) return null;
    const shot = list.map(() => 0);
    for (let f = 1; f < list.length; f++) shot[f] = shot[f - 1] + (cuts?.has(f) ? 1 : 0);   // (each shot's light on its own: a cut changes it at once)
    const near = f => { const same = has.filter(h => shot[h] === shot[f]), from = same.length ? same : has; return from.reduce((b, h) => Math.abs(h - f) < Math.abs(b - f) ? h : b, from[0]); };
    const filled = list.map((v, f) => v || list[near(f)]);
    return filled.slice(0, n).map((_, f) => Array.from({length: 9}, (__, c) => { let s = 0, sw = 0; for (let k = -7; k <= 7; k++) { const g = filled[f + k]; if (!g || shot[f + k] !== shot[f]) continue; const wt = 8 - Math.abs(k); s += wt * g[c]; sw += wt; } return Math.round(s / sw * 1000) / 1000; }));
  }
  const torsoOf = p => Math.max(0.02, Math.hypot((p.img[11][0] + p.img[12][0]) / 2 - hipOf(p)[0], (p.img[11][1] + p.img[12][1]) / 2 - hipOf(p)[1]));
  // the same people from frame to frame: each track's next place guessed from how it was moving, matched to the
  // nearest person by hip distance (in torso lengths) plus how little their boxes overlap, the best pairs first; a
  // track kept for 0.75 s without a match (someone hidden or crossing), then pieces of the same person joined up
  function follow(frames, fps = MOTION_FPS) {
    const keep = Math.max(2, Math.round(0.75 * fps)), N = frames.length;
    const told = frames.some(ppl => ppl.some(p => p.id !== undefined));   // (bodyPoints already told them apart: grouped as they are)
    const hip = p => [(p.img[23][0] + p.img[24][0]) / 2, (p.img[23][1] + p.img[24][1]) / 2];
    const torso = p => Math.max(0.02, Math.hypot((p.img[11][0] + p.img[12][0]) / 2 - hip(p)[0], (p.img[11][1] + p.img[12][1]) / 2 - hip(p)[1]));
    const iou = (a, b) => {
      const w = Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])), h = Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
      const u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - w * h;
      return u > 0 ? w * h / u : 0;
    };
    const tracks = [];
    if (told) {
      const by = new Map();
      frames.forEach((ppl, f) => ppl.forEach(p => {
        let t = by.get(p.id);
        if (!t) by.set(p.id, t = {f: new Array(N).fill(null), vel: [0, 0], firstF: f, lastF: f});
        const h = hip(p);
        if (t.hip && f > t.lastF) t.vel = [0.5 * t.vel[0] + 0.5 * (h[0] - t.hip[0]) / (f - t.lastF), 0.5 * t.vel[1] + 0.5 * (h[1] - t.hip[1]) / (f - t.lastF)];
        Object.assign(t, {hip: h, box: boxOf(p.img), torso: torso(p), lastF: f}); t.f[f] = p;
      }));
      // (0.29) one track that changes clothes is two people the close look swapped (side by side, in the same top):
      // cut where its colours jump from what they've been for the last second and stay changed, and the pieces are
      // joined up again below by whose colours they carry on
      const picked = frames.picked || new Set();
      for (const [id, t] of by) if (picked.has(id)) t.pick = id;   // (0.52: someone the player clicked)
      for (const t of [...by.values()]) {
        const fs = t.f.map((p, f) => p ? f : -1).filter(f => f >= 0), cuts = [];
        let ref = null, since = 0, odd = 0;
        // (0.31) and where it jumps further in a frame than a person moves (more than a torso and a half from where it
        // was a frame before, beyond any cut in the video): the close look took someone else there
        for (let q = 1; q < fs.length; q++) {
          const a = t.f[fs[q - 1]], b = t.f[fs[q]], gap = fs[q] - fs[q - 1];
          if (gap <= 2 && !frames.cuts?.has?.(fs[q]) && Math.hypot(hip(b)[0] - hip(a)[0], hip(b)[1] - hip(a)[1]) > 1.5 * Math.max(torso(a), torso(b))) cuts.push(fs[q]);
        }
        if (t.pick === undefined) for (const f of fs) {   // (0.52: not for someone clicked: their light may change, their clothes not)
          const c = t.f[f].col;
          if (frames.byLooks && frames.cuts?.has(f)) { ref = null; odd = 0; since = 0; }   // (a new shot's light: their look has said who they are)
          if (ref && c && colourGap(c, ref) > 85) { if (++odd >= 6) { cuts.push(fs[fs.indexOf(f) - 5]); ref = c; odd = 0; since = 0; } continue; }
          odd = 0; ref = blendColour(ref, c, since < 5 ? 0.5 : 0.15); since++;
        }
        cuts.sort((x, y) => x - y);
        if (!cuts.length) { tracks.push(t); continue; }
        let start = fs[0];
        for (const cut of [...cuts, N]) {
          const piece = {f: new Array(N).fill(null), vel: [0, 0], firstF: N, lastF: -1, from: t, pick: t.pick};
          for (let f = start; f < cut; f++) if (t.f[f]) { piece.f[f] = t.f[f]; piece.firstF = Math.min(piece.firstF, f); piece.lastF = f; }
          if (piece.lastF >= 0) { const p = piece.f[piece.lastF]; Object.assign(piece, {hip: hip(p), box: boxOf(p.img), torso: torso(p)}); tracks.push(piece); }
          start = cut;
        }
      }
    } else frames.forEach((ppl, f) => {
      const live = tracks.filter(t => f - t.lastF <= keep), dets = ppl.filter(p => p.img.length >= 33 && p.w.length >= 33);
      const pairs = [];
      for (const t of live) {
        const gap = f - t.lastF, guess = [t.hip[0] + t.vel[0] * gap, t.hip[1] + t.vel[1] * gap];
        for (const p of dets) {
          const h = hip(p), cost = Math.hypot(h[0] - guess[0], h[1] - guess[1]) / Math.max(t.torso, torso(p)) + (1 - iou(t.box, boxOf(p.img)));
          if (cost < 2.0) pairs.push([cost, t, p]);
        }
      }
      pairs.sort((x, y) => x[0] - y[0]);
      const usedT = new Set(), usedP = new Set();
      for (const [, t, p] of pairs) {
        if (usedT.has(t) || usedP.has(p)) continue;
        usedT.add(t); usedP.add(p);
        const h = hip(p), gap = f - t.lastF;
        t.vel = [0.5 * t.vel[0] + 0.5 * (h[0] - t.hip[0]) / gap, 0.5 * t.vel[1] + 0.5 * (h[1] - t.hip[1]) / gap];
        Object.assign(t, {hip: h, box: boxOf(p.img), torso: torso(p), lastF: f}); t.f[f] = p;
      }
      for (const p of dets) {
        if (usedP.has(p) || tracks.length >= 12) continue;
        const t = {f: new Array(N).fill(null), hip: hip(p), vel: [0, 0], box: boxOf(p.img), torso: torso(p), firstF: f, lastF: f};
        t.f[f] = p; tracks.push(t);
      }
    });
    // a piece's colours at one end, over its eight frames nearest that end (dir -1: going back from its last frame)
    const endColour = (t, from, dir) => { let c = null, n = 0; for (let f = from; f >= 0 && f < N && n < 8; f += dir) if (t.f[f]?.col) { c = blendColour(c, t.f[f].col, 1 / ++n); } return c; };
    // pieces of one person joined: a track that ends, and one that starts soon after near where it was heading
    for (let again = true; again;) {
      again = false;
      for (const a of tracks) {
        if (a.gone) continue;
        let best = null, bc = 1.5;
        for (const b of tracks) {
          if (a === b || b.gone || b.firstF <= a.lastF || b.firstF - a.lastF > 2 * fps || a.pick !== b.pick) continue;   // (0.52: never a clicked person's piece into someone else's)
          if (frames.byLooks && [...frames.cuts].some(c => c > a.lastF && c <= b.firstF)) continue;   // (across a cut their look has decided)
          const p = b.f[b.firstF], gap = b.firstF - a.lastF, guess = [a.hip[0] + a.vel[0] * gap, a.hip[1] + a.vel[1] * gap];
          const cg = colourGap(endColour(a, a.lastF, -1), endColour(b, b.firstF, 1));   // (0.29: over each piece's nearest eight frames, not one)
          if (cg > 90) continue;   // (someone else's clothes)
          const cost = Math.hypot(hip(p)[0] - guess[0], hip(p)[1] - guess[1]) / Math.max(a.torso, torso(p)) + cg / 120;
          if (cost >= bc) continue;
          if (tracks.some(c => c !== a && c !== b && !c.gone && !(c.from && c.from === a.from) && c.f.slice(a.lastF + 1, b.firstF).some(Boolean) && c.firstF > a.lastF)) continue;   // (not if someone else took over there; 0.31: a piece of the same track, cut at a jump, doesn't count)
          bc = cost; best = b;
        }
        if (!best) continue;
        for (let f = best.firstF; f < N; f++) if (best.f[f]) a.f[f] = best.f[f];
        Object.assign(a, {hip: best.hip, vel: best.vel, box: best.box, torso: best.torso, lastF: best.lastF});
        best.gone = true; again = true;
      }
    }
    // (0.52) someone clicked: their pieces made one again, keeping in each shot the piece the click was on (or, in a
    // shot not clicked, every piece of theirs); a piece of theirs in a clicked shot without the click is someone else
    const out = [];
    if (told && frames.picked?.size) {
      const cutList = [...(frames.cuts || [])].sort((a, b) => a - b), shotOf = f => cutList.filter(c => c <= f).length;
      for (const who of [...frames.picked].sort((a, b) => a - b)) {
        const mine = tracks.filter(t => !t.gone && t.pick === who);
        if (!mine.length) continue;
        const all = new Array(N).fill(null);
        for (const t of mine) for (let f = 0; f < N; f++) if (t.f[f] && !all[f]) all[f] = t.f[f];
        // (in a shot with a click: only what runs on smoothly from each click, both ways; a jump of more than most of a
        // torso (more over a gap of a few frames), or a gap of more than half a second, ends it)
        const keepF = new Array(N).fill(false), clickedShots = new Set();
        const smooth = (a, b, gap) => Math.hypot(hip(b)[0] - hip(a)[0], hip(b)[1] - hip(a)[1]) <= 0.8 * Math.max(torso(a), torso(b)) * (1 + 0.25 * (gap - 1));
        for (const [f0, ws] of frames.pinned || []) {
          if (!ws.includes(who) || !all[f0]?.pinned) continue;
          const s = shotOf(f0); clickedShots.add(s); keepF[f0] = true;
          for (const dir of [-1, 1]) {
            let last = f0;
            for (let f = f0 + dir; f >= 0 && f < N && shotOf(f) === s && Math.abs(f - last) <= Math.max(3, Math.round(0.5 * fps)); f += dir) {
              if (!all[f]) continue;
              if (!smooth(all[last], all[f], Math.abs(f - last))) break;
              keepF[f] = true; last = f;
            }
          }
        }
        const one = {f: new Array(N).fill(null), pick: who}, rest = new Array(N).fill(null);
        let left = 0;
        for (let f = 0; f < N; f++) if (all[f]) { if (!clickedShots.has(shotOf(f)) || keepF[f]) one.f[f] = all[f]; else { rest[f] = all[f]; left++; } }
        for (const t of mine) t.gone = true;
        if (left) tracks.push({f: rest});   // (in a clicked shot, not running on from the click: someone else)
        out.push({f: one.f, seen: one.f.filter(Boolean).length / Math.max(1, N), pick: who});
      }
    }
    const others = tracks.filter(t => !t.gone && t.pick === undefined).map(t => ({f: t.f, seen: t.f.filter(Boolean).length / Math.max(1, N)})).filter(t => t.seen >= 0.15)
      .sort((x, y) => y.seen - x.seen);
    if (!out.length) return others.slice(0, MAX_PEOPLE);
    const list = new Array(MAX_PEOPLE).fill(null);   // (0.52: Person 2 picked is Person 2 here too, in their colour; the others fill the gaps)
    for (const t of out) if (t.pick < MAX_PEOPLE) list[t.pick] = t;
    for (let k = 0; k < MAX_PEOPLE && others.length; k++) if (!list[k]) list[k] = others.shift();
    return list.filter(Boolean);
  }
  // (1072) the people in a crowd kept in the order they had last time: the search isn't quite the same twice, and a little more or less of someone
  // moved everyone's number, so the Sims landed on other dancers. was: whereabouts() of the last ones; timeOf: a frame's time in the video, in seconds
  const whereabouts = (tracks, timeOf) => tracks.map(tr => new Map(tr.f.flatMap((p, f) => p ? [[Math.round(5 * timeOf(f)), [...hipOf(p), torsoOf(p)]]] : [])));
  function sameOnes(now, was) {   // (which of the last ones each is: {theirs now: theirs then})
    const pairs = [], slot = new Map();
    was.forEach((A, a) => now.forEach((Z, z) => {
      const both = [...Z.keys()].filter(t => A.has(t)); if (both.length < Math.max(2, 0.25 * Math.min(A.size, Z.size))) return;
      const d = both.reduce((s, t) => { const [x, y, r] = A.get(t), [x2, y2, r2] = Z.get(t); return s + Math.hypot(x - x2, y - y2) / Math.max(r, r2); }, 0) / both.length;
      if (d < 0.6) pairs.push([d, a, z]);
    }));
    for (const [, a, z] of pairs.sort((x, y) => x[0] - y[0])) if (!slot.has(z) && ![...slot.values()].includes(a)) slot.set(z, a);
    return slot;
  }
  function asNumbered(tracks, was, timeOf) {
    const slot = sameOnes(whereabouts(tracks, timeOf), was);
    return tracks.map((t, z) => [slot.get(z) ?? 1000 + z, t]).sort((x, y) => x[0] - y[0]).map(([, t]) => t);
  }
  // (902) how sure the pose model is of someone in a frame: the average of its scores for the shoulders, hips, arms and
  // legs that are inside the picture (one outside it is only a guess, however plain the person). And how much of the
  // part they're clearly there for, 0 to 1: frames it's sure of, in runs of four or more (about a quarter of a second).
  // Measured on 16 stretches of ten clips: two out-of-focus stage lights taken for a body on its side scored 0.2 to
  // 0.35, real dancers mostly 0.45 and up, dark clubs included; a man's head taken for a body never lasted over three frames.
  const SURE = 0.4, SURE_RUN = 4;
  const sureOf = p => {
    let t = 0, n = 0;
    for (const i of [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]) { const q = p.img?.[i]; if (q && q[0] >= 0 && q[0] <= 1 && q[1] >= 0 && q[1] <= 1) { t += p.w?.[i]?.[3] ?? 1; n++; } }
    return n ? t / n : 0;
  };
  function clearly(tr) {
    const n = tr.f.length;
    let run = 0, all = 0;
    for (let f = 0; f <= n; f++) {
      if (f < n && tr.f[f] && sureOf(tr.f[f]) >= SURE) { run++; continue; }
      if (run >= Math.min(SURE_RUN, n)) all += run;
      run = 0;
    }
    return all / Math.max(1, n);
  }
  // (the people worth showing: not one the model was sure of in under a fifth of the frames it found them in (the stage
  // lights: 13%; the least sure real dancer: 70%), unless the player clicked them. Someone it's sure of but finds only
  // now and then stays, and is said to be hard to make out)
  const clearOnes = tracks => tracks.filter(t => { const had = t.f.filter(Boolean); t.clear = clearly(t); return t.pick !== undefined || had.filter(p => sureOf(p) >= SURE).length >= 0.2 * had.length; });
  // one person's points, frame by frame: gaps filled from the frame before (or the first seen), points the model
  // wasn't sure of kept from the frame before, then smoothed over three frames
  // one person's points for every frame. (0.27) Smoothed over the whole clip both ways at once (so nothing lags), each
  // point weighted by how sure the model was of it: a point it barely saw is taken mostly from the frames round it,
  // and frames where the person wasn't found are filled between the frames where they were.
  // (0.29) the points anchored to the picture. MediaPipe's 3D points are its own guess at the whole body, and they
  // shrink limbs across the picture as well as in depth (an elbow 10 cm below the shoulder in the video came back 5 cm
  // below), which the depth correction then had to make up in depth: elbows thrown forward, legs crouched. Across and
  // up-down are far truer in the picture itself, so they're taken from there, in metres by the person's torso (its 3D
  // length over the clip against its length in the picture, steadied over a second), and only the depth is the
  // model's. aspect: the video's width over its height.
  const OUT_OF_VIEW = -1;   // (a point's "seen" score when it's outside the picture: below any the model gives)
  // (1051) Someone cut off at the thighs, whose guessed feet land inside the picture: the model lays a small whole body over the top half it sees,
  // and its legs jump about from frame to frame, by 0.24 to 0.55 of the torso's length (the Lindy hop clip). Legs that are there but covered or
  // crossed score as low and move 0.15 or less (a sari, a long skirt, someone behind a chair). [left, right], true for each frame they're guessed
  function guessedLegs(f, aspect) {
    const middle = xs => xs.length ? xs.sort((a, b) => a - b)[xs.length >> 1] : 0, ok = p => p?.img?.length >= 29, W = 11;
    const torso = middle(f.filter(ok).map(p => Math.hypot((p.img[11][0] + p.img[12][0] - p.img[23][0] - p.img[24][0]) * aspect, p.img[11][1] + p.img[12][1] - p.img[23][1] - p.img[24][1]) / 2)) || 1;
    const legs = [[23, 25, 27], [24, 26, 28]], got = legs.map(([h, k, a]) => {
      const low = f.map(p => ok(p) ? Math.max(p.w[k][3], p.w[a][3]) < 0.5 : null);
      const jump = f.map((p, i) => { const b = f[i - 1]; if (!ok(p) || !ok(b)) return null; const far = j => Math.hypot((p.img[j][0] - p.img[h][0] - b.img[j][0] + b.img[h][0]) * aspect, p.img[j][1] - p.img[h][1] - b.img[j][1] + b.img[h][1]); return (far(k) + far(a)) / 2 / torso; });
      return f.map((_, i) => { const near = xs => xs.slice(Math.max(0, i - W), i + W + 1).filter(v => v !== null), L = near(low), J = near(jump); return L.length > 2 && L.filter(Boolean).length * 2 >= L.length && J.length > 2 && middle(J) > 0.18; });
    });
    // (guessed for most of the clip: the odd frame between, with too few round it to tell, counts as seen only when the model is as sure as it is of
    // legs in view)
    const there = f.map((p, i) => ok(p) ? i : -1).filter(i => i >= 0);
    // (1079: one leg hidden all through, as someone's far leg is side on, says nothing about the other: each needs a quarter of its own)
    const [L, R] = got.map(g => there.filter(i => g[i]).length / Math.max(1, there.length)), both = Math.min(L, R) >= 0.25;
    if (there.length && L + R >= 1) {
      got.most = both;
      legs.forEach(([, k, a], s) => (both || [L, R][s] >= 0.5) && there.forEach(i => { if (Math.min(f[i].w[k][3], f[i].w[a][3]) < 0.9) got[s][i] = true; }));
    }
    return got;
  }
  function anchored(tr, aspect) {
    const n = tr.f.length, mid = (p, a, b, k) => (p[a][k] + p[b][k]) / 2;
    const torsoW = tr.f.filter(Boolean).map(p => Math.hypot(...[0, 1, 2].map(k => mid(p.w, 11, 12, k) - mid(p.w, 23, 24, k)))).sort((x, y) => x - y);
    if (!torsoW.length) return tr;
    const Lw = torsoW[torsoW.length >> 1];
    // (the ruler: the torso in the picture, or the shoulders' width in the torso's usual proportion to it if that's
    // longer, so someone bowing or lying, whose torso shrinks in the picture, isn't blown up to a giant)
    const shW = tr.f.filter(Boolean).map(p => Math.hypot(...[0, 1, 2].map(k => p.w[11][k] - p.w[12][k]))).sort((x, y) => x - y), ratio = Lw / Math.max(1e-4, shW[shW.length >> 1]);
    const torsoI = tr.f.map(p => p && p.img?.length >= 25 ? Math.max(Math.hypot((mid(p.img, 11, 12, 0) - mid(p.img, 23, 24, 0)) * aspect, mid(p.img, 11, 12, 1) - mid(p.img, 23, 24, 1)),
      ratio * Math.hypot((p.img[11][0] - p.img[12][0]) * aspect, p.img[11][1] - p.img[12][1])) : null);
    const R = 7, lost = guessedLegs(tr.f, aspect), root = new Array(n).fill(null), medI = torsoI.filter(Boolean).sort((x, y) => x - y)[torsoI.filter(Boolean).length >> 1] || 0;
    const res = {...tr, root, guessed: !!lost.most, f: tr.f.map((p, f) => {
      if (!p || !torsoI[f] || p.img.length < 33) return p;
      // (0.31) a body collapsed in the picture (less than half its usual size from one frame to the next: the model
      // lost them, as from behind in a close-up) is dropped, and filled from the frames round it
      const nb = [torsoI[f - 1], torsoI[f + 1]].filter(Boolean);
      if (torsoI[f] < 0.5 * medI && nb.length && nb.every(x => x > 1.5 * torsoI[f])) return null;
      const near = []; for (let k = -R; k <= R; k++) if (torsoI[f + k]) near.push(torsoI[f + k]);
      near.sort((x, y) => x - y);
      const sc = Lw / Math.max(1e-4, near[near.length >> 1]), hx = mid(p.img, 23, 24, 0), hy = mid(p.img, 23, 24, 1);
      // (0.31) where they are, from the camera: across (the hips' place in the picture, in metres at their distance)
      // and how far away (the bigger they look, the nearer: a camera seeing about 55 degrees up and down, which most
      // phones and cameras do, puts someone whose torso fills a fifth of the picture about 2.5 m away)
      root[f] = [(hx - 0.5) * aspect * sc, sc / 1.04];
      // (well outside the picture: a guess. Just past the edge, as feet tucked under someone sitting at the bottom of
      // the frame, the model's guess is usually sound, so that still counts as seen.)
      // (0.86: tr.view, a music video's picture inside any black bars; a fifth of that past its edge)
      const [vx0, vy0, vx1, vy1] = tr.view || [0, 0, 1, 1], mx = 0.2 * (vx1 - vx0), my = 0.2 * (vy1 - vy0);
      const inside = i => p.img[i][0] > vx0 - mx && p.img[i][0] < vx1 + mx && p.img[i][1] > vy0 - my && p.img[i][1] < vy1 + my;   // (a fifth of the picture past its edge)
      // (0.86, a music video's: knees and feet the model is unsure of, under 0.7, count as out of view too. In a
      // waist-up close-up it lays a small whole body over the top half it sees, hips at the chest and knees beside
      // them, and scores those knees 0.04 to 0.67, where legs in view mostly score over 0.9; on Vroom Vroom 5.9% of
      // knees in view scored under 0.7, and a dip of a frame or two is made up by the frames round it, as each point
      // takes the surest score within three frames). Past the edge of the picture (in a black bar or the fifth beyond
      // it) the model is only guessing, so there they must score 0.9: in that close-up one frame's knee below the bar
      // scored 0.69, was taken as seen for the frames round it, and turned the thigh up for the whole shot.
      const inPicture = i => p.img[i][0] >= vx0 && p.img[i][0] <= vx1 && p.img[i][1] >= vy0 && p.img[i][1] <= vy1;
      const unsure = (v, i) => tr.view && i >= 25 && (v[3] < 0.7 || (v[3] < 0.9 && !inPicture(i)));
      // (1032) any other video: a leg whose foot is past the picture's edge and whose knee the model is only guessing at (cut off at the thighs,
      // it scored 0.05 to 0.4, and the guess squatted and lay back). With the foot in the picture a low score means crossed or covered: still a leg
      const cutOff = i => i >= 25 && (lost[i % 2 ? 0 : 1][f] || !inPicture(i % 2 ? 27 : 28) && p.w[i % 2 ? 25 : 26][3] < 0.5);   // (1051: or jumping about)
      return {...p, w: p.w.map((v, i) => [(p.img[i][0] - hx) * aspect * sc, (p.img[i][1] - hy) * sc, v[2], inside(i) && !unsure(v, i) && !cutOff(i) ? v[3] : OUT_OF_VIEW])};
    })};
    return res;
  }
  // (963, 973) how far the knees are below the hips in the picture, against how far the ankles are below the knees: about 1 for someone
  // standing or dancing, 0 to 0.55 for someone seated, whichever way they face (seen from the front the thighs point at the camera, from the
  // side they lie across the picture). null where the ankles aren't in the picture, and (1031) NaN from behind, where a camera looking down makes a
  // dancer's bent knees look as short as a sitter's (1056: the shoulders' width against the torso's height, both as tall as they really look)
  function legsSeen(img, aspect = 1) {
    if (!img || img.length < 29 || [23, 24, 27, 28].some(i => !(img[i][0] > 0 && img[i][0] < 1 && img[i][1] > 0 && img[i][1] < 1))) return null;
    const at = i => (img[i][1] + img[i + 1][1]) / 2, wide = img[11][0] - img[12][0];
    if (wide < 0 && -wide * aspect > 0.2 * Math.abs(at(23) - at(11))) return NaN;
    return (at(25) - at(23)) / Math.max(0.001, at(27) - at(25));
  }
  // (28 Dec) Out of sight for a good while with frames of theirs either side (behind another dancer): no pose is drawn straight from the one they
  // left in to the one they came back in, which slid slowly from one to the other. They straighten up and turn the short way round, and arms or
  // legs that come back somewhere else count as out of view between, so motionFrom eases them to a relaxed stance and back. Limbs that come back
  // where they were (someone sitting all along) stay there. out: every frame's points, filled, changed in place; seen: true for the frames found.
  const LONG = {gap: 12, hold: 8, back: 3, same: 0.15, lying: Math.cos(Math.PI / 4)};   // (frames, frames, frames, metres, the back's lean)
  function longGaps(out, seen, shot) {
    const ARMS = [13, 14, 15, 16], LEGS = [25, 26, 27, 28], ease = x => { const t = Math.max(0, Math.min(1, x)); return t * t * (3 - 2 * t); }, mix = (p, q, w) => p.map((v, c) => v + (q[c] - v) * w);
    const middle = p => [0, 1, 2].map(c => (p[23][c] + p[24][c]) / 2), chest = p => { const s = M.sub(M.scale(M.add(p[11], p[12]), 0.5), M.scale(M.add(p[23], p[24]), 0.5)); return M.unit(s); };
    for (let a = 0; a < out.length - 1; a++) {
      if (!seen[a] || seen[a + 1]) continue;
      let b = a + 1;
      while (b < out.length && !seen[b] && shot[b] === shot[a]) b++;
      if (b >= out.length || shot[b] !== shot[a] || b - a <= LONG.gap || out[a].length < 33) continue;
      const A = M.bodyFrame(out[a]), B = M.bodyFrame(out[b], A.heading), ends = [A.pts, B.pts], ups = ends.map(chest), by = M.wrap(B.heading - A.heading), oA = middle(out[a]), oB = middle(out[b]);
      const far = I => I.reduce((t, i) => t + M.len(M.sub(A.pts[i], B.pts[i])), 0) / I.length > LONG.same;
      const lying = ups.every(u => u[2] < LONG.lying), relax = [far(ARMS), far(LEGS)];
      // (the top half set upright, turned the least that does it)
      const [uA, uB] = lying ? ends : ends.map((p, k) => { const u = ups[k], x = M.cross(u, [0, 0, 1]), q = M.len(x) > 1e-6 ? M.axisQ(M.unit(x), Math.acos(Math.max(-1, Math.min(1, u[2])))) : [0, 0, 0, 1]; return p.map((v, i) => i < 23 ? M.qrot(q, v) : v); });
      const half = (b - a) / 2, last = out[b].map(v => v[3]), first = out[a].map(v => v[3]);
      for (let f = a + 1; f < b; f++) {
        const w = ease((f - a) / (b - a)), h = A.heading + by * w, F = [Math.cos(h), Math.sin(h)], R = [F[1], -F[0]], o = mix(oA, oB, w);
        const out1 = 1 - ease((f - a) / Math.min(half, 2 * LONG.hold)), in1 = 1 - ease((b - f) / Math.min(half, 2 * LONG.hold));
        out[f] = A.pts.map((_, i) => {
          const v = mix(mix(mix(uA[i], uB[i], w), A.pts[i], out1), B.pts[i], in1);
          const gone = i >= 13 && (i < 23 ? relax[0] : i > 24 && relax[1]) && f - a > LONG.hold && b - f > LONG.back;
          return [R[0] * v[0] + F[0] * v[1] + o[0], -v[2] + o[1], R[1] * v[0] + F[1] * v[1] + o[2], gone ? OUT_OF_VIEW : Math.min(first[i], last[i])];
        });
      }
    }
  }
  function cleanTrack(tr) {
    const cuts = tr.cuts, still = tr.stillCamera;
    if (CAPTURE.anchor && tr.aspect && !tr.metric) tr = anchored(tr, tr.aspect);   // (0.32: the capture helper's points are a body fit already, in metres)
    const n = tr.f.length, seen = despike(tr.f.map(p => p ? p.w : null), cuts), firstSeen = seen.findIndex(Boolean);
    // (0.29) each shot between cuts on its own: nothing is smoothed or filled across a cut
    const shot = new Array(n).fill(0);
    for (let f = 1; f < n; f++) shot[f] = shot[f - 1] + (cuts?.has(f) ? 1 : 0);
    if (firstSeen < 0) return [];
    const npts = seen[firstSeen].length, out = new Array(n);
    if (!CAPTURE.smooth) {   // (as before 0.27: the last sure point held, a light 1-2-1 blur)
      let last = null;
      for (let f = 0; f < n; f++) { const p = tr.f[f]; if (p) last = p.w.map((v, i) => (v[3] < 0.3 && last ? last[i] : v)); out[f] = last; }
      for (let f = 0; f < n && !out[f]; f++) out[f] = seen[firstSeen];
      return out.map((pts, f) => pts.map((v, i) => [0, 1, 2].map(c => 0.25 * out[Math.max(0, f - 1)][i][c] + 0.5 * v[c] + 0.25 * out[Math.min(n - 1, f + 1)][i][c])));
    }
    const SIG = 1.1, R = 3, kern = Array.from({length: 2 * R + 1}, (_, k) => Math.exp(-((k - R) ** 2) / (2 * SIG * SIG)));
    for (let f = 0; f < n; f++) {
      out[f] = [];
      for (let i = 0; i < npts; i++) {
        let sw = 0, acc = [0, 0, 0], vis = -Infinity;   // (0.29: from below, so a point out of view everywhere round it stays OUT_OF_VIEW)
        for (let k = -R; k <= R; k++) {
          const g = seen[f + k]; if (!g || shot[f + k] !== shot[f]) continue;
          const v = g[i], w = kern[k + R] * Math.max(0.02, Math.min(1, v[3])) ** 2;   // (sure points count far more)
          acc = [acc[0] + w * v[0], acc[1] + w * v[1], acc[2] + w * v[2]]; sw += w; vis = Math.max(vis, v[3]);
        }
        out[f].push(sw > 0 ? [acc[0] / sw, acc[1] / sw, acc[2] / sw, vis] : null);
      }
    }
    // (frames with no one near: filled between the nearest frames that have the point, straight across)
    for (let i = 0; i < npts; i++) {
      const has = [];
      for (let f = 0; f < n; f++) if (out[f][i]) has.push(f);
      if (!has.length) { for (let f = 0; f < n; f++) out[f][i] = [0, 0, 0, 0]; continue; }
      for (let f = 0; f < n; f++) {
        if (out[f][i]) continue;
        const hs = has.filter(h => shot[h] === shot[f]), H2 = hs.length ? hs : has;   // (0.29: filled from its own shot where it can be)
        const b = H2.findIndex(h => h > f), hi = b < 0 ? H2[H2.length - 1] : H2[b], lo = b <= 0 ? (b < 0 ? hi : H2[0]) : H2[b - 1];
        const w = hi === lo ? 0 : (f - lo) / (hi - lo), A = out[lo][i], B = out[hi][i];
        out[f][i] = [0, 1, 2].map(c => A[c] + (B[c] - A[c]) * Math.max(0, Math.min(1, w))).concat([Math.min(A[3], B[3])]);   // (0.29: as sure as the frames it's filled between)
      }
    }
    // (0.58) lost for good in a shot (no frame of theirs after, or before): after half a second their arms and legs count
    // as out of view, so the Sim eases back to a relaxed stance (motionFrom's limbs-out-of-view easing) instead of
    // holding the last pose the model guessed, which was often a collapsed one (the Lindy hop clip lay back for 8 s)
    const seenAt = new Array(n).fill(false);
    for (let f = 0; f < n; f++) seenAt[f] = !!seen[f];
    const HOLD = 8;   // (frames: about half a second)
    for (let f = 0; f < n && CAPTURE.ease; f++) {
      if (seenAt[f]) continue;
      let a = f - 1, b = f + 1;
      while (a >= 0 && !seenAt[a] && shot[a] === shot[f]) a--;
      while (b < n && !seenAt[b] && shot[b] === shot[f]) b++;
      const before = a >= 0 && seenAt[a] && shot[a] === shot[f], after = b < n && seenAt[b] && shot[b] === shot[f];
      if (before && after) continue;   // (a gap with them on both sides: filled straight between, or longGaps)
      if (Math.min(before ? f - a : Infinity, after ? b - f : Infinity) <= HOLD) continue;
      for (let i = 13; i < Math.min(npts, 33); i++) if (i <= 22 || i >= 25) out[f][i] = [...out[f][i].slice(0, 3), OUT_OF_VIEW];
    }
    if (CAPTURE.ease) longGaps(out, seenAt, shot);
    const res = out.map(pts => pts.map(v => v.slice(0, 3).concat([v[3]])));
    res.cuts = cuts;   // (for motionFrom: the turn and travel carry on across a cut rather than jumping with the camera)
    res.legs = tr.aspect ? tr.f.map(p => legsSeen(p?.img, tr.aspect)) : null;   // (963, for M.seatFix)
    res.sure = out.map(p => Math.max(p[25][3], p[26][3]));   // (1032, for M.seatFix: the surer knee; where they aren't there, as when they were nearest)
    if (tr.guessed) res.guessed = out.map(p => p[25][3] < OUT_OF_VIEW / 2 && p[26][3] < OUT_OF_VIEW / 2);   // (1051, for M.steadyBack: the hips are a guess too)
    // (1057, 1079) how much of the clip the feet were out of the picture for: the capture helper always gives whole legs, and in the window a foot
    // just past the edge still counts as seen
    const there = tr.f.filter(p => p?.img?.length >= 29);
    res.feetOut = there.filter(p => [27, 28].every(i => !(p.img[i][0] > 0 && p.img[i][0] < 1 && p.img[i][1] > 0 && p.img[i][1] < 1))).length / Math.max(1, there.length);
    if (tr.fresh) res.fresh = true;   // (0.86, a music video's: limbs out of view start each shot from standing)
    // (0.31) the path across the floor from the picture, when the camera stood still: smoothed over about a second
    // (within each shot), gaps filled, and each new shot carrying on from where the last one ended
    // (0.55) with a camera that moved, their place across the picture too: a camera that follows a dancer keeps them
    // where they are in the picture, so the Sim stays where they are too, rather than wandering off with the planted
    // feet's small slips added up. How far away isn't taken from it (a zoom looks the same as coming nearer): that's
    // left to the planted feet
    if (typeof still === "boolean" && tr.root?.some(Boolean)) {
      const rt = tr.root, has = rt.map((v, f) => v ? f : -1).filter(f => f >= 0), path = new Array(n);
      for (let f = 0; f < n; f++) {
        if (rt[f]) { path[f] = rt[f]; continue; }
        const b = has.findIndex(h => h > f), hi = b < 0 ? has.at(-1) : has[b], lo = b <= 0 ? (b < 0 ? hi : has[0]) : has[b - 1];
        const w = hi === lo ? 0 : (f - lo) / (hi - lo); path[f] = [0, 1].map(c => rt[lo][c] + (rt[hi][c] - rt[lo][c]) * w);
      }
      const sm = path.map((_, f) => { let a = [0, 0], sw = 0; for (let k = -7; k <= 7; k++) { const g = f + k; if (g < 0 || g >= n || shot[g] !== shot[f]) continue; const w = 8 - Math.abs(k); a = [a[0] + w * path[g][0], a[1] + w * path[g][1]]; sw += w; } return [a[0] / sw, a[1] / sw]; });
      let off = [0, 0];
      res.root = sm.map((v, f) => { if (f && shot[f] !== shot[f - 1]) off = [off[0] + sm[f - 1][0] - v[0], off[1] + sm[f - 1][1] - v[1]]; return [v[0] + off[0], v[1] + off[1]]; });
      res.root.across = still === false;   // (only across the picture: how far away is left to the planted feet)
    }
    return res;
  }
  // (0.31) a point that jumps for a frame or two and comes back (the model's slip, or a glance at someone else) is
  // put back where the frames round it have it: each point's distance from the middle of the seven frames round it,
  // against how much it usually moves there (a Hampel filter); only jumps of 8 cm or more count
  function despike(seen, cuts = null) {
    const n = seen.length, out = seen.map(p => p && p.map(v => v.slice())), shot = new Array(n).fill(0);
    for (let f = 1; f < n; f++) shot[f] = shot[f - 1] + (cuts?.has(f) ? 1 : 0);
    const np = seen.find(Boolean)?.length || 0;
    for (let i = 0; i < np; i++) for (let f = 0; f < n; f++) {
      if (!seen[f]) continue;
      const nb = []; for (let k = -3; k <= 3; k++) if (k && seen[f + k] && shot[f + k] === shot[f]) nb.push(seen[f + k][i]);
      if (nb.length < 4) continue;
      const medOf = c => nb.map(v => v[c]).sort((x, y) => x - y)[nb.length >> 1], md = [0, 1, 2].map(medOf);
      const dists = nb.map(v => Math.hypot(v[0] - md[0], v[1] - md[1], v[2] - md[2])).sort((x, y) => x - y), mad = dists[dists.length >> 1];
      const me = seen[f][i], d = Math.hypot(me[0] - md[0], me[1] - md[1], me[2] - md[2]);
      if (d > Math.max(0.08, 3.5 * mad)) out[f][i] = [md[0], md[1], md[2], Math.min(me[3], 0.3)];
    }
    return out;
  }
  // a Sim's copied movement from one person's points: each frame's turns of the main bones (whole numbers, x 10,000),
  // how far the hips rise or drop (mm) and how far the body has turned since the start (milliradians)
