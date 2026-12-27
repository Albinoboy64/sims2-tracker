/* Sims 2 Tracker Studio: Make for the game (stages 1 and 2, docs/CONTENT_MAKER_PROPOSAL.md).

   One screen for everything Studio makes for the game. Stage 1 makes new colours of the game's own hair, clothes and
   furniture (studio/recolour.py, studio/furniture.py), painted by a recipe (studio/paint.py): one colour, or two as
   streaks, ombré or tips, with a pattern, the player's own picture and paint by hand laid over it, the colours picked
   by hand or from a photo. Photo Sims and songs, made in Scene, are listed here too with everything else Studio put in
   the game, each with Undo. Stage 2 adds new colours of the game's make-up, eyebrows and facial hair (studio/makeup.py),
   made and checked here but held back from the game until their in-game test.

   The thing is drawn in 3D as it is changed: hair, clothes and make-up on a stand-in Sim of the right age and sex,
   furniture on its own. Each painted picture is put in the 3D view's texture store (F3D_TEX, index.html) under an id of its own and
   the drawing's ids moved to it, so the view never fetches it. Put in the game goes through the server's one way to
   write (MadeFolder.save: the game closed, checked twice, recorded, Undo). Furniture colours passed their in-game
   test on 12 Dec 2026; the server still says per plan whether a kind may go in the game ("tested"). */
(() => {
  "use strict";
  // ---------------------------------------------------------------- what can be made
  const KINDS = [
    {key: "hair", title: "Hair colours", text: "Any hairstyle in your own colours: even, streaks, ombré or tips, a pattern or your own picture.", status: "ready"},
    {key: "clothes", title: "Clothes colours", text: "Tops, bottoms and full outfits in new colours, patterns or a picture of your own.", status: "ready"},
    {key: "furniture", title: "Furniture colours", text: "A new colour for a sofa, bed or any piece with the game's colour choices.", status: "ready"},
    {key: "sims", title: "Sims from photos", text: "A Sim made from a photo, into the Sim Bin. Made in Scene.", status: "ready", scene: "photo"},
    {key: "songs", title: "Songs on the radio", text: "Your own song on one of the game's stations. Made in Scene.", status: "ready", scene: "song"},
    {key: "skins", title: "Skin tones", text: "Skin tones of your own, which children can inherit.", status: "ready"},
    {key: "makeup", title: "Make-up, brows and beards", text: "Lipstick, eyeshadow, eyeliner, blush, eyebrows and facial hair in new colours.", status: "ready"},
    {key: "eyes", title: "Eye colours", text: "Eye colours of your own, which children can inherit.", status: "ready"},
    {key: "accessories", title: "Glasses and jewellery", text: "Glasses, earrings and bracelets in new colours.", status: "ready"},
    {key: "pets", title: "Pet coats", text: "New coat colours for dogs and cats, for the whole coat or any marking.", status: "ready"},
    {key: "paintings", title: "Paintings", text: "A photo or short video of your own in one of the game's paintings, posters or tapestries.", status: "ready", as: "furniture"},
    {key: "walls", title: "Walls and floors", text: "Wallpapers and floor coverings in new colours or from a picture.", status: "ready"},
    {key: "outdoors", title: "Roofs, fences and ground", text: "Roof coverings, fences and ground paints in new colours or from a picture.", status: "ready", as: "walls"},
    {key: "tables", title: "Furniture from sizes", text: "Tables, desks, chairs, sofas and bookcases to your own sizes, used by Sims like the game's.", status: "ready"},
    {key: "decor", title: "Decor from a photo", text: "A vase, jug or ornament shaped from your photo, used by Sims like the game's sculptures.", status: "ready"},
    {key: "hairstyles", title: "Hairstyles", text: "A photo Sim's hairstyle, reshaped to their photo, as a new style for adults.", status: "ready"},
    {key: "shapes", title: "New shapes", text: "Clothes, hair, glasses and jewellery made looser, longer or larger, or reshaped in Blender.", status: "ready"}];
  const STATUS = {ready: ["ready", "Ready"], test: ["test", "Needs a game test"], later: ["no", "Later"]};
  // (Phase 5) the start screen's groups, in the order players look for them; the Lot maker joins Homes in Phase 6
  const GROUPS = [["A Sim's looks", ["hair", "hairstyles", "makeup", "eyes", "skins", "accessories", "pets"]], ["Clothes", ["clothes", "shapes"]],
                  ["Homes", ["furniture", "paintings", "walls", "outdoors", "tables", "decor"]], ["Sims and sound", ["sims", "songs"]]];
  const LOOKS = new Set(GROUPS[0][1]);   // (made for a Sim's looks: Use on a photo Sim afterwards, P19)
  const STYLES = [["even", "Even"], ["streaks", "Streaks"], ["ombre", "Ombré"], ["tips", "Tips"]];
  const PATTERNS = [["none", "None"], ["stripes", "Stripes"], ["checks", "Checks"], ["dots", "Dots"]];
  const VIEWS = [["Front", 0], ["Side", Math.PI / 2], ["Back", Math.PI]];
  const PREVIEW = 256, QUICK = 128, LAYER_MAX = 1024;
  const PAINT_BYTES = 400e6;   // (what Undo may keep of paintings: about 100 whole repaints of the largest picture; strokes take far less)
  const PARTS = {TXTR: ["picture", "pictures"], TXMT: ["material", "materials"], GZPS: ["Create-a-Sim entry", "Create-a-Sim entries"],
                 BINX: ["catalogue entry", "catalogue entries"], "3IDR": ["list of links", "lists of links"], MMAT: ["colour choice", "colour choices"],
                 XTOL: ["make-up entry", "make-up entries"], XMOL: ["glasses or jewellery entry", "glasses or jewellery entries"],
                 SKIN: ["skin tone", "skin tones"], IMG: ["icon", "icons"], CRES: ["model", "models"], SHPE: ["shape", "shapes"],
                 GMND: ["mesh node", "mesh nodes"], GMDC: ["mesh", "meshes"]};
  const partWords = k => k === "XTOL" && M.kind === "eyes" ? ["eye colour entry", "eye colour entries"] : PARTS[k];
  const MADE = [   // (everything Studio put in the game, the same routes as Scene's own list)
    {key: "recolours", list: "/api/studio/recolours", undo: "/api/studio/recolour/undo", title: "Made for the game",   // (8.35: not only colours)
     name: r => r.what || r.file},
    {key: "sims", list: "/api/studio/photosim/ingame", undo: "/api/studio/photosim/ingame/undo", title: "Sims in the Sim Bin",
     name: r => (r.what || r.file).replace(/^Sims 2 Tracker /, "")},
    {key: "songs", list: "/api/studio/gamesongs", undo: "/api/studio/gamesong/undo", title: "Songs on the radio",
     name: r => `“${r.file.replace(/\.(mp3|wav)$/i, "").replace(/^Sims 2 Tracker /, "")}” on ${r.station_name}`}];

  const M = {open: false, box: null, hood: "", kind: "", from: "game", find: "", items: null, total: 0, item: null, plan: null, cards: new Map(), fAge: "", fWhat: "",
             recipes: [], at: 0, age: "", sex: "f", stage: null, view: null, yaw: 0, tilt: 0, zoom: 1, turning: 0, gen: 0, pics: null, tone: "",
             undo: [], redo: [], check: null, tab: "game", small: true, name: "", busy: false, msg: "", made: null, madeErr: [],
             photo: null, pickFor: "colour", paintOn: false, brush: {colour: "#ffffff", size: 12, rub: false}, dirty: false,
             err: "", preset: null, scene: null, genetic: "off", gval: null};
  const $m = s => M.box?.querySelector(s);
  const overlay = () => M.kind === "makeup" || M.kind === "eyes";   // (studio/makeup.py's kinds: face overlays)
  const outdoor = () => M.kind === "walls" && ["roof", "fence", "terrain"].includes(M.plan?.what);   // (8.47)
  const laidFlat = () => M.kind === "accessories" || M.kind === "pets" || M.kind === "skins" || M.kind === "hairstyles" || M.kind === "walls";   // (Phase 4b: shown as their pictures, not worn; Phase 6: walls and floors tiled)
  const hex = c => "#" + c.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
  const rgb = h => [1, 3, 5].map(k => parseInt(h.slice(k, k + 2), 16));
  const why = e => errWhy(e) || "the tracker didn't answer";   // (D13: the page's own wording of a reason)
  // (989) a name to start from, as much as the box takes (40 letters), never cut in the middle of a word
  // (1024) a label's own name, without the colour or kind after it (", brown"): a comma before a capital is part of the name ("EZ Evac, Inc.")
  const ownName = s => s.split(/, (?=[a-z\d])/)[0];
  const nameFits = s => s.length <= 40 ? s : s.slice(0, 41).replace(/\s+\S*$/, "").slice(0, 40);
  const errP = t => `<p class="hint sc-err" role="alert">${esc(t)}</p>`;
  const say = t => `<p class="hint">${esc(t)}</p>`;
  const TYPING = "input:not([type=range]):not([type=checkbox]):not([type=radio]):not([type=file]), textarea";   // (8.35: Esc leaves these)
  const WORDS = "input:not([type=range]):not([type=color]):not([type=checkbox]):not([type=radio]):not([type=file]), textarea";   // (8.37: their own Undo; sliders and colours use the maker's)
  const BSI_LINK = `<a href="https://modthesims.info/d/690428/" target="_blank" rel="noopener noreferrer">Body Shop Installer for Legacy Collection</a>`;   // (8.35: a named link)

  // ---------------------------------------------------------------- a recipe for each picture
  function fresh(colour = "#3a5fcd") {
    return {keep: false, style: "even", colour, second: "#e8d8b0", amount: 50, start: "",
            pattern: {kind: "none", colour: "#ffffff", size: 32}, picture: null, paint: null};
  }
  // (what Undo keeps: everything but the painting, which is kept as a copy of its pixels)
  const snap = () => JSON.stringify(M.recipes.map(r => ({...r, paint: null, picture: r.picture ? {...r.picture, img: null} : null})));
  const paints = () => M.recipes.map(r => r.paint ? Studio.keepPicture(r.paint) : null);
  const state = () => ({s: snap(), p: paints(), imgs: M.recipes.map(r => r.picture?.img || null), sizes: M.plan?.textures?.map(t => t.size?.slice())});   // (8.37: a wall's picture size too)
  function remember() {
    M.undo.push(state());
    while (M.undo.length > Studio.UNDO || M.undo.length > 1 && Studio.picturesSize(M.undo) > PAINT_BYTES) M.undo.shift();
    M.redo = []; M.dirty = true; M.check = null; M.ver = (M.ver || 0) + 1;
    topBar();
  }
  function restore(st) {
    const list = JSON.parse(st.s);
    M.recipes = list.map((r, k) => {
      if (r.picture) r.picture.img = st.imgs[k];
      if (st.p[k]) { r.paint = canvasOf(st.p[k].width, st.p[k].height); Studio.putPicture(st.p[k], r.paint); }
      return r;
    });
    if (st.sizes && M.plan) M.plan.textures.forEach((t, k) => { if (st.sizes[k]) t.size = st.sizes[k].slice(); });
    M.check = null;
  }
  function step(back) {
    const from = back ? M.undo : M.redo, to = back ? M.redo : M.undo;
    if (!from.length) return;
    to.push(state());
    restore(from.pop()); M.ver = (M.ver || 0) + 1;
    draw(); flat(); look();   // (8.37: the paint view at once, not when the preview comes back)
  }
  const canvasOf = (w, h) => Object.assign(document.createElement("canvas"), {width: w, height: h});
  const sizeOf = k => { const s = M.plan?.textures[k]?.size || [256, 256]; const f = Math.min(1, LAYER_MAX / Math.max(...s)); return [Math.max(1, Math.round(s[0] * f)), Math.max(1, Math.round(s[1] * f))]; };

  // The layer laid over a picture's colours: the pattern, then the player's own picture, then what they painted, on a
  // see-through canvas the size of the game's picture. Null when there's nothing on it.
  function layerOf(r, k) {
    const has = r.pattern.kind !== "none" || r.picture?.img || r.paint;
    if (!has) return null;
    const [w, h] = sizeOf(k), cv = canvasOf(w, h), g = cv.getContext("2d");
    drawPattern(g, w, h, r.pattern);
    if (r.picture?.img) {   // (Phase 6: in a painting, filling the area its picture part covers, turned upright)
      const pt = M.plan?.painting?.part === k ? M.plan.painting : {box: [0, 0, 1, 1], turn: 0, mirror: false};
      const b = pt.box, bx = b[0] * w, by = b[1] * h, bw = (b[2] - b[0]) * w, bh = (b[3] - b[1]) * h;
      const side = pt.turn % 180 ? [bh, bw] : [bw, bh];   // (the area as the photo sees it)
      const im = r.picture.img.full || r.picture.img, s = r.picture.scale / 100 * Math.max(side[0] / im.width, side[1] / im.height);
      g.save(); g.beginPath(); g.rect(bx, by, bw, bh); g.clip();
      g.globalAlpha = r.picture.opacity / 100;
      g.translate(bx + bw / 2, by + bh / 2); g.rotate(pt.turn * Math.PI / 180);
      g.translate((pt.mirror ? -1 : 1) * side[0] * (r.picture.x - 50) / 100, side[1] * (r.picture.y - 50) / 100);
      if (pt.mirror) g.scale(-1, 1);
      g.drawImage(im, -im.width * s / 2, -im.height * s / 2, im.width * s, im.height * s);
      g.restore();
    }
    if (r.paint) g.drawImage(r.paint, 0, 0, w, h);
    return cv;
  }
  function drawPattern(g, w, h, p) {
    if (p.kind === "none") return;
    const n = Math.max(4, Math.min(256, p.size | 0)) * Math.max(w, h) / 512;
    g.fillStyle = p.colour;
    if (p.kind === "stripes") for (let x = 0; x < w; x += 2 * n) g.fillRect(x, 0, n, h);
    else if (p.kind === "checks") { for (let y = 0, j = 0; y < h; y += n, j++) for (let x = (j % 2) * n; x < w; x += 2 * n) g.fillRect(x, y, n, n); }
    else if (p.kind === "dots") for (let y = n / 2, j = 0; y < h + n; y += n, j++) for (let x = (j % 2 ? n : n / 2); x < w + n; x += n) { g.beginPath(); g.arc(x, y, n * 0.3, 0, 2 * Math.PI); g.fill(); }
  }
  // (plan 134) a layer is made into a picture file only when something on it has changed, so a colour or a slider costs
  // nothing; while something moves it's sent small. A canvas's number is taken off it when it's painted on (dab).
  const ids = new WeakMap(), LAYS = [];
  let idN = 0;
  const idOf = o => o ? ids.get(o) || (ids.set(o, ++idN), idN) : 0;
  const moving = () => !!(M.sliding || M.colourMoving || M.placeDrag || M.wheeling);   // (8.37, item 49: a smaller picture while something moves)
  function layerUrl(r, k, quick) {
    const key = JSON.stringify([r.pattern, r.picture ? {...r.picture, img: idOf(r.picture.img)} : 0, idOf(r.paint), sizeOf(k), M.plan?.painting || 0]);
    const kept = LAYS[k]?.key === key ? LAYS[k] : LAYS[k] = {key, full: undefined, quick: undefined};
    if (kept.full !== undefined || !quick) return kept.full !== undefined ? kept.full : kept.full = layerOf(r, k)?.toDataURL("image/png") || null;
    if (kept.quick === undefined) {
      const lay = layerOf(r, k), f = lay ? 2 ** Math.max(0, Math.ceil(Math.log2(Math.max(lay.width, lay.height) / QUICK))) : 1;
      const small = lay && f > 1 ? canvasOf(Math.max(1, lay.width / f), Math.max(1, lay.height / f)) : lay;
      if (small !== lay) small.getContext("2d").drawImage(lay, 0, 0, small.width, small.height);
      kept.quick = small?.toDataURL("image/png") || null;
    }
    return kept.quick;
  }
  // the recipe as the server takes it (studio_server._make_recipe, paint.recipe_from)
  function recipeOut(quick = false) {
    return {textures: M.recipes.map((r, k) => {
      if (r.keep) return "keep";
      const lay = layerUrl(r, k, quick);
      return {style: r.style, colour: r.colour, second: r.second, amount: r.amount, ...(lay ? {layer: lay, ...(r.flat ? {flat: true} : {})} : {})};
    })};
  }
  // (furniture: each part's game colour to start from, by its mesh group, as furniture.plan takes them)
  const starts = () => M.kind === "furniture" ? Object.fromEntries(M.recipes.map((r, k) => [M.plan.textures[k].subset, r.start || M.plan.textures[k].default])) : null;
  const ask = (more = {}) => ({hood: M.hood, kind: M.kind, key: M.item.key, ...(more.recipe ? {} : {recipe: recipeOut()}), ...(M.kind === "furniture" ? {starts: starts()} : {}),
    ...(M.kind === "skins" ? {genetic: M.genetic} : {}), ...(M.kind === "hairstyles" ? {sim: M.item.sim} : {}),
    ...(M.kind === "walls" ? {tsize: M.plan.textures[0].size, cost: M.cost, ...(M.desc ? {description: M.desc} : {})} : {}), ...(M.moving && window.StudioMoving ? window.StudioMoving.out(M) : {}), ...more});

  // ---------------------------------------------------------------- the screen
  function shell() {
    const box = document.createElement("div");
    box.id = "studioMaker"; box.className = "studio-maker"; box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true"); box.setAttribute("aria-label", "Make for the game");
    box.innerHTML = `<div class="sc-top mk-top"><div class="mk-title"><b>Make for the game</b> <small id="mkWhat"></small></div><span class="sc-gap"></span>`
      + `<button type="button" class="btn small" id="mkHome" title="Choose something else to make">All kinds</button>`
      + `<button type="button" class="btn small" id="mkUndo" title="Undo (Ctrl+Z)">Undo</button><button type="button" class="btn small" id="mkRedo" title="Redo (Ctrl+Y)">Redo</button>`
      + `<button type="button" class="btn small subtle" id="mkCheck" title="Checks it as the game would read it, without saving it">Check only</button>`   // (8.37, item 33)
      + `<button type="button" class="btn small primary" id="mkPut" title="Saves it into the game; the game must be closed">Put in the game…</button>`
      + `<button type="button" class="btn small" data-studio-guide="maker" title="How to make things and put them in the game">Guide</button>`
      + `<button type="button" class="x sc-close" id="mkClose" aria-label="Close" title="Close Make for the game">×</button></div>`
      + `<div class="mk-body" id="mkBody"></div>`;
    document.body.appendChild(box);
    return box;
  }
  function draw() { keepPlace(drawNow); }
  // (8.37, item 37) the keyboard keeps its place: a button, box or list drawn again gets the focus back, and the
  // panels keep where they were scrolled to
  function mkFocusKey(a) {
    if (!a || !M.box?.contains(a) || a === M.box) return null;
    if (a.id) return {sel: "#" + CSS.escape(a.id), a};
    const k = [...a.attributes].find(x => x.name.startsWith("data-mk-") || x.name === "data-tb" || x.name === "data-dc");
    if (k) return {sel: `[${k.name}="${CSS.escape(k.value)}"]`, a};   // (data-tb, data-dc: the sizes and decor forms' boxes)
    return a.name ? {sel: `[name="${CSS.escape(a.name)}"][value="${CSS.escape(a.value)}"]`, a} : null;
  }
  function keepPlace(fn) {
    if (!M.box) return fn();
    const was = mkFocusKey(document.activeElement), caret = was && typeof was.a.selectionStart === "number" ? [was.a.selectionStart, was.a.selectionEnd] : null;
    const PANELS = ".mk-tools, .mk-home, .mk-right, .mk-tables, .mk-decor, .mk-shapes-pick";   // (plan 269: the forms too)
    const scrolls = [...M.box.querySelectorAll(PANELS)].map(el => [el.id || el.className, el.scrollTop]);
    fn();
    if (!M.box) return;
    for (const [k, top] of scrolls) { const el = [...M.box.querySelectorAll(PANELS)].find(x => (x.id || x.className) === k); if (el && el.scrollTop !== top) el.scrollTop = top; }
    if (was && !was.a.isConnected) {
      const el = M.box.querySelector(was.sel);
      if (el && !el.disabled && !el.closest("[hidden]")) {
        el.focus({preventScroll: true});
        if (caret) try { el.setSelectionRange(...caret); } catch (_) { /* (a number box has no caret) */ }
      }
    }
  }
  function drawNow() {
    if (!M.box) return;
    const editing = !!(M.item && M.plan);
    $m("#mkWhat").textContent = editing ? `${M.item.label}${M.item.who ? " (" + M.item.who + ")" : ""}` : M.kind ? KINDS.find(k => k.key === (M.only || M.kind)).title : "";
    topBar();
    $m("#mkHome").hidden = !M.kind;
    for (const [id, title] of [["mkHome", "Choose something else to make"], ["mkClose", "Close Make for the game"]]) {   // (8.35: not while it goes in)
      const b = $m("#" + id); b.disabled = !!M.putting; b.title = M.putting ? "Wait until it's in the game" : title;
    }
    const body = $m("#mkBody");
    if (!M.kind) { body.innerHTML = home(); cardPics(); }
    else if (M.kind === "tables") { body.innerHTML = tablesForm(); tablesWire(); tablesDraw(); }
    else if (M.kind === "decor") { body.innerHTML = decorForm(); decorWire(); decorDraw(); }
    else if (M.kind === "shapes") window.StudioShapes.draw(body, {M, $m, api, esc, say, errP, progHtml, why, draw, askPut, seeAnswer, plainLine, nameFits, ownName});
    else if (!editing) { body.innerHTML = picker(); cardPics(); }
    else editor(body);
    paintPhoto();
  }
  function topBar() {
    const editing = !!(M.item && M.plan);
    for (const [id, off] of [["mkUndo", !M.undo.length], ["mkRedo", !M.redo.length], ["mkCheck", M.busy], ["mkPut", M.busy || !canPut()]]) {
      const b = $m("#" + id);
      if (b) { b.disabled = off; b.hidden = !editing; }
    }
  }
  const canPut = () => !!M.plan && M.plan.tested !== false && !(M.moving && !M.plan.moving_tested);
  // (8.47) a painting's own video: makermoving.js, loaded with the first painting opened
  const movingKit = () => ({M, $m, errP, why, toast, tools, first: img => { const r = M.recipes[M.moving.part]; r.picture = {img, scale: 100, opacity: 100, x: 50, y: 50}; r.keep = false; r.flat = true; right(); look(); }});
  const movingTool = () => !M.plan.painting || M.at !== M.plan.painting.part ? "" : window.StudioMoving ? window.StudioMoving.html(movingKit()) : "";

  // (8.38) opened with a Sim or household chosen in the tracker: their own hair and clothes, to start from at once
  function wornList() {
    const N = M.near;
    if (!N?.who.length) return "";
    const w = N.who[N.at], got = N.got[w.guid];
    return `<section id="mkWorn"><h3 class="mk-h">What ${esc(w.name)} wears</h3>`
      + (N.who.length > 1 ? `<div class="mk-seg" role="group" aria-label="Whose clothes">${N.who.map((x, i) => `<button type="button" class="chip-btn${i === N.at ? " on" : ""}" aria-pressed="${i === N.at}" data-mk-who="${i}">${esc(x.name)}</button>`).join("")}</div>` : "")
      + (!got ? progHtml(N.pct, N.pct == null ? `Reading what ${w.name} wears` : "Reading the game's 3D files (the first time takes a few minutes)")
        : got.error ? errP(got.error) : !got.worn.length ? say(`None of ${w.name}'s hair or clothes can be started from here.`)
        : `<ul class="mk-items">${got.worn.map((x, i) => `<li class="mk-card with-pic"><button type="button" class="mk-item" data-mk-worn="${i}"><img class="mk-pic" data-mk-card="${esc(x.key)}" data-mk-cardkind="${x.kind}" alt="" width="40" height="40"${M.cards.get(x.key) ? ` src="${M.cards.get(x.key)}"` : ""}>`
            + `<b>${esc(x.label)}</b><small>${esc([x.kind === "hair" ? "Hairstyle" : `${x.when} ${x.what}`, x.file ? "Downloads: " + x.file : ""].filter(Boolean).join(" · "))}</small></button></li>`).join("")}</ul>`)
      + `</section>`;
  }
  async function loadWorn() {
    const N = M.near, w = N?.who[N.at];
    if (!w || N.got[w.guid]) return;
    const here = () => M.open && M.near === N;
    let got;
    try {
      await face3dReady(here, s => { if (here()) { N.pct = s.progress?.pct || 1; if (!M.kind) draw(); } });
      N.pct = null;
      got = await api(`/api/studio/make/worn.json?hood=${encodeURIComponent(M.hood)}&guid=${w.guid}`);
    } catch (e) { got = {error: couldnt(`read what ${w.name} wears`, e)}; }
    if (!here()) return;
    N.got[w.guid] = got.error ? {error: got.error} : {worn: got.worn || []};
    if (!M.kind) draw();
  }
  // (the start: every kind, with how far each has got, and what's been made)
  function home() {
    const kind = k => { const [cls, word] = STATUS[k.status]; return `<button type="button" class="mk-kind${k.status === "later" ? " dim" : ""}" data-mk-kind="${k.key}"${k.status === "later" ? " disabled" : ""}>`
        + `<b>${esc(k.title)}</b><span>${esc(k.text)}</span>${k.status === "ready" ? "" : `<span class="mk-status ${cls}">${word}</span>`}</button>`; };
    return `<div class="mk-home"><p class="hint">Choose what to make. Everything is checked before it goes in the game, and each has Undo.</p>` + wornList() + draftsList()
      + GROUPS.map(([head, keys]) => `<h3 class="mk-h">${head}</h3><div class="mk-kinds">${keys.map(key => KINDS.find(k => k.key === key)).filter(k => k.status !== "later").map(kind).join("")}</div>`).join("")   // (8.37, item 35: no "Later" cards)
      + `<h3 class="mk-h">You've made</h3>${madeList()}</div>`;
  }
  function madeList() {
    if (!M.made) return `<div id="mkMade">${progHtml(null, "Looking at what's in the game")}</div>`;
    const all = MADE.filter(k => M.made[k.key]?.length);
    const when = t => t ? vDate(t) : "";   // (D15: the tracker's own date)
    return `<div id="mkMade">${[...new Set(M.madeErr)].map(errP).join("")}`
      + (all.length ? all.map(k => `<h4>${k.title}</h4><ul class="sc-songs">${M.made[k.key].map((r, i) => `<li>${esc(k.name(r))}`
          + `${r.made ? ` <span class="hint">${esc(when(r.made))}</span>` : ""}${r.state === "saved" ? "" : ` <span class="hint">(not saved properly: Undo takes it out)</span>`}`
          + `${r.old ? ` <span class="hint">(can't be clicked on in the game: make it again)</span>` : ""}`   // (8.47: tables and decor made before it)
          + (k.key === "recolours" && r.noshare ? ` <span class="hint">(can't be shared: ${r.noshare === "moving" ? "a moving painting's pictures aren't kept" : "make it again first"})</span>` : "")   // (plan 321)
          + (k.key === "recolours" && !r.noshare ? ` <button type="button" class="btn small" data-mk-share="${i}" title="One file to send to a friend with the tracker">Share</button>` : "")
          + ((k.key === "recolours" && r.pack || k.key === "sims") && r.state === "saved" ? ` <button type="button" class="btn small" data-mk-pack="${k.key}:${i}" title="The game's own file, for a friend without the tracker"${M.busy ? " disabled" : ""}>Sims2Pack</button>` : "") + `</li>`).join("")}</ul>`).join("")
        : say("Nothing yet. What you put in the game is listed here."))
      + (all.length ? `<p class="hint">To take one out again, use Tracker's changes: Undo is there for everything the tracker put in. <button type="button" class="btn small" data-studio-changes>Tracker's changes</button></p>` : "")
      + sharedList()
      + `<div aria-live="polite">${M.msg}</div></div>`;
  }
  // (phase 4.3) made items from friends' shared files: made again from this game's own files, only on Put in the game
  function sharedList() {
    const items = M.shared || [];
    return `<h3 class="mk-h">From shared files</h3>`
      + (items.length ? `<ul class="sc-songs">${items.map(x => `<li>${esc(x.recipe.what || `${x.recipe.kind} colour “${x.recipe.name}”`)}`
          + (x.from ? ` <span class="hint">from “${esc(x.from)}”</span>` : "")
          + (x.done ? ` <span class="hint">in the game as “${esc(x.done)}”</span>`
            : ` <button type="button" class="btn small primary" data-mk-shput="${x.id}" title="Made from your game's files, checked, with Undo"${M.busy ? " disabled" : ""}>Put in the game</button>`)
          + ` <button type="button" class="btn small" data-mk-shdel="${x.id}" title="Takes it off this list"${M.busy ? " disabled" : ""}>Remove</button></li>`).join("")}</ul>`
        : say("Made items in a file a friend shares with you are listed here."))
      + `<p><button type="button" class="btn small" id="mkOpenShared" title="Made items, scenes or photo Sims a friend shared">Open a shared file</button></p>`;
  }
  async function loadMade() {
    M.madeErr = [];
    const got = {};
    await Promise.all(MADE.map(async k => {
      try {
        const r = await api(`${k.list}?hood=${encodeURIComponent(M.hood)}`);
        got[k.key] = r[k.key] || [];
        if (r.error) M.madeErr.push(r.error);
      } catch (e) { got[k.key] = []; M.madeErr.push(couldnt(`list ${k.title.toLowerCase()}`, e)); }
    }));
    M.made = got;
    try { M.shared = (await api("/api/studio/share/made")).items || []; } catch (e) { M.shared = []; M.madeErr.push(couldnt("list the made items from shared files", e)); }
  }

  // (Start from: the game's own, Downloads', a photo Sim's in Scene, or the game's with a photo's colours)
  function picker() {
    const tabs = M.kind === "hairstyles" ? [["scene", "A photo Sim"]]   // (group 4: made to a photo Sim's own photos)
      : [["game", "The game"], ...(!overlay() && !laidFlat() && !M.only ? [["downloads", "Downloads"]] : []), ...(M.kind === "hair" || M.kind === "clothes" ? [["scene", "A Sim in Scene"]] : M.kind === "skins" ? [["scene", "A photo Sim"]] : []), ["photo", "A photo"]];
    const list = (M.items || []).filter(x => M.from === "downloads" ? x.file : M.from === "scene" ? true : !x.file || M.from === "photo");
    return `<div class="mk-pick"><h3 class="mk-h">Start from</h3><div class="mk-seg" role="tablist">${tabs.map(([k, w]) => `<button type="button" role="tab" class="chip-btn${M.from === k ? " on" : ""}" aria-selected="${M.from === k}" data-mk-from="${k}">${w}</button>`).join("")}</div>`
      + (M.from === "photo" ? `<div class="mk-photo">${photoTool()}<p class="hint">Click the photo to take a colour from it, then choose what to colour.</p><div aria-live="polite">${M.msg}</div></div>` : "")
      + (M.from === "scene" ? "" : `<label class="sc-field mk-find"><span>Find</span><input type="search" id="mkFind" value="${esc(M.find)}" placeholder="${M.only === "paintings" ? "Poster, tapestry, canvas…" : M.only === "outdoors" ? "Slate, picket, grass…" : M.kind === "furniture" ? "Sofa, bed, chair…" : M.kind === "walls" ? "Wallpaper, carpet, wood…" : M.kind === "makeup" ? "Lipstick, brows, red…" : M.kind === "eyes" ? "Green, brown, blue…" : M.kind === "accessories" ? "Glasses, earring, gold…" : M.kind === "skins" ? "Light, dark…" : "Name or colour"}" autocomplete="off"></label>`)
      + (M.from === "scene" ? "" : filters())
      + (M.err ? errP(M.err) : "")
      + (M.items === null ? progHtml(null, "Reading the game's list") : list.length
        ? `<ul class="mk-items">${cards(list).map(itemCard).join("")}</ul>`
          + (M.total > list.length && M.from !== "scene" ? say(`Showing ${list.length} of ${M.total}. Type to find others.`) : "")
        : say(M.from === "downloads" ? "Nothing from Downloads matches." : M.from === "scene" ? (M.kind === "hairstyles" ? "No photo Sim has their photo's hair outline kept yet. In Scene, open a photo Sim's photo window and press Find the closest to the photo; a turned photo gives the side too." : M.kind === "skins" ? "No photo Sim has a skin colour read from their photo yet. Make one in Scene with A Sim from a photo." : "No photo Sim has a hairstyle or clothes chosen yet. Make one in Scene with A Sim from a photo.") : "Nothing matches."))
      + `</div>`;
  }
  // (8.37, item 47) one card an item, its ages inside it, a picture where the game has one, and Age and Kind filters
  const AGE_WORDS = {toddler: "Toddler", child: "Child", teen: "Teen", adult: "Adult", elder: "Elder"};
  function filters() {
    const ages = M.ages || [], whats = M.whats || [];
    if (!ages.length && !whats.length) return "";
    return `<div class="mk-filters">`
      + (ages.length ? `<label class="sc-field"><span>Age</span><select id="mkAgeFilter"><option value="">Any age</option>${ages.map(a => `<option value="${a}"${M.fAge === a ? " selected" : ""}>${AGE_WORDS[a] || esc(a)}</option>`).join("")}</select></label>` : "")
      + (whats.length ? `<label class="sc-field"><span>Kind</span><select id="mkWhatFilter"><option value="">Any kind</option>${whats.map(w => `<option value="${esc(w)}"${M.fWhat === w ? " selected" : ""}>${esc(w[0].toUpperCase() + w.slice(1))}</option>`).join("")}</select></label>` : "")
      + `</div>`;
  }
  function cards(list) {   // ([{first, at, ages: [{age, at, key}]}]: items the same but for their age, together)
    const out = [], by = new Map();
    list.forEach((x, i) => {
      const k = x.age ? [x.label, x.for, x.file, x.what].join("|") : null;
      let c = k && by.get(k);
      if (!c) { c = {first: x, at: i, ages: []}; out.push(c); if (k) by.set(k, c); }
      if (x.age) c.ages.push({age: x.age, at: i, key: x.key});
    });
    for (const c of out) {
      c.ages.sort((a, b) => Object.keys(AGE_WORDS).indexOf(a.age) - Object.keys(AGE_WORDS).indexOf(b.age));
      const adult = c.ages.find(a => a.age === "adult") || c.ages[0];
      if (adult) { c.at = adult.at; c.first = list[adult.at]; }
    }
    return out;
  }
  const YOUNG_WHO = {women: ["women and girls", "girls"], men: ["men and boys", "boys"]};   // (1115: a card with a child's among its ages; only children's)
  function itemCard(c) {
    const x = c.first, many = c.ages.length > 1;
    const pic = CARD_KINDS.has(M.kind) && M.from !== "photo" ? `<img class="mk-pic" data-mk-card="${esc(x.key)}" alt="" width="40" height="40"${M.cards.get(x.key) ? ` src="${M.cards.get(x.key)}"` : ""}>`
      : x.colour ? `<span class="mk-pic mk-swatch" style="background:${esc(x.colour)}" aria-hidden="true"></span>` : "";
    const young = c.ages.filter(a => a.age === "toddler" || a.age === "child").length, only = young === c.ages.length;
    const who = !many ? x.who : young ? YOUNG_WHO[x.for]?.[+only] || (only ? "children" : x.for) : x.for;
    return `<li class="mk-card${pic ? " with-pic" : ""}"><button type="button" class="mk-item" data-mk-item="${esc(x.key)}" data-mk-pick="${c.at}">${pic}<b>${esc(x.label)}</b>`
      + `<small>${esc([who, x.what !== "hair" && x.what !== "furniture" && x.what !== "painting" ? x.what : "", x.file ? "Downloads: " + x.file : ""].filter(Boolean).join(" · "))}</small></button>`
      + (many ? `<span class="mk-ages" role="group" aria-label="Ages">${c.ages.map(a => `<button type="button" class="chip-btn" data-mk-item="${esc(a.key)}" data-mk-pick="${a.at}" title="Start from the ${esc(a.age)} one">${AGE_WORDS[a.age] || esc(a.age)}</button>`).join("")}</span>` : "")
      + `</li>`;
  }
  const CARD_KINDS = new Set(["pets", "hair", "clothes", "walls", "furniture", "makeup", "eyes", "accessories", "skins", "hairstyles"]);
  let cardSeen = null;
  function cardPics() {   // (each card's picture asked for once it scrolls into view, four at a time)
    cardSeen?.disconnect();
    const imgs = [...(M.box?.querySelectorAll("img[data-mk-card]:not([src])") || [])];
    if (!imgs.length || typeof IntersectionObserver !== "function") return;
    const queue = [];
    let running = 0;
    const next = () => {
      while (running < 4 && queue.length) {
        const img = queue.shift(), key = img.dataset.mkCard, kind = img.dataset.mkCardkind || M.kind;
        if (M.cards.has(key)) { if (M.cards.get(key)) img.src = M.cards.get(key); continue; }
        running++;
        api(`/api/studio/make/card.json?hood=${encodeURIComponent(M.hood)}&kind=${kind}&key=${encodeURIComponent(key)}`)
          .then(r => { if (!r.error) M.cards.set(key, r.png || ""); if (r.png && img.isConnected) img.src = r.png; })
          .catch(() => {}).finally(() => { running--; next(); });
      }
    };
    cardSeen = new IntersectionObserver(es => {
      for (const e of es) if (e.isIntersecting) { cardSeen.unobserve(e.target); queue.push(e.target); }
      next();
    }, {root: null, rootMargin: "200px"});
    imgs.forEach(i => cardSeen.observe(i));
  }   // (1110) back in this window after copying files: the Downloads list asked for again, and drawn only if it's different
  const pickingDownloads = () => M.open && M.kind && !M.item && !M.busy && M.from === "downloads" && M.items, itemsAgain = () => { if (pickingDownloads()) loadItems(true); };
  addEventListener("focus", itemsAgain);
  async function loadItems(quiet = false) {
    clearTimeout(M.itemsLater); if (!quiet) { M.items = null; M.err = ""; draw(); }
    const n = ++M.gen; let got;
    try {
      if (M.kind === "hairstyles") got = await api(`/api/studio/make/items.json?hood=${encodeURIComponent(M.hood)}&kind=hairstyles&find=`);   // (group 4: the server lists each photo Sim with the outlines kept)
      else if (M.from === "scene" && M.kind === "skins") {   // (Phase 4b group 3: each photo Sim's skin, from the game tone nearest it)
        const [r, tones] = await Promise.all([api("/api/studio/photosims"), api(`/api/studio/make/items.json?hood=${encodeURIComponent(M.hood)}&kind=skins&find=`)]);
        const near = c => { const v = rgb(c); return (tones.items || []).reduce((b, t) => { const d = rgb(t.colour).reduce((s, x, i) => s + (x - v[i]) ** 2, 0); return !b || d < b.d ? {d, t} : b; }, null)?.t; };
        got = {items: (r.sims || r.photosims || []).filter(x => x.codes?.skin && near(x.codes.skin))
          .map(x => ({key: near(x.codes.skin).key, label: `${x.name}'s skin`, who: "everyone", file: "", what: "skin tone", colour: x.codes.skin, sim: x.name}))};
        got.total = got.items.length;
        if (tones.error) got.error = tones.error;
      } else if (M.from === "scene") {
        const r = await api("/api/studio/photosims");
        const want = M.kind === "hair" ? "style" : "outfit";
        got = {items: (r.sims || r.photosims || []).filter(x => x[want]).map(x => ({key: x[want], label: `${x.name}'s ${M.kind === "hair" ? "hairstyle" : "everyday clothes"}`, who: "", file: "", what: M.kind === "hair" ? "hair" : "clothes", colour: M.kind === "hair" ? x.codes?.hair : ""}))
          .filter((p, i, all) => all.findIndex(q => q.key === p.key) === i)};
        got.total = got.items.length;
      } else got = await api(`/api/studio/make/items.json?hood=${encodeURIComponent(M.hood)}&kind=${M.kind}${M.only ? "&only=" + M.only : ""}${M.from === "downloads" || M.from === "game" ? "&from=" + M.from : ""}&find=${encodeURIComponent(M.find)}`
        + `${M.fAge ? "&age=" + M.fAge : ""}${M.fWhat ? "&what=" + encodeURIComponent(M.fWhat) : ""}`);
    } catch (e) { got = {error: couldnt("read the list", e)}; }
    if (n !== M.gen || !M.open || quiet && (got.error || !pickingDownloads())) return;
    if (got.waiting) M.itemsLater = setTimeout(itemsAgain, 4000);   // (a long 3D job held the folder's reading up)
    if (quiet && got.total === M.total && JSON.stringify(got.items) === JSON.stringify(M.items)) return;
    M.items = got.items || []; M.total = got.total || 0; M.err = got.error || "";
    if (got.ages) M.ages = got.ages;
    if (got.whats) M.whats = got.whats;
    draw();
  }

  async function choose(item, draft = null, draftId = null) {
    if (M.draftId && draftable()) await keepDraft();   // (8.37: the one being made is kept before another starts)
    M.draftId = draftId; M.draftSig = "";
    if (M.moving) window.StudioMoving.drop();
    M.item = item; M.plan = null; M.err = ""; M.busy = true; M.pics = null; M.check = null; M.undo = []; M.redo = []; M.dirty = false; M.placing = M.comparing = false;
    draw();
    $m("#mkBody").innerHTML = progHtml(null, "Reading how it's made");
    let got;
    try { got = await api("/api/studio/make/plan", {hood: M.hood, kind: M.kind, key: item.key, ...(M.kind === "hairstyles" ? {sim: item.sim} : {})}); }
    catch (e) { got = {error: couldnt("start from that", e)}; }
    M.busy = false;
    if (!M.open || M.item !== item) return;
    if (got.error) { M.item = null; if (!M.items) await loadItems(); if (M.open && !M.item) { M.err = got.error; draw(); } return; }   // (941: opened on an item, there was no list yet, and its bar never ended)
    M.plan = got; M.at = 0; M.sex = got.sex || "f";
    M.age = overlay() && (got.ages || []).includes("Adult") ? "Adult" : (got.ages || [])[0] || "Adult";   // (make-up and eyes: on a grown-up first)
    const start = M.preset?.key === item.key && M.preset.colour ? M.preset.colour : M.from === "photo" && M.taken ? M.taken   // (8.37: the photo's colour over the item's own)
      : item.colour || store.get("mkColour", "#3a5fcd");
    const presetOn = M.preset?.key === item.key && M.preset.colour || M.from === "photo" && M.taken || item.colour;   // (8.37, item 48: else each picture opens on its own colour)
    M.recipes = got.textures.map((t, k) => Object.assign(fresh(presetOn ? start : t.own || start), M.kind === "furniture" ? {start: t.default} : {},
      /hat|muff/i.test(t.label) && (k > 0 || got.textures.some(x => /^hair/i.test(x.label))) ? {keep: true} : {})); M.at = Math.max(0, M.recipes.findIndex(r => !r.keep));   // (1116: the hair first)
    M.name = ownName(item.label).replace(/'s (hairstyle|everyday clothes|eyes|brows|skin)$/, "");
    M.name = nameFits(M.name); M.filed = null;
    M.genetic = "off"; M.gval = null; M.scores = null;
    M.cost = got.cost || 5; M.desc = "";   // (Phase 6: a wall or floor's price and description, the game's to start)
    if (got.painting && !window.StudioMoving) await new Promise(ok => document.head.appendChild(Object.assign(document.createElement("script"), {src: "/studio/makermoving.js", onload: ok, onerror: ok})));
    if (got.painting) {   // (Phase 6: a painting starts on its picture, its frame kept, a photo laid on as it is)
      M.at = got.painting.part;
      M.recipes.forEach((r, k) => { if (k !== M.at) r.keep = true; else r.flat = true; });
    }
    M.preset = null;
    if (draft) { await draftApply(draft); if (!M.open || M.item !== item) return; M.name = draft.name ?? M.name; }
    M.draftSig = draftSig();   // (nothing to keep until it's changed)
    draw();
    await stage();
    look();
  }

  // (the editor: Change it on the left, the 3D view in the middle, In the game and Checks on the right)
  function editor(body) {
    if (!body.querySelector(".mk-edit")) {
      body.innerHTML = `<div class="mk-edit"><aside class="mk-tools" id="mkTools"></aside>`
        + `<div class="mk-stage" id="mkStage"><canvas id="mkCv" tabindex="0" aria-label="The thing you're making, in 3D. Drag to turn and tilt it, scroll to zoom."></canvas>`
        + `<canvas id="mkFlat" tabindex="-1" hidden aria-label="Its picture, to paint on"></canvas>`
        + `<div class="mk-float mk-views" id="mkViews"></div><div class="mk-float mk-ages" id="mkAges"></div>`
        + `<p class="mk-hintbar" id="mkHint"></p><div class="mk-wait" id="mkWait" hidden></div></div>`
        + `<aside class="sc-right mk-right" id="mkRight"></aside></div>`;
      wireStage();
    }
    tools(); views(); right();
  }
  const compareBtn = () => `<button type="button" class="btn small" id="mkCompare" title="Hold to see the game's own" aria-pressed="${!!M.comparing}">Hold to compare</button>`;   // (every kind since 8.47)
  function tools() { keepPlace(toolsNow); }
  function toolsNow() {
    const r = M.recipes[M.at], t = M.plan.textures[M.at], many = M.plan.textures.length > 1;
    const sw = (id, v, label) => window.StudioColour.field(id, v, label);   // (8.37, item 48: with a colour code box)
    // (8.37, item 48) the last colours used, back to the game's own and hold to compare with it
    const own = M.plan.textures[M.at]?.own;
    const colourMore = () => `<div class="mk-row mk-colmore">${window.StudioColour.swatches("mkColour")}</div>`
      + `<div class="mk-row">${own ? `<button type="button" class="btn small" id="mkGameColour" title="The colour it came in">Back to the game's colour</button>` : ""}`
        + `${compareBtn()}</div>`;
    if (M.kind === "hairstyles") {   // (group 4: nothing to change by hand; the shape is the photo's)
      const pct = v => Math.round(100 * v) + "%", sc = M.scores || {}, line = (w, s) => s ? `<li>${w}: ${pct(s[0])} alike before, ${pct(s[1])} after</li>` : "";
      $m("#mkTools").innerHTML = `<h3 class="mk-h">How it's made</h3>`
        + `<div class="mk-from"><b>${esc(M.item.label)}</b><small>${esc("From " + M.plan.from)}</small></div>`
        + `<p class="hint">The game's hairstyle, with the hair outside the head moved in or out to the outline of the hair in ${M.plan.views[1] ? "their face-on and turned photos" : "their photo"}. Its bones and both kinds of strands stay the game's, so it moves as the game's does.</p>`
        + (M.scores ? `<ul class="hint">${line("Face on", sc.front)}${line("From the side", sc.side)}</ul>` : "")
        + (M.plan.views[1] ? "" : `<p class="hint">A turned photo of them would shape the sides and back too.</p>`)
        + `<div class="mk-row">${compareBtn()}</div><p class="hint">It comes in the style's ${M.plan.parts === 1 ? "one colour" : M.plan.parts + " colours"}, as the game's does.</p>`;
      return;
    }
    if (M.kind === "skins") {   // (group 3: one colour for the whole tone, and whether babies inherit it)
      $m("#mkTools").innerHTML = `<h3 class="mk-h">Change it</h3>`
        + `<div class="mk-from"><b>${esc(M.item.label)}</b><small>${esc(M.item.sim ? "Starts from the game's " + M.plan.from + " tone" : "The game's own tone")}</small></div>`
        + `<div class="mk-row">${sw("mkColour", r.colour, "Colour")}</div>${colourMore()}`
        + `<p class="hint">The whole tone moves to this colour: face, body and every age, with the game's light and shade kept.</p>`
        + `<details class="mk-more"${M.photo ? " open" : ""}><summary>Colour from a photo</summary>${photoTool()}</details>`
        + `<div class="mk-sect">Children</div><div class="mk-seg" role="radiogroup" aria-label="Children">`
        + [["off", "Not genetic"], ["scale", "On the scale"]].map(([k, w]) => `<button type="button" class="chip-btn${M.genetic === k ? " on" : ""}" role="radio" aria-checked="${M.genetic === k}" data-mk-genetic="${k}">${w}</button>`).join("") + `</div>`
        + `<p class="hint">A baby always gets one whole installed tone, never a mix. ${M.genetic === "off"
          ? "With a game-tone partner, their children always get this one, and it never turns up in other families."
          : `Babies get any installed tone between the parents' places on the scale, so this one can turn up in other families too. Its place: ${M.gval == null ? "worked out from its colour" : M.gval.toFixed(2) + " (Light 0.1, Medium 0.3, Medium-dark 0.6, Dark 0.9)"}.`}</p>`;
      paintPhoto();
      return;
    }
    if (r.keep && M.paintOn) { M.paintOn = false; views(); paint3d(); }   // (8.37: nothing to paint on a kept part)
    const picMain = !!M.plan.painting || M.kind === "walls" && M.plan.what !== "fence", moreOpen = M.paintOn || !!r.paint || r.pattern?.kind !== "none" || (!picMain && !!r.picture) || !!M.moreOpen;
    const picPart = M.moving && M.at === M.moving.part ? movingTool() : (M.plan.painting && M.at === M.plan.painting.part && !r.picture ? say("Your photo or video fills the painting, the right way up.") : "")
      + (r.picture ? "" : movingTool())
      + (r.picture && (M.plan.painting || picMain) ? `<label class="mk-check"><input type="checkbox" id="mkShade"${r.flat ? "" : " checked"}> Keep the game's light and shade under it</label>` : "")
      + (r.picture ? `<div class="mk-row"><label class="sc-field"><span>Size</span><input type="range" id="mkPicScale" min="10" max="200" step="5" value="${r.picture.scale}"></label>`
            + `<label class="sc-field"><span>See-through</span><input type="range" id="mkPicOpacity" min="0" max="90" step="5" value="${100 - r.picture.opacity}"></label></div>`
            + `<div class="mk-row"><label class="sc-field"><span>Across</span><input type="range" id="mkPicX" min="0" max="100" value="${r.picture.x}"></label><label class="sc-field"><span>Up and down</span><input type="range" id="mkPicY" min="0" max="100" value="${r.picture.y}"></label></div>`
            + `<div class="mk-row"><button type="button" class="btn small" id="mkPicFit" title="All of it shows">Fit</button><button type="button" class="btn small" id="mkPicFill" title="It covers the whole picture">Fill</button>`
            + `<button type="button" class="btn small${M.placing ? " primary" : ""}" id="mkPicPlace" aria-pressed="${!!M.placing}" title="Drag it into place; the wheel sizes it">${M.placing ? "Done placing" : "Place it by hand"}</button></div>`
            + `<button type="button" class="btn small" id="mkPicOff">Take the picture off</button>`
          : `<label class="btn small mk-file">Choose a picture…<input type="file" id="mkPicFile" accept="image/png,image/jpeg,image/webp" hidden></label>`);
    $m("#mkTools").innerHTML = `<h3 class="mk-h">Change it</h3>`
      + `<div class="mk-from"><b>${esc(M.item.label)}</b><small>${esc(M.item.file ? "From Downloads: " + M.item.file : "The game's own" + (M.item.who ? ", for " + M.item.who : ""))}</small></div>`
      + (many ? `<label class="sc-field"><span>${M.kind === "furniture" ? "Part" : "Picture"}</span><select id="mkAt">${M.plan.textures.map((x, k) => `<option value="${k}"${k === M.at ? " selected" : ""}>${esc(cap(x.label))}</option>`).join("")}</select></label>` : "")
      + (M.kind === "furniture" && t.colours?.length > 1 ? `<label class="sc-field"><span>Base it on</span><select id="mkStart">${t.colours.map(([v, w]) => `<option value="${esc(v)}"${(r.start || t.default) === v ? " selected" : ""}>${esc(w)}</option>`).join("")}</select></label>` : "")
      + (many || M.kind === "furniture" ? `<label class="mk-check"><input type="checkbox" id="mkKeep"${r.keep ? " checked" : ""}> Keep the game's colours${/hat/i.test(t.label) ? " for the hat" : ""}</label>` : "") + (M.plan.unread ? `<p class="hint">One of its pictures couldn't be read, so that part stays as the game has it.</p>` : "")
      + (r.keep ? "" : `<div class="mk-sect">Colour</div><div class="mk-seg" role="radiogroup" aria-label="Style">${STYLES.map(([k, w]) => `<button type="button" class="chip-btn${r.style === k ? " on" : ""}" role="radio" aria-checked="${r.style === k}" data-mk-style="${k}">${w}</button>`).join("")}</div>`
        + `<div class="mk-row">${sw("mkColour", r.colour, r.style === "even" ? "Colour" : "Main colour")}${r.style === "even" ? "" : sw("mkSecond", r.second, r.style === "tips" ? "Tips" : r.style === "ombre" ? "Ends" : "Streaks")}</div>${colourMore()}`
        + (r.style === "even" ? "" : `<label class="sc-field"><span>How much of the second colour</span><input type="range" id="mkAmount" min="5" max="95" step="5" value="${r.amount}"></label>`)
        + `<details class="mk-more"${M.photo ? " open" : ""}><summary>Colour from a photo</summary>${photoTool()}`
        + `<div class="mk-row"><label class="mk-check"><input type="radio" name="mkPickFor" value="colour"${M.pickFor === "colour" ? " checked" : ""}> Main colour</label>`
        + (r.style === "even" ? "" : `<label class="mk-check"><input type="radio" name="mkPickFor" value="second"${M.pickFor === "second" ? " checked" : ""}> Second colour</label>`) + `</div></details>`
        // (8.37, item 34) the rarer changes fold under More (open when one is in use); a picture is the main thing on a
        // painting or a wall, so it stays out
        + (picMain ? `<div class="mk-sect">Your own picture</div>` + picPart : "")
        + `<details class="mk-more" id="mkMoreFold"${moreOpen ? " open" : ""}><summary>More: pattern${picMain ? "" : ", your own picture"} and painting by hand</summary>`
        + `<div class="mk-sect">Pattern</div><div class="mk-seg">${PATTERNS.map(([k, w]) => `<button type="button" class="chip-btn${r.pattern.kind === k ? " on" : ""}" data-mk-pattern="${k}">${w}</button>`).join("")}</div>`
        + (r.pattern.kind === "none" ? "" : `<div class="mk-row">${sw("mkPatColour", r.pattern.colour, "Pattern colour")}<label class="sc-field"><span>Size</span><input type="range" id="mkPatSize" min="8" max="128" step="4" value="${r.pattern.size}"></label></div>`)
        + (picMain ? "" : `<div class="mk-sect">Your own picture</div>` + picPart)
        + `<div class="mk-sect">Paint by hand</div>`
        + `<button type="button" class="btn small${M.paintOn ? " primary" : ""}" id="mkPaint" aria-pressed="${M.paintOn}">${M.paintOn ? "Back to 3D" : "Paint on its picture"}</button>`
        + (M.paintOn ? `<div class="mk-row">${sw("mkBrush", M.brush.colour, "Brush")}<label class="sc-field"><span>Brush size</span><input type="range" id="mkBrushSize" min="2" max="64" value="${M.brush.size}"></label></div>`
            + `<div class="mk-row"><label class="mk-check"><input type="checkbox" id="mkRub"${M.brush.rub ? " checked" : ""}> Rub out</label><button type="button" class="btn small" id="mkPaintClear"${r.paint ? "" : " disabled"}>Clear the painting</button></div>` : ""
        + `</details>`));
    paintPhoto();
  }
  const cap = s => String(s || "").replace(/^./, c => c.toUpperCase());
  function photoTool() {
    return M.photo ? `<canvas id="mkPhoto" class="mk-photocv" width="${M.photo.width}" height="${M.photo.height}" aria-label="Your photo: click to take a colour"></canvas>`
        + `<div class="mk-row"><label class="btn small mk-file">Another photo…<input type="file" id="mkPhotoFile" accept="image/png,image/jpeg,image/webp" hidden></label></div>`
      : `<label class="btn small mk-file">Choose a photo…<input type="file" id="mkPhotoFile" accept="image/png,image/jpeg,image/webp" hidden></label>`;
  }
  function paintPhoto() {
    const cv = $m("#mkPhoto");
    if (cv && M.photo) cv.getContext("2d").drawImage(M.photo, 0, 0);
  }
  function views() { keepPlace(viewsNow); }
  function viewsNow() {
    $m("#mkViews").innerHTML = VIEWS.map(([w, y]) => `<button type="button" class="chip-btn" data-mk-yaw="${y}">${w}</button>`).join("")
      + `<button type="button" class="chip-btn${M.turning ? " on" : ""}" id="mkTurn" aria-pressed="${!!M.turning}">Turn round</button>`;
    const ages = M.kind === "furniture" ? [] : M.plan.ages || [];
    $m("#mkAges").innerHTML = ages.length > 1 ? ages.map(a => `<button type="button" class="chip-btn${a === M.age ? " on" : ""}" data-mk-age="${a}">${a}</button>`).join("") : "";
    $m("#mkAges").hidden = ages.length < 2;
    $m("#mkHint").textContent = M.paintOn ? "Paint on the picture as the game lays it on. Your strokes go on top of the colours." : `${VIEW_HINT}. Changes show here as you make them.`;
    $m("#mkCv").hidden = M.paintOn; $m("#mkFlat").hidden = !M.paintOn;
    if (M.kind === "pets" && !M.paintOn) { $m("#mkViews").hidden = $m("#mkAges").hidden = $m("#mkCv").hidden = true; $m("#mkHint").textContent = "The body's fur, laid flat. The face, ears and tail are painted the same way."; }
    if (M.kind === "skins") { $m("#mkViews").hidden = $m("#mkAges").hidden = $m("#mkCv").hidden = true; $m("#mkHint").textContent = "The face and the body, as the game lays them out. Changes show here as you make them."; }
    if (M.kind === "walls" && !M.paintOn) { $m("#mkViews").hidden = $m("#mkAges").hidden = $m("#mkCv").hidden = true; $m("#mkHint").textContent = outdoor() ? `${M.plan.what === "fence" ? "One of the fence's own pictures, laid flat." : "Its picture, three by three."} Changes show here as you make them.` : M.plan.what === "floor" ? "Three tiles by three, as Build mode lays them. Changes show here as you make them." : "Three wall sections side by side, as Build mode lays them. Changes show here as you make them."; }
    if (M.kind === "hairstyles") { $m("#mkViews").hidden = $m("#mkAges").hidden = $m("#mkCv").hidden = true; $m("#mkHint").textContent = "Face on and from the side: the photo's hair (cream), the game's style (blue) and the new one (dark)."; }
  }
  function right() { keepPlace(rightNow); }
  function rightNow() {
    const tabs = [["game", "In the game"], ["checks", "Checks"]];
    const r = $m("#mkRight");
    r.innerHTML = `<div class="mk-seg" role="tablist">${tabs.map(([k, w]) => `<button type="button" role="tab" class="chip-btn${M.tab === k ? " on" : ""}" aria-selected="${M.tab === k}" data-mk-tab="${k}">${w}</button>`).join("")}</div>`
      + (M.tab === "game" ? gameTab() : checksTab()) + `<div id="mkMsg" aria-live="polite">${M.msg}</div>`;
  }
  function where() {
    if (M.plan.painting) return `In Buy mode, it's one more colour of this painting, listed first with a star.`;
    if (M.kind === "furniture") return `In Buy mode, it's one more colour of this piece, listed first with a star.`;
    if (outdoor()) return `In Build mode's ${{roof: "roof coverings", fence: "fences", terrain: "ground paints"}[M.plan.what]}, with the game's own.`;
    if (M.kind === "walls") return `In Build mode's ${M.plan.what === "floor" ? "floor coverings" : "wall coverings"}, with the game's own ${esc(M.plan.subsort || "")}.`;
    if (M.kind === "makeup") return `In Create-a-Sim's face choices, it's one more ${esc(M.plan.what)}, listed first with a star.`;
    if (M.kind === "accessories") return `In Create-a-Sim's ${M.plan.what === "glasses" ? "glasses" : "jewellery"}, listed first with a star. Lenses keep the game's colour.`;
    if (M.kind === "pets") return `In Create-a-Sim's pets, among the coat colours for ${esc(M.plan.from)}, for the coat or any marking.`;
    if (M.kind === "skins") return `In Create-a-Sim's skin tones, marked with a star, for every age.`;
    if (M.kind === "hairstyles") return `In Create-a-Sim's hair, a new style in each of its colours, for the age it's made for.`;
    if (M.kind === "eyes") return `In Create-a-Sim's eye colours, marked with a star. Children can inherit it: ${M.plan.genetic === 1 ? "like dark brown, it shows over weaker colours" : "like green, it gives way to stronger colours"}.`;
    if (M.plan.what === "hair") return `In Create-a-Sim's hair, pick the ${esc(M.tone || "matching")} colour: the new hair comes first.`;
    return `In Create-a-Sim's clothes, it comes first among the ${M.plan.what === "body" ? "full outfits" : M.plan.what === "top" ? "tops" : "bottoms"} for its age.`;
  }
  function gameTab() {
    return `<p class="hint">${where()}</p>`
      + `<label class="sc-field"><span>Its name</span><input type="text" id="mkName" maxlength="40" value="${esc(M.name)}" autocomplete="off"></label>`
      + (M.kind === "hairstyles" ? `<p class="hint">A small file: it keeps the game's own pictures for the hair.</p>`
        : M.kind === "skins" ? `<p class="hint">About 17 MB, its pictures kept as the game keeps its own. Making it takes a minute or two the first time.</p>`
        : M.kind === "walls" ? coverFields()
        : `<label class="mk-check"><input type="checkbox" id="mkSmall"${M.small ? " checked" : ""}> Smaller file</label>`
          + `<p class="hint">${M.small ? "About a quarter of the size, as the game's own pictures are kept. Fine detail softens a little." : "Every pixel exactly as shown, about four times the size."}</p>`)
      + (canPut() ? `<ol class="sc-phsteps"><li>Close The Sims 2.</li><li>Press Put in the game.</li><li>Start the game: ${where().replace(/^In /, "in ")}</li></ol>`
        : `<p class="hint">${M.kind === "makeup" ? "Make-up is" : `${esc(KINDS.find(k => k.key === (M.only || M.kind))?.title || "These")} are`} made and checked here, but can't go in the game until ${M.kind === "makeup" ? "it's" : "they've"} passed a test in the game itself.</p>`);   // (8.35: each kind's own name)
  }
  // (Phase 6) a wall or floor's size, price and description: its picture is always kept as the game keeps its own
  function coverFields() {
    const desc = `<label class="sc-field"><span>Description</span><input type="text" id="mkDesc" maxlength="200" value="${esc(M.desc)}" autocomplete="off"></label>`;
    if (outdoor()) return desc + `<p class="hint">${M.plan.what === "roof" ? "Its edges and underside take the roof's main colour. " : ""}It costs what the game's own does.</p>`;
    const t = M.plan.textures[0], cur = t.size.join("x");
    return `<label class="sc-field"><span>Picture size</span><select id="mkCoverSize">${(M.plan.sizes || []).map(s => `<option value="${s.join("x")}"${s.join("x") === cur ? " selected" : ""}>${s[0]} by ${s[1]}</option>`).join("")}</select></label>`
      + `<label class="sc-field"><span>Price (§ a ${M.plan.what === "floor" ? "tile" : "wall section"})</span><input type="number" id="mkCost" min="1" max="500" step="1" value="${M.cost}"></label>`
      + desc + `<p class="hint">Its picture is kept as the game keeps its own. A larger one shows more detail and uses more of the game's memory.</p>`;
  }
  // (Phase 5, P6) a default replacement in Downloads for the same hair or clothes: the game draws that one, so the new
  // colour may not show. From the check (and the save); only said, never a reason to stop.
  function replacedLine(list, wrap) {
    if (!list?.length) return "";
    const names = list.map(x => `“${esc(x.name)}”`).join(", ");
    return wrap ? wrap("A mod in your Downloads changes this item", `So the game may not show your colour: ${names}.`)
      : `<p class="sc-err mk-replaced">A mod in your Downloads changes this item, so the game may not show your colour: ${names}.</p>`;
  }
  // (904) what was typed, where the game can't show it as it is: Greek, Chinese and the like go, a few letters become plain ones
  const plainLine = got => {
    const bits = [got.named ? `it's named “${got.named}”` : "", got.described ? `its description is “${got.described}”` : got.described === "" ? "its description is empty" : ""].filter(Boolean);
    return bits.length ? ` ${got.cut && bits.length === 1 ? "A name takes 40 letters at most" : "Some of its letters or marks can't go in the game"}, so ${bits.join(" and ")}.` : "";
  };
  function checksTab() {
    const c = M.check;
    if (!c) return say("Check only makes the file and checks it as Put in the game would, without saving it.") + `<button type="button" class="btn small" id="mkCheck2"${M.busy ? " disabled" : ""}>Check it now</button>`;
    if (c.error) return errP(c.error);
    const kb = n => n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB";
    const ok = (t, s) => `<li class="ok"><span>${t}${s ? `<small>${s}</small>` : ""}</span></li>`, wn = (t, s) => `<li class="wn"><span>${t}${s ? `<small>${s}</small>` : ""}</span></li>`;
    return `<ul class="mk-checks">` + (c.ok
        ? ok("Passes every check", "The same checks run again on the saved file.") + ok("A new item, never replacing the game's", "Nothing in the game or Downloads has the same ID.")
          + ok("Every link found", c.needs ? `${c.needs === 1 ? "One item" : c.needs + " items"} from Downloads must stay there.` : "All of them in the game itself.")
        : c.problems.map(p => wn(esc(p))).join(""))
      + replacedLine(c.replaced_by, wn) + (plainLine(c) ? wn("Its words change in the game", esc(plainLine(c).trim())) : "")
      + ok(`${kb(c.size)} in all`, Object.entries(c.kinds).map(([k, n]) => partWords(k) ? `${n} ${partWords(k)[n === 1 ? 0 : 1]}` : "").filter(Boolean).join(", ")) + `</ul>`;
  }

  // ---------------------------------------------------------------- the 3D view
  let ready3dP = null;
  async function ready3d() {   // (D17: the page's one wait for the game's 3D files)
    await face3dReady(() => M.open, s => wait(progHtml(s.progress?.pct || 1, "Reading the game's 3D files (the first time takes a few minutes)")));
  }
  const wait = html => { const w = $m("#mkWait"); if (w) { w.hidden = !html; w.innerHTML = html || ""; } };
  const scripts = () => (ready3dP ||= [/* S3View's own maths */ "/studio/s3math.js", "/studio/s3view.js"].reduce((p, src) => p.then(() => window[src.includes("math") ? "S3" : "S3View"] ? null
    : new Promise((ok, no) => document.head.appendChild(Object.assign(document.createElement("script"), {src, onload: ok, onerror: () => { ready3dP = null; no(new Error("its files didn't load")); }})))), Promise.resolve()));
  async function stage() {
    const n = ++M.gen;
    if (laidFlat()) { M.stage = null; wait(""); if (M.pics) flatAcc(M.pics); return; }   // (Phase 4b: shown flat, not worn)
    wait(progHtml(null, M.kind === "furniture" ? "Drawing the piece" : overlay() ? "Putting it on a Sim" : "Dressing a Sim in it"));
    let got;
    try {
      await scripts(); await ready3d();
      got = await api(`/api/studio/make/view.json?hood=${encodeURIComponent(M.hood)}&kind=${M.kind}&key=${encodeURIComponent(M.item.key)}&age=${encodeURIComponent(M.age)}`);
    } catch (e) { got = {error: e.message ? couldnt("draw it", e) : ""}; }
    if (n !== M.gen || !M.open) return;
    if (got.error !== undefined) { wait(got.error ? errP(got.error) : ""); return; }
    M.stage = got.face || got; M.subsets = got.subsets || {}; M.fit = fitOf(M.stage);
    makeView();
    wait("");
    if (M.pics) show(M.pics);
  }
  function makeView() {
    let cv = $m("#mkCv");
    const host = $m("#mkStage");
    if (!cv || !M.stage) return;
    if (M.view) {   // (a closed view's canvas has lost its drawing, so a fresh copy is drawn on: audit 20 Dec)
      M.view.close?.();
      const fresh = cv.cloneNode(false);
      cv.replaceWith(fresh); cv = fresh;
      wireCv(cv);
    }
    const r = host.getBoundingClientRect(), w = Math.max(320, Math.round(r.width)), h = Math.max(320, Math.round(r.height));
    M.view = window.S3View(cv, [M.stage], {size: [w * (devicePixelRatio || 1) | 0, h * (devicePixelRatio || 1) | 0], places: [{x: 0, y: 0, turn: 0}], shadows: () => true,
      onReady: () => { stand(); paint3d(); }});
    if (!M.view) { wait(errP(Studio.no3d())); return; }
    cv.style.width = w + "px"; cv.style.height = h + "px";
    stand(); paint3d();
  }
  // (hair and make-up: the head filling the view; clothes and furniture whole)
  const paint3d = () => {
    if (!M.view || M.paintOn) return;
    const [lo, hi] = M.view.range || [0, 1.8], hair = (M.kind === "hair" || overlay()) && M.stage?.face, piece = M.kind === "furniture";
    // (8.37, item 52: the player's tilt and zoom on top of the framing; Home and F put both back)
    M.view.draw(M.yaw, (hair ? 0.05 : piece ? 0.35 : 0.08) + M.tilt, (hair ? 3.2 : piece ? M.fit : 1) * M.zoom, hair ? hi - 0.14 - (lo + hi) / 2 : 0);
  };
  // (a piece of furniture: zoomed out so its widest side fits, as the view frames a Sim's height)
  function fitOf(stg) {
    let big = 0;
    for (const p of stg?.body?.parts || []) {
      const b = atob(p.mesh?.pos || ""), f = new Float32Array(Uint8Array.from(b, c => c.charCodeAt(0)).buffer);
      let lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
      for (let i = 0; i + 2 < f.length; i += 3) for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], f[i + k]); hi[k] = Math.max(hi[k], f[i + k]); }
      big = Math.max(big, ...hi.map((v, k) => v - lo[k]));
    }
    return big > 0 ? Math.min(1, 1.9 / big) : 1;
  }
  // (a Sim stands as Scene's do when they arrive: the skeleton their answer starts in, not the game's T-pose)
  function stand() {
    const S3 = window.S3, start = M.stage?.studio;
    if (!S3 || !start || !M.view) return;
    try { const sk = S3.skeleton(start); M.view.poseActor(0, S3.bonesOf(sk, S3.world(sk))); } catch {}
  }
  // the ids the drawing knows each picture by, moved to the painted copies (every id the server gave for it)
  function idsFor(k) {
    if (M.kind === "furniture") return M.subsets[M.plan.textures[k].subset] || [];
    return M.plan.textures[k].tids || [];
  }
  function remap(v, to) {
    if (typeof v === "string") return to.get(v) || v;
    if (Array.isArray(v)) return v.map(x => remap(x, to));
    if (v && typeof v === "object") { const o = {}; for (const [k, x] of Object.entries(v)) o[k] = k === "mesh" ? x : remap(x, to); return o; }
    return v;
  }
  // (Phase 4b) Glasses and jewellery, shown as their new colour laid flat (Studio doesn't put them on a Sim here yet)
  // (group 3) a skin tone: the adult woman's face and body pictures side by side
  function flatAcc(pics) {
    const host = $m("#mkStage"), list = (pics || []).slice(0, M.kind === "skins" || M.kind === "hairstyles" ? 2 : 1);
    if (M.kind === "walls" && list.length) return flatCover(host, pics.find(p => p.index === M.at) || list[0]);
    if (!host || !list.length) return;
    let c = host.querySelector("#mkAccFlat");
    if (!c) { c = document.createElement("canvas"); c.id = "mkAccFlat";
      c.style.cssText = "position:absolute;inset:0;margin:auto;width:min(70%,70vh);height:auto;max-height:85%;object-fit:contain;background:#808080"; host.appendChild(c); }
    c.setAttribute("aria-label", M.kind === "skins" ? "The new skin tone: the face and the body as the game lays them out"
      : M.kind === "hairstyles" ? "The new hairstyle's outline against the photo's hair, face on and from the side" : "Its new colour, laid flat");
    c.style.width = M.kind === "skins" || M.kind === "hairstyles" && list.length > 1 ? "min(90%,140vh)" : "min(70%,70vh)";
    c.style.imageRendering = M.kind === "hairstyles" ? "pixelated" : "";
    c.width = list.reduce((s, p) => s + p.w, 0); c.height = Math.max(...list.map(p => p.h));
    let x = 0;
    for (const p of list) {
      const bin = atob(p.rgba), px = new Uint8ClampedArray(bin.length);
      for (let i = 0; i < bin.length; i++) px[i] = bin.charCodeAt(i);
      c.getContext("2d").putImageData(new ImageData(px, p.w, p.h), x, 0); x += p.w;
    }
  }
  // (Phase 6) a wall as three sections side by side, a floor as three by three tiles, as Build mode lays them
  function flatCover(host, p) {
    let c = host.querySelector("#mkAccFlat");
    if (!c) { c = document.createElement("canvas"); c.id = "mkAccFlat";
      c.style.cssText = "position:absolute;inset:0;margin:auto;max-width:85%;max-height:85%;object-fit:contain;background:#808080"; host.appendChild(c); }
    const floor = M.plan.what === "floor" || M.plan.what === "roof" || M.plan.what === "terrain", nx = M.plan.what === "fence" ? 1 : 3, ny = floor ? 3 : 1;
    c.setAttribute("aria-label", outdoor() ? "Its new picture, laid flat" : floor ? "The new floor, three tiles by three" : "The new wall, three sections side by side");
    c.width = p.w * nx; c.height = p.h * ny;
    const bin = atob(p.rgba), px = new Uint8ClampedArray(bin.length);
    for (let i = 0; i < bin.length; i++) px[i] = bin.charCodeAt(i);
    const im = new ImageData(px, p.w, p.h), g = c.getContext("2d");
    for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) g.putImageData(im, x * p.w, y * p.h);
  }
  function show(pics) {
    if (laidFlat()) { flatAcc(pics); return; }
    if (!M.view || !M.stage) return;
    const to = new Map(), g = ++M.texGen;
    for (const p of pics) {
      const id = `mk${g}-${p.index}`, bin = atob(p.rgba), px = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) px[i] = bin.charCodeAt(i);
      F3D_TEX.set(id, Promise.resolve({w: p.w, h: p.h, rgba: px}));
      for (const t of idsFor(p.index)) to.set(t, id);
    }
    for (const id of [...F3D_TEX.keys()]) if (/^mk\d+-/.test(id) && !id.startsWith(`mk${g}-`)) F3D_TEX.delete(id);   // (only the newest painted copies kept)
    M.view.onStageReady = () => paint3d();
    M.view.swapStage(0, remap(M.stage, to), {x: 0, y: 0, turn: 0});
    stand(); paint3d();
    if (M.paintOn) flat();
  }
  M.texGen = 0;
  // (the new colours, a moment after the last change; the newest answer only)
  let lookT = 0;
  function look() {
    clearTimeout(lookT);
    lookT = setTimeout(async () => {
      if (!M.item || !M.plan) return;
      const n = ++M.lookN;
      let got;
      const quick = moving();
      try { got = await api("/api/studio/make/preview", ask({moving: undefined, recipe: recipeOut(quick), size: quick ? QUICK : PREVIEW, ...(M.comparing ? {own: true} : {})})); }
      catch (e) { got = {error: couldnt("show it", e)}; }
      if (n !== M.lookN || !M.open || !M.item || !M.plan) return;   // (327) gone back to the list, or on to another piece, meanwhile
      if (got.error) { M.msg = errP(got.error); return right(); }
      if (M.msg && /sc-err/.test(M.msg)) M.msg = "";
      M.pics = got.pictures; M.tone = M.filed?.ver === M.ver ? M.filed.tone : got.tone || M.tone; M.gval = got.genetic ?? M.gval; M.scores = got.scores || M.scores;
      if ((M.kind === "skins" || M.kind === "hairstyles") && !M.comparing) tools();   // (not while the button is held)
      show(got.pictures);
      right();
    }, 220);
  }
  M.lookN = 0;
  function wireCv(cv) {   // (8.37, item 52: the same as every 3D view, page/view_keys.js; again on each fresh canvas)
    const home = () => { M.yaw = 0; M.tilt = 0; M.zoom = 1; paint3d(); };
    viewControls(cv, {start: stopTurn, turn: a => { M.yaw += a; paint3d(); },
      tilt: a => { M.tilt = Math.max(-0.9, Math.min(0.6, M.tilt - a)); paint3d(); },   // (as the Lot maker's: dragging down looks from higher up)
      zoom: f => { M.zoom = Math.max(0.4, Math.min(4, M.zoom * f)); paint3d(); }, reset: home, fit: () => { M.tilt = 0; M.zoom = 1; paint3d(); }});
  }
  function wireStage() {
    wireCv($m("#mkCv"));
    const flatCv = $m("#mkFlat");
    let stroke = null;
    const at = e => { const b = flatCv.getBoundingClientRect(); return [(e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height]; };
    flatCv.addEventListener("pointerdown", e => {
      if (e.button !== 0) return;   // (8.37: the left button only; the right one opens the menu)
      flatCv.focus({preventScroll: true});   // (plan 276: so Ctrl+Z reaches Make for the game)
      const r = M.recipes[M.at];
      if (r.keep) return kept();
      if (M.placing && r.picture?.img) {   // (8.37, item 49: drag the picture into place)
        remember(); M.placeDrag = {last: at(e)}; flatCv.setPointerCapture(e.pointerId); return;
      }
      remember();
      const [w, h] = sizeOf(M.at);
      if (!r.paint) r.paint = canvasOf(w, h);
      stroke = {last: at(e)}; flatCv.setPointerCapture(e.pointerId); dab(stroke.last, stroke.last);
    });
    flatCv.addEventListener("pointermove", e => {
      if (M.placeDrag) { const p = at(e); placeBy(p[0] - M.placeDrag.last[0], p[1] - M.placeDrag.last[1]); M.placeDrag.last = p; return flat(); }
      if (stroke) { const p = at(e); dab(stroke.last, p); stroke.last = p; }
    });
    flatCv.addEventListener("pointerup", () => {
      if (M.placeDrag) { M.placeDrag = null; tools(); return look(); }
      if (stroke) { stroke = null; tools(); look(); }
    });
    let wheelT = 0;
    flatCv.addEventListener("wheel", e => {   // (8.37, item 49: the wheel sizes the picture, one Undo step a turn of it)
      const r = M.recipes[M.at];
      if (!M.placing || !r.picture?.img) return;
      e.preventDefault();
      if (!wheelT) remember();
      clearTimeout(wheelT); wheelT = setTimeout(() => { wheelT = 0; M.wheeling = false; tools(); look(); }, 400);
      r.picture.scale = Math.max(10, Math.min(200, Math.round(r.picture.scale * (e.deltaY < 0 ? 1.08 : 1 / 1.08))));
      M.wheeling = true; flat();   // (plan 133: not a drag, so moving the mouse after it leaves the picture where it is)
    }, {passive: false});
  }
  // (8.37) a click on a part that keeps the game's colours says why nothing changed
  function kept() { M.msg = say("This part keeps the game's colours. Untick Keep the game's colours to change it."); right(); }
  function dab(a, b) {
    const r = M.recipes[M.at], g = r.paint.getContext("2d"), w = r.paint.width, h = r.paint.height;
    g.globalCompositeOperation = M.brush.rub ? "destination-out" : "source-over";
    g.strokeStyle = M.brush.colour; g.lineCap = "round"; g.lineWidth = M.brush.size * Math.max(w, h) / 512;
    g.beginPath(); g.moveTo(a[0] * w, a[1] * h); g.lineTo(b[0] * w, b[1] * h); g.stroke();
    g.globalCompositeOperation = "source-over";
    ids.delete(r.paint);
    flat();
  }
  // (painting: the picture flat, as the server painted it, with the strokes over it at once)
  function flat() {
    const cv = $m("#mkFlat"), host = $m("#mkStage");
    if (!cv || !M.paintOn) return;
    const p = (M.pics || []).find(x => x.index === M.at), side = Math.max(240, Math.min(host.clientWidth, host.clientHeight) - 60);
    const [w, h] = sizeOf(M.at);
    cv.width = w; cv.height = h; cv.style.width = side * Math.min(1, w / h) + "px"; cv.style.height = side * Math.min(1, h / w) + "px";
    const g = cv.getContext("2d");
    g.fillStyle = "#1d2128"; g.fillRect(0, 0, w, h);
    if (p) {
      const bin = atob(p.rgba), px = new Uint8ClampedArray(bin.length);
      for (let i = 0; i < bin.length; i++) px[i] = bin.charCodeAt(i);
      const tmp = canvasOf(p.w, p.h);
      tmp.getContext("2d").putImageData(new ImageData(px, p.w, p.h), 0, 0);
      g.drawImage(tmp, 0, 0, w, h);
    }
    const r = M.recipes[M.at];
    if (M.placing && (M.placeDrag || M.wheeling) && r.picture?.img) {   // (8.37, item 49: drawn here while it moves; the game's look follows on letting go)
      g.fillStyle = "rgba(29,33,40,.6)"; g.fillRect(0, 0, w, h);
      const lay = layerOf(r, M.at);
      if (lay) g.drawImage(lay, 0, 0, w, h);
      return;
    }
    if (r.paint) g.drawImage(r.paint, 0, 0, w, h);
  }
  // (8.37, item 49) the picture moved on the flat view: a move on the canvas, turned into the picture's own across and
  // up and down (a painting's picture area can be turned and mirrored)
  function placeBy(dx, dy) {
    const r = M.recipes[M.at], pt = M.plan?.painting?.part === M.at ? M.plan.painting : {box: [0, 0, 1, 1], turn: 0, mirror: false};
    const b = pt.box, bw = b[2] - b[0], bh = b[3] - b[1], side = pt.turn % 180 ? [bh, bw] : [bw, bh], a = -pt.turn * Math.PI / 180;
    let u = dx * Math.cos(a) - dy * Math.sin(a), v = dx * Math.sin(a) + dy * Math.cos(a);
    if (pt.mirror) u = -u;
    r.picture.x = Math.max(0, Math.min(100, r.picture.x + u / side[0] * 100));
    r.picture.y = Math.max(0, Math.min(100, r.picture.y + v / side[1] * 100));
  }
  function picFit(fill) {
    const r = M.recipes[M.at], im = r.picture?.img;
    if (!im) return;
    const pt = M.plan?.painting?.part === M.at ? M.plan.painting : {box: [0, 0, 1, 1], turn: 0};
    const [w, h] = sizeOf(M.at), b = pt.box, bw = (b[2] - b[0]) * w, bh = (b[3] - b[1]) * h, side = pt.turn % 180 ? [bh, bw] : [bw, bh];
    const cover = Math.max(side[0] / im.width, side[1] / im.height), contain = Math.min(side[0] / im.width, side[1] / im.height);
    remember();
    Object.assign(r.picture, {scale: fill ? 100 : Math.max(10, Math.min(200, Math.round(100 * contain / cover))), x: 50, y: 50});
  }
  let turnT = 0;
  const stopTurn = () => { if (M.turning) { cancelAnimationFrame(turnT); M.turning = 0; const b = $m("#mkTurn"); if (b) { b.classList.remove("on"); b.setAttribute("aria-pressed", "false"); } } };
  function startTurn() {
    M.turning = 1;
    let last = performance.now();
    const tick = t => { if (!M.turning || !M.open) return; M.yaw += (t - last) / 1000 * 0.8; last = t; paint3d(); turnT = requestAnimationFrame(tick); };
    turnT = requestAnimationFrame(tick);
  }

  // ---------------------------------------------------------------- what the player does
  function wire(box) {
    box.addEventListener("click", async e => {
      const t = e.target.closest("button, [data-mk-kind]");
      if (!t || t.disabled) return;
      const d = t.dataset, r = M.recipes[M.at];
      if (t.id === "mkClose") return close();
      if (t.id === "mkHome") { if (!await leaveDraft()) return; return home0(); }   // (8.37, item 26: kept as a draft, not lost)
      if (d.mkDraft) return draftOpen(d.mkDraft);
      if (d.mkDraftdel) return draftDelete(d.mkDraftdel);
      if (t.id === "mkUndo") return step(true);
      if (t.id === "mkRedo") return step(false);
      if (t.id === "mkCheck" || t.id === "mkCheck2") return runCheck();
      if (t.id === "mkPut") return put();
      if (d.mkKind) {
        const k = KINDS.find(x => x.key === d.mkKind);
        if (k.scene) return toScene(k.scene);
        if (k.key === "tables") { M.kind = "tables"; M.only = ""; M.item = null; M.plan = null; return loadTables(); }
        if (k.key === "shapes") return openShapes();
        if (k.key === "decor") { M.kind = "decor"; M.only = ""; M.item = null; M.plan = null; return loadDecor(); }
        M.kind = k.as || k.key; M.only = k.as ? k.key : ""; M.from = k.key === "hairstyles" ? "scene" : "game"; M.find = ""; M.item = null; M.plan = null;
        M.fAge = M.fWhat = ""; M.ages = M.whats = null;   // (8.37, item 47)
        draw(); return loadItems();
      }
      if (d.mkWho) { M.near.at = +d.mkWho; if (M.near.got[M.near.who[M.near.at].guid]?.error) delete M.near.got[M.near.who[M.near.at].guid]; draw(); return loadWorn(); }
      if (d.mkWorn) {
        const N = M.near, w = N.who[N.at], x = N.got[w.guid].worn[+d.mkWorn];
        M.kind = x.kind; M.only = ""; M.from = "game"; M.find = ""; M.fAge = M.fWhat = ""; M.ages = M.whats = null;
        return choose({key: x.key, label: x.label, who: "", file: x.file, what: x.what});
      }
      if (d.mkPack) return packMade(d.mkPack);
      if (d.mkShare !== undefined) { const r0 = M.made.recolours?.[+d.mkShare]; return r0 && window.Studio?.share("made", [], [r0.file], M.hood); }
      if (d.mkShput) return putShared(d.mkShput);
      if (d.mkShdel) { try { const g = await api("/api/studio/share/made/remove", {id: d.mkShdel}); if (g.error) toast(g.error, true); } catch (er) { toast(couldnt("remove it", er), true); } await loadMade(); return M.open && draw(); }
      if (t.id === "mkOnPhoto") return onPhotoSim();
      if (t.id === "mkOpenShared") return window.Studio?.openShared(async () => { await loadMade(); if (M.open && !M.kind) draw(); });
      if (d.mkFrom) { M.from = d.mkFrom; M.fAge = M.fWhat = ""; M.ages = M.whats = null; M.find = M.from === "scene" ? "" : M.find; M.msg = ""; draw(); return loadItems(); }
      if (d.mkItem) {   // (by its place in the list: two photo Sims' skins can start from the same game tone)
        const list = (M.items || []).filter(x => M.from === "downloads" ? x.file : M.from === "scene" ? true : !x.file || M.from === "photo");
        return choose(list[+d.mkPick]?.key === d.mkItem ? list[+d.mkPick] : M.items.find(x => x.key === d.mkItem));
      }
      if (d.mkStyle) { remember(); r.style = d.mkStyle; tools(); return look(); }
      if (d.mkGenetic) { M.genetic = d.mkGenetic; M.check = null; M.dirty = true; M.ver = (M.ver || 0) + 1; tools(); return right(); }
      if (d.mkPattern) { remember(); r.pattern.kind = d.mkPattern; tools(); return look(); }
      if (d.mkTab) { M.tab = d.mkTab; return right(); }
      if (d.mkYaw !== undefined) { stopTurn(); M.yaw = +d.mkYaw; return paint3d(); }
      if (t.id === "mkTurn") { if (M.turning) stopTurn(); else { startTurn(); views(); } return; }
      if (d.mkAge) { M.age = d.mkAge; views(); return stage(); }
      if (t.id === "mkGameColour") { const own = M.plan.textures[M.at]?.own; if (!own) return; remember(); r.colour = own; r.style = "even"; r.keep = false; tools(); return look(); }
      if (t.id === "mkPicFit" || t.id === "mkPicFill") { picFit(t.id === "mkPicFill"); tools(); if (M.paintOn) flat(); return look(); }
      if (t.id === "mkPicPlace") { M.placing = !M.placing; M.paintOn = M.placing; stopTurn(); tools(); views(); if (M.paintOn) flat(); else paint3d(); return; }
      if (t.id === "mkMovOff") { window.StudioMoving.drop(); r.picture = null; tools(); right(); return look(); }
      if (t.id === "mkPicOff") { remember(); r.picture = null; if (M.placing) { M.placing = M.paintOn = false; views(); } tools(); return look(); }
      if (t.id === "mkPaint") { M.paintOn = !M.paintOn; M.placing = false; stopTurn(); tools(); views(); if (M.paintOn) flat(); else paint3d(); return; }
      if (t.id === "mkPaintClear") { remember(); r.paint = null; tools(); flat(); return look(); }
    });
    box.addEventListener("toggle", e => { if (e.target.id === "mkMoreFold") M.moreOpen = e.target.open; }, true);
    // (8.37, item 48) colours: the preview follows the colour box as it moves, one Undo step for each choice
    const setColour = (id, c) => {
      const r = M.recipes[M.at];
      if (id === "mkBrush") { M.brush.colour = c; return false; }
      if (!r) return false;
      if (id === "mkPatColour") r.pattern.colour = c; else if (id === "mkColour") r.colour = c; else if (id === "mkSecond") r.second = c; else return false;
      return true;
    };
    window.StudioColour.wire(box, (id, c) => {
      if (id === "mkBrush") return setColour(id, c);
      if (!M.colourMoving) { remember(); M.colourMoving = true; }
      if (setColour(id, c)) look();
    }, (id, c) => {
      if (id === "mkBrush") return setColour(id, c);
      if (!M.colourMoving) remember();
      M.colourMoving = false;
      if (!setColour(id, c)) return;
      if (id === "mkColour") store.set("mkColour", c);
      const row = box.querySelector(".mk-colmore");
      if (row) row.innerHTML = window.StudioColour.swatches("mkColour");
      look();
    });
    const compare = on => { if (!!M.comparing === on) return; M.comparing = on; box.querySelector("#mkCompare")?.setAttribute("aria-pressed", on); look(); };
    box.addEventListener("pointerdown", e => { if (e.target.closest?.("#mkCompare")) { e.preventDefault(); compare(true); window.addEventListener("pointerup", () => compare(false), {once: true}); } });
    box.addEventListener("keydown", e => { if ((e.key === " " || e.key === "Enter") && e.target.id === "mkCompare") { e.preventDefault(); compare(true); } });
    box.addEventListener("keyup", e => { if ((e.key === " " || e.key === "Enter") && e.target.id === "mkCompare") compare(false); });
    box.addEventListener("focusout", e => { if (e.target.id === "mkCompare") compare(false); });   // (8.37, item 34: kept open once opened)
    box.addEventListener("input", e => {
      const t = e.target, r = M.recipes[M.at];
      if (t.id === "mkFind") { M.find = t.value; clearTimeout(M.findT); M.findT = setTimeout(loadItems, 250); return; }
      if (t.id === "mkAgeFilter" || t.id === "mkWhatFilter") { M[t.id === "mkAgeFilter" ? "fAge" : "fWhat"] = t.value; return loadItems(); }
      if (t.id === "mkName") { M.name = t.value; return; }
      if (t.id === "mkDesc") { M.desc = t.value; M.check = null; return; }
      if (t.id === "mkBrushSize") { M.brush.size = +t.value; return; }
      const live = {mkAmount: v => { r.amount = +v; }, mkPatSize: v => { r.pattern.size = +v; }, mkPicScale: v => { r.picture.scale = +v; },
                    mkPicOpacity: v => { r.picture.opacity = 100 - v; }, mkPicX: v => { r.picture.x = +v; }, mkPicY: v => { r.picture.y = +v; }};
      if (live[t.id]) { if (!M.sliding) { remember(); M.sliding = true; } live[t.id](t.value); look(); }
    });
    box.addEventListener("change", async e => {
      const t = e.target, r = M.recipes[M.at];
      if (M.sliding && t.type === "range") look();   // (8.37, item 49: the full-size look once the slider is let go)
      M.sliding = false;
      if (t.id === "mkMovFile") { const f = t.files?.[0]; return f && window.StudioMoving.open(f, movingKit()); }
      if (/^mkMov/.test(t.id) && window.StudioMoving?.change(t)) return;
      if (t.id === "mkAt") { M.at = +t.value; tools(); if (outdoor() && M.pics) flatAcc(M.pics); if (M.paintOn) flat(); return; }
      if (t.id === "mkStart") { remember(); r.start = t.value; return look(); }
      if (t.id === "mkKeep") { remember(); r.keep = t.checked; tools(); return look(); }
      if (t.id === "mkShade") { remember(); r.flat = !t.checked; return look(); }
      if (t.id === "mkRub") { M.brush.rub = t.checked; return; }
      if (t.id === "mkSmall") { M.small = t.checked; M.check = null; M.ver = (M.ver || 0) + 1; return right(); }
      if (t.id === "mkCoverSize") { remember(); M.plan.textures[0].size = t.value.split("x").map(Number); right(); return look(); }
      if (t.id === "mkCost") { const v = Math.round(+t.value); M.cost = v >= 1 && v <= 500 ? v : M.cost; t.value = M.cost; M.check = null; return; }
      if (t.name === "mkPickFor") { M.pickFor = t.value; return; }
      if (t.id === "mkPicFile" || t.id === "mkPhotoFile") {
        const f = t.files?.[0];
        if (!f) return;
        let img;
        try { img = await picture(f); } catch (er) { M.msg = errP(`Couldn't use that picture: ${stopped(why(er))} Try a PNG or JPEG.`); return right(); }
        if (t.id === "mkPhotoFile") { M.photo = img; M.taken = ""; return draw(); }
        remember(); r.picture = {img, scale: 100, opacity: 100, x: 50, y: 50};
        if (M.kind === "walls" && M.plan.what !== "fence" && r.flat === undefined) r.flat = true;   // (Phase 6: a photo on a wall or floor as it is)
        tools(); return look();
      }
    });
    box.addEventListener("pointerdown", e => {
      const cv = e.target.closest("#mkPhoto");
      if (!cv || !M.photo) return;
      const b = cv.getBoundingClientRect(), x = Math.round((e.clientX - b.left) / b.width * cv.width), y = Math.round((e.clientY - b.top) / b.height * cv.height);
      const c = colourAt(cv.getContext("2d"), x, y, cv.width, cv.height);
      if (M.plan && M.item) {
        const r = M.recipes[M.at];
        if (r.keep) return kept();
        remember(); r[M.pickFor === "second" && r.style !== "even" ? "second" : "colour"] = c; tools(); look();
      } else { store.set("mkColour", c); M.taken = c; M.preset = null; M.msg = say(`Colour ${c} taken. Now choose what to colour.`); draw(); }
    });
    box.addEventListener("keydown", e => {
      if (e.key === "Tab") return Studio.trapTab(box, e);   // (audit of 8.47, item 48: the page behind is hidden)
      if (e.key === "Escape") {
        e.preventDefault();
        if (M.paintOn) { M.paintOn = false; tools(); views(); paint3d(); }
        else if (e.target.matches?.(TYPING)) e.target.blur();   // (8.35: out of the box, not the whole window)
        else Studio.escClose(e, box.querySelector("#mkClose"), "Make for the game");
        return;
      }
      undoKeys(e);
    });
  }
  function undoKeys(e) {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && /^[zy]$/i.test(e.key) && !e.target.matches?.(WORDS)) { e.preventDefault(); step(e.key.toLowerCase() === "z" && !e.shiftKey); }
  }
  // (plan 276) nothing has the keyboard (a button drawn again, a click between things): Undo and Redo are still the maker's
  const outsideKeys = e => {
    if (!M.open || !M.plan || document.querySelector("dialog:modal") || e.target !== document.body && e.target !== document.documentElement) return;
    undoKeys(e);
  };
  // the colour of a photo at a point: the middle of the 7 by 7 pixels round it, as light-weighted average
  function colourAt(g, x, y, w, h) {
    const x0 = Math.max(0, x - 3), y0 = Math.max(0, y - 3), x1 = Math.min(w, x + 4), y1 = Math.min(h, y + 4);
    const d = g.getImageData(x0, y0, Math.max(1, x1 - x0), Math.max(1, y1 - y0)).data, s = [0, 0, 0];
    let n = 0;
    for (let i = 0; i < d.length; i += 4) { if (d[i + 3] < 128) continue; s[0] += d[i]; s[1] += d[i + 1]; s[2] += d[i + 2]; n++; }
    return n ? hex(s.map(v => v / n)) : "#808080";
  }
  async function picture(file) {
    if (file.size > 30e6) throw new Error("it's over 30 MB");
    const img = await createImageBitmap(file);
    const f = Math.min(1, 1024 / Math.max(img.width, img.height));   // (kept at most 1,024 pixels across)
    const cv = canvasOf(Math.max(1, Math.round(img.width * f)), Math.max(1, Math.round(img.height * f)));
    cv.getContext("2d").drawImage(img, 0, 0, cv.width, cv.height);
    img.close?.();
    if (cv.width > 320) {   // (the photo tool shows it at most 320 across)
      const small = canvasOf(320, Math.max(1, Math.round(cv.height * 320 / cv.width)));
      small.getContext("2d").drawImage(cv, 0, 0, small.width, small.height);
      small.full = cv;
      return small;
    }
    return cv;
  }

  async function runCheck() {
    if (M.busy) return;
    M.busy = true; M.tab = "checks"; M.msg = progHtml(null, "Making it and checking it"); draw();
    const ver = M.ver, small = M.small;
    let got;
    try { got = await api("/api/studio/make/check", ask({small, name: M.name})); }
    catch (e) { got = {error: couldnt("check it", e)}; }
    M.busy = false; M.msg = "";
    M.check = ver === M.ver && small === M.small ? got : null; if (M.check?.tone) { M.tone = got.tone; M.filed = {ver, tone: got.tone}; }   // (changed while it was checked: not this one's answer)
    if (M.open) draw();
  }
  // The question before Put in the game (also for a made item waiting, here and on Today: Phase 5, P18).
  // (phase 3.2) the last session came close to the game's memory limit: said with the question
  // (phase 4c) the one gate's line: the last session's peak plus what this item adds (from Check), against the limit
  // (8.47) new shapes of clothes, hair, glasses and jewellery: makershapes.js, loaded when it's first opened
  let shapesP = null;
  async function openShapes() {
    try {
      shapesP ||= new Promise((ok, no) => document.head.appendChild(Object.assign(document.createElement("script"), {src: "/studio/makershapes.js", onload: ok, onerror: () => no(new Error("its file didn't load"))})));
      await shapesP;
    } catch (e) { shapesP = null; M.msg = ""; return toast(couldnt("open New shapes", e), true); }
    M.kind = "shapes"; M.only = ""; M.item = null; M.plan = null; M.shapesNew = true;
    draw();
  }
  async function askPut(hood, check = null) {
    const c = check && check.cost != null ? `&adds=${check.cost}&medium=${check.cost_medium}` : "";
    const g = (await api(`/api/memorypeak?hood=${encodeURIComponent(hood)}${c}`).catch(() => null))?.gauge;
    const w = g && (g.known || c) ? `${g.near ? "⚠ " : ""}${g.line}` : "";
    return window.ask({title: "Put it in the game", html: `<p>It goes in your Downloads folder, in Sims 2 Tracker made. The Sims 2 must be closed. Undo takes it out again.</p>${replacedLine(check?.replaced_by)}${w ? `<p class="${g.near ? "sc-err" : "hint"}">${esc(w)}</p>` : ""}`, ok: "Put it in the game"});
  }
  async function put() {
    if (M.busy || !canPut()) return;
    if (!await askPut(M.hood, M.check)) return;
    if (M.busy) return;
    M.busy = M.putting = true; M.tab = "game"; M.msg = progHtml(null, "Making it, checking it and saving it"); draw();
    let got;
    try { got = await api("/api/studio/make", ask({small: M.small, name: M.name})); }
    catch (e) { got = {error: couldnt("put it in the game", e)}; }
    M.busy = M.putting = false;
    if (got.error) M.msg = errP(got.error);
    else {
      M.dirty = false; M.made = null; draftDone();
      if (got.tone) { M.tone = got.tone; M.filed = {ver: M.ver, tone: got.tone}; }   // (1257: the file's own, until something is changed; a redraw goes by the colour alone)
      if (M.onMade && M.item?.key === M.onMadeKey) { try { M.onMade(got); } catch (e) { console.warn("made:", e); } }   // (13 Dec 2026: the photo Sim it was started for wears it; Phase 4b: by the item's key, as the start colour is let go once used)
      M.msg = say(`Saved as “${got.file.replace(/\.package$/i, "")}”. Next time the game starts, ${where().replace(/^In /, "in ")}${got.needs ? ` It uses ${got.needs === 1 ? "an item" : got.needs + " items"} from Downloads, which must stay there.` : ""}${plainLine(got)} Undo is in Tracker's changes.`)
        + replacedLine(got.replaced_by) + (LOOKS.has(M.kind) && !M.onMade ? `<p><button type="button" class="btn small" id="mkOnPhoto" title="Open a photo Sim's window, where it's listed">Use on a photo Sim…</button></p>` : "");
    }
    if (M.open) draw();
  }
  // (Phase 5, P19) after a look is made: pick a photo Sim, whose window (in Scene) lists it with their own choices
  async function onPhotoSim() {
    let sims = [];
    try { sims = (await api("/api/studio/photosims")).sims || []; } catch (e) { return toast(couldnt("list your photo Sims", e), true); }
    if (!sims.length) return toast("You haven't made a photo Sim yet. Sims from photos, under Sims and sound, starts one.", false, 8000);
    let pick = sims[0].id;
    const html = `<label class="ask-field"><span>Photo Sim</span><select id="mkPhotoPick">${sims.map(x => `<option value="${esc(x.id)}">${esc(x.name || "A photo Sim")}</option>`).join("")}</select></label>`
      + `<p class="hint">Their window opens in Scene. What you made is listed with the game's own choices.</p>`;
    const on = e => { if (e.target.id === "mkPhotoPick") pick = e.target.value; };
    document.addEventListener("change", on);
    const yes = await window.ask({title: "Use on a photo Sim", html, ok: "Open their window"});
    document.removeEventListener("change", on);
    if (yes) window.Studio?.scene({maker: {photo: pick}});
  }
  // (Phase 6 extra) one made item or saved Sim as a Sims2Pack, saved to the player's downloads; what it needs from
  // Downloads that isn't the tracker's own is named, for the player to send too if they may
  async function packMade(ref) {
    const [key, i] = ref.split(":"), r = M.made[key]?.[+i];
    if (M.busy || !r) return;
    M.busy = true; M.msg = progHtml(null, "Making the Sims2Pack"); draw();
    let got;
    try { got = await api("/api/studio/made/sims2pack", {hood: M.hood, files: key === "sims" ? [] : [r.file], sims: key === "sims" ? [r.file] : []}); }
    catch (e) { got = {error: couldnt("make the Sims2Pack", e)}; }
    M.busy = false;
    if (got.error) M.msg = errP(got.error);
    else {
      const a = Object.assign(document.createElement("a"), {href: `/api/studio/share/file?token=${got.token}`, download: got.name});
      document.body.appendChild(a); a.click(); a.remove();
      M.msg = `<p class="hint">${esc(`Saving “${got.name}” where your browser keeps downloads, for a friend to install with the Clean Installer.`)}`
        + ` On the Legacy Collection, the Clean Installer can put files in the wrong folder until the ${BSI_LINK} has been run once.`
        + esc((got.files.length > 1 ? ` It holds ${got.files.length} files: what it needs that the tracker made is in it too.` : "")
        + (got.needs.length ? ` It also uses custom content from your Downloads folder that isn't in it: ${got.needs.slice(0, 5).join(", ")}${got.needs.length > 5 ? ` and ${got.needs.length - 5} more` : ""}. Your friend needs that as well.` : "")) + `</p>`;
    }
    if (M.open) draw();
  }
  // a made item from a shared file, waiting: made again from this game's own files and put in (the server's checks,
  // record and Undo); {file} or {error} (with "already" when the very same file is there)
  const sharedPut = (id, hood) => api("/api/studio/share/made/put", {id, hood}).catch(e => ({error: couldnt("put it in the game", e)}));
  // (Phase 5, P18) the same from Today: asked first, as here; null when the player says no (onBusy: after the yes)
  async function putWaiting(id, hood, onBusy = null) {
    if (!await askPut(hood)) return null;
    onBusy?.();
    return sharedPut(id, hood);
  }
  async function putShared(id) {
    if (M.busy || !await askPut(M.hood) || M.busy) return;
    M.busy = true; M.msg = progHtml(null, "Making it from your game's files and checking it"); draw();
    const got = await sharedPut(id, M.hood);
    M.msg = got.already ? say(got.error) : got.error ? errP(got.error) : say(`Put in the game as “${got.file}”. Undo is in the list above, and in Tracker's changes.`);
    M.busy = false;
    await loadMade();
    if (M.open) draw();
  }
  async function toScene(what) {
    const sc = window.StudioScene;
    if (sc?.state?.open && sc.forMaker) { await close(); if (M.open) return; return sc.forMaker(what); }
    await close();
    if (M.open) return;
    window.Studio?.scene?.({hood: M.hood, maker: what});
  }
  function home0() {
    M.kind = ""; M.only = ""; M.item = null; M.plan = null; M.msg = ""; M.paintOn = false; stopTurn();
    M.view?.close?.(); M.view = null; M.stage = null; M.undo = []; M.redo = []; M.dirty = false; M.draftId = null; M.draftSig = "";
    draw();
    if (!M.made) loadMade().then(() => { if (M.open && !M.kind) draw(); });
    if (!M.drafts) loadDrafts().then(() => { if (M.open && !M.kind) draw(); });
  }

  // ---------------------------------------------------------------- (Phase 6 stage 5) tables from their sizes
  // A copy of one of the game's tables (so Sims use it as that table) in a shape of the player's sizes; its top stays
  // at the game table's height, where things are put on it (studio/measured.py). Checked here; Put waits for its test.
  const TB_FIELDS = [["width", "Width"], ["depth", "Depth"], ["top", "Top thickness"], ["leg", "Leg width"]];
  const tbKind = () => M.tb.info.kinds.find(x => x.key === M.tb.kind) || M.tb.info.kinds[0];
  const tbLimits = f => { const x = tbKind().fields?.[f]; return x ? [x[1], x[2]] : M.tb.info.sizes[f]; };   // (8.47: each kind its own sizes)
  function tbChosen() {   // (another kind: its own starting sizes and base)
    const T = M.tb, k = tbKind();
    for (const [f] of TB_FIELDS) T[f] = k.fields ? k.fields[f][3] : {width: 60, depth: 45, top: 4, leg: 5}[f];
    const bases = Object.keys(k.bases || TB_BASES);
    if (!bases.includes(T.base)) T.base = bases[0];
  }
  const TB_BASES = {four: "Four legs", pedestal: "Pedestal", solid: "Solid base"};
  async function loadTables(draft = null, draftId = null) {   // (draft: draftOut's, to carry on with)
    M.tb = {info: null, err: "", kind: "", width: 60, depth: 45, top: 4, leg: 5, base: "four", price: 120, top_finish: "", frame_finish: "",
            name: "", desc: "", check: null, busy: false, msg: ""};
    draw();
    let got;
    try { got = await api(`/api/studio/tables.json?hood=${encodeURIComponent(M.hood)}`); }
    catch (e) { got = {error: couldnt("list the tables", e)}; }
    if (!M.open || M.kind !== "tables") return;
    if (got.error) M.tb.err = got.error;
    else {
      M.tb.info = got;
      M.tb.kind = got.kinds[0]?.key || "";
      M.tb.top_finish = M.tb.frame_finish = (got.finishes.find(f => /oak/i.test(f[0])) || got.finishes.find(f => /wood/i.test(f[0])) || got.finishes[0] || [""])[0];   // (991: plain oak by its material; the names are the catalogue's, which seldom say what it's made of)
      await formDraft(draft, draftId, tablesApply);
      if (!M.open || M.kind !== "tables") return;
    }
    draw();
  }
  function tablesForm() {
    const T = M.tb, I = T?.info;
    if (!T || (!I && !T.err)) return `<div class="mk-tables">${progHtml(null, "Reading the game's tables")}</div>`;
    if (!I) return `<div class="mk-tables">${errP(T.err)}</div>`;
    if (!I.kinds.length) return `<div class="mk-tables">${say("The game's tables to copy aren't in its files, so none can be made.")}</div>`;
    const k = tbKind(), tested = k.fields ? k.tested : I.tested, finishes = k.finishes || ["Top finish", "Frame finish"];
    const num = ([f, label]) => { const [lo, hi] = tbLimits(f), word = k.fields?.[f][0] || label; return `<label class="sc-field"><span>${word}${word === "Shelves" ? "" : " (cm)"}</span><input type="number" data-tb="${f}" min="${lo}" max="${hi}" step="1" value="${T[f]}"></label>`; };
    const fin = (f, label) => { const pic = T[f.replace("finish", "picture")]; return `<label class="sc-field"><span>${label}</span><canvas class="mk-tb-look" width="24" height="24" data-look="${f}" aria-hidden="true"></canvas><select data-tb="${f}">`
      + (pic ? `<option value="photo"${T[f] === "photo" ? " selected" : ""}>Your photo</option>` : "")
      + `${I.finishes.map(([v, l]) => `<option value="${esc(v)}"${v === T[f] ? " selected" : ""}>${esc(l)}</option>`).join("")}</select></label>`; };
    const P = T.photo, mark = (k, label) => `<button type="button" class="btn small${P?.mode === k ? " primary" : ""}" data-tb-mark="${k}"${P ? "" : " disabled"}>${label}</button>`;
    const c = T.check;
    return `<div class="mk-tables"><div class="mk-tb-form">`
      + `<p class="hint">A copy of one of the game's own, so Sims use it the same way, in a shape of your own sizes. Tops and seats stay at the game's height.</p>`
      + `<label class="sc-field"><span>Kind</span><select data-tb="kind">${I.kinds.map(x => `<option value="${x.key}"${x.key === k.key ? " selected" : ""}>${esc(x.label)}${x.fields ? "" : ` (top at ${x.height} cm)`}</option>`).join("")}</select></label>`
      + TB_FIELDS.map(num).join("") + `<p class="hint" id="mkTbFit" role="status">${esc(T.fit || "")}</p>`
      + `<label class="sc-field"><span>Style</span><select data-tb="base">${Object.entries(k.bases || TB_BASES).map(([b, w]) => `<option value="${b}"${b === T.base ? " selected" : ""}>${esc(w)}</option>`).join("")}</select></label>`
      + fin("top_finish", finishes[0]) + fin("frame_finish", finishes[1])
      + `<label class="sc-field"><span>Price (§)</span><input type="number" data-tb="price" min="${I.price[0]}" max="${I.price[1]}" step="1" value="${T.price}"></label>`
      + `<label class="sc-field"><span>Name</span><input type="text" data-tb="name" maxlength="40" value="${esc(T.name)}" placeholder="Oak side table"></label>`
      + `<label class="sc-field"><span>Description</span><input type="text" data-tb="desc" maxlength="200" value="${esc(T.desc)}"></label>`
      + `<p><button type="button" class="btn small subtle" id="mkTbCheck" title="Makes it and checks it as the game would read it"${T.busy ? " disabled" : ""}>Check only</button> `
      + `<button type="button" class="btn small primary" id="mkTbPut" title="Saves it into Downloads; the game must be closed"${T.busy || !tested ? " disabled" : ""}>Put in the game…</button></p>`
      + (tested ? "" : say("These are made and checked here, but can't go in the game until they've passed a test in the game itself."))
      + (T.msg || "") + (c ? (c.ok ? say(`Checked: ${c.resources} parts, ${Math.round(c.size / 1024)} KB.${plainLine(c)}`) : c.problems.map(errP).join("")) : "")
      + `<details class="mk-tb-photo"${P ? " open" : ""}><summary>From a photo</summary>`
      + `<p class="hint">Your photo stays on this PC. Mark something you know the length of, then its width and depth. Drag over a part of it to use as a finish.</p>`
      + `<p><label class="btn small mk-file">${P ? "Another photo…" : "Open a photo…"}<input type="file" id="mkTbFile" accept="image/png,image/jpeg,image/webp" hidden></label></p>`
      + (P ? `<canvas id="mkTbPhoto" width="${P.view.width}" height="${P.view.height}" aria-label="Your photo, with your marks"></canvas>`
        + `<p class="mk-tb-marks">${mark("scale", "Known length")}${mark("width", "Width")}${mark("depth", "Depth")}${mark("top_picture", "Top finish")}${mark("frame_picture", "Frame finish")}</p>`
        + `<label class="sc-field"><span>Known length (cm)</span><input type="number" data-tb="known" min="1" max="1000" step="1" value="${P.known}"></label>`
        + `<p class="hint" id="mkTbPhotoSay"></p>` : "")
      + `</details>`
      + `</div><div class="mk-tb-view"><canvas id="mkTb3d" width="400" height="280" tabindex="0" aria-label="It in 3D with its finishes. Drag or use the arrow keys to turn it."></canvas>`
      + `<div class="mk-tb-two"><canvas id="mkTbFront" width="320" height="220" aria-label="It from the front"></canvas>`
      + `<canvas id="mkTbTop" width="220" height="220" aria-label="It from above, on its tiles"></canvas></div>`
      + `<p class="hint" id="mkTbSay"></p></div></div>`;
  }
  // The view from the front and from above, to scale, as the server makes it (tables/shape): its tiles are 1 m, dashed.
  let tbDrawN = 0;
  async function tablesDraw() {
    const T = M.tb, I = T?.info;
    if (!I || !$m("#mkTbFront")) return;
    photoDraw();
    const n = ++tbDrawN;
    let got;
    try { got = await api("/api/studio/tables/shape", {hood: M.hood, kind: T.kind, width: T.width, depth: T.depth, top: T.top, leg: T.leg, base: T.base, price: T.price, top_finish: T.top_finish, frame_finish: T.frame_finish}); }
    catch (e) { got = {error: couldnt("draw it", e)}; }
    const front = $m("#mkTbFront"), top = $m("#mkTbTop"), note = $m("#mkTbSay");
    if (n !== tbDrawN || !front || !top || !note) return;
    const f = front.getContext("2d"), t = top.getContext("2d");
    f.clearRect(0, 0, front.width, front.height); t.clearRect(0, 0, top.width, top.height);
    tables3d(got, n);
    if (got.error) { note.textContent = got.error; return; }
    const css = getComputedStyle(M.box), ink = css.getPropertyValue("--ink").trim() || "#222", dim = css.getPropertyValue("--muted").trim() || "#888";
    const N = got.tiles, high = Math.max(...got.boxes.map(b => b[6])), s = Math.min((front.width - 30) / N, (front.height - 34) / Math.max(1, high)), u = Math.min((top.width - 20) / N, top.height - 20);
    // (seen from the high y side, where a Sim comes to it: so x runs to the left)
    const X = x => front.width / 2 - (x - (N - 1) / 2) * s, Y = z => front.height - 20 - z * s, order = [...got.boxes].sort((p, q) => p[5] - q[5]);
    const TX = x => top.width / 2 + (x - (N - 1) / 2) * u, TY = y => top.height / 2 - y * u;
    for (const [g, x, y, w, h] of [[f, X(N - 0.5), Y(Math.max(1, high)), N * s, Math.max(1, high) * s], [t, TX(-0.5), TY(0.5), N * u, u]]) { g.strokeStyle = dim; g.setLineDash([4, 4]); g.strokeRect(x, y, w, h); g.setLineDash([]); }
    f.beginPath(); f.moveTo(10, Y(0)); f.lineTo(front.width - 10, Y(0)); f.stroke();
    const box = (g, x, y, w, h, part) => { g.globalAlpha = part === "top" ? 1 : 0.55; g.fillStyle = ink; g.fillRect(x, y, w, h); g.globalAlpha = 1; g.strokeStyle = dim; g.lineWidth = 0.6; g.strokeRect(x, y, w, h); };
    for (const [part, x0, , z0, x1, , z1] of order) box(f, X(x1), Y(z1), (x1 - x0) * s, (z1 - z0) * s, part);
    for (const [part, x0, y0, , x1, y1] of [...got.boxes].sort((p, q) => p[6] - q[6])) box(t, TX(x0), TY(y1), (x1 - x0) * u, (y1 - y0) * u, part);
    note.textContent = `${T.width} by ${T.depth} cm on ${N === 1 ? "one tile" : `${N} tiles in a row`} (the dashed lines), ${Math.round(high * 100)} cm high.`;
  }
  // (plan 277: the same boxes in 3D, wearing the finishes picked; makersizes.js, loaded with the form)
  let sizesP = null;
  async function tables3d(got, n) {
    const T = M.tb;
    if (!window.StudioSizes) {
      sizesP ||= new Promise((ok, no) => document.head.appendChild(Object.assign(document.createElement("script"), {src: "/studio/makersizes.js", onload: ok, onerror: () => { sizesP = null; no(); }})));
      try { await sizesP; } catch { return; }
    }
    window.StudioSizes.show(M.box, T, got, () => n === tbDrawN && T === M.tb);
  }
  // (Phase 6 stage 6) sizes and finishes from the player's photo: two clicks on a known length set the scale, two on
  // each edge give a size; a dragged box becomes a 256 by 256 finish. Lines seen at an angle read short: the sizes stay
  // the player's to correct. Nothing of the photo leaves the page but the finishes picked.
  const TB_MARKS = {scale: "#2f7dd1", width: "#c2410c", depth: "#15803d"};
  function photoDraw() {
    const P = M.tb?.photo, cv = $m("#mkTbPhoto");
    if (!P || !cv) return;
    const g = cv.getContext("2d"), k = P.view.width / P.full.width;
    g.drawImage(P.full, 0, 0, cv.width, cv.height);
    g.lineWidth = 2;
    for (const [key, colour] of Object.entries(TB_MARKS)) {
      const pts = P.marks[key] || [];
      g.strokeStyle = g.fillStyle = colour;
      pts.forEach(([x, y]) => { g.beginPath(); g.arc(x * k, y * k, 4, 0, 7); g.fill(); });
      if (pts.length === 2) { g.beginPath(); g.moveTo(pts[0][0] * k, pts[0][1] * k); g.lineTo(pts[1][0] * k, pts[1][1] * k); g.stroke(); }
    }
    for (const key of ["top_picture", "frame_picture"]) {
      const r = P.boxes[key];
      if (r) { g.strokeStyle = key === "top_picture" ? "#a21caf" : "#ca8a04"; g.setLineDash([5, 4]); g.strokeRect(r[0] * k, r[1] * k, (r[2] - r[0]) * k, (r[3] - r[1]) * k); g.setLineDash([]); }
    }
    const say = $m("#mkTbPhotoSay"), px = photoScale();
    if (say) say.textContent = !P.marks.scale || P.marks.scale.length < 2 ? "Click both ends of something you know the length of."
      : px ? `Scale set: ${px.toFixed(1)} pixels a centimetre. Now mark the width and depth.` : "";
  }
  const dist = p => p && p.length === 2 ? Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]) : 0;
  const photoScale = () => { const P = M.tb.photo, d = dist(P.marks.scale); return d && P.known > 0 ? d / P.known : 0; };
  function photoSizes() {   // (the marked sizes, brought into the sizes the game takes)
    const T = M.tb, px = photoScale();
    if (!px) return;
    T.msg = T.fit = "";
    for (const f of ["width", "depth"]) {
      const d = dist(T.photo.marks[f]);
      if (!d) continue;
      const [lo, hi] = tbLimits(f), cm = Math.round(d / px);
      T[f] = Math.max(lo, Math.min(hi, cm));
      if (cm !== T[f]) T.msg += say(`The ${f} marked is ${cm} cm; this kind takes ${lo} to ${hi} cm, so it's ${T[f]}.`);
    }
    T.check = null;
  }
  async function photoOpen(file) {
    if (file.size > 30e6) throw new Error("it's over 30 MB");
    const img = await createImageBitmap(file);
    const f = Math.min(1, 1600 / Math.max(img.width, img.height));
    const full = canvasOf(Math.max(1, Math.round(img.width * f)), Math.max(1, Math.round(img.height * f)));
    full.getContext("2d").drawImage(img, 0, 0, full.width, full.height);
    img.close?.();
    const vw = Math.min(480, full.width);
    M.tb.photo = {full, view: {width: vw, height: Math.max(1, Math.round(full.height * vw / full.width))}, marks: {}, boxes: {}, mode: "scale", known: M.tb.photo?.known || 100, drag: null};
    delete M.tb.top_picture; delete M.tb.frame_picture;
    for (const f of ["top_finish", "frame_finish"]) if (M.tb[f] === "photo") M.tb[f] = M.tb.info.finishes[0]?.[0] || "";
  }
  function photoCrop(r) {   // (the dragged box, squared to 256 by 256, as a PNG data URL)
    const P = M.tb.photo, out = canvasOf(256, 256);
    out.getContext("2d").drawImage(P.full, r[0], r[1], Math.max(1, r[2] - r[0]), Math.max(1, r[3] - r[1]), 0, 0, 256, 256);
    return out.toDataURL("image/png");
  }
  function tablesWire() {
    const box = $m(".mk-tables");
    if (!box || box.dataset.wired) return;
    box.dataset.wired = "1";
    box.addEventListener("change", e => {
      const f = e.target.dataset.tb;
      if (!f) return;
      const T = M.tb, v = e.target.value;
      if (f === "known") { T.photo.known = Math.max(1, Math.min(1000, Math.round(Number(v)) || 100)); e.target.value = T.photo.known; photoSizes(); return draw(); }
      if (["width", "depth", "top", "leg", "price"].includes(f)) {
        const [lo, hi] = f === "price" ? T.info.price : tbLimits(f);
        const n = Math.round(Number(v)), given = v.trim() !== "" && Number.isFinite(n);
        T[f] = given ? Math.max(lo, Math.min(hi, n)) : T[f];
        e.target.value = T[f];
        // (plan 277: a size brought into what the kind takes says so)
        const name = f === "price" ? "Price" : tbKind().fields?.[f][0] || TB_FIELDS.find(x => x[0] === f)[1], unit = f === "price" || name === "Shelves" ? "" : " cm";
        T.fit = given && n !== T[f] ? `${name} takes ${lo} to ${hi}${unit}, so it's ${T[f]}.` : "";
        $m("#mkTbFit").textContent = T.fit;
      } else T[f] = v;
      if (f === "kind") { tbChosen(); T.check = null; T.msg = T.fit = ""; M.dirty = true; return draw(); }
      T.check = null; T.msg = ""; M.dirty = true;   // (8.35: Close and All kinds ask first, as for the other kinds)
      tablesDraw();
    });
    box.addEventListener("change", async e => {
      if (e.target.id !== "mkTbFile" || !e.target.files?.[0]) return;
      try { await photoOpen(e.target.files[0]); M.tb.msg = ""; M.dirty = true; }
      catch (er) { M.tb.msg = errP(couldnt("open the photo", er, "Try another.")); }
      draw();
    });
    const at = e => { const cv = $m("#mkTbPhoto"), r = cv.getBoundingClientRect(), P = M.tb.photo, k = P.full.width / r.width;
      return [Math.max(0, Math.min(P.full.width, (e.clientX - r.left) * k)), Math.max(0, Math.min(P.full.height, (e.clientY - r.top) * k))]; };
    box.addEventListener("pointerdown", e => {
      if (e.target.id !== "mkTbPhoto") return;
      const P = M.tb.photo, p = at(e);
      M.dirty = true;
      if (P.mode.endsWith("_picture")) { P.drag = p; P.boxes[P.mode] = [...p, ...p]; e.target.setPointerCapture?.(e.pointerId); return photoDraw(); }
      const pts = P.marks[P.mode] = (P.marks[P.mode]?.length === 1 ? P.marks[P.mode] : []);
      pts.push(p);
      if (pts.length === 2) { photoSizes(); if (P.mode === "width") P.mode = "depth"; else if (P.mode === "scale") P.mode = "width"; return draw(); }
      photoDraw();
    });
    box.addEventListener("pointermove", e => {
      const P = M.tb?.photo;
      if (!P?.drag || e.target.id !== "mkTbPhoto") return;
      const p = at(e);
      P.boxes[P.mode] = [Math.min(P.drag[0], p[0]), Math.min(P.drag[1], p[1]), Math.max(P.drag[0], p[0]), Math.max(P.drag[1], p[1])];
      photoDraw();
    });
    box.addEventListener("pointerup", e => {
      const P = M.tb?.photo;
      if (!P?.drag) return;
      P.drag = null;
      const r = P.boxes[P.mode];
      if (!r || r[2] - r[0] < 8 || r[3] - r[1] < 8) { delete P.boxes[P.mode]; return photoDraw(); }
      M.tb[P.mode] = photoCrop(r);
      M.tb[P.mode.replace("picture", "finish")] = "photo";
      M.tb.check = null;
      draw();
    });
    box.addEventListener("click", e => {
      const t = e.target.closest("button");
      if (!t || t.disabled) return;
      if (t.dataset.tbMark) { M.tb.photo.mode = t.dataset.tbMark; return draw(); }
      if (t.id === "mkTbCheck") return tablesSend("check");
      if (t.id === "mkTbPut") return tablesSend("put");
    });
  }
  async function tablesSend(what) {
    const T = M.tb;
    if (T.busy) return;
    if (what === "put" && !await askPut(M.hood, T.check)) return;
    T.busy = true; M.putting = what === "put"; T.msg = progHtml(null, what === "put" ? "Making it, checking it and saving it" : "Making it and checking it"); draw();
    const body = {hood: M.hood, kind: T.kind, width: T.width, depth: T.depth, top: T.top, leg: T.leg, base: T.base, price: T.price,
                  top_finish: T.top_finish, frame_finish: T.frame_finish, name: T.name, description: T.desc,
                  ...(T.top_finish === "photo" ? {top_picture: T.top_picture} : {}), ...(T.frame_finish === "photo" ? {frame_picture: T.frame_picture} : {})};
    let got;
    try { got = await api(`/api/studio/tables/${what}`, body); }
    catch (e) { got = {error: couldnt(`${what === "put" ? "put it in the game" : "check it"}`, e)}; }
    M.putting = false;
    if (!M.open || M.kind !== "tables") return;
    T.busy = false; T.msg = got.error ? errP(got.error) : "";
    if (!got.error && what === "check") T.check = got;
    if (!got.error && what === "put") { M.made = null; M.dirty = false; await draftDone(); T.msg = say(`Saved as “${got.file.replace(/\.package$/i, "")}”. Next time the game starts, it's in Buy mode with the game's own.${plainLine(got)} Undo is in Tracker's changes.`); }
    draw(); seeAnswer("#mkTbPut");
  }
  // (plan 269: what a form's Check or Put said, brought into view if it's below the fold)
  function seeAnswer(button) { $m(button)?.closest("p").nextElementSibling?.scrollIntoView({block: "nearest"}); }

  // ---------------------------------------------------------------- (Phase 6 stage 6) decor from a photo
  // The player draws round the thing in their photo. Its shape is either that outline spun round (a vase, a jug, a
  // pot) or, with the optional photo-to-3D model on this PC, the model's reading of the photo, run here on the graphics
  // card. The server brings it to the game's detail (studio/photoshape.py) and makes a copy of the game's Vase
  // Collection wearing the photo (studio/measured.py). The photo stays in the page; only the picture of the thing and
  // its shape are sent. Checked here; Put waits for its test.
  async function loadDecor(draft = null, draftId = null) {
    M.dc = {info: null, err: "", photo: null, outline: [], closed: false, way: "turned", height: 40, turn: 0, detail: 1200, smooth: 1,
            price: 60, name: "", desc: "", grid: null, shape: null, check: null, busy: false, msg: "", spin: 0};
    draw();
    let got;
    try { got = await api(`/api/studio/decor.json?hood=${encodeURIComponent(M.hood)}`); }
    catch (e) { got = {error: couldnt("start", e)}; }
    if (!M.open || M.kind !== "decor") return;
    if (got.error) M.dc.err = got.error;
    else {
      M.dc.info = got;
      M.dc.gpu = await canRunModel();
      if (!M.open || M.kind !== "decor" || !M.dc) return;
      await formDraft(draft, draftId, decorApply);
      if (!M.open || M.kind !== "decor") return;
    }
    draw();
  }
  // (plan 135) the model runs on the graphics card through WebGPU: asked for before 500 MB are offered. False only when the window
  // says no; an answer that never comes leaves it offered, as before.
  async function canRunModel() {
    if (!navigator.gpu) return false;
    try { return await Promise.race([navigator.gpu.requestAdapter().then(a => !!a), new Promise(ok => setTimeout(() => ok(true), 3000))]); } catch { return false; }
  }
  // (the optional model) fetched on the player's click; followed until it's here, then offered as a way to shape
  let modelTimer = 0;
  async function decorModelGet() {
    const D = M.dc;
    let got;
    try { got = await api("/api/studio/decor/model/get", {}); } catch (e) { got = {error: couldnt("start the download", e)}; }
    if (!M.open || M.dc !== D) return;
    if (got.error) { D.info.model.job = {state: "error", error: got.error}; return draw(); }
    D.info.model.job = got.job;
    draw();
    decorModelFollow(D);
  }
  async function decorModelFollow(D) {
    clearTimeout(modelTimer);
    if (D.info.model.job?.state !== "running") return;
    modelTimer = setTimeout(async () => {
      let got;
      try { got = await api(`/api/studio/decor.json?hood=${encodeURIComponent(M.hood)}`); } catch (e) { got = null; }
      if (!M.open || M.dc !== D || !got || got.error) return;
      D.info.model = got.model;
      draw();
      decorModelFollow(D);
    }, 1500);
  }
  function decorForm() {
    const D = M.dc, I = D?.info;
    if (!D || (!I && !D.err)) return `<div class="mk-decor">${progHtml(null, "Starting")}</div>`;
    if (!I) return `<div class="mk-decor">${errP(D.err)}</div>`;
    const P = D.photo, c = D.check, num = (f, label, [lo, hi], step = 1) => `<label class="sc-field"><span>${label}</span><input type="number" data-dc="${f}" min="${lo}" max="${hi}" step="${step}" value="${D[f]}"></label>`;
    const model = I.model.here && D.gpu !== false ? `<option value="model"${D.way === "model" ? " selected" : ""}>From the photo-to-3D model</option>`
      : "";
    return `<div class="mk-decor"><div class="mk-tb-form">`
      + `<p class="hint">A copy of the game's Vase Collection, so Sims treat it the same way, shaped from your photo and wearing it. Your photo stays on this PC.</p>`
      + `<p><label class="btn small mk-file">${P ? "Another photo…" : "Open a photo…"}<input type="file" id="mkDcFile" accept="image/png,image/jpeg,image/webp" hidden></label>`
      + (P ? ` <button type="button" class="btn small" id="mkDcBack" title="Takes back the last click (Backspace)"${D.outline.length ? "" : " disabled"}>Take back a point</button>`
        + ` <button type="button" class="btn small" id="mkDcClear"${D.outline.length ? "" : " disabled"}>Clear the outline</button>` : "") + `</p>`
      + (P ? `<canvas id="mkDcPhoto" tabindex="0" width="${P.view.width}" height="${P.view.height}" aria-label="Your photo, with the outline you draw"></canvas>`
        + `<p class="hint" id="mkDcPhotoSay">${D.closed ? "Outline done. Pick how to shape it below." : D.outline.length < 3 ? "Click round the edge of the thing, then click the first point again to close it."
          : "Keep clicking round its edge; click the first point again to close it."}</p>` : "")
      + `<label class="sc-field"><span>Shape</span><select data-dc="way"><option value="turned"${D.way === "turned" ? " selected" : ""}>Turned from the outline (round things)</option>${model}</select></label>`
      + (D.gpu === false && (I.model.here || I.model.offered) ? `<p class="hint" id="mkDcNoModel">The photo-to-3D model can't run here: this browser or graphics card can't do what it needs. Shapes are turned from the outline.</p>`
        : I.model.here ? "" : !I.model.offered ? say("The photo-to-3D model isn't offered yet, so shapes are turned from the outline.")
        : `<div id="mkDcModelBox">${say(`A photo-to-3D model can shape things that aren't round. It's ${I.model.mb} MB, downloaded once from the tracker's GitHub, and stays on this PC.`)}`
          + `<details class="mk-more"><summary>More about this</summary>${say("The model is TripoSR (Stability AI and Tripo AI, MIT licence), with the DINO picture reader inside it (Apache 2.0), run on your graphics card by ONNX Runtime Web (Microsoft, MIT). It comes from the tracker's own GitHub release models-2.")}</details>`
          + (I.model.job?.state === "running" ? progHtml(Math.round((I.model.job.progress || 0) * 100), "Downloading the photo-to-3D model")
            : `<p><button type="button" class="btn small" id="mkDcModel" title="Downloads the model once, about ${I.model.mb} MB">Get the model</button></p>`)
          + (I.model.job?.state === "error" ? errP(I.model.job.error) : "") + `</div>`)
      + num("height", "Height (cm)", I.height) + num("turn", "Turn (degrees)", [-360, 360], 15) + num("detail", "Detail (triangles)", I.detail, 100) + num("smooth", "Smoothing", [0, 3])
      + `<label class="sc-field"><span>Price (§)</span><input type="number" data-dc="price" min="${I.price[0]}" max="${I.price[1]}" step="1" value="${D.price}"></label>`
      + `<label class="sc-field"><span>Name</span><input type="text" data-dc="name" maxlength="40" value="${esc(D.name)}" placeholder="Painted jug"></label>`
      + `<label class="sc-field"><span>Description</span><input type="text" data-dc="desc" maxlength="200" value="${esc(D.desc)}"></label>`
      + `<p><button type="button" class="btn small" id="mkDcShape" title="Makes its shape from your outline"${D.busy || !D.closed ? " disabled" : ""}>Show the shape</button> `
      + `<button type="button" class="btn small subtle" id="mkDcCheck" title="Makes it and checks it as the game would read it"${D.busy || !D.shape ? " disabled" : ""}>Check only</button> `
      + `<button type="button" class="btn small primary" id="mkDcPut" title="Saves it into Downloads; the game must be closed"${D.busy || !D.shape || !I.tested ? " disabled" : ""}>Put in the game…</button></p>`
      + (I.tested ? "" : say("Made decor is made and checked here, but can't go in the game until it's passed a test in the game itself."))
      + (D.msg || "") + (c ? (c.ok ? say(`Checked: ${c.resources} parts, ${Math.round(c.size / 1024)} KB, ${c.height} cm tall.${plainLine(c)}`) : c.problems.map(errP).join("")) : "")
      + `</div><div class="mk-tb-view"><canvas id="mkDcView" width="320" height="320" aria-label="The shape as the game will have it; drag to turn it"></canvas>`
      + `<p class="hint" id="mkDcSay"></p></div></div>`;
  }
  function decorDraw() {
    const D = M.dc, cv = $m("#mkDcPhoto");
    if (D?.photo && cv) {
      const g = cv.getContext("2d"), k = D.photo.view.width / D.photo.full.width;
      g.drawImage(D.photo.full, 0, 0, cv.width, cv.height);
      if (D.outline.length) {
        // (plan 278: a dark line inside a white one, so it shows on a photo of any colour)
        for (const [colour, more] of [["#ffffff", 2], ["#1d2128", 0]]) {
          g.strokeStyle = g.fillStyle = colour; g.lineWidth = 2 + more; g.beginPath();
          D.outline.forEach(([x, y], i) => i ? g.lineTo(x * k, y * k) : g.moveTo(x * k, y * k));
          if (D.closed) g.closePath();
          g.stroke();
          D.outline.forEach(([x, y], i) => { g.beginPath(); g.arc(x * k, y * k, (i ? 3 : 5) + more / 2, 0, 7); g.fill(); });
        }
      }
    }
    const v = $m("#mkDcView");
    if (!v) return;
    const g = v.getContext("2d"), css = getComputedStyle(M.box), dim = css.getPropertyValue("--muted").trim() || "#888";
    g.clearRect(0, 0, v.width, v.height);
    const S = D?.shape, ox = v.width / 2, oy = v.height - 30;
    g.strokeStyle = dim; g.setLineDash([4, 4]); g.beginPath(); g.moveTo(10, oy); g.lineTo(v.width - 10, oy); g.stroke(); g.setLineDash([]);
    if (!S) { $m("#mkDcSay").textContent = D?.closed ? "Press Show the shape to see it as the game will have it." : ""; return; }
    // (drawn from the front, a little above, turned by dragging; nearer faces drawn last, lit from the front left)
    const a = D.spin * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a), tilt = 0.35, ct = Math.cos(tilt), st = Math.sin(tilt);
    const k = 0.75 * Math.min(v.height / Math.max(1, S.height), v.width / Math.max(1, Math.hypot(...S.across)));   // (pixels a centimetre: it fills the view)
    const P = S.pos.map(([x, y, z]) => { const X = x * ca - y * sa, Y = x * sa + y * ca; return [ox - X * k, oy - (z * ct - Y * st) * k, Y * ct + z * st]; });
    const tri = [];
    for (let i = 0; i < S.faces.length; i += 3) tri.push([S.faces[i], S.faces[i + 1], S.faces[i + 2]]);
    tri.sort((p, q) => (P[p[0]][2] + P[p[1]][2] + P[p[2]][2]) - (P[q[0]][2] + P[q[1]][2] + P[q[2]][2]));
    const [cr, cg, cb] = D.colour || [180, 140, 100];
    for (const [i, j, l] of tri) {
      const A = P[i], B = P[j], C = P[l], n = Math.abs((B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0]));
      const lit = 0.45 + 0.55 * Math.min(1, n / (2 * Math.hypot(B[0] - A[0], B[1] - A[1]) * Math.hypot(C[0] - A[0], C[1] - A[1]) + 1e-9) * 2);
      g.fillStyle = `rgb(${cr * lit | 0},${cg * lit | 0},${cb * lit | 0})`;
      g.beginPath(); g.moveTo(A[0], A[1]); g.lineTo(B[0], B[1]); g.lineTo(C[0], C[1]); g.closePath(); g.fill();
    }
    $m("#mkDcSay").textContent = `${S.height} cm tall, ${S.across[0]} by ${S.across[1]} cm across, ${S.triangles} triangles. Drag to turn it.`;
  }
  // The outline's pieces: the mask (filled at the photo's own size), its box, the picture of the thing (the box
  // squared to 256, outside the outline filled with the thing's own average colour) and the outline turned into a
  // profile: half its width at 24 heights, the widest as 1.
  function decorMask() {
    const D = M.dc, F = D.photo.full, W = F.width, H = F.height, mc = canvasOf(W, H), g = mc.getContext("2d");
    g.beginPath(); D.outline.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.closePath(); g.fillStyle = "#fff"; g.fill();
    const m = g.getImageData(0, 0, W, H).data;
    let x0 = W, y0 = H, x1 = -1, y1 = -1;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (m[4 * (y * W + x) + 3] > 127) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    if (x1 < x0 + 4 || y1 < y0 + 4) return null;
    const inside = (x, y) => m[4 * (y * W + x) + 3] > 127;
    const px = F.getContext("2d").getImageData(0, 0, W, H).data;
    let sr = 0, sg = 0, sb = 0, n = 0;
    for (let y = y0; y <= y1; y += 2) for (let x = x0; x <= x1; x += 2) if (inside(x, y)) { const o = 4 * (y * W + x); sr += px[o]; sg += px[o + 1]; sb += px[o + 2]; n++; }
    const mean = [sr / n, sg / n, sb / n];
    const pic = canvasOf(256, 256), pg = pic.getContext("2d"), out = pg.createImageData(256, 256);
    for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) {
      const sx = Math.min(x1, Math.round(x0 + (x + 0.5) * (x1 - x0 + 1) / 256)), sy = Math.min(y1, Math.round(y0 + (y + 0.5) * (y1 - y0 + 1) / 256)), o = 4 * (y * 256 + x);
      const src = inside(sx, sy) ? px.subarray(4 * (sy * W + sx), 4 * (sy * W + sx) + 3) : mean;
      out.data[o] = src[0]; out.data[o + 1] = src[1]; out.data[o + 2] = src[2]; out.data[o + 3] = 255;
    }
    pg.putImageData(out, 0, 0);
    const profile = [], rows = 24;
    for (let k = 0; k <= rows; k++) {
      const y = Math.round(y1 - k * (y1 - y0) / rows);
      let l = -1, r = -1;
      for (let x = x0; x <= x1; x++) if (inside(x, y)) { if (l < 0) l = x; r = x; }
      if (l >= 0) profile.push([(r - l + 1) / 2, k / rows]);
    }
    const widest = Math.max(...profile.map(p => p[0]));
    return {box: [x0, y0, x1, y1], inside, mean, picture: pic.toDataURL("image/png"), aspect: (2 * widest) / (y1 - y0 + 1),
            profile: profile.map(([r, z]) => [+(r / widest).toFixed(4), +z.toFixed(4)])};
  }
  // (the optional model) the photo cut out by the outline, framed to 0.85 on mid grey at 512, read by TripoSR on the
  // graphics card; its grid of how solid each point is, sampled from its three planes here (bilinear, as PyTorch's
  // grid_sample with align_corners false), the model's front (+x) turned to the game's (+y), as bytes (128 = its
  // surface, density 25, as TripoSR's own meshes are cut).
  const MODEL_N = 64;
  async function decorModel(mask) {
    const url = f => `/api/studio/decor/model?file=${encodeURIComponent(f)}`;
    const ort = await import(url("ort.webgpu.min.mjs"));
    ort.env.wasm.numThreads = 1; ort.env.wasm.proxy = false;
    ort.env.wasm.wasmPaths = {mjs: url("ort-wasm-simd-threaded.asyncify.mjs"), wasm: url("ort-wasm-simd-threaded.asyncify.wasm")};
    const F = M.dc.photo.full, W = F.width, px = F.getContext("2d").getImageData(0, 0, W, F.height).data, [x0, y0, x1, y1] = mask.box;
    const side = Math.max(x1 - x0, y1 - y0) / 0.85, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, x = new Float32Array(3 * 512 * 512);
    for (let y = 0; y < 512; y++) for (let xx = 0; xx < 512; xx++) {
      const sx = Math.round(cx - side / 2 + (xx + 0.5) * side / 512), sy = Math.round(cy - side / 2 + (y + 0.5) * side / 512);
      const on = sx >= 0 && sy >= 0 && sx < W && sy < F.height && mask.inside(sx, sy);
      for (let k = 0; k < 3; k++) x[k * 262144 + y * 512 + xx] = on ? px[4 * (sy * W + sx) + k] / 255 : 0.5;
    }
    const tri = await ort.InferenceSession.create(url("triplane_q8.onnx"), {executionProviders: ["webgpu"],
      externalData: [{path: "triplane_q8.onnx.data", data: url("triplane_q8.onnx.data")}]});
    const o = await tri.run({[tri.inputNames[0]]: new ort.Tensor("float32", x, [1, 3, 512, 512])});
    const plane = await o[tri.outputNames[0]].getData();
    await tri.release?.();
    const dec = await ort.InferenceSession.create(url("decoder.onnx"), {executionProviders: ["wasm"]});
    const N = MODEL_N, C = 40, S = 64, total = N * N * N, grid = new Uint8Array(total), CH = 65536, feat = new Float32Array(CH * 120);
    const samp = (p, u, v, at) => {
      const fx = ((u + 1) * S - 1) / 2, fy = ((v + 1) * S - 1) / 2, ix = Math.floor(fx), iy = Math.floor(fy), ax = fx - ix, ay = fy - iy;
      for (let c = 0; c < C; c++) {
        const b = (p * C + c) * S * S;
        let s = 0;
        const at2 = (i, j, w) => { if (i >= 0 && i < S && j >= 0 && j < S) s += plane[b + j * S + i] * w; };
        at2(ix, iy, (1 - ax) * (1 - ay)); at2(ix + 1, iy, ax * (1 - ay)); at2(ix, iy + 1, (1 - ax) * ay); at2(ix + 1, iy + 1, ax * ay);
        feat[at + c] = s;
      }
    };
    for (let start = 0; start < total; start += CH) {
      const n = Math.min(CH, total - start);
      for (let k = 0; k < n; k++) {
        const i = start + k, gx = (i % N) / (N - 1) * 2 - 1, gy = (((i / N) | 0) % N) / (N - 1) * 2 - 1, gz = ((i / (N * N)) | 0) / (N - 1) * 2 - 1;
        const mx = gy, my = -gx, mz = gz;   // (the game's x is the model's -y, its y the model's x)
        samp(0, mx, my, k * 120); samp(1, mx, mz, k * 120 + 40); samp(2, my, mz, k * 120 + 80);
      }
      const r = await dec.run({[dec.inputNames[0]]: new ort.Tensor("float32", feat.subarray(0, n * 120), [n, 120])});
      const den = await r[dec.outputNames[0]].getData();
      for (let k = 0; k < n; k++) grid[start + k] = Math.max(0, Math.min(255, Math.round(128 * den[k] / 25)));
    }
    await dec.release?.();
    let bin = "";
    for (let i = 0; i < grid.length; i += 8192) bin += String.fromCharCode(...grid.subarray(i, i + 8192));
    return btoa(bin);
  }
  function decorBody() {
    const D = M.dc, b = {way: D.way, height: D.height, turn: D.turn, detail: D.detail, smooth: D.smooth};
    if (D.way === "turned") { b.profile = D.mask.profile; b.width = Math.max(2, Math.min(100, Math.round(D.height * D.mask.aspect))); }
    else { b.grid = D.grid; b.n = MODEL_N; }
    return b;
  }
  async function decorShape() {
    const D = M.dc;
    if (D.busy || !D.closed) return;
    D.mask = D.mask || decorMask();
    if (!D.mask) { D.msg = errP("The outline is too small. Draw round the thing again."); return draw(); }
    D.colour = D.mask.mean;
    D.busy = D.shaping = true; D.again = false; D.check = null;
    D.msg = progHtml(null, D.way === "model" && !D.grid ? "Reading the photo with the photo-to-3D model" : "Making its shape"); draw();
    let got;
    try {
      if (D.way === "model" && !D.grid) D.grid = await decorModel(D.mask);
      got = await api("/api/studio/decor/shape", decorBody());
    } catch (e) { got = {error: couldnt("make its shape", e)}; }
    if (!M.open || M.kind !== "decor") return;
    D.busy = D.shaping = false; D.msg = got.error ? errP(got.error) : ""; D.shape = got.error ? null : got;
    if (D.again && !got.error) { D.again = false; D.shape = null; return decorShape(); }   // (8.37: changed while it was made)
    D.again = false;
    draw();
  }
  async function decorSend(what) {
    const D = M.dc;
    if (D.busy || !D.shape) return;
    if (what === "put" && !await askPut(M.hood, D.check)) return;
    D.busy = true; M.putting = what === "put"; D.msg = progHtml(null, what === "put" ? "Making it, checking it and saving it" : "Making it and checking it"); draw();
    const body = {...decorBody(), hood: M.hood, price: D.price, picture: D.mask.picture, name: D.name, description: D.desc};
    let got;
    try { got = await api(`/api/studio/decor/${what}`, body); }
    catch (e) { got = {error: couldnt(`${what === "put" ? "put it in the game" : "check it"}`, e)}; }
    M.putting = false;
    if (!M.open || M.kind !== "decor") return;
    D.busy = false; D.msg = got.error ? errP(got.error) : "";
    if (!got.error && what === "check") D.check = got;
    if (!got.error && what === "put") { M.made = null; M.dirty = false; await draftDone(); D.msg = say(`Saved as “${got.file.replace(/\.package$/i, "")}”. Next time the game starts, it's in Buy mode with the game's sculptures.${plainLine(got)} Undo is in Tracker's changes.`); }
    draw(); seeAnswer("#mkDcPut");
  }
  async function decorPhoto(file) {
    if (file.size > 30e6) throw new Error("it's over 30 MB");
    const img = await createImageBitmap(file);
    const f = Math.min(1, 1600 / Math.max(img.width, img.height));
    const full = canvasOf(Math.max(1, Math.round(img.width * f)), Math.max(1, Math.round(img.height * f)));
    full.getContext("2d").drawImage(img, 0, 0, full.width, full.height);
    img.close?.();
    const vw = Math.min(480, full.width);
    Object.assign(M.dc, {photo: {full, view: {width: vw, height: Math.max(1, Math.round(full.height * vw / full.width))}}, outline: [], closed: false,
                         mask: null, grid: null, shape: null, check: null, msg: ""});
  }
  function decorBack() {   // (8.35) the last click taken back: the closing one first, then each point
    const D = M.dc;
    if (!D.outline.length) return;
    if (D.closed) D.closed = false; else D.outline.pop();
    Object.assign(D, {mask: null, grid: null, shape: null, check: null, msg: ""});
    draw();
  }
  function decorWire() {
    const box = $m(".mk-decor");
    if (!box || box.dataset.wired) return;
    box.dataset.wired = "1";
    const LIM = {height: () => M.dc.info.height, turn: () => [-360, 360], detail: () => M.dc.info.detail, smooth: () => [0, 3], price: () => M.dc.info.price};
    box.addEventListener("change", async e => {
      const D = M.dc;
      if (e.target.id === "mkDcFile" && e.target.files?.[0]) {
        try { await decorPhoto(e.target.files[0]); M.dirty = true; } catch (er) { D.msg = errP(couldnt("open the photo", er, "Try another.")); }
        return draw();
      }
      const f = e.target.dataset.dc;
      if (!f) return;
      if (LIM[f]) {
        const [lo, hi] = LIM[f](), n = Math.round(Number(e.target.value));
        D[f] = Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : D[f];
        e.target.value = D[f];
      } else D[f] = e.target.value;
      D.check = null; M.dirty = true;   // (8.35)
      if (["way", "height", "turn", "detail", "smooth"].includes(f) && D.shaping) { D.again = true; return draw(); }
      if (["way", "height", "turn", "detail", "smooth"].includes(f) && D.shape) { D.shape = null; return decorShape(); }
      draw();
    });
    let drag = null;
    box.addEventListener("pointerdown", e => {
      const D = M.dc;
      if (e.target.id === "mkDcView") { drag = [e.clientX, D.spin]; e.target.setPointerCapture?.(e.pointerId); return; }
      if (e.target.id !== "mkDcPhoto" || D.closed) return;
      const r = e.target.getBoundingClientRect(), k = D.photo.full.width / r.width, p = [(e.clientX - r.left) * k, (e.clientY - r.top) * k];
      const first = D.outline[0];
      if (first && D.outline.length >= 3 && Math.hypot(p[0] - first[0], p[1] - first[1]) < 10 * k) { D.closed = true; D.mask = null; }
      else { D.outline.push(p); M.dirty = true; }
      draw(); $m("#mkDcPhoto")?.focus();   // (8.35: kept on the photo, for Backspace)
    });
    box.addEventListener("keydown", e => {   // (8.35) Backspace on the photo takes back the last click
      if (e.key !== "Backspace" || e.target.id !== "mkDcPhoto") return;
      e.preventDefault(); decorBack(); $m("#mkDcPhoto")?.focus();
    });
    box.addEventListener("pointermove", e => { if (drag && e.target.id === "mkDcView") { M.dc.spin = drag[1] + (e.clientX - drag[0]); decorDraw(); } });
    box.addEventListener("pointerup", () => { drag = null; });
    box.addEventListener("click", e => {
      const t = e.target.closest("button");
      if (!t || t.disabled) return;
      const D = M.dc;
      if (t.id === "mkDcClear") { Object.assign(D, {outline: [], closed: false, mask: null, grid: null, shape: null, check: null, msg: ""}); return draw(); }
      if (t.id === "mkDcBack") return decorBack();
      if (t.id === "mkDcShape") return decorShape();
      if (t.id === "mkDcModel") return decorModelGet();
      if (t.id === "mkDcCheck") return decorSend("check");
      if (t.id === "mkDcPut") return decorSend("put");
    });
  }

  // ---------------------------------------------------------------- (8.37, item 26) drafts
  // What's being made is kept as it's made (<data>/studio/drafts, studio_server.MakerDrafts), so closing the window,
  // All kinds or the tracker loses nothing: Carry on, on the start screen, opens it again. A draft never goes into the
  // game itself (Put in the game makes it again from the game's files).
  const DRAFTABLE = new Set(["pets", "hair", "clothes", "furniture", "makeup", "eyes", "accessories", "skins", "walls", "hairstyles"]);
  // (8.44) tables and decor: their form, what's marked on the photo, and the photo
  const FORMS = {tables: () => M.tb, decor: () => M.dc};
  const FORM_KEYS = {tables: ["kind", "width", "depth", "top", "leg", "base", "price", "top_finish", "frame_finish", "desc"],
                     decor: ["way", "height", "turn", "detail", "smooth", "price", "desc", "outline", "closed"]};
  const form = () => { const F = FORMS[M.kind]?.(); return F?.info ? F : null; };
  const draftable = () => DRAFTABLE.has(M.kind) && !!(M.item && M.plan) || !!form();
  const formState = F => Object.fromEntries(FORM_KEYS[M.kind].map(k => [k, F[k]]));
  const formSig = F => JSON.stringify([F.name, formState(F), F.photo?.full && (F.photo.no ||= ++photoNo), F.photo?.marks, F.photo?.boxes, F.photo?.known]);
  let photoNo = 0;
  function formOut(pictures) {
    const F = form(), P = F.photo;
    return {kind: M.kind, only: "", item: {key: M.kind === "tables" ? F.kind : "decor"}, name: F.name.slice(0, 200), title: KINDS.find(k => k.key === M.kind).title,
      state: {...formState(F), photo: pictures && P ? picData(P.full) : null,
              ...(M.kind === "tables" ? {marks: P?.marks || {}, boxes: P?.boxes || {}, mode: P?.mode || "scale", known: P?.known || 100,
                                         top_picture: F.top_picture || null, frame_picture: F.frame_picture || null} : {})}};
  }
  // The form as it opens is where a draft starts from; with one to carry on, its values are put in first
  async function formDraft(draft, id, apply) {
    if (draft) {
      const F = form(), st = draft.state;
      F.name = draft.name || "";
      try { await apply(F, st); } catch (e) { F.msg = errP(couldnt("open all of the draft", e)); }
    }
    M.draftId = id; M.draftSig = draftSig(); M.dirty = false;
  }
  const draftPhoto = async (st, open) => { if (st.photo) await open(dataBlob(st.photo)); };
  const within = (v, [lo, hi], was) => Number.isFinite(v) ? Math.max(lo, Math.min(hi, v)) : was;
  async function tablesApply(T, st) {
    const I = T.info, pts = o => Object.fromEntries(Object.entries(o || {}).filter(([, v]) => Array.isArray(v)));
    await draftPhoto(st, photoOpen);
    if (I.kinds.some(k => k.key === st.kind)) T.kind = st.kind;
    tbChosen();
    if (Object.hasOwn(tbKind().bases || TB_BASES, st.base)) T.base = st.base;
    for (const [f] of TB_FIELDS) T[f] = within(st[f], tbLimits(f), T[f]);
    T.price = within(st.price, I.price, T.price);
    if (typeof st.desc === "string") T.desc = st.desc;
    if (T.photo) Object.assign(T.photo, {marks: pts(st.marks), boxes: pts(st.boxes), known: within(st.known, [1, 1000], 100), mode: typeof st.mode === "string" ? st.mode : "scale"});
    for (const f of ["top", "frame"]) {
      if (typeof st[f + "_picture"] === "string") T[f + "_picture"] = st[f + "_picture"];
      if (st[f + "_finish"] === "photo" ? T[f + "_picture"] : I.finishes.some(x => x[0] === st[f + "_finish"])) T[f + "_finish"] = st[f + "_finish"];
    }
  }
  async function decorApply(D, st) {
    await draftPhoto(st, decorPhoto);
    const I = D.info;
    for (const [f, lim] of [["height", I.height], ["turn", [-360, 360]], ["detail", I.detail], ["smooth", [0, 3]], ["price", I.price]]) D[f] = within(st[f], lim, D[f]);
    if (typeof st.desc === "string") D.desc = st.desc;
    D.way = st.way === "model" && I.model.here && D.gpu !== false ? "model" : "turned";
    if (D.photo && Array.isArray(st.outline)) { D.outline = st.outline.filter(p => Array.isArray(p) && p.length === 2); D.closed = !!st.closed && D.outline.length > 2; }
    if (!st.photo && st.outline?.length) D.msg = say("The photo wasn't kept with this draft: open it again and draw round the thing.");
  }
  const draftSig = () => form() ? formSig(form()) : draftable() ? `${M.item.key}|${M.ver || 0}|${M.name}|${M.desc}|${M.cost}|${M.small}|${M.genetic}` : "";
  let draftT = 0, draftRun = null, draftSaid = false;
  // (8.44) a kept picture's data address as a file. Not fetch(): the page's own security rules refuse it for data
  // addresses, so from 8.37 a draft's photo and painting never came back.
  function dataBlob(url) {
    const [head, body] = url.split(","), bin = atob(body), out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return new Blob([out], {type: head.slice(5).split(";")[0]});
  }
  function picData(src) {   // (a picture as PNG where it's see-through anywhere, else a smaller JPEG)
    const cv = canvasOf(src.width, src.height), g = cv.getContext("2d");
    g.drawImage(src, 0, 0);
    const d = g.getImageData(0, 0, cv.width, cv.height).data;
    for (let i = 3; i < d.length; i += 4) if (d[i] < 255) return cv.toDataURL("image/png");
    return cv.toDataURL("image/jpeg", 0.9);
  }
  function draftOut(pictures = true) {
    if (form()) return formOut(pictures);
    const it = M.item, str = v => typeof v === "string" ? v.slice(0, 200) : "";
    return {kind: M.kind, only: M.only || "", item: {key: str(it.key), label: str(it.label), who: str(it.who), what: str(it.what), ...(it.sim ? {sim: str(it.sim)} : {})},
      name: str(M.name), title: str(KINDS.find(k => k.key === (M.only || M.kind))?.title),
      state: {recipes: JSON.parse(snap()), at: M.at, age: M.age, sex: M.sex, desc: str(M.desc), cost: M.cost, small: !!M.small, genetic: M.genetic,
              sizes: M.plan?.textures?.map(t => t.size?.slice() || null),
              pics: M.recipes.map(r => ({img: pictures && r.picture?.img ? picData(r.picture.img.full || r.picture.img) : null,
                                         paint: r.paint ? r.paint.toDataURL("image/png") : null}))}};
  }
  // Keep it now (soon: after 2 s of no changes). Says once if it can't be kept; true when it's kept.
  async function keepDraft() {
    clearTimeout(draftT); draftT = 0;
    if (!draftable()) return true;
    const sig = draftSig();
    if (sig === M.draftSig) return true;
    if (draftRun) await draftRun.catch(() => {});
    draftRun = (async () => {
      let got;
      try { got = await api("/api/studio/make/draft/keep", {draft: draftOut(true), id: M.draftId || null}); }
      catch (e) {   // (too big with its pictures: kept without them, and said)
        got = await api("/api/studio/make/draft/keep", {draft: draftOut(false), id: M.draftId || null});
        if (!draftSaid) { draftSaid = true; toast("Your draft is kept without its pictures: they're too big to keep. Add them again when you carry on.", false, 9000); }
      }
      M.draftId = got.id; M.draftSig = sig; M.drafts = null;
    })();
    try { await draftRun; return true; }
    catch (e) { if (!draftSaid) { draftSaid = true; toast(`Couldn't keep a draft: ${stopped(why(e))} What you've made is only on this screen. Try again.`, true); } return false; }
    finally { draftRun = null; }
  }
  const draftSoon = () => { clearTimeout(draftT); if (draftable() && draftSig() !== M.draftSig) draftT = setTimeout(keepDraft, 2000); };
  const draftTick = () => { if (M.open && !draftT && draftable() && draftSig() !== M.draftSig) draftSoon(); };
  async function draftDone() {   // (in the game: the draft isn't needed any more)
    const id = M.draftId;
    M.draftId = null; M.draftSig = draftSig(); clearTimeout(draftT); draftT = 0; M.drafts = null;
    if (id) await api("/api/studio/make/draft/forget", {id}).catch(() => {});
  }
  async function loadDrafts() {
    try { M.drafts = (await api("/api/studio/make/drafts.json")).drafts || []; M.draftsErr = ""; }
    catch (e) { M.drafts = []; M.draftsErr = couldnt("list your drafts", e); }
  }
  function draftsList() {
    if (!M.drafts?.length && !M.draftsErr) return "";
    return `<h3 class="mk-h">Carry on</h3>${M.draftsErr ? errP(M.draftsErr) : ""}<ul class="sc-songs mk-drafts">${(M.drafts || []).map(d => d.error ? `<li><span class="hint">${esc(d.error)}</span> <button type="button" class="btn small" data-mk-draftdel="${d.id}">Delete</button></li>`
      : `<li><b>${esc(d.name || "Untitled")}</b> <span class="hint">${esc(d.title)} · ${esc(vDate(d.saved))}</span>`
        + ` <button type="button" class="btn small primary" data-mk-draft="${d.id}">Carry on</button> <button type="button" class="btn small" data-mk-draftdel="${d.id}" title="Deletes this draft; you can undo it">Delete</button></li>`).join("")}</ul>`;
  }
  async function draftOpen(id) {
    if (M.busy) return;
    let got;
    try { got = await api("/api/studio/make/draft", {id}); }
    catch (e) { M.msg = errP(couldnt("open the draft", e)); return draw(); }
    const d = got.draft;
    if (FORMS[d.kind]) { M.kind = d.kind; M.only = ""; M.item = null; M.plan = null; return d.kind === "tables" ? loadTables(d, id) : loadDecor(d, id); }
    M.kind = d.kind; M.only = d.only || ""; M.from = "game"; M.preset = null;
    await choose(d.item, {...d.state, name: d.name}, id);
  }
  async function draftApply(st) {   // (the draft's recipes, pictures and painting on the item just opened)
    const n = Math.min(M.recipes.length, (st.recipes || []).length);
    for (let k = 0; k < n; k++) {
      const r = Object.assign(fresh(), st.recipes[k] || {}), pic = st.pics?.[k] || {};
      r.paint = null;
      if (r.picture) {
        r.picture.img = null;
        try { if (pic.img) r.picture.img = await picture(dataBlob(pic.img)); } catch { r.picture.img = null; }
        if (!r.picture.img) r.picture = null;
      }
      if (pic.paint) {
        try {
          const bm = await createImageBitmap(dataBlob(pic.paint));
          r.paint = canvasOf(bm.width, bm.height); r.paint.getContext("2d").drawImage(bm, 0, 0); bm.close?.();
        } catch { r.paint = null; }
      }
      M.recipes[k] = r;
    }
    if (Array.isArray(st.sizes) && M.plan) M.plan.textures.forEach((t, k) => { if (Array.isArray(st.sizes[k])) t.size = st.sizes[k].slice(0, 2); });
    M.at = Math.max(0, Math.min(M.recipes.length - 1, +st.at || 0));
    if ((M.plan.ages || []).includes(st.age)) M.age = st.age;
    if (st.sex === "f" || st.sex === "m") M.sex = st.sex;
    if (typeof st.desc === "string") M.desc = st.desc;
    if (Number.isFinite(st.cost)) M.cost = st.cost;
    M.small = st.small !== false;
    if (typeof st.genetic === "string") M.genetic = st.genetic;
  }

  // ---------------------------------------------------------------- open and close
  async function open(opts = {}) {
    if (M.open) await close(true);
    M.open = true; M.hood = opts.hood || (typeof current !== "undefined" ? current : "") || ""; M.preset = opts.start || null; M.onMade = opts.onMade || null; M.onMadeKey = opts.start?.key || null; M.made = null; M.msg = "";
    M.kind = ""; M.only = ""; M.item = null; M.plan = null; M.photo = null; M.paintOn = false; M.undo = []; M.redo = []; M.dirty = false; M.err = ""; M.putting = false;
    M.near = opts.near?.length ? {who: opts.near, at: 0, got: {}, pct: null} : null;
    M.returnTo = document.activeElement;
    M.box = shell();
    wire(M.box);
    draw();
    M.box.querySelector("#mkClose").focus();
    addEventListener("resize", onResize);
    document.addEventListener("keydown", outsideKeys, true);
    M.drafts = null; M.draftId = null; M.draftSig = ""; draftSaid = false;
    clearInterval(M.draftTick); M.draftTick = setInterval(draftTick, 1500);
    if (opts.start?.kind && opts.start.key) {   // (from Scene: a photo Sim's hairstyle or clothes, in the photo's colour)
      M.kind = opts.start.kind; M.from = "scene";
      return choose({key: opts.start.key, label: opts.start.label || "The chosen part", who: "", file: "", what: opts.start.kind, colour: opts.start.colour});
    }
    const ko = opts.kind && KINDS.find(k => k.key === opts.kind && !k.scene && k.status !== "later");
    if (ko?.key === "tables") { M.kind = "tables"; return loadTables(); }
    if (ko?.key === "decor") { M.kind = "decor"; return loadDecor(); }
    if (ko) { M.kind = ko.as || ko.key; M.only = ko.as ? ko.key : ""; M.from = "game"; draw(); return loadItems(); }
    loadWorn();
    await Promise.all([loadMade(), loadDrafts()]);
    if (M.open && !M.kind) draw();
  }
  // Before leaving what's being made: kept as a draft; if it can't be, asked (the tracker's own box)
  async function leaveDraft() {
    if (M.asking) return false;   // (a question already open: one at a time)
    M.asking = true;
    try { return await leaveAsk(); } finally { M.asking = false; }
  }
  async function leaveAsk() {
    if (draftable()) {
      if (await keepDraft()) return true;
      return !!await window.ask({title: "Leave without keeping it?", html: "<p>A draft couldn't be kept, so what you've made here is only on this screen.</p>", ok: "Leave anyway", no: "Stay", danger: true});
    }
    if (!M.dirty) return true;
    return !!await window.ask({title: "Leave without putting it in the game?", html: "<p>What you've made here will be lost.</p>", ok: "Leave anyway", no: "Stay", danger: true});
  }
  async function draftDelete(id) {
    try { await api("/api/studio/make/draft/forget", {id}); }
    catch (e) { return toast(couldnt("delete the draft", e), true); }
    M.drafts = (M.drafts || []).filter(x => x.id !== id); draw();
    toast("Draft deleted", false, 8000, {action: {label: "Undo", run: async () => {
      try { await api("/api/studio/make/draft/unforget", {id}); } catch (e) { return toast(couldnt("put it back", e), true); }
      await loadDrafts(); if (M.open && !M.kind) draw();
    }}});
  }
  let resizeT = 0;
  const onResize = () => { clearTimeout(resizeT); resizeT = setTimeout(() => { if (M.open && M.stage) { makeView(); if (M.pics) show(M.pics); } }, 200); };
  async function close(quiet) {
    if (!M.open || M.putting && !quiet) return;   // (8.35: not while it goes in)
    if (M.leaving) return;
    M.leaving = true;
    const go = quiet ? await keepDraft().catch(() => false) || true : await leaveDraft();   // (8.37, item 26: kept as a draft, not lost)
    M.leaving = false;
    if (!go || !M.open) return;
    M.open = false; stopTurn(); clearTimeout(lookT); clearInterval(M.draftTick);
    M.view?.close?.(); M.view = null; M.stage = null;
    for (const id of [...F3D_TEX.keys()]) if (/^mk\d+-/.test(id)) F3D_TEX.delete(id);
    removeEventListener("resize", onResize);
    document.removeEventListener("keydown", outsideKeys, true);
    M.box?.remove(); M.box = null;
    if (M.returnTo?.isConnected) M.returnTo.focus();
  }
  // (audit of 8.47, item 5) for leaving.js: what closing now would lose, and whether a draft is still to be kept
  const unsaved = () => !M.open ? [] : M.putting ? ["What's being put in the game right now"] : M.dirty && !draftable() ? ["What you're making in Make for the game"] : [];
  const waiting = () => M.open && draftable() && draftSig() !== M.draftSig;
  window.StudioMaker = {open, close, unsaved, waiting, keepDraft, get state() { return M; }, makeView, recipeOut, tablePhoto: async f => { await photoOpen(f); draw(); }, decorPhoto: async f => { await decorPhoto(f); draw(); }, KINDS, layerOf, drawPattern, remap, colourAt, fresh, putWaiting, checksTab, replacedLine, cards, itemCard};
})();
