  // ---- (P5, 30 Dec 2026) Earrings in the photo: each ear cut out upright, the whole of it and its lobe close up, as SigLIP 2's picture half sees them
  // (hair_match.js; only when it's on this PC), and a small reader on top (earring_looks.json, tools/earring_looks.py). It says there are earrings or
  // nothing at all, never that there are none: ears hidden by hair often read as bare. Studs and hoops are put on by themselves; hanging ones are only
  // offered, as the game has none in plain gold or silver, and none for men. Measured in STAGE_LEDGER.
  const EARRINGS_BY_LOOK = true, EAR_TURNED = 0.22;   // (an ear on the far side of a face turned this much isn't looked at)
  const GEMS = {blue: [44, 74, 168], green: [38, 122, 70], purple: [112, 58, 140], red: [168, 34, 44], topaz: [206, 146, 52]};   // (what the game's gem studs look like)
  const DROPS = {shell_blue: [96, 140, 190], chandelier_green: [70, 130, 80], chandelier_orange: [214, 122, 50], chandelier_pink: [214, 100, 150], fan_black: [40, 38, 42], fan_blue: [60, 96, 170], fan_pink: [220, 130, 160]};
  let earShipP = null;
  const earShip = of => (earShipP ||= fetch("/studio/earring_looks.json").then(r => { if (!r.ok) throw new Error("the earrings' numbers aren't here"); return r.json(); }).then(t => {
    if (t.model !== of) throw new Error("the earrings' numbers are another model's");
    const whole = ([a, b, add]) => [[a, b].flatMap(([p, n]) => hairUnpack(p)[0].map(x => x * n)), add], all = o => Object.entries(o).map(([k, v]) => [k, whole(v)]);
    return {least: t.least, earring: whole(t.earring), kind: all(t.kind), metal: all(t.metal)};
  }).catch(e => { earShipP = null; throw e; }));
  // the two cuts of each ear in view: [{side, whole, lobe}], the face always on the left of the cut
  function earCuts(src, L, W, H) {
    const at = k => [L[k].x * W, L[k].y * H], top = at(10), chin = at(152), fh = Math.hypot(top[0] - chin[0], top[1] - chin[1]), u = [(top[0] - chin[0]) / fh, (top[1] - chin[1]) / fh], rt = [-u[1], u[0]];
    const along = (p, q) => (p[0] - q[0]) * rt[0] + (p[1] - q[1]) * rt[1], mid = along(at(1), at(234)) / along(at(454), at(234)), out = [];
    for (const [side, k, sg] of [[0, 234, -1], [1, 454, 1]]) {
      if (side ? mid > 1 - EAR_TURNED : mid < EAR_TURNED) continue;
      const p = at(k), c = [0, 1].map(i => p[i] + rt[i] * sg * 0.05 * fh - u[i] * 0.19 * fh), t = 448 / (0.62 * fh), cv = () => { const x = document.createElement("canvas"); x.width = x.height = 448; return x; };
      const whole = cv(), g = whole.getContext("2d", {willReadFrequently: true});
      g.fillStyle = "rgb(128,128,128)"; g.fillRect(0, 0, 448, 448); g.imageSmoothingQuality = "high";
      if (!side) { g.translate(448, 0); g.scale(-1, 1); }
      g.transform(rt[0] * t, -u[0] * t, rt[1] * t, -u[1] * t, 224 - t * (rt[0] * c[0] + rt[1] * c[1]), 224 + t * (u[0] * c[0] + u[1] * c[1]));
      g.drawImage(src, 0, 0, W, H);
      const lobe = cv(), l = lobe.getContext("2d", {willReadFrequently: true});
      l.imageSmoothingQuality = "high"; l.drawImage(whole, 130, 70, 240, 240, 0, 0, 448, 448);
      out.push({side, whole, lobe});
    }
    return out;
  }
  // the earrings in a photo: {kind: stud, drop, small or large, metal: gold, silver or colour, set, lab, sure}, or null when none were made out
  async function earringsLike(src, L) {
    if (!(PH.earringsByLook ?? EARRINGS_BY_LOOK)) return null;
    const got = await hairLooksReady();
    if (!got.model) return null;
    const ship = await earShip(got.of), says = (v, [w, add]) => w.reduce((t, x, i) => t + x * v[i], add), first = (v, list) => list.map(([k, w]) => [says(v, w), k]).sort((a, b) => b[0] - a[0]).map(x => x[1]);
    let best = null;
    for (const c of earCuts(src, L, src.width, src.height)) {
      const v = [...await sigEmbed(c.whole, null, null), ...await sigEmbed(c.lobe, null, null)], sure = says(v, ship.earring);
      if (!best || sure > best.sure) best = {sure, v, c};
    }
    if (!best || best.sure < ship.least) return best && {sure: best.sure};
    const metal = first(best.v, ship.metal), kind = first(best.v, ship.kind)[0];
    return {kind, metal: metal[0], set: metal.find(m => m !== "colour"), lab: metal[0] === "colour" ? earColour(best.c, kind === "drop") : null, sure: best.sure};
  }
  // a coloured earring's own colour, [L, a, b], or null: the patch nearest the lobe that isn't skin and stands by itself. One that runs off the cut is
  // hair or what's behind (a hanging earring may run off the bottom)
  function earColour({lobe}, hangs) {
    const N = 112, px = lobe.getContext("2d").getImageData(0, 0, 448, 448).data, lab = [], mid = v => v.sort((a, b) => a - b)[v.length >> 1];
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const q = ((y * 4 + 2) * 448 + x * 4 + 2) * 4; lab.push(toLab([px[q] / 255, px[q + 1] / 255, px[q + 2] / 255])); }
    const cheek = lab.filter((_, i) => i % N > 25 && i % N < 55 && i / N > 25 && i / N < 65), skin = [0, 1, 2].map(k => mid(cheek.map(c => c[k])));
    const other = lab.map(c => Math.hypot(0.5 * (c[0] - skin[0]), c[1] - skin[1], c[2] - skin[2]) > 20), done = new Uint8Array(N * N);
    let best = null;
    for (let s = 0; s < N * N; s++) {
      if (!other[s] || done[s]) continue;
      const patch = [s]; let off = false, near = 1e9;
      done[s] = 1;
      for (let k = 0; k < patch.length; k++) {
        const i = patch[k], x = i % N, y = i / N | 0;
        if (!x || x === N - 1 || !y || y === N - 1 && !hangs) off = true;
        near = Math.min(near, Math.hypot(x - 52, y - 56));
        for (const [n, ok] of [[i - 1, x > 0], [i + 1, x < N - 1], [i - N, y > 0], [i + N, y < N - 1]]) if (ok && other[n] && !done[n]) { done[n] = 1; patch.push(n); }
      }
      if (!off && patch.length >= 12 && near < 30 && (!best || Math.sqrt(patch.length) - near > best[0])) best = [Math.sqrt(patch.length) - near, patch];
    }
    if (!best) return null;
    const strong = best[1].map(i => lab[i]).sort((a, b) => Math.hypot(b[1], b[2]) - Math.hypot(a[1], a[2])).slice(0, Math.max(6, best[1].length >> 1)), c = [0, 1, 2].map(k => mid(strong.map(v => v[k])));
    return Math.hypot(c[1], c[2]) < 12 || Math.hypot(c[1] - skin[1], c[2] - skin[2]) < 16 ? null : c;   // (skin's own tint on something black isn't its colour)
  }
  // the nearest of the game's, for an age and sex ("3f"): a look's key, or null when it has nothing like them for these
  function earringsNearest(like, at) {
    if (!like?.kind) return null;
    const has = k => !!ACC?.earrings?.["earring" + k]?.at[at], metal = like.metal === "colour" ? like.set || "gold" : like.metal;
    const near = (from, name) => { const lab = c => toLab(c.map(v => v / 255)), p = like.lab; return Object.entries(from).filter(([k]) => has(name(k))).map(([k, c]) => [Math.hypot(...lab(c).map((v, i) => (i ? 1 : 0.5) * (v - p[i]))), name(k)]).sort((a, b) => a[0] - b[0])[0]?.[1]; };
    const pick = like.kind === "stud" ? like.metal === "colour" ? like.lab ? near(GEMS, k => `gemstud_${metal}_${k}`) : `gemstud_${metal}_clear` : `ballstud_${metal}`
      : like.kind === "drop" ? like.lab ? near(DROPS, k => k) : like.metal === "gold" ? "shell_tanbrown" : "shell_creamsalmon"
        : like.kind === "large" && has(`hooplarge_${metal}`) ? `hooplarge_${metal}` : `hoopsmall_${metal}`;
    return pick && has(pick) ? "earring" + pick : null;
  }
  const earringsAt = ph => earringsNearest(ph.earringsLike, `${{Child: 1, Teen: 2, Elder: 4}[ph.age] || 3}${ph.spec.sex}`);
  const earringsWorn = ph => ph.earringsLike?.kind && ph.earringsLike.kind !== "drop" ? earringsAt(ph) : null;   // (put on by themselves)
  // what Glasses and jewellery starts with, ticked: what the photo shows
  function accSeen(ph) {
    const ear = earringsWorn(ph);
    return {...(ph.glasses ? {glasses: glassesFor(ph)} : {}), ...(ear ? {earrings: ear} : {})};
  }
  // what's said about them under the tick box
  function accSaid(ph) {
    const ear = earringsAt(ph), drop = ph.earringsLike?.kind === "drop", seen = [ph.glasses && (ph.glasses === "sun" ? "sunglasses" : "glasses"), ear && "earrings"].filter(Boolean).join(" and ");
    if (!ph.accOn) return seen ? `<p class="hint">The photo shows ${seen}: tick Glasses and jewellery to add them.</p>` : "";
    if (!ear || !drop || ph.spec.acc?.earrings) return "";
    return `<p class="hint">The photo shows hanging earrings. The game's nearest are ${esc(ACC.earrings[ear].name.toLowerCase())}.</p><div class="sc-tools"><button type="button" class="btn small" id="scPhEarDrop" data-look="${esc(ear)}">Wear them</button></div>`;
  }
