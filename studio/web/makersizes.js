/* Make for the game: furniture from sizes, drawn in 3D and wearing its finishes (8.61, plan 277; studio/madeshapes.py). Loaded by maker.js with
   the form. The boxes are the server's own (tables/shape), so this is the shape the game will have; a finish repeats every metre, as the
   made mesh has it. Seen straight on (no perspective), so a flat face's picture is a plain slant of it and a 2D canvas is enough. */
"use strict";
(() => {
  if (window.StudioSizes) return;
  const canvasOf = (w, h) => Object.assign(document.createElement("canvas"), {width: w, height: h});
  const pics = new Map();   // (a finish's picture, by its texture's name or the photo's address)
  async function picture(id, photo) {
    const key = photo || id;
    if (!key) return null;
    if (!pics.has(key)) {
      let cv = null;
      if (photo) {
        const im = new Image();
        im.src = photo;
        try { await im.decode(); cv = canvasOf(im.naturalWidth, im.naturalHeight); cv.getContext("2d").drawImage(im, 0, 0); } catch { cv = null; }
      } else {
        const t = await f3dTex(id);
        if (t) { cv = canvasOf(t.w, t.h); cv.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(t.rgba), t.w, t.h), 0, 0); }
      }
      if (!cv) return null;
      if (pics.size > 24) pics.delete(pics.keys().next().value);
      pics.set(key, cv);
    }
    return pics.get(key);
  }
  function swatch(cv, pic) {
    if (!cv) return;
    const g = cv.getContext("2d");
    g.clearRect(0, 0, cv.width, cv.height);
    if (pic) g.drawImage(pic, 0, 0, cv.width, cv.height);
  }
  // (2300) a bedding picture's cover, averaged: its left two thirds, under the turned-back sheet. Drawn 1 pixel big it gave one spot's colour.
  function coverColour(pic) {
    const w = Math.floor(pic.width * 0.66), y = Math.floor(pic.height * 0.16), d = pic.getContext("2d").getImageData(0, y, w, pic.height - y).data, sum = [0, 0, 0];
    for (let i = 0; i < d.length; i += 4) for (let j = 0; j < 3; j++) sum[j] += d[i + j];
    return `rgb(${sum.map(v => Math.round(v * 4 / d.length)).join()})`;
  }
  // furthest first: of two boxes with a gap between them on some side, the one on the viewer's side of the gap is drawn later; where two
  // gaps say opposite things, neither can hide the other, and saying either would only tie the rest in a knot (28 Dec 2026)
  function ordered(boxes, see) {
    const behind = (a, b) => {
      let said = null;
      for (const k of [2, 0, 1]) {
        if (Math.abs(see[k]) < 1e-6) continue;
        const now = a[1 + k + 3] <= b[1 + k] + 1e-6 ? see[k] > 0 : b[1 + k + 3] <= a[1 + k] + 1e-6 ? see[k] < 0 : null;
        if (now !== null && said !== null && now !== said) return null;
        said ??= now;
      }
      return said;
    };
    const left = [...boxes], out = [];
    while (left.length) {
      const at = left.findIndex(b => left.every(a => a === b || behind(a, b) !== true));
      out.push(...left.splice(Math.max(0, at), 1));
    }
    return out;
  }
  // got: the server's {boxes, tiles, middle}; look: {top, frame} pictures or null, photo: {top, frame} which are the player's own; yaw in radians, 0 from where a Sim comes to it
  function draw(cv, got, look, yaw, ink) {
    const g = cv.getContext("2d"), W = cv.width, H = cv.height, tilt = 0.42, ct = Math.cos(tilt), st = Math.sin(tilt), ca = Math.cos(yaw), sa = Math.sin(yaw);
    const deep = got.deep || 1, mid = (got.tiles - 1) / 2, far = (deep - 1) / 2, high = Math.max(...got.boxes.map(b => b[6])), wide = Math.hypot(got.tiles, deep);
    const s = Math.min((W - 16) / wide, (H - 16) / (high * ct + wide * st)), oy = H / 2 + high * ct * s / 2;
    const at = ([x, v, z]) => { const u = x - mid, y = v - far; return [W / 2 - (u * ca - y * sa) * s, oy - (z * ct - (u * sa + y * ca) * st) * s]; };
    const see = [sa * ct, ca * ct, st];
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H);
    const fill = {};
    for (const part of ["top", "frame"]) { const p = look?.[part]; fill[part] = p ? {pic: p, pat: g.createPattern(p, "repeat")} : null; }
    for (const b of ordered(got.boxes, see)) {
      const lo = b.slice(1, 4), hi = b.slice(4, 7);
      for (let k = 0; k < 3; k++) {
        if (Math.abs(see[k]) < 1e-6) continue;
        const i = k === 0 ? 1 : 0, j = k === 2 ? 1 : 2, on = see[k] > 0 ? hi[k] : lo[k];
        const p = (a, c) => { const v = [0, 0, 0]; v[k] = on; v[i] = a; v[j] = c; return at(v); };
        const o = p(lo[i], lo[j]), a = p(hi[i], lo[j]), c = p(hi[i], hi[j]), d = p(lo[i], hi[j]), f = fill[b[0]];
        g.beginPath(); g.moveTo(...o); g.lineTo(...a); g.lineTo(...c); g.lineTo(...d); g.closePath();
        if (f) {   // (the picture's own pixels to the face: a metre each way is the whole picture, laid on as measured._box lays it (2305), a photo
          // with its middle on the piece's, as measured.photos_centred moves it (2322))
          const r = k === 2 || (k === 1) === see[k] > 0 ? -1 : 1, t = k === 2 ? -1 : 1, own = look.photo?.[b[0]], x = own ? got.middle[i] - r / 2 : 0, y = own ? got.middle[j] - t / 2 : 0;
          const z0 = p(x, y), z1 = p(x + r, y), z2 = p(x, y + t);
          f.pat.setTransform(new DOMMatrix([(z1[0] - z0[0]) / f.pic.width, (z1[1] - z0[1]) / f.pic.width, (z0[0] - z2[0]) / f.pic.height, (z0[1] - z2[1]) / f.pic.height, z0[0], z0[1]]));
          g.fillStyle = f.pat;
        } else g.fillStyle = b[0] === "top" ? "#c9b79c" : b[0] === "frame" ? "#a08a6c" : look?.shade || "#e8e4da";
        g.fill();
        g.fillStyle = `rgba(0,0,0,${k === 2 ? 0 : k === 1 ? 0.18 : 0.34})`; g.fill();
        g.strokeStyle = ink; g.globalAlpha = 0.35; g.lineWidth = 0.7; g.stroke(); g.globalAlpha = 1;
      }
    }
  }
  // T: the form's own state, which keeps what's shown and how far it's turned; still(): it's still the newest answer
  async function show(root, T, got, still) {
    const look = {photo: {}};
    for (const p of ["top", "frame"]) { look.photo[p] = T[p + "_finish"] === "photo"; look[p] = await picture(got.looks?.[p], look.photo[p] ? T[p + "_picture"] : ""); }
    const cv = root.querySelector("#mkTb3d");
    if (!cv || !still()) return;
    for (const p of ["top", "frame"]) swatch(root.querySelector(`[data-look="${p}_finish"]`), look[p]);
    if (got.looks?.bedding) {   // (a bed's bedding is the game's own, its picture made for its own mesh: drawn here as its colour alone)
      const pic = await picture(got.looks.bedding, "");
      if (!still()) return;
      swatch(root.querySelector('[data-look="bedding"]'), pic);
      if (pic) look.shade = coverColour(pic);
    }
    const turn = by => {
      T.yaw = (T.yaw ?? 0.6) + by;
      if (got.error) cv.getContext("2d").clearRect(0, 0, cv.width, cv.height);
      else draw(cv, got, look, T.yaw, getComputedStyle(root).getPropertyValue("--ink").trim() || "#222");
    };
    let x = null;   // (turned by dragging, or with the arrow keys)
    cv.onpointerdown = e => { x = e.clientX; cv.setPointerCapture?.(e.pointerId); };
    cv.onpointermove = e => { if (x !== null) { turn((e.clientX - x) * 0.01); x = e.clientX; } };
    cv.onpointerup = cv.onpointercancel = () => { x = null; };
    cv.onkeydown = e => { if (/^Arrow(Left|Right)$/.test(e.key)) { e.preventDefault(); turn(e.key === "ArrowLeft" ? -0.15 : 0.15); } };
    turn(0);
  }
  window.StudioSizes = {show, picture, swatch, draw, ordered, coverColour};
})();
