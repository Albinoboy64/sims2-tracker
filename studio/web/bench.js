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
  return {run, scene, frames, sheet, compare, wobble, soak, shots, same};
})();
