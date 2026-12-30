  // ---- (P3, 30 Dec 2026) The game's glasses nearest the photo's: the strip round the eyes, in grey, as SigLIP 2's picture half sees it (hair_match.js;
  // only when it's on this PC, or a plain pair is worn as before). Ordinary glasses go to one of four kinds of frame (rimless, thick, thin,
  // round) by a rule set on labelled photos under open licences; sunglasses to the nearest drawing of the game's own. Both come worked out
  // (glasses_looks.json, tools/glasses_looks.py). The colour the shape comes in is the one nearest the frame's in the photo (frameColour).
  // Measured in STAGE_LEDGER. The game's aviators (men only) aren't suggested: hardly any openly licensed photos show clear ones to set it by.
  const GLASSES_BY_LOOK = true;
  const FRAME_SAID = [[/_black|frameblack/, [28, 26, 26]], [/tortoise/, [92, 56, 34]], [/dksilver|framegrey/, [92, 94, 100]], [/silver/, [168, 170, 176]], [/gold/, [170, 134, 74]],
                      [/cream/, [222, 208, 182]], [/pink/, [206, 110, 140]], [/green/, [76, 122, 74]], [/water/, [120, 160, 190]]];
  let glassesShipP = null;
  const glassesShape = key => key.split("_")[0].replace(/^(eye|sun)glasses/, "");
  // the strip round the eyes, level and as wide each time, in grey: both the photo and the game's drawings (tools/glasses_looks.py) are cut so
  function glassesCut(src, L, W, H) {
    const at = k => [L[k].x * W, L[k].y * H], mid = (a, b) => [(at(a)[0] + at(b)[0]) / 2, (at(a)[1] + at(b)[1]) / 2], a = mid(33, 133), b = mid(362, 263);
    const d = Math.hypot(at(263)[0] - at(33)[0], at(263)[1] - at(33)[1]), k = 224 / (1.8 * d), h = 0.9 * d * k;
    const cv = document.createElement("canvas"); cv.width = cv.height = 224;
    const g = cv.getContext("2d", {willReadFrequently: true});
    g.fillStyle = "rgb(200,200,200)"; g.fillRect(0, 0, 224, 224); g.imageSmoothingQuality = "high";
    g.beginPath(); g.rect(0, (224 - h) / 2, 224, h); g.clip();
    g.translate(112, 112); g.scale(k, k); g.translate(0, -0.1 * d); g.rotate(-Math.atan2(b[1] - a[1], b[0] - a[0])); g.translate(-(a[0] + b[0]) / 2, -(a[1] + b[1]) / 2);
    g.drawImage(src, 0, 0, W, H);
    const im = g.getImageData(0, 0, 224, 224), q = im.data;
    for (let i = 0; i < q.length; i += 4) q[i] = q[i + 1] = q[i + 2] = 0.299 * q[i] + 0.587 * q[i + 1] + 0.114 * q[i + 2];
    g.putImageData(im, 0, 0);
    return cv;
  }
  // the frame's colour as [L, a, b], or null: the thinnest, least skin-like thing met along short lines over the bridge, down from each eye and out
  // from its corner, where a rim has to cross
  function frameColour(cv, L) {
    const W = cv.width, H = cv.height, px = cv.getContext("2d").getImageData(0, 0, W, H).data, P = k => [L[k].x * W, L[k].y * H], mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
    const a = P(33), b = P(263), d = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = [(b[0] - a[0]) / d, (b[1] - a[1]) / d], uy = [-ux[1], ux[0]];
    const colour = (o, x, y) => { const X = Math.round(o[0] + d * (x * ux[0] + y * uy[0])), Y = Math.round(o[1] + d * (x * ux[1] + y * uy[1])); if (X < 0 || Y < 0 || X >= W || Y >= H) return null; const q = (Y * W + X) * 4; return toLab([px[q] / 255, px[q + 1] / 255, px[q + 2] / 255]); };
    const median = v => v.sort((p, q) => p - q)[v.length >> 1], middle = cs => [0, 1, 2].map(i => median(cs.map(c => c[i]))), far = (p, q) => Math.hypot(0.8 * (p[0] - q[0]), p[1] - q[1], p[2] - q[2]);
    const found = [];
    const line = (o, x0, y0, x1, y1) => {   // (the colour furthest from that line's usual, if it's no more than a third of it)
      const n = 48, cs = [...Array(n)].map((_, i) => colour(o, x0 + (x1 - x0) * i / (n - 1), y0 + (y1 - y0) * i / (n - 1))).filter(Boolean);
      if (cs.length < n) return;
      const usual = middle(cs.slice()), off = cs.map(c => far(c, usual)), top = Math.max(...off), i = off.indexOf(top), wide = off.filter(v => v > top / 2).length;
      if (top > 14 && wide <= n / 3 && i > 1 && i < n - 2) found.push([top, cs[i], usual]);
    };
    const nose = mid(P(133), P(362));
    for (let k = -4; k <= 4; k++) line(nose, k * 0.012, -0.16, k * 0.012, 0.14);
    for (const [p, q, side] of [[133, 33, -1], [362, 263, 1]]) {
      const e = mid(P(p), P(q));
      for (let k = -5; k <= 5; k++) line(e, k * 0.02, 0.09, k * 0.02, 0.4);
      for (let k = -2; k <= 3; k++) line(P(q), side * 0.03, k * 0.02, side * 0.24, k * 0.02);
    }
    if (found.length < 5) return null;
    const best = found.sort((p, q) => q[0] - p[0]).slice(0, Math.ceil(found.length / 2)), c = middle(best.map(x => x[1])), skin = middle(best.map(x => x[2]));
    // (a rim a pixel or two wide, or a shiny one, takes on the skin's colour: over half of it's taken off again. The darkest are near enough black)
    const s = Math.hypot(skin[1], skin[2]) || 1, t = 0.6 * Math.min(1, Math.max(0, (c[1] * skin[1] + c[2] * skin[2]) / s / s)), dark = Math.min(1, Math.max(0.3, (c[0] - 5) / 25));
    return [c[0], (c[1] - t * skin[1]) * dark, (c[2] - t * skin[2]) * dark];
  }
  // (P3) their frames in the photo's colour, started from the pair they wear and worn once it's made, as their lipstick is
  // (the game's thin frames have no catalogue entry to copy, and its thin rims for men and teens no picture, so Make for the game can't colour them)
  const frameSeen = ph => !!(ph.src && ph.accOn && ph.glassesLike?.frame && ph.spec?.acc?.glasses);
  const framePlain = ph => frameSeen(ph) && (/glassesthinframe|sunglassesthinrims/.test(ph.spec.acc.glasses) || ph.spec.acc.glasses === "eyeglassesthinrims" && ph.age !== "Child" && (ph.spec.sex === "m" || ph.age === "Teen"));
  const photoFrameOn = ph => frameSeen(ph) && !framePlain(ph);
  async function glassesInPhotoColour(ph, g, redraw) {
    const sp = ph.spec, look = sp.acc.glasses, at = `${{Child: 1, Teen: 2, Elder: 4}[ph.age] || 3}${sp.sex}`, mine = (ACC?.glasses?.[look]?.at[at] || [])[0];
    g.busy = true; redraw();
    let key = null;
    try {
      const got = await api(`/api/studio/make/items.json?hood=${encodeURIComponent(S.scene?.hood || current || "")}&kind=accessories&find=glasses`);
      key = (got.items || []).find(x => x.name.toLowerCase() === mine)?.key || null;
    } catch (er) { g.msg = `<p class="hint sc-err" role="alert">${esc(couldnt("start the glasses", er))}</p>`; }
    g.busy = false;
    if (!key) { if (!g.msg) g.msg = `<p class="hint sc-err" role="alert">That pair only comes in the game's own colours. Choose another under Glasses to make it in the photo's.</p>`; redraw(); return; }
    g.msg = ""; redraw();
    const [l, a, b] = ph.glassesLike.frame;
    maker({kind: "accessories", key, colour: fromLab([Math.min(92, Math.max(10, l)), a, b]), label: `${sp.name}'s glasses`}, got => {
      if (!got?.family || ph.spec !== sp || sp.acc?.glasses !== look) return;
      sp.macc = {...(sp.macc || {}), glasses: got.family};
      CUSTOM.clear();
      g.msg = `<p class="hint">${esc(sp.name || "They")} now ${sp.name ? "wears" : "wear"} them. Save to keep them.</p>`;
      redraw(true);   // (2336: and their Sim drawn again)
    });
  }
  // what the photo's glasses are like: {kind, near: {shape: likeness, by sex for sunglasses}, frame}, or null without the model
  async function glassesLike(src, L, kind) {
    const cv = document.createElement("canvas"); cv.width = src.width; cv.height = src.height; cv.getContext("2d", {willReadFrequently: true}).drawImage(src, 0, 0);
    const out = {kind, frame: frameColour(cv, L)};
    if (!(PH.glassesByLook ?? GLASSES_BY_LOOK)) return out;
    const got = await hairLooksReady();
    if (!got.model) return out;
    glassesShipP ||= fetch("/studio/glasses_looks.json").then(r => { if (!r.ok) throw new Error("the glasses' numbers aren't here"); return r.json(); }).then(t => { if (t.model !== got.of) throw new Error("the glasses' numbers are another model's"); return t; });
    const ship = (await glassesShipP.catch(e => { glassesShipP = null; throw e; }))[kind], whole = p => hairUnpack(p[0])[0].map(x => x * p[1]);
    const v = await sigEmbed(glassesCut(cv, L, cv.width, cv.height), null, whole(ship.mean)), dot = w => w.reduce((t, x, i) => t + x * v[i], 0);
    out.near = Object.fromEntries(Object.entries(ship.looks).map(([k, p]) => [k, dot(whole(p))]));
    return out;
  }
  const glassesFor = ph => glassesNearest(ph.glassesLike || {kind: ph.glasses}, `${{Child: 1, Teen: 2, Elder: 4}[ph.age] || 3}${ph.spec.sex}`);
  // the look of the game's (accessories.json) for a photo's glasses at an age and sex ("3f"), or the plain one
  function glassesNearest(like, at) {
    const plain = (PH.glassesLook || GLASSES_LOOK)[like?.kind], head = like?.kind === "sun" ? "sunglasses" : "eyeglasses";
    const mine = Object.entries(ACC?.glasses || {}).filter(([k, x]) => k.startsWith(head) && x.at[at]).map(([k]) => k);
    const score = k => like.near[(like.kind === "sun" ? at[1] + "|" : "") + glassesShape(k)] ?? -9;
    if (!like?.near || !mine.some(k => score(k) > -9)) return plain;
    const best = Math.max(...mine.map(score)), same = mine.filter(k => score(k) === best);
    const said = k => FRAME_SAID.find(([re]) => re.test(k.slice(head.length)))?.[1], off = k => { const c = said(k); return !c || !like.frame ? 0 : Math.hypot(...toLab(c.map(x => x / 255)).map((x, i) => (i ? 1 : 0.4) * (x - like.frame[i]))); };
    return same.map((k, i) => [off(k) + (/lens(brown|green|blue)/.test(k) ? 1 : 0), i, k]).sort((a, b) => a[0] - b[0] || a[1] - b[1])[0][2];
  }
