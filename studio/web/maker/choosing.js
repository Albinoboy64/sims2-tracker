  // ---------------------------------------------------------------- Make for the game's first screen and what to start from
  // A part of maker.js: the kinds of thing to make, what a chosen Sim wears, what's been made (You've made), and the list to
  // start from, with its pictures and filters.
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
      + (all.length ? all.map(k => `<h4>${k.title}</h4><ul class="sc-songs mk-made">${M.made[k.key].map((r, i) => `<li>${k.key === "recolours" ? `<img class="mk-pic" data-mk-madepic="${esc(r.file)}" alt="" width="40" height="40"${M.madePics.get(r.file) ? ` src="${M.madePics.get(r.file)}"` : ""}>` : ""}<span class="mk-madename">${esc(cap(k.name(r).replace(/^the /, "")))}`
          + `${r.made ? ` <span class="hint">${esc(when(r.made))}</span>` : ""}${r.state === "saved" ? "" : ` <span class="hint">(not saved properly: Undo takes it out)</span>`}`
          + `${r.old ? ` <span class="hint">(can't be clicked on in the game: make it again)</span>` : ""}`   // (8.47: tables and decor made before it)
          + (k.key === "recolours" && r.noshare ? ` <span class="hint">(can't be shared: ${r.noshare === "moving" ? "a moving painting's pictures aren't kept" : r.noshare === "photohair" ? "hair from a photo stays on this PC" : r.noshare === "sizes" ? "furniture from sizes or a photo stays on this PC" : r.noshare === "skin" ? "a skin tone stays on this PC" : r.noshare === "shape" ? "a new shape stays on this PC" : "make it again first"})</span>` : "")   // (plan 321)
          + `</span>`
          + (r.again && r.state === "saved" ? ` <button type="button" class="btn small" data-mk-again="${i}" title="Opens it as you made it, to change"${M.busy ? " disabled" : ""}>Change it again…</button>` : "")   // (E14)
          + (k.key === "recolours" && !r.noshare ? ` <button type="button" class="btn small" data-mk-share="${i}" title="One file to send to a friend with the tracker">Share</button>` : "")
          + ((k.key === "recolours" && r.pack || k.key === "sims") && r.state === "saved" ? ` <button type="button" class="btn small" data-mk-pack="${k.key}:${i}" title="The game's own file, for a friend without the tracker"${M.busy ? " disabled" : ""}>Sims2Pack</button>` : "")
          + ` <button type="button" class="btn small" data-mk-out="${k.key}:${i}" title="Takes it out of the game and keeps a copy"${M.busy ? " disabled" : ""}>Undo</button></li>`).join("")}</ul>`).join("")
        : say("Nothing yet. What you put in the game is listed here."))
      + (all.length ? `<p class="hint">Tracker's changes lists everything the tracker has done to the game, with Undo. <button type="button" class="btn small" data-studio-changes>Tracker's changes</button></p>` : "")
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
      + `<p><button type="button" class="btn small" id="mkOpenShared" title="Made items, scenes or made Sims a friend shared">Open a shared file…</button></p>`;
  }
  async function loadMade() {
    M.madeErr = [];
    const got = {};
    await Promise.all(MADE.map(async k => {
      try {
        const r = await api(`${k.list}?hood=${encodeURIComponent(M.hood)}`);
        got[k.key] = (r[k.key] || []).slice().reverse();   // (the newest first)
        if (r.error) M.madeErr.push(r.error);
      } catch (e) { got[k.key] = []; M.madeErr.push(couldnt(`list ${k.title.toLowerCase()}`, e)); }
    }));
    M.made = got;
    try { M.shared = (await api("/api/studio/share/made")).items || []; } catch (e) { M.shared = []; M.madeErr.push(couldnt("list the made items from shared files", e)); }
  }

  // (Start from: the game's own, Downloads', a photo Sim's in Scene, or the game's with a photo's colours)
  function picker() {
    const tabs = M.kind === "hairstyles" ? [["scene", "A made Sim"]]   // (group 4: made to a photo Sim's own photos)
      : [["game", "The game"], ...(!overlay() && !laidFlat() && !M.only ? [["downloads", "Downloads"]] : []), ...(M.kind === "hair" || M.kind === "clothes" ? [["scene", "A Sim in Scene"]] : M.kind === "skins" ? [["scene", "A made Sim"]] : []), ["photo", "A photo"]];
    const list = (M.items || []).filter(x => M.from === "downloads" ? x.file : M.from === "scene" ? true : !x.file || M.from === "photo");
    return `<div class="mk-pick"><h3 class="mk-h">Start from</h3><div class="mk-seg" role="tablist">${tabs.map(([k, w]) => `<button type="button" role="tab" class="chip-btn${M.from === k ? " on" : ""}" aria-selected="${M.from === k}" data-mk-from="${k}">${w}</button>`).join("")}</div>`
      + (M.from === "photo" ? `<div class="mk-photo">${photoTool()}<p class="hint">Click the photo to take a colour from it, then choose what to colour.</p><div aria-live="polite">${M.msg}</div></div>` : "")
      + (M.from === "scene" ? "" : `<label class="sc-field mk-find"><span>Find</span><input type="search" id="mkFind" value="${esc(M.find)}" placeholder="${M.only === "paintings" ? "Poster, tapestry, canvas…" : M.only === "outdoors" ? "Slate, picket, grass…" : M.kind === "furniture" ? "Sofa, bed, chair…" : M.kind === "walls" ? "Wallpaper, carpet, wood…" : M.kind === "makeup" ? "Lipstick, brows, red…" : M.kind === "eyes" ? "Green, brown, blue…" : M.kind === "accessories" ? "Glasses, earring, gold…" : M.kind === "skins" ? "Light, dark…" : "Name or colour"}" autocomplete="off"></label>`)
      + (M.from === "scene" ? "" : filters())
      + (M.err ? errP(M.err) : "")
      + (M.items === null ? progHtml(null, "Reading the game's list") : list.length
        ? `<ul class="mk-items">${cards(list).map(itemCard).join("")}</ul>`
          + (M.total > list.length && M.from !== "scene" ? say(`Showing ${list.length} of ${M.total}. Type to find others.`) : "")
        : say(M.from === "downloads" ? "Nothing from Downloads matches." : M.from === "scene" ? (M.kind === "hairstyles" ? "No made Sim has their photo's hair outline kept yet. In Sim maker, press Change… on one made from a photo and press Find the closest to the photo; a turned photo gives the side too." : M.kind === "skins" ? "No made Sim has a skin colour read from their photo yet. Make one in Sim maker." : "No made Sim has a hairstyle or clothes chosen yet. Make one in Sim maker.") : "Nothing matches."))
      + `</div>`;
  }
  // (8.37, item 47) one card an item, its ages inside it, a picture where the game has one, and Age and Kind filters
  const AGE_WORDS = {toddler: "Toddler", child: "Child", teen: "Teen", adult: "Adult", elder: "Elder"};
  function filters() {
    const ages = M.ages || [], whats = M.whats || [];
    if (!ages.length && !whats.length) return "";
    return `<div class="mk-filters">`
      + (ages.length ? `<label class="sc-field"><span>Age</span><select id="mkAgeFilter"><option value="">Any age</option>${ages.map(a => `<option value="${a}"${M.fAge === a ? " selected" : ""}>${AGE_WORDS[a] || esc(a)}</option>`).join("")}</select></label>` : "")
      + (whats.length && M.kind === "furniture" ? `<div class="mk-groups" role="group" aria-label="Kind">${["", ...whats].map(w => `<button type="button" class="chip-btn${M.fWhat === w ? " on" : ""}" aria-pressed="${M.fWhat === w}" data-mk-group="${esc(w)}">`   // (E13: Buy and Build mode's groups, in the Lot maker's colours)
          + `${w ? `<span class="mk-dot" style="background:${Studio.THING_COLOURS[w] || Studio.THING_COLOURS.Other}" aria-hidden="true"></span>` : ""}${esc(w || "Everything")}</button>`).join("")}</div>`
        : whats.length ? `<label class="sc-field"><span>Kind</span><select id="mkWhatFilter"><option value="">Any kind</option>${whats.map(w => `<option value="${esc(w)}"${M.fWhat === w ? " selected" : ""}>${esc(w[0].toUpperCase() + w.slice(1))}</option>`).join("")}</select></label>` : "")
      + `</div>`;
  }
  function cards(list) {   // ([{first, at, ages: [{age, at, key}]}]: items the same but for their age, together)
    const out = [], by = new Map();
    list.forEach((x, i) => {
      const k = x.age ? [x.label, x.for, x.file, x.what].join("|") : null;
      let c = k && by.get(k);
      if (!c) { c = {first: x, at: i, ages: []}; out.push(c); if (k) by.set(k, c); }
      if (x.age) c.ages.push({age: x.age, at: i, key: x.key, young: x.age === "adult" && /^(casie_)?y[mfu]/.test(x.name || "")});
    });
    for (const c of out) {
      // (2392: two for the same age: a young adult's own is called that, and any other is numbered)
      const seen = {}, two = c.ages.filter(a => a.age === "adult").length > 1;
      for (const a of c.ages) { const w = two && a.young ? "Young adult" : AGE_WORDS[a.age] || a.age, n = seen[w] = (seen[w] || 0) + 1; a.said = n > 1 ? `${w} ${n}` : w; }
      c.ages.sort((a, b) => Object.keys(AGE_WORDS).indexOf(a.age) - Object.keys(AGE_WORDS).indexOf(b.age));
      const adult = c.ages.find(a => a.age === "adult" && a.said === "Adult") || c.ages.find(a => a.age === "adult") || c.ages[0];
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
    return `<li class="mk-card${pic ? " with-pic" : ""}${M.kind === "furniture" ? " piece" : ""}"><button type="button" class="mk-item" data-mk-item="${esc(x.key)}" data-mk-pick="${c.at}">${pic}<b>${esc(x.label)}</b>`
      + `<small>${esc([x.cost ? `§${x.cost.toLocaleString("en-GB")}` : "", who, x.what !== "hair" && x.what !== "furniture" && x.what !== "painting" ? x.what : "", x.file ? "Downloads: " + x.file : ""].filter(Boolean).join(" · "))}</small></button>`
      + (many ? `<span class="mk-ages" role="group" aria-label="Ages">${c.ages.map(a => `<button type="button" class="chip-btn" data-mk-item="${esc(a.key)}" data-mk-pick="${a.at}" title="Start from the ${esc(a.said.toLowerCase())} one">${esc(a.said)}</button>`).join("")}</span>` : "")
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
  // (E14) You've made: each thing's picture, asked for once it's in view
  let madeSeen = null;
  function madePicsShow() {
    madeSeen?.disconnect();
    const imgs = [...(M.box?.querySelectorAll("img[data-mk-madepic]:not([src])") || [])].filter(i => !M.madePics.has(i.dataset.mkMadepic));
    if (!imgs.length || typeof IntersectionObserver !== "function") return;
    const queue = [];
    let running = 0;
    const next = () => {
      while (running < 3 && queue.length) {
        const img = queue.shift(), file = img.dataset.mkMadepic;
        running++;
        api(`/api/studio/made/pic.json?hood=${encodeURIComponent(M.hood)}&file=${encodeURIComponent(file)}`)
          .then(r => { M.madePics.set(file, r.png || ""); if (r.png && img.isConnected) img.src = r.png; })
          .catch(() => {}).finally(() => { running--; next(); });
      }
    };
    madeSeen = new IntersectionObserver(es => { for (const e of es) if (e.isIntersecting) { madeSeen.unobserve(e.target); queue.push(e.target); } next(); }, {root: null, rootMargin: "200px"});
    imgs.forEach(i => madeSeen.observe(i));
  }
  // What's just gone into the game, kept as it was on screen with a small picture, for Change it again. Never fatal: without
  // it the thing is opened from its recipe.
  function madePicture() {
    const cv = $m("#mkAccFlat") || (M.kind === "tables" ? $m("#mkTb3d") : M.kind === "decor" ? $m("#mkDcView") : $m("#mkCv"));
    if (!cv?.width || !cv.height) return "";
    if (cv.id === "mkCv") paint3d();   // (a 3D canvas can only be read in the same moment it's drawn)
    const side = Math.min(cv.width, cv.height), out = canvasOf(96, 96), k = cv.id === "mkAccFlat" ? 96 / Math.max(cv.width, cv.height) : 96 / (side * (cv.id === "mkCv" ? 0.72 : 1));   // (the view has room round the thing)
    const w = cv.width * k, h = cv.height * k;
    out.getContext("2d").drawImage(cv, (96 - w) / 2, (96 - h) / 2, w, h);
    return out.toDataURL("image/png");
  }
  async function keepMade(file) {
    let pic = "";
    M.madePics.delete(file);
    try { pic = madePicture(); } catch { /* no picture: its file's own is shown */ }
    const send = pictures => api("/api/studio/made/again", {hood: M.hood, file, pic, draft: draftOut(pictures), ...(M.again ? {from: M.again.file} : {})});   // (1453: from what, for Undo)
    try { await send(true); } catch { try { await send(false); } catch (e) { console.warn("kept to change again:", e); } }
  }
  async function changeAgain(r) {
    if (M.busy) return;
    let got;
    try { got = await api(`/api/studio/made/again.json?hood=${encodeURIComponent(M.hood)}&file=${encodeURIComponent(r.file)}`); }
    catch (e) { got = {error: couldnt("open it again", e)}; }
    if (got.error) { M.msg = errP(got.error); return draw(); }
    await openDraft(got.draft, null);
    if (M.open && (M.item || form())) { M.again = {file: r.file, name: (r.what || r.file)}; draw(); }
  }
  // Undo in its own row, and (after Change it again) the one the new one takes the place of
  async function takeOut(k, r) {
    if (M.busy) return;
    if (!await window.ask({title: "Take it out of the game?", ok: "Take it out", html: `<p><b>${esc(cap(k.name(r)))}.</b> A copy is kept, so you can put it back.</p>`})) return;
    M.busy = true; draw();
    const it = {file: r.file, ...(k.place ? {place: k.place} : {}), ...(r.station ? {station: r.station} : {})};
    try {
      const got = await madeUndo(k.undo, {hood: M.hood, file: r.file, ...(r.station ? {station: r.station} : {})});
      if (got && M.again?.file === r.file) { M.again = null; for (const x of [M, M.tb, M.dc].filter(Boolean)) x.msg = (x.msg || "").replace(/<p class="mk-oldone">.*?<\/p>/s, ""); }   // (the message under Save no longer says it's in the game)
      if (got) madeUndoneToast(got, M.hood, it);
    } catch (e) { toast(couldnt("undo it", e), true); }
    M.busy = false;
    if (M.open && !M.item && !form()) await loadMade(); else M.made = null;
    if (M.open) draw();
  }
  addEventListener("made-put-back", async () => { M.made = null; if (M.open && !M.item && !form()) { await loadMade(); draw(); } });
  const oldOne = () => M.again ? `<p class="mk-oldone">The one you started from is still in the game too. <button type="button" class="btn small" id="mkOldOut" title="Takes the one you changed out of the game">Take the old one out</button></p>` : "";
