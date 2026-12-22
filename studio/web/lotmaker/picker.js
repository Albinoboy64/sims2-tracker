  // ---------------------------------------------------------------- choosing walls and floors (8.37, item 42)
  // A part of lotmaker.js. The Walls and Floor lists stay (they're what a screen reader and the keyboard use); beside
  // each, Choose… opens a picker with Find, the game's own groups (wallpaper, paint, panelling, tile, brick…) and a
  // small picture of each, asked for only as it scrolls into view.
  const GROUP_WORDS = {made: "Made by you", wallpaper: "Wallpaper", paint: "Paint", paneling: "Panelling", poured: "Poured", siding: "Siding", brick: "Brick",
                       tile: "Tile", masonry: "Masonry", carpet: "Carpet", stone: "Stone", lino: "Lino", wood: "Wood", other: "Other"};
  const PK = {for: "", find: "", group: "", pics: new Map(), seen: null};
  const pickBtn = what => `<button type="button" class="btn small" data-lm-pick="${what}" title="Find one by name, group or picture">Choose…</button>`;
  function pickerHtml() {
    const rows = PK.for === "wall" ? L.walls : L.floors, now = PK.for === "wall" ? L.wall : L.floor;
    const groups = [...new Set(rows.map(r => r.group).filter(Boolean))];
    const find = PK.find.trim().toLowerCase();
    const shown = rows.filter(r => (!PK.group || r.group === PK.group) && (!find || r.name.toLowerCase().includes(find)));
    return `<div class="lm-picker" id="lmPicker" role="dialog" aria-label="Choose ${PK.for === "wall" ? "walls" : "a floor"}">`
      + `<div class="lm-pick-top"><label class="sc-field"><span>Find</span><input type="search" id="lmPickFind" value="${esc(PK.find)}" placeholder="${PK.for === "wall" ? "Stripes, brick, blue…" : "Oak, marble, carpet…"}" autocomplete="off"></label>`
      + `<button type="button" class="btn small" id="lmPickClose">Close</button></div>`
      + (groups.length > 1 ? `<div class="lm-pick-groups" role="group" aria-label="Groups"><button type="button" class="chip-btn${PK.group ? "" : " on"}" data-lm-pgroup="" aria-pressed="${!PK.group}">All</button>`
        + groups.map(g => `<button type="button" class="chip-btn${PK.group === g ? " on" : ""}" data-lm-pgroup="${esc(g)}" aria-pressed="${PK.group === g}">${esc(GROUP_WORDS[g] || g)}</button>`).join("") + `</div>` : "")
      + (shown.length ? `<ul class="lm-pick-list">${shown.slice(0, 400).map(r => `<li><button type="button" class="lm-pick-item${r.guid === now ? " on" : ""}" data-lm-pguid="${r.guid}" aria-pressed="${r.guid === now}">`
          + `<img alt="" width="44" height="44" data-lm-ppic="${r.guid}"${PK.pics.get(r.guid) ? ` src="${PK.pics.get(r.guid)}"` : ""}><span>${esc(r.name)}</span>${r.cost != null ? `<small>§${r.cost}</small>` : ""}</button></li>`).join("")}</ul>`
          + (shown.length > 400 ? say(`Showing 400 of ${shown.length}. Type to find others.`) : "")
        : say("Nothing matches."))
      + `</div>`;
  }
  function pickerOpen(what) {
    PK.for = what; PK.find = ""; PK.group = "";
    pickerDraw();
    $l("#lmPickFind")?.focus();
  }
  function pickerDraw() {
    $l("#lmPicker")?.remove();
    if (!PK.for || !L.box) return;
    const host = $l(PK.for === "wall" ? "#lmWall" : "#lmFloor")?.closest(".lm-field");
    if (!host) return;
    host.insertAdjacentHTML("afterend", pickerHtml());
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
        api(`/api/studio/make/card.json?hood=${encodeURIComponent(L.hood)}&kind=walls&key=${g}`)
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
        const sel = $l(PK.for === "wall" ? "#lmWall" : "#lmFloor");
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
