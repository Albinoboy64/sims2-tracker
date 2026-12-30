  // ---- (P4, 30 Dec 2026) Eyeshadow, eyeliner and blush in the photo's colour, for one the player has already picked: what the photo's lids,
  // lash lines and cheeks look like, turned back into the paint that shows like it, as lipColour does for lips. Never a suggestion: a bare face
  // reads as a colour too (photo_marks.js says why they're menu only).
  const MK_CHEEK = [[50, 101, 118, 117, 123, 147, 187, 205], [280, 330, 347, 346, 352, 376, 411, 425]], MK_LASH = [[33, 246, 161, 160, 159, 158], [263, 466, 388, 387, 386, 385]];
  const MK_SHOWS = {eyeshadow: 0.7, blush: 0.4};   // (how much of the paint shows where it's strongest)
  const MK_REDDER = 2;   // (cheeks no redder than the forehead by this have no blush to read)
  const MK_HOLD = {eyeshadow: [[8, 88], 60], blush: [[38, 82], 55]};   // (paint kept to: lightness from and to, and how strong a colour)
  const MK_MADE = ["eyeshadow", "eyeliner", "blush"], MK_KINDS_SAID = {eyeshadow: "Eyeshadow", eyeliner: "Eyeliner", blush: "Blush"};
  const MK_PLAIN = {eyeshadow: /nsilver|eyeshadow_?blue/i, eyeliner: /eyeliner$/i, blush: /makeup$/i};   // (where they wear a made one: started from a plain one of the game's)
  const photoMkOn = (ph, kind) => !!(ph.src && ph.L && (ph.spec?.makeup?.[kind] || ph.spec?.cmk?.[kind]));
  // {eyeshadow, eyeliner, blush}: "#rrggbb" each, or null where it can't be read. cv: the photo; L: its face points
  function eyeAndCheekColours(cv, L) {
    const W = cv.width, H = cv.height, px = cv.getContext("2d").getImageData(0, 0, W, H).data, P = k => [L[k].x * W, L[k].y * H];
    const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], median = v => v.sort((a, b) => a - b)[v.length >> 1];
    const middle = cs => cs.length ? [0, 1, 2].map(i => median(cs.map(c => c[i]))) : null;
    const within = poly => {   // (the colours inside an outline, up to about 2,000 of them)
      const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]), x0 = Math.max(0, Math.floor(Math.min(...xs))), x1 = Math.min(W - 1, Math.ceil(Math.max(...xs)));
      const y0 = Math.max(0, Math.floor(Math.min(...ys))), y1 = Math.min(H - 1, Math.ceil(Math.max(...ys))), st = Math.max(1, Math.round(Math.sqrt(Math.max(1, (x1 - x0) * (y1 - y0)) / 2000))), out = [];
      for (let y = y0; y <= y1; y += st) for (let x = x0; x <= x1; x += st) {
        let c = false;
        for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; }
        if (c) { const o = (y * W + x) * 4; out.push(toLab([px[o] / 255, px[o + 1] / 255, px[o + 2] / 255])); }
      }
      return out;
    };
    const face = Math.hypot(P(10)[0] - P(152)[0], P(10)[1] - P(152)[1]), spot = k => { const [x, y] = P(k), r = face * 0.04; return [...Array(12)].map((_, i) => [x + r * Math.cos(i * Math.PI / 6), y + r * Math.sin(i * Math.PI / 6)]); };
    const skin = middle([151, 108, 337, 197].map(k => middle(within(spot(k)))).filter(Boolean));
    const none = {eyeshadow: null, eyeliner: null, blush: null};
    if (!skin) return none;
    // of an area, the part that differs most from the skin by far(): its middle colour
    const most = (cs, far, share) => cs.length < 12 ? null : middle(cs.map(c => [far(c), c]).sort((a, b) => b[0] - a[0]).slice(0, Math.ceil(cs.length * share)).map(x => x[1]));
    // (the paint: the change from bare skin made as strong as it is under the paint. A colour near grey isn't pushed past grey, or black turns
    // blue; and a shade darker than the skin is mostly the light's, so lightness is taken nearly as seen)
    const paint = (seen, kind) => {
      if (!seen) return null;
      const [[lo, hi], top] = MK_HOLD[kind], strong = Math.min(1, Math.hypot(seen[1], seen[2]) / 25), c = seen.map((v, i) => v + strong * (v - skin[i]) * (1 / MK_SHOWS[kind] - 1)), k = Math.min(1, top / (Math.hypot(c[1], c[2]) || 1));
      return fromLab([Math.min(hi, Math.max(lo, seen[0] - 6)), c[1] * k, c[2] * k]);
    };
    const lids = LIDS.flatMap(([lid, brow]) => {   // (from just over the lashes to over half way to the brow)
      const a = lid.map(P), b = brow.map(P), up = t => a.map((p, i) => mix(p, b[Math.round(i * (b.length - 1) / (a.length - 1))], t));
      const all = within(up(0.12).concat(up(0.6).reverse())).sort((p, q) => p[0] - q[0]);
      return all.slice(Math.floor(all.length * 0.2));   // (less the lashes and the line)
    });
    const lines = MK_LASH.flatMap(ks => { const a = ks.map(P), d = face * 0.012; return within(a.map(p => [p[0], p[1] - d]).concat(a.map(p => [p[0], p[1] + d * 0.4]).reverse())); });
    const cheeks = MK_CHEEK.flatMap(ks => within(ks.map(P)));
    const red = most(cheeks, c => c[1] - 0.3 * c[0], 0.4);
    const dark = lines.sort((a, b) => a[0] - b[0]).slice(0, Math.ceil(lines.length / 4));
    return {eyeshadow: paint(most(lids, c => Math.hypot(c[1] - skin[1], c[2] - skin[2]), 0.25), "eyeshadow"),
            eyeliner: lines.length < 12 ? null : fromLab(middle(dark)),
            blush: red && red[1] - skin[1] > MK_REDDER ? paint(red, "blush") : null};
  }
