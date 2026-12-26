/* Make for the game: a short video of the player's own in one of the game's paintings (8.47; studio/movingpicture.py). Opened by maker.js
   for a painting's picture, with the maker's helpers as K. The video is read here, never sent: only the frames chosen, small, on one sheet. */
"use strict";
(() => {
  if (window.StudioMoving) return;
  const SIDE = 1024, LONGEST = 16;
  let K = null, raf = 0;
  const canvasOf = (w, h) => Object.assign(document.createElement("canvas"), {width: w, height: h});
  // (the sheets a picture w by h can have, as movingpicture.grids)
  function grids(w, h) {
    const out = [];
    for (const a of [1, 2, 4, 8, 16]) for (const d of [1, 2, 4, 8, 16]) if (a * d >= 4 && a * d <= 64 && a * w === d * h && Math.min(SIDE / a, SIDE / d) >= 64) out.push([a, d]);
    return out.sort((p, q) => p[0] * p[1] - q[0] * q[1]);
  }
  const say = n => `${n} pictures`;
  function html(k) {
    K = k;
    const V = K.M.moving;
    if (!V) return `<label class="btn small mk-file" title="A few seconds of it, silent, over and over">Your own video…<input type="file" id="mkMovFile" accept="video/mp4, video/webm, .mp4, .webm, .mov, .m4v, .avi, .wmv, .mkv" hidden></label>`;
    const G = grids(...K.M.plan.textures[V.part].size), most = Math.min(LONGEST, V.dur);
    return `<div class="mk-sect">Your video</div>` + (V.err ? K.errP(V.err) : "")
      + `<canvas id="mkMovSeen" width="200" height="${Math.round(200 * V.shape)}" aria-label="The painting's picture, moving"></canvas>`
      + `<label class="sc-field"><span>Starts at</span><input type="range" id="mkMovFrom" min="0" max="${Math.max(0, V.dur - 1).toFixed(1)}" step="0.1" value="${V.from}" data-reset="0" data-unit=" s"></label>`
      + `<label class="sc-field"><span>Length</span><input type="range" id="mkMovSecs" min="1" max="${Math.max(1, most).toFixed(1)}" step="0.5" value="${V.secs}" data-reset="4" data-unit=" s"></label>`
      + `<label class="sc-field"><span>Sharp or smooth</span><select id="mkMovGrid">${G.map((g, i) => `<option value="${i}"${i === V.grid ? " selected" : ""}>${say(g[0] * g[1])}${i === 0 && G.length > 1 ? ", sharpest" : i === G.length - 1 && G.length > 1 ? ", smoothest" : ""}</option>`).join("")}</select></label>`
      + `<p class="hint">${V.busy ? "Reading the video…" : `${say(G[V.grid][0] * G[V.grid][1])} over ${V.secs} seconds, then again. The game plays no sound with it.`}</p>`
      + `<button type="button" class="btn small" id="mkMovOff">Take the video off</button>`;
  }
  async function open(file, k) {
    K = k;
    const M = K.M, url = URL.createObjectURL(file), v = document.createElement("video");
    v.muted = true; v.preload = "auto"; v.playsInline = true; v.src = url;
    const ok = await new Promise(done => { v.onloadeddata = () => done(!!v.videoWidth); v.onerror = () => done(false); setTimeout(() => done(!!v.videoWidth), 15000); });
    if (ok && v.duration === Infinity)   // (a WebM recorded live doesn't say how long it is: a seek to the end tells)
      await new Promise(done => { const t = setTimeout(done, 15000); v.ondurationchange = () => { if (Number.isFinite(v.duration)) { clearTimeout(t); done(); } }; v.currentTime = 1e7; });
    if (!ok || !Number.isFinite(v.duration) || v.duration < 0.5) {
      URL.revokeObjectURL(url);
      const g = window.StudioConvert?.could(file) && !file.converted ? await window.StudioConvert.offer(file, `${file.name} can't be used as it is.`) : null;
      if (g) { g.converted = true; return open(g, k); }
      return K.toast("Couldn't use that video: this window can't read it. Try another.", true);
    }
    const part = M.plan.painting.part, G = grids(...M.plan.textures[part].size), b = M.plan.painting.box, [w, h] = M.plan.textures[part].size;
    if (!G.length) URL.revokeObjectURL(url);
    if (!G.length) return K.toast("Couldn't use a video there: this painting is an odd shape for one. Try another painting.", true);
    const box = [(b[2] - b[0]) * w, (b[3] - b[1]) * h], side = M.plan.painting.turn % 180 ? [box[1], box[0]] : box;   // (its picture as it hangs)
    M.moving = {v, url, name: file.name, dur: v.duration, from: 0, secs: Math.min(4, Math.floor(v.duration * 2) / 2 || 1), grid: Math.min(1, G.length - 1), part, shape: side[1] / side[0], side, sheet: null, frames: [], busy: false, err: "", n: 0};
    await read();
  }
  // the frames, each the way up it hangs, then the sheet with each laid where the painting's picture is
  async function read() {
    const M = K.M, V = M.moving, n = ++V.n, G = grids(...M.plan.textures[V.part].size)[V.grid], count = G[0] * G[1], cw = SIDE / G[0], ch = SIDE / G[1];
    V.busy = true; V.err = ""; K.tools();
    const pt = M.plan.painting, b = pt.box, bw = (b[2] - b[0]) * cw, bh = (b[3] - b[1]) * ch, side = pt.turn % 180 ? [bh, bw] : [bw, bh];
    const frames = [], secs = Math.min(V.secs, Math.max(0.5, V.dur - V.from));
    try {
      for (let i = 0; i < count; i++) {
        const t = Math.min(V.dur - 0.05, V.from + secs * i / count);
        await new Promise((done, no) => { const to = setTimeout(() => no(new Error("it stopped answering")), 8000); V.v.onseeked = () => { clearTimeout(to); done(); }; V.v.currentTime = t; });
        if (n !== V.n || M.moving !== V || !M.open) return;
        const f = canvasOf(Math.max(1, Math.round(side[0])), Math.max(1, Math.round(side[1]))), s = Math.max(f.width / V.v.videoWidth, f.height / V.v.videoHeight);
        f.getContext("2d").drawImage(V.v, (f.width - V.v.videoWidth * s) / 2, (f.height - V.v.videoHeight * s) / 2, V.v.videoWidth * s, V.v.videoHeight * s);
        frames.push(f);
      }
    } catch (e) { V.busy = false; V.err = `Couldn't read the video: ${stopped(K.why(e))} Try another part of it.`; return K.tools(); }
    const sheet = canvasOf(SIDE, SIDE), g = sheet.getContext("2d");
    frames.forEach((f, i) => {
      g.save();
      g.translate((i % G[0] + b[0]) * cw + bw / 2, (Math.floor(i / G[0]) + b[1]) * ch + bh / 2);
      g.beginPath(); g.rect(-bw / 2, -bh / 2, bw, bh); g.clip();
      g.rotate(pt.turn * Math.PI / 180); if (pt.mirror) g.scale(-1, 1);
      g.drawImage(f, -side[0] / 2, -side[1] / 2, side[0], side[1]);
      g.restore();
    });
    const im = g.getImageData(0, 0, SIDE, SIDE), px = im.data;   // (to the colours the game's pictures keep, so the sheet is quick to send)
    for (let i = 0; i < px.length; i += 4) { px[i] &= 0xf8; px[i + 1] &= 0xfc; px[i + 2] &= 0xf8; }
    g.putImageData(im, 0, 0);
    Object.assign(V, {frames, sheet, busy: false, fps: Math.max(2, Math.min(15, Math.round(100 * count / secs) / 100)), size: G});
    M.dirty = true; M.check = null;
    K.first(frames[0]);   // (its first picture in the maker's own view)
    K.tools(); play();
  }
  function play() {
    cancelAnimationFrame(raf);
    const tick = now => {
      const V = K?.M.moving, cv = V && K.$m("#mkMovSeen");
      if (!cv || !K.M.open) return;
      if (V.frames.length) { const f = V.frames[Math.floor(now / 1000 * (V.fps || 8)) % V.frames.length]; cv.getContext("2d").drawImage(f, 0, 0, cv.width, cv.height); }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  }
  const drop = () => { const V = K?.M.moving; if (V) { V.n++; V.v.removeAttribute("src"); URL.revokeObjectURL(V.url); K.M.moving = null; } };
  function change(t) {   // (one of its own controls changed: true when it was)
    const V = K?.M.moving;
    if (!V) return false;
    if (t.id === "mkMovFrom") V.from = +t.value; else if (t.id === "mkMovSecs") V.secs = +t.value; else if (t.id === "mkMovGrid") V.grid = +t.value; else return false;
    read(); return true;
  }
  const out = M => M.moving?.sheet ? {moving: {part: M.moving.part, across: M.moving.size[0], down: M.moving.size[1], fps: M.moving.fps, sheet: M.moving.sheet.toDataURL("image/png")}} : {};
  window.StudioMoving = {html, open, change, drop, out, play, grids};
})();
