  // ---- (Phase 2, 2.5) Skin marks from a photo: moles, freckles, scars and birthmarks.
  // Found inside the face's own skin (the face's outline less the eyes, brows, lips and nostrils, and only where the
  // segmenter finds face skin), after the light is evened: each pixel against the mean of the skin round it (a blur
  // of about a twentieth of the face, over the skin alone), so the face's own shading cancels. What stands out darker
  // than the skin by several times the skin's own noise, in small connected areas, is a candidate; it's then judged
  // by its size and shape (a mole is small and round, a scar long and thin, freckles many small spots together, a
  // birthmark a larger soft patch of another colour) and by where it is on the face's form: the folds beside the
  // nose and mouth, under the eyes, under the nose, the chin's crease and the outline's edge are where shadows fall,
  // so nothing is taken there. A highlight is never a mark (only darker areas count, and light scars only when long
  // and thin). Measured on a labelled photo set (STAGE_LEDGER, phase 2): 16% of real marks found and about 71 false
  // ones in five photos, far from the 80% and one asked for, so PHOTO_MARKS stays off and (owner, 13 Dec 2026) the Find
  // skin marks button is hidden (PHOTO_MARKS_FIND) until a better finder is measured. Marks already saved with a photo
  // Sim are still drawn and listed, each with its tick box.
  const PHOTO_MARKS = false, PHOTO_MARKS_FIND = false;
  const MARK_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109];
  const MARK_HOLES = [
    [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246], [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466],   // (the eyes)
    [70, 63, 105, 66, 107, 55, 65, 52, 53, 46], [300, 293, 334, 296, 336, 285, 295, 282, 283, 276],   // (the brows)
    [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]];   // (the lips)
  // (where shadows fall on the face's form: [from, to, width in face widths]; the nose's wings, the nostrils and the
  // folds to the mouth's corners, under each eye, the groove under the nose and the chin's crease)
  const MARK_SHADOWS = [[129, 61, 0.035], [358, 291, 0.035], [98, 98, 0.045], [327, 327, 0.045], [2, 0, 0.03], [145, 145, 0.05], [374, 374, 0.05],
                        [133, 133, 0.035], [362, 362, 0.035], [17, 17, 0.045], [168, 6, 0.02]];
  const MARK_SET = {k: 3.2, minD: 7, mole: [0.006, 0.035], freckle: [0.003, 0.009], scar: 0.05, edge: 0.035, blur: 0.05};
  function inPoly(x, y, poly) { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; }
  function segDist(px, py, a, b) { const dx = b[0] - a[0], dy = b[1] - a[1], l = dx * dx + dy * dy, t = l ? Math.max(0, Math.min(1, ((px - a[0]) * dx + (py - a[1]) * dy) / l)) : 0; return Math.hypot(px - a[0] - t * dx, py - a[1] - t * dy); }
  async function skinMarks(src, L, o = {}) {
    const set = {...MARK_SET, ...(PH.markSet || {}), ...(o.set || {})}, W0 = src.width, H0 = src.height;
    const P0 = L.slice(0, 468).map(p => [p.x * W0, p.y * H0]);
    const xs = MARK_OVAL.map(k => P0[k][0]), ys = MARK_OVAL.map(k => P0[k][1]);
    const bx0 = Math.max(0, Math.min(...xs)), by0 = Math.max(0, Math.min(...ys)), bx1 = Math.min(W0, Math.max(...xs)), by1 = Math.min(H0, Math.max(...ys));
    const fw0 = bx1 - bx0; if (fw0 < 60) return [];   // (too small a face to see marks on)
    const sc = Math.min(1, 360 / fw0), W = Math.max(8, Math.round((bx1 - bx0) * sc)), H = Math.max(8, Math.round((by1 - by0) * sc)), F = W;
    const cv = document.createElement("canvas"); cv.width = W; cv.height = H;
    const g = cv.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(src, bx0, by0, bx1 - bx0, by1 - by0, 0, 0, W, H);
    const px = g.getImageData(0, 0, W, H).data, P = P0.map(([x, y]) => [(x - bx0) * sc, (y - by0) * sc]);
    // (the segmenter's face skin, when it starts: hair over the forehead, glasses and hands left out)
    let skinCls = null;
    try { const seg = await segModel(), res = await seg.segment(src), mk = res.categoryMask; try { skinCls = {cls: mk.getAsUint8Array().slice(), MW: mk.width, MH: mk.height}; } finally { mk?.close?.(); res?.close?.(); } } catch (e) { console.warn("skin marks: the segmenter", e); }
    const oval = MARK_OVAL.map(k => P[k]), holes = MARK_HOLES.map(h => h.map(k => P[k])), shade = MARK_SHADOWS.map(([a, b, w]) => [P[a], P[b], w * F]);
    const mask = new Uint8Array(W * H), Y = new Float32Array(W * H), edge = set.edge * F;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x, o4 = 4 * i; Y[i] = 0.2126 * px[o4] + 0.7152 * px[o4 + 1] + 0.0722 * px[o4 + 2];
      if (!inPoly(x, y, oval) || holes.some(h => inPoly(x, y, h))) continue;
      if (skinCls) { const sx = Math.floor((bx0 + x / sc) * skinCls.MW / W0), sy = Math.floor((by0 + y / sc) * skinCls.MH / H0); if (skinCls.cls[Math.min(skinCls.MH - 1, sy) * skinCls.MW + Math.min(skinCls.MW - 1, sx)] !== 3) continue; }
      mask[i] = 1;
    }
    // (the skin's edge, eroded: the hairline and the jaw's shadow)
    const er = Math.max(1, Math.round(edge)), inner = new Uint8Array(W * H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x; if (!mask[i]) continue;
      let ok = true;
      for (const [dx, dy] of [[er, 0], [-er, 0], [0, er], [0, -er], [er * 0.7, er * 0.7], [-er * 0.7, er * 0.7], [er * 0.7, -er * 0.7], [-er * 0.7, -er * 0.7]]) {
        const xx = Math.round(x + dx), yy = Math.round(y + dy); if (xx < 0 || yy < 0 || xx >= W || yy >= H || !mask[yy * W + xx]) { ok = false; break; } }
      inner[i] = ok ? 1 : 0;
    }
    // (the light evened: each pixel against the mean of the skin round it, by box sums over the skin alone)
    const R = Math.max(2, Math.round(set.blur * F)), sum = new Float64Array((W + 1) * (H + 1)), cnt = new Float64Array((W + 1) * (H + 1));
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const i = y * W + x, j = (y + 1) * (W + 1) + x + 1; sum[j] = sum[j - 1] + sum[j - W - 1] - sum[j - W - 2] + (mask[i] ? Y[i] : 0); cnt[j] = cnt[j - 1] + cnt[j - W - 1] - cnt[j - W - 2] + mask[i]; }
    const box = (A, x0, y0, x1, y1) => A[y1 * (W + 1) + x1] - A[y0 * (W + 1) + x1] - A[y1 * (W + 1) + x0] + A[y0 * (W + 1) + x0];
    const D = new Float32Array(W * H), vals = [];
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x; if (!inner[i]) continue;
      const x0 = Math.max(0, x - R), y0 = Math.max(0, y - R), x1 = Math.min(W, x + R + 1), y1 = Math.min(H, y + R + 1), n = box(cnt, x0, y0, x1, y1);
      if (n < 8) continue;
      D[i] = box(sum, x0, y0, x1, y1) / n - Y[i]; vals.push(D[i]);
    }
    if (vals.length < 200) return [];
    vals.sort((a, b) => a - b);
    const med = vals[vals.length >> 1], mad = vals.map(v => Math.abs(v - med)).sort((a, b) => a - b)[vals.length >> 1], sig = Math.max(1, 1.4826 * mad);
    const thr = Math.max(set.minD, med + set.k * sig);
    // (connected areas darker than the threshold; a light area only for a scar)
    const lab = new Int32Array(W * H).fill(-1), blobs = [];
    for (const sign of [1, -1]) for (let s0 = 0; s0 < W * H; s0++) {
      if (lab[s0] >= 0 || !inner[s0] || sign * (D[s0] - med) < thr - med) continue;
      const id = blobs.length, st = [s0], pts = []; lab[s0] = id;
      while (st.length) { const i = st.pop(); pts.push(i); const x = i % W, y = (i / W) | 0;
        for (const j of [x > 0 ? i - 1 : -1, x < W - 1 ? i + 1 : -1, y > 0 ? i - W : -1, y < H - 1 ? i + W : -1]) if (j >= 0 && lab[j] < 0 && inner[j] && sign * (D[j] - med) >= (thr - med) * 0.6) { lab[j] = id; st.push(j); } }
      if (pts.length > 0.02 * F * F) { blobs.push(null); continue; }   // (far too big: a shadow or a fold, not a mark)
      let mx = 0, my = 0, dsum = 0, cr = 0, cg = 0, cb = 0;
      for (const i of pts) { mx += i % W; my += (i / W) | 0; dsum += D[i]; cr += px[4 * i]; cg += px[4 * i + 1]; cb += px[4 * i + 2]; }
      const n = pts.length; mx /= n; my /= n;
      let sxx = 0, syy = 0, sxy = 0; for (const i of pts) { const dx = i % W - mx, dy = ((i / W) | 0) - my; sxx += dx * dx; syy += dy * dy; sxy += dx * dy; }
      sxx /= n; syy /= n; sxy /= n;
      const tr = sxx + syy, det = sxx * syy - sxy * sxy, l1 = tr / 2 + Math.sqrt(Math.max(0, tr * tr / 4 - det)), l2 = Math.max(0.08, tr / 2 - Math.sqrt(Math.max(0, tr * tr / 4 - det)));
      blobs.push({n, x: mx, y: my, d: dsum / n, sign, elong: Math.sqrt(l1 / l2), len: 4 * Math.sqrt(l1), wid: 4 * Math.sqrt(l2), turn: 0.5 * Math.atan2(2 * sxy, sxx - syy), rgb: [cr / n, cg / n, cb / n]});
    }
    const shadowed = b => shade.some(([a, c, w]) => segDist(b.x, b.y, a, c) < w);
    const marks = [], freck = [];
    for (const b of blobs) {
      if (!b || shadowed(b)) continue;
      const diam = 2 * Math.sqrt(b.n / Math.PI) / F;
      if (b.elong >= 3 && b.len / F >= set.scar && b.d * b.sign > 0) marks.push({...b, k: "scar"});
      else if (b.sign < 0) continue;
      else if (diam >= set.mole[0] && diam <= set.mole[1] && b.elong < 2.2 && b.d >= Math.max(set.minD * 1.4, 1.2 * thr)) marks.push({...b, k: "mole"});
      else if (diam >= set.freckle[0] && diam < set.mole[0] * 1.5 && b.elong < 2.5) freck.push(b);
      else if (diam > set.mole[1] && diam <= 0.15 && b.elong < 2.5) marks.push({...b, k: "birthmark"});
    }
    // (freckles: eight or more small spots near each other make one patch; fewer are left out, as noise or pores)
    const used = new Set();
    for (const f of freck) {
      if (used.has(f)) continue;
      const near = freck.filter(q => !used.has(q) && Math.hypot(q.x - f.x, q.y - f.y) < 0.18 * F);
      if (near.length < 8) continue;
      near.forEach(q => used.add(q));
      const mx = near.reduce((t, q) => t + q.x, 0) / near.length, my = near.reduce((t, q) => t + q.y, 0) / near.length;
      const r = Math.max(...near.map(q => Math.hypot(q.x - mx, q.y - my))) + 2;
      const rgb = [0, 1, 2].map(c => near.reduce((t, q) => t + q.rgb[c], 0) / near.length);
      marks.push({k: "freckles", x: mx, y: my, n: near.length, rad: r, d: near.reduce((t, q) => t + q.d, 0) / near.length, sign: 1, elong: 1, turn: 0, rgb, len: 2 * r, wid: 2 * r});
    }
    // (back in the photo's own pixels; the strongest first, at most 40)
    return marks.sort((a, b) => b.d * Math.sqrt(b.n) - a.d * Math.sqrt(a.n)).slice(0, 40).map(m => ({
      k: m.k, x: bx0 + m.x / sc, y: by0 + m.y / sc, len: m.len / sc, wid: m.wid / sc, turn: m.turn, n: m.n, rad: (m.rad || 0) / sc,
      rgb: m.rgb.map(v => Math.round(v)), contrast: +(m.d / sig).toFixed(2), where: markPlace(P0, bx0 + m.x / sc, by0 + m.y / sc)}));
  }
  // (a mark's place in words, from the person's own side: "left cheek", "forehead", "chin"...)
  function markPlace(P, x, y) {
    const nose = P[1], browY = (P[105][1] + P[334][1]) / 2, mouthY = (P[13][1] + P[14][1]) / 2, side = x > nose[0] ? "left" : "right";   // (the photo's right is the person's left)
    const fw = Math.abs(P[454][0] - P[234][0]) || 1, off = Math.abs(x - nose[0]) / fw;
    if (y < browY) return "forehead";
    if (y > mouthY + 0.06 * fw) return off < 0.12 ? "chin" : `${side} jaw`;
    if (off < 0.08) return y < mouthY - 0.08 * fw ? "nose" : "upper lip";
    return y > mouthY - 0.02 * fw ? `${side} of the mouth` : `${side} cheek`;
  }
  // The marks laid on the head's texture: each mark's middle in the triangle of matched face points round it (the
  // photo's points to the head's vertices, headMap), interpolated across that triangle into the head's UVs, and its
  // size and turn carried by the same triangle's stretch. Gives the photo Sim's stored marks (studio_server.MARK_KINDS).
  function marksOnHead(marks, L, W, H, map, wide = false) {   // (wide: 2396, below)
    if (!map?.uv) return [];
    // (2396: the head's lid edges take their colour from one half of the texture for both eyes, so a face point there on the other side
    // would send a mark across the face: only points whose place on the texture is on their own side are used)
    const pts = [], own = k => (map.L[k][0] - map.L[1][0]) * (map.uv[2 * map.vert[k]] - 0.5), on = [];
    for (let k = 0; k < Math.min(468, L.length); k++) if (map.vert[k] >= 0) on.push(k);
    const way = map.L?.length ? Math.sign(on.reduce((s, k) => s + own(k), 0)) : 0;
    for (const k of on) if (!way || own(k) * way > -0.02) pts.push([L[k].x * W, L[k].y * H, map.vert[k]]);
    const uvOf = v => [map.uv[2 * v], map.uv[2 * v + 1]], out = [];
    for (const m of marks) {
      const near = pts.map(p => [p, Math.hypot(p[0] - m.x, p[1] - m.y)]).sort((a, b) => a[1] - b[1]).slice(0, wide ? 24 : 10).map(x => x[0]);
      let best = null, by = null;
      for (let a = 0; a < near.length; a++) for (let b = a + 1; b < near.length; b++) for (let c = b + 1; c < near.length; c++) {
        const A = near[a], B = near[b], C = near[c], den = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1]);
        if (Math.abs(den) < 1e-6) continue;
        const wa = ((B[1] - C[1]) * (m.x - C[0]) + (C[0] - B[0]) * (m.y - C[1])) / den, wb = ((C[1] - A[1]) * (m.x - C[0]) + (A[0] - C[0]) * (m.y - C[1])) / den, wc = 1 - wa - wb;
        const area = Math.abs(den), low = Math.min(wa, wb, wc);
        if (low < -0.02) { if (wide && low > -0.5 && area > 40 && (!by || low > by.low)) by = {A, B, C, wa, wb, wc, low}; continue; }
        if (!best || area < best.area) best = {A, B, C, wa, wb, wc, area};
      }
      // (2396) on some of the game's heads the points round an eye leave a gap: a place none of their triangles holds is taken from the
      // one it's least outside of (wide, for under the eyes; a photo's own marks are still left out there)
      if (!(best ||= by)) continue;
      const {A, B, C, wa, wb, wc} = best, ua = uvOf(A[2]), ub = uvOf(B[2]), uc = uvOf(C[2]);
      const u = wa * ua[0] + wb * ub[0] + wc * uc[0], v = wa * ua[1] + wb * ub[1] + wc * uc[1];
      // (the triangle's stretch, photo pixels to texture: J = [uv(B)-uv(A), uv(C)-uv(A)] * inverse([B-A, C-A]))
      const p1 = [B[0] - A[0], B[1] - A[1]], p2 = [C[0] - A[0], C[1] - A[1]], q1 = [ub[0] - ua[0], ub[1] - ua[1]], q2 = [uc[0] - ua[0], uc[1] - ua[1]];
      const dp = p1[0] * p2[1] - p1[1] * p2[0]; if (Math.abs(dp) < 1e-6) continue;
      const inv = [[p2[1] / dp, -p2[0] / dp], [-p1[1] / dp, p1[0] / dp]];
      const J = [[q1[0] * inv[0][0] + q2[0] * inv[1][0], q1[0] * inv[0][1] + q2[0] * inv[1][1]], [q1[1] * inv[0][0] + q2[1] * inv[1][0], q1[1] * inv[0][1] + q2[1] * inv[1][1]]];
      const along = [Math.cos(m.turn), Math.sin(m.turn)], across = [-Math.sin(m.turn), Math.cos(m.turn)];
      const tA = [J[0][0] * along[0] + J[0][1] * along[1], J[1][0] * along[0] + J[1][1] * along[1]], tC = [J[0][0] * across[0] + J[0][1] * across[1], J[1][0] * across[0] + J[1][1] * across[1]];
      const la = Math.hypot(...tA) * (m.k === "freckles" ? m.rad : m.len / 2), lc = Math.hypot(...tC) * (m.k === "freckles" ? m.rad : m.wid / 2);
      const r = Math.max(0.0008, Math.min(0.08, m.k === "freckles" ? Math.max(la, lc) : Math.min(la, lc)));
      const e = m.k === "freckles" ? 1 : Math.max(1, Math.min(12, Math.max(la, lc) / Math.max(1e-5, Math.min(la, lc))));
      const hex = "#" + m.rgb.map(x => Math.max(0, Math.min(255, Math.round(x))).toString(16).padStart(2, "0")).join("");
      out.push({k: m.k, u: +Math.max(0, Math.min(1, u)).toFixed(4), v: +Math.max(0, Math.min(1, v)).toFixed(4), r: +r.toFixed(5), e: +e.toFixed(2),
        t: +Math.atan2(tA[1], tA[0]).toFixed(3), c: hex, a: m.k === "freckles" ? 0.55 : m.k === "birthmark" ? 0.4 : 0.75, ...(m.k === "freckles" ? {n: Math.max(1, Math.min(80, m.n))} : {}), where: m.where});
    }
    return out;
  }
  // (the marks found on a photo, laid on the head, each mark's colour moved from the photo's skin to the Sim's: its
  // colour over the photo's skin colour, times the game skin's)
  async function photoMarks(ph) {
    if (!ph.src || !ph.L) return [];
    const found = await skinMarks(ph.src, ph.L), map = await headMap(ph.spec.sex, ph.age || "Adult");
    const out = marksOnHead(found, ph.L, ph.src.width, ph.src.height, map);
    const cu = customNow(ph.spec.sex, ph.age || "Adult"), game = cu?.game?.skin?.[ph.spec.tone], hex = ph.codes?.skin;
    if (game && /^#[0-9a-f]{6}$/.test(hex || "")) {
      const photo = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
      for (const m of out) m.c = "#" + [1, 3, 5].map((i, k) => Math.max(0, Math.min(255, Math.round(parseInt(m.c.slice(i, i + 2), 16) / Math.max(20, photo[k]) * game[k]))).toString(16).padStart(2, "0")).join("");
    }
    return out;
  }
  const markName = m => `${{mole: "Mole", freckles: "Freckles", scar: "Scar", birthmark: "Birthmark", undereye: "Shadow"}[m.k] || "Mark"}${m.where ? ", " + m.where : ""}`;

  // (Phase 2, 2.3) Check for closer matches, for a saved photo Sim: their colours, make-up, hairstyle and clothes
  // matched again against everything there is now (custom content and Studio's made items included). From the kept
  // photo where there is one; otherwise from the photo's colours stored with them (codes), and nothing else. Gives
  // the changes only, each [{what, before, after, apply(spec)}]; the dialog lists them and changes nothing until the
  // player picks some.
  const toneName = (sp, cu) => sp.skin ? (cu?.skin?.find(x => x.id === sp.skin)?.name || "Custom skin") : TONES.find(t => t[0] === sp.tone)?.[1] || "";
  const eyeName = (sp, cu) => sp.eyeg ? (cu?.eye?.find(x => x.id === sp.eyeg)?.name || "Custom eyes") : EYES.find(t => t[0] === sp.eye)?.[1] || "";
  const hairName = (sp, cu) => sp.hairg ? (cu?.hair?.find(x => x.id === sp.hairg)?.name || "Custom colour") : HAIRS.find(t => t[0] === sp.hair)?.[1] || "";
  async function closerMatches(ph, say) {
    const sp = ph.spec, age = ph.age || "Adult", cu = await customLoad(sp.sex, age), out = [];
    if (!MAKEUP) await makeupTable();
    let col = null;
    if (ph.L && ph.src) { say?.("Reading the colours in the photo…"); col = await photoColours(ph.src, ph.L, cu); }
    else if (sp.codes) {   // (no photo: the colours read from it when they were made)
      const lab = k => sp.codes[k] && toLab([1, 3, 5].map(i => parseInt(sp.codes[k].slice(i, i + 2), 16) / 255));
      col = {tone: sp.tone, eye: sp.eye, hair: sp.hair, custom: {}};
      const sk = skinLitEnough(lab("skin")) && customColour(lab("skin"), cu?.skin, cu?.game?.skin, AREA_SKIN_LAB, "tone", sp.tone);
      if (sk) { col.custom.skin = sk.id; col.tone = sk.tone; }
      const ey = lab("eye") && customColour(lab("eye"), cu?.eye, cu?.game?.eye, AREA_EYE_LAB, "eye", sp.eye);
      if (ey) { col.custom.eyeg = ey.id; col.eye = ey.eye; }
      const hr = lab("hair") && customColour(lab("hair"), cu?.hair, cu?.game?.hair, GAME_HAIR_LAB, sp.hair === "grey" ? "" : "hair", sp.hair);
      if (hr) { col.custom.hairg = hr.id; col.hair = hr.hair; }
    }
    if (col) {
      const after = {...sp, tone: col.tone, eye: col.eye, hair: col.hair, skin: col.custom?.skin, eyeg: col.custom?.eyeg, hairg: col.custom?.hairg};
      const same = (a, b) => (a || "") === (b || "");
      if (!same(after.skin, sp.skin) || (!after.skin && after.tone !== sp.tone))
        out.push({what: "Skin", before: toneName(sp, cu), after: toneName(after, cu), apply: s => { s.tone = after.tone; if (after.skin) s.skin = after.skin; else delete s.skin; }});
      if (!same(after.eyeg, sp.eyeg) || (!after.eyeg && after.eye !== sp.eye))
        out.push({what: "Eyes", before: eyeName(sp, cu), after: eyeName(after, cu), apply: s => { s.eye = after.eye; if (after.eyeg) s.eyeg = after.eyeg; else delete s.eyeg; }});
      if (!same(after.hairg, sp.hairg) || (!after.hairg && after.hair !== sp.hair))
        out.push({what: "Hair colour", before: hairName(sp, cu), after: hairName(after, cu), apply: s => { s.hair = after.hair; if (after.hairg) s.hairg = after.hairg; else delete s.hairg; }});
    }
    if (ph.L && ph.src) {
      const m = makeupColours(ph.src, ph.L), lip = suggestLipstick(m, sp.sex, age, cu), rd = beardAges(ph) ? await beardOf(ph) : null;
      const own = rd && Object.keys(rd.parts).length && !sp.fhair && !sp.solid ? suggestBeard(m, sp.sex, age, cu) : null, beard = own === null ? "" : own?.cmk ? own : "photo";   // (P2: only where the photo clearly shows some: a custom one that's near, else painted from the photo)
      const lipName = t => MAKEUP?.lipstick?.items?.find(i => i.tex === t)?.name || "None";
      const cuName = (kind, id) => cu?.makeup?.[kind]?.find(x => x.id === id)?.name || "Custom";
      const lipNow = sp.cmk?.lipstick ? cuName("lipstick", sp.cmk.lipstick) : lipName(sp.makeup?.lipstick);
      if (lip?.cmk ? lip.cmk !== sp.cmk?.lipstick : lip && lip !== sp.makeup?.lipstick && !sp.cmk?.lipstick)   // (Phase 4b: a custom one too)
        out.push({what: "Lipstick", before: lipNow, after: lip.cmk ? lip.name : lipName(lip), apply: s => { if (lip.cmk) s.cmk = {...(s.cmk || {}), lipstick: lip.cmk}; else s.makeup = {...(s.makeup || {}), lipstick: lip}; }});
      const beardNow = sp.cmk?.beard || sp.cmk?.stubble ? cuName(sp.cmk.beard ? "beard" : "stubble", sp.cmk.beard || sp.cmk.stubble) : BEARDS.find(b => b[0] === (sp.beard || ""))?.[1] || "None";
      if (beard?.cmk ? beard.cmk !== sp.cmk?.[beard.kind] : beard)
        out.push({what: "Facial hair", before: beardNow, after: beard.cmk ? beard.name : "As in the photo",
                  apply: s => { const c = {...(s.cmk || {})}; delete c.beard; delete c.stubble; if (beard.cmk) c[beard.kind] = beard.cmk; else wearBeard(ph, s); if (Object.keys(c).length) s.cmk = c; else delete s.cmk; }});
      try {
        say?.("Comparing the hairstyles…");
        ph.hairAge = age;
        const hs = await closestHair(ph, await headMap(sp.sex, age), pct => say?.(`Comparing the hairstyles: ${pct}%`));
        const top = hs[0], mine = hs.findIndex(x => x[0] === sp.style || x[4]?.some(c => c[0] === sp.style));
        if (top && mine !== 0) { ph.styles = hs.slice(0, 5); out.push({what: "Hairstyle", before: sp.sname ? wearName(sp.sname) : "The game's", after: wearName(top[1]), apply: s => { s.style = top[0]; s.sname = top[1].slice(0, 120); }}); }
      } catch (er) { console.warn("closer matches, hair:", er); }
      try {
        say?.("Comparing the outfits…");
        const os = await closestOutfits(ph, pct => say?.(`Comparing the outfits: ${pct}%`)), top = os[0];
        if (top && top[0] !== sp.outfit && (!sp.outfit || os.findIndex(x => x[0] === sp.outfit) !== 0)) { ph.outfits = os.slice(0, 5); out.push({what: "Clothes", before: sp.oname ? wearName(sp.oname) : "The game's", after: wearName(top[1]), apply: s => wearFound(s, top[0], top[1], top[4], top[5])}); }
      } catch (er) { console.warn("closer matches, clothes:", er); }
    }
    return out;
  }
  // (Phase 4b, item 12) The game's age lines (aging1-3), for adults and elders, chosen by the player: reading them from
  // the photo was measured and is too weak to set them (STAGE_LEDGER)
  const AGE_LINES = [[1, "Light"], [2, "Medium"], [3, "Strong"]];
  function ageLinesHtml(ph, sp) {
    if (!["Adult", "Elder"].includes(ph.age || "Adult")) return "";
    return `<div class="sc-tools"><label class="sc-check"><input type="checkbox" id="scPhAgeOn"${sp.agel ? " checked" : ""}> Age lines</label>`
      + `<select id="scPhAgeL" aria-label="How strong the age lines are"${sp.agel ? "" : " disabled"}>${AGE_LINES.map(([k, t]) => `<option value="${k}"${k === (sp.agel || 1) ? " selected" : ""}>${t}</option>`).join("")}</select></div>`;
  }
  // (Phase 4b, item 11) A mark added by a click on the photo: its kind chosen first, its size a share of the face's
  // height (as the finder's marks are, measured on the 13 Dec marks set: moles 1-3%, freckles spread over about 8%), its
  // colour the darkest quarter round the click (a birthmark: the whole patch), its place in words as the finder's
  const MARK_ADD = {mole: {len: 0.022, wid: 0.022}, freckles: {rad: 0.08, n: 16}, scar: {len: 0.08, wid: 0.008}, birthmark: {len: 0.07, wid: 0.045}};
  async function photoMarkAt(ph, kind, x, y) {
    const W = ph.src.width, H = ph.src.height, L = ph.L, P = L.map(q => [q.x * W, q.y * H]), face = Math.hypot(P[10][0] - P[152][0], P[10][1] - P[152][1]);
    const X = x * W, Y = y * H, R = Math.max(2, Math.round((kind === "birthmark" ? 0.03 : 0.012) * face));
    const px = ph.src.getContext("2d").getImageData(Math.max(0, Math.round(X) - R), Math.max(0, Math.round(Y) - R), 2 * R + 1, 2 * R + 1).data, all = [];
    for (let i = 0; i < px.length; i += 4) all.push([0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2], px[i], px[i + 1], px[i + 2]]);
    all.sort((a, b) => a[0] - b[0]);
    const use = kind === "birthmark" ? all : all.slice(0, Math.max(1, Math.floor(all.length / 4)));
    const rgb = [1, 2, 3].map(i => use.reduce((t, v) => t + v[i], 0) / use.length), d = MARK_ADD[kind];
    const m = {k: kind, x: X, y: Y, turn: 0, len: (d.len || 0) * face, wid: (d.wid || 0) * face, rad: (d.rad || 0) * face, rgb, n: d.n || 0, where: markPlace(P, X, Y)};
    const out = marksOnHead([m], L, W, H, await headMap(ph.spec.sex, ph.age || "Adult"));
    const cu = customNow(ph.spec.sex, ph.age || "Adult"), game = cu?.game?.skin?.[ph.spec.tone], hex = ph.codes?.skin;
    if (out[0] && game && /^#[0-9a-f]{6}$/.test(hex || "")) {   // (its colour moved from the photo's skin to the Sim's, as photoMarks does)
      const photo = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
      out[0].c = "#" + [1, 3, 5].map((i, k) => Math.max(0, Math.min(255, Math.round(parseInt(out[0].c.slice(i, i + 2), 16) / Math.max(20, photo[k]) * game[k]))).toString(16).padStart(2, "0")).join("");
    }
    return out[0] || null;
  }
  const MARK_KINDS_ADD = [["mole", "Mole"], ["freckles", "Freckles"], ["scar", "Scar"], ["birthmark", "Birthmark"]];
  function marksHtml(ph, sp) {
    const all = sp.marks || [], list = all.map((m, i) => [m, i]).filter(([m]) => m.k !== "undereye"), find = PH.marksFind ?? PHOTO_MARKS_FIND, full = all.length >= 40;
    const add = ph.L ? `<div class="sc-tools">${ph.markPick ? `<span class="hint" aria-live="polite">Click the ${esc(MARK_KINDS_ADD.find(k => k[0] === ph.markPick)?.[1].toLowerCase() || "mark")} in the photo.</span><button type="button" class="btn small" id="scPhMarkNo">Cancel</button>`
      : `<select id="scPhMarkKind" aria-label="Kind of mark">${MARK_KINDS_ADD.map(([k, t]) => `<option value="${k}"${k === (ph.markKind || "mole") ? " selected" : ""}>${t}</option>`).join("")}</select><button type="button" class="btn small" id="scPhMarkAdd" title="Click the photo where the mark is"${(sp.marks || []).length >= 40 ? " disabled" : ""}>Add from the photo</button>`}</div>` : "";
    // (16 Dec 2026) marks placed by hand on a picture of their face, with or without a photo
    const hand = ph.hand ? `<div class="sc-phhand"><canvas id="scPhHandCv" width="${HAND_SIZE}" height="${HAND_SIZE}" tabindex="0" aria-label="Their face. Click where the mark goes, or use the arrow keys and Enter."></canvas>`
        + `<div class="sc-tools"><select id="scPhHandKind" aria-label="Kind of mark">${MARK_KINDS_ADD.map(([k, t]) => `<option value="${k}"${k === (ph.handKind || "mole") ? " selected" : ""}>${t}</option>`).join("")}</select>`
        + `<select id="scPhHandSize" aria-label="Size of mark">${HAND_SCALE.map(([k, t]) => `<option value="${k}"${k === (ph.handScale || "m") ? " selected" : ""}>${t}</option>`).join("")}</select>`
        + `<label class="sc-check" title="Set from their skin until you choose a colour"><input type="color" id="scPhHandCol" value="${/^#[0-9a-f]{6}$/.test(ph.handCol || "") ? ph.handCol : "#6b4a3e"}"> Colour</label>`
        + (ph.handColSet ? `<button type="button" class="btn small" id="scPhHandAuto" title="Each mark's colour from their skin again">From their skin</button>` : "")
        + `<button type="button" class="btn small" id="scPhHandDone">Done</button></div>`
        + `<p class="hint" aria-live="polite">${esc(ph.handSay || (full ? "That's the most marks a Sim can have." : "Click their face where the mark goes."))}</p></div>`
      : `<div class="sc-tools"><button type="button" class="btn small" id="scPhHand" title="Click their face to add moles and other marks"${full ? " disabled" : ""}>Place on their face</button></div>`;
    return `<div class="sc-phmarks"><p class="hint">${list.length ? "Skin marks. Untick any to leave it off." : ph.marksLooked ? "No skin marks found in the photo." : ph.L ? "Moles, freckles, scars and birthmarks: choose one and click it in the photo, or place it on their face." : "Moles, freckles, scars and birthmarks can be placed on their face."}</p>`
      + list.map(([m, i]) => `<div class="sc-phmark"><label class="sc-check"><input type="checkbox" id="scPhMark-${i}"${m.off ? "" : " checked"}> ${esc(markName(m))}</label><button type="button" class="btn small" data-ph-mark-del="${i}" aria-label="Remove ${esc(markName(m).toLowerCase())}">Remove</button></div>`).join("") + add + hand
      + (ph.L && find ? `<div class="sc-tools"><button type="button" class="btn small" id="scPhMarksFind" title="Looks for moles, freckles, scars and birthmarks in the photo"${ph.finding ? " disabled" : ""}>${list.length || ph.marksLooked ? "Find skin marks again" : "Find skin marks"}</button></div>` : "") + `</div>`
      + underEyeHtml(ph, sp);
  }
  // ---- (16 Dec 2026) The colour under the eyes, from the photo or chosen, and marks placed by hand on the face.
  // Under each eye: the band between MediaPipe's first and third rings below the lid (the lid's own ring left out, as
  // the lashes read dark), against a patch of the cheek below it. Both are kept as marks of kind "undereye"
  // (studio_server.MARK_KINDS), a wide soft patch, so they're drawn, shared and put in the game as the other marks are.
  // Light from above shades the eye sockets in most photos, so the reading is shown, never used until it's chosen.
  const UE_RINGS = [[[130, 25, 110, 24, 23, 22, 26, 112, 243], [143, 111, 117, 118, 119, 120, 121, 128, 245], 205],
                    [[359, 255, 339, 254, 253, 252, 256, 341, 463], [372, 340, 346, 347, 348, 349, 350, 357, 465], 425]];
  const UE_LOOK = [[0.35, "Light"], [0.55, "Medium"], [0.8, "Strong"]], UE_TINT = [0.78, 0.72, 0.8], UE_PHOTO_A = 0.85;
  const UE_PHOTO = "under the eyes as in the photo", UE_HAND = "under the eyes";
  const median = a => { const s = [...a].sort((x, y) => x - y); return s.length ? s[s.length >> 1] : NaN; };
  // the photo's colour under the eyes against the cheek's: {dL: how much darker (CIE L*), ratio: [r, g, b] under over
  // cheek}, or null when the face is too small or the areas can't be read
  function underEyeRead(src, L) {
    const W = src.width, H = src.height, P = L.map(q => [q.x * W, q.y * H]), face = Math.hypot(P[10][0] - P[152][0], P[10][1] - P[152][1]);
    if (face < 60) return null;
    const g = src.getContext("2d", {willReadFrequently: true}), under = [], cheek = [];
    const take = (pts, out, test) => {
      const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
      const x0 = Math.max(0, Math.floor(Math.min(...xs))), y0 = Math.max(0, Math.floor(Math.min(...ys))), x1 = Math.min(W - 1, Math.ceil(Math.max(...xs))), y1 = Math.min(H - 1, Math.ceil(Math.max(...ys)));
      if (x1 <= x0 || y1 <= y0) return;
      const w = x1 - x0 + 1, d = g.getImageData(x0, y0, w, y1 - y0 + 1).data;
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) if (test(x + 0.5, y + 0.5)) { const o = 4 * ((y - y0) * w + x - x0); out.push([d[o], d[o + 1], d[o + 2]]); }
    };
    for (const [top, low, ck] of UE_RINGS) {
      const poly = [...top.map(k => P[k]), ...[...low].reverse().map(k => P[k])], c = P[ck], r = face * 0.045;
      take(poly, under, (x, y) => inPoly(x, y, poly));
      take([[c[0] - r, c[1] - r], [c[0] + r, c[1] + r]], cheek, (x, y) => Math.hypot(x - c[0], y - c[1]) <= r);
    }
    if (under.length < 20 || cheek.length < 20) return null;
    const med = px => [0, 1, 2].map(i => median(px.map(p => p[i]))), u = med(under), c = med(cheek);
    return {dL: +(toLab(c.map(v => v / 255))[0] - toLab(u.map(v => v / 255))[0]).toFixed(1), ratio: u.map((v, i) => +Math.min(1.1, Math.max(0.4, v / Math.max(1, c[i]))).toFixed(3))};
  }
  // their skin's colour: a custom skin's, else the game tone's (its texture's mean), else the tone's colour by area
  function simSkinRgb(sp, cu) {
    const own = sp.skin && cu?.skin?.find(x => x.id === sp.skin)?.rgb, game = cu?.game?.skin?.[sp.tone];
    const lab = AREA_SKIN_LAB[sp.tone], c = own || game || (lab && (h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)))(fromLab(lab)));
    return c ? c.slice(0, 3).map(Number) : [200, 160, 135];
  }
  const hexOf = rgb => "#" + rgb.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
  // the two patches under the eyes on the head's texture: the ends, middle and depth of each eye's band found on the
  // texture as a photo's marks are (headMap's own face points standing in for a photo's), and the patch's size and
  // turn taken from those points' own places there (a triangle's stretch, as marksOnHead uses for a small mark, is too
  // rough over a band this wide)
  function underEyeMarks(map, rgb, a, where) {
    const P = map.L, L = P.map(p => ({x: p[0] / PH_SIZE, y: p[1] / PH_SIZE})), out = [];
    const onTex = pts => marksOnHead(pts.map(([x, y]) => ({k: "mole", x, y, turn: 0, len: 1, wid: 1, rgb: [0, 0, 0], n: 0})), L, PH_SIZE, PH_SIZE, map, true);
    for (const [top, low] of UE_RINGS) {
      const mid = k => [(P[top[k]][0] + P[low[k]][0]) / 2, (P[top[k]][1] + P[low[k]][1]) / 2], n = top.length;
      const got = onTex([mid(0), mid(n - 1), mid(n >> 1), P[top[n >> 1]], P[low[n >> 1]]]);
      if (got.length !== 5) continue;
      const [e0, e1, c, hi, lo] = got.map(m => [m.u, m.v]), len = Math.hypot(e1[0] - e0[0], e1[1] - e0[1]), gap = Math.hypot(hi[0] - lo[0], hi[1] - lo[1]);
      if (!(len > 0 && gap > 0)) continue;
      const r = Math.min(0.08, 0.8 * gap), e = Math.max(1, Math.min(12, len / 2 / r));
      let t = Math.atan2(e1[1] - e0[1], e1[0] - e0[0]);
      if (t > Math.PI / 2) t -= Math.PI; else if (t < -Math.PI / 2) t += Math.PI;   // (a patch has no front or back)
      out.push({k: "undereye", u: c[0], v: c[1], r, e, t, c: hexOf(rgb), a, where});
    }
    // (the game's head is the same both sides, so the two are made alike: their mean size, level, at their mean
    // height; the points' own matching differs a little from eye to eye)
    if (out.length === 2) {
      const r = (out[0].r + out[1].r) / 2, e = (out[0].e + out[1].e) / 2, v = (out[0].v + out[1].v) / 2;
      for (const m of out) Object.assign(m, {r, e, v, t: 0});
    }
    return out.map(m => ({...m, u: +m.u.toFixed(4), v: +m.v.toFixed(4), r: +m.r.toFixed(5), e: +m.e.toFixed(2), t: +m.t.toFixed(3)}));
  }
  function underEyeHtml(ph, sp) {
    const src = ph.leadSrc || ph.src, L = ph.leadL || ph.L;
    if (src && L && ph.ueOf !== L) { ph.ueOf = L; try { ph.ueRead = underEyeRead(src, L); } catch (e) { ph.ueRead = null; console.warn("under the eyes:", e); } }
    if (!L) ph.ueRead = null;
    const ue = (sp.marks || []).filter(m => m.k === "undereye"), on = ue.length > 0 && !ue[0].off, photo = ue[0]?.where === UE_PHOTO, rd = ph.ueRead;
    const level = photo ? "photo" : ue.length ? String(UE_LOOK.reduce((b, l) => Math.abs(l[0] - ue[0].a) < Math.abs(b[0] - ue[0].a) ? l : b)[0]) : String(UE_LOOK[1][0]);
    const say = rd ? (rd.dL >= 8 ? "In the photo it's clearly darker under the eyes than on the cheek." : rd.dL >= 4 ? "In the photo it's a little darker under the eyes than on the cheek." : "In the photo it's about the same under the eyes as on the cheek.") : "";
    return `<div class="sc-tools"><label class="sc-check" title="Darker skin under each eye"><input type="checkbox" id="scPhUeOn"${on ? " checked" : ""}> Shadow under the eyes</label>`
      + `<select id="scPhUeL" aria-label="How strong the shadow is"${on ? "" : " disabled"}>${UE_LOOK.map(([a, t]) => `<option value="${a}"${String(a) === level ? " selected" : ""}>${t}</option>`).join("")}`
      + (rd || photo ? `<option value="photo"${photo ? " selected" : ""}>As in the photo</option>` : "") + `</select></div>`
      + (say ? `<p class="hint">${say} Light from above can shade it too.</p>` : "");
  }
  // the shadow under the eyes set to a strength (a UE_LOOK value as a string), "photo" (the photo's own colours), or
  // null (none)
  async function setUnderEye(ph, level) {
    const sp = ph.spec, rest = (sp.marks || []).filter(m => m.k !== "undereye"), kept = (sp.marks || []).filter(m => m.k === "undereye");
    if (level == null) { if (rest.length) sp.marks = rest; else delete sp.marks; return; }
    if (level === "photo" && !ph.ueRead) { if (!kept.length) throw new Error("the photo's colours under the eyes couldn't be read"); kept.forEach(m => delete m.off); return; }
    const map = await headMap(sp.sex, ph.age || "Adult"), skin = simSkinRgb(sp, customNow(sp.sex, ph.age || "Adult")), photo = level === "photo";
    const ue = underEyeMarks(map, skin.map((v, i) => v * (photo ? ph.ueRead.ratio[i] : UE_TINT[i])), photo ? UE_PHOTO_A : +level, photo ? UE_PHOTO : UE_HAND);
    if (ue.length !== 2) throw new Error("the eyes weren't found on the game's head");
    sp.marks = [...rest.slice(0, 38), ...ue];
  }
  // Placing by hand: their face drawn front on (no hair, so the forehead can be reached), as a camera in front sees it;
  // the front-most triangle of the face under the click gives the place on the face's texture, and that triangle's
  // stretch the mark's size and turn there. Sizes are a share of the face's height (MARK_ADD, the photo's own), times
  // Small, Medium or Large; the colour their skin's at the click, darker (a scar a little lighter), until one is chosen.
  const HAND_SIZE = 320, HAND_SCALE = [["s", "Small", 0.6], ["m", "Medium", 1], ["l", "Large", 1.6]];
  const HAND_TINT = {mole: [0.45, 0.38, 0.35], freckles: [0.75, 0.62, 0.52], scar: [1.06, 0.98, 0.98], birthmark: [0.78, 0.56, 0.52]};
  const HAND_A = {mole: 0.75, freckles: 0.55, scar: 0.6, birthmark: 0.4};
  async function handView(ph) {
    const got = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene.hood)}&age=${ph.age}&spec=${encodeURIComponent(JSON.stringify(ph.spec))}`);
    if (got?.error) throw new Error(got.error);
    const map = await headMap(ph.spec.sex, ph.age || "Adult").catch(() => null) || {opts: {}};
    const h = await drawHead(got.face, HAND_SIZE, {...map.opts, asSeen: true});
    let L = null;
    try { L = (await (await faceModelOnce()).detect(h.cv)).faceLandmarks?.[0] || null; } catch (e) { console.warn("placing marks: the face points", e); }
    return {entry: got.face, h, cv: h.cv, asSeen: true, L};
  }
  function handMarkAt(view, kind, x, y, o = {}) {   // x, y: 0-1 across the picture as shown
    const f = view.entry.face, h = view.h, U = b64(f.uv, Float32Array), T = b64(f.tri, f.tri32 ? Uint32Array : Uint16Array), size = view.size || HAND_SIZE;
    const px = (view.asSeen ? 1 - x : x) * size, py = y * size;
    let best = null;
    for (let t = 0; t < T.length; t += 3) {
      const a = T[t], b = T[t + 1], c = T[t + 2], ax = h.sx[a], ay = h.sy[a], bx = h.sx[b], by = h.sy[b], qx = h.sx[c], qy = h.sy[c];
      const area = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax);
      if (Math.abs(area) < 1e-6) continue;
      const w0 = ((bx - px) * (qy - py) - (by - py) * (qx - px)) / area, w1 = ((qx - px) * (ay - py) - (qy - py) * (ax - px)) / area, w2 = 1 - w0 - w1;
      if (w0 < 0 || w1 < 0 || w2 < 0) continue;
      const z = w0 * h.sz[a] + w1 * h.sz[b] + w2 * h.sz[c];
      if (!best || z > best.z) best = {a, b, c, w0, w1, w2, z};
    }
    if (!best) return null;
    const {a, b, c, w0, w1, w2} = best, uv = v => [U[2 * v], U[2 * v + 1]], ua = uv(a), ub = uv(b), uc = uv(c);
    const p1 = [h.sx[b] - h.sx[a], h.sy[b] - h.sy[a]], p2 = [h.sx[c] - h.sx[a], h.sy[c] - h.sy[a]], q1 = [ub[0] - ua[0], ub[1] - ua[1]], q2 = [uc[0] - ua[0], uc[1] - ua[1]];
    const dp = p1[0] * p2[1] - p1[1] * p2[0];
    if (Math.abs(dp) < 1e-9) return null;
    // (picture to texture: J = [uv(b)-uv(a), uv(c)-uv(a)] times the inverse of [b-a, c-a]; its columns carry a step
    // across and a step down the picture onto the texture)
    const tA = [(q1[0] * p2[1] - q2[0] * p1[1]) / dp, (q1[1] * p2[1] - q2[1] * p1[1]) / dp], tC = [(q2[0] * p1[0] - q1[0] * p2[0]) / dp, (q2[1] * p1[0] - q1[1] * p2[0]) / dp];
    const d = MARK_ADD[kind], face = (o.face || size * 0.5) * (o.scale || 1), fr = kind === "freckles";
    const la = Math.hypot(...tA) * (fr ? d.rad : d.len / 2) * face, lc = Math.hypot(...tC) * (fr ? d.rad : d.wid / 2) * face;
    const r = Math.max(0.0005, Math.min(0.08, fr ? Math.max(la, lc) : Math.min(la, lc))), e = fr ? 1 : Math.max(1, Math.min(12, Math.max(la, lc) / Math.max(1e-6, Math.min(la, lc))));
    const along = la >= lc ? tA : tC, u = w0 * ua[0] + w1 * ub[0] + w2 * uc[0], v = w0 * ua[1] + w1 * ub[1] + w2 * uc[1];
    return {k: kind, u: +Math.max(0, Math.min(1, u)).toFixed(4), v: +Math.max(0, Math.min(1, v)).toFixed(4), r: +r.toFixed(5), e: +e.toFixed(2), t: +Math.atan2(along[1], along[0]).toFixed(3),
      c: /^#[0-9a-f]{6}$/.test(o.hex || "") ? o.hex : "#6b4a3e", a: HAND_A[kind] ?? 0.6, ...(fr ? {n: d.n} : {}), ...(o.where ? {where: o.where} : {})};
  }
  // their skin at a point of the picture: a 5 x 5 patch's mean
  function pictureSkin(cv, x, y) {
    const X = Math.max(2, Math.min(cv.width - 3, Math.round(x * cv.width))), Y = Math.max(2, Math.min(cv.height - 3, Math.round(y * cv.height)));
    const d = cv.getContext("2d", {willReadFrequently: true}).getImageData(X - 2, Y - 2, 5, 5).data, m = [0, 0, 0];
    for (let i = 0; i < d.length; i += 4) for (let k = 0; k < 3; k++) m[k] += d[i + k] / 25;
    return m;
  }
  // the picture of their face into the settings' canvas, with the keyboard's aim when it's in use
  function paintHand(set, ph) {
    const c = set.querySelector("#scPhHandCv"), v = ph.handView;
    if (!c || !v) return;
    const g = c.getContext("2d");
    g.drawImage(v.cv, 0, 0, c.width, c.height);
    if (ph.handAim) {
      const [x, y] = ph.handAim, X = x * c.width, Y = y * c.height;
      g.strokeStyle = "#fff"; g.lineWidth = 3; g.beginPath(); g.moveTo(X - 9, Y); g.lineTo(X + 9, Y); g.moveTo(X, Y - 9); g.lineTo(X, Y + 9); g.stroke();
      g.strokeStyle = "#000"; g.lineWidth = 1; g.stroke();
    }
  }
  // (Phase 4b, item 23) The photo's cheek, hair and eye beside the colours chosen for them, to check before saving;
  // with (item 21) a click on something white or grey to even the light, and (item 24) a note when none of the game's
  // four hair colours is close to the photo's
  const HAIR_FAR = 19;   // (CIE76 from the nearest of the game's four, middle tones: the tuning exam's 95th percentile, 18.9; 17.4 held back; 7% of Monk photos)
  function fromLab([L, a, b]) {
    const fy = (L + 16) / 116, fx = fy + a / 500, fz = fy - b / 200, inv = t => t ** 3 > 216 / 24389 ? t ** 3 : (116 * t - 16) / (24389 / 27);
    const X = inv(fx) * 0.95047, Y = inv(fy), Z = inv(fz) * 1.08883;
    const r = 3.2406 * X - 1.5372 * Y - 0.4986 * Z, g = -0.9689 * X + 1.8758 * Y + 0.0415 * Z, bl = 0.0557 * X - 0.204 * Y + 1.057 * Z;
    const gam = v => { v = Math.max(0, Math.min(1, v)); return Math.round(255 * (v > 0.0031308 ? 1.055 * v ** (1 / 2.4) - 0.055 : 12.92 * v)); };
    return "#" + [r, g, bl].map(v => gam(v).toString(16).padStart(2, "0")).join("");
  }
  function chosenColours(sp, cu) {
    const rgbHex = c => c && "#" + c.slice(0, 3).map(v => Math.round(v).toString(16).padStart(2, "0")).join("");
    const sk = sp.skin && cu?.skin?.find(x => x.id === sp.skin), ey = sp.eyeg && cu?.eye?.find(x => x.id === sp.eyeg), hr = sp.hairg && cu?.hair?.find(x => x.id === sp.hairg);
    const htab = (PH.hairMid ?? PHOTO_HAIR_MID) ? GAME_HAIR_LAB_MID : GAME_HAIR_LAB;
    return {cheek: rgbHex(sk?.rgb) || (AREA_SKIN_LAB[sp.tone] && fromLab(AREA_SKIN_LAB[sp.tone])),
            hair: rgbHex(hr?.rgb) || (htab[sp.hair] && fromLab(htab[sp.hair])),
            eye: rgbHex(ey?.rgb) || (AREA_EYE_LAB[sp.eye] && fromLab(AREA_EYE_LAB[sp.eye]))};
  }
  function colourCheckHtml(ph, sp, cu) {
    const ch = chosenColours(sp, cu), sw = c => `<span class="sc-phsw" style="background:${c}"></span>`;
    const rows = [["cheek", "Cheek"], ["hair", "Hair"], ["eye", "Eye"]].filter(([k]) => ch[k]).map(([k, t]) =>
      `<div class="sc-phcc"><canvas data-ph-crop="${k}" width="40" height="40" aria-hidden="true"></canvas>${sw(ch[k])}<span>${t}</span></div>`).join("");
    const far = ph.hairGap > HAIR_FAR && !sp.hairg && !ph.age?.startsWith("Elder");
    return `<div class="sc-phccs" role="group" aria-label="The photo beside the colours chosen"><p class="hint">The photo (left) beside the colour chosen (right). Light in the photo can make them look different.</p><div class="sc-phccrow">${rows}</div>`
      + `<div class="sc-tools">${ph.refPick ? `<span class="hint" aria-live="polite">Click something white or grey in the photo.</span><button type="button" class="btn small" id="scPhRefNo">Cancel</button>`
        : `<button type="button" class="btn small" id="scPhRef" title="Evens the photo's light, for truer colours">Click something white or grey</button>`
          + (ph.ref ? `<button type="button" class="btn small" id="scPhRefOff" title="Reads the colours without it">Forget the white point</button>` : "")}</div>`
      + (far ? `<p class="hint sc-phfar">None of the game's four hair colours is close to the photo's. Save, then use <strong>Hair in the photo's colour</strong> under In the game to make it.</p>` : "")
      + `</div>`;
  }
  function drawColourCrops(box, ph) {
    const src = ph.leadSrc || ph.src, L = ph.leadL || ph.L;
    if (!src || !L) return;
    const W = src.width, H = src.height, P = k => [L[k].x * W, L[k].y * H], face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]);
    const ir = L.length > 471 ? Math.hypot(P(469)[0] - P(471)[0], P(469)[1] - P(471)[1]) / 2 : face * 0.02;
    const at = {cheek: [...P(205), face * 0.06], hair: [P(10)[0], P(10)[1] - face * 0.14, face * 0.07], eye: [...(L.length > 468 ? P(468) : P(159)), Math.max(2, ir * 1.3)]};
    for (const c of box.querySelectorAll("[data-ph-crop]")) {
      const [x, y, r] = at[c.dataset.phCrop] || [], g = c.getContext("2d");
      if (r) g.drawImage(src, x - r, y - r, 2 * r, 2 * r, 0, 0, c.width, c.height);
    }
  }
  function photoCheckHtml(ph) {
    if (!fromPhoto(ph) && !ph.check && !ph.checkUndo) return "";   // (N1: nothing to match a Sim made without a photo to)
    const rows = (ph.check || []).map((c, i) => `<label class="sc-check"><input type="checkbox" id="scPhCheck-${i}" checked> ${esc(c.what)}: ${esc(c.before)} → ${esc(c.after)}</label>`).join("");
    return `<div class="sc-tools"><button type="button" class="btn small" id="scPhCheck" title="Looks again at hairstyles, clothes, colours and make-up available now"${ph.finding ? " disabled" : ""}>Check for closer matches</button>`
      + (ph.checkUndo ? `<button type="button" class="btn small" id="scPhCheckBack">Put back</button>` : "") + `</div>`
      + (rows ? `<div class="sc-phcheck"><p class="hint">Before → after. Untick any to leave as it is.</p>${rows}<div class="sc-tools"><button type="button" class="btn small primary" id="scPhCheckUse">Use the ticked ones</button><button type="button" class="btn small" id="scPhCheckNo">Keep as they are</button></div></div>` : "");
  }
  async function photoColours(cv, L, custom = null, opts = {}) {
    const g = cv.getContext("2d"), W = cv.width, H = cv.height;
    const at = (x, y, r) => {
      const x0 = Math.max(0, Math.round(x - r)), y0 = Math.max(0, Math.round(y - r)), w = Math.max(1, Math.min(W - x0, Math.round(2 * r))), h = Math.max(1, Math.min(H - y0, Math.round(2 * r)));
      const d = g.getImageData(x0, y0, w, h).data, s = [0, 0, 0];
      for (let k = 0; k < d.length; k += 4) { s[0] += d[k]; s[1] += d[k + 1]; s[2] += d[k + 2]; }
      return s.map(v => v / (d.length / 4) / 255);
    };
    const P = k => [L[k].x * W, L[k].y * H], face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]);
    const lum = c => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    const skin = [50, 280, 151].map(k => at(...P(k), face * 0.03)).reduce((s, c) => s.map((v, i) => v + c[i] / 3), [0, 0, 0]);
    const top = P(10);
    let hc = at(top[0], top[1] - face * 0.12, face * 0.04), from = "spots", hairLo = null, hairMid = null, skinSeg = null, areas = null;
    try {
      const seg = await segModel(), res = await seg.segment(cv), mk = res.categoryMask;
      try {
        const MW = mk.width, MH = mk.height, cls = mk.getAsUint8Array(), px = g.getImageData(0, 0, W, H).data;
        const xs = L.slice(0, 468).map(p => p.x * W), ys = L.slice(0, 468).map(p => p.y * H);
        const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), fw = x1 - x0;
        const pick = (bx0, by0, bx1, by1, want, lo = 0.55, hi = 0.9) => {
          const out = [[], [], []], st = Math.max(1, Math.round((bx1 - bx0) / 90));
          for (let y = Math.max(0, Math.round(by0)); y < Math.min(H, by1); y += st) for (let x = Math.max(0, Math.round(bx0)); x < Math.min(W, bx1); x += st) {
            if (cls[Math.min(MH - 1, Math.floor(y * MH / H)) * MW + Math.min(MW - 1, Math.floor(x * MW / W))] !== want) continue;
            const o = (y * W + x) * 4; out[0].push(px[o]); out[1].push(px[o + 1]); out[2].push(px[o + 2]);
          }
          if (out[0].length < 40) return null;
          // (the lit part, as the eye takes a colour: the 55th to 90th brightest, past shadow and short of shine)
          const ord = out[0].map((_, i) => i).sort((p, q) => (0.2126 * out[0][p] + 0.7152 * out[1][p] + 0.0722 * out[2][p]) - (0.2126 * out[0][q] + 0.7152 * out[1][q] + 0.0722 * out[2][q]));
          const use = ord.slice(Math.floor(ord.length * lo), Math.max(Math.floor(ord.length * lo) + 1, Math.floor(ord.length * hi)));
          return [0, 1, 2].map(c => use.reduce((t, i) => t + out[c][i], 0) / use.length / 255);
        };
        const hr = pick(x0 - 0.6 * fw, y0 - 0.6 * (y1 - y0), x1 + 0.6 * fw, y1 + 0.4 * (y1 - y0), 1);   // (round this head, not someone else's)
        if (hr) { hc = hr; from = "segmenter"; }
        // (0.69, B10 measuring) the hair's darker half, past the shine, and the face's skin as the segmenter finds it
        hairLo = pick(x0 - 0.6 * fw, y0 - 0.6 * (y1 - y0), x1 + 0.6 * fw, y1 + 0.4 * (y1 - y0), 1, 0.2, 0.5);
        // (Phase 4b, item 25) the hair's middle tones, past both shadow and shine
        hairMid = pick(x0 - 0.6 * fw, y0 - 0.6 * (y1 - y0), x1 + 0.6 * fw, y1 + 0.4 * (y1 - y0), 1, PH.hairMidLo ?? HAIR_MID[0], PH.hairMidHi ?? HAIR_MID[1]);
        skinSeg = pick(x0, y0, x1, y1, 3, 0.3, 0.7);
        areas = colourAreas(px, W, H, P, face, L, (x, y) => cls[Math.min(MH - 1, Math.floor(y * MH / H)) * MW + Math.min(MW - 1, Math.floor(x * MW / W))]);
      } finally { mk?.close?.(); res?.close?.(); }
    } catch (e) { console.warn("photo colours: the segmenter", e); }
    const ls = lum(skin);
    let tone = ls > 0.62 ? 1 : ls > 0.47 ? 2 : ls > 0.3 ? 3 : 4;
    let eye = "dkbrown", ec = null;
    if (L.length > 473) {
      const ir = Math.hypot(P(469)[0] - P(471)[0], P(469)[1] - P(471)[1]) / 2;
      ec = [468, 473].map(k => at(...P(k), Math.max(1, ir * 0.45))).reduce((s, c) => s.map((v, i) => v + c[i] / 2), [0, 0, 0]);
      const le = lum(ec), sat = Math.max(...ec) - Math.min(...ec);
      eye = le < 0.12 ? "dkbrown" : ec[2] > ec[0] + 0.03 ? (le > 0.4 ? "ltblue" : "dkblue") : ec[1] > ec[0] && ec[1] > ec[2] ? "green" : sat < 0.06 && le > 0.3 ? "gray" : "dkbrown";
    }
    const [hl, ha, hb] = toLab(hc), hcr = Math.hypot(ha, hb), hh = (Math.atan2(hb, ha) * 180 / Math.PI + 360) % 360;
    let hair = hl < HAIR_LAB.black ? "black" : hcr > HAIR_LAB.redC && (hh < 45 || hh > 300) ? "red" : hl > HAIR_LAB.blondL && hh > 55 && hh < 105 ? "blond" : "brown";
    let grey = hcr < 2.5 && hl > 26;   // (grey: no colour at all; black hair lit by the room keeps a little (the portraits' 2.6-3.3))
    // (0.69, B10 measuring) the whites of the eyes, halfway between each iris and the eye's corners: a white the light
    // falls on, to even the light with
    let white = null;
    if (L.length > 473) {
      const ir = Math.hypot(P(469)[0] - P(471)[0], P(469)[1] - P(471)[1]) / 2;
      const spots = [[468, 33], [468, 133], [473, 362], [473, 263]].map(([c, e]) => { const a = P(c), b = P(e); return at((a[0] + 1.25 * b[0]) / 2.25, (a[1] + 1.25 * b[1]) / 2.25, Math.max(1, ir * 0.25)); });
      white = spots.sort((p, q) => lum(q) - lum(p)).slice(0, 2).reduce((s, c) => s.map((v, i) => v + c[i] / 2), [0, 0, 0]);   // (the two brightest: an eyelid or lashes darken the rest)
    }
    // (0.69, B10) matched to the game's own colours as Studio draws them (the colour exam's means): the hair's darker
    // half, past the shine; the face's skin as the segmenter finds it, evened by the whites of the eyes when they're
    // seen clearly (brighter than the skin and nearly colourless: a smile or an eyelid hides them in most photos)
    const near = (f, C, wl = 0.3) => Object.keys(C).reduce((b, k) => { const c = C[k], d = wl * (f[0] - c[0]) ** 2 + (f[1] - c[1]) ** 2 + (f[2] - c[2]) ** 2; return d < b[1] ? [k, d] : b; }, ["", Infinity])[0];
    const gameCols = PH.gameColours ?? PHOTO_GAME_COLOURS;   // (the bench can set the old rule back, to compare)
    // (Phase 4b, item 25) the hair from its middle tones (HAIR_MID) against the game's read the same way, or from its
    // darker half as before (PH.hairMid, measuring)
    const midHair = (PH.hairMid ?? PHOTO_HAIR_MID) && hairMid, HTAB = midHair ? GAME_HAIR_LAB_MID : GAME_HAIR_LAB;
    let hairC = midHair ? hairMid : hairLo;
    const hairPick = () => { const h = near(toLab(hairC), HTAB); grey = h === "grey"; hair = grey ? near(toLab(hairC), Object.fromEntries(Object.entries(HTAB).filter(([k]) => k !== "grey"))) : h; };
    if (gameCols && hairC) hairPick();
    if ((PH.gameSkin ?? PHOTO_GAME_SKIN) && skinSeg) {   // (off: see PHOTO_GAME_SKIN)
      const lw = white && toLab(white), lk = toLab(skinSeg), even = lw && lw[0] >= lk[0] && Math.hypot(lw[1], lw[2]) <= 10;
      tone = +near(even ? toLab(skinSeg.map((v, i) => v / Math.max(0.05, white[i]) * 0.8)) : lk, even ? GAME_SKIN_LAB_EVEN : GAME_SKIN_LAB);
    }
    // (0.69b) the area reader: skin, eyes and the whites of the eyes read area by area (colourAreas), the light evened
    // by the whites when they're seen clearly, each matched to the game's own as Studio draws them; and each read
    // colour given as a colour code
    const ac = areas && areaColours(areas, opts.ref);
    if (ac?.cast && hairC) {   // (13 Dec 2026: the hair under the same light as the skin, evened the same way; Phase 4b: or by the clicked white or grey)
      const lin = v => v > 0.04045 ? ((v + 0.055) / 1.055) ** 2.4 : v / 12.92, gam = v => { v = Math.max(0, Math.min(1, v)); return v > 0.0031308 ? 1.055 * v ** (1 / 2.4) - 0.055 : 12.92 * v; };
      const y = c => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2], l0 = hairC.slice(0, 3).map(lin), t = l0.map((v, i) => v / ac.cast[i]), k = y(t) > 0 ? y(l0) / y(t) : 1;
      hairC = t.map(v => gam(v * k)).concat(hairC.slice(3));
      if (gameCols) hairPick();
    }
    if (ac) {
      if (ac.skin && (PH.areaSkin ?? PHOTO_AREA_SKIN)) tone = +near(toLab(ac.skin), AREA_SKIN_LAB);
      if (ac.eye && (PH.areaEyes ?? PHOTO_AREA_EYES)) eye = ac.irisL < 12 ? "dkbrown" : near(toLab(ac.eye), AREA_EYE_LAB, 1);   // (too dark to tell: dark brown)
    }
    // (1221) then the whole face has its say: the skin tone, and whether hair is grey, black or brown (blond and red stay
    // the pixels'). Where the player clicked a white or grey the hair stays the pixels', evened by it; the click doesn't
    // even the skin (PHOTO_REF_MODE), so the skin tone is the whole face's all the same.
    let whole = null, pixels = 0;
    if ((PH.look ?? PHOTO_LOOK) && opts.look !== false && (skinSeg || ac?.skin)) {
      try {
        const read = {seg: toLab(skinSeg || ac.skin), skin: toLab(ac?.skin || skinSeg), hair: toLab(hairC || hc)};
        whole = PH.look === "keep" ? {feats: await wholeFeatures(cv, L), read} : await wholeGuess(cv, L, read);   // ("keep": the numbers kept, for measuring)
        if (whole.tone) {
          pixels = ac?.skin ? tone : 0; tone = whole.tone;
          if (!opts.ref) {
            // (1578: for a Sim the player made an elder, hair the pixels call blond is grey when the whole face says grey before blond. Not for
            // everyone: on the labelled photos left out of the fit it found no more grey hair and lost two blonds in 45)
            grey = whole.grey || opts.age === "Elder" && hair === "blond" && whole.greyer;
            if (!grey && hair !== "red" && !(hair === "blond" && whole.light)) hair = whole.dark;
          }
        }
      } catch (e) { console.warn("photo colours: the whole face", e); }
    }
    const hex = c => c && "#" + c.slice(0, 3).map(v => Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16).padStart(2, "0")).join("");
    const codes = ac ? {skin: hex(ac.skin), eye: hex(ac.eye), hair: hex(hairC || hc), evened: ac.evened, ...(ac.byRef ? {ref: true} : {})} : null;
    const r3 = c => c && c.map(v => +v.toFixed(3));
    // (Phase 2, 2.1) a custom skin, eye or hair colour when one is clearly nearer the photo than the game's (custom: the
    // photo Sim's custom table, given by the caller)
    const cus = {};
    if (custom && (PH.customColours ?? PHOTO_CUSTOM_COLOURS)) {
      // (1221: a custom colour only where the pixels and the whole face agree, or a wrong reading would come back this way)
      const agree = (lab, tab, chosen) => !whole?.tone || near(lab, tab) === String(chosen);
      const sk = ac?.skin && skinLitEnough(toLab(ac.skin)) && agree(toLab(ac.skin), AREA_SKIN_LAB, tone) && customColour(toLab(ac.skin), custom.skin, custom.game?.skin, AREA_SKIN_LAB, "tone", tone);
      if (sk) { cus.skin = sk.id; tone = sk.tone; }
      const ey = ac?.eye && ac.irisL >= 12 && customColour(toLab(ac.eye), custom.eye, custom.game?.eye, AREA_EYE_LAB, "eye", eye);
      if (ey) { cus.eyeg = ey.id; eye = ey.eye; }
      const hr = hairC && !grey && agree(toLab(hairC), HTAB, hair) && customColour(toLab(hairC), custom.hair, custom.game?.hair, HTAB, "hair", hair);
      if (hr) { cus.hairg = hr.id; hair = hr.hair; }
    }
    const look = {v: 1, ...(ac?.cast ? {cast: ac.cast} : {}),   // (13 Dec 2026: kept with the Sim, for things made to the photo later)
      ...(areas?.skin ? {skin: Object.fromEntries(Object.entries(areas.skin).filter(([, c]) => c && c[3] >= 20).map(([k, c]) => [k, hex(c)]))} : {})};
    return {tone, eye, hair, grey, codes, look, custom: cus, other: cus.skin ? 0 : toneOther(tone, pixels),
      raw: {skin: +ls.toFixed(3), hairLab: [hl, hcr, hh].map(v => +v.toFixed(1)), eye: r3(ec), from, skinRgb: r3(skin), hairRgb: r3(hc), white: r3(white), hairLo: r3(hairLo), hairMid: r3(hairMid), hairUsed: r3(hairC), whole, skinSeg: r3(skinSeg), areas, hairGap: hairC ? +Math.sqrt(Object.values(HTAB).reduce((b, c) => Math.min(b, (toLab(hairC)[0] - c[0]) ** 2 + (toLab(hairC)[1] - c[1]) ** 2 + (toLab(hairC)[2] - c[2]) ** 2), Infinity)).toFixed(1) : null}};
  }
  // (0.69b) The photo's colours area by area, as a colour checker reads a face: the skin in nine areas (forehead,
  // each side of it, under each eye, each cheek, the nose's bridge and the chin), each only where the segmenter
  // finds face skin (cls 3), its darkest quarter (shadow, stubble) and brightest sixth (shine) left out, and the
  // median of the rest; each iris's coloured ring inside the eyelids, the pupil, lashes and the window's reflection
  // left out; the whites of the eyes from the brightest of the eye opening round the iris; and for evening the
  // light, the picture's near-white (each channel's 99.5th percentile) and the background's middle brightness.
  // Colours are sRGB 0-1 (each [r, g, b, pixels used]).
  // (0.69b) The area reader's matching. Light is evened only by the whites of the eyes, and only when they're clearly
  // white (colour within 12 of grey, at least L* 50 and no darker than the skin): the picture's brightest pixels and a
  // colour cast taken alone did worse on real portraits. The skin's areas are combined by their median, any more than
  // 8 L* from it left out (a shadowed side, a fringe, stubble), then averaged. The game's tones and iris colours as
  // Studio draws them, read the same way (the colour exam's means, 240 photo Sims, seed 4242). Measured against the
  // single spots and thresholds it replaces, on a fresh exam (160, seed 777) and hand-labelled portraits: skin tone
  // 43% to 86% and 17 to 22 of 37; eye colour 38% to 96% and 15 to 18 of 23 (light eyes now found). Face judges no
  // worse on the ten tuning portraits (SFace 0.151 to 0.146, FaceNet 0.121 to 0.119) and better on the other 26
  // (0.118 to 0.119, 0.109 to 0.116); the drawn skin's colour gap to the photo 12.23 to 12.12 over 37. Still weak: a
  // camera exposing for a dark face against black reads it lighter (a4 as Light), dim warm light the other way.
  const PHOTO_AREA_SKIN = true, PHOTO_AREA_EYES = true;
  // (1221) the skin tone and hair colour from the whole face (wholeGuess)
  const PHOTO_LOOK = true;
  // (Phase 4b, item 21) what a clicked white or grey evens: "hairEyes" (the hair and eyes, by its colour), "cast" (the
  // skin too) or "white" (taken as white, brightness and all)
  const PHOTO_REF_MODE = "hairEyes";
  // (Phase 4b, item 25) hair read from its middle tones (between these brightness fractions, past shadow and shine),
  // matched to the game's four read the same way (GAME_HAIR_LAB_MID: the colour exam's means, 240 drawn Sims, seed 4242).
  // On the held-back exam (seed 777) 223 of 233 right against 222 for the darker half; on 367 Monk photos each person's
  // hair read the same in more of their photos (held-back half: well lit 0.85, not 0.77; poorly lit 0.78, not 0.74)
  const PHOTO_HAIR_MID = true, HAIR_MID = [0.3, 0.7];
  // (Phase 4b, item 22) with several photos, the colours are read from the best lit (its face's brightness, photoQuality's
  // light, 0-255) unless the first is within LEAD_MARGIN of it. Measured on 367 Monk photos (STAGE_LEDGER): the brighter
  // face was the well-lit photo in 95% of a person's mixed pairs; on the held-back half's pairs the tone was right 25%
  // (not 21%) and within one 67% (not 57%)
  const PHOTO_COLOUR_LEAD = true, LEAD_MARGIN = 20;
  const leadScore = q => q ? q.light : -1;
  let GAME_HAIR_LAB_MID = {black: [7.1, 0.2, 0.0], blond: [43.2, 4.2, 23.6], brown: [11.4, 7.0, 7.1], grey: [49.3, 1.7, -0.1], red: [18.7, 22.3, 24.3]};
  const AREA_SKIN_LAB = {1: [72.0, 10.4, 19.7], 2: [64.7, 11.1, 22.1], 3: [57.0, 11.6, 24.6], 4: [37.4, 10.4, 24.3]};
  const AREA_EYE_LAB = {dkblue: [31.5, 3.2, -18.7], dkbrown: [35.0, 9.1, 12.0], gray: [50.0, 0, -6.6], green: [39.1, -24.1, 8.2], ltblue: [43.3, 1.7, -23.6]};
  function areaColours(a, ref = null) {
    const lin = v => v > 0.04045 ? ((v + 0.055) / 1.055) ** 2.4 : v / 12.92, gam = v => { v = Math.max(0, Math.min(1, v)); return v > 0.0031308 ? 1.055 * v ** (1 / 2.4) - 0.055 : 12.92 * v; };
    const med = xs => { const s = [...xs].sort((p, q) => p - q); return s[s.length >> 1]; };
    const mid = vs => [0, 1, 2].map(i => med(vs.map(v => v[i])));
    const sk = Object.values(a.skin || {}).filter(v => v && v[3] >= 20);
    let skin = null;
    if (sk.length) {
      const Lm = toLab(mid(sk))[0], keep = sk.filter(v => Math.abs(toLab(v)[0] - Lm) <= 8);
      const k = keep.length ? keep : sk;
      skin = [0, 1, 2].map(i => k.reduce((t, v) => t + v[i], 0) / k.length);
    }
    const sc = (a.sclera || []).filter(v => v && v[3] >= 15);
    let white = sc.length ? mid(sc) : null;
    if (white) { const w = toLab(white); if (Math.hypot(w[1], w[2]) > 12 || w[0] < Math.max(50, sk.length ? toLab(mid(sk))[0] : 0)) white = null; }
    // (Phase 4b, item 21) something white or grey the player clicked in the photo: its colour is the light's colour, so
    // it's taken out of every colour, the brightness kept ("cast"); or, measuring (PH.refMode "white"), it's taken as
    // white and stands for the whites of the eyes, brightness and all
    let byRef = false;
    if (ref && ref.length >= 3 && Math.max(ref[0], ref[1], ref[2]) > 0.04) {
      byRef = true;
      if ((PH.refMode ?? PHOTO_REF_MODE) === "white") white = ref.slice(0, 3);
    }
    let cast = null;
    const refMode = PH.refMode ?? PHOTO_REF_MODE;
    if (byRef && (refMode === "cast" || refMode === "hairEyes")) {
      const rl = ref.slice(0, 3).map(lin), y = 0.2126 * rl[0] + 0.7152 * rl[1] + 0.0722 * rl[2];
      if (y > 1e-4) cast = rl.map(v => Math.min(2.5, Math.max(0.4, v / y)));
      if (refMode === "cast") white = null;
    }
    const even = (c, useWhite = true) => c && (white && useWhite ? c.map((v, i) => gam(lin(v) / Math.max(1e-3, lin(white[i])) * lin(0.8)))
      : cast ? (() => { const y0 = 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]), t = c.map((v, i) => lin(v) / cast[i]), y1 = 0.2126 * t[0] + 0.7152 * t[1] + 0.0722 * t[2];
          return t.map(v => gam(v * (y1 > 0 ? y0 / y1 : 1))); })() : c);
    const ir = (a.iris || []).filter(v => v && v[3] >= 15), iris = ir.length ? mid(ir) : null;
    const hairEyes = byRef && refMode === "hairEyes";   // (the skin read as without it: by the whites of the eyes, if seen; the eyes by the clicked colour)
    return {skin: hairEyes ? (white ? even(skin) : skin) : even(skin), eye: hairEyes ? even(iris, false) : even(iris), irisL: iris ? toLab(iris)[0] : null, evened: !!white && !byRef, byRef, cast: cast && cast.map(v => +v.toFixed(3))};
  }
  // (0.70, B7) Make-up's places on a face, read as colourAreas reads skin: the lips (inside their outline, outside the
  // mouth's opening), each upper eyelid (between the lid's line and halfway to the brow) and each cheek's apple, each
  // as its CIE L*a*b* difference from the forehead's and nose's skin, so the light and the camera mostly cancel out.
  const LIP_OUT = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146];
  const LIP_IN = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95];
  const LIDS = [[[33, 246, 161, 160, 159, 158, 157, 173, 133], [46, 53, 52, 65, 55]], [[263, 466, 388, 387, 386, 385, 384, 398, 362], [276, 283, 282, 295, 285]]];
  function makeupColours(cv, L) {
    const g = cv.getContext("2d"), W = cv.width, H = cv.height, px = g.getImageData(0, 0, W, H).data;
    const P = k => [L[k].x * W, L[k].y * H], face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]);
    const inside = (poly, x, y) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; };
    const lumOf = o => 0.2126 * px[o] + 0.7152 * px[o + 1] + 0.0722 * px[o + 2];
    const take = (poly, keep, lo, hi) => {   // (pixels inside poly that keep() takes, a slice by brightness, each channel's median)
      const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]), os = [], st = Math.max(1, Math.round((Math.max(...xs) - Math.min(...xs)) / 60));
      for (let y = Math.max(0, Math.floor(Math.min(...ys))); y <= Math.min(H - 1, Math.ceil(Math.max(...ys))); y += st)
        for (let x = Math.max(0, Math.floor(Math.min(...xs))); x <= Math.min(W - 1, Math.ceil(Math.max(...xs))); x += st)
          if (inside(poly, x, y) && keep(x, y)) os.push((y * W + x) * 4);
      if (os.length < 8) return null;
      os.sort((p, q) => lumOf(p) - lumOf(q));
      const use = os.slice(Math.floor(os.length * lo), Math.max(Math.floor(os.length * lo) + 1, Math.floor(os.length * hi)));
      return [0, 1, 2].map(c => { const v = use.map(o => px[o + c]).sort((a, b) => a - b); return v[v.length >> 1] / 255; });
    };
    const disc = (k, r) => { const [cx, cy] = P(k); return [...Array(16)].map((_, i) => [cx + r * Math.cos(i * Math.PI / 8), cy + r * Math.sin(i * Math.PI / 8)]); };
    const mean = cs => { const v = cs.filter(Boolean); return v.length ? [0, 1, 2].map(i => v.reduce((t, c) => t + c[i], 0) / v.length) : null; };
    const skin = mean([151, 108, 337, 197].map(k => take(disc(k, face * 0.045), () => true, 0.25, 0.83)));
    const inner = LIP_IN.map(P);
    const lips = take(LIP_OUT.map(P), (x, y) => !inside(inner, x, y), 0.15, 0.85);
    const lids = mean(LIDS.map(([lid, brow]) => { const a = lid.map(P), b = brow.map(P);
      const mid = b.map((q, i) => { const p = a[Math.round(i * (a.length - 1) / (b.length - 1))]; return [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2]; });
      return take(a.concat(mid.reverse()), () => true, 0.3, 0.9); }));
    const cheeks = mean([205, 425].map(k => take(disc(k, face * 0.05), () => true, 0.25, 0.83)));
    if (!skin) return null;
    const ls = toLab(skin), off = c => c && toLab(c).map((v, i) => +(v - ls[i]).toFixed(2));
    // (0.70, B9) Facial hair: the moustache's place (between the nose's base and the upper lip), the chin and each
    // side of the jaw below the mouth's corners, each as its colour offset from the skin plus how speckled it is (the
    // spread of lightness between its 20th and 80th percentiles, less the skin's own), which is what stubble shows.
    const spread = (poly, keep = () => true) => {
      const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]), v = [], st = Math.max(1, Math.round((Math.max(...xs) - Math.min(...xs)) / 60));
      for (let y = Math.max(0, Math.floor(Math.min(...ys))); y <= Math.min(H - 1, Math.ceil(Math.max(...ys))); y += st)
        for (let x = Math.max(0, Math.floor(Math.min(...xs))); x <= Math.min(W - 1, Math.ceil(Math.max(...xs))); x += st)
          if (inside(poly, x, y) && keep(x, y)) v.push(lumOf((y * W + x) * 4) / 255);
      if (v.length < 8) return null;
      v.sort((p, q) => p - q);
      return v[Math.floor(v.length * 0.8)] - v[Math.floor(v.length * 0.2)];
    };
    const mid = (a, b, t = 0.5) => [P(a)[0] + (P(b)[0] - P(a)[0]) * t, P(a)[1] + (P(b)[1] - P(a)[1]) * t];
    const discAt = (c, r) => [...Array(16)].map((_, i) => [c[0] + r * Math.cos(i * Math.PI / 8), c[1] + r * Math.sin(i * Math.PI / 8)]);
    const sk = [151, 108, 337, 197].map(k => spread(disc(k, face * 0.045))).filter(v => v != null), skSpread = sk.length ? sk.reduce((t, v) => t + v, 0) / sk.length : 0;
    const area = polys => { const c = mean(polys.map(q => take(q, () => true, 0.15, 0.85))), sp = polys.map(q => spread(q)).filter(v => v != null);
      return c && sp.length ? off(c).concat(+(100 * (sp.reduce((t, v) => t + v, 0) / sp.length - skSpread)).toFixed(2)) : null; };
    const MOUSTACHE = [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 327, 326, 2, 97, 98];
    const upper = area([MOUSTACHE.map(P)]);
    const chin = area([discAt(mid(17, 152, 0.55), face * 0.06)]);
    const jaw = area([discAt(mid(61, 136, 0.55), face * 0.05), discAt(mid(291, 365, 0.55), face * 0.05)]);
    // (664) facial hair's own colour, for Beard in the photo's colour: the darkest third of each place it grows
    const dark = polys => mean(polys.map(q => take(q, () => true, 0, 0.33)));
    const hairAt = {upper: dark([MOUSTACHE.map(P)]), chin: dark([discAt(mid(17, 152, 0.55), face * 0.06)]), jaw: dark([discAt(mid(61, 136, 0.55), face * 0.05), discAt(mid(291, 365, 0.55), face * 0.05)])};
    return {skin: ls.map(v => +v.toFixed(2)), hairAt, lips: off(lips), lids: off(lids), cheeks: off(cheeks), upper, chin, jaw};
  }
  // (0.70, B7) The lipstick suggestion. The lips' offset from the skin is compared with the line bare lips follow
  // against skin lightness in real photos (makeup.json's bare.line, 37 bare portraits); what's left is matched with
  // each lipstick's drawn change from bare lips at the nearest skin tone (its seen offsets, from StudioBench.makeupSeen),
  // lightness counted at a quarter. Suggested only when it's clearly not bare (1.5 of the line's spread) and the item
  // explains it well (10 L*a*b* units closer than none), and only for a woman of teen age or older, as the player set.
  // Fitted 9 Dec on 37 bare portraits and 23 with make-up (d1-d25): no bare photo given lipstick, 12 of 17 with a
  // coloured lipstick given one, none of the 6 with nude or pale lips. Eyeshadow and blush gave no clean signal (shadow
  // from the brow and the photo's light outweighed them), so they and eyeliner stay menu only.
  const PHOTO_MAKEUP_SUGGEST = true;
  // (Phase 4b) Lipstick and facial hair from Downloads and Studio-made items join the suggestions. How an item shows
  // on a face is learnt from the game's own: each game item's texture, read as custom ones are (the server's
  // custom.game), against its seen change, per skin tone and channel, as c1 x alpha x its colour + c0 x alpha. Left out
  // one at a time, this gave each game lipstick's seen change within 2.3 L*a*b* units (median; the nearest other
  // lipstick is 7.3 away) and named the right one 103 times in 104; facial hair, a whole style left out, within 6.5
  // (nearest other 6.4) and the right one 111 in 140, so a custom beard must beat the game's best by 5 units as well.
  const PHOTO_CUSTOM_SUGGEST = true;
  function lookModel(custom) {
    if (!custom || custom._look !== undefined) return custom?._look || {};
    const ls2 = rows => { let s11 = 0, s12 = 0, s22 = 0, b1 = 0, b2 = 0;
      for (const [x, a, y] of rows) { s11 += x * x; s12 += x * a; s22 += a * a; b1 += x * y; b2 += a * y; }
      const det = s11 * s22 - s12 * s12; return det ? [(b1 * s22 - b2 * s12) / det, (s11 * b2 - s12 * b1) / det] : [0, 0]; };
    const out = {}, lab = rgb => toLab(rgb.map(v => v / 255)), gl = custom.game?.lipstick, gb = custom.game?.beard;
    if (gl && MAKEUP?.lipstick?.items) {
      out.lip = {};
      for (const t of ["1", "2", "3", "4"]) out.lip[t] = [0, 1, 2].map(j => ls2(MAKEUP.lipstick.items.filter(i => gl[i.tex] && i.seen?.[t])
        .map(i => [gl[i.tex].alpha * lab(gl[i.tex].rgb)[j], gl[i.tex].alpha, i.seen[t][j]])));
    }
    if (gb && BEARD_SEEN?.seen) {
      out.beard = {};
      for (const t of [1, 2, 3, 4]) out.beard[t] = [0, 1, 2, 3].map(j => { const rows = [];
        for (const [b, tab] of Object.entries(BEARD_SEEN.seen)) for (const [k, q] of Object.entries(tab)) {
          const [tt, c] = k.split("|"), g = gb[`${b}-${c}`];
          if (+tt === t && g) g.forEach((a, ar) => { const L = lab(a.slice(0, 3)); rows.push([a[3] * L[j === 3 ? 0 : j], a[3], q[4 * ar + j]]); });
        }
        return ls2(rows); });
    }
    return (custom._look = out);
  }
  const lookLip = (M, it) => { const L = toLab(it.rgb.map(v => v / 255)); return [0, 1, 2].map(j => M[j][0] * it.alpha * L[j] + M[j][1] * it.alpha); };
  const lookBeard = (M, areas) => areas.flatMap(a => { const L = toLab(a.slice(0, 3).map(v => v / 255)); return [0, 1, 2, 3].map(j => M[j][0] * a[3] * L[j === 3 ? 0 : j] + M[j][1] * a[3]); });
  // (664) The colour a lipstick needs for lips like the photo's: the lips' change from bare ones, turned back through
  // how the game's own lipsticks show on a face (lookModel). A "#rrggbb", or null when the lips can't be read.
  function lipColour(m, custom) {
    const line = MAKEUP?.lipstick?.bare?.line, gl = custom?.game?.lipstick;
    if (!m?.lips || !line || !gl) return null;
    const L = m.skin[0], tone = L > 68 ? "1" : L > 60 ? "2" : L > 47 ? "3" : "4", M = lookModel(custom).lip?.[tone];
    const al = Object.values(gl).map(x => x.alpha).sort((a, b) => a - b)[Object.keys(gl).length >> 1];   // (the middle lipstick's strength: a bare lip shows through)
    if (!M || !al) return null;
    const d = [0, 1, 2].map(i => m.lips[i] - (line[i][0] + line[i][1] * L)), hold = [[8, 90], [-10, 75], [-40, 55]];
    return fromLab(d.map((v, j) => Math.min(hold[j][1], Math.max(hold[j][0], (v / al - M[j][1]) / (M[j][0] || 1)))));
  }
  // (664) Facial hair's colour where this kind grows: the darkest third there, so skin between the hairs counts less
  const BEARD_AT = {"uuface-mustache": ["upper"], "uuface-goatee": ["upper", "chin"]};
  const BEARD_MADE = /^uuface-(goatee|mustache|stubble[123])$/;   // (the ones the game sells in Create-a-Sim, which can be recoloured)
  function beardColour(m, beard) {
    const v = (BEARD_AT[beard] || ["upper", "chin", "jaw"]).map(k => m?.hairAt?.[k]).filter(Boolean);
    return v.length ? "#" + [0, 1, 2].map(i => Math.round(255 * v.reduce((t, c) => t + c[i], 0) / v.length).toString(16).padStart(2, "0")).join("") : null;
  }
  // (1316) skin photographed nearly white has no colour left to hold the lips against, and lips of any colour look made up, green ones too.
  // 6 of 374 FairFace photos are lighter than this; of the lipsticks found only once a photo was made brighter, it stops half
  const LIP_SKIN_MOST = 90;
  function suggestLipstick(m, sex, age, custom = null) {
    const T = MAKEUP?.lipstick, line = T?.bare?.line;
    if (!(PH.makeupSuggest ?? PHOTO_MAKEUP_SUGGEST) || !m?.lips || !line || sex !== "f" || !["Teen", "Adult", "Elder"].includes(age)) return null;
    if (m.skin[0] > LIP_SKIN_MOST) return null;
    const L = m.skin[0], d = [0, 1, 2].map(i => m.lips[i] - (line[i][0] + line[i][1] * L));
    const z = Math.sqrt(d.reduce((t, v, i) => t + (v / line[i][2]) ** 2, 0) / 3);
    const tone = L > 68 ? "1" : L > 60 ? "2" : L > 47 ? "3" : "4", ag = age.toLowerCase();
    const far = q => Math.sqrt(0.25 * (d[0] - q[0]) ** 2 + (d[1] - q[1]) ** 2 + (d[2] - q[2]) ** 2);
    let best = null, bd = Infinity;
    for (const it of T.items) if (it.seen?.[tone] && it.ages.includes(ag) && gameHas(custom, it.tex)) { const f = far(it.seen[tone]); if (f < bd) { bd = f; best = it; } }
    let pick = best?.tex || null;
    const M = (PH.customSuggest ?? PHOTO_CUSTOM_SUGGEST) && lookModel(custom).lip?.[tone];
    if (M) for (const it of custom.makeup?.lipstick || []) { const f = far(lookLip(M, it)); if (f < bd) { bd = f; pick = {cmk: it.id, kind: "lipstick", name: it.name}; } }
    return pick && z > 1.5 && far([0, 0, 0]) - bd > 10 ? pick : null;
  }
  // (0.70, B9) The facial hair suggestion, by colour round the mouth and jaw (the face recogniser's guess of 0.63 was
  // dropped when the second judge disagreed). The moustache's place, the chin and the jaw (makeupColours) less the
  // median of 13 clean-shaven men's photos, against each choice's drawn change at the photo's skin tone and any hair
  // colour (the beard's own colour then follows the hair picked), lightness counted at a quarter; None wins unless
  // a choice is 5 units closer. Fitted 9 Dec on 63 labelled men (e1-e46 and the a/b/c set): none of the 13
  // clean-shaven given facial hair, 32 of 50 with facial hair given some (full beards often as full stubble; dark
  // beards on dark skin are missed more often, and then nothing is suggested). Men of adult age or older only, as the
  // game's facial hair is.
  // (Phase 4b, item 8) The brows: each brow laid on a grid along its own landmarks (24 steps from the inner end to the
  // outer, 12 across, from 0.16 of the eye span above its middle line to 0.14 below), each cell's darkness against the
  // skin above and below it, both brows together, less their mean and scaled to length one, so a thick or thin, arched
  // or straight brow is told apart whatever the light or the size of the photo. The game's three brows are drawn on the
  // photo Sim (their own face, tone and hair colour) and the one most like the photo's (correlation) is chosen. Measured
  // on drawn Sims with random faces, tones, hair colours and sexes, the brows drawn on a plain face as the choices: right
  // 34 of 45 (seed 4242) and 35 of 45 (777), against 15 of 45 for Combed every time (STAGE_LEDGER). rgb: the brow's own
  // colour, from its darkest sixth, for a brow made in it; skin: the colour above and below it.
  // Off since 27 Dec 2026: the owner chose Combed every time (people's round 7, STAGE_LEDGER). The colour is still read.
  const PHOTO_BROW_PICK = false;
  const BROW_LINES = [[[107, 66, 105, 63, 70], [55, 65, 52, 53, 46]], [[336, 296, 334, 293, 300], [285, 295, 282, 283, 276]]];
  function browPatch(cv, L, NU = 24, NV = 12) {
    const W = cv.width, H = cv.height, px = cv.getContext("2d").getImageData(0, 0, W, H).data;
    const P = q => [L[q].x * W, L[q].y * H], span = Math.hypot(P(33)[0] - P(263)[0], P(33)[1] - P(263)[1]);
    if (!(span > 8)) return null;
    const at = (x, y) => 4 * (Math.max(0, Math.min(H - 1, Math.round(y))) * W + Math.max(0, Math.min(W - 1, Math.round(x))));
    const lum = o => 0.299 * px[o] + 0.587 * px[o + 1] + 0.114 * px[o + 2];
    const out = [], cells = [], sides = [];
    for (const [up, low] of BROW_LINES) {
      const pu = up.map(P), pl = low.map(P);
      const along = (pts, u) => { const f = u * (pts.length - 1), i = Math.min(pts.length - 2, Math.floor(f)), t = f - i; return [pts[i][0] + t * (pts[i + 1][0] - pts[i][0]), pts[i][1] + t * (pts[i + 1][1] - pts[i][1])]; };
      const rows = [], edge = [];
      for (let a = 0; a < NU; a++) {
        const u = (a + 0.5) / NU, U = along(pu, u), D = along(pl, u), c = [(U[0] + D[0]) / 2, (U[1] + D[1]) / 2], col = [];
        for (let b = 0; b < NV; b++) { const o = at(c[0], c[1] + (-0.16 + 0.30 * (b + 0.5) / NV) * span); col.push([lum(o), o]); }
        edge.push(col[0][0], col[NV - 1][0]); sides.push(col[0][1], col[NV - 1][1]); rows.push(col);
      }
      edge.sort((p, q) => p - q);
      const bare = edge[Math.floor(edge.length * 0.75)] || 1;
      for (const col of rows) for (const [v, o] of col) { const d = Math.max(0, (bare - v) / bare); out.push(d); cells.push([d, o]); }
    }
    const m = out.reduce((t, v) => t + v, 0) / out.length, z = out.map(v => v - m), nz = Math.sqrt(z.reduce((t, v) => t + v * v, 0)) || 1;
    cells.sort((p, q) => q[0] - p[0]);
    const mid = os => [0, 1, 2].map(i => { const v = os.map(o => px[o + i]).sort((a, b) => a - b); return v[v.length >> 1] / 255; });   // (2349: the middle of the darkest sixth: a third took in skin, so black brows came out brown)
    const rgb = mid(cells.slice(0, Math.max(1, Math.floor(cells.length / 6))).map(c => c[1])), skin = mid(sides.sort((p, q) => lum(q) - lum(p)).slice(0, Math.max(1, sides.length >> 1)));
    return {z: z.map(v => v / nz), mass: m, rgb, skin};
  }
  async function photoBrow(ph) {
    const sp = ph.spec, mine = ph.L && browPatch(ph.src, ph.L);
    if (!sp || !mine) return null;
    const [rgb, skin] = [mine.rgb, mine.skin].map(c => c.map(v => +v.toFixed(3)));
    if (!(PH.browPick ?? PHOTO_BROW_PICK)) return {rgb, skin};
    const fm = await faceModelOnce(), scores = {};
    for (const [b] of BROWS) {
      const spec = {name: "", sex: sp.sex, fit: sp.fit || {}, tone: sp.tone, eye: sp.eye, brow: b, hair: sp.hair, v: 2};
      const got = await api(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(S.scene?.hood || "")}&age=${photoFitAge(ph)}&spec=${encodeURIComponent(JSON.stringify(spec))}`);
      if (!got?.face) return null;
      const h = await drawHead(got.face, 512, {asSeen: true}), L = (await fm.detect(h.cv)).faceLandmarks?.[0], p = L && browPatch(h.cv, L);
      if (!p) return null;
      scores[b] = +p.z.reduce((t, v, i) => t + v * mine.z[i], 0).toFixed(4);
    }
    const brow = Object.entries(scores).sort((p, q) => q[1] - p[1])[0][0];
    return {brow, scores, rgb, skin};
  }
  const PHOTO_BEARD_SUGGEST = true;
  function suggestBeard(m, sex, age, custom = null) {
    const T = BEARD_SEEN;
    if (!(PH.beardSuggest ?? PHOTO_BEARD_SUGGEST) || !T?.bare || sex !== "m" || !["Adult", "Elder"].includes(age) || !T.areas.every(r => m?.[r])) return "";
    const f = T.areas.flatMap(r => m[r]), d = f.map((v, i) => v - T.bare[i]), tone = m.skin[0] > 68 ? 1 : m.skin[0] > 60 ? 2 : m.skin[0] > 47 ? 3 : 4;
    const far = q => Math.sqrt(d.reduce((t, v, i) => t + (i % 4 === 0 ? 0.25 : 1) * (v - q[i]) ** 2, 0));
    let best = "", bd = far(d.map(() => 0)) - 5;
    for (const [b, tab] of Object.entries(T.seen)) for (const [k, q] of Object.entries(tab)) if (k.startsWith(tone + "|")) { const x = far(q); if (x < bd) { bd = x; best = b; } }
    const M = (PH.customSuggest ?? PHOTO_CUSTOM_SUGGEST) && lookModel(custom).beard?.[tone];
    let cbd = bd - 5, pick = best;   // (a custom one 5 units closer than the game's best, or than None)
    if (M) for (const kind of ["beard", "stubble"]) for (const it of custom.makeup?.[kind] || []) if (it.areas) { const x = far(lookBeard(M, it.areas)); if (x < cbd) { cbd = x; pick = {cmk: it.id, kind, name: it.name}; } }
    return pick;
  }
  // (0.70c, B8) What glasses leave in a photo: edges across the nose's bridge (the glasses' bridge), in the band round
  // each eye below and beside it (the rims; above it the brow has edges of its own), and how dark the eyes are against
  // the skin (sunglasses). Edge strength is the mean Sobel gradient of lightness (0-255 a pixel), each as a ratio to
  // the forehead's own, so skin texture and sharpness mostly cancel.
  function glassesReading(cv, L, seg = null) {
    const g = cv.getContext("2d"), W = cv.width, H = cv.height, px = g.getImageData(0, 0, W, H).data;
    const P = k => [L[k].x * W, L[k].y * H], face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]);
    const lum = (x, y) => { const o = (Math.min(H - 1, Math.max(0, y)) * W + Math.min(W - 1, Math.max(0, x))) * 4; return 0.2126 * px[o] + 0.7152 * px[o + 1] + 0.0722 * px[o + 2]; };
    const grad = (x, y) => { const gx = lum(x + 1, y - 1) + 2 * lum(x + 1, y) + lum(x + 1, y + 1) - lum(x - 1, y - 1) - 2 * lum(x - 1, y) - lum(x - 1, y + 1);
      const gy = lum(x - 1, y + 1) + 2 * lum(x, y + 1) + lum(x + 1, y + 1) - lum(x - 1, y - 1) - 2 * lum(x, y - 1) - lum(x + 1, y - 1); return Math.hypot(gx, gy) / 4; };
    const st = Math.max(1, Math.round(face / 160));
    const over = (keep, x0, y0, x1, y1, f) => { let t = 0, n = 0;
      for (let y = Math.max(1, Math.floor(y0)); y <= Math.min(H - 2, Math.ceil(y1)); y += st) for (let x = Math.max(1, Math.floor(x0)); x <= Math.min(W - 2, Math.ceil(x1)); x += st)
        if (keep(x, y)) { t += f(x, y); n++; }
      return n > 6 ? t / n : null; };
    const disc = (c, r) => (x, y) => (x - c[0]) ** 2 + (y - c[1]) ** 2 <= r * r;
    const fh = P(151), fr = face * 0.06, skinG = over(disc(fh, fr), fh[0] - fr, fh[1] - fr, fh[0] + fr, fh[1] + fr, grad);
    const skinL = over(disc(fh, fr), fh[0] - fr, fh[1] - fr, fh[0] + fr, fh[1] + fr, lum);
    if (!skinG || skinL == null) return null;
    // (the bridge: between the inner eye corners, from the brows' inner ends down to the top of the nose's bridge)
    const ia = P(133), ib = P(362), top = (P(55)[1] + P(285)[1]) / 2, bot = P(6)[1], mx0 = ia[0] + (ib[0] - ia[0]) * 0.2, mx1 = ia[0] + (ib[0] - ia[0]) * 0.8;
    const bridge = over(() => true, Math.min(mx0, mx1), Math.min(top, bot), Math.max(mx0, mx1), Math.max(top, bot), grad);
    const eye = (outline, c) => { const pts = outline.map(P), cx = pts.reduce((t, p) => t + p[0], 0) / pts.length, cy = pts.reduce((t, p) => t + p[1], 0) / pts.length;
      const w = Math.max(...pts.map(p => Math.abs(p[0] - cx))), h = Math.max(...pts.map(p => Math.abs(p[1] - cy)), w * 0.35);
      const ring = (a, b) => (x, y) => { const e = ((x - cx) / w) ** 2 + ((y - cy) / h) ** 2; return e >= a * a && e <= b * b; };
      const low = over((x, y) => y > cy + h * 0.8 && ring(1.4, 2.6)(x, y), cx - 2.6 * w, cy, cx + 2.6 * w, cy + 2.6 * h * 1.6, grad);
      const out = over((x, y) => Math.abs(x - cx) > w * 1.05 && Math.sign(x - cx) === c && Math.abs(y - cy) < h * 1.6, cx + c * w * 1.05 - (c < 0 ? w * 0.45 : 0), cy - h * 1.6, cx + c * w * 1.05 + (c > 0 ? w * 0.45 : 0), cy + h * 1.6, grad);
      const dark = over(ring(0, 0.9), cx - w, cy - h, cx + w, cy + h, lum);
      return {low, out, dark}; };
    const le = eye(EYE_RIM[0][1], -1), re = eye(EYE_RIM[1][1], 1);
    const avg = (a, b) => a == null ? b : b == null ? a : (a + b) / 2, r2 = v => v == null ? null : +(v / skinG).toFixed(3);
    const res = {bridge: r2(bridge), low: r2(avg(le.low, re.low)), out: r2(avg(le.out, re.out)), dark: +((avg(le.dark, re.dark) - skinL) / 255).toFixed(3), skinG: +skinG.toFixed(2)};
    if (seg) {   // (the segmenter's own answer: its class 5 is "other", which takes in glasses; shares of each zone)
      const {cls, MW, MH} = seg, kind = (x, y) => cls[Math.min(MH - 1, Math.floor(y * MH / H)) * MW + Math.min(MW - 1, Math.floor(x * MW / W))];
      const share = (keep, x0, y0, x1, y1, want) => over(keep, x0, y0, x1, y1, (x, y) => want(kind(x, y)) ? 1 : 0);
      res.segBridge = share(() => true, Math.min(mx0, mx1), Math.min(top, bot), Math.max(mx0, mx1), Math.max(top, bot), c => c === 5);
      const ringShare = (outline, want) => { const pts = outline.map(P), cx = pts.reduce((t, p) => t + p[0], 0) / pts.length, cy = pts.reduce((t, p) => t + p[1], 0) / pts.length;
        const w = Math.max(...pts.map(p => Math.abs(p[0] - cx))), h = Math.max(...pts.map(p => Math.abs(p[1] - cy)), w * 0.35);
        return share((x, y) => { const e = ((x - cx) / w) ** 2 + ((y - cy) / h) ** 2; return e <= 2.4 * 2.4; }, cx - 2.4 * w, cy - 2.4 * h, cx + 2.4 * w, cy + 2.4 * h, want); };
      res.segEyes = avg(ringShare(EYE_RIM[0][1], c => c === 5), ringShare(EYE_RIM[1][1], c => c === 5));
      res.segEyesNotSkin = avg(ringShare(EYE_RIM[0][1], c => c !== 3), ringShare(EYE_RIM[1][1], c => c !== 3));
      for (const k of ["segBridge", "segEyes", "segEyesNotSkin"]) if (res[k] != null) res[k] = +res[k].toFixed(3);
    }
    return res;
  }
  const SKIN_AREAS = {forehead: 151, foreheadL: 108, foreheadR: 337, underL: 117, underR: 346, cheekL: 205, cheekR: 425, nose: 197, chin: 199};
  const EYE_RIM = [[468, [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]],
                   [473, [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466]]];
  function colourAreas(px, W, H, P, face, L, cls) {
    const lumOf = o => 0.2126 * px[o] + 0.7152 * px[o + 1] + 0.0722 * px[o + 2];
    const med = a => { const s = Float32Array.from(a).sort(); return s.length ? s[s.length >> 1] : 0; };
    const gather = (cx, cy, r, keep, lo, hi, fine = 14) => {   // (pixels in a disc that keep() accepts, a slice of them by brightness, each channel's median)
      const os = [], st = Math.max(1, Math.round(r / fine));
      for (let y = Math.max(0, Math.round(cy - r)); y <= Math.min(H - 1, Math.round(cy + r)); y += st)
        for (let x = Math.max(0, Math.round(cx - r)); x <= Math.min(W - 1, Math.round(cx + r)); x += st)
          if ((x - cx) ** 2 + (y - cy) ** 2 <= r * r && keep(x, y)) os.push((y * W + x) * 4);
      if (os.length < 10) return null;
      os.sort((p, q) => lumOf(p) - lumOf(q));
      const use = os.slice(Math.floor(os.length * lo), Math.max(Math.floor(os.length * lo) + 1, Math.floor(os.length * hi)));
      return [0, 1, 2].map(c => +(med(use.map(o => px[o + c])) / 255).toFixed(4)).concat(use.length);
    };
    const r = face * 0.045, skin = {};
    for (const [nm, k] of Object.entries(SKIN_AREAS)) skin[nm] = gather(...P(k), r, cls ? (x, y) => cls(x, y) === 3 : () => true, 0.25, 0.83);
    const inside = (poly, x, y) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; };
    const iris = [], sclera = [];
    if (L.length > 477) for (const [c, rim] of EYE_RIM) {
      const poly = rim.map(P), [cx, cy] = P(c), ir = Math.hypot(...[0, 1].map(i => P(c + 1)[i] - P(c + 3)[i])) / 2;
      iris.push(gather(cx, cy, ir * 0.9, (x, y) => (x - cx) ** 2 + (y - cy) ** 2 >= (ir * 0.4) ** 2 && inside(poly, x, y), 0.2, 0.9));
      sclera.push(gather(cx, cy, ir * 3.2, (x, y) => (x - cx) ** 2 + (y - cy) ** 2 >= (ir * 1.1) ** 2 && inside(poly, x, y), 0.65, 0.97, 60));
    }
    const wp = [0, 1, 2].map(c => { const h = new Uint32Array(256); let n = 0; for (let o = 0; o < px.length; o += 16) { h[px[o + c]]++; n++; }
      let s = 0; for (let v = 255; v >= 0; v--) { s += h[v]; if (s >= n * 0.005) return +(v / 255).toFixed(4); } return 1; });
    let bg = null;
    if (cls) { const ys = []; for (let y = 0; y < H; y += 6) for (let x = 0; x < W; x += 6) if (cls(x, y) === 0) ys.push(lumOf((y * W + x) * 4)); if (ys.length > 50) bg = +(med(ys) / 255).toFixed(4); }
    return {skin, iris, sclera, wp, bg};
  }
  const HAIR_LAB = {black: 22, redC: 25, blondL: 55};
  // (0.69, B10) The game's hair colours and skin tones as Studio's face view draws them, in CIE L*a*b*: the means of the
  // colour exam (StudioBench.colours, 240 photo Sims of known colours under changed light, seed 4242), hair from its
  // darker half, past the shine. Hair against the thresholds above: right 93% of the time on a fresh exam (30%), 23 of
  // 32 labelled portraits (18), grey hair found 6 times in 8 (2); both face judges no worse.
  // PHOTO_GAME_SKIN (superseded by the area reader below), the same for skin tone (the segmenter's face skin, evened by the whites of the eyes when they're
  // seen clearly), stays off: 77% on the exam (43%) and 20 of 37 portraits (17), but the drawn Sim's skin came further
  // from the photo's (colour gap 12.2 to 13.2 over 37 portraits) and it read a deep-skinned boy as Light. Eyes keep the
  // old rule too: the exam's means did worse on real eyes.
  const PHOTO_GAME_COLOURS = true, PHOTO_GAME_SKIN = false;
  const GAME_HAIR_LAB = {black: [5.6, 0.1, 0], blond: [39.2, 4.1, 22.2], brown: [9.6, 6.4, 6.3], grey: [44.4, 1.9, 1.0], red: [16.2, 20.5, 21.5]};
  const GAME_SKIN_LAB = {1: [56.1, 13.4, 20.5], 2: [50.4, 12.7, 22.1], 3: [41.9, 12.4, 23.7], 4: [26.2, 11.6, 23.6]};
  const GAME_SKIN_LAB_EVEN = {1: [66.8, 13.7, 22.5], 2: [62.2, 14.8, 26.2], 3: [50.9, 14.0, 28.0], 4: [32.5, 14.2, 27.9]};
  const PHOTO_AGES = ["Child", "Teen", "Adult", "Elder"];   // (0.67, B11: the ages a photo can show; young adults use the adult head)
  // (B11 exam: children and teens fit closer on their own age's head; elders closer on the adult head, so an elder's
  // photo is fitted as an adult's, with the adult averages, and only drawn and saved as an elder)
  const photoFitAge = ph => ph.age === "Elder" ? "Adult" : ph.age;
  // (0.67, B14) the owner's second round of choices (144 answers): the carried face (the average person taken off, what's
  // left scaled to how much real Sims vary) beat the average Sim 14 to 8, few strong features 14 to 10, Sims style 16
  // to 8, and in line-ups its Sim was picked out 6 times in 10 (2 by chance); today's literal copy came last. So it's
  // the default for adults (the averages are the adult head's). The automatic likeness search chases the face judges,
  // which agree with people's choices no more often than chance (B12), so it no longer runs by itself; the Find a
  // closer likeness button still does. The bench sets these to measure the others.
  // (0.67, B1) the photo's expression is read and taken off before the fit, at full strength: on 16 game Sims drawn
  // laughing it brought all 16 closer to their neutral face (8.33 to 6.62 mm a point), smiling 13 of 16 (6.44 to 6.13),
  // and neutral faces stayed as they were (5.34 to 5.32). Counting the smiling points for less did nothing.
  const PHOTO_ONLINE = true;   // (Phase 4b, 2c: Find online, with the server's ONLINE_ON; on since the models-1 release, 15 Dec 2026)
  const PHOTO_DISTINCT = true, PHOTO_CARRY = true, PHOTO_AUTO_SEARCH = false, PHOTO_EXPR = 1, PHOTO_SEARCH_HOLD = 1;
  // (0.71, B4) the Sims-style face: the carried face with what's distinct about them made stronger, as the game's
  // artists made Rod Humble (7 mm from the plain head, against real Sims' typical 4.6). Gain 1.5, between the
  // carried face (people's choice in round 2) and gain 2 (which lost to it 8 to 16 on likeness). Round 4 of people's
  // choices kept it (9 Dec: gain 1.5 beat gain 2 14 to 3 as the better Sims 2 version of the person).
  const SIMS_STYLE = {gain: 1.5};
  async function photoSims(again = false) {
    if (!PH.sims || again) { const got = wearLabels(await api("/api/studio/photosims")); PH.sims = got.sims || []; }
    return PH.sims;
  }
  async function addPhoto(id) {
    const ps = (await photoSims()).find(x => x.id === id) || (await photoSims(true)).find(x => x.id === id);   // (B: one made since the list was read, e.g. from Babies)
    if (!ps) { toast("Couldn't add that Sim: it isn't there any more.", true); return false; }   // (Part 7 review: true only when they were added)
    if (S.scene.sims.length >= 64) { toast("Couldn't add them: a scene holds up to 64 Sims. Remove one and try again.", true); return false; }
    if (!await change(["sims"], async () => {
      const rec = {guid: id, name: ps.name, stance: "", with: "", expr: "", hands: "", seat: null, place: freeSpot(), pose: null, hidden: false, locked: false, photo: id};   // (0.74: drawn at their own age, the photo's: loadPhoto)
      S.scene.sims.push(rec); S.actors.push(newActor(rec));
      selectNew(["s" + (S.scene.sims.length - 1)]);
      await refresh();
    })) return false;
    if (S.scene.sims.length === 1) { render(); fit(); }
    sideAndTop();
    return true;
  }
  // whether two poses hold the body alike (each bone's turn within half a degree); the head, face and fingers can differ
  const BODY_BONES = ["pelvis", "spine0", "spine1", "spine2", ...["l_", "r_"].flatMap(s => ["upperarm", "forearm", "thigh", "calf"].map(b => s + b))];
  // (1765) what's been turned or moved by hand since their pose was put on, by bone, and the same put on the pose they have now
  const handTurns = a => !a.sk || !a.start0 ? null : Object.entries(a.sk.at).flatMap(([n, i]) => {
    const q = a.sk.q[i], q0 = a.start0.q[i], t = a.sk.t[i], t0 = a.start0.t[i];
    if (!q0) return [];
    const turned = Math.abs(q.reduce((s, x, k) => s + x * q0[k], 0)) < 0.99999, moved = t.map((x, k) => x - t0[k]);
    return turned || moved.some(d => Math.abs(d) > 0.001) ? [[n, turned ? q.slice() : null, moved]] : [];
  });
  const handTurnsBack = a => a.handed.forEach(([n, q, moved]) => { const i = a.sk.at[n]; if (i === undefined) return; if (q) a.sk.q[i] = q; a.sk.t[i] = a.sk.t[i].map((x, k) => x + moved[k]); });
  // (1813) the legs as the pose chosen has them, so it isn't the standing pose, and that one needn't be drawn to find out
  const sameLegs = (sk, p, q) => ["l_thigh", "r_thigh", "l_calf", "r_calf"].every(b => { const i = sk.at[b]; return i !== undefined && Math.abs(p[i].reduce((n, x, k) => n + x * q[i][k], 0)) > 0.99999; });
  // (1652) another window may have let their kept photos go since they were sent: those still in this one are sent again, and the rest aren't named any more
  async function photosAgain(ph) {
    const gone = async id => { if (!id) return false; try { return (await fetch(`/api/studio/picture?id=${id}`)).status === 404; } catch { return false; } };
    const [first, more, kept] = await Promise.all([gone(ph.keptId), Promise.all((ph.more || []).map(m => gone(m.pic))), Promise.all(ph.unread.map(k => gone(k.photo)))]);
    if (first && ph.src) { ph.kept = null; ph.keptId = ""; }
    more.forEach((g, n) => { if (g) ph.more[n].pic = ""; });
    if (kept.some(Boolean)) ph.unread = ph.unread.filter((_, n) => !kept[n]);
  }
  const sameBody = (sk, p, q) => BODY_BONES.every(b => { const i = sk.at[b]; return i === undefined || Math.abs(p[i].reduce((n, x, k) => n + x * q[i][k], 0)) > 0.99999; });
  async function loadPhoto(a) {
    const r = a.rec;
    try {
      const ps = (await photoSims()).find(x => x.id === r.photo) || (await photoSims(true)).find(x => x.id === r.photo), own = PHOTO_AGES.includes(ps?.age) ? ps.age : "Adult";   // (0.74: their own age is the photo's)
      if (r.age === own) r.age = "";   // (scenes from 0.67-0.73 kept the photo's age as a change of age)
      const q = new URLSearchParams({hood: S.scene.hood, id: r.photo, outfit: r.outfit || "everyday", oseed: r.oseed || 0, age: r.age || own});
      if (r.stance && !/^u-/.test(r.stance)) q.set("stance", r.stance);   // (1586, 1587: on furniture and in a couple pose too: they stood)
      const mate = mateOf(r);
      if (mate) q.set("mate", ageOf(mate));
      const drawn = async q => {
        const wq = wearQuery(r), ck = `photo|${q}${wq}`, got = stageCache.get(ck) || await api(`/api/studio/photo/face.json?${q}${wq}`);
        if (got?.error) throw new Error(got.error);
        if (!got?.face?.studio) throw new Error("its skeleton couldn't be read");
        stageCache.delete(ck); stageCache.set(ck, got);
        return got;
      };
      try { await ready3d(); } catch (e) { throw new Error(e.message || "the game's 3D files aren't read yet"); }
      const got = await drawn(q);
      if (got.portrait?.lights?.length) F3D_LOOK = got.portrait;
      if (got.expressions && Object.keys(got.expressions).length) S.expressions = got.expressions;
      a.sim = {guid: r.guid, first: ps?.name || r.name || "A photo Sim", last: "", age: own, gender: ps?.sex === "m" ? "Male" : "Female", photo: true};
      r.name = a.sim.first;
      const start = /^u-/.test(r.stance || "") ? await useStart(a, got.face.studio, `photo|${r.photo}|${r.age || own}|${r.stance}`,
        `/api/studio/use/${encodeURIComponent(S.scene.hood)}/${r.photo}.json?use=${encodeURIComponent(r.stance)}&age=${encodeURIComponent(r.age || own)}`) : got.face.studio;
      startIn(a, got.face, start); a.loaded = loadKey(r);
      // (1761) before 8.96 they stood in these poses, and a scene saved then keeps that pose: one still standing takes the pose chosen
      if (/^[oc]-/.test(r.stance || "") && a.pending?.q?.length === a.sk.q.length && !sameLegs(a.sk, a.pending.q, a.sk.q)) {
        const up = new URLSearchParams(q); up.delete("stance"); up.delete("mate");
        const stood = await drawn(up).then(x => M.skeleton(x.face.studio), () => null);
        if (stood && sameBody(a.sk, a.pending.q, stood.q)) a.pending = null;
      }
      applyPending(a);
    } catch (e) {
      const w = why(e);
      a.err = `Couldn't put ${r.name || "this Sim"} in the scene: ${stopped(w)}${/isn.t there any more/.test(w) ? " They were removed from the Sims you've made." : " Try again."}`;
    }
    a.busy = false;
  }
  // the dialog: a photo, then the face fitted to it beside it, its colours and sliders to change, then Save
  // (0.73b) a photo Sim into the game as a saved Sim (Create-a-Family's Sim Bin), on the player's click, and Undo
  async function photoGameState(ph) {
    let got = {};
    const style = madeHair(ph.spec?.style) ? ph.spec.style : "";   // (915: whether it was made here, and how)
    ph.game = {...(ph.game || {}), hairOf: style};
    try { got = await api(`/api/studio/photosim/ingame?hood=${encodeURIComponent(S.scene.hood || "")}${style ? "&style=" + encodeURIComponent(style) + "&sex=" + ph.spec.sex : ""}`); }
    catch (er) { got = {error: couldnt("check what's in the game", er)}; }
    ph.game = {...(ph.game || {}), recs: (got.sims || []).filter(r => r.tag === ph.id), err: got.error || "", hair: got.hair || "", hairAges: got.hair_ages || null, hairOwn: got.hair_own || null, hairGrey: !!got.hair_grey, madeAcc: !!got.made_acc, necklace: !!got.necklace, fhair: !!got.fhair, lens: !!got.lens, solid: !!got.solid, shapes: !!got.shapes, outfits: !!got.outfits};
  }
  // what Save sends
  const photoSent = ph => {
    const sp = ph.spec;
    return {name: sp.name, sex: sp.sex, fit: sp.fit, tone: sp.tone, eye: sp.eye, brow: sp.brow, hair: sp.hair, beard: sp.beard || "", style: sp.style || "", sname: sp.sname || "", outfit: sp.outfit || "", oname: sp.oname || "", ...(sp.outfit && sp.bottom ? {bottom: sp.bottom, bname: sp.bname || ""} : {}), photo: sp.photo || "", pick: Math.max(0, Math.min(9, ph.pick || 0)), strength: ph.strength, v: sp.v === 2 ? 2 : 1, ...(ph.age !== "Adult" ? {age: ph.age} : {}),
            ...(Object.keys(sp.makeup || {}).length ? {makeup: sp.makeup} : {}),   // (0.70: make-up kept too)
            ...(ph.accOn && Object.keys(sp.acc || {}).length ? {acc: sp.acc} : {}), ...(ph.sims && photoFitAge(ph) === "Adult" ? {sims: true} : {}), ...(sp.body && photoFitAge(ph) !== "Child" ? {body: sp.body} : {}), ...(sp.agel ? {agel: sp.agel} : {}),
            ...photoCustomOf(sp), ...photoCodesOf(ph, sp), ...photoLookOf(ph, sp), ...(sp.marks?.length ? {marks: sp.marks} : {}), ...(sp.fhair ? {fhair: sp.fhair} : {}), ...(sp.solid ? {solid: sp.solid} : {}), ...(ph.accOn && sp.acc?.glasses && sp.lens ? {lens: sp.lens} : {}), ...(sp.photos?.length ? {photos: sp.photos} : {}),
            ...(sp.shape && sp.v === 2 ? {shape: sp.shape} : {}), ...(Object.keys(sp.wears || {}).length ? {wears: sp.wears} : {})};   // (N2, N3)
  };
  // (8.38) unsaved: what Save would send isn't what was last saved (or opened). It used to be compared with the tracker's
  // own copy, which is tidied as it's saved, so a Sim just saved could still count as changed; and a change of body, skin
  // or marks didn't count at all. Not the photos and what was read from them: those change by themselves.
  const PHOTO_KEEP_KEYS = ["name", "sex", "age", "fit", "tone", "eye", "brow", "hair", "beard", "style", "outfit", "bottom", "body", "agel", "makeup", "acc", "macc", "skin", "eyeg", "hairg", "cmk", "marks", "fhair", "lens", "solid", "shape", "wears"];
  const photoKey = ph => {
    const tidy = v => Array.isArray(v) ? v.map(tidy) : v && typeof v === "object" ? Object.fromEntries(Object.keys(v).sort().map(k => [k, tidy(v[k])]).filter(([, x]) => x != null && x !== "" && x !== 0)) : v;
    const sent = photoSent(ph);
    return JSON.stringify(PHOTO_KEEP_KEYS.map(k => tidy(sent[k]) ?? null).map(v => v === "" || (v && typeof v === "object" && !Object.keys(v).length) ? null : v));
  };
  const photoUnsaved = ph => !!ph.id && !!ph.spec && (ph.saved !== photoKey(ph) || ph.keep !== ph.savedKeep);   // (8.41: Keep the photos changed counts too)
  const madeHair = key => /^1c050000:/i.test(key || "");   // (the group what's made in Studio goes in, and Body Shop's)
  // (1003, 1005) what's to know of a photo Sim's glasses and jewellery before they go in at an age: those not made for it are left off, and
  // jewellery, and the few glasses the game files with it, show with everyday clothes only, and with those chosen for them for another kind of wear (1096: wear, its word)
  const ACC_WORDS = {glasses: "glasses", earrings: "earrings", nose: "nose piece", necklace: "necklace", beard: "beard"}, ACC_ONE = ["nose", "necklace", "beard"];
  function accGameSay(sp, age, wear = "") {
    if (!ACC || !sp?.acc) return [];
    const at = `${{Child: 1, Teen: 2, Elder: 4}[age] || 3}${sp.sex}`, look = k => ACC[k]?.[sp.acc[k]], mine = ACC_MENUS.map(([k]) => k).filter(look);
    const no = mine.filter(k => !look(k).at[at]), day = mine.filter(k => look(k).at[at] && (k !== "glasses" || look(k).day?.includes(at)));
    const words = ks => listOf(ks.map(k => ACC_WORDS[k])), one = ks => ks.length === 1 && ACC_ONE.includes(ks[0]);
    return [...(no.length ? [`Their ${words(no)} ${one(no) ? "isn't" : "aren't"} made for ${/^[AE]/.test(age) ? "an" : "a"} ${age.toLowerCase()}, so ${one(no) ? "it's" : "they're"} left off.`] : []),
            ...(day.length ? [`In the game their ${words(day)} ${one(day) ? "shows" : "show"} with everyday clothes${wear ? ` and their ${wear}` : ""} only.`] : [])];
  }
  // (1096) what the clothes chosen for a photo Sim are worn for in the game, where that isn't every day ("" otherwise, or till they're drawn)
  const wornFor = ph => { const b = ph.body, k = ph.spec?.outfit && b?.keys?.[0] === ph.spec.outfit ? wearKind(b.cats) : "everyday"; return k === "everyday" ? "" : k; };
  // (1123, 1124) why they don't go on them in the game at this age ("" where they do): into_the_game.py's clothes_in_game
  const keptOff = (ph, age) => ph.spec?.outfit && ph.body?.kept_for === ph.spec.outfit && ph.body.kept_off?.[age] || "";
  const gameAge = ph => ph.game?.age || (PHOTO_AGES.includes(ph.spec?.age) ? ph.spec.age : ph.age || "Adult");
  const keptOffSay = (why, wear, age) => why === "gone" ? "The clothes you chose aren't in the game or Downloads any more, so in the game they wear the game's choice."
    : why === "off" ? "The tracker isn't putting clothes for that in the game for now, so they wear the game's choice."
    : why === "bottom" ? `Nothing goes with that top${wear ? ` as ${wearWord(wear)}: the game's own bottoms are all for every day` : ""}. In the game they wear the game's choice, unless you choose a full outfit${wear ? " or a bottom from Downloads" : ""}.`
    : `The clothes you chose aren't made for ${/^[AE]/.test(age) ? "an" : "a"} ${age.toLowerCase()}, so in the game they wear the game's choice.`;
  const wornForSay = (ph, age = gameAge(ph)) => keptOff(ph, age) ? keptOffSay(keptOff(ph, age), wornFor(ph), age)
    : wornFor(ph) ? `In the game they wear these as ${wearWord(wornFor(ph))}, and the game's choice every day.${wornFor(ph) === "outerwear" ? " It may give them other hair with a coat." : ""}` : "";
  function accOffSay(off) {   // (1021) into_the_game.py's off: which of them were left off, by name
    const gone = (off || []).filter(k => k.startsWith("acc_")).map(k => ACC_WORDS[k.slice(4)]);
    return gone.length ? `Their ${listOf(gone)} ${gone.length === 1 && ACC_ONE.some(k => gone[0] === ACC_WORDS[k]) ? "was" : "were"} left off.` : "";
  }
  const listOf = xs => xs.length > 1 ? xs.slice(0, -1).join(", ") + " and " + xs.at(-1) : xs[0] || "";
  const beardWorn = sp => sp?.sex === "m" && !!(sp.beard || sp.fhair || sp.solid || sp.cmk?.beard || sp.cmk?.stubble);
  function photoGameHtml(ph) {
    const g = ph.game;
    if (!g) return "";
    const age = g.age || (PHOTO_AGES.includes(ph.spec?.age) ? ph.spec.age : "Adult"), name = esc(ph.spec?.name || "them");
    const who = `${age === "Child" ? (ph.spec?.sex === "m" ? "boy" : "girl") : (ph.spec?.sex === "m" ? "man" : "woman")}`, ageWord = age.toLowerCase();
    const steps = [
      ph.spec?.style ? "Check their hairstyle and clothes above, and Save any change."
        : ph.L ? `Choose a hairstyle above, or press ${ph.styles ? "Look again" : "Find the closest to the photo"}, then Save. Without one they get the hairstyle Studio shows them in.`
        : !fromPhoto(ph) ? "No hairstyle is chosen, so they get the hairstyle Studio shows them in. To choose another, pick one under Hair and clothes, then Save."
        : "No hairstyle is chosen, so they get the hairstyle Studio shows them in. To choose one, press Add their photo again… at the top. The closest is put on, with others in the list above. Then Save.",
      "Close The Sims 2, then press Put in the game below.",
      `In the game, open Create-a-Family and add a Sim. Make them ${/^[AE]/.test(age) ? "an" : "a"} ${ageWord} ${who}: the Sim Bin only lists Sims of the age and sex you've chosen.`,
      "Press the Sim Bin button at the top of the first panel. In its first tab they come first, with a star: pick them and press the tick.",
      "Give them a name, an aspiration and turn-ons, then add them to the family as usual."];
    if (g.saved?.includes(g.msg) && g.savedAs !== photoKey(ph)) g.msg = "";   // (1181: changed since they went in: "Saved" isn't so of them now)
    return `<div class="sc-phgame" id="scPhGameBox"><h4>In the game</h4>`
      + hintMore("Put them in the game, then add them to a family from Create-a-Sim's Sim Bin.",
        "The tracker saves them as a saved Sim in the game's SavedSims folder, as Body Shop does, only while the game is closed. "
        + "They wear the game's own hair and clothes (or ones from Downloads). A body shape of fit or fat isn't carried. "
        + "The Sim Bin keeps no names, so name them in Create-a-Sim. "
        + "Once they're in a family the game keeps its own copy, so Undo afterwards only takes them out of the Sim Bin.")
      + `<ol class="sc-phsteps">${steps.map(t => `<li>${t}</li>`).join("")}</ol>`
      + (photoUnsaved(ph) ? `<p class="hint sc-err">You've changed them since the last Save: press Save first, or the game gets them as they were.</p>` : "")
      + (madeHair(ph.spec?.style) && g.hair ? `<p class="hint">${g.hairAges && !g.hairAges.includes(age) ? `Their hairstyle isn't made for ${/^[AE]/.test(age) ? "an" : "a"} ${ageWord}, so they go in with another.`
        : age === "Elder" && g.hairGrey ? g.hair === "shape" ? "As an elder they wear your new shape of hair in grey." : "As an elder their hair is grey. Made younger in Create-a-Sim, they wear your colour."   // (935, 2218)
        : age === "Elder" ? "As an elder they go in with the game's own hairstyle that yours was made from, in grey."
        : g.hairOwn && !g.hairOwn.includes(age) ? `Their new ${g.hair === "shape" ? "shape of hair" : "hair colour"} isn't made for ${/^[AE]/.test(age) ? "an" : "a"} ${ageWord}, so they go in with the hairstyle it was made from.`   // (2216)
        : g.hair === "shape" ? "Their new shape of hair goes in with them."   // (28 Dec 2026: MADE_SHAPES_IN_GAME)
        : "Their new hair colour goes in with them. Any children they have get one of the game's own hair colours."}</p>` : "")   // (657, 661: MADE_HAIR_IN_GAME)
      + (ph.accOn && Object.keys(ph.spec?.macc || {}).length && !g.madeAcc ? `<p class="hint">The new colour of their ${Object.keys(ph.spec.macc).map(k => ACC_WORDS[k]).join(" and ")} hasn't had its test in the game yet, so they go in with the game's own colour.</p>` : "")   // (P3: MADE_ACC_IN_GAME)
      + (ph.spec?.fhair && !g.fhair && !ph.spec.solid && ["Adult", "Elder"].includes(age) ? `<p class="hint">Their facial hair in the photo's outline hasn't had its test in the game yet, so they go in with the nearest of the game's: ${esc((BEARDS.find(b => b[0] === ph.spec.beard)?.[1] || "none").toLowerCase())}.</p>` : "")   // (P2: FHAIR_IN_GAME)
      + (ph.spec?.solid && !g.solid && ["Adult", "Elder"].includes(age) ? `<p class="hint">The game can't keep a beard's own shape, so theirs goes in painted on the face.</p>` : "")   // (P9: SOLID_IN_GAME)
      + (["Child", "Teen"].includes(age) && beardWorn(ph.spec) ? `<p class="hint">${age === "Child" ? "Children" : "Teens"} have no facial hair in the game, so theirs is left off.</p>` : "")   // (2347)
      + (ph.accOn && ph.spec?.acc?.glasses && ph.spec.lens && !g.lens ? `<p class="hint">The game can't keep glasses in the photo's shape, so theirs go in with its own.</p>` : "")   // (P8: LENS_IN_GAME)
      + (ph.accOn && ph.spec?.acc?.necklace && !g.necklace ? `<p class="hint">Necklaces haven't had their test in the game yet, so theirs is left off.</p>` : "")   // (P7: NECKLACE_IN_GAME)
      + (ph.accOn ? accGameSay(g.necklace ? ph.spec : {...ph.spec, acc: {...ph.spec?.acc, necklace: ""}}, age, wornFor(ph) && !keptOff(ph, age) && wearWord(wornFor(ph))).map(t => `<p class="hint">${esc(t)}</p>`).join("") : "")   // (668, 656, 1003, 1005)
      + copyGameSay(ph, g, age)   // (N2, N3)
      + (g.err ? `<p class="hint sc-err" role="alert">${esc(g.err)}</p>` : "")
      + (g.recs?.length ? `<p class="hint">In the game as ${g.recs.map(r => `“${esc(r.file.replace(/\.package$/i, ""))}”${r.state === "saved" ? "" : " (not saved properly: Undo takes it out)"}`).join(", ")}.`
        + ` To take them out again, use Tracker's changes in the tracker.</p>` : "")
      + (g.ask
        ? `<p class="hint">Put ${name} in the game as ${/^[AE]/.test(age) ? "an" : "a"} ${ageWord}? Make sure The Sims 2 is closed.${esc((x => x && " " + x)(wornForSay(ph, age)))}</p>`
          + `<div class="sc-tools"><button type="button" class="btn small primary" id="scPhGameYes"${g.busy ? " disabled" : ""}>Put them in</button>`
          + `<button type="button" class="btn small" id="scPhGameNo"${g.busy ? " disabled" : ""}>Cancel</button></div>`
        : `<div class="sc-tools">${field("Age in the game", `<select id="scPhGameAge">${PHOTO_AGES.map(a => `<option${a === age ? " selected" : ""}>${a}</option>`).join("")}</select>`)}`
          + `<button type="button" class="btn small${photoUnsaved(ph) ? "" : " primary"}" id="scPhGameGo" title="Saves them for Create-a-Family; the game must be closed"${g.busy ? " disabled" : ""}>Put in the game</button></div>`)
      + `<div id="scPhGameMsg" aria-live="polite">${g.msg || ""}</div>`
      + (!photoUnsaved(ph) && ph.L && ((ph.spec?.style && ph.codes?.hair) || photoEyeSeen(ph) || ph.browRead?.rgb || photoLipOn(ph) || photoBeardOn(ph) || MK_MADE.some(k => photoMkOn(ph, k)) || photoFrameOn(ph))
        ? `<p class="hint">Their eyes, brows, make-up, glasses or hairstyle can also go in the game in the photo's own colours, to pick in Create-a-Sim. For their clothes, see In the photo's colours under Hair and clothes.</p><div class="sc-tools">`
          + (photoEyeSeen(ph) ? `<button type="button" class="btn small" id="scPhRecEye" title="A new eye colour from the photo, which they then wear">Eyes in the photo's colour…</button>` : "")
          + (ph.browRead?.rgb ? `<button type="button" class="btn small" id="scPhRecBrow" title="Their brows in the photo's brow colour, which they then wear">Brows in the photo's colour…</button>` : "")
          + (photoLipOn(ph) ? `<button type="button" class="btn small" id="scPhRecLip" title="A new lipstick in the photo's lip colour, which they then wear">Lipstick in the photo's colour…</button>` : "")
          + MK_MADE.filter(k => photoMkOn(ph, k)).map(k => `<button type="button" class="btn small" id="scPhRec-${k}" title="Their ${k} made again in the photo's colour, which they then wear">${MK_KINDS_SAID[k]} in the photo's colour…</button>`).join("")
          + (photoFrameOn(ph) ? `<button type="button" class="btn small" id="scPhRecGlasses" title="Their frames in the photo's colour, which they then wear">Glasses in the photo's colour…</button>` : "")
          + (photoBeardOn(ph) ? `<button type="button" class="btn small" id="scPhRecBeard" title="Their facial hair in the photo's colour, which they then wear">Facial hair in the photo's colour…</button>` : "")
          + (framePlain(ph) ? `<p class="hint">Those glasses keep the game's own colour: thin frames, and thin rims for men and teens, can't be made in another.</p>` : "")
          + (beardPlain(ph) ? `<p class="hint">Their facial hair keeps the game's own colour: only a goatee, a moustache and the lighter stubble can be made in the photo's.</p>` : "")
          + (ph.spec.style && ph.codes?.hair ? `<button type="button" class="btn small" id="scPhRecHair" title="A new hair colour, worn after you put it in the game">Hair in the photo's colour…</button>` : "")
          + `</div>` : "")
      + `</div>`;
  }
  // (Phase 4b, item 9) whether the photo showed the iris well enough to make an eye colour from it: the reading is
  // kept as dark brown when the iris is too dark to tell (lightness under 12), and that is no colour to copy
  const photoEyeSeen = ph => !!(ph.spec && /^#[0-9a-f]{6}$/i.test(ph.codes?.eye || "") && toLab(ph.codes.eye.slice(1).match(/../g).map(h => parseInt(h, 16) / 255))[0] >= 12);
  const photoLipOn = ph => !!(ph.src && ph.L && (ph.spec?.makeup?.lipstick || ph.spec?.cmk?.lipstick));   // (664)
  const photoBeardOn = ph => !!(ph.src && ph.L && ph.spec?.sex === "m" && ["Adult", "Elder"].includes(photoFitAge(ph)) && !ph.spec.fhair && !ph.spec.solid && BEARD_MADE.test(ph.spec.beard || ""));
  const beardPlain = ph => !!(ph.src && ph.L && ph.spec?.sex === "m" && ph.spec.beard && !ph.spec.fhair && !ph.spec.solid && !BEARD_MADE.test(ph.spec.beard));
  async function photoGameClick(ph, e, redraw) {
    const g = ph.game;
    if (!g || g.busy) return false;
    if (e.target.closest("#scPhGameGo")) { g.age = document.querySelector("#scPhGameAge")?.value || g.age; g.ask = true; g.msg = ""; redraw(); return true; }
    if (e.target.closest("#scPhGameNo")) { g.ask = false; redraw(); return true; }
    if (e.target.closest("#scPhRecEye")) {   // (Phase 4b, item 9: an eye colour of their own, made from the photo's, which they then wear)
      const sp = ph.spec;
      g.busy = true; redraw();
      let key = null;
      try {
        const got = await api(`/api/studio/make/items.json?hood=${encodeURIComponent(S.scene?.hood || current || "")}&kind=eyes&find=`);
        key = (got.items || []).find(x => x.name === "uuface_eye_" + sp.eye)?.key || (got.items || [])[0]?.key || null;
      } catch (er) { g.msg = `<p class="hint sc-err" role="alert">${esc(couldnt("start the eye colour", er))}</p>`; }
      g.busy = false;
      if (!key) { if (!g.msg) g.msg = `<p class="hint sc-err" role="alert">Couldn't start the eye colour: the game's eye colours weren't found. Check Settings → Game folders &amp; packs.</p>`; redraw(); return true; }
      g.msg = ""; redraw();
      maker({kind: "eyes", key, colour: ph.codes.eye.toLowerCase(), label: `${sp.name}'s eyes`}, got => {
        if (!got?.family || ph.spec !== sp) return;
        sp.eyeg = got.family;
        CUSTOM.clear();   // (the new colour is listed from now on)
        g.msg = `<p class="hint">${esc(sp.name || "They")} now ${sp.name ? "has" : "have"} the new eye colour. Save to keep it.</p>`;
        redraw(true);
      });
      return true;
    }
    // (664) their lipstick or facial hair in the photo's colour, started from the game's item they wear and worn once
    // it's made, as their brows are
    for (const [id, kind, words] of [["#scPhRecLip", "lipstick", ["lipstick", "it"]], ["#scPhRecBeard", "beard", ["facial hair", "it"]], ...MK_MADE.map(k => ["#scPhRec-" + k, k, [k, "it"]])]) if (e.target.closest(id)) {
      const sp = ph.spec, eyes = MK_MADE.includes(kind), want = eyes ? /./ : kind === "lipstick" ? /^uuface_lip/ : new RegExp("^" + sp.beard.replace("-", "_") + "_");
      g.busy = true; redraw();
      let it = null, colour = null;
      try {
        const [got, cu] = await Promise.all([api(`/api/studio/make/items.json?hood=${encodeURIComponent(S.scene?.hood || current || "")}&kind=makeup&find=${eyes ? "" : kind === "lipstick" ? "uuface_lip" : encodeURIComponent(sp.beard.replace("-", "_"))}`),
          customLoad(sp.sex, photoFitAge(ph)), makeupTable(), ...(kind === "beard" ? [beardOf(ph)] : [])]);
        const its = (got.items || []).filter(x => want.test(x.name) && (!eyes || x.what === kind)), plain = s => String(s || "").replace(/[^a-z0-9]/gi, "").toLowerCase().replace("onlynewmakeup", "").replace("eyss", "eyes");   // (a texture's name against its item's)
        it = eyes ? its.find(x => plain(x.name) === plain(sp.makeup?.[kind])) || its.find(x => MK_PLAIN[kind].test(x.name)) || its[0] : kind === "lipstick" ? its.find(x => plain(x.name) === plain(sp.makeup?.lipstick)) || its.find(x => x.name === "uuface_lip_classicred") || its[0] : its.find(x => x.name.endsWith("_" + sp.hair)) || its[0];
        const m = eyes ? null : makeupColours(ph.src, ph.L);
        colour = eyes ? eyeAndCheekColours(ph.src, ph.L)[kind] : kind === "lipstick" ? lipColour(m, cu) : beardMadeRgb(ph, sp) || beardColour(m, sp.beard);
      } catch (er) { g.msg = `<p class="hint sc-err" role="alert">${esc(couldnt(`start the ${words[0]}`, er))}</p>`; }
      g.busy = false;
      if (!it || !colour) { if (!g.msg) g.msg = `<p class="hint sc-err" role="alert">Couldn't start the ${words[0]}: ${it ? "its colour couldn't be read in the photo." : "the game's own wasn't found. Check Settings → Game folders &amp; packs."}</p>`; redraw(); return true; }
      g.msg = ""; redraw();
      maker({kind: "makeup", key: it.key, colour, label: `${sp.name}'s ${words[0]}`}, got => {
        if (!got?.family || ph.spec !== sp) return;
        const c = {...(sp.cmk || {})}; delete c.beard; delete c.stubble;
        sp.cmk = eyes ? {...(sp.cmk || {}), [kind]: got.family} : kind === "lipstick" ? {...(sp.cmk || {}), lipstick: got.family} : {...c, [/stubble/.test(it.name) ? "stubble" : "beard"]: got.family};
        CUSTOM.clear();
        g.msg = `<p class="hint">${esc(sp.name || "They")} now ${sp.name ? "wears" : "wear"} it. Save to keep it.</p>`;
        redraw(true);
      });
      return true;
    }
    if (e.target.closest("#scPhRecGlasses")) { await glassesInPhotoColour(ph, g, redraw); return true; }   // (P3)
    if (e.target.closest("#scPhRecBrow")) {   // (Phase 4b, item 8: their brows in the photo's brow colour, which they then wear)
      const sp = ph.spec, colour = beardRgb({rgb: hexOf(ph.browRead.rgb.map(v => 255 * v)), skin: ph.browRead.skin}, simSkinRgb(sp, customNow(sp.sex, ph.age || "Adult")));
      g.busy = true; redraw();
      let key = null;
      try {
        const got = await api(`/api/studio/make/items.json?hood=${encodeURIComponent(S.scene?.hood || current || "")}&kind=makeup&find=${encodeURIComponent("uuface_brow" + sp.brow)}`);
        const its = (got.items || []).filter(x => x.what === "eyebrows");
        key = (its.find(x => x.name === `uuface_brow${sp.brow}_${sp.hair}`) || its[0])?.key || null;
      } catch (er) { g.msg = `<p class="hint sc-err" role="alert">${esc(couldnt("start the brows", er))}</p>`; }
      g.busy = false;
      if (!key) { if (!g.msg) g.msg = `<p class="hint sc-err" role="alert">Couldn't start the brows: the game's brows weren't found. Check Settings → Game folders &amp; packs.</p>`; redraw(); return true; }
      g.msg = ""; redraw();
      maker({kind: "makeup", key, colour, label: `${sp.name}'s brows`}, got => {
        if (!got?.family || ph.spec !== sp) return;
        sp.cmk = {...(sp.cmk || {}), brows: got.family};
        CUSTOM.clear();
        g.msg = `<p class="hint">${esc(sp.name || "They")} now ${sp.name ? "has" : "have"} the new brows. Save to keep them.</p>`;
        redraw(true);
      });
      return true;
    }
    if (e.target.closest("#scPhRecHair")) {   // (0.77: a recolour in the photo's hair colour)
      const sp = ph.spec;
      maker({kind: "hair", key: sp.style, colour: ph.codes.hair.toLowerCase(), label: `${sp.name}'s hairstyle`}, got => {   // (13 Dec 2026: and they wear it)
        if (!got?.worn || ph.spec !== sp) return;
        // (657) the new hairstyle itself is worn, over the game colour nearest it: only the colour's number was kept, which nothing drew
        sp.style = got.worn; sp.sname = `${sp.name || "Their"}${sp.name ? "'s" : ""} hair in the photo's colour`.slice(0, 120);
        delete sp.hairg; if (got.tone && HAIRS.some(h => h[0] === got.tone)) sp.hair = got.tone;
        CUSTOM.clear();
        g.msg = `<p class="hint">${esc(sp.name || "They")} now ${sp.name ? "wears" : "wear"} it here. Save to keep it.</p>`;
        redraw(true);
      });
      return true;
    }
    const yes = e.target.closest("#scPhGameYes");   // (8.37, item 27: Undo is in Tracker's changes)
    if (!yes) return false;
    g.busy = true; g.msg = progHtml(null, "Making them for the game"); redraw();
    let got;
    try { got = await api("/api/studio/photosim/ingame", {id: ph.id, hood: S.scene.hood || "", age: g.age || "Adult"}); }
    catch (er) { got = {error: couldnt("put them in the game", er)}; }
    g.busy = false; g.ask = false;
    if (!got?.error) window.Studio?.photosChanged?.();
    if (got?.error) g.msg = `<p class="hint sc-err" role="alert">${esc(got.error)}</p>`;
    else {
      const notes = [got.held ? `${got.held} face ${got.held === 1 ? "value was" : "values were"} brought within the game's range.` : "",
        got.kept_clothes ? keptOffSay(got.kept_clothes, wornFor(ph), got.age || g.age || "Adult") : "",
        got.wear ? `They wear the clothes you chose as ${wearWord(got.wear)}, and the game's choice every day.` : "",
        got.left?.length ? `Their ${got.left.length > 1 ? got.left.slice(0, -1).join(", ") + " and " + got.left.at(-1) : got.left[0]} couldn't go in, so they wear the nearest there is. It may be made for another age, hair colour or skin tone, or their hairstyle may not come in it.` : "",
        accOffSay(got.off), ...copyDone(got),
        ...(got.off || []).map(k => ({made_style: "They wear the hairstyle yours was made from, in the nearest of the game's colours.", style: "Their hairstyle couldn't go in, so they wear another. It may not be made for that age, or may have left Downloads.",
          own_style: "Their hairstyle is one of the game's that the tracker can't put on a Sim in the game yet, so they wear another.",
          bottom: "The bottom you chose is gone, or isn't made for that age or kind of clothes, so they wear another.", blush: "Their blush was left off, as their face details take its place in the game.",
          body: "They have the game's usual body, not a fit or fat one.", fhair: "Their facial hair couldn't be made from the photo, so they have the nearest of the game's.",
          ...Object.fromEntries(MAKEUP_KINDS.map(([mk, t]) => ["mk_" + mk, `Your game doesn't have the ${t.toLowerCase()} they wear here, so it was left off.`]))})[k] || ""),
        got.needs ? `They use ${got.needs} ${got.needs === 1 ? "item" : "items"} from Downloads, which the game needs to show them.` : ""].filter(Boolean);
      const said = more => `<p class="hint">Saved. Next, start the game and follow steps 3 to 5 above to find them in the Sim Bin.${more}</p>`;
      if (got.same) g.msg = `<p class="hint">They're already in the game just like this${got.age ? `, as ${/^[AE]/.test(got.age) ? "an" : "a"} ${esc(got.age.toLowerCase())}` : ""}, so nothing was added.</p>`;
      else g.msg = said(notes.length ? " " + esc(notes.join(" ")) : ""); g.saved = got.same ? null : [g.msg, said("")]; g.savedAs = photoKey(ph);   // (1060: and without what's true of that age only)
    }
    await photoGameState(ph);
    redraw();
    return true;
  }
  // (0.76) The player's own song into one of the game's stations, with Undo. Sent in pieces (a request holds 4 MB).
  const SONG_MAX = 60_000_000, SONG_PIECE = 2_000_000;
  // (Phase 5, P9) opts.file: a song already chosen (a finished music video's, from its last step)
  function songDialog(opts = {}) {
    const st = {file: opts.file instanceof Blob && opts.file.size <= SONG_MAX ? opts.file : null, busy: false, msg: "", list: null, stations: [], err: ""};
    const hood = () => S.scene.hood || "";
    const load = async () => {
      let got;
      try { got = await api(`/api/studio/gamesongs?hood=${encodeURIComponent(hood())}`); }
      catch (er) { got = {error: couldnt("check the game's music", er)}; }
      st.list = got.songs || []; st.stations = got.stations || []; st.err = got.error || "";
    };
    dialog("Put a song in the game", `<div id="scSongBody"></div>`, box => {
      const body = box.querySelector("#scSongBody");
      const draw = () => {
        const pick = store.get("scSongStation", "pop"), have = st.stations.some(x => x.key === pick) ? pick : st.stations[0]?.key;
        body.innerHTML = hintMore("Your own song, played on one of the game's radio stations.",
            "The tracker copies it into the game's Music folder, where the game keeps its own stations' songs, only while the game is closed. "
            + "MP3 and WAV songs at 44.1 kHz work, like the game's own music. Undo moves the song out of the game into the tracker's data folder; nothing is deleted.")
          + `<ol class="sc-phsteps"><li>Close The Sims 2.</li><li>Choose the song and a station, then press Put in the game.</li>`
          + `<li>In the game, turn on a stereo or radio and pick that station. Songs for Create-a-Sim, Buy mode or Build mode play there instead.</li>`
          + `<li>Your song is listed with the station's own in the game's Options, then Audio, where it can be switched off.</li></ol>`
          + (st.err ? `<p class="hint sc-err" role="alert">${esc(st.err)}</p>` : "")
          + `<div class="sc-songpick"><div class="sc-tools"><button type="button" class="btn small" id="scSongFile"${st.busy ? " disabled" : ""}>Choose a song…</button>`
          + `<span class="hint">${st.file ? esc(st.file.name) : "No song chosen"}</span></div>`
          + `<input type="file" id="scSongIn" accept=".mp3,.wav,audio/mpeg,audio/wav" hidden>`
          + `<div class="sc-tools">${field("Station", `<select id="scSongStation"${st.stations.length ? "" : " disabled"}>${st.stations.map(x => `<option value="${esc(x.key)}"${x.key === have ? " selected" : ""}>${esc(x.name)}</option>`).join("")}</select>`)}`
          + `<button type="button" class="btn small primary" id="scSongGo" title="Copies it into that station; the game must be closed"${st.file && st.stations.length && !st.busy ? "" : " disabled"}>Put in the game</button></div></div>`
          + `<div id="scSongMsg" aria-live="polite">${st.msg}</div>`
          + (st.list?.length ? `<h4>In the game</h4><ul class="sc-songs">${st.list.map((r, i) => `<li>“${esc(r.file.replace(/\.(mp3|wav)$/i, "").replace(/^Sims 2 Tracker /, ""))}” on ${esc(r.station_name)}`
              + `${r.state === "saved" ? "" : " (not saved properly: Undo takes it out)"}</li>`).join("")}</ul><p class="hint">To take one out again, use Tracker's changes in the tracker.</p>` : "");
      };
      body.addEventListener("click", async e => {
        if (e.target.closest("#scSongStop")) { st.stop = true; return; }   // (8.35)
        if (st.busy) return;
        if (e.target.closest("#scSongFile")) return body.querySelector("#scSongIn").click();
        const go = e.target.closest("#scSongGo");   // (8.37, item 27: Undo is in Tracker's changes)
        if (!go) return;
        {   // (8.35) asked first, and the game checked closed before the song is sent
          const sname = st.stations.find(x => x.key === body.querySelector("#scSongStation").value)?.name || "the radio";
          st.busy = true;
          const yes = await ask({title: `Put “${st.file.name.replace(/\.[^.]+$/, "")}” on ${sname}?`, html: "<p>The Sims 2 must be closed. It's copied into the game's Music folder, and Undo takes it out again.</p>", ok: "Put it in the game"});
          const gameOpen = yes && hood() ? (await api(`/api/hood/${encodeURIComponent(hood())}/stamp`).catch(() => null))?.game : false;
          st.busy = false;
          if (!yes || !body.isConnected) return;
          if (gameOpen) { st.msg = `<p class="hint sc-err" role="alert">Couldn't put it in the game: The Sims 2 is open. Close it, then try again.</p>`; return draw(); }
        }
        st.busy = true; st.stop = false;
        let got;
        try {
          {
            const f = st.file, station = body.querySelector("#scSongStation").value;
            store.set("scSongStation", station);
            const buf = new Uint8Array(await f.arrayBuffer());
            // (8.35) a Stop button while it's sent, and nothing goes in once the box is closed or stopped
            const stopped = () => st.stop || !body.isConnected;
            for (let at = 0; at < buf.length && !stopped(); at += SONG_PIECE) {
              st.msg = progHtml(100 * at / buf.length, "Sending the song") + `<button type="button" class="btn small" id="scSongStop">Stop</button>`; draw();
              await api("/api/studio/gamesong/piece", {at, total: buf.length, b64: toB64(buf.subarray(at, at + SONG_PIECE))});
            }
            if (stopped()) {
              st.busy = false; st.stop = false;
              if (!body.isConnected) return;
              st.msg = `<p class="hint">Stopped: nothing was put in the game.</p>`;
              return draw();
            }
            st.msg = progHtml(null, "Checking it and putting it in the game"); draw();
            got = await api("/api/studio/gamesong", {hood: hood(), station, total: buf.length, name: f.name.replace(/\.[^.]+$/, "")});
            if (!got.error) {
              st.msg = `<p class="hint">Saved. It's on ${esc(got.station_name)} next time the game starts.</p>`;
              if (st.file === f) st.file = null;   // (1086: one chosen meanwhile is kept)
            }
          }
        } catch (er) { got = {error: couldnt("put it in the game", er)}; }
        st.busy = false;
        if (got?.error) st.msg = `<p class="hint sc-err" role="alert">${esc(got.error)}</p>`;
        await load(); draw();
      });
      body.addEventListener("change", e => {
        if (e.target.id === "scSongStation") store.set("scSongStation", e.target.value);
        if (e.target.id !== "scSongIn") return;
        const f = e.target.files[0]; e.target.value = "";
        if (!f) return;
        if (f.size > SONG_MAX) { st.msg = `<p class="hint sc-err" role="alert">Couldn't use that song: it's bigger than 60 MB. Try a shorter one.</p>`; return draw(); }
        if (!/\.(mp3|wav)$/i.test(f.name)) { st.msg = `<p class="hint sc-err" role="alert">Couldn't use that song: the game plays MP3 and WAV songs. Try one of those.</p>`; return draw(); }
        st.file = f; st.msg = ""; draw();
      });
      body.innerHTML = progHtml(null, "Looking at the game's music");
      load().then(() => { if (body.isConnected) draw(); });
    });
  }
  // (Phase 5, P21) What the tracker put in the game: one list, Tracker's changes (photo Sims in the Sim Bin, songs
  // on the radio and recolours, each with the same Undo). Scene is kept as it was, and D brings it back.
  async function changesList() {
    const main = window.Studio?.closed && window.opener && !window.opener.closed && window.opener.openPanel ? window.opener : null;
    if (main) { main.openPanel({kind: "changes"}); try { main.focus(); } catch {} return; }   // (Scene in a window of its own: it stays)
    await close();
    if (!S.open) openPanel({kind: "changes"});
  }
  // (0.79) An item from a Mod The Sims page the player pastes: the tracker's own update route reads the page, downloads
  // the picked files, unpacks them, checks Downloads with them in (and looks inside every file), then installs them
  // into Downloads\Sims 2 Tracker downloads\<page title> with the game closed. Undo is the Custom content page's.
  function mtsDialog() {
    dialog("Add from Mod The Sims", `<div id="scMtsBody"></div>`, box => mtsPanel(box.querySelector("#scMtsBody")));
  }
  // (Phase 4b, 2c) the same steps in any element: url, a page chosen from the online finds, read at once
  function mtsPanel(body, url = null, done = null) {   // (done: told once it's installed)
    const inst = parseInt(S.scene.hood, 10);
    const st = {url: url || store.get("scMtsUrl", ""), page: null, pick: new Set(), job: null, msg: "", busy: false};
    const bad = t => `<p class="hint sc-err" role="alert">${esc(t)}</p>`;
    {
      let timer = 0;
      const poll = async () => {
        clearTimeout(timer);
        if (!body.isConnected) return;
        let got;
        try { got = (await api(`/api/ccsources?instance=${inst}`)).update; } catch (er) { st.msg = bad(couldnt("follow the download", er)); return draw(); }
        st.job = got;
        if (got.state === "running") timer = setTimeout(poll, 800);
        draw();
      };
      const files = j => j.items.flatMap(it => it.add.map(([rel]) => rel));
      const draw = () => {
        const j = st.job, run = j?.state === "running", ready = j?.state === "ready" && j.folder;
        let h = hintMore("Custom content from a Mod The Sims page, put in your Downloads folder in a folder of its own.",
            "The tracker downloads only from Mod The Sims, and only what you tick. Before anything goes in, it unpacks the download, checks your Downloads folder "
            + "with it in, and looks inside every file for damage the game doesn't check. A damaged file isn't installed. Installing needs the game closed. "
            + "The item is linked to its page, so the Downloads check can find updates for it, and its Undo takes it out again (nothing is deleted).")
          + `<ol class="sc-phsteps"><li>Find the item on Mod The Sims and copy the address of its page.</li><li>Paste it here and press Read the page.</li>`
          + `<li>Tick the downloads you want, then Get it ready.</li><li>Close The Sims 2 and press Install.</li></ol>`
          + `<div class="sc-tools">${field("Page address", `<input type="url" id="scMtsUrl" value="${esc(st.url)}" placeholder="https://modthesims.info/d/…" size="38"${run || st.busy ? " disabled" : ""}>`)}`
          + `<button type="button" class="btn small" id="scMtsRead"${run || st.busy ? " disabled" : ""}>Read the page</button></div>`;
        if (st.page && !ready && !run) {
          h += `<h4>${esc(st.page.title)}</h4>`
            + (st.page.have.length ? `<p class="hint">Already in your Downloads from this page: ${esc(st.page.have.join(", "))}. Updates, in the Downloads check, keeps it up to date.</p>` : "")
            + `<div class="sc-mtsfiles" role="group" aria-label="Downloads on the page">${st.page.files.map(f => `<label><input type="checkbox" data-mts-file="${f.file}"${st.pick.has(f.file) ? " checked" : ""}> ${esc(f.name)}</label>`).join("")}</div>`
            + `<div class="sc-tools"><button type="button" class="btn small primary" id="scMtsGo" title="Downloads, unpacks and checks it; nothing changes yet"${st.pick.size && !st.busy ? "" : " disabled"}>Get it ready</button></div>`;
        }
        if (run) h += progOfHtml(j.progress, j.text || "Working", true)   // (the job counts 0-1, as the Custom content page reads it)
          + `<div class="sc-tools"><button type="button" class="btn small" id="scMtsCancel" title="Stops getting it ready; nothing goes in"${j.stop ? " disabled" : ""}>Cancel</button></div>`;   // (8.35)
        if (j?.state === "error") h += bad(j.error || "Couldn't get it ready. Try again.");
        if (ready) {
          const list = files(j);
          h += `<h4>Ready to install</h4><p class="hint">Into <code>Downloads\\${esc(j.folder)}</code>:</p><ul>${list.map(r => `<li>${esc(r.split(/[\\/]/).pop())}</li>`).join("")}</ul>`
            + (j.skipped?.length ? `<p class="hint">Left out: ${esc(j.skipped.join("; "))}</p>` : "")
            + (j.damaged?.length ? bad(`It can't be installed: ${j.damaged.map(d => `${d.file.split(/[\\/]/).pop()}: ${d.detail}`).join(" ")} Try another download from the page.`) : "")
            + (j.problems?.length ? `<div class="banner" role="status">⚠ <div><b>The check found ${j.problems.length === 1 ? "a problem" : j.problems.length + " problems"} with it in.</b><ul>${j.problems.map(f => `<li>${esc(f.detail)}</li>`).join("")}</ul>You can still install it, and Undo takes it out again.</div></div>` : "")
            + (j.notes?.length ? `<p class="hint">Worth a look: ${esc(j.notes.map(f => f.detail).join(" "))}</p>` : "")
            + (!j.damaged?.length && !j.problems?.length ? `<p class="hint">Checked: nothing wrong found.</p>` : "")
            + (st.warn ? `<div class="banner" role="alert">⚠ <div>${esc(st.warn)} Install it anyway?<div class="sc-tools"><button type="button" class="btn small primary" id="scMtsAnyway"${st.busy ? " disabled" : ""}>Install anyway</button><button type="button" class="btn small" id="scMtsWarnNo">Cancel</button></div></div></div>`   // (8.35: in the box, not a browser prompt)
              : `<div class="sc-tools">${j.damaged?.length ? "" : `<button type="button" class="btn small primary" id="scMtsInstall" title="Puts it in Downloads; the game must be closed"${st.busy ? " disabled" : ""}>Install</button>`}`
              + `<button type="button" class="btn small" id="scMtsCancel"${st.busy ? " disabled" : ""}>Cancel</button></div>`);
        } else if (j?.state === "ready") h += `<p class="hint">An update from the Downloads check is waiting to be installed or cancelled there first.</p>`;
        body.innerHTML = h + `<div aria-live="polite">${st.msg}</div>`;
      };
      body.addEventListener("change", e => {
        const f = e.target.closest("[data-mts-file]");
        if (f) { st.pick[f.checked ? "add" : "delete"](+f.dataset.mtsFile); draw(); }
      });
      body.addEventListener("click", async e => {
        if (st.busy) return;
        if (!inst) return;
        const read = e.target.closest("#scMtsRead"), go = e.target.closest("#scMtsGo"), inst_ = e.target.closest("#scMtsInstall, #scMtsAnyway"), cancel = e.target.closest("#scMtsCancel");
        if (e.target.closest("#scMtsWarnNo")) { st.warn = ""; return draw(); }
        if (!read && !go && !inst_ && !cancel) return;
        st.busy = true;
        if (inst_?.id === "scMtsInstall") {   // (phase 3.2) the last session came close to the game's memory limit: said before adding more
          const w = (await api(`/api/memorypeak?instance=${inst}`).catch(() => null))?.peak?.warn;
          if (w) { st.busy = false; st.warn = w; return draw(); }
        }
        st.warn = st.msg = "";
        try {
          if (read) {
            st.url = body.querySelector("#scMtsUrl").value.trim(); store.set("scMtsUrl", st.url);
            st.msg = progHtml(null, "Reading the page on Mod The Sims"); draw();
            const got = await api("/api/ccupdate", {instance: inst, action: "look", url: st.url});
            st.msg = got.error ? bad(got.error) : "";
            st.page = got.error ? null : got; st.pick = new Set(got.files?.length === 1 ? [got.files[0].file] : []);
          } else if (go) {
            await api("/api/ccupdate", {instance: inst, action: "add", url: st.url, files: [...st.pick]});
            st.busy = false; return poll();
          } else if (inst_) {
            st.msg = progHtml(null, "Installing"); draw();
            const got = await api("/api/ccupdate", {instance: inst, action: "install"});
            st.msg = got.errors?.length ? bad(couldnt("install all of it", got.errors.join("; ")))
              : `<p class="hint">Installed: ${got.installed.length} file${got.installed.length === 1 ? "" : "s"}. It's in the game next time it starts. Undo in the Downloads check takes it out again.</p>`;
            if (!got.errors?.length) done?.();
            st.page = null; st.pick.clear();
            st.job = null;
          } else {
            const got = await api("/api/ccupdate", {instance: inst, action: "cancel"});
            if (got?.stopping) { st.busy = false; return poll(); }   // (8.35: stopped mid-run, at its next step)
            st.job = null;
          }
        } catch (er) {
          st.msg = bad(/^(Couldn't|Close) /.test(er?.message || "") ? er.message
            : couldnt(`${read ? "read the page" : inst_ ? "install it" : go ? "get it ready" : "cancel it"}`, er));
        }
        st.busy = false; draw();
      });
      body.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.id === "scMtsUrl") { e.preventDefault(); body.querySelector("#scMtsRead")?.click(); } });
      if (!inst) st.msg = bad("Open a neighbourhood first: items are added to the game that plays it.");
      draw();
      if (inst) poll();
      if (inst && url) setTimeout(() => body.querySelector("#scMtsRead")?.click(), 0);
    }
  }
