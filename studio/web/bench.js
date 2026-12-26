/* Sims 2 Tracker Studio: Scene's benchmark (step 4; the quality bar's "benchmark page"). Not part of the page:
   loaded by hand on a scratch tracker, never on the owner's own copy, as it replaces the scene being worked on:
     await import("/studio/bench.js"); await StudioBench.run();
   For each group size it opens a scene with that many drawable Sims (households first, then townies; copies again
   if there aren't enough), waits for them all, then draws a fixed number of frames as fast as it can, each one
   waited for on the graphics card (one pixel read back: gl.finish alone doesn't wait in Chrome), turning a little
   each frame. It reports the load time (Sims the page has already fetched come from its cache) and the average,
   95th-percentile and worst frame times.
   The numbers go in the README's technical notes; Scene's group cap is set from them.
   (0.29) Also StudioBench.sheet and StudioBench.compare, the capture checks by eye (see below).
   (0.35) And StudioBench.shots / StudioBench.same, the reference scenes compared each version. */
"use strict";
window.StudioBench = (() => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const drawable = () => {
    const ok = s => !s.dead && !s.gone && !s.species && ["Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"].includes(s.age);
    return [...data.sims.filter(s => ok(s) && s.playable), ...data.sims.filter(s => ok(s) && !s.playable)].map(s => s.guid);
  };
  async function scene(n) {
    Studio.here = true;   // (0.45: measured in this page, not in Studio's own window)
    const pool = drawable();
    if (!pool.length) throw new Error("no Sims to draw");
    const guids = [...new Set(pool)].slice(0, n);
    const t0 = performance.now();
    await Studio.scene({guids});   // (loads Scene the first time)
    const S = window.StudioScene.state;
    while (S.actors.length < guids.length || S.actors.some(a => a.busy)) {
      if (performance.now() - t0 > 600000) throw new Error("the Sims took over ten minutes to load");
      await sleep(200);
    }
    await sleep(500);   // (the last textures)
    return {loaded: S.actors.filter(a => a.sk).length, failed: S.actors.filter(a => a.err).length, ms: Math.round(performance.now() - t0)};
  }
  function frames(count) {
    const S = StudioScene.state, v = S.view, gl = v?.gl;
    if (!gl) throw new Error("Scene has no 3D view");
    const times = [], px = new Uint8Array(4);
    for (let i = 0; i < count; i++) {
      const t = performance.now();
      v.draw(v.yaw + 0.02, v.tilt, v.zoom, v.lift, v.pan);
      gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
      times.push(performance.now() - t);
    }
    times.sort((a, b) => a - b);
    const avg = times.reduce((a, b) => a + b, 0) / times.length;
    return {avg: +avg.toFixed(2), p95: +times[Math.floor(times.length * 0.95)].toFixed(2), worst: +times.at(-1).toFixed(2), fps: Math.round(1000 / avg)};
  }
  async function run(sizes = [1, 8, 16, 24, 32], count = 60) {
    const out = [];
    for (const n of sizes) {
      const load = await scene(n);
      const S = StudioScene.state;
      const row = {sims: n, drawn: load.loaded, failed: load.failed, load_ms: load.ms, gpu: S.view.gpuSkin, ...frames(count),
                   size: `${S.view.gl.drawingBufferWidth}x${S.view.gl.drawingBufferHeight}`};
      out.push(row);
      console.log("Studio benchmark", JSON.stringify(row));
    }
    return out;
  }
  // (0.35) reference scenes: the same few scenes drawn the same way each version, so a change to the drawing shows up
  // as a difference. shots() gives each as a small PNG (data URL, 320 wide); same(a, b) says how far two differ (the
  // share of pixels more than 24 apart in any colour, after both are brought to the same size). The PNGs are kept in
  // the notes folder (they hold the game's own textures, so never in the repo).
  const SHOTS = [["one", 1, 0, 0], ["one-side", 1, 1.2, 0], ["four", 4, 0, "portrait"], ["four-above", 4, 0.5, "portrait", 0.5]];
  async function shots() {
    const out = {};
    for (const [name, n, yaw, layout, tilt = 0] of SHOTS) {
      await scene(n);
      const S = StudioScene.state;
      if (layout && S.actors.length > 1) { S.sel = S.actors.map((_, i) => "s" + i); document.querySelector(`[data-sc-group="${layout}"]`)?.click(); await sleep(400); S.sel = []; }
      const v = S.view;
      v.draw(yaw, -tilt, 1, 0, [0, 0]);
      const c = document.createElement("canvas"); c.width = 320; c.height = Math.round(320 * v.gl.drawingBufferHeight / v.gl.drawingBufferWidth);
      c.getContext("2d").drawImage(v.gl.canvas, 0, 0, c.width, c.height);
      out[name] = c.toDataURL("image/png");
    }
    return out;
  }
  async function same(a, b) {
    const img = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = src; });
    const [A, B] = await Promise.all([img(a), img(b)]), w = 160, h = Math.round(160 * A.height / A.width);
    const px = I => { const c = document.createElement("canvas"); c.width = w; c.height = h; const g = c.getContext("2d"); g.drawImage(I, 0, 0, w, h); return g.getImageData(0, 0, w, h).data; };
    const p = px(A), q = px(B);
    let off = 0;
    for (let k = 0; k < p.length; k += 4) if (Math.max(Math.abs(p[k] - q[k]), Math.abs(p[k + 1] - q[k + 1]), Math.abs(p[k + 2] - q[k + 2])) > 24) off++;
    return +(100 * off / (w * h)).toFixed(2);
  }
  // (0.29) capture checks, by eye: a grid of video frames with each followed person's lines and number (who is who
  // over time), and a grid of the video beside the Sim playing what was copied. Both are laid over the page; click
  // to remove.
  const COLS = ["#4fc3f7", "#ffb74d", "#aed581", "#f06292", "#ffffff", "#ff5252"];
  const LINES = [[11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24], [23, 24], [23, 25], [25, 27], [24, 26], [26, 28]];
  const seek = (v, t) => new Promise(ok => { v.addEventListener("seeked", ok, {once: true}); v.currentTime = t; });
  const lay = cv => { document.getElementById("benchSheet")?.remove(); cv.id = "benchSheet"; cv.style = "position:fixed;left:0;top:0;z-index:99999;max-width:100vw;background:#111;cursor:pointer"; cv.onclick = () => cv.remove(); document.body.appendChild(cv); return {w: cv.width, h: cv.height}; };
  async function videoOf(url) { const v = document.createElement("video"); v.muted = true; v.src = url; await new Promise((ok, no) => { v.onloadeddata = ok; v.onerror = no; }); return v; }
  async function sheet(url, tracks, from, step, times, {cols = 8, cw = 96} = {}) {
    const v = await videoOf(url), ch = Math.round(cw * v.videoHeight / v.videoWidth), cv = document.createElement("canvas");
    cv.width = cols * cw; cv.height = Math.ceil(times.length / cols) * (ch + 14);
    const g = cv.getContext("2d"); g.fillStyle = "#111"; g.fillRect(0, 0, cv.width, cv.height);
    for (let n = 0; n < times.length; n++) {
      const t = times[n], x0 = (n % cols) * cw, y0 = Math.floor(n / cols) * (ch + 14), f = Math.round((t - from) / step);
      await seek(v, t); g.drawImage(v, x0, y0 + 14, cw, ch);
      g.fillStyle = "#ccc"; g.font = "10px sans-serif"; g.fillText(`${t.toFixed(1)}s`, x0 + 2, y0 + 10);
      tracks.forEach((tr, k) => {
        const p = tr.f[f]; if (!p) return;
        g.strokeStyle = g.fillStyle = COLS[k % COLS.length]; g.lineWidth = 1.5;
        for (const [a, b] of LINES) { g.beginPath(); g.moveTo(x0 + p.img[a][0] * cw, y0 + 14 + p.img[a][1] * ch); g.lineTo(x0 + p.img[b][0] * cw, y0 + 14 + p.img[b][1] * ch); g.stroke(); }
        g.font = "bold 12px sans-serif"; g.fillText(String(k + 1), x0 + p.img[0][0] * cw - 3, y0 + 14 + p.img[0][1] * ch - 6);
      });
    }
    v.removeAttribute("src"); v.load();
    return lay(cv);
  }
  // bench: what StudioScene.captureBench gave (its motion and track); the Sim is the scene's first, on the timeline
  async function compare(url, bench, from, times, {cols = 4, cw = 96, zoom = 1.9, yaw = 0} = {}) {
    const S = StudioScene.state, a = S.actors[0];
    if (!S.anim) document.querySelector("#scAnim").click();
    await sleep(300);
    a.rec.motion = {...bench.motion, at: 0, name: "bench", src: ""};
    Object.assign(S.scene.camera, {zoom, lift: 0, yaw, pitch: 0, pan: [0, 0]});
    const v = await videoOf(url), ch = 2 * cw, cv = document.createElement("canvas");
    cv.width = cols * cw * 2; cv.height = Math.ceil(times.length / cols) * (ch + 12);
    const g = cv.getContext("2d"); g.fillStyle = "#222"; g.fillRect(0, 0, cv.width, cv.height);
    const scv = document.querySelector("#scCv");
    for (let n = 0; n < times.length; n++) {
      const t = times[n], x0 = (n % cols) * cw * 2, y0 = Math.floor(n / cols) * (ch + 12);
      const p = bench.track.f[Math.round(t * 15)] || bench.track.f.find(Boolean);
      await seek(v, from + t);
      const xs = p.img.map(q => q[0]), ys = p.img.map(q => q[1]);
      const hgt = (Math.max(...ys) - Math.min(...ys)) * v.videoHeight * 1.25, wid = hgt / 2;
      g.drawImage(v, (Math.min(...xs) + Math.max(...xs)) / 2 * v.videoWidth - wid / 2, (Math.min(...ys) + Math.max(...ys)) / 2 * v.videoHeight - hgt / 2, wid, hgt, x0, y0 + 12, cw, ch);
      const rng = document.querySelector("#scTimeAt");   // (found each time: moving the time draws the bar again)
      // (0.58: the scene's timeline is only 4 s long unless something lengthened it, and the slider stops at its end:
      // every later moment showed the 4 s pose. The timeline made long enough, and the slider with it.)
      if (S.scene.timeline && S.scene.timeline.len < t + 1) S.scene.timeline.len = 60;
      if (+rng.max < t + 1) rng.max = "60";
      rng.value = t; rng.dispatchEvent(new Event("input", {bubbles: true}));   // (drawn at once: the view keeps its picture)
      const sH = scv.height * 0.9, sW = sH / 2;
      g.drawImage(scv, scv.width / 2 - sW / 2, scv.height * 0.05, sW, sH, x0 + cw, y0 + 12, cw, ch);
      g.fillStyle = "#ddd"; g.font = "10px sans-serif"; g.fillText(`${(from + t).toFixed(1)}s`, x0 + 2, y0 + 10);
    }
    v.removeAttribute("src"); v.load();
    return lay(cv);
  }
  // (0.31) how steady a copied movement is, frame by frame, on the scene's first Sim: how far the shoulders tip from
  // over the hips, against the Sim's own rest pose (the most, and the 95th percentile, in degrees; the pelvis-to-chest
  // line is no use: the Sims' spine curves, 15 degrees at rest), and jerks: a bone whose turning speed changes by more
  // than 25 degrees a frame between frames (a twitch), counted per second
  function wobble(motion) {
    const S = StudioScene.state, a = S.actors[0], M = window.S3;
    const n = motion.lift.length, tips = [], speed = [];
    let jerks = 0;
    const B = motion.bones.length, qa = (f, b) => { const o = (f * B + b) * 4; return [0, 1, 2, 3].map(c => motion.q[o + c] / 1e4); };
    const ang = (x, y) => 2 * Math.acos(Math.min(1, Math.abs(x[0] * y[0] + x[1] * y[1] + x[2] * y[2] + x[3] * y[3]))) * 180 / Math.PI;
    const upOf = sk => { const W = M.world(sk), g = nm => W[sk.at[nm]]?.t; if (!g("l_upperarm") || !g("l_thigh")) return null; return M.unit(M.sub(M.scale(M.add(g("l_upperarm"), g("r_upperarm")), 0.5), M.scale(M.add(g("l_thigh"), g("r_thigh")), 0.5))); };
    const rest = upOf(M.copySk(a.start0 || a.sk));
    for (let f = 0; f < n; f++) {
      const sk = StudioScene.moved({rec: {motion: {...motion, at: 0}}}, M.copySk(a.start0 || a.sk), f / motion.fps), u = upOf(sk);
      if (u && rest) { const t = Math.acos(Math.max(-1, Math.min(1, u[2]))) - Math.acos(Math.max(-1, Math.min(1, rest[2]))); tips.push(Math.abs(t) * 180 / Math.PI); }
      if (f) speed.push(motion.bones.map((_, b) => ang(qa(f, b), qa(f - 1, b))));
    }
    for (let f = 1; f < speed.length; f++) speed[f].forEach((v, b) => { if (Math.abs(v - speed[f - 1][b]) > 25) jerks++; });
    const st = tips.length ? tips.slice().sort((x, y) => x - y) : [0];
    return {tipMax: Math.round(st.at(-1)), tip95: Math.round(st[Math.floor(0.95 * (st.length - 1))]), jerksPerSec: +(jerks / (n / motion.fps)).toFixed(1)};
  }
  // (0.33, the quality bar) a soak: the scene's timeline played over and over for `minutes`, the page's memory
  // (Chrome's performance.memory) and the drawn frames counted every 10 s. Memory that keeps growing over the run is
  // a leak; it should settle. {samples: [[seconds, MB, frames]], growthMB (the last minute's average against the
  // second minute's), frames}
  async function soak(minutes = 10) {
    const S = StudioScene.state, mem = () => (performance.memory?.usedJSHeapSize || 0) / 1048576;
    if (!S.anim) document.querySelector("#scAnim").click();
    await sleep(300);
    let frames = 0, live = true;
    const count = () => { if (!live) return; frames++; requestAnimationFrame(count); };
    requestAnimationFrame(count);
    const samples = [], t0 = performance.now();
    while (performance.now() - t0 < minutes * 60000) {
      if (!S.playing) document.querySelector("#scTPlay")?.click();
      await sleep(10000);
      samples.push([Math.round((performance.now() - t0) / 1000), +mem().toFixed(1), frames]);
    }
    live = false;
    if (S.playing) document.querySelector("#scTPlay")?.click();
    const avg = (a, b) => { const xs = samples.filter(s => s[0] > a && s[0] <= b).map(s => s[1]); return xs.length ? xs.reduce((x, y) => x + y, 0) / xs.length : 0; };
    const end = minutes * 60;
    return {samples, growthMB: +(avg(end - 60, end) - avg(60, 120)).toFixed(1), frames};
  }
  // (0.57) The golden run: the whole chain on one photo and one clip, as a player does it. The photo goes through the
  // real photo dialog (the face fitted, the closest hairstyle and clothes found, saved, added to an empty scene); the
  // clip is copied onto that photo Sim (captureBench, the same steps as the dialog); then everything that can be
  // measured in the page is, and the rest is handed to tools/studio_golden.py (a second body finder and a face
  // recogniser, run with the capture helper's Python) through /api/studio/bench, which exists only on a scratch tracker
  // started with S2T_STUDIO_BENCH=1. Pictures go through /api/studio/picture.
  // opts: {name, photo (URL), sex, video (URL, a blob: URL so it can seek), from, dur, cuts (seconds into the video),
  //        lead {t, x, y} and pins [{t, x, y, who}] (t in seconds into the part, unlike the dialog's clicks; x and y 0 to 1),
  //        hands, sheetTimes (how many filmstrip frames)}
  const JOINTS = [["l_upperarm", 11], ["r_upperarm", 12], ["l_forearm", 13], ["r_forearm", 14], ["l_hand", 15], ["r_hand", 16],
                  ["l_thigh", 23], ["r_thigh", 24], ["l_calf", 25], ["r_calf", 26], ["l_foot", 27], ["r_foot", 28]];   // (Sim bone, its joint's place in the pose model's 33)
  const until = async (ok, what, ms = 120000) => { const t0 = performance.now(); while (!ok()) { if (performance.now() - t0 > ms) throw new Error("waited too long for " + what); await sleep(150); } };
  const jpeg = async (cv, q = 0.92) => {
    const blob = await new Promise(ok => cv.toBlob(ok, "image/jpeg", q));
    const data = await new Promise(ok => { const rd = new FileReader(); rd.onload = () => ok(String(rd.result).split(",")[1]); rd.readAsDataURL(blob); });
    const r = await fetch("/api/studio/picture", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({data})});
    const id = r.ok ? (await r.json()).id : null;
    if (!id) throw new Error("a picture couldn't be kept (" + r.status + ")");
    return id;
  };
  const post = async (name, obj) => {
    const r = await fetch("/api/studio/bench", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({name, data: JSON.stringify(obj)})});
    if (!r.ok) throw new Error("the bench route answered " + r.status + " (start the scratch tracker with S2T_STUDIO_BENCH=1)");
  };
  // how far apart two faces' shapes are: the 468 face points of each, laid on each other (turned, moved and sized to fit
  // best), the average distance left, in eye spans (outer eye corners 33 and 263)
  // (A and B are findFaces' points, 0 to 1 across and down their own canvas: wa/ha and wb/hb are those canvases' sizes,
  // so a portrait photo isn't squashed against the square Sim picture)
  function faceGap(A, B, wa = 1, ha = 1, wb = 1, hb = 1) {
    const n = Math.min(468, A.length, B.length), a = [], b = [];
    for (let k = 0; k < n; k++) { a.push([A[k].x * wa, A[k].y * ha]); b.push([B[k].x * wb, B[k].y * hb]); }
    const mean = P => P.reduce((t, p) => [t[0] + p[0] / n, t[1] + p[1] / n], [0, 0]), ma = mean(a), mb = mean(b);
    const A0 = a.map(p => [p[0] - ma[0], p[1] - ma[1]]), B0 = b.map(p => [p[0] - mb[0], p[1] - mb[1]]);
    let sxx = 0, sxy = 0, nb = 0;
    for (let k = 0; k < n; k++) { sxx += A0[k][0] * B0[k][0] + A0[k][1] * B0[k][1]; sxy += A0[k][0] * B0[k][1] - A0[k][1] * B0[k][0]; nb += A0[k][0] ** 2 + A0[k][1] ** 2; }
    const th = Math.atan2(sxy, sxx), s = Math.hypot(sxx, sxy) / nb, c = Math.cos(th) * s, sn = Math.sin(th) * s;
    const fit = A0.map(p => [c * p[0] - sn * p[1], sn * p[0] + c * p[1]]), eye = Math.hypot(B0[33][0] - B0[263][0], B0[33][1] - B0[263][1]) || 1;
    return fit.reduce((t, p, k) => t + Math.hypot(p[0] - B0[k][0], p[1] - B0[k][1]), 0) / n / eye;
  }
  async function golden(opts) {
    const o = {sex: "f", from: 0, dur: 8, cuts: [], hands: true, sheetTimes: 16, ...opts};
    const out = {name: o.name, at: new Date().toISOString(), opts: {...o, photo: String(o.photo).slice(0, 80), video: String(o.video).slice(0, 80)}, times: {}};
    Studio.here = true;
    await post("check", {at: Date.now()});   // (the results route first: a tracker without it fails here, before anything is made)
    const ready = async () => { try { const r = await (await fetch("/api/face3d/status")).json(); return r.state === "ready"; } catch { return false; } };
    for (let k = 0; !(await ready()); k++) { if (k > 400) throw new Error("the game's 3D files weren't read within ten minutes"); await sleep(1500); }
    await Studio.scene({});   // (an empty scene: the photo Sim is its first Sim)
    const S = window.StudioScene.state;
    await until(() => S.open && S.scene, "the scene");
    if (S.actors.length || S.scene.items?.length) { await StudioScene.openDoc(StudioScene.blank()); await until(() => !S.actors.length, "an empty scene"); }
    // the photo, through the photo dialog
    let t = performance.now();
    StudioScene.photoFlat = true; StudioScene.photoDialog();
    await until(() => document.querySelector("#scPhIn"), "the photo dialog");
    const box = document.querySelector("#scDialog");
    box.querySelector("#scPhSex").value = o.sex; box.querySelector("#scPhSex").dispatchEvent(new Event("change"));   // (chosen: the sex guess leaves it)
    const blob = await (await fetch(o.photo)).blob(), dt = new DataTransfer();
    dt.items.add(new File([blob], (o.name || "photo") + ".jpg", {type: blob.type || "image/jpeg"}));
    const fin = box.querySelector("#scPhIn"); fin.files = dt.files; fin.dispatchEvent(new Event("change"));
    const prog = () => box.querySelector("#scPhProg")?.textContent || "";
    await until(() => box.querySelector("#scPhSave") || /^Couldn't/.test(prog()), "the face to be fitted");
    if (!box.querySelector("#scPhSave")) throw new Error("photo: " + prog());
    out.times.fit = Math.round(performance.now() - t);
    for (const [btn, what] of [["#scPhStyleFind", "hairstyles"], ["#scPhOutfitFind", "outfits"]]) {
      t = performance.now();
      box.querySelector(btn)?.click();
      await sleep(300);
      await until(() => !box.querySelector(btn)?.disabled && !/Comparing|Finding/.test(prog()), what, 300000);
      out.times[what] = Math.round(performance.now() - t);
    }
    await sleep(1500);   // (the fitted face drawn with the chosen hair)
    const val = id => box.querySelector(id)?.selectedOptions?.[0]?.textContent || box.querySelector(id)?.value || "";
    out.photo = {tone: val("#scPhTone"), eye: val("#scPhEye"), hair: val("#scPhHair"), style: val("#scPhStyle"), outfit: val("#scPhOutfit"), progress: prog()};
    const photoCv = box.querySelector("#scPhPhoto"), simCv = box.querySelector("#scPhSim");
    out.photo.photoPic = await jpeg(photoCv); out.photo.simPic = await jpeg(simCv);
    const P = (await StudioScene.findFaces(photoCv))[0], Q = (await StudioScene.findFaces(simCv))[0];
    out.photo.faceGap = P && Q ? +faceGap(Q.L, P.L, simCv.width, simCv.height, photoCv.width, photoCv.height).toFixed(4) : null;   // (the Sim's face against the photo's, in eye spans)
    t = performance.now();
    box.querySelector("#scPhSave").click();
    await until(() => S.actors.length && S.actors[0].sk && !S.actors[0].busy, "the photo Sim in the scene", 180000);
    out.times.add = Math.round(performance.now() - t);
    // the clip, copied onto them
    t = performance.now();
    const bench = await StudioScene.captureBench(o.video, 0, o.from, o.dur, {hands: o.hands, face: false, cuts: o.cuts, ...(o.lead ? {lead: o.lead} : {}), ...(o.pins ? {pins: o.pins} : {}), ...(o.helperId ? {helperId: o.helperId, still: !!o.still} : {})});
    out.times.copy = Math.round(performance.now() - t);
    const m = bench.motion, a = S.actors[0], base = a.start0 || a.sk, n = m.lift.length;
    out.report = bench.report; out.people = bench.people; out.seen = bench.seen; out.frames = n; out.fps = m.fps;
    out.fix = StudioScene.fixMetrics(a, m); out.wobble = wobble(m);
    const span = arr => arr ? Math.round(Math.max(...arr) - Math.min(...arr)) : 0;
    out.travel = {x: span(m.x), y: span(m.y), turn: span(m.turn)};   // (how far they went across, nearer or further (mm), and turned (mrad))
    out.secs = {track: bench.secTrack, second: bench.secSecond, facing: bench.secFacing, detail: bench.secDetail, retarget: bench.secRetarget};
    out.second = bench.second;   // (0.58: what the second look found and did)
    out.facingCheck = bench.facing;   // (0.59: stretches turned round, back turned against facing)
    // every frame: the Sim's joints (its own space: x to its right, y to its front, z up; the camera in front of its
    // place, as the copy faces them) and the pose model's own points for the same joints (0 to 1 across the picture)
    out.sim = []; out.ours = []; out.facing = [];
    let prev = null;
    for (let f = 0; f < n; f++) {
      const sk = StudioScene.moved({rec: {motion: {...m, at: 0}}}, S3.copySk(base), f / m.fps), W = S3.world(sk);
      out.sim.push(JOINTS.map(([b]) => sk.at[b] === undefined ? null : W[sk.at[b]].t.map(v => +v.toFixed(4))));
      const p = bench.track.f[f];
      out.ours.push(p ? JOINTS.map(([, k]) => [+p.img[k][0].toFixed(4), +p.img[k][1].toFixed(4)]) : null);
      const pu = (bench.looked || bench.track).f[f];   // (0.59: the facing against what was used, turned round where it was)
      if (pu?.w) { const fr = S3.bodyFrame(pu.w, prev); prev = fr.heading; out.facing.push(+Math.abs(S3.wrap(m.turn[f] / 1000 - S3.wrap(fr.heading + Math.PI / 2))).toFixed(3)); } else out.facing.push(null);
    }
    // the filmstrip: the clip beside the Sim at evenly spaced moments
    const times = Array.from({length: o.sheetTimes}, (_, k) => +(k * (n - 1) / m.fps / Math.max(1, o.sheetTimes - 1)).toFixed(3));
    const {x: _x, y: _y, ...still} = m;   // (the filmstrip shows the pose: travel is measured on its own, above)
    await compare(o.video, {...bench, motion: still}, o.from, times, {cols: 4, cw: 120});
    const sheetCv = document.getElementById("benchSheet");
    out.sheet = sheetCv ? await jpeg(sheetCv, 0.85) : null;
    sheetCv?.remove();
    out.sheetTimes = times;
    await post(o.name, out);
    return {name: o.name, faceGap: out.photo.faceGap, report: out.report, fix: out.fix, wobble: out.wobble, travel: out.travel, times: out.times, sheet: out.sheet};
  }
  // (0.62) photo Sims alone: each photo through the photo dialog (o.list: [{name, photo, sex}]), at o.rounds of draw,
  // compare and adjust; the face fitted, its gap to the photo and both pictures (for tools/studio_golden.py's face
  // recogniser, --faces), saved as bench/<o.name>.json. Nothing is saved as a photo Sim.
  async function rawColours(blob) {   // (the photo as the dialog reads it, 1280 pixels at most, without its markings)
    const bmp = await createImageBitmap(blob, {imageOrientation: "from-image"}), k = Math.min(1, 1280 / Math.max(bmp.width, bmp.height)), cv = document.createElement("canvas");
    cv.width = Math.round(bmp.width * k); cv.height = Math.round(bmp.height * k); cv.getContext("2d").drawImage(bmp, 0, 0, cv.width, cv.height);
    const F = (await StudioScene.findFaces(cv))[0];
    return F ? (await StudioScene.photoColours(cv, F.L)).raw : null;
  }
  // (0.67a) the loss breakdown's photo side. steady: how far the face points move when the photo is found again at
  // 70% size, per point, in eye distances (how sure the points are); skinGap: the colour difference (CIE76 delta E)
  // between the photo's and the Sim's skin, at the forehead and cheeks
  async function steadiness(cv, L) {
    const small = document.createElement("canvas"); small.width = Math.round(cv.width * 0.7); small.height = Math.round(cv.height * 0.7);
    small.getContext("2d").drawImage(cv, 0, 0, small.width, small.height);
    const near = (await StudioScene.findFaces(small)).sort((a, b) => Math.hypot(a.L[1].x - L[1].x, a.L[1].y - L[1].y) - Math.hypot(b.L[1].x - L[1].x, b.L[1].y - L[1].y))[0];
    if (!near) return null;
    const W = cv.width, H = cv.height, eye = Math.hypot((L[33].x - L[263].x) * W, (L[33].y - L[263].y) * H) || 1;
    let t = 0;
    for (let k = 0; k < 468; k++) t += Math.hypot((near.L[k].x - L[k].x) * W, (near.L[k].y - L[k].y) * H);
    return +(t / 468 / eye).toFixed(4);
  }
  const SKIN_POINTS = [10, 151, 9, 50, 280, 205, 425, 117, 346];
  function skinGap(cvA, LA, cvB, LB) {
    const mean = (cv, L) => {
      const g = cv.getContext("2d"), s = [0, 0, 0];
      let n = 0;
      for (const k of SKIN_POINTS) {
        const x = Math.round(L[k].x * cv.width), y = Math.round(L[k].y * cv.height);
        const d = g.getImageData(Math.max(0, x - 2), Math.max(0, y - 2), 5, 5).data;
        for (let i = 0; i < d.length; i += 4) { s[0] += d[i]; s[1] += d[i + 1]; s[2] += d[i + 2]; n++; }
      }
      return s.map(v => v / Math.max(1, n));
    };
    const lab = ([r, g, b]) => {
      const lin = c => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
      const [R, G, B] = [lin(r), lin(g), lin(b)];
      const X = (0.4124 * R + 0.3576 * G + 0.1805 * B) / 0.9505, Y = 0.2126 * R + 0.7152 * G + 0.0722 * B, Z = (0.0193 * R + 0.1192 * G + 0.9505 * B) / 1.089;
      const f = t => t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116;
      return [116 * f(Y) - 16, 500 * (f(X) - f(Y)), 200 * (f(Y) - f(Z))];
    };
    const a = lab(mean(cvA, LA)), b = lab(mean(cvB, LB));
    return +Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]).toFixed(2);
  }
  async function photos(o) {
    Studio.here = true;
    await post("check", {at: Date.now()});
    const ready = async () => { try { const r = await (await fetch("/api/face3d/status")).json(); return r.state === "ready"; } catch { return false; } };
    for (let k = 0; !(await ready()); k++) { if (k > 400) throw new Error("the game's 3D files weren't read within ten minutes"); await sleep(1500); }
    await Studio.scene({});
    const S = window.StudioScene.state;
    await until(() => S.open && S.scene, "the scene");
    const was = StudioScene.photoRounds, wasTries = StudioScene.photoTries, res = [];   // (undefined: the page's own default)
    StudioScene.photoPointsFor = o.pointsFor; StudioScene.photoExtra = o.extra; StudioScene.photoExtraGain = o.extraGain; StudioScene.photoExtraRounds = o.extraRounds; StudioScene.photoExtraSpread = o.extraSpread;   // (Phase 4b, 2b)
    StudioScene.photoRounds = o.rounds ?? 3;   /* (0.72c: the dialog's own 3 unless asked) */ StudioScene.photoTries = o.tries || 0; StudioScene.photoLimit = o.limit; StudioScene.photoMoreW = o.moreW; StudioScene.photoDepthW = o.depthW; StudioScene.photoYawSign = o.yawSign; StudioScene.photoFlat = o.flat; StudioScene.photoMoreExpr = o.moreExpr; StudioScene.photoFlatSign = o.flatSign; StudioScene.photoTemplates = o.templates; StudioScene.photoScore = o.score; StudioScene.photoSmile = o.smile; StudioScene.photoEyeSpan = o.eyeSpan; StudioScene.photoHairShape = o.hairShape; StudioScene.photoAvgOverride = o.avgOverride; StudioScene.photoSeed = o.seed; StudioScene.photoMakeupSuggest = o.makeupSuggest; StudioScene.photoBeardSuggest = o.beardSuggest; StudioScene.photoAccOn = o.accOn; StudioScene.photoGlassesSuggest = o.glassesSuggest; StudioScene.photoExpr = o.expr; StudioScene.photoRefine = o.refine; StudioScene.photoLmFit = o.lmFit; StudioScene.photoLmRidge = o.lmRidge; StudioScene.photoLmReg = o.lmReg; StudioScene.photoPointRounds = o.pointRounds; StudioScene.photoPointGain = o.pointGain; StudioScene.photoLmAim = o.lmAim; StudioScene.photoAimGain = o.aimGain; StudioScene.photoDistinct = o.distinct; StudioScene.photoCarry = o.carry; StudioScene.photoStyleGain = o.styleGain; StudioScene.photoFewTop = o.fewTop; StudioScene.photoFewPush = o.fewPush; StudioScene.photoFewKeep = o.fewKeep; StudioScene.photoSimsStyle = o.sims; StudioScene.photoStyleLimit = o.styleLimit; StudioScene.photoBestRound = o.bestRound; StudioScene.photoSearchHold = o.searchHold; StudioScene.photoSearchSig = o.searchSig;   // (0.67, B14: the distinct face and B4's gain or few features)
    try {
      for (const p of o.list) {
        const t = performance.now();
        StudioScene.photoFlat = true; StudioScene.photoDialog();
        await until(() => document.querySelector("#scPhIn"), "the photo dialog");
        const box = document.querySelector("#scDialog");
        box.querySelector("#scPhSex").value = p.sex; box.querySelector("#scPhSex").dispatchEvent(new Event("change"));
        const ageSel = box.querySelector("#scPhAge");   // (0.67, B11: the photo's age, Adult unless given)
        if (ageSel) { ageSel.value = p.age || "Adult"; ageSel.dispatchEvent(new Event("change")); }
        const got = p.blob ? null : await fetch(p.photo);
        if (got && !got.ok) { res.push({name: p.name, error: `the photo couldn't be fetched (${got.status})`}); StudioScene.closeDialog(); continue; }   // (else the dialog waits for ever)
        const blob = p.blob || await got.blob(), dt = new DataTransfer();   // (0.67a: or the picture itself, the ground-truth test's drawn Sims)
        dt.items.add(new File([blob], p.name + ".jpg", {type: blob.type || "image/jpeg"}));
        const fin = box.querySelector("#scPhIn"); fin.files = dt.files; fin.dispatchEvent(new Event("change"));
        if (p.more?.length) {   // (13 Dec 2026: more photos of the same face from other angles, added as the button does)
          await until(() => box.querySelector("#scPhMoreIn"), "the other photos' button");
          const dm = new DataTransfer();
          p.more.forEach((b, k) => dm.items.add(new File([b], `${p.name}-${k}.jpg`, {type: "image/jpeg"})));
          const mi = box.querySelector("#scPhMoreIn"); mi.files = dm.files; mi.dispatchEvent(new Event("change", {bubbles: true}));
          await until(() => box.querySelectorAll("[data-ph-kind]").length >= p.more.length, "the other photos to be read");
        }
        const prog = () => box.querySelector("#scPhProg")?.textContent || "";
        await until(() => box.querySelector("#scPhSave") || /^Couldn't/.test(prog()), "the face to be fitted", o.wait || 600000);   // (o.wait: longer searches)
        if (!box.querySelector("#scPhSave")) { res.push({name: p.name, error: prog()}); StudioScene.closeDialog(); continue; }
        const secs = (performance.now() - t) / 1000;
        await sleep(1500);   // (the fitted face drawn)
        if (o.findHair) {   // (B: the closest hairstyle put on, as its button does; with o.hairShape, made to the photo too)
          box.querySelector("#scPhStyleFind")?.click();
          await until(() => /^(The closest is on them|Couldn't find)/.test(prog()), "the closest hairstyle", 300000);
          await sleep(1500);
        }
        const val = id => box.querySelector(id)?.selectedOptions?.[0]?.textContent || box.querySelector(id)?.value || "";
        let headPic = null;
        if (o.findHair && StudioScene.photoSpec) {   // (B: the whole head with its hair, front on, for the hair-shape round)
          const f = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(StudioScene.state.scene.hood)}&age=${encodeURIComponent(p.age || "Adult")}&spec=${encodeURIComponent(JSON.stringify(StudioScene.photoSpec))}`)).json();
          if (f?.face) headPic = await jpeg((await StudioScene.drawHead(f.face, o.headSize || 480, {hair: true, asSeen: true, bg: [128, 128, 128], frame: 0.6, rise: 0.15})).cv);
        }
        const photoCv = box.querySelector("#scPhPhoto"), simCv = box.querySelector("#scPhSim");
        const P = (await StudioScene.findFaces(photoCv))[0], Q = (await StudioScene.findFaces(simCv))[0];
        const stats = {...(StudioScene.photoStats || {}), steady: P ? await steadiness(photoCv, P.L) : null, skinGap: P && Q ? skinGap(photoCv, P.L, simCv, Q.L) : null,
                       areas: P && Q ? {photo: StudioScene.makeupColours(photoCv, P.L), sim: StudioScene.makeupColours(simCv, Q.L)} : null};   // (0.70: lips, lids, cheeks and jaw, photo and Sim)
        const fit = {};   // (the whole fit: the dialog's sliders show only one group, rounded to steps of 5)
        for (const [k, v] of Object.entries(StudioScene.photoFit || {})) if (v) fit[k] = v;
        const angles = [...box.querySelectorAll("[data-ph-kind]")].map(x => x.value);
        res.push({name: p.name, secs, views: StudioScene.photoViews || 0, angles, photo: {tone: val("#scPhTone"), eye: val("#scPhEye"), hair: val("#scPhHair"), beard: box.querySelector("#scPhBeard")?.value || "", makeup: Object.fromEntries(["lipstick", "eyeshadow", "eyeliner", "blush"].map(k => [k, box.querySelector("#scPhMk-" + k)?.value || ""]).filter(x => x[1])), acc: Object.fromEntries(["glasses", "earrings", "nose"].map(k => [k, box.querySelector("#scPhAcc-" + k)?.value || ""]).filter(x => x[1])), photoPic: await jpeg(photoCv), simPic: await jpeg(simCv),
                  faceGap: P && Q ? +faceGap(Q.L, P.L, simCv.width, simCv.height, photoCv.width, photoCv.height).toFixed(4) : null,
                  colours: await rawColours(blob), ...(o.findHair ? {style: StudioScene.photoStyle || "", hshape: StudioScene.photoHshape || null, spec: StudioScene.photoSpec, headPic} : {})}, fit, stats});
        StudioScene.closeDialog();
      }
    } finally { StudioScene.photoPointsFor = undefined; StudioScene.photoExtra = undefined; StudioScene.photoExtraGain = undefined; StudioScene.photoExtraRounds = undefined; StudioScene.photoExtraSpread = undefined; StudioScene.photoMoreW = undefined; StudioScene.photoDepthW = undefined; StudioScene.photoYawSign = undefined; StudioScene.photoFlat = undefined; StudioScene.photoMoreExpr = undefined; StudioScene.photoFlatSign = undefined; StudioScene.photoRounds = was; StudioScene.photoTries = wasTries; StudioScene.photoLimit = undefined; StudioScene.photoTemplates = undefined; StudioScene.photoScore = undefined; StudioScene.photoMakeupSuggest = undefined; StudioScene.photoBeardSuggest = undefined; StudioScene.photoAccOn = undefined; StudioScene.photoGlassesSuggest = undefined; StudioScene.photoSmile = undefined; StudioScene.photoEyeSpan = undefined; StudioScene.photoHairShape = undefined; StudioScene.photoAvgOverride = undefined; StudioScene.photoSeed = undefined; StudioScene.photoExpr = undefined; StudioScene.photoRefine = undefined; StudioScene.photoLmFit = undefined; StudioScene.photoLmRidge = undefined; StudioScene.photoLmReg = undefined; StudioScene.photoPointRounds = undefined; StudioScene.photoPointGain = undefined; StudioScene.photoLmAim = undefined; StudioScene.photoAimGain = undefined; StudioScene.photoDistinct = undefined; StudioScene.photoCarry = undefined; StudioScene.photoStyleGain = undefined; StudioScene.photoFewTop = undefined; StudioScene.photoFewPush = undefined; StudioScene.photoFewKeep = undefined; StudioScene.photoSimsStyle = undefined; StudioScene.photoStyleLimit = undefined; StudioScene.photoBestRound = undefined; StudioScene.photoSearchHold = undefined; StudioScene.photoSearchSig = undefined; }
    try { await post(o.name, {name: o.name, at: new Date().toISOString(), rounds: o.rounds ?? 3, tries: o.tries || 0, limit: o.limit, templates: o.templates, score: o.score, smile: o.smile, eyeSpan: o.eyeSpan, avgOverride: !!o.avgOverride, hairShape: o.hairShape, prior: o.prior, seed: o.seed, expr: o.expr, refine: o.refine, lmFit: o.lmFit, lmRidge: o.lmRidge, lmReg: o.lmReg, pointRounds: o.pointRounds, pointGain: o.pointGain, lmAim: o.lmAim, aimGain: o.aimGain, distinct: o.distinct, carry: o.carry, styleGain: o.styleGain, fewTop: o.fewTop, fewPush: o.fewPush, fewKeep: o.fewKeep, sims: o.sims, styleLimit: o.styleLimit, bestRound: o.bestRound, searchHold: o.searchHold, searchSig: o.searchSig, photos: res}); }   // (Phase 4b: a run too big to keep on the server still returns its results)
    catch (e) { console.warn("bench: the run couldn't be kept on the server", e); }
    if (o.full) return res;
    return res.map(r => ({name: r.name, gap: r.photo?.faceGap, secs: r.secs && +r.secs.toFixed(1), error: r.error}));
  }
  // (H2) The game's own saved portrait of a Sim (256 x 256 JPEG; its outline is an "ALFA" segment that ordinary
  // decoders skip, PackBits: a byte under 128 is followed by that many plus one plain bytes, from 128 up it repeats
  // the next byte 257 minus it times), laid on the grey drawHead uses and scaled to size. null if it has none.
  async function gamePortrait(hood, guid, age, size) {
    const got = await fetch(`/api/face/${encodeURIComponent(hood)}/${guid}/${encodeURIComponent(age)}.jpg`);
    if (!got.ok) return null;
    const buf = new Uint8Array(await got.arrayBuffer());
    let i = 2, A = null;
    while (i + 4 <= buf.length && buf[i] === 0xFF && buf[i + 1] !== 0xDA) {
      const L = buf[i + 2] * 256 + buf[i + 3];
      if (buf[i + 1] === 0xE0 && String.fromCharCode(...buf.subarray(i + 4, i + 8)) === "ALFA") {
        const src = buf.subarray(i + 8, i + 2 + L), out = [];
        for (let k = 0; k < src.length;) { const c = src[k++]; if (c < 128) { out.push(...src.subarray(k, k + c + 1)); k += c + 1; } else { const v = src[k++]; for (let j = 0; j < 257 - c; j++) out.push(v); } }
        A = out;
      }
      i += 2 + L;
    }
    const bmp = await createImageBitmap(new Blob([buf], {type: "image/jpeg"})), n = bmp.width * bmp.height;
    const c = document.createElement("canvas"); c.width = bmp.width; c.height = bmp.height;
    const g = c.getContext("2d"); g.drawImage(bmp, 0, 0);
    if (A && A.length === n) { const im = g.getImageData(0, 0, c.width, c.height); for (let k = 0; k < n; k++) im.data[4 * k + 3] = A[k]; g.putImageData(im, 0, 0); }
    const cv = document.createElement("canvas"); cv.width = cv.height = size;
    const h = cv.getContext("2d"); h.fillStyle = "rgb(150,150,150)"; h.fillRect(0, 0, size, size);
    h.imageSmoothingQuality = "high"; h.drawImage(c, 0, 0, size, size);
    return cv;
  }
  // (0.67a) The ground-truth test: saved game Sims (o.sims: [{guid, sex}] of the scene's neighbourhood) drawn by
  // Studio's own face view with their hair, put through the photo pipeline as if each picture were a photo, and the
  // fit measured against the face the game stored for them (bench_truth: mm per point, the best the sliders could
  // do, the plain head, the Sim's own values). The judges then compare the drawn Sim (photoPic) with the fitted one.
  // (13 Dec 2026) o.angles: the same face drawn turned by each angle (radians, + or -; or [yaw, pitch]), as more
  // photos of them
  // ({turn: [yaw, pitch], e: "smile", amt}: wearing one of the game's expressions in that picture, as photos taken
  // on different days do)
  async function turnedPics(face, o, expr = null) {
    const out = [];
    for (const yw of o.angles || []) {
      let ex = expr, turn = Array.isArray(yw) ? yw : [yw, 0];
      if (yw && typeof yw === "object" && !Array.isArray(yw)) {
        turn = yw.turn || [0, 0];
        if (yw.e) {
          const hood = StudioScene.state.scene.hood, plain = {name: "", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown"};
          const all = turnedPics.ex ||= (await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(hood)}&spec=${encodeURIComponent(JSON.stringify(plain))}`)).json())?.expressions || {};
          if (!all[yw.e]) throw new Error("no such expression: " + yw.e);
          ex = Object.fromEntries(Object.entries(all[yw.e]).map(([k, v]) => [k, v * (yw.amt ?? 1)]));
        }
      }
      const h = await StudioScene.drawHead(face, o.size || 720, {hair: true, asSeen: true, turn, ...(ex ? {expr: ex} : {})});   // ([yaw, pitch]: a little up or down too)
      out.push(await new Promise(r => h.cv.toBlob(r, "image/jpeg", 0.92)));
    }
    return out;
  }
  async function truth(o) {
    Studio.here = true;
    await Studio.scene({});
    const S = window.StudioScene.state;
    await until(() => S.open && S.scene, "the scene");
    const hood = S.scene.hood, list = [];
    let drawExpr = null;   // (0.67, B1: o.drawExpr, one of the game's expressions (smile, laugh...) worn in the picture; the answer is still their neutral face)
    if (o.drawExpr) {
      const plain = {name: "", sex: "f", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown"};
      const e = (await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(hood)}&spec=${encodeURIComponent(JSON.stringify(plain))}`)).json())?.expressions || {};
      if (!e[o.drawExpr]) throw new Error("no such expression: " + o.drawExpr);
      drawExpr = Object.fromEntries(Object.entries(e[o.drawExpr]).map(([k, v]) => [k, v * (o.exprAmount ?? 1)]));
    }
    for (const s of o.made || []) {   // (faces made from known sliders: {name, sex, fit}, drawn as photo Sims are)
      const spec = {name: "", sex: s.sex, fit: s.fit, tone: s.tone || 2, eye: "dkbrown", brow: "combed", hair: s.hair || "brown", v: 2};
      const got = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(hood)}&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json();
      if (got?.error || !got.face) { list.push({name: s.name, sex: s.sex, error: got?.error || "no face"}); continue; }
      const h = await StudioScene.drawHead(got.face, o.size || 720, {hair: true, asSeen: true});   // (0.72c: as a camera would see them)
      list.push({name: s.name, sex: s.sex, made: s.fit, blob: await new Promise(r => h.cv.toBlob(r, "image/jpeg", 0.92)), more: await turnedPics(got.face, o)});
    }
    for (const s of o.sims || []) {
      const got = await (await fetch(`/api/face3d/${encodeURIComponent(hood)}/${s.guid}.json`)).json();
      if (got?.error || !got.face) { list.push({name: s.guid, sex: s.sex, error: got?.error || "no face"}); continue; }
      try {   // (a Sim the face view can't draw is listed as missing, the rest go on)
        if (o.portraits) {   // (H2: o.portraits, the game's own saved portrait as the photo, lit and framed by the game)
          const cv = await gamePortrait(hood, s.guid, s.age || "Adult", o.size || 720);
          if (!cv) { list.push({name: s.guid, sex: s.sex, error: "no saved portrait"}); continue; }
          list.push({name: s.guid, sex: s.sex, age: o.ageHead ? s.age || "Adult" : "Adult", own: s.age || "Adult", blob: await new Promise(r => cv.toBlob(r, "image/jpeg", 0.92))});
          continue;
        }
        const h = await StudioScene.drawHead(got.face, o.size || 720, {hair: true, asSeen: true, ...(drawExpr ? {expr: drawExpr} : {})});
        list.push({name: s.guid, sex: s.sex, age: o.ageHead ? s.age || "Adult" : "Adult", own: s.age || "Adult",   // (0.67, B11: o.ageHead fits with their own age's head)
                   blob: await new Promise(r => h.cv.toBlob(r, "image/jpeg", 0.92)), more: await turnedPics(got.face, o, drawExpr)});
      } catch (e) { list.push({name: s.guid, sex: s.sex, error: String(e)}); }
    }
    {
      const res = await photos({...o, sims: o.style, name: o.name + "-photos", list: list.filter(x => x.blob), full: true});   // (0.72c: o.sims is the Sims here, not the Sims-style tick box)
      for (const r of res) {
        const s = list.find(x => x.name === r.name);
        if (!r.fit) continue;
        r.truth = await (await fetch("/api/studio/bench", {method: "POST", headers: {"Content-Type": "application/json"},
          body: JSON.stringify({truth: true, hood, guid: r.name, sex: s.sex, fit: r.fit, moves: r.stats?.moves, made: s.made, age: s.own || "Adult", fitAge: s.age || "Adult"})})).json();
      }
      await post(o.name, {name: o.name, at: new Date().toISOString(), rounds: o.rounds ?? 3, tries: o.tries || 0, expr: o.expr, smile: o.smile, bestRound: o.bestRound, drawExpr: o.drawExpr, exprAmount: o.exprAmount, seed: o.seed, ageHead: !!o.ageHead, portraits: !!o.portraits, hood,
                          photos: res.map(r => ({...r, age: list.find(x => x.name === r.name)?.own})), missing: list.filter(x => x.error)});
      return res.map(r => ({name: r.name, ...(r.truth || {}), truth: undefined}));
    }
  }
  // (0.71) The expression exam: game Sims (o.sims: [{guid, sex}]) drawn front on wearing each of the game's expressions
  // (and none) at o.amounts of full strength, each picture read as a copied face is (the face model's shapes, then
  // faceFrom), and the Sims-style face motion's pick recorded beside the right answer. Also each face shape's distance
  // from the game's own weights: as copied, and as the Sims style gives it.
  async function exprExam(o) {
    Studio.here = true;
    await Studio.scene({});
    const S = window.StudioScene.state;
    await until(() => S.open && S.scene, "the scene");
    await until(() => S.expressions && Object.keys(S.expressions).length, "the game's expressions");
    const hood = S.scene.hood, ex = S.expressions, fm = await StudioScene.faceMoveModel(), rows = [];   // (the model a copied face is read with)
    const names = o.exprs || ["", ...Object.keys(ex)];
    for (const s of o.sims || []) {
      const got = await (await fetch(`/api/face3d/${encodeURIComponent(hood)}/${s.guid}.json`)).json();
      if (got?.error || !got.face) { rows.push({guid: s.guid, error: got?.error || "no face"}); continue; }
      for (const amt of o.amounts || [1]) for (const e of names) {
        const truth = e ? Object.fromEntries(Object.entries(ex[e]).map(([k, v]) => [k, v * amt])) : {};
        try {
          const cv = (await StudioScene.drawHead(got.face, o.size || 512, {hair: true, asSeen: true, ...(e ? {expr: truth} : {})})).cv;   // (as a camera sees the Sim, as a video sees a person)
          const r = await fm.detect(cv), bs = Object.fromEntries((r.faceBlendshapes?.[0]?.categories || []).map(c => [c.categoryName, c.score]));
          if (!Object.keys(bs).length) { rows.push({guid: s.guid, expr: e, amt, error: "no face found"}); continue; }
          const face = StudioScene.faceFrom(bs), g = StudioScene.gameFace(Array.from({length: 12}, () => ({face})), ex);   // (held long enough to be fully eased in)
          const styled = g.rows[11], dist = w => { let t = 0, n = 0; for (const k of g.names) { if (/^look_/.test(k)) continue; t += ((w[k] || 0) - (truth[k] || 0)) ** 2; n++; } return Math.sqrt(t / n); };
          rows.push({guid: s.guid, expr: e, amt, pick: g.picks[11], copied: +dist(face).toFixed(4), styled: +dist(styled).toFixed(4),
                     face: Object.fromEntries(Object.entries(face).map(([k, v]) => [k, +v.toFixed(3)]))});
        } catch (err) { rows.push({guid: s.guid, expr: e, amt, error: String(err)}); }
      }
    }
    try { fm.close?.(); } catch (e) { /* (already closed) */ }
    const ok = rows.filter(r => !r.error), right = ok.filter(r => r.pick === r.expr).length, mean = k => ok.reduce((t, r) => t + r[k], 0) / (ok.length || 1);
    const out = {name: o.name, at: new Date().toISOString(), hood, amounts: o.amounts || [1], rows, right, of: ok.length, copied: +mean("copied").toFixed(4), styled: +mean("styled").toFixed(4)};
    if (o.name) await post(o.name, out);
    return {right, of: ok.length, copied: out.copied, styled: out.styled, errors: rows.filter(r => r.error).length};
  }
  // (0.67, D1) The hairstyle exam: game Sims (o.sims: [{guid, sex}]) drawn front on with their own hair, the closest
  // hairstyle search run on each picture as if it were a photo, and where their own style comes (colours of one style
  // count as the same). o.head: the hairstyles' outlines with the head hiding the hair behind it (undefined: the page's
  // own default).
  // (Phase 2, 2.4) Each exam's Sims split in two once, by their GUID alone: half 0 for tuning, half 1 held back for
  // judging. o.half picks one ("tune" or "judge"); o.pool "hood" takes every drawable adult and elder of the scene's
  // neighbourhood when o.sims isn't given.
  const halfOf = guid => (Math.imul(parseInt(String(guid).slice(-8), 16) || 0, 2654435761) >>> 0) % 2;
  const examPool = (o, ages = ["Adult", "Young Adult", "Elder"]) => {
    const all = o.sims || data.sims.filter(s => !s.dead && !s.gone && !s.species && ages.includes(s.age)).map(s => ({guid: s.guid, sex: s.gender === "Male" ? "m" : "f", age: s.age === "Young Adult" ? "Adult" : s.age}));
    return o.half ? all.filter(s => halfOf(s.guid) === (o.half === "judge" ? 1 : 0)) : all;
  };
  async function hairs(o) {
    Studio.here = true;
    await Studio.scene({});
    const SS = window.StudioScene, S = SS.state;
    await until(() => S.open && S.scene, "the scene");
    const hood = o.hood || S.scene.hood, res = [], base = nm =>   // (B: o.hood, the exam's Sims from another neighbourhood)
      String(nm || "").toLowerCase().replace(/^casie_/, "").replace(/_(black|brown|blonde?|red|grey)$/, "");
    SS.photoHairHead = o.head; SS.photoHairRange = o.range; SS.photoHairK = o.k; SS.photoGreyHair = o.grey; SS.photoHairFringe = o.fringe; SS.photoHairSide = o.side; SS.photoHairCrown = o.crown; SS.photoHairTol = o.tol; SS.photoHairTurnSign = o.turnSign;   // (Phase 2, 2.4: fringe, side: the outline weights tried)
    try {
      for (const s of examPool(o)) {
        const got = await (await fetch(`/api/face3d/${encodeURIComponent(hood)}/${s.guid}.json`)).json();
        const style = got?.face?.hair?.style;
        if (got?.error || !style) { res.push({name: s.guid, error: got?.error || "no hair"}); continue; }
        try {
          // (Phase 2, 2.4: o.portraits, the game's own saved portrait as the picture, lit and framed by the game)
          const h = o.portraits ? {cv: await gamePortrait(hood, s.guid, s.age || "Adult", o.size || 720)} : await SS.drawHead(got.face, o.size || 720, {hair: true, asSeen: true, bg: o.bg || [200, 185, 160]});   // (beige: grey hair vanishes on grey, red on blue; 0.72c: as a camera sees them)
          if (!h.cv) { res.push({name: s.guid, style, error: "no saved portrait"}); continue; }
          const F = (await SS.findFaces(h.cv))[0];
          if (!F) { res.push({name: s.guid, style, error: "no face found"}); continue; }
          const keep = {}, col = (style.match(/_(black|brown|blonde?|red|grey)$/) || [, "brown"])[1];
          // (13 Dec 2026) o.turn: the picture drawn turned and searched at that turn; o.both: the face-on picture and a
          // turned one, searched together (o.turnSign: which way the server turns the styles)
          let list;
          if (o.turn || o.both) {
            const t = o.turn || o.both, ht = await SS.drawHead(got.face, o.size || 720, {hair: true, asSeen: true, bg: o.bg || [200, 185, 160], turn: [t, 0]});
            const Ft = (await SS.findFaces(ht.cv))[0];
            if (!Ft) { res.push({name: s.guid, style, error: "no face found turned"}); continue; }
            list = o.both ? await SS.closestHairAll(h.cv, F.L, s.sex, col, [{cv: ht.cv, L: Ft.L, yaw: t}])
              : await SS.closestHairTurned(ht.cv, Ft.L, s.sex, col, t);
          } else list = await SS.closestHair(h.cv, F.L, s.sex, col, null, keep);
          const rank = list.findIndex(x => (x[4] || [x]).some(c => base(c[1]) === base(style)));
          const r = {name: s.guid, sex: s.sex, style, rank: rank < 0 ? null : rank + 1, top: list.slice(0, 5).map(x => [base(x[1]), +x[3].toFixed(3)]), n: list.length};
          if (o.shape) {   // (0.67, D3: the closest other style, and their own, made to the picture; outline overlap before and after)
            const other = list.find(x => !(x[4] || [x]).some(c => base(c[1]) === base(style)));
            if (other) { const g = await SS.hairShape(keep, other[0], rank >= 0 ? list[rank][0] : ""); r.other = {style: base(other[1]), before: g.before, after: g.after, shape: g.shape, truth: g.truth}; }
            if (rank >= 0) { const g = await SS.hairShape(keep, list[rank][0]); r.own = {before: g.before, after: g.after}; }
          }
          res.push(r);
        } catch (e) { res.push({name: s.guid, style, error: String(e)}); }
      }
    } finally { SS.photoHairHead = SS.photoHairRange = SS.photoHairK = SS.photoGreyHair = SS.photoHairFringe = SS.photoHairSide = SS.photoHairCrown = SS.photoHairTol = SS.photoHairTurnSign = undefined; }
    if (o.name) await post(o.name, {name: o.name, at: new Date().toISOString(), head: o.head, grey: o.grey, fringe: o.fringe, side: o.side, crown: o.crown, tol: o.tol, portraits: !!o.portraits, half: o.half || "", hood, sims: res});
    const ok = res.filter(r => r.rank);
    const mean = a => a.length ? +(a.reduce((x, y) => x + y, 0) / a.length).toFixed(3) : null, ot = res.filter(r => r.other), ow = res.filter(r => r.own);
    return {first: ok.filter(r => r.rank === 1).length, top5: ok.filter(r => r.rank <= 5).length, found: ok.length, of: res.length,
            medianRank: ok.length ? ok.map(r => r.rank).sort((a, b) => a - b)[ok.length >> 1] : null,
            ...(o.shape ? {other: [mean(ot.map(r => r.other.before)), mean(ot.map(r => r.other.after)), ot.filter(r => r.other.shape?.length).length],
                           own: [mean(ow.map(r => r.own.before)), mean(ow.map(r => r.own.after))],
                           truth: [mean(ot.filter(r => r.other.truth).map(r => r.other.truth[0])), mean(ot.filter(r => r.other.truth).map(r => r.other.truth[1]))]} : {})};
  }
  // (Phase 2, 2.4) The clothes exam: game Sims drawn whole, standing in Scene in their own everyday clothes (on a
  // plain backdrop, the camera framing their whole body), the closest-outfits search run on the picture as if it were a
  // photo, and where their own outfit comes: "first" and "top5" by the exact part, "styleFirst" counting another colour
  // of the same outfit as right. o.sims or the neighbourhood's adults and elders (o.half: one half of them).
  async function outfitsExam(o = {}) {
    Studio.here = true;
    await Studio.scene({});
    const SS = window.StudioScene, S = SS.state;
    await until(() => S.open && S.scene, "the scene");   // (the 3D view is made with the first Sim)
    const hood = S.scene.hood, res = [], base = nm => String(nm || "").toLowerCase().replace(/^casie_/, "").replace(/_[a-z0-9]+$/, "");
    SS.photoLookW = o.weights; SS.photoLookLab = o.lab;   // (the score's weights tried; o.reuse: each Sim's picture kept from an earlier run in this visit, so tries needn't draw again)
    for (const s of examPool(o)) {
      if (o.count && res.filter(r => !r.error).length >= o.count) break;
      try {
        const wear = await (await fetch(`/api/studio/sim/wear.json?hood=${encodeURIComponent(hood)}&guid=${s.guid}`)).json();
        if (!wear?.outfit) { res.push({name: s.guid, error: wear?.error || "no everyday outfit"}); continue; }
        const kept = (window.__outfitPics ||= {})[s.guid];
        let cv, faces;
        if (o.reuse && kept) ({cv, faces} = kept);
        else {
          const doc = SS.blank();
          doc.sims = [{guid: s.guid, name: "", stance: "", with: "", expr: "", hands: "", seat: null, place: {x: 0, y: 0, turn: 0}, pose: null, hidden: false, locked: false}];
          doc.backdrop = o.backdrop || "light"; doc.noshadows = true;
          if (!await SS.openDoc(doc)) throw new Error("the scene didn't open");
          await until(() => S.view && S.actors[0] && !S.actors[0].busy && (S.actors[0].sk || S.actors[0].err), "the Sim drawn", 180000);
          const a = S.actors[0];
          if (a.err) throw new Error(a.err);
          await sleep(300);   // (the last textures)
          const v3 = S.view, W = v3.gl.canvas.width, H = v3.gl.canvas.height;
          v3.draw(0, 0, o.zoom || 1, o.lift || 0, [0, 0]);   // (the scene's own whole-body framing, straight on: the face finder needs the face this size or more)
          cv = document.createElement("canvas"); cv.width = W; cv.height = H; cv.getContext("2d").drawImage(v3.gl.canvas, 0, 0);
          faces = await SS.findFaces(cv);
          if (!faces.length) { res.push({name: s.guid, outfit: wear.outfit, error: "no face found"}); continue; }
          window.__outfitPics[s.guid] = {cv, faces};
        }
        const list = await SS.closestOutfits(cv, faces, s.sex, s.age || "Adult");
        const rank = list.findIndex(x => x[0] === wear.outfit), own = list[rank]?.[1] || "";
        if (rank < 0) { res.push({name: s.guid, outfit: wear.outfit, error: "not offered", top: list.slice(0, 2).map(x => x[1])}); continue; }   // (a uniform or costume the game hides from Create-a-Sim: photo matching never offers it)
        const srank = list.findIndex(x => own ? base(x[1]) === base(own) : x[0] === wear.outfit);
        res.push({name: s.guid, sex: s.sex, outfit: wear.outfit, oname: own, rank: rank < 0 ? null : rank + 1, srank: srank < 0 ? null : srank + 1,
                  top: list.slice(0, 5).map(x => [x[1], +x[3].toFixed(3)]), n: list.length, ...(o.keep ? {pic: cv.toDataURL("image/jpeg", 0.8)} : {})});
      } catch (e) { res.push({name: s.guid, error: String(e.message || e)}); }
    }
    SS.photoLookW = SS.photoLookLab = undefined;
    if (o.name) await post(o.name, {name: o.name, at: new Date().toISOString(), half: o.half || "", weights: o.weights, lab: o.lab, hood, sims: res.map(r => ({...r, pic: undefined}))});
    const ok = res.filter(r => r.rank);
    return {first: ok.filter(r => r.rank === 1).length, top5: ok.filter(r => r.rank <= 5).length, styleFirst: res.filter(r => r.srank === 1).length,
            styleTop5: res.filter(r => r.srank && r.srank <= 5).length, found: ok.length, of: res.length, notOffered: res.filter(r => r.error === "not offered").length,
            errors: res.filter(r => r.error && r.error !== "not offered").length, medianRank: ok.length ? ok.map(r => r.rank).sort((a, b) => a - b)[ok.length >> 1] : null, ...(o.keep ? {rows: res} : {})};
  }
  // (Phase 2, 2.5) The skin marks exam, on a labelled photo set kept outside the repo and put into the scratch
  // tracker's pictures (tools/marks_exam_prep.py): o.items [{id, marks: [{k, x, y, w, h}]}] with each label's box as
  // parts of the picture's width and height, k as the set names it. A found mark counts as right when its middle is
  // inside a real mark's box (grown by half, at least 1.5% of the face's width each way); a freckle patch counts for
  // every freckle label inside it. o.real: the label kinds that are marks to find; o.neutral: kinds that are neither
  // (acne: a found mark there is neither right nor false). Gives recall (real marks found) and false marks per photo,
  // over the photos where a face was found; o.half picks one half by the picture id.
  async function marksExam(o = {}) {
    Studio.here = true;
    await Studio.scene({});
    const SS = window.StudioScene, real = new Set(o.real || ["mole", "mole1", "mole2", "scar", "spot", "freckles", "birthmark"]), neutral = new Set(o.neutral || ["acne"]);
    SS.photoMarkSet = o.set;
    const items = (o.items || []).filter(it => !o.half || halfOf(it.id) === (o.half === "judge" ? 1 : 0)), res = [];
    try {
      for (const it of items) {
        try {
          const r = await fetch(`/api/studio/picture?id=${it.id}`);
          if (!r.ok) { res.push({id: it.id, error: "no picture"}); continue; }
          const bmp = await createImageBitmap(await r.blob()), cv = document.createElement("canvas");
          cv.width = bmp.width; cv.height = bmp.height; cv.getContext("2d").drawImage(bmp, 0, 0); bmp.close?.();
          const F = (await SS.findFaces(cv))[0];
          if (!F) { res.push({id: it.id, error: "no face found"}); continue; }
          const W = cv.width, H = cv.height, fw = Math.abs(F.L[454].x - F.L[234].x) * W, pad = 0.015 * fw;
          const found = await SS.skinMarks(cv, F.L), labels = it.marks.map(m => ({...m, X0: (m.x - m.w * 0.75) * W - pad, X1: (m.x + m.w * 0.75) * W + pad, Y0: (m.y - m.h * 0.75) * H - pad, Y1: (m.y + m.h * 0.75) * H + pad, hit: false}));
          const inBox = (x, y, l) => x >= l.X0 && x <= l.X1 && y >= l.Y0 && y <= l.Y1;
          let wrong = 0;
          for (const f of found) {
            const hits = f.k === "freckles" ? labels.filter(l => Math.hypot(l.x * W - f.x, l.y * H - f.y) <= f.rad + pad) : labels.filter(l => inBox(f.x, f.y, l));
            if (hits.some(l => real.has(l.k))) hits.filter(l => real.has(l.k)).forEach(l => { l.hit = true; });
            else if (!hits.some(l => neutral.has(l.k))) wrong++;
          }
          const want = labels.filter(l => real.has(l.k));
          res.push({id: it.id, labels: want.length, found: want.filter(l => l.hit).length, wrong, kinds: found.map(f => f.k), ...(o.keep ? {marks: found} : {})});
        } catch (e) { res.push({id: it.id, error: String(e.message || e)}); }
      }
    } finally { SS.photoMarkSet = undefined; }
    const ok = res.filter(r => !r.error), L = ok.reduce((t, r) => t + r.labels, 0), Fd = ok.reduce((t, r) => t + r.found, 0), Wr = ok.reduce((t, r) => t + r.wrong, 0);
    if (o.name) await post(o.name, {name: o.name, at: new Date().toISOString(), set: o.set || null, half: o.half || "", photos: res});
    return {photos: ok.length, of: res.length, labels: L, found: Fd, recall: L ? +(Fd / L).toFixed(3) : null, wrong: Wr, wrongPer5: ok.length ? +(5 * Wr / ok.length).toFixed(2) : null};
  }
  // (0.69, B10) The colour exam: photo Sims with known skin tone, eye and hair colours (elders' grey too) drawn by
  // Studio's face view at a few sizes and turns, under changed light (o.light: brightness 0.6-1.3 and a warm or cool
  // cast, the picture's own pixels scaled), through a JPEG, then read by the photo dialog's colour reader. Saved as
  // bench/<o.name>.json with the answers, the picks and the raw colours, for tools/studio_colours.py.
  async function colours(o) {
    Studio.here = true;
    await Studio.scene({});
    const SS = window.StudioScene, S = SS.state;
    await until(() => S.open && S.scene, "the scene");
    let seed = o.seed || 4242;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const gauss = () => Math.sqrt(-2 * Math.log(Math.max(1e-9, rnd()))) * Math.cos(2 * Math.PI * rnd());
    const hood = S.scene.hood, names = Object.keys((await (await fetch("/api/studio/photo/sliders.json")).json()).sliders || {}).filter(n => /^uumod/.test(n));
    const out = [], t0 = performance.now();
    for (let t = 0; t < (o.n || 40); t++) {
      const elder = rnd() < 0.15, sex = rnd() < 0.5 ? "m" : "f";
      const spec = {name: "", sex, fit: Object.fromEntries(names.map(n => [n, +Math.max(-1, Math.min(1, 0.25 * gauss())).toFixed(3)])), tone: 1 + Math.floor(rnd() * 4),
                    eye: ["dkbrown", "dkblue", "ltblue", "green", "gray"][Math.floor(rnd() * 5)], brow: "combed", hair: ["black", "brown", "blond", "red"][Math.floor(rnd() * 4)], v: 2};
      const got = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(hood)}${elder ? "&age=Elder" : ""}&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json();
      if (!got?.face) continue;
      const size = [512, 640, 720][t % 3], turn = rnd() < 0.5 ? [0.3 * (rnd() * 2 - 1), 0.12 * (rnd() * 2 - 1)] : null;
      const cv = (await SS.drawHead(got.face, size, {hair: true, ...(turn ? {turn} : {})})).cv;
      const light = o.light === false ? null : {b: 0.6 + 0.7 * rnd(), warm: (rnd() * 2 - 1) * 0.15};
      if (light) {   // (brighter or darker, warmer or cooler: each pixel's channels scaled, as a camera's exposure and white balance do)
        const g = cv.getContext("2d"), im = g.getImageData(0, 0, cv.width, cv.height), d = im.data, k = [light.b * (1 + light.warm), light.b, light.b * (1 - light.warm)];
        for (let i = 0; i < d.length; i += 4) { d[i] = Math.min(255, d[i] * k[0]); d[i + 1] = Math.min(255, d[i + 1] * k[1]); d[i + 2] = Math.min(255, d[i + 2] * k[2]); }
        g.putImageData(im, 0, 0);
      }
      const im = new Image(); im.src = cv.toDataURL("image/jpeg", 0.9); await im.decode();
      const c2 = document.createElement("canvas"); c2.width = im.width; c2.height = im.height; c2.getContext("2d").drawImage(im, 0, 0);
      const F = (await SS.findFaces(c2))[0];
      if (!F) { out.push({spec: {tone: spec.tone, eye: spec.eye, hair: elder ? "grey" : spec.hair, sex}, missed: true}); continue; }
      const c = await SS.photoColours(c2, F.L);
      out.push({spec: {tone: spec.tone, eye: spec.eye, hair: elder ? "grey" : spec.hair, sex}, elder, size, turn, light,
                pick: {tone: c.tone, eye: c.eye, hair: c.grey ? "grey" : c.hair}, raw: c.raw});
    }
    await post(o.name, {name: o.name, at: new Date().toISOString(), seed: o.seed || 4242, secs: Math.round((performance.now() - t0) / 1000), items: out});
    const ok = k => out.filter(x => x.pick && x.pick[k] === x.spec[k]).length / Math.max(1, out.filter(x => x.pick).length);
    return {n: out.length, missed: out.filter(x => x.missed).length, tone: ok("tone"), eye: ok("eye"), hair: ok("hair")};
  }
  // (Phase 4b) Labelled photos (o.list: [{pid: a picture kept by /api/studio/picture, who, mst, lit, pose}], such as
  // Google's Monk Skin Tone Examples) read as the photo window reads them, once per variant (o.variants: {name: {ph:
  // {StudioScene setter: value}}}), with each photo's face brightness, whole-picture brightness and eye span. Saved as
  // bench/<o.name>.json; scored by tools/studio_colours.py set.
  async function colourSet(o) {
    Studio.here = true;
    await Studio.scene({});
    await until(() => window.StudioScene.state.open && window.StudioScene.state.scene, "the scene");
    const SS = window.StudioScene, list = o.list;
    const out = [], st = window.ColourSetState = {done: 0, all: list.length, err: null};
    const lum = (px, o) => 0.299 * px[o] + 0.587 * px[o + 1] + 0.114 * px[o + 2];
    for (const p of list.slice(o.from || 0, o.to || list.length)) {
      try {
        const blob = o.blob ? await o.blob(p) : await (await fetch("/api/studio/picture?id=" + p.pid)).blob();   // (o.blob: a set kept in the page, as Studio keeps only 30 loose pictures)
        const bmp = await createImageBitmap(blob), k = Math.min(1, 1280 / Math.max(bmp.width, bmp.height)), cv = document.createElement("canvas");
        cv.width = Math.round(bmp.width * k); cv.height = Math.round(bmp.height * k); cv.getContext("2d").drawImage(bmp, 0, 0, cv.width, cv.height);
        const F = (await SS.findFaces(cv))[0];
        const rec = {pid: p.pid, who: p.who, mst: +p.mst, lit: p.lit, pose: p.pose};
        if (!F) { out.push({...rec, missed: true}); st.done++; continue; }
        const W = cv.width, H = cv.height, px = cv.getContext("2d").getImageData(0, 0, W, H).data;
        const pts = F.L.slice(0, 468);
        rec.light = +(pts.reduce((t, q) => t + lum(px, 4 * (Math.min(H - 1, Math.max(0, q.y * H | 0)) * W + Math.min(W - 1, Math.max(0, q.x * W | 0)))), 0) / pts.length).toFixed(1);
        let s = 0, n = 0; for (let i = 0; i < px.length; i += 64) { s += lum(px, i); n++; } rec.frame = +(s / n).toFixed(1);
        rec.span = +Math.hypot((F.L[263].x - F.L[33].x) * W, (F.L[263].y - F.L[33].y) * H).toFixed(1);
        rec.v = {};
        for (const [name, set] of Object.entries(o.variants)) {
          for (const [key, val] of Object.entries(set.ph || {})) SS[key] = val;
          try {
            const ref = set.ref ? set.ref(cv, F) : null;
            const c = await SS.photoColours(cv, F.L, null, ref ? {ref} : {});
            rec.v[name] = {tone: c.tone, eye: c.eye, hair: c.grey ? "grey" : c.hair, codes: c.codes, hairUsed: c.raw.hairUsed, hairGap: c.raw.hairGap, white: !!c.codes?.evened, ...(set.extra ? set.extra(c) : {})};
          } finally { for (const key of Object.keys(set.ph || {})) if (!/Table$/.test(key)) SS[key] = undefined; }
        }
        out.push(rec);
      } catch (e) { out.push({pid: p.pid, error: String(e)}); }
      st.done++;
    }
    await fetch("/api/studio/bench", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({name: o.name, data: JSON.stringify({name: o.name, at: new Date().toISOString(), items: out})})});
    st.finished = true;
    return out.length;
  }
  // (Phase 4b) The colour exam (as colours above) read under each variant: o.hard widens the light, o.side lights
  // the drawn face from a random side; a variant with ref: true is given the background's corner (grey before the
  // light) as the clicked white or grey. Saved as bench/<o.name>.json; scored by tools/studio_colours.py variants.
  async function coloursVariants(o) {
    Studio.here = true;
    await Studio.scene({});
    const SS = window.StudioScene, S = SS.state;
    await until(() => S.open && S.scene, "the scene");
    let seed = o.seed || 4242;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const gauss = () => Math.sqrt(-2 * Math.log(Math.max(1e-9, rnd()))) * Math.cos(2 * Math.PI * rnd());
    const hood = S.scene.hood, names = Object.keys((await (await fetch("/api/studio/photo/sliders.json")).json()).sliders || {}).filter(n => /^uumod/.test(n));
    const out = [], st = window.ColourSetState = {done: 0};
    for (let t = 0; t < (o.n || 40); t++) {
      const elder = rnd() < 0.15, sex = rnd() < 0.5 ? "m" : "f";
      const spec = {name: "", sex, fit: Object.fromEntries(names.map(n => [n, +Math.max(-1, Math.min(1, 0.25 * gauss())).toFixed(3)])), tone: 1 + Math.floor(rnd() * 4),
                    eye: ["dkbrown", "dkblue", "ltblue", "green", "gray"][Math.floor(rnd() * 5)], brow: "combed", hair: ["black", "brown", "blond", "red"][Math.floor(rnd() * 4)], v: 2};
      const got = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(hood)}${elder ? "&age=Elder" : ""}&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json();
      if (!got?.face) continue;
      const size = [512, 640, 720][t % 3], turn = rnd() < 0.5 ? [0.3 * (rnd() * 2 - 1), 0.12 * (rnd() * 2 - 1)] : null;
      const side = o.side ? (rnd() * 2 - 1) * 0.7 : null;
      const cv = (await SS.drawHead(got.face, size, {hair: true, ...(turn ? {turn} : {}), ...(side !== null ? {light: {dir: [side, 0.8, 0.35], key: [0.6, 0.6, 0.6], amb: [0.45, 0.45, 0.45]}} : {})})).cv;
      const light = o.hard ? {b: 0.45 + 1.05 * rnd(), warm: (rnd() * 2 - 1) * 0.3} : {b: 0.6 + 0.7 * rnd(), warm: (rnd() * 2 - 1) * 0.15};
      const g = cv.getContext("2d"), im = g.getImageData(0, 0, cv.width, cv.height), d = im.data, k = [light.b * (1 + light.warm), light.b, light.b * (1 - light.warm)];
      for (let i = 0; i < d.length; i += 4) { d[i] = Math.min(255, d[i] * k[0]); d[i + 1] = Math.min(255, d[i + 1] * k[1]); d[i + 2] = Math.min(255, d[i + 2] * k[2]); }
      g.putImageData(im, 0, 0);
      const img = new Image(); img.src = cv.toDataURL("image/jpeg", 0.9); await img.decode();
      const c2 = document.createElement("canvas"); c2.width = img.width; c2.height = img.height; c2.getContext("2d").drawImage(img, 0, 0);
      const F = (await SS.findFaces(c2))[0];
      const truth = {tone: spec.tone, eye: spec.eye, hair: elder ? "grey" : spec.hair, sex};
      if (!F) { out.push({spec: truth, missed: true}); continue; }
      const corner = (() => { const p = c2.getContext("2d").getImageData(4, 4, 12, 12).data, s = [0, 0, 0]; for (let i = 0; i < p.length; i += 4) for (let c = 0; c < 3; c++) s[c] += p[i + c]; return s.map(v => v / (p.length / 4) / 255); })();
      const rec = {spec: truth, elder, light, side, v: {}};
      for (const [name, set] of Object.entries(o.variants)) {
        for (const [key, val] of Object.entries(set.ph || {})) SS[key] = val;
        try {
          const c = await SS.photoColours(c2, F.L, null, {...(set.ref ? {ref: corner} : {}), sex, age: elder ? "Elder" : "Adult"});
          rec.v[name] = {tone: c.tone, eye: c.eye, hair: c.grey ? "grey" : c.hair, hairMid: c.raw.hairMid, hairLo: c.raw.hairLo, lit: c.raw.lit, white: !!c.raw.areas && !!c.codes?.evened};
        } finally { for (const key of Object.keys(set.ph || {})) if (!/Table$/.test(key)) SS[key] = undefined; }
      }
      out.push(rec); st.done++;
    }
    await fetch("/api/studio/bench", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({name: o.name, data: JSON.stringify({name: o.name, items: out})})});
    st.finished = true;
    return out.length;
  }
  // (0.70, B7) Make-up as Studio draws it: a plain photo Sim (o.sex, default female) at each skin tone, bare and with
  // each of the game's make-up items in turn, through a JPEG, its lip, eyelid and cheek colours read as the photo
  // dialog reads a photo's (makeupColours). Saved as bench/<o.name>.json for the suggestion's table.
  async function makeupSeen(o = {}) {
    Studio.here = true;
    await Studio.scene({});
    const SS = window.StudioScene, S = SS.state;
    await until(() => S.open && S.scene, "the scene");
    const table = await SS.makeupTable(), hood = S.scene.hood, out = [], t0 = performance.now();
    const jobs = [["", ""]].concat(...Object.entries(table).map(([k, v]) => v.items.map(i => [k, i.tex])));
    for (const tone of o.tones || [1, 2, 3, 4]) for (const [kind, tex] of jobs) {
      const spec = {name: "", sex: o.sex || "f", fit: {}, tone, eye: "dkbrown", brow: "combed", hair: "brown", v: 2, ...(kind ? {makeup: {[kind]: tex}} : {})};
      const got = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(hood)}&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json();
      if (!got?.face) { out.push({tone, kind, tex, error: got?.error || "no face"}); continue; }
      const cv = (await SS.drawHead(got.face, 512, {hair: true})).cv;
      const im = new Image(); im.src = cv.toDataURL("image/jpeg", 0.9); await im.decode();
      const c2 = document.createElement("canvas"); c2.width = im.width; c2.height = im.height; c2.getContext("2d").drawImage(im, 0, 0);
      const F = (await SS.findFaces(c2))[0];
      out.push({tone, kind, tex, seen: F ? SS.makeupColours(c2, F.L) : null});
    }
    await post(o.name || "makeup-seen", {name: o.name || "makeup-seen", at: new Date().toISOString(), sex: o.sex || "f", secs: Math.round((performance.now() - t0) / 1000), items: out});
    return {n: out.length, missed: out.filter(x => !x.seen).length};
  }
  // (0.70, B9) Facial hair as Studio draws it: a plain male photo Sim at each skin tone and hair colour, bare and
  // with each of the dialog's facial hair choices, read through a JPEG as the photo dialog reads a photo.
  async function beardSeen(o = {}) {
    Studio.here = true;
    await Studio.scene({});
    const SS = window.StudioScene, S = SS.state;
    await until(() => S.open && S.scene, "the scene");
    const hood = S.scene.hood, out = [], t0 = performance.now();
    for (const tone of o.tones || [1, 2, 3, 4]) for (const hair of o.hairs || ["black", "brown", "blond", "red", "grey"]) for (const beard of o.beards || SS.beardList.map(b => b[0])) {
      const spec = {name: "", sex: "m", fit: {}, tone, eye: "dkbrown", brow: "combed", hair: hair === "grey" ? "black" : hair, beard, v: 2};   // (grey: an elder's)
      const got = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(hood)}${hair === "grey" ? "&age=Elder" : ""}&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json();
      if (!got?.face) { out.push({tone, hair, beard, error: got?.error || "no face"}); continue; }
      const cv = (await SS.drawHead(got.face, 512, {hair: true})).cv;
      const im = new Image(); im.src = cv.toDataURL("image/jpeg", 0.9); await im.decode();
      const c2 = document.createElement("canvas"); c2.width = im.width; c2.height = im.height; c2.getContext("2d").drawImage(im, 0, 0);
      const F = (await SS.findFaces(c2))[0];
      out.push({tone, hair, beard, seen: F ? SS.makeupColours(c2, F.L) : null});
    }
    await post(o.name || "beard-seen", {name: o.name || "beard-seen", at: new Date().toISOString(), secs: Math.round((performance.now() - t0) / 1000), items: out});
    return {n: out.length, missed: out.filter(x => !x.seen).length};
  }
  // (0.67a) Training drawings for the face points model (tools\make_face_points_model.py): the face points found on
  // drawn faces, saved as bench results. o.photo: photo Sims per sex, with random sliders (spread 0.15, 0.3 or 0.45)
  // and most with one or two face templates; o.hoods: game Sims (adults and young adults) of these neighbourhoods,
  // drawn front on and at one random turn, whose stored faces give the answers. Every picture goes through a JPEG
  // first, as photos do. o.hoods picks the neighbourhoods; leave out Strangetown when the model is to be judged on the ground-truth test (its Sims are that test's).
  async function pointsData(o) {
    Studio.here = true;
    await Studio.scene({});
    const SS = window.StudioScene, S = SS.state;
    await until(() => S.open && S.scene, "the scene");
    let seed = o.seed || 99991;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const gauss = () => Math.sqrt(-2 * Math.log(Math.max(1e-9, rnd()))) * Math.cos(2 * Math.PI * rnd());
    const lm = await SS.faceModel(), hood = S.scene.hood, done = {photo: 0, game: 0};
    const pts = (L, size) => L.map(q => [+(q.x * size).toFixed(2), +(q.y * size).toFixed(2), +(q.z * size).toFixed(2)]);
    const seen = async (cv, size) => {   // (toDataURL: toBlob waits about a second in a hidden tab)
      const im = new Image(); im.src = cv.toDataURL("image/jpeg", 0.85 + 0.1 * rnd()); await im.decode();
      const c2 = document.createElement("canvas"); c2.width = im.width; c2.height = im.height; c2.getContext("2d").drawImage(im, 0, 0);
      const L = (await lm.detect(c2)).faceLandmarks?.[0];
      return L ? pts(L, size) : null;
    };
    const names = Object.keys((await (await fetch("/api/studio/photo/sliders.json")).json()).sliders || {}).filter(n => /^uumod/.test(n));
    const TPL = ["Heart", "Cara", "Caus", "Cban", "Ccel", "Ceth", "Cind", "Cino", "Cmas", "Cmay", "Cmed", "Cper", "Cpla", "Cpol", "Csla", "Cteu", "Eafr", "Easi", "Ecer", "Eeas", "Eelf", "Eeng", "Emed", "Erus", "Este", "Etge"];
    for (const sex of o.photo ? ["m", "f"] : []) {
      const map = await SS.headMap(sex);
      await post(`${o.name}-ref-${sex}`, {name: `${o.name}-ref-${sex}`, sex, L: map.L, size: 512});
      let buf = [], part = 0;
      for (let t = 0; t < o.photo; t++) {
        const sd = [0.15, 0.3, 0.45][t % 3], fit = Object.fromEntries(names.map(n => [n, +Math.max(-1, Math.min(1, sd * gauss())).toFixed(3)]));
        const u = rnd();
        if (u < 0.6) fit[TPL[Math.floor(rnd() * TPL.length)]] = +(0.4 + 0.6 * rnd()).toFixed(3);
        else if (u < 0.85) { const a = 0.3 + 0.7 * rnd(); fit[TPL[Math.floor(rnd() * TPL.length)]] = +(a * rnd()).toFixed(3); const b = TPL[Math.floor(rnd() * TPL.length)]; fit[b] = +Math.min(1, (fit[b] || 0) + a * rnd()).toFixed(3); }
        const spec = {name: "", sex, fit, tone: 1 + Math.floor(rnd() * 4), eye: ["dkbrown", "dkblue", "ltblue", "green", "gray"][Math.floor(rnd() * 5)],
                      brow: ["combed", "bushy", "tweased"][Math.floor(rnd() * 3)], hair: ["black", "brown", "blond", "red", "grey"][Math.floor(rnd() * 5)], v: 2};
        const f = (await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(hood)}&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json()).face;
        if (!f) continue;
        const size = [512, 640, 720][t % 3], turn = rnd() < 0.5 ? [0.3 * (rnd() * 2 - 1), 0.15 * (rnd() * 2 - 1)] : null;
        const L = await seen((await SS.drawHead(f, size, {hair: rnd() < 0.7, ...(turn ? {turn} : {})})).cv, size);
        if (!L) continue;
        buf.push({fit, size, turn, L}); done.photo++;
        if (buf.length >= 25) { await post(`${o.name}-photo-${sex}-${part}`, {name: `${o.name}-photo-${sex}-${part++}`, sex, items: buf}); buf = []; }
      }
      if (buf.length) await post(`${o.name}-photo-${sex}-${part}`, {name: `${o.name}-photo-${sex}-${part++}`, sex, items: buf});
    }
    for (const hd of o.hoods || []) {
      const r = await (await fetch(`/api/hood/${encodeURIComponent(hd)}`)).json();
      const sims = (r.sims || []).filter(s => (s.age === "Adult" || s.age === "Young Adult") && /^[0-9a-f]{8}$/.test(s.guid));
      let buf = [], part = 0;
      for (const s of sims) {
        const got = await (await fetch(`/api/face3d/${encodeURIComponent(hd)}/${s.guid}.json`)).json().catch(() => null);
        if (!got?.face) continue;
        for (const k of [0, 1]) {
          const turn = k ? [0.3 * (rnd() * 2 - 1), 0.15 * (rnd() * 2 - 1)] : null, size = [512, 640, 720][Math.floor(rnd() * 3)];
          try {
            const L = await seen((await SS.drawHead(got.face, size, {hair: true, ...(turn ? {turn} : {})})).cv, size);
            if (L) { buf.push({hood: hd, guid: s.guid, sex: s.gender === "Male" ? "m" : "f", size, turn, L}); done.game++; }
          } catch (e) { /* (a Sim the face view can't draw) */ }
        }
        if (buf.length >= 25) { const nm = `${o.name}-game-${hd.replace(/\W/g, "").toLowerCase()}-${part++}`; await post(nm, {name: nm, items: buf}); buf = []; }
      }
      if (buf.length) { const nm = `${o.name}-game-${hd.replace(/\W/g, "").toLowerCase()}-${part++}`; await post(nm, {name: nm, items: buf}); }
    }
    return done;
  }
  // (0.61) the hands and face on one clip, with each set of looks in o.variants ({name, handTries, faceTries}, as
  // detailPass takes them), on the same track; saved as bench/<o.name>.json for tools/studio_details.py
  async function details(o) {
    Studio.here = true;
    await post("check", {at: Date.now()});
    const r = await StudioScene.captureBench(o.video, 0, o.from, o.dur, {cuts: o.cuts || [], ...(o.pins ? {pins: o.pins} : {}), detailVariants: o.variants});
    const round = x => Array.isArray(x) ? x.map(round) : x && typeof x === "object" ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, round(v)])) : typeof x === "number" ? Math.round(x * 1000) / 1000 : x;
    const out = {name: o.name, at: new Date().toISOString(), opts: {...o, video: String(o.video).slice(0, 80)}, frames: r.frames, seen: r.seen, fps: 15,
                 track: round(r.variants[0].track), variants: r.variants.map(v => ({name: v.name, secs: v.secs, raw: round(v.raw)}))};
    await post(o.name, out);
    return r.variants.map(v => ({name: v.name, secs: Math.round(v.secs), hands: ["l", "r"].map(sd => v.raw.filter(x => x[sd]).length / v.raw.length), face: v.raw.filter(x => x.face).length / v.raw.length}));
  }
  // (3D plan B, R9) The portrait pose test: which of the game's "UI poses" (a-uipose-f01..f08 and m01..m08; c- for
  // children, p- for toddlers) a saved portrait was taken in. Each Sim (o.sims: [{guid, age}] of the scene's
  // neighbourhood, or o.count of the drawable ones with a saved portrait) is drawn in Scene in Standing and each of
  // the 8 photo poses, through the portrait camera (3.387 m in front, 8.5 degrees top to bottom, level with the
  // middle of the resting face, 5 mm above it: face3d's PORTRAIT_FOV and PORTRAIT_LIFT), as 256 x 256; the
  // outline is laid on the portrait's own cut-out (its ALFA segment) and the overlap (shared over either) kept at
  // the best shift within o.shift px (6, as H2 searched). Returns and posts each Sim's overlaps and shifts.
  async function portraitMask(hood, guid, age) {
    const cv = await gamePortrait(hood, guid, age, 256);
    if (!cv) return null;
    const got = await fetch(`/api/face/${encodeURIComponent(hood)}/${guid}/${encodeURIComponent(age)}.jpg`), buf = new Uint8Array(await got.arrayBuffer());
    let i = 2, A = null;
    while (i + 4 <= buf.length && buf[i] === 0xFF && buf[i + 1] !== 0xDA) {
      const L = buf[i + 2] * 256 + buf[i + 3];
      if (buf[i + 1] === 0xE0 && String.fromCharCode(...buf.subarray(i + 4, i + 8)) === "ALFA") {
        const src = buf.subarray(i + 8, i + 2 + L), out = [];
        for (let k = 0; k < src.length;) { const c = src[k++]; if (c < 128) { out.push(...src.subarray(k, k + c + 1)); k += c + 1; } else { const v = src[k++]; for (let j = 0; j < 257 - c; j++) out.push(v); } }
        A = out;
      }
      i += 2 + L;
    }
    if (!A || A.length !== 256 * 256) return null;
    const bmp = await createImageBitmap(new Blob([buf], {type: "image/jpeg"})), c = document.createElement("canvas"); c.width = c.height = 256;
    const g = c.getContext("2d"); g.drawImage(bmp, 0, 0, 256, 256);
    const mask = Uint8Array.from(A, v => v > 127 ? 1 : 0);
    mask.rgb = g.getImageData(0, 0, 256, 256).data;   // (the picture itself, for the colour gap)
    return mask;
  }
  // the median colour gap (of 255, the three channels' mean) where both outlines are solid, a drawn at dx, dy
  function colourGap(a, ra, b, rb, dx, dy) {
    const gaps = [];
    for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) {
      const sx = x - dx, sy = y - dy;
      if (sx < 0 || sy < 0 || sx > 255 || sy > 255 || !b[y * 256 + x] || !a[sy * 256 + sx]) continue;
      const i = 4 * (y * 256 + x), j = 4 * (sy * 256 + sx);
      gaps.push((Math.abs(rb[i] - ra[j]) + Math.abs(rb[i + 1] - ra[j + 1]) + Math.abs(rb[i + 2] - ra[j + 2])) / 3);
    }
    gaps.sort((p, q) => p - q);
    return gaps.length ? +gaps[gaps.length >> 1].toFixed(1) : null;
  }
  function overlap(a, b, shift) {   // (a drawn at dx, dy laid on b: the best shared-over-either within shift px)
    let best = {iou: -1, dx: 0, dy: 0};
    for (let dy = -shift; dy <= shift; dy++) for (let dx = -shift; dx <= shift; dx++) {
      let both = 0, either = 0;
      for (let y = 0; y < 256; y++) {
        const sy = y - dy;
        for (let x = 0; x < 256; x++) {
          const sx = x - dx, p = sx >= 0 && sy >= 0 && sx < 256 && sy < 256 ? a[sy * 256 + sx] : 0, q = b[y * 256 + x];
          both += p & q; either += p | q;
        }
      }
      const iou = either ? both / either : 0;
      if (iou > best.iou) best = {iou, dx, dy};
    }
    return {iou: +best.iou.toFixed(4), dx: best.dx, dy: best.dy};
  }
  async function portraitPoses(o = {}) {
    Studio.here = true;
    await Studio.scene({});
    const S = window.StudioScene.state, M = window.S3, shift = o.shift ?? 6;
    await until(() => S.open && S.scene && S.view, "the scene");
    const hood = S.scene.hood, out = [], poses = ["stand", ...[1, 2, 3, 4, 5, 6, 7, 8].map(k => "photo" + k)];
    const pool = o.sims || data.sims.filter(s => !s.dead && !s.gone && !s.species && ["Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"].includes(s.age))
      .map(s => ({guid: s.guid, age: s.age}));
    for (const s of pool) {
      if (o.count && out.filter(r => !r.error).length >= o.count) break;
      const age = s.age === "Young Adult" ? "Adult" : s.age, mask = await portraitMask(hood, s.guid, age);
      if (!mask) { if (o.sims) out.push({guid: s.guid, age, error: "no saved portrait"}); continue; }
      const sim = data.sims.find(x => x.guid === s.guid), row = {guid: s.guid, age, sex: sim?.gender, asp: sim?.aspiration || "", name: sim ? `${sim.first} ${sim.last || ""}`.trim() : s.guid, poses: {}};
      let aim = null;
      try {
        for (const k of poses) {
          const doc = StudioScene.blank();
          doc.sims = [{guid: s.guid, name: "", stance: k === "stand" ? "" : k, with: "", expr: "", hands: "", seat: null, place: {x: 0, y: 0, turn: 0}, pose: null, hidden: false, locked: false}];
          doc.backdrop = "dark"; doc.noshadows = true;
          if (!await StudioScene.openDoc(doc)) throw new Error("the scene didn't open");
          await until(() => S.actors[0] && !S.actors[0].busy && (S.actors[0].sk || S.actors[0].err), "the Sim drawn", 180000);
          const a = S.actors[0];
          if (a.err) throw new Error(a.err);
          if (k !== "stand" && !a.stage?.stances?.includes(k)) { row.poses[k] = null; continue; }
          await sleep(250);   // (the last textures)
          // (the camera stays where Standing put it, as the game's rig camera doesn't follow the pose: aimed at the
          // middle of the face, found from the head bone as Scene places it (a teen's or a stooped elder's face mesh
          // isn't where the skeleton draws it), the face's middle sitting 4.4 cm in front of the head joint and
          // 6.0 cm above it on an adult's bind pose, and 5 mm above that)
          if (k === "stand") { const h = M.world(a.sk)[a.sk.at.head].t; aim = [h[0], h[1] + 0.044, h[2] + 0.060 + 0.005]; }
          const v3 = S.view, t = v3.placed(aim, a.slot), cv = v3.gl.canvas;
          // (a square of the view's shorter side, 8.5 degrees top to bottom: NDC y = q.z * s * (W / H) / depth)
          const W = cv.width, H = cv.height, side = Math.min(W, H), zoom = side / (Math.tan(4.25 * M.deg) * W) / v3.frame.s;
          v3.lens(3.3868);
          v3.draw(0, 0, zoom, t[2] - v3.frame.cz, [t[0] - v3.frame.cx, t[1]]);
          const c2 = document.createElement("canvas"); c2.width = c2.height = 256;
          const g = c2.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(cv, (W - side) / 2, (H - side) / 2, side, side, 0, 0, 256, 256);
          const D = g.getImageData(0, 0, 256, 256).data, bg = [D[0], D[1], D[2]], drawn = new Uint8Array(256 * 256);
          for (let p = 0; p < drawn.length; p++) drawn[p] = Math.abs(D[4 * p] - bg[0]) + Math.abs(D[4 * p + 1] - bg[1]) + Math.abs(D[4 * p + 2] - bg[2]) > 18 ? 1 : 0;
          row.poses[k] = overlap(drawn, mask, shift);
          row.poses[k].gap = colourGap(drawn, D, mask, mask.rgb, row.poses[k].dx, row.poses[k].dy);
          if (o.mirror) {   // (the same picture turned round, in case the game stores its portraits mirrored)
            const fm = new Uint8Array(drawn.length), fD = new Uint8ClampedArray(D.length);
            for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) { const p = y * 256 + x, q = y * 256 + 255 - x; fm[p] = drawn[q]; for (let c = 0; c < 4; c++) fD[4 * p + c] = D[4 * q + c]; }
            const m = overlap(fm, mask, shift);
            row.poses[k].mirror = {...m, gap: colourGap(fm, fD, mask, mask.rgb, m.dx, m.dy)};
          }
          if (o.keep) (row.pics ||= {})[k] = c2.toDataURL("image/jpeg", 0.85);
        }
        const ranked = Object.entries(row.poses).filter(([, r]) => r).sort((p, q) => q[1].iou - p[1].iou);
        row.best = ranked[0]?.[0]; row.margin = ranked[1] ? +(ranked[0][1].iou - ranked[1][1].iou).toFixed(4) : null;
        const byGap = Object.entries(row.poses).filter(([, r]) => r && r.gap !== null).sort((p, q) => p[1].gap - q[1].gap);
        row.bestGap = byGap[0]?.[0]; row.gapMargin = byGap[1] ? +(byGap[1][1].gap - byGap[0][1].gap).toFixed(1) : null;
      } catch (e) { row.error = String(e.message || e); }
      out.push(row);
      if (o.log) console.log(row.name, row.best, row.margin);
    }
    if (o.name) try { await post(o.name, {name: o.name, at: new Date().toISOString(), hood, shift, sims: out.map(r => ({...r, pics: undefined}))}); } catch (e) { console.warn(e.message); }
    return out;
  }
  return {run, scene, frames, sheet, compare, wobble, soak, shots, same, golden, faceGap, details, photos, truth, hairs, outfitsExam, marksExam, halfOf, pointsData, colours, colourSet, coloursVariants, makeupSeen, beardSeen, exprExam, portraitPoses, portraitMask};
})();
