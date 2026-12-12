/* Sims 2 Tracker Studio, stage 1: the part loaded in every Studio build (studio/studio_server.py serves it).
   index.html loads it only when the tracker says Studio is switched on (studioBoot). It changes the tracker's page
   from the outside, without editing index.html's own panels:
   - the side bar: Baby planner and 3D faces leave it; Studio (D) takes their place, with a menu of its parts;
   - Faces (the 3D faces panel) and Babies (the Baby planner, with its children in 3D) get the Studio's part tabs,
     and Faces' "Their children" moves to Babies;
   - a Sim's page and a household page get "Pose in Studio";
   - tour steps that pointed at the old buttons point at Studio.
   Scene, the full-window part, is in scene.js, loaded only when it's opened. */
"use strict";
(() => {
  if (window.Studio) return;
  const PARTS = [["faces", "Faces", "One Sim, two side by side, or a whole household in 3D"],
                 ["babies", "Babies", "Two Sims' likely children: chances, colours and faces at every age"],
                 ["scene", "Scene", "Pose Sims together, add furniture and take pictures"]];
  const Studio = window.Studio = {version: "", part: store.get("studioPart", "faces")};
  // (0.19) the Studio version these page files are; the server's own is asked for below. A test build left running while
  // it was updated serves new page files from an old program, and things such as picked videos and photos then fail.
  const PAGE_VERSION = "1.04";

  // ---- its styles
  document.head.appendChild(Object.assign(document.createElement("link"), {rel: "stylesheet", href: "/studio/studio.css"}));

  // ---- the Back link names Studio's parts as Studio does (1.04: it said "Back to the Baby planner" in Babies)
  Object.assign(NAV_NAME, {baby: "Babies", faces: "Faces"});

  // ---- the side bar
  const rel = $("#relBtn"), baby = $("#babyBtn"), faces = $("#facesBtn");
  baby.hidden = faces.hidden = true;   // (still there for F and B, and for anything that clicks them)
  rel.insertAdjacentHTML("afterend", `<div class="studio-rail"><button class="rail-item" id="studioBtn" type="button" title="Faces, babies and posing Sims for pictures (D)">`
    + `<span class="ic-slot" data-ic="camera" aria-hidden="true"></span><span class="lbl">Studio</span><kbd aria-hidden="true">D</kbd></button>`
    + `<button class="rail-icon studio-more" id="studioMore" type="button" aria-haspopup="menu" aria-expanded="false" aria-controls="studioMenu" title="Studio's parts" aria-label="Studio's parts"><span class="ic-slot" data-ic="more_horizontal" aria-hidden="true"></span></button>`
    + `<div class="ctx studio-menu" id="studioMenu" role="menu" aria-label="Studio" hidden>`
    + PARTS.map(([k, t, tip]) => `<a role="menuitem" href="#" data-studio-part="${k}"><b>${t}</b><small>${tip}</small></a>`).join("") + `</div></div>`);
  drawIcons($(".studio-rail"));
  KEYS.d = "studioBtn";   // (D was the old Birthdays button, a Rotation tab since 7.37)
  $("#studioBtn").setAttribute("aria-keyshortcuts", "D");
  KIND_BTN.faces = KIND_BTN.baby = "studioBtn";

  const menu = $("#studioMenu"), more = $("#studioMore");
  document.body.appendChild(menu);   // (out of the side bar, whose edge would clip it, as the tracker's own menus are)
  const placeMenu = () => {   // (beside the button, kept on the screen)
    const b = more.getBoundingClientRect(), w = menu.offsetWidth, h = menu.offsetHeight;
    menu.style.left = Math.max(8, Math.min(b.right + 6, innerWidth - w - 8)) + "px";
    menu.style.top = Math.max(8, Math.min(b.top - 6, innerHeight - h - 8)) + "px";
  };
  const menuOpen = on => {
    menu.hidden = !on; more.setAttribute("aria-expanded", String(on));
    if (on) { placeMenu(); menu.querySelector("a")?.focus(); }
  };
  addEventListener("resize", () => { if (!menu.hidden) menuOpen(false); });
  more.closest("nav, aside")?.addEventListener("scroll", () => { if (!menu.hidden) menuOpen(false); }, {passive: true});   // (the side bar scrolled: it would point at nothing)
  more.onclick = e => { e.stopPropagation(); menuOpen(menu.hidden); };
  menu.addEventListener("click", e => {
    const a = e.target.closest("[data-studio-part]");
    if (!a) return;
    e.preventDefault(); menuOpen(false); Studio.open(a.dataset.studioPart);
  });
  menu.addEventListener("keydown", e => {
    const items = [...menu.querySelectorAll("a")], i = items.indexOf(document.activeElement);
    if (e.key === "Escape") { e.stopPropagation(); menuOpen(false); more.focus(); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); items[(i + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length].focus(); }
  });
  document.addEventListener("click", e => { if (!menu.hidden && !menu.contains(e.target) && e.target !== more) menuOpen(false); });
  $("#studioBtn").onclick = () => Studio.open(Studio.part);

  // ---- opening a part
  Studio.open = (part, opts = {}) => {
    if (!data) return;
    Studio.part = part; store.set("studioPart", part);
    if (part === "faces") return openPanel({kind: "faces", a: opts.a || "", b: opts.b || ""});
    if (part === "babies") return openPanel({kind: "baby", a: opts.a, b: opts.b});
    if (part === "scene") return Studio.scene(opts);
  };
  // Scene and its maths are loaded the first time Scene opens (Faces and Babies never load them)
  let loading = null;
  const script = src => new Promise((ok, fail) => document.head.appendChild(Object.assign(document.createElement("script"), {src, onload: ok, onerror: () => fail(new Error("its files didn't load"))})));
  // (0.45) Scene in a window of its own: the tracker's page again, opened as "?studio=1" in a window named for Studio,
  // which opens Scene by itself once the neighbourhood is read and closes when Scene does. From the tracker's window,
  // Scene opens there (or that window comes to the front and opens what was asked for); Faces and Babies stay here.
  // Where no window can be opened (the browser refused one), Scene opens in this page as before. Studio.here: Scene
  // in this page whatever (the page checks use it).
  const IN_WINDOW = new URLSearchParams(location.search).get("studio") === "1";
  Studio.inWindow = IN_WINDOW;
  const WIN_SIZE = () => store.get("studioWin", {w: Math.min(1600, screen.availWidth - 40), h: Math.min(1000, screen.availHeight - 40)});
  function toWindow(opts) {
    const {w, h} = WIN_SIZE();
    let win = null;
    try { win = window.open("", "s2studio", `popup=yes,width=${w},height=${h}`); } catch { win = null; }
    if (!win) return false;
    Studio.win = win;
    const ask = {...(opts || {}), hood: (opts || {}).hood || current};   // (Scene opens on this window's neighbourhood)
    // (a window just opened, still loading, or on another address (the tracker started again on a new port) is sent
    // to the Studio page with what to open; one that's ready is told, without starting again)
    let ready = false;
    try { ready = !!win.Studio?.inWindow && win.location.origin === location.origin; } catch { ready = false; }
    if (ready) win.postMessage({studioScene: ask}, location.origin);
    else win.location.replace(`${location.origin}/?studio=1#${encodeURIComponent(JSON.stringify(ask))}`);
    try { win.focus(); } catch {}
    return true;
  }
  if (!IN_WINDOW && typeof window.quitTracker === "function") {   // (closing the tracker closes Studio's window too)
    const quit = window.quitTracker;
    window.quitTracker = async (...a) => { const r = await quit(...a); if (typeof trackerClosed !== "undefined" && trackerClosed) try { Studio.win?.close(); } catch {} return r; };
  }
  Studio.scene = async (opts = {}) => {
    if (!IN_WINDOW && !Studio.here && toWindow(opts)) { Studio.part = "scene"; store.set("studioPart", "scene"); return; }
    return sceneHere(opts);
  };
  async function sceneHere(opts = {}) {
    Studio.part = "scene"; store.set("studioPart", "scene");
    try {
      loading ||= script("/studio/s3math.js").then(() => script("/studio/s3view.js")).then(() => script("/studio/gamedance.js")).then(() => script("/studio/scene.js"));
      await loading;
    } catch (e) { loading = null; return toast(`Couldn't open Scene: ${e.message}. Try again.`, true); }
    await window.StudioScene.open(opts);
  }
  if (IN_WINDOW) {
    // (Studio's own window: its name in the title bar, Scene opened once the neighbourhood is read, what the tracker's
    // window asks for opened here, its size remembered, and the window closed when Scene is)
    const title = () => { if (document.title !== "Studio · Sims 2 Tracker") document.title = "Studio · Sims 2 Tracker"; };
    title();
    new MutationObserver(title).observe(document.querySelector("title") || document.head, {childList: true, subtree: true, characterData: true});
    document.documentElement.classList.add("studio-window");
    let first = {};
    try { first = JSON.parse(decodeURIComponent(location.hash.slice(1)) || "{}") || {}; } catch { first = {}; }
    history.replaceState(null, "", "/?studio=1");
    // (what's asked for opens once the neighbourhood is read, on the tracker window's neighbourhood; a request while
    // it's still being read waits its turn rather than being dropped)
    let pending = first, since = Date.now(), busy = false;
    const openAsked = async o => {
      busy = true;
      try {
        if (o.hood && o.hood !== current && typeof hoods !== "undefined" && hoods.some(x => x.id === o.hood)) await select(o.hood);
        if (data) await sceneHere(o);
      } finally { busy = false; }
    };
    const go = setInterval(() => {
      if (pending && data && !busy) { const o = pending; pending = null; since = Date.now(); openAsked(o); }
      else if (pending && !data && Date.now() - since > 30000) {
        pending = null;
        toast("Couldn't open Scene: the neighbourhood didn't load. Close this window and try again.", true);
      }
    }, 150);
    addEventListener("message", e => {
      if (e.origin !== location.origin || !e.data || typeof e.data.studioScene !== "object") return;
      pending = e.data.studioScene; since = Date.now();
    });
    // (closed with the window's own X: the scene's copy is kept on the way out, as the tracker's page can't wait)
    addEventListener("pagehide", () => {
      const sc = window.StudioScene;
      if (!sc?.state?.open || !sc.state.scene) return;
      const doc = sc.sceneDoc();
      if (!doc.sims.length && !doc.items.length) return;
      try { fetch("/api/studio/autosave", {method: "POST", keepalive: true, headers: {"Content-Type": "application/json"}, body: JSON.stringify({scene: doc})}); } catch {}
    });
    let sizeT = 0;
    addEventListener("resize", () => { clearTimeout(sizeT); sizeT = setTimeout(() => store.set("studioWin", {w: outerWidth, h: outerHeight}), 400); });
    Studio.closed = () => window.close();
    // (Faces and Babies from here: in the tracker's window, which comes to the front)
    Studio.elsewhere = (part, opts) => {
      const main = window.opener && !window.opener.closed && window.opener.Studio ? window.opener : null;
      if (!main) return false;
      const go = () => main.Studio.open(part, opts);
      if (main.current !== current && typeof main.select === "function") Promise.resolve(main.select(current)).then(go); else go();   // (the Sims are this neighbourhood's)
      try { main.focus(); } catch {}
      return true;
    };
  }

  // ---- the part tabs on Faces and Babies
  const partsBar = now => `<div class="studio-parts" role="group" aria-label="Studio">`
    + PARTS.map(([k, t, tip]) => `<button type="button" class="chip-btn${k === now ? " on" : ""}" data-studio-go="${k}" aria-pressed="${k === now}" title="${tip}">${t}</button>`).join("") + `</div>`;
  const wireParts = (A, B, who) => {
    $("#dActions").querySelectorAll("[data-studio-go]").forEach(b => b.onclick = () => {
      const k = b.dataset.studioGo;
      if (k === "scene") return Studio.scene({guids: who().map(x => x.guid)});
      Studio.open(k, {a: A?.guid || "", b: B?.guid || ""});
    });
  };
  // (0.22) Faces and Babies show the open neighbourhood's Sims: a list beside the part tabs opens another (the tracker's
  // own neighbourhood switch, as its side bar does)
  const hoodSel = () => typeof hoods !== "undefined" && hoods.length > 1
    ? `<label class="studio-hood"><span class="sr">Neighbourhood</span><select id="studioHood" title="Show another neighbourhood's Sims">${hoods.map(h => `<option value="${esc(h.id)}"${h.id === current ? " selected" : ""}>${esc(h.name)}</option>`).join("")}</select></label>` : "";
  const wireHood = part => {
    const el = $("#studioHood");
    if (el) el.onchange = async () => {
      const id = el.value; el.disabled = true;
      try { await select(id); } catch {}
      if (current === id) return Studio.open(part, {});
      el.disabled = false; el.value = current;   // (it didn't open: the list shows the one that's open)
    };
  };
  const simsAndPets = () => new Map([...simsByGuid(), ...(data.pets || []).map(p => [p.guid, p])]);

  // Faces: today's 3D faces; with two Sims, Their children opens in Babies
  const facesPanel = renderFacesPanel;
  renderFacesPanel = function () {
    if (panel.mode === "kids" && panel.a && panel.b) {   // (old links and tours) Their children is part of Babies now
      const p = {kind: "baby", a: panel.a, b: panel.b, f3dGo: !!panel.f3dGo};
      panel = p; Studio.part = "babies"; return renderPanel();
    }
    Studio.part = "faces"; store.set("studioPart", "faces");
    facesPanel();
    const all = simsAndPets(), A = all.get(panel.a || ""), B = panel.b ? all.get(panel.b) : null;
    const family = A && !A.species && A.family_id ? data.sims.filter(x => x.family_id === A.family_id && f3dAble(x)) : [];
    const who = () => (panel.hh && family.length > 1 ? [A, ...family.filter(x => x.guid !== A.guid)] : [A, B]).filter(Boolean);   // (pets too: Scene poses them)
    $("#dName").textContent = "Faces";
    $("#dHead .d-title p").textContent = "Any Sim or pet as the game saved them. Drag a face to turn it.";
    $("#dBody").querySelector(".faces-mode")?.remove();
    $("#f3dStudioBtn")?.remove();   // (the Photo studio is Scene now)
    $("#dActions").innerHTML = partsBar("faces") + hoodSel()
      + (A && who().length ? `<button type="button" class="btn small primary" id="studioToScene" title="Pose ${who().length > 1 ? "them together" : "them"} in Scene">Open in Scene</button>` : "")
      + (A && B && !A.species && !B.species && !panel.hh ? `<button type="button" class="btn small" id="studioToBabies" title="${esc(A.first)} and ${esc(B.first)}'s likely children">Their children</button>` : "");
    wireParts(A, B, who); wireHood("faces");
    $("#studioToScene") && ($("#studioToScene").onclick = () => Studio.scene({guids: who().map(x => x.guid)}));
    $("#studioToBabies") && ($("#studioToBabies").onclick = () => Studio.open("babies", {a: A.guid, b: B.guid}));
  };

  let photoList = null, photoAsked = null;   // (0.68) the photo Sims; (B, 11 Dec) old enough ones are listed as parents in Babies
  const PARENT_AGES = /^(Teen|Young Adult|Adult|Elder)$/;
  const photoParents = () => (photoList || []).filter(x => PARENT_AGES.test(x.age || "Adult"));
  // Babies: the Baby planner, with their possible children in 3D in its own panel (no longer a trip to 3D faces)
  const babyPanel = renderBabyPanel;
  renderBabyPanel = function () {
    Studio.part = "babies"; store.set("studioPart", "babies");
    babyPanel();
    $("#dName") && ($("#dName").textContent = "Babies");
    const sims = simsByGuid(), A = sims.get(panel.a || ""), B = sims.get(panel.b || "");
    $("#dActions").innerHTML = partsBar("babies") + hoodSel();
    wireParts(A, B, () => [A, B].filter(x => x && f3dAble(x))); wireHood("babies");
    if (photoAsked !== panel) {   // (asked again each time Babies opens, so a photo Sim made in Scene meanwhile is listed)
      const asked = photoAsked = panel, ids = l => (l || []).map(x => x.id + x.age).join();
      api("/api/studio/photosims").then(r => {
        const got = r?.sims || [], changed = ids(got) !== ids(photoList);
        photoList = got;
        if (changed && panel === asked && panel?.kind === "baby") renderPanel();
      }).catch(() => { if (photoAsked === asked) photoAsked = null; });
    }
    // (0.22) parents from two neighbourhoods: Scene makes their children (the same roll)
    const across = typeof hoods !== "undefined" && hoods.length > 1;
    if (across && !$("#studioAcross")) $("#dBody")?.insertAdjacentHTML("afterbegin",
      `<p class="hint studio-across" id="studioAcross">For parents from two neighbourhoods, add both in Scene and use Their child there. <button type="button" class="btn link small" id="studioAcrossGo">Open Scene</button></p>`);
    $("#studioAcrossGo") && ($("#studioAcrossGo").onclick = () => Studio.scene({}));
    if (photoBabies(sims)) return;
    const sec = $("#babyF3d");
    if (!sec || !A || !B || A.guid === B.guid) return;
    // First-Born mode, as Faces' Their children worked it out: the children are a copy of the couple's eldest
    const pk = [A.guid, B.guid].sort().join(), fb = fbState[current], fbKid = fb && !fb.fix ? fbEldest(A, B) : null;
    if (!panel.f3d || panel.f3d.pair !== A.guid + B.guid)
      panel.f3d = {pair: A.guid + B.guid, seed: 1 + Math.floor(Math.random() * 1e9), sex: "", style: "", pins: {}, twins: false, firstborn: "", outfit: "everyday", pose: "", expr: ""};
    const want = fbKid && f3dFb[pk] === fbKid.guid ? fbKid.guid : "";
    if (panel.f3d.firstborn !== want) { panel.f3d.firstborn = want; panel.f3d.data = null; }
    if (!fbState[current]) api(`/api/hood/${encodeURIComponent(current)}/firstborn`).then(r => { fbState[current] = r || {}; if (panel?.kind === "baby") renderPanel(); }).catch(() => {});
    sec.outerHTML = f3dHtml(A, B)
      + (fbKid && !$("#fbMode") ? `<label class="fb-mode"><input type="checkbox" id="studioFb"${want ? " checked" : ""}> <b>First-Born mode:</b> show the likely first baby of your next play session, a copy of ${esc(fbKid.first)}</label>` : "");
    $("#studioFb") && ($("#studioFb").onchange = e => { f3dFb[pk] = e.target.checked ? fbKid.guid : ""; renderPanel(); });
    f3dWire(A, B);
    if (panel.f3dGo) { panel.f3dGo = false; f3dLoad(A, B); }
    // (step 5) both parents and this roll's child (and twin) in Scene, as Babies has them; any age from there
    if (f3dAble(A) && f3dAble(B)) {
      $("#dActions").insertAdjacentHTML("beforeend", `<button type="button" class="btn small primary" id="studioKidsScene" title="Pose them with this possible child in Scene">Open in Scene</button>`);
      $("#studioKidsScene").onclick = () => {
        const st = panel.f3d || {}, kid = k => ({a: A.guid, b: B.guid, seed: st.seed || 1, sex: st.sex || (st.style && st.styleSex) || "", style: st.style || "", outfit: st.outfit && st.outfit !== "everyday" ? st.outfit : "",
          oseed: st.oseed || 0, pin: (f3dPinParam(st, A, B) || "").replace(/^-+$/, ""), twins: !!st.twins, firstborn: st.firstborn || "",
          carrier: A.gender === B.gender ? (babyCarrier[[A.guid, B.guid].sort().join()] || "") : "", k});
        Studio.scene({guids: [A.guid, B.guid], kids: [kid("k1"), ...(st.twins && !st.firstborn ? [kid("t1")] : [])]});
      };
    }
  };

  // (B, 11 Dec) a photo Sim as a parent in Babies: listed under My photo Sims in both pickers. The colour chances and
  // face parts need genes from a save, which a photo Sim doesn't have, so the card shows the two of them and opens
  // their possible child in Scene, made the way Scene's Their child makes it (the same route and roll).
  function photoBabies(sims) {
    const list = photoParents(), selA = $("#babyA"), selB = $("#babyB");
    if (!selA || !selB) return false;
    for (const k of ["pa", "pb"]) if (panel[k] && !list.some(x => x.id === panel[k])) panel[k] = "";
    if (list.length) {
      const grp = `<optgroup label="My photo Sims">${list.map(x => `<option value="p${x.id}">${esc(x.name || "A photo Sim")} · photo Sim</option>`).join("")}</optgroup>`;
      selA.insertAdjacentHTML("beforeend", grp); selB.insertAdjacentHTML("beforeend", grp);
    }
    const wire = (sel, slot, key) => sel.onchange = e => {
      const v = e.target.value;
      if (v[0] === "p") panel[key] = v.slice(1); else { panel[key] = ""; panel[slot] = v; }
      renderPanel();
    };
    wire(selA, "a", "pa"); wire(selB, "b", "pb");
    if (!panel.pa && !panel.pb) return false;
    if (panel.pa) selA.value = "p" + panel.pa;
    if (panel.pb) selB.value = "p" + panel.pb;
    // each side: a photo Sim {photo, id, name, sex} or a Sim from the save
    const side = (key, slot) => panel[key] ? (x => ({photo: true, id: "p" + x.id, name: x.name || "A photo Sim", sex: x.sex}))(list.find(x => x.id === panel[key]))
      : (x => x && {photo: false, id: x.guid, name: fullName(x), first: x.first, sim: x, sex: x.gender === "Male" ? "m" : "f"})(sims.get(panel[slot] || ""));
    const P = side("pa", "a"), Q = side("pb", "b");
    const card = document.createElement("div");
    card.className = "baby-card";
    const who = x => x.photo ? `<div class="parent"><div><b>${esc(x.name)}</b> <span class="tag">Photo Sim</span><small>Genes from their photo's colours</small></div></div>`
      : `<div class="parent">${faceHtml(x.sim)}<div><button class="simlink" data-open-sim="${x.id}">${esc(x.name)}</button> ${whereTag(x.sim)}<small>${esc(genesText(x.sim) || "Genes not known")}</small></div></div>`;
    const young = [P, Q].find(x => x && !x.photo && !PARENT_AGES.test(x.sim.age || ""));
    if (!P || !Q || P.id === Q.id) card.innerHTML = `<p class="hint">Choose two different Sims.</p>`;
    else if (young) card.innerHTML = `<div class="parents">${who(P)}<span class="plus">+</span>${who(Q)}</div><p class="hint">${esc(young.first)} is too young to be a parent. Choose a teen or older Sim.</p>`;
    else card.innerHTML = `<div class="parents">${who(P)}<span class="plus">+</span>${who(Q)}</div>`
      + `<section class="f3d-hero" id="babyPhotoF3d" aria-label="3D faces"><h3>See their children in 3D</h3>`
      + `<p class="lead">A possible child, made from both faces the way the game mixes them, with the photo Sim's colours as their genes. It opens in Scene, where Another child rolls again.</p>`
      + `<div class="f3d-bar"><button class="btn primary big" id="babyPhotoScene" type="button">Open in Scene</button></div>`
      + `<p class="hint">Colour chances, face parts and hidden genes need genes from a save, so they're shown only for two Sims from your neighbourhood.</p></section>`;
    $("#dBody").querySelector(".baby-card, :scope > p.hint:not(.studio-across)")?.replaceWith(card);
    if (!$("#dBody").contains(card)) $("#dBody").append(card);
    card.querySelectorAll("[data-open-sim]").forEach(b => b.onclick = () => openPanel({kind: "sim", guid: b.dataset.openSim}));
    $("#babyPhotoScene") && ($("#babyPhotoScene").onclick = () => Studio.scene({
      guids: [P, Q].filter(x => !x.photo).map(x => x.id), photos: [P, Q].filter(x => x.photo).map(x => x.id.slice(1)),
      kids: [{a: P.id, b: Q.id, seed: 1 + Math.floor(Math.random() * 1e9), sex: "", style: "", outfit: "", oseed: 0, pin: "",
              carrier: P.sex === Q.sex && P.sex === "m" ? P.id : "", twins: false, firstborn: "", k: "k1"}]}));
    return true;
  }

  // ---- Pose in Studio on a Sim's page and a household page
  const simPanel = renderSimPanel;
  renderSimPanel = function () {
    simPanel();
    const s = simsByGuid().get(panel?.guid || "");
    if (!s || !f3dAble(s) || panel.kind !== "sim") return;
    const btn = $("#dActions").querySelector("[data-faces3d]");
    btn?.insertAdjacentHTML("afterend", `<button class="btn small" type="button" data-studio-scene="${s.guid}" title="Pose ${esc(s.first)} in Scene">Pose in Studio</button>`);
    keptStrip(s);
  };
  // (step 8, G7) pictures from Scene kept with this Sim: shown on their page, with Remove (and Undo); never in the game
  function keptStrip(s) {
    const body = $("#dBody");
    if (!body) return;
    api(`/api/studio/kept?hood=${encodeURIComponent(current)}&guid=${s.guid}`).then(r => {
      if (panel?.kind !== "sim" || panel.guid !== s.guid || !r?.kept?.length) return;
      $("#studioKept")?.remove();
      body.insertAdjacentHTML("beforeend", `<section class="studio-kept" id="studioKept" aria-label="Studio pictures"><h3>Studio pictures</h3><div class="studio-kept-row">`
        + r.kept.map(k => `<figure><a href="/api/studio/picture?id=${k.id}" target="_blank" rel="noopener"><img src="/api/studio/picture?id=${k.id}" alt="A Studio picture of ${esc(s.first)}" loading="lazy"></a>`
          + (k.scene ? `<button type="button" class="btn small" data-studio-openscene="${k.scene}" title="Open the scene this picture came from">Open the scene</button>` : "")
          + `<button type="button" class="btn small" data-studio-unkeep="${k.id}">Remove</button></figure>`).join("") + `</div></section>`);
      body.querySelectorAll("[data-studio-openscene]").forEach(b => b.onclick = () => Studio.scene({scene: b.dataset.studioOpenscene}));   // (0.34)
      body.querySelectorAll("[data-studio-unkeep]").forEach(b => b.onclick = async () => {
        try {
          const got = await api("/api/studio/kept/delete", {id: b.dataset.studioUnkeep, guid: s.guid, hood: current});
          if (got?.error) throw new Error(got.error);
          b.closest("figure")?.remove();
          if (!body.querySelector("#studioKept figure")) $("#studioKept")?.remove();
          toast("Removed from their page", false, 0, {action: {label: "Undo", run: async () => {
            try { await api("/api/studio/kept/restore", {was: got.was}); if (panel?.guid === s.guid) renderPanel(); }
            catch (e) { toast(`Couldn't put the picture back: ${(e.message || "the tracker didn't answer").replace(/[.?!]$/, "")}. Try again.`, true); }
          }}});
        } catch (e) { toast(`Couldn't remove the picture: ${(e.message || "the tracker didn't answer").replace(/[.?!]$/, "")}. Try again.`, true); }
      });
    }).catch(() => {});
  }
  const familyPanel = renderFamilyPanel;
  renderFamilyPanel = function () {
    familyPanel();
    const f = panel?.kind === "family" && famById(panel.id);
    const who = f ? f.members.map(g => simsByGuid().get(g)).filter(x => x && f3dAble(x)) : [];
    if (!who.length) return;
    $("#dActions").insertAdjacentHTML("beforeend", `<button class="btn small" type="button" data-studio-scene="${who.map(x => x.guid).join(",")}" title="Pose the household together in Scene">Pose in Studio</button>`);
  };
  // (0.34) a couple's row in Relationships: their possible babies in 3D, beside the Baby planner
  const relsPanel = renderRelsPanel;
  renderRelsPanel = function () {
    relsPanel();
    $("#dBody")?.querySelectorAll("[data-baby-open]").forEach(b => {
      const [a, c] = b.dataset.babyOpen.split(","), A = simsByGuid().get(a), B = simsByGuid().get(c);
      if (!A || !B || !f3dAble(A) || !f3dAble(B)) return;
      b.insertAdjacentHTML("afterend", ` <button class="btn link small" type="button" data-studio-babies="${a},${c}" title="Their possible babies in 3D, in Studio">Their babies in 3D</button>`);
    });
  };
  $("#drawer").addEventListener("click", e => {
    const b = e.target.closest("[data-studio-scene]");
    if (b) Studio.scene({guids: b.dataset.studioScene.split(",")});
    const bb = e.target.closest("[data-studio-babies]");
    if (bb) { const [a, c] = bb.dataset.studioBabies.split(","); openPanel({kind: "faces", a, b: c, mode: "kids", f3dGo: true}); }   // (straight to their possible children in 3D, as the Baby planner's own link does)
  });

  // ---- one 3D context for every face on Faces and Babies (R3)
  // A browser keeps about 16 3D pictures at once and takes the oldest away past that; Babies alone can show 14
  // faces next to Scene's view (the 7.81 blank studio). Here every face of a sheet is drawn by the tracker's own
  // f3dView, unchanged, into one shared off-screen 3D canvas and copied to its place on the page, so a sheet costs
  // one 3D context however many faces it has, and each picture is the same, pixel for pixel. Only plain face
  // sheets share (no options, nothing waiting on it being ready); the bigger view and anything else keep their own.
  const realView = window.f3dView;
  // SH.cur: the shared canvas now in use, {canvas, gl, restored: each of its faces' "given back" handlers, dead}
  const SH = Studio.sheets = {realView, cur: null, views: new Set(), drop: 0,
    get gl() { return SH.cur?.gl || null; }, get canvas() { return SH.cur?.canvas || null; }};
  const sharedGl = () => {
    clearTimeout(SH.drop);
    if (SH.cur && !SH.cur.dead) return SH.cur;
    const c = document.createElement("canvas");
    c.width = 264; c.height = 320;
    // (the same settings as f3dView's own, so the pictures match)
    const cur = {canvas: c, gl: c.getContext("webgl", {antialias: true, alpha: false, preserveDrawingBuffer: true}), restored: new Set(), dead: false, wait: 0};
    if (!cur.gl) return null;
    // Lost: asked back once for all its faces (they keep their last picture meanwhile), and not counted against
    // the few revivals a minute f3dView allows (Scene's own view may need one); still lost a moment later, the
    // next sheet gets a new canvas. Given back: every face on this canvas puts its programs and parts back.
    c.addEventListener("webglcontextlost", e => {
      e.preventDefault();
      clearTimeout(cur.wait);
      cur.wait = setTimeout(() => { if (cur.gl.isContextLost()) cur.dead = true; }, F3D_DEAD_WAIT);
    });
    c.addEventListener("webglcontextrestored", e => { clearTimeout(cur.wait); cur.dead = false; for (const fn of [...cur.restored]) fn(e); });
    SH.cur = cur;
    return cur;
  };
  const MADE = {createBuffer: "deleteBuffer", createTexture: "deleteTexture", createProgram: "deleteProgram", createShader: "deleteShader"};
  const share = (canvas, stage, ref) => {
    const cur = sharedGl(), c2 = canvas.getContext("2d");
    if (!cur || !c2) return realView(canvas, stage, ref);
    const gl = cur.gl;
    let w = 264, h = 320, prog = null, closed = false, onRestored = null;
    const made = [], fns = new Map(), nothing = () => null;
    // the shared context as this face's view sees it: what it makes is noted (freed when it closes), the program
    // it last chose is put back before it draws, and losing the context on close only closes this face. Once closed
    // it does nothing and says it's lost, so a texture arriving late is never put on the card (f3dView checks).
    const glp = new Proxy(gl, {get(t, k) {
      if (closed) return k === "isContextLost" ? () => true : typeof t[k] === "function" ? nothing : t[k];
      if (fns.has(k)) return fns.get(k);
      const v = t[k];
      if (typeof v !== "function") return v;
      let fn = v.bind(t);
      if (MADE[k]) fn = (...a) => { const o = v.apply(t, a); if (o) made.push([MADE[k], o]); return o; };
      else if (k === "useProgram") fn = p => { prog = p; t.useProgram(p); };
      else if (k === "getExtension") fn = name => name === "WEBGL_lose_context" ? {loseContext() {}, restoreContext() {}} : t.getExtension(name);
      fns.set(k, fn);
      return fn;
    }});
    const fake = {
      get width() { return w; }, set width(v) { w = v; },
      get height() { return h; }, set height(v) { h = v; },
      get clientWidth() { return canvas.clientWidth; }, get clientHeight() { return canvas.clientHeight; },
      getContext: () => glp,
      // (its "lost" handler isn't kept: the canvas asks for the context back for all its faces, above)
      // (what it made before the reset went with the old context: only what it makes again is freed later)
      addEventListener: (type, fn) => { if (type === "webglcontextrestored") { onRestored = e => { made.length = 0; fn(e); }; cur.restored.add(onRestored); } },
      replaceWith: (...a) => canvas.replaceWith(...a)};
    const view = realView(fake, stage, ref);
    if (!view) return null;
    canvas.width = w; canvas.height = h;
    const draw = view.draw, close = view.close;
    view.draw = function (...a) {
      if (closed || gl.isContextLost()) return;
      if (cur.canvas.width !== w || cur.canvas.height !== h) { cur.canvas.width = w; cur.canvas.height = h; }
      if (prog) gl.useProgram(prog);
      draw.apply(view, a);
      c2.clearRect(0, 0, w, h); c2.drawImage(cur.canvas, 0, 0);
    };
    view.close = function () {
      if (closed) return;
      close.apply(view);
      closed = true;
      SH.views.delete(view);
      if (onRestored) cur.restored.delete(onRestored);
      if (!gl.isContextLost()) for (const [del, o] of made) gl[del](o);
      made.length = 0;
      // the shared context itself goes a little after its last face (a sheet closes all its faces, then makes new ones)
      if (!SH.views.size) SH.drop = setTimeout(() => {
        if (SH.views.size || SH.cur !== cur) return;
        gl.getExtension("WEBGL_lose_context")?.loseContext();
        SH.cur = null;
      }, 30000);
    };
    view.shared = true;
    SH.views.add(view);
    view.draw(view.yaw, view.tilt, view.zoom, view.lift);
    return view;
  };
  window.f3dView = function (canvas, stage, ref = null, onReady = null, opts = {}) {
    if (onReady || Object.keys(opts || {}).length || !canvas?.getContext) return realView(canvas, stage, ref, onReady, opts);
    return share(canvas, stage, ref);
  };

  // ---- tours and What's new: steps that lit up 3D faces or the Baby planner light up Studio instead
  const redirect = o => {
    if (Array.isArray(o)) return o.forEach(redirect);
    if (!o || typeof o !== "object") return;
    if (typeof o.at === "string") o.at = o.at.replace(/#facesBtn|#babyBtn/g, "#studioBtn");
    if (typeof o.title === "string") o.title = o.title.replace(/^3D [Ff]aces$/, "Studio: Faces").replace(/^Baby planner$/, "Studio: Babies");
    for (const v of Object.values(o)) if (v && typeof v === "object") redirect(v);
  };
  redirect(TOURS); redirect(WHATS_NEW);

  api("/api/studio/info").then(r => {
    Studio.version = r.version;
    if (r.version && r.version !== PAGE_VERSION)
      toast("Studio was updated while it was open: close Start Studio (test) and start it again, or videos and photos may not open.", true);
  }).catch(() => {});
  if (panel?.kind === "faces" || panel?.kind === "baby") renderPanel();   // (already open when this arrived)
  syncRail();
})();
