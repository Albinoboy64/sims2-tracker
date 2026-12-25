  // ---------------------------------------------------------------- choosing walls and floors (8.37, item 42)
  // (8.61: over the plan, where there's room for it, and for Things too, plan 267 and 268.)
  // A part of lotmaker.js. The Walls and Floor lists stay (they're what a screen reader and the keyboard use); beside
  // each, Choose… opens a picker with Find, the game's own groups (wallpaper, paint, panelling, tile, brick…) and a
  // small picture of each, asked for only as it scrolls into view.
  const GROUP_WORDS = {made: "Made by you", wallpaper: "Wallpaper", paint: "Paint", paneling: "Panelling", poured: "Poured", siding: "Siding", brick: "Brick",
                       tile: "Tile", masonry: "Masonry", carpet: "Carpet", stone: "Stone", lino: "Lino", wood: "Wood", other: "Other"};
  const PK = {for: "", find: "", group: "", pics: new Map(), seen: null};
  const PICKS = {wall: {of: "walls", list: "#lmWall", eg: "Stripes, brick, blue…"}, floor: {of: "a floor", list: "#lmFloor", eg: "Oak, marble, carpet…"}, thing: {of: "a thing", list: "#lmThing", eg: "Sofa, lamp, bath…"}};
  // The rows to choose from, each {guid, name, what, cost, group}: a thing's are the Thing list's, in its order, by key
  const pickRows = () => PK.for === "thing" ? (L.offer ? thingGroups().flatMap(([n, rows]) => rows.map(r => ({guid: r.key, name: r.name, what: r.what || "", cost: r.cost, group: n}))) : [])
    : PK.for === "wall" ? L.walls : L.floors;
  const pickBtn = what => `<button type="button" class="btn small" data-lm-pick="${what}" title="Find one by name, group or picture">Choose…</button>`;
  const PICK_MOST = 500;
  // (719) porch steps are built here, so the game has no picture of them
  PK.pics.set("steps", "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 44 44"><path d="M6 36h32V12H28v8h-8v8h-8v8z" fill="#b9ad97" stroke="#6b6354" stroke-width="1.5"/></svg>`));
  function pickerHtml() {
    const rows = pickRows(), now = {wall: L.wall, floor: L.floor, thing: L.thingKey}[PK.for], P = PICKS[PK.for];
    const groups = [...new Set(rows.map(r => r.group).filter(Boolean))];
    const words = PK.find.toLowerCase().split(/\s+/).filter(Boolean), hit = r => { const t = `${r.name} ${r.what || ""}`.toLowerCase(); return words.every(w => t.includes(w)); };   // (718: the words in any order, apart or together)
    const shown = rows.filter(r => (!PK.group || r.group === PK.group) && hit(r)), others = PK.group && !shown.length ? rows.filter(hit).length : 0;
    return `<div class="lm-picker" id="lmPicker" role="dialog" aria-label="Choose ${P.of}">`
      + `<div class="lm-pick-top"><label class="sc-field"><span>Find</span><input type="search" id="lmPickFind" value="${esc(PK.find)}" placeholder="${P.eg}" autocomplete="off"></label>`
      + `<button type="button" class="btn small" id="lmPickClose">Close</button></div>`
      + (groups.length > 1 ? `<div class="lm-pick-groups" role="group" aria-label="Groups"><button type="button" class="chip-btn${PK.group ? "" : " on"}" data-lm-pgroup="" aria-pressed="${!PK.group}">All</button>`
        + groups.map(g => `<button type="button" class="chip-btn${PK.group === g ? " on" : ""}" data-lm-pgroup="${esc(g)}" aria-pressed="${PK.group === g}">${PK.for === "thing" && THING_COLOURS[g] ? `<i class="lm-dot" style="background:${THING_COLOURS[g]}"></i>` : ""}${esc(GROUP_WORDS[g] || g)}</button>`).join("") + `</div>` : "")
      + (shown.length ? `<ul class="lm-pick-list${PK.for === "thing" ? " lm-pick-things" : ""}">${shown.slice(0, PICK_MOST).map(r => `<li><button type="button" class="lm-pick-item${r.guid === now ? " on" : ""}" data-lm-pguid="${esc(r.guid)}" aria-pressed="${r.guid === now}">`
          + `<img alt="" width="44" height="44" data-lm-ppic="${esc(r.guid)}"${PK.pics.get(r.guid) ? ` src="${PK.pics.get(r.guid)}"` : ""}><span>${esc(r.name)}</span>${r.cost != null ? `<small>§${r.cost.toLocaleString("en-GB")}</small>` : ""}</button></li>`).join("")}</ul>`
          + (shown.length > PICK_MOST ? say(`Showing ${PICK_MOST} of ${shown.length}. Type to find others.`) : "")
        : say(PK.group ? `Nothing in ${esc(GROUP_WORDS[PK.group] || PK.group)} matches.${others ? ` ${plural(others, "match", "matches")} in the other groups.` : ""}` : "Nothing matches.")
          + (others ? `<button type="button" class="btn small" data-lm-pgroup="">Look in every group</button>` : ""))
      + `</div>`;
  }
  function pickerOpen(what) {
    PK.for = what; PK.find = ""; PK.group = "";
    pickerDraw();
    $l("#lmPickFind")?.focus();
  }
  function pickerDraw() {
    const top = $l("#lmPicker .lm-pick-list")?.scrollTop || 0, find = PK.shownFor;
    $l("#lmPicker")?.remove();
    if (!PK.for || !L.box) return;
    if (!$l(PICKS[PK.for].list)) { PK.for = ""; PK.seen?.disconnect(); return; }   // (another tool, or another lot, since it opened)
    $l(".lm-main").insertAdjacentHTML("beforeend", pickerHtml());
    PK.shownFor = [PK.for, PK.find, PK.group].join("|");
    if (find === PK.shownFor) $l("#lmPicker .lm-pick-list")?.scrollTo(0, top);
    pickerPics();
  }
  function pickerClose(back = true) {
    const what = PK.for;
    PK.for = ""; PK.seen?.disconnect(); $l("#lmPicker")?.remove();
    if (back) $l(`[data-lm-pick="${what}"]`)?.focus();
  }
  function pickerPics() {   // (each picture asked for once it scrolls into view, four at a time)
    PK.seen?.disconnect();
    const imgs = [...(L.box?.querySelectorAll("img[data-lm-ppic]:not([src])") || [])];
    if (!imgs.length || typeof IntersectionObserver !== "function") return;
    const queue = [];
    let running = 0;
    const next = () => {
      while (running < 4 && queue.length) {
        const img = queue.shift(), g = img.dataset.lmPpic;
        if (PK.pics.has(g)) { if (PK.pics.get(g)) img.src = PK.pics.get(g); continue; }
        running++;
        api((PK.for === "thing" ? "/api/studio/lots/thingpic.json?" : "/api/studio/make/card.json?kind=walls&") + `hood=${encodeURIComponent(L.hood)}&key=${encodeURIComponent(g)}`)
          .then(r => { if (!r.error) PK.pics.set(g, r.png || ""); if (r.png && img.isConnected) img.src = r.png; })
          .catch(() => {}).finally(() => { running--; next(); });
      }
    };
    PK.seen = new IntersectionObserver(es => {
      for (const e of es) if (e.isIntersecting) { PK.seen.unobserve(e.target); queue.push(e.target); }
      next();
    }, {root: $l("#lmPicker .lm-pick-list"), rootMargin: "120px"});
    imgs.forEach(i => PK.seen.observe(i));
  }
  function pickerWire(box) {
    box.addEventListener("click", e => {
      const b = e.target.closest?.("button");
      if (!b) return;
      if (b.dataset.lmPick) { if (PK.for === b.dataset.lmPick) pickerClose(); else pickerOpen(b.dataset.lmPick); return; }
      if (b.id === "lmPickClose") return pickerClose();
      if (b.dataset.lmPgroup !== undefined) { PK.group = b.dataset.lmPgroup; return pickerDraw(); }
      if (b.dataset.lmPguid) {   // (told to the list as a change, so it's chosen the way the list chooses)
        const sel = $l(PICKS[PK.for].list);
        if (sel) { sel.value = b.dataset.lmPguid; sel.dispatchEvent(new Event("change", {bubbles: true})); }
        pickerClose();
      }
    });
    box.addEventListener("input", e => {
      if (e.target.id !== "lmPickFind") return;
      PK.find = e.target.value;
      const at = e.target.selectionStart;
      pickerDraw();
      const f = $l("#lmPickFind"); if (f) { f.focus(); f.setSelectionRange(at, at); }
    });
    box.addEventListener("keydown", e => {
      if (e.key === "Escape" && PK.for && e.target.closest?.("#lmPicker")) { e.preventDefault(); e.stopPropagation(); pickerClose(); }
    }, true);
  }
