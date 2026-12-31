  // ---- (P1, 30 Dec 2026) The closest clothes to a photo by their shape, their colour left out: the top half, the legs and the whole person
  // in grey, and a grey drawing of each outfit on the plain figure, compared by SigLIP 2's picture half as hairstyles are (hair_match.js; only
  // when it's on this PC), with how much of the arms and legs is covered. A top is compared with the bottom nearest the photo's. Every colour of
  // a shape is one choice, the nearest to the photo's shown; Clothes in the photo's colours does the rest. The game's own come worked out
  // (clothes_looks.json, tools/clothes_looks.py); a Downloads one's numbers are worked out here the first time and kept (clothes_looks.py).
  // Measured on 197 labelled photos (STAGE_LEDGER).
  const SHAPE_CUT = {up: [0, 0.48], low: [0.36, 1], whole: [0, 1]}, SHAPE_VIEWS = Object.keys(SHAPE_CUT);
  const SHAPE_COVER = 0.4, SHAPE_WHOLE = 0.3, SHAPE_NEW = 40, SHAPE_LEAST = 8, SHAPE_GROUND = 235;
  const shapeLooks = new Map();   // (an ID, shapeId: its three views' numbers, or null where it couldn't be drawn)
  let shapeShipP = null;
  const shapeStem = x => x[2] ? "" : x[1].split("_")[0];   // (the game's own: a name's first part is its shape, the rest its colour)
  const shapeId = (x, age, sex) => `${age}|${sex}|` + (x[2] ? `${x[1]}|${x[2]}|${x[5] || ""}` : shapeStem(x));
  // part of a picture in grey on a plain square, as the model is shown both sides. box: [x0, y0, x1, y1] of the person or figure
  function shapeCut(src, box, cut) {
    const h = box[3] - box[1], y0 = box[1] + cut[0] * h, y1 = box[1] + cut[1] * h, w = box[2] - box[0], side = Math.max(w, y1 - y0), k = 224 / side;
    const cv = document.createElement("canvas"); cv.width = cv.height = 224;
    const g = cv.getContext("2d", {willReadFrequently: true});
    g.fillStyle = `rgb(${SHAPE_GROUND},${SHAPE_GROUND},${SHAPE_GROUND})`; g.fillRect(0, 0, 224, 224);
    g.imageSmoothingQuality = "high";
    g.drawImage(src, box[0], y0, w, y1 - y0, (side - w) / 2 * k, (side - (y1 - y0)) / 2 * k, w * k, (y1 - y0) * k);
    const im = g.getImageData(0, 0, 224, 224), d = im.data;
    for (let i = 0; i < d.length; i += 4) d[i] = d[i + 1] = d[i + 2] = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
    g.putImageData(im, 0, 0);
    return cv;
  }
  // where a drawing is in its picture (its ground is see-through)
  function shapeBox(cv) {
    const W = cv.width, H = cv.height, d = cv.getContext("2d").getImageData(0, 0, W, H).data;
    let x0 = W, y0 = H, x1 = 0, y1 = 0;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (d[4 * (y * W + x) + 3] > 25) { x0 = Math.min(x0, x); x1 = Math.max(x1, x + 1); y0 = Math.min(y0, y); y1 = Math.max(y1, y + 1); }
    return x1 > x0 && y1 > y0 ? [x0, y0, x1, y1] : null;
  }
  // an outfit's three views' numbers, or null
  async function shapeLookOf(x, age, sex) {
    try {
      const got = await api(`/api/studio/photo/clotheslook/pic.json?hood=${encodeURIComponent(S.scene.hood)}&age=${encodeURIComponent(age)}&sex=${sex}&key=${encodeURIComponent(x[0])}`);
      if (got?.error || !got?.png) return null;
      const im = new Image(); im.src = got.png; await im.decode();
      const cv = document.createElement("canvas"); cv.width = im.width; cv.height = im.height;
      cv.getContext("2d", {willReadFrequently: true}).drawImage(im, 0, 0);
      const box = shapeBox(cv), out = [];
      if (!box) return null;
      for (const v of SHAPE_VIEWS) out.push(await sigEmbed(shapeCut(cv, box, SHAPE_CUT[v]), null, null));
      return out;
    } catch (e) { console.warn("an outfit couldn't be drawn:", x[1], e); return null; }
  }
  // the photo's own numbers for the views it shows: {up, low, whole}, not centred. at: photoLook's
  async function shapeOfPhoto(src, at) {
    const out = {};
    for (const v of SHAPE_VIEWS) if (v === "up" || at.feet) out[v] = await sigEmbed(shapeCut(src, at.box, SHAPE_CUT[v]), null, null);
    return out;
  }
  async function shapeReady() {
    const got = await api("/api/studio/photo/clotheslooks.json");
    if (!got?.model) return got || {};
    shapeShipP ||= fetch("/studio/clothes_looks.json").then(r => { if (!r.ok) throw new Error("the clothes' numbers aren't here"); return r.json(); }).then(d => { if (d.model !== got.of) throw new Error("the clothes' numbers are another model's"); return d; });
    const ship = await shapeShipP.catch(e => { shapeShipP = null; throw e; });
    for (const all of [ship.looks, got.looks || {}]) for (const [k, v] of Object.entries(all)) if (!shapeLooks.has(k)) shapeLooks.set(k, hairUnpack(v));
    return {...got, photo: ship.photo};
  }
  // under Clothes: the choice, and the model's offer while it isn't here
  function shapeHtml(ph) {
    if (!ph.L) return "";
    const n = PH.shapeNeeds, off = ph.byShape && n && !n.model;
    return `<label class="sc-check"><input type="checkbox" id="scPhByShape"${ph.byShape ? " checked" : ""}${ph.finding ? " disabled" : ""}> Match the shape, whatever its colour</label>`
      + (!off ? "" : n.on === false ? `<p class="hint">Matching by shape needs the picture-matching model, which this copy can't fetch.</p>`
        : `<p class="hint">Matching by shape needs a picture-matching model on this PC (${n.model_mb || 107} MB, downloaded once from the tracker's GitHub page).</p>`
          + `<div class="sc-tools"><button type="button" class="btn small" id="scPhShapeModel"${n.model_job?.state === "running" ? " disabled" : ""}>Get the model</button></div>`
          + (n.model_job?.state === "running" ? progOfHtml(n.model_job.progress, "Downloading the picture-matching model", true) : "")
          + (n.model_job?.state === "error" ? `<p class="hint sc-err" role="alert">${esc(n.model_job.error)}</p>` : ""));
  }
  // its button: fetched in the background, said as it goes
  async function shapeModelGet(here, draw) {
    try {
      const got = await api("/api/studio/online/model/get", {});
      if (got.error) return toast(got.error, true);
      while (here()) {
        PH.shapeNeeds = await api("/api/studio/photo/clotheslooks.json"); draw();
        if (PH.shapeNeeds.model) return toast("The model is here. Press Find the closest to the photo, or Look again, under Hair and clothes.");
        if (PH.shapeNeeds.model_job?.state !== "running") return;
        await new Promise(r => setTimeout(r, 1500));
      }
    } catch (e) { toast(couldnt("get the model", e), true); }
  }
  // how the photo's uncovered arms and legs differ from an outfit's, 0 (alike) to 1. limbs: 0 and 1 the arms', 2 and 3 the legs'
  function shapeBare(me, look, limbs) {
    let d = 0, n = 0;
    for (const i of limbs) if (me.cover[i] >= 0) { const c = look?.cover?.[i] ?? -1; d += c < 0 ? 0.5 : Math.abs(me.cover[i] - c); n++; }
    return n ? d / n : 0;
  }
  // the nearest colour of each shape: [the item to show, all of its items]
  function shapesOf(items, me, part) {
    const all = new Map();
    for (const x of items) { const k = shapeStem(x) || x[0]; if (all.has(k)) all.get(k).push(x); else all.set(k, [x]); }
    const far = (a, b) => { if (!a || !b) return 0; const p = labOf(a), q = labOf(b); return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]); };
    return [...all.values()].map(xs => [xs.map(x => [x, (part === 16 ? 0 : 3 * far(me.top, x[3].top)) + (x[4] === 4 ? 0 : 2 * far(me.low, x[3].low))]).sort((a, b) => a[1] - b[1])[0][0], xs]);
  }
  // closestOutfits' list by shape, or null where the model isn't here (PH.shapeNeeds says why) or the photo doesn't show enough
  async function outfitsByShape(ph, me, all, lows, say) {
    PH.shapeNeeds = null; ph.shapeSaid = "";
    const got = await shapeReady();
    if (!got.model) { PH.shapeNeeds = got; ph.shapeSaid = "Without the model this went by colour instead. "; return null; }
    if (!me.at) { ph.shapeSaid = "Their hips don't show in the photo, so this went by colour instead. "; return null; }
    const age = ph.age || "Adult", sex = ph.spec.sex, wear = shapesOf(all, me, 0), under = me.at.feet ? shapesOf(lows.filter(x => !/\bapron\b/i.test(x[1])), me, 16) : [];
    // the ones not worked out yet, those that cover the photo's arms and legs most alike first
    const todo = [...wear, ...under].map(([x]) => x).filter(x => !shapeLooks.has(shapeId(x, age, sex))).map(x => [x, shapeBare(me, x[3], x[4] === 4 ? [0, 1] : x[4] === 16 ? [2, 3] : [0, 1, 2, 3])]).sort((a, b) => a[1] - b[1]).slice(0, PH.shapeNew ?? SHAPE_NEW);
    const keep = {};
    for (const [n, [x]] of todo.entries()) {
      const id = shapeId(x, age, sex), v = await shapeLookOf(x, age, sex);
      shapeLooks.set(id, v);
      if (v && x[2] && x[5]) keep[id] = hairPack(v);
      say?.(Math.round(100 * (n + 1) / todo.length));
    }
    if (Object.keys(keep).length) api("/api/studio/photo/clotheslooks", {looks: keep}).catch(e => console.warn("the clothes' numbers weren't kept:", e));
    const seen = xs => xs.map(([x, same]) => ({x, same, v: shapeLooks.get(shapeId(x, age, sex))})).filter(o => o.v?.length === SHAPE_VIEWS.length);
    const W = seen(wear), U = seen(under), full = W.filter(o => o.x[4] !== 4);
    if (W.length < SHAPE_LEAST) { ph.shapeSaid = "Too few of the outfits could be drawn, so this went by colour instead. "; return null; }   // (too few to know what's usual)
    const dot = (a, b) => { let t = 0; for (let k = 0; k < a.length; k++) t += a[k] * b[k]; return t; };
    const less = (v, m) => unit(v.map((x, k) => x - (m?.[k] || 0))), usual = (os, k) => os.length ? os[0].v[k].map((_, i) => os.reduce((t, o) => t + o.v[k][i], 0) / os.length) : null;
    const mine = await shapeOfPhoto(ph.src, me.at), centre = [usual(W, 0), usual([...full, ...U], 1), usual(full, 2)];   // (what every drawing shares taken off, and what every photo does)
    const want = SHAPE_VIEWS.map(v => mine[v] && less(mine[v], got.photo ? hairUnpack(got.photo[v])[0].map(x => x * got.photo.size[v]) : null));
    const like = (o, k) => want[k] ? dot(want[k], less(o.v[k], centre[k])) : 0, c = SHAPE_COVER;
    const low = U.map(o => [o, like(o, 1) - c * shapeBare(me, o.x[3], [2, 3])]).sort((a, b) => b[1] - a[1])[0] || null;
    const out = W.map(o => {
      const up = like(o, 0) - c * shapeBare(me, o.x[3], [0, 1]);
      if (!me.at.feet) return [o, up];
      if (o.x[4] === 4) return [o, low ? (up + low[1]) / 2 : -9];
      const parts = (like(o, 0) + like(o, 1)) / 2, bare = (shapeBare(me, o.x[3], [0, 1]) + shapeBare(me, o.x[3], [2, 3])) / 2;
      return [o, (1 - SHAPE_WHOLE) * parts + SHAPE_WHOLE * like(o, 2) - c * bare];
    });
    return out.sort((a, b) => b[1] - a[1]).map(([{x}, score]) => [x[0], x[1], x[2], -1, x[4], x[4] === 4 && low ? {key: low[0].x[0], name: low[0].x[1]} : null, score]);   // (-1: no share alike to show)
  }
