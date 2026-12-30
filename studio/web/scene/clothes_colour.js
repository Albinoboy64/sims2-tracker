  // ---- (P1, 30 Dec 2026) Their clothes in the photo's own colours, in one step: the top, the bottom and each garment of a full outfit (E16's
  // parts) in the colour the photo shows on that part of them, seen on their Sim before anything is made, then made by Make for the game's own
  // routes and worn. One colour a garment: patterns and prints aren't copied. ph.tint while the panel is open.
  const TINT_LEAST = 8, TINT_ALIKE = 18, TINT_SHARE = 0.18, TINT_TRIM = 20, TINT_DARK = 28, TINT_LIGHT = 60, TINT_APART = 18, TINT_WAIST = 0.32, TINT_MOST = 6, TINT_CLOSE = 45;
  const tintLab = c => labOf(c), tintFar = (p, q) => Math.hypot(0.5 * (p[0] - q[0]), p[1] - q[1], p[2] - q[2]);
  // the colours of a part of what they wear, most of it first: [{rgb, share}]. cloth: whatWorn's; z: top, low, feet, or all for both of the first two
  function clothColours(cloth, z) {
    const ps = (z === "all" ? [...cloth.top, ...cloth.low] : cloth[z]).map(c => ({rgb: c, lab: tintLab(c)}));
    if (ps.length < TINT_LEAST) return [];
    const mean = g => [0, 1, 2].map(k => g.reduce((t, p) => t + p.lab[k], 0) / g.length), at = (g, m) => g.reduce((b, p) => { const d = tintFar(p.lab, m); return !b || d < b[0] ? [d, p] : b; }, null)[1];
    let seeds = [mean(ps)], groups = [ps];
    while (seeds.length < 5) {   // (seeds as far apart as they come; a handful of odd pixels isn't a colour)
      const far = ps.map(p => [Math.min(...seeds.map(s => tintFar(p.lab, s))), p]).sort((x, y) => x[0] - y[0]), [d, p] = far[Math.floor(far.length * 0.95)];
      if (d < TINT_ALIKE) break;
      seeds.push(p.lab);
    }
    for (let n = 0; n < 8; n++) {
      groups = seeds.map(() => []);
      for (const p of ps) { let k = 0; for (let j = 1; j < seeds.length; j++) if (tintFar(p.lab, seeds[j]) < tintFar(p.lab, seeds[k])) k = j; groups[k].push(p); }
      groups = groups.filter(g => g.length); seeds = groups.map(mean);
    }
    for (;;) {   // (like ones together)
      let near = null;
      for (let i = 0; i < seeds.length; i++) for (let j = 0; j < i; j++) { const d = tintFar(seeds[i], seeds[j]); if (d < TINT_ALIKE && (!near || d < near[0])) near = [d, i, j]; }
      if (!near) break;
      groups[near[2]].push(...groups[near[1]]); groups.splice(near[1], 1); seeds = groups.map(mean);
    }
    return groups.sort((x, y) => y.length - x.length).map(g => ({rgb: at(g, mean(g)).rgb, share: g.length / ps.length}));   // (a colour the photo has, not a muddy mean)
  }
  // which part of the person a garment is on. part: 4 a top, 16 a bottom, 8 both; where: E16's words, or the picture's own label
  function tintZone(part, where) {
    if (where === "Feet") return "feet";
    if (part === 4) return "top";
    if (part === 16) return "low";
    return /^top half|\btop\b(?! and)|shirt|jacket/i.test(where) && !/^top and/i.test(where) ? "top" : /bottom half|^bottom|pants|skirt/i.test(where) ? "low" : "all";
  }
  const tintHex = c => "#" + c.map(v => Math.round(v).toString(16).padStart(2, "0")).join(""), tintRgb = h => [1, 3, 5].map(k => parseInt(h.slice(k, k + 2), 16));
  // a colour for each garment of a piece, or null to leave it as the game has it: [{own, where}] -> ["#rrggbb" or null]. The largest garment
  // of each part takes the photo's main colour there, the next its second; a trim with nothing of its own in the photo stays, unless it's a
  // strong colour, which would clash, and takes the main one
  function tintsFor(parts, part, cloth) {
    const seen = {}, zone = parts.map(a => tintZone(part, a.where)), most = parts.map((a, i) => i).sort((i, j) => (parts[j].share || 0) - (parts[i].share || 0));
    return parts.map((a, i) => {
      const z = zone[i], got = seen[z] ||= clothColours(cloth, z), n = most.filter(j => zone[j] === z).indexOf(i);
      if (!got.length) return null;
      if (n === 0) return tintHex(got[0].rgb);
      if (got[n]?.share >= TINT_SHARE) return tintHex(got[n].rgb);
      const l = tintLab(tintRgb(a.own));
      return Math.hypot(l[1], l[2]) > TINT_TRIM ? tintHex(got[0].rgb) : null;
    });
  }
  // a full outfit's garments divided at its own waist where the photo's top and bottom are different colours: a crop top and shorts in one
  // cloth, or trousers whose lighter hips are the top's colour. textures: the plan's; changed where they're divided
  function tintHalves(textures, cloth) {
    const [top, low] = ["top", "low"].map(z => clothColours(cloth, z)[0]);
    if (!top || !low || tintFar(tintLab(top.rgb), tintLab(low.rgb)) < TINT_APART) return textures;
    return textures.map(t => {
      const at = t.waist ?? TINT_WAIST, cut = a => [{...a, to: at, where: "Top half", share: a.above}, {...a, from: at, where: "Bottom half", share: a.share - a.above}];
      if (!t.areas) return textures.length > 1 ? t : {...t, areas: cut({lab: tintLab(tintRgb(t.own)).map(v => Math.round(v * 10) / 10), from: 0, to: 1, own: t.own})};
      const [up, down] = ["Top half", "Bottom half"].map(w => t.areas.filter(a => a.where === w));
      if (up.length === 1 && down.length === 1 && tintFar(up[0].lab, down[0].lab) < TINT_CLOSE) {   // (near enough in colour to be taken for each other: told apart by height alone)
        const lab = up[0].lab.map((v, k) => Math.round((v + down[0].lab[k]) * 5) / 10);
        return {...t, areas: t.areas.map(a => a === up[0] ? {...a, lab, to: at} : a === down[0] ? {...a, lab, from: at} : a)};
      }
      const areas = t.areas.flatMap(a => a.where !== "Feet" && a.from < at - 0.08 && a.to > at + 0.08 ? cut(a) : [a]);
      if (areas.length > TINT_MOST) return t;
      return {...t, areas};
    });
  }
  // the recipe Make for the game takes for a piece
  const tintRecipe = p => ({textures: p.textures.map((t, k) => {
    const mine = p.rows.filter(r => r.at === k);
    if (!mine.some(r => r.on && r.colour)) return "keep";
    const first = mine.find(r => r.on && r.colour).colour;
    return {style: "even", colour: first, second: first, amount: 50, ...(t.areas ? {areas: t.areas.map((a, i) => ({lab: a.lab, from: a.from, to: a.to, colour: mine[i].on ? mine[i].colour : null}))} : {})};
  })});
  const tintKeeps = p => tintRecipe(p).textures.every(t => t === "keep");
  const tintWorn = ph => `${ph.spec?.outfit || ""}|${ph.spec?.bottom || ""}`;
  // what they wear, each piece with its garments and the photo's colours for them; opens the panel
  async function tintOpen(ph, redraw) {
    const sp = ph.spec, worn = tintWorn(ph), hood = S.scene?.hood || current || "", t = ph.tint = {worn, busy: true, msg: progHtml(null, "Reading the clothes' colours in the photo"), pieces: [], ids: new Map()};
    redraw();
    try {
      await window.Studio.makerParts();
      const {cloth} = await photoLook(ph);
      if (cloth.top.length + cloth.low.length < TINT_LEAST) throw new Error("their clothes weren't clear in the photo");
      for (const [key, name] of [[sp.outfit, sp.oname], [sp.bottom, sp.bname]]) if (key) {
        const got = await api("/api/studio/make/plan", {hood, kind: "clothes", key});
        if (got.error) throw new Error(got.error);
        const part = got.what === "top" ? 4 : got.what === "bottom" ? 16 : 8, rows = [], textures = part === 8 ? tintHalves(got.textures, cloth) : got.textures;
        textures.forEach((x, k) => rows.push(...(x.areas || [{own: x.own, where: x.label}]).map(a => ({at: k, own: a.own, where: a.where, share: a.share}))));
        tintsFor(rows, part, cloth).forEach((c, i) => { rows[i].colour = c || rows[i].own; rows[i].on = !!c; });
        t.pieces.push({key, name, part, textures, rows});
      }
      if (ph.tint !== t) return;
      t.none = t.pieces.every(tintKeeps);
      t.busy = false; t.msg = "";
    } catch (e) { if (ph.tint === t) { t.busy = false; t.failed = true; t.msg = `<p class="hint sc-err" role="alert">${esc(couldnt("read the clothes' colours", errWhy(e, "read the clothes' colours") || e))}</p>`; } }
    if (ph.tint !== t) return;
    redraw();
    if (!t.failed) await tintLook(ph);
  }
  // the painted pictures, on their Sim (ph.tint.ids: the game's picture's name to the painted one's)
  let tintN = 0;
  async function tintLook(ph) {
    const t = ph.tint, n = ++tintN;
    if (!t || !ph.redraw3) return;
    const ids = new Map(), made = [];
    try {
      for (const [i, p] of t.pieces.entries()) if (!tintKeeps(p)) {
        const got = await api("/api/studio/make/preview", {hood: S.scene?.hood || current || "", kind: "clothes", key: p.key, recipe: tintRecipe(p), size: 512});
        if (got.error) throw new Error(got.error);
        for (const pic of got.pictures) {
          const id = `tint${n}-${i}-${pic.index}`, bin = atob(pic.rgba), px = new Uint8Array(bin.length);
          for (let k = 0; k < bin.length; k++) px[k] = bin.charCodeAt(k);
          made.push([id, {w: pic.w, h: pic.h, rgba: px}]);
          for (const was of p.textures[pic.index].tids || []) ids.set(was, id);
        }
      }
    } catch (e) { if (ph.tint === t && n === tintN) { t.msg = `<p class="hint sc-err" role="alert">${esc(couldnt("show the colours", errWhy(e, "show the colours") || e))}</p>`; ph.tintDraw?.(); } return; }
    if (ph.tint !== t || n !== tintN) return;
    tintForget();
    for (const [id, pic] of made) F3D_TEX.set(id, Promise.resolve(pic));
    t.ids = ids;
    await ph.redraw3();
  }
  const tintForget = () => { for (const id of [...F3D_TEX.keys()]) if (/^tint\d+-/.test(id)) F3D_TEX.delete(id); };
  // the drawing of their Sim with the painted pictures in place of the game's, while they're still in the clothes the panel was opened for
  function tintedFace(ph, face) {
    const ids = ph.tint?.worn === tintWorn(ph) ? ph.tint.ids : null;
    if (!ids?.size) return face;
    const to = v => typeof v === "string" ? ids.get(v) || v : Array.isArray(v) ? v.map(to) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, k === "mesh" ? x : to(x)])) : v;
    return to(face);
  }
  function tintHtml(ph) {
    const t = ph.tint;
    if (!t || t.worn !== tintWorn(ph)) return "";
    const flat = t.pieces.some(p => p.rows.some(r => r.on && tintLab(tintRgb(r.own))[0] < TINT_DARK && tintLab(tintRgb(r.colour))[0] > TINT_LIGHT));
    const word = (p, r) => p.part === 8 ? p.rows.length > 1 && r.where ? esc(r.where[0].toUpperCase() + r.where.slice(1)) : "Outfit" : `${p.part === 16 ? "Bottom" : "Top"}${p.rows.length > 1 && /part|feet/i.test(r.where || "") ? `, ${esc(r.where.toLowerCase())}` : ""}`;
    const same = (p, i) => p.rows.filter((r, j) => j < i && word(p, r) === word(p, p.rows[i])).length;
    return `<div class="sc-tint" id="scPhTint" role="group" aria-label="Clothes in the photo's colours">`
      + (t.failed || t.busy && !t.pieces.length ? "" : t.pieces.map((p, i) => p.rows.map((r, j) => `<div class="sc-mvrow" role="group" aria-label="${word(p, r)}${same(p, j) ? ` ${same(p, j) + 1}` : ""}"><label class="sc-check"><input type="checkbox" data-tint-on="${i}-${j}"${r.on ? " checked" : ""}${t.busy ? " disabled" : ""}> ${word(p, r)}${same(p, j) ? ` ${same(p, j) + 1}` : ""}</label>`
          + (r.on ? window.StudioColour.field(`scPhTint-${i}-${j}`, r.colour, `${word(p, r)}${same(p, j) ? ` ${same(p, j) + 1}` : ""}, its colour`) : `<span class="hint">As it is</span>`) + `</div>`).join("")).join("")
        + `<p class="hint">${t.none ? "Their clothes' colours weren't clear in the photo, so tick a part and choose its colour." : "Each part has one colour from the photo: patterns and prints aren't copied."}${flat ? " Very dark clothes made this light can look flat." : ""}</p>`)
      + `<div id="scPhTintMsg" aria-live="polite">${t.msg || ""}</div><div class="sc-tools">`
      + (t.failed ? "" : `<button type="button" class="btn small primary" id="scPhTintGo" title="Makes them for Create-a-Sim; the game must be closed"${t.busy || t.pieces.every(tintKeeps) ? " disabled" : ""}>Put in the game…</button>`)
      + `<button type="button" class="btn small" id="scPhTintNo"${t.making ? " disabled" : ""}>Cancel</button></div></div>`;
  }
  // the panel's colours and buttons, on the Clothes box's own parent; draw: the Clothes box again
  function tintWire(ph, host, draw, mine) {
    ph.tintDraw = draw;
    let late = 0;
    const later = () => { clearTimeout(late); late = setTimeout(() => tintLook(ph), 250); };
    const row = id => { const [i, j] = id.split("-").map(Number); return ph.tint?.pieces[i]?.rows[j]; };
    host.addEventListener("change", e => {
      const k = e.target.dataset?.tintOn, r = k && row(k);
      if (r) { r.on = e.target.checked; draw(); later(); }
    });
    window.Studio.makerParts?.().then(() => {
      const set = (id, c, over) => { const r = id.startsWith("scPhTint-") && row(id.slice(9)); if (!r) return; r.colour = c; later(); if (over) draw(); };
      window.StudioColour.wire(host, (id, c) => set(id, c), (id, c) => set(id, c, true));
    }).catch(() => {});
    host.addEventListener("click", async e => {
      if (e.target.closest("#scPhTintOpen") && ph.spec?.outfit && ph.src) return tintOpen(ph, draw);
      if (e.target.closest("#scPhTintNo")) { const seen = ph.tint?.ids.size; ph.tint = null; tintForget(); draw(); if (seen) ph.redraw3?.(); return; }
      if (e.target.closest("#scPhTintGo") && ph.tint && !ph.tint.busy) return tintMake(ph, draw, mine);
    });
  }
  // each piece with a colour of its own made and put in the game (Make for the game's question first), then worn
  async function tintMake(ph, draw, mine) {
    const t = ph.tint, sp = ph.spec, hood = S.scene?.hood || current || "", who = sp.name || "Photo Sim", doing = t.pieces.filter(p => !tintKeeps(p));
    if (!await window.StudioMaker.askPut(hood) || ph.tint !== t || t.busy) return;
    t.busy = t.making = true; let done = 0;
    for (const p of doing) {
      t.msg = progHtml(null, doing.length > 1 ? `Making the ${p.part === 16 ? "bottom" : "top"}` : "Making it, checking it and saving it"); draw();
      let got;
      try { got = await api("/api/studio/make", {hood, kind: "clothes", key: p.key, recipe: tintRecipe(p), name: `${who.slice(0, 20)} in photo colours`}); }
      catch (e) { got = {error: couldnt("put them in the game", e)}; }
      if (got.error || !got.worn) { t.msg = `<p class="hint sc-err" role="alert">${esc(got.error || "Couldn't put them in the game: the tracker didn't say which was made. Try again.")}${done ? " The top is made, and they wear it." : ""}</p>`; break; }
      done++;
      const name = `${p.name ? wearName(p.name) : "Clothes"} in the photo's colours`.slice(0, 120);
      if (ph.spec !== sp || t.worn !== tintWorn(ph)) continue;   // (they were changed meanwhile: made, not worn)
      if (p.part === 16) { sp.bottom = got.worn; sp.bname = name; } else { sp.outfit = got.worn; sp.oname = name; }
      p.key = got.worn; t.worn = tintWorn(ph); p.rows.forEach(r => { r.on = false; });
      (ph.chose ??= new Set()).add("outfit");
    }
    t.busy = t.making = false; CUSTOM.clear();
    if (done === doing.length) { ph.tint = null; tintForget(); mine(`${sp.name || "They"} now ${sp.name ? "wears" : "wear"} them. Save to keep them. They're in Create-a-Sim too, with Undo in Tracker's changes.`); }
    draw(); await ph.redraw3?.();
  }
