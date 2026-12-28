  // ---------------------------------------------------------------- choosing by picture (E11)
  // The long lists (body poses, a room's floor and walls, the neighbourhood's lots) with a small picture of each beside
  // the list itself, which stays for the keyboard and screen readers: a picture clicked is told to the list as a choice.
  // Each picture is asked for as it scrolls into view, four at a time, and kept while Scene is open.
  const PICS = new Map(), PICS_MOST = 1200;
  // o: rows [[key, words, small print]], now() the key chosen, pic(key) its picture's address (a promise will do; "" for
  // none), pick(key), wide (lots: pictures wider than they are tall), tall (poses), what (for Find's words)
  function picGrid(host, o) {
    const ul = document.createElement("ul"), find = o.rows.length > 12 && document.createElement("input");
    ul.className = "lm-pick-list sc-pics" + (o.tall ? " tall" : o.wide ? " wide" : "");
    ul.innerHTML = o.rows.map(([k, t, s]) => `<li><button type="button" class="lm-pick-item" data-sc-pic="${esc(k)}"><img alt=""><span>${esc(t)}</span>${s ? `<small>${esc(s)}</small>` : ""}</button></li>`).join("");
    const none = document.createElement("p"); none.className = "hint"; none.hidden = true; none.textContent = "Nothing here matches.";
    if (find) {
      find.type = "search"; find.placeholder = `Find ${o.what}`; find.setAttribute("aria-label", `Find ${o.what}`); find.className = "sc-picfind"; find.autocomplete = "off";
      find.oninput = () => {
        const words = find.value.toLowerCase().split(/\s+/).filter(Boolean);
        let any = false;
        for (const li of ul.children) { const t = li.textContent.toLowerCase(); li.hidden = !words.every(w => t.includes(w)); any ||= !li.hidden; }
        none.hidden = any; mark();
      };
      const l = document.createElement("label"); l.className = "sc-field"; l.append(find); host.append(l);
    }
    host.append(ul, none);
    const mark = () => ul.querySelectorAll("[data-sc-pic]").forEach(b => { const on = b.dataset.scPic === o.now(); b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); });
    ul.addEventListener("click", async e => { const b = e.target.closest("[data-sc-pic]"); if (b) { await o.pick(b.dataset.scPic); mark(); } });
    mark();
    lazyPics(ul.querySelectorAll("img"), ul, img => o.pic(img.parentElement.dataset.scPic));
    const at = ul.querySelector(".on"); if (at) ul.scrollTop = Math.max(0, at.offsetTop - ul.offsetTop - 60);
    return mark;
  }
  // each picture asked for as it comes into view in `root`, four at a time: get(img) gives its address, or a promise of it
  function lazyPics(imgs, root, get) {
    const queue = [];
    let running = 0;
    const next = () => {
      while (running < 4 && queue.length) {
        const img = queue.shift();
        if (!img.isConnected) continue;
        running++;
        Promise.resolve(get(img)).catch(() => "").then(u => { if (u && img.isConnected) { img.onerror = () => img.removeAttribute("src"); img.src = u; } }).finally(() => { running--; next(); });
      }
    };
    const seen = new IntersectionObserver(es => {
      for (const e of es) if (e.isIntersecting) { seen.unobserve(e.target); queue.push(e.target); }
      next();
    }, {root, rootMargin: "120px"});
    imgs.forEach(i => seen.observe(i));
  }
  // (E13) the game's whole Buy and Build list for the Add box, by its groups, under the game's own names and prices
  const pieceOf = model => (S.pieces || []).find(p => p[0] === model);
  async function loadPieces() {
    if (S.pieces || S.piecesAsked) return;
    S.piecesAsked = true;
    try { const r = await api(`/api/studio/furniture.json?hood=${encodeURIComponent(S.scene.hood)}`); if (!r.error) S.pieces = r.pieces || []; } catch { /* asked again the next time the box opens */ }
    S.piecesAsked = false;
    if (S.open && S.pieces?.length && $("#scAddList")?.isConnected) addBoxCC?.();
  }
  function piecesHtml(group, row) {
    const by = new Map();
    for (const p of S.pieces || []) by.set(p[3], [...(by.get(p[3]) || []), p]);
    return [...by.keys()].sort((a, b) => (a === "Other") - (b === "Other") || a.localeCompare(b)).map(g => group(`Furniture: ${g}`, by.get(g).map(([model, name, , , cost]) =>
      row(`data-sc-additem="+piece-${esc(model)}"`, name, cost ? `§${cost.toLocaleString("en-GB")}` : "", false, `<img class="sc-addpic" data-sc-piecepic="${esc(model)}" alt="">`)).join(""), Studio.THING_COLOURS[g])).join("");
  }
  const piecePics = box => lazyPics(box.querySelectorAll("img[data-sc-piecepic]"), box.querySelector("#scAddList"), img => picKept("piece|" + img.dataset.scPiecepic, async () =>
    (await api(`/api/studio/make/card.json?hood=${encodeURIComponent(S.scene.hood)}&kind=furniture&key=${encodeURIComponent(img.dataset.scPiecepic + "_cres")}`)).png));
  async function addPiece(model) {
    const p = pieceOf(model);
    if (!p) return;
    let it = null;
    if (!await change(["items"], async () => { it = await newClear(p[2], model, p[1]); })) return;
    if (it) S.sel = ["i" + (S.scene.items.length - 1)];
    render();
  }
  // the box at the side after Undo or Redo: what it marks as chosen looked at again
  const sideFresh = () => { if (dlgSide) setTimeout(() => $("#scDialog.side")?.querySelector("input[type=search]")?.dispatchEvent(new Event("input", {bubbles: true}))); };
  async function picKept(key, ask) {
    if (!PICS.has(key)) { const u = await ask() || ""; if (PICS.size >= PICS_MOST) PICS.delete(PICS.keys().next().value); PICS.set(key, u); }
    return PICS.get(key);
  }
  const lotPicUrl = id => `/api/hood/${encodeURIComponent(S.scene.hood)}/lot/${id}.jpg`;
  const coverPic = name => picKept("cover|" + name, async () => (await api(`/api/studio/roompic.json?name=${encodeURIComponent(name)}`)).png);
  // a Sim's or pet's own face, as the game keeps it, for the Add box
  const facePic = (d, hood, x) => d.faces?.includes(x.guid) ? `<img class="sc-addpic" src="/api/face/${encodeURIComponent(hood)}/${x.guid}.jpg?v=${d.stamp}" alt="" loading="lazy">` : `<span class="sc-addpic" aria-hidden="true">${esc([...(x.first || "?")][0].toUpperCase())}</span>`;

  // Body pose by picture: this Sim, as they're dressed, in each of the list's poses, at the side so they stay in sight
  function posePics(i) {
    const a = act(i), sel = $("#scStance");
    if (!a?.sk || !a.sim || !sel) return;
    const rows = [...sel.options].filter(o => o.value).map(o => [o.value, o.textContent]), look = `${a.sim.guid}|${a.rec.age || ""}|${a.rec.outfit || ""}|${JSON.stringify(a.rec.wear || "")}|${a.rec.oseed || 0}|${readOf(hoodOf(a.rec), a.sim)}`;
    const W = 96, H = 128, cv = document.createElement("canvas"), at = a.stage;
    let view = null, ready = null, closed = false;
    const open = () => ready ||= new Promise(ok => { view = S3View(cv, [at], {size: [W * 2, H * 2], places: [{x: 0, y: 0, turn: 0}], onReady: () => ok()}); if (!view) ok(); });
    const ask = async key => {
      const q = key.startsWith("move:") ? moveQuery(a, `name=${encodeURIComponent(key.slice(5))}&tick=0`)
        : STAND_USE.test(key) ? `/api/studio/use/${encodeURIComponent(hoodOf(a.rec))}/${a.sim.guid}.json?use=${encodeURIComponent(key)}${a.rec.age ? "&age=" + encodeURIComponent(a.rec.age) : ""}`
        : moveQuery(a, `stance=${encodeURIComponent(key)}`);
      const [got] = await Promise.all([api(q), open()]);
      if (closed || !view || !got?.studio) return "";
      const sk = M.skeleton(got.studio);
      view.poseActor(0, M.bonesOf(sk, M.world(sk)));
      view.draw(0.35, 0.06, 1.35, 0);
      return cv.toDataURL("image/jpeg", 0.85);
    };
    dialog(`Body pose: ${esc(a.sim.first || a.rec.name || "this Sim")}`, "", box => {
      box.classList.add("sc-pickdlg");
      picGrid(box, {rows, what: "a pose", tall: true, now: () => { const s = $("#scStance"); return s?.value || ""; }, pic: key => picKept(`pose|${look}|${key}`, () => ask(key)),
        pick: async key => {
          const s = $("#scStance");
          if (!s || s.disabled) return;
          s.value = key; s.dispatchEvent(new Event("change", {bubbles: true}));
          for (let n = 0; n < 100 && (S.busy || S.held || a.busy); n++) await new Promise(r => setTimeout(r, 50));
        }});
    }, {side: true, who: a.rec.guid, end: () => { closed = true; view?.close(); view = null; }});
  }
  const STAND_USE = /^u-/;
  // the game's camera poses that are among the body poses already, by the names those have there
  const SAME_POSE = Object.fromEntries([["wave", "waving"], ["thumbsup", "thumbsup"], ["tadah", "tadah"]].map(([k, s]) => [`{a}-camerapose-${k}-breathe`, s]));
