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
    StudioScene.photoDialog();
    await until(() => document.querySelector("#scPhIn"), "the photo dialog");
    const box = document.querySelector("#scDialog");
    box.querySelector("#scPhSex").value = o.sex;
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
  async function photos(o) {
    Studio.here = true;
    await post("check", {at: Date.now()});
    const ready = async () => { try { const r = await (await fetch("/api/face3d/status")).json(); return r.state === "ready"; } catch { return false; } };
    for (let k = 0; !(await ready()); k++) { if (k > 400) throw new Error("the game's 3D files weren't read within ten minutes"); await sleep(1500); }
    await Studio.scene({});
    const S = window.StudioScene.state;
    await until(() => S.open && S.scene, "the scene");
    const was = StudioScene.photoRounds, wasTries = StudioScene.photoTries, res = [];   // (undefined: the page's own default)
    StudioScene.photoRounds = o.rounds || 0; StudioScene.photoTries = o.tries || 0; StudioScene.photoLimit = o.limit; StudioScene.photoTemplates = o.templates; StudioScene.photoScore = o.score; StudioScene.photoSmile = o.smile; StudioScene.photoSeed = o.seed;
    try {
      for (const p of o.list) {
        const t = performance.now();
        StudioScene.photoDialog();
        await until(() => document.querySelector("#scPhIn"), "the photo dialog");
        const box = document.querySelector("#scDialog");
        box.querySelector("#scPhSex").value = p.sex;
        const blob = await (await fetch(p.photo)).blob(), dt = new DataTransfer();
        dt.items.add(new File([blob], p.name + ".jpg", {type: blob.type || "image/jpeg"}));
        const fin = box.querySelector("#scPhIn"); fin.files = dt.files; fin.dispatchEvent(new Event("change"));
        const prog = () => box.querySelector("#scPhProg")?.textContent || "";
        await until(() => box.querySelector("#scPhSave") || /^Couldn't/.test(prog()), "the face to be fitted", 600000);
        if (!box.querySelector("#scPhSave")) { res.push({name: p.name, error: prog()}); StudioScene.closeDialog(); continue; }
        const secs = (performance.now() - t) / 1000;
        await sleep(1500);   // (the fitted face drawn)
        const val = id => box.querySelector(id)?.selectedOptions?.[0]?.textContent || box.querySelector(id)?.value || "";
        const photoCv = box.querySelector("#scPhPhoto"), simCv = box.querySelector("#scPhSim");
        const P = (await StudioScene.findFaces(photoCv))[0], Q = (await StudioScene.findFaces(simCv))[0];
        const fit = {};
        box.querySelectorAll("[data-ph-slider]").forEach(i => { if (+i.value) fit[i.dataset.phSlider] = +i.value / 100; });
        res.push({name: p.name, secs, photo: {tone: val("#scPhTone"), eye: val("#scPhEye"), hair: val("#scPhHair"), photoPic: await jpeg(photoCv), simPic: await jpeg(simCv),
                  faceGap: P && Q ? +faceGap(Q.L, P.L, simCv.width, simCv.height, photoCv.width, photoCv.height).toFixed(4) : null,
                  colours: await rawColours(blob)}, fit});
        StudioScene.closeDialog();
      }
    } finally { StudioScene.photoRounds = was; StudioScene.photoTries = wasTries; StudioScene.photoLimit = undefined; StudioScene.photoTemplates = undefined; StudioScene.photoScore = undefined; StudioScene.photoSmile = undefined; StudioScene.photoSeed = undefined; }
    await post(o.name, {name: o.name, at: new Date().toISOString(), rounds: o.rounds || 0, tries: o.tries || 0, limit: o.limit, templates: o.templates, score: o.score, smile: o.smile, prior: o.prior, seed: o.seed, photos: res});
    return res.map(r => ({name: r.name, gap: r.photo?.faceGap, secs: r.secs && +r.secs.toFixed(1), error: r.error}));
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
  return {run, scene, frames, sheet, compare, wobble, soak, shots, same, golden, faceGap, details, photos};
})();
