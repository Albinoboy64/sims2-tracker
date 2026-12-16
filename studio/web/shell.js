/* Sims 2 Tracker Studio, stage 1: the part loaded in every Studio build (studio/studio_server.py serves it).
   index.html loads it only when the tracker says Studio is switched on (studioBoot). Faces and Babies are the
   tracker's own panels (its side bar's Studio group, since Part 7); this adds Studio's own parts from the outside:
   - the side bar: Scene (D) in the Studio group, after Faces and Babies;
   - Pose in Scene on Faces, on Babies' children in 3D, on a Sim's page and on a household page;
   - Babies: photo Sims as parents, and the neighbourhood list beside the heading of both.
   Scene, the full-window part, is in scene.js, loaded only when it's opened. */
"use strict";
(() => {
  if (window.Studio) return;
  const Studio = window.Studio = {version: ""};
  // (0.19) the Studio version these page files are; the server's own is asked for below. A test build left running while
  // it was updated serves new page files from an old program, and things such as picked videos and photos then fail.
  const PAGE_VERSION = "1.07";

  // ---- its styles
  document.head.appendChild(Object.assign(document.createElement("link"), {rel: "stylesheet", href: "/studio/studio.css"}));

  // ---- the side bar: Scene in the Studio group (Part 7: each part opens itself, every time)
  const group = $("#studioGroup") || $("#babyBtn").parentElement;
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="sceneBtn" type="button" data-also="pose picture photo shoot set" title="Pose Sims together, add furniture and take pictures (D)" aria-keyshortcuts="D">`
    + `<span class="ic-slot" data-ic="camera" aria-hidden="true"></span><span class="lbl">Scene</span><kbd aria-hidden="true">D</kbd></button>`);
  drawIcons(group);
  KEYS.d = "sceneBtn";   // (D was the old Birthdays button, a Rotation tab since 7.37)
  $("#bdayBtn")?.removeAttribute("aria-keyshortcuts");
  $("#sceneBtn").onclick = () => { if (data) Studio.scene({}); };
  // (1.07) Videos: the video editor, in Studio's window over Scene
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="videosBtn" type="button" data-also="video editor film movie music video" title="Put clips, pictures, titles and music together into a video">`
    + `<span class="ic-slot" data-ic="video" aria-hidden="true"></span><span class="lbl">Videos</span></button>`);
  drawIcons(group);
  $("#videosBtn").onclick = () => { if (data) Studio.scene({videos: true}); };
  // (Phase 5, P20) Photo Sims: every photo Sim in one list, with what's done to them on their row
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="photosBtn" type="button" data-also="create a sim from a photo share find online likeness" title="Your Sims made from photos: change, share or put in the game">`
    + `<span class="ic-slot" data-ic="person" aria-hidden="true"></span><span class="lbl">Photo Sims</span></button>`);
  drawIcons(group);
  $("#photosBtn").onclick = () => { if (data) openPanel({kind: "photos"}); };
  KIND_BTN.photos = "photosBtn";
  // (Make for the game, stage 1) one screen for everything Studio makes for the game, opened in this page
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="makerBtn" type="button" data-also="recolour colours make-up walls floors paintings tables decor songs radio sims2pack" title="New colours of hair, clothes, furniture and make-up for the game">`
    + `<span class="ic-slot" data-ic="edit" aria-hidden="true"></span><span class="lbl">Make for the game</span></button>`);
  drawIcons(group);
  $("#makerBtn").onclick = () => { if (data) Studio.maker({}); };
  let makerP = null;
  Studio.maker = async (opts = {}) => {
    try {
      makerP ||= script("/studio/maker.js");
      await makerP;
    } catch (e) { makerP = null; return toast(`Couldn't open Make for the game: ${e.message}. Try again.`, true); }
    await window.StudioMaker.open({hood: current, ...opts});
  };
  // (Phase 6) the Lot maker: lots for the game's lot bin, opened in this page (lotmaker.js)
  group.insertAdjacentHTML("beforeend", `<button class="rail-item" id="lotMakerBtn" type="button" data-also="lot check lot history build house home lot bin sims2pack room scan floor plan" title="Make a lot and put it in the game's lot bin">`
    + `<span class="ic-slot" data-ic="building" aria-hidden="true"></span><span class="lbl">Lot maker</span></button>`);
  drawIcons(group);
  $("#lotMakerBtn").onclick = () => { if (data) Studio.lots({}); };
  let lotsP = null;
  Studio.lots = async (opts = {}) => {
    try {
      lotsP ||= script("/studio/lotmaker.js");
      await lotsP;
    } catch (e) { lotsP = null; return toast(`Couldn't open the Lot maker: ${e.message}. Try again.`, true); }
    await window.StudioLots.open({hood: current, ...opts});
  };
  // (Phase 5, P18) a made item from a shared file put in the game from Today: Make for the game's own question and way
  // in (its record and Undo, in Changes to your game); null when the player says no
  Studio.putWaiting = async (id, onBusy) => {
    try {
      makerP ||= script("/studio/maker.js");
      await makerP;
    } catch (e) { makerP = null; return {error: `Couldn't put it in the game: ${e.message}. Try again.`}; }
    return window.StudioMaker.putWaiting(id, current, onBusy);
  };

  // ---- (phase 4.3, 4.4) sharing: one file a friend with the tracker can open, and Export all my Studio work. The
  // server chooses what goes in (studio/sharing.py); photos and video of real people go only when ticked here.
  const shSize = n => n >= 1e9 ? (n / 1e9).toFixed(1) + " GB" : n >= 1e6 ? Math.round(n / 1e6) + " MB" : Math.max(1, Math.round(n / 1e3)) + " KB";
  const shWhy = e => String(e?.message || e || "it didn't answer").replace(/\.$/, "");
  const shList = (head, lines) => lines?.length ? `<h3 class="sh-h">${head}</h3><ul class="sh-list">${lines.map(x => `<li>${esc(x)}</li>`).join("")}</ul>` : "";
  const SH_WHAT = {photo: "A photo Sim to send to a friend who also has the tracker.", scene: "A scene to send to a friend who also has the tracker.",
                   made: "Made items to send to a friend who also has the tracker. Their tracker makes them again from their own game.",
                   video: "A video project to send to a friend who also has the tracker.",
                   lot: "A lot to send to a friend who also has the tracker. Their Lot maker builds it from their own game's walls, floors and things.",
                   all: "One file with all your Studio work, for moving to another PC or keeping safe."};
  // "2026-12-13" -> the date written as the tracker writes dates (vDate, D15); anything else as it is
  const shDate = d => { const m = /^(\d{4})-(\d\d)-(\d\d)/.exec(String(d)); return m ? vDate(new Date(+m[1], +m[2] - 1, +m[3]).getTime() / 1000) : String(d); };
  Studio.share = async (kind, ids = [], made = [], hood = "") => {
    let plan;
    try { plan = await api("/api/studio/share/plan", {kind, ids, made, ...(hood ? {hood} : {})}); } catch (e) { return toast(`Couldn't get it ready to share: ${shWhy(e)}. Try again.`, true); }
    if (plan.error) return toast(plan.error, true);
    const ticks = plan.private.map((p, i) => `<label class="sh-tick"><input type="checkbox" data-sh-key="${esc(p.key)}"${p.ticked ? " checked" : ""}> <span>${esc(p.label)}${p.size ? ` <span class="hint">(${shSize(p.size)})</span>` : ""}</span></label>`).join("");
    const html = `<p>${SH_WHAT[kind] || ""}</p>` + shList("In the file", plan.lines) + shList("Left out", plan.left_out)
      + (ticks ? `<h3 class="sh-h">${kind === "all" ? "Your own photos and video" : "Photos and video of real people"}</h3>${ticks}`
        + `<p class="hint">${kind === "all" ? "This file is for you. It can hold your own photos, so use Share to send things to others." : `Left out unless you tick them. ${esc(plan.hint)}`}</p>` : "")
      + `<p class="hint" id="shSize">About ${shSize(plan.size + plan.private.reduce((n, p) => n + (p.ticked ? p.size : 0), 0))}.</p>`;
    const asked = ask({title: kind === "all" ? "Export all my Studio work" : `Share “${plan.title}”`, html, ok: "Save the file"});
    const box = $("#ask"), on = () => [...box.querySelectorAll("[data-sh-key]")].filter(x => x.checked).map(x => x.dataset.shKey);
    let include = on();
    box.querySelectorAll("[data-sh-key]").forEach(x => x.onchange = () => {
      include = on();
      const n = plan.size + plan.private.reduce((t, p) => t + (include.includes(p.key) ? p.size : 0), 0);
      const el = box.querySelector("#shSize"); if (el) el.textContent = `About ${shSize(n)}.`;
    });
    if (!await asked) return;
    const note = toast("Making the file…", false, 60000);
    let got;
    try { got = await api("/api/studio/share/make", {kind, ids, made, include, ...(hood ? {hood} : {})}); } catch (e) { got = {error: `Couldn't make the file: ${shWhy(e)}. Try again.`}; }
    note?.remove();
    if (got.error) return toast(got.error, true);
    const a = Object.assign(document.createElement("a"), {href: `/api/studio/share/file?token=${got.token}`, download: got.name});
    document.body.append(a); a.click(); a.remove();
    toast(`Saving “${got.name}” (${shSize(got.size)}) where your browser keeps downloads.`, false, 8000);
  };
  // Open a shared file: sent to the tracker in pieces, checked whole, shown, and only added on Add to my Studio
  Studio.openShared = (onDone) => {
    const inp = Object.assign(document.createElement("input"), {type: "file", accept: ".s2tshare,.zip"});
    inp.onchange = async () => {
      const f = inp.files?.[0];
      if (!f) return;
      const PIECE = 2_500_000;
      let token = "", note = toast(`Opening “${f.name}”…`, false, 600000);
      const fail = msg => { note?.remove(); if (token) api("/api/studio/share/upload", {op: "cancel", token}).catch(() => {}); toast(msg, true); };
      try {
        const st = await api("/api/studio/share/upload", {op: "start", size: f.size});
        if (st.error) return fail(st.error);
        token = st.token;
        for (let at = 0; at < f.size; at += PIECE) {
          const buf = new Uint8Array(await f.slice(at, at + PIECE).arrayBuffer());
          let bin = ""; for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode.apply(null, buf.subarray(i, i + 0x8000));
          const r = await api("/api/studio/share/upload", {op: "add", token, at, data: btoa(bin)});
          if (r.error) return fail(r.error);
          if (f.size > 20e6 && note) note.querySelector("span").textContent = `Opening “${f.name}”: ${Math.floor(100 * (at + buf.length) / f.size)}%`;
        }
        const pv = await api("/api/studio/share/read", {token, hood: current});
        note?.remove(); note = null;
        if (pv.error) { token = ""; return toast(pv.error, true); }
        const WORDS = {photo: "Photo Sims", scene: "A scene", made: "Made items", video: "A video project", all: "All of someone's Studio work", lot: "A lot"};
        const html = `<p>${esc(WORDS[pv.kind] || "Studio work")} shared from Sims 2 Tracker ${esc(pv.made_with || "")}${pv.made ? ` on ${esc(shDate(pv.made))}` : ""}.</p>`
          + shList("Will be added to your Studio", pv.adds) + shList("Not on this PC", pv.missing)
          + (pv.made_items ? `<h3 class="sh-h">Made items for your game</h3><p>${pv.made_items === 1 ? "1 made item" : `${pv.made_items} made items`}. ${pv.made_items === 1 ? "It's" : "They're"} made again from your own game's files and checked like everything Studio makes, and go into your game only when you press <b>Put in the game</b> in Make for the game, with Undo.</p>` : "")
          + shList("Left out by the sender", pv.left_out)
          + `<p class="hint">Nothing of yours is replaced: anything already here stays as it is.</p>`;
        if (!await ask({title: `Open “${pv.title || f.name}”`, html, ok: "Add to my Studio"})) { api("/api/studio/share/upload", {op: "cancel", token}).catch(() => {}); return; }
        const got = await api("/api/studio/share/add", {token, hood: current});
        if (got.error) return toast(got.error, true);
        toast(got.added.length ? `Added ${got.added.join(", ")}.` : "Everything in it was here already.", false, 10000);
        onDone?.(got);
      } catch (e) { fail(`Couldn't open the file: ${shWhy(e)}. Try again.`); }
    };
    inp.click();
  };

  // ---- opening a part
  Studio.open = (part, opts = {}) => {
    if (!data) return;
    if (part === "faces") return openPanel({kind: "faces", a: opts.a || "", b: opts.b || ""});
    if (part === "babies") return openPanel({kind: "baby", a: opts.a, b: opts.b});
    if (part === "scene") return Studio.scene(opts);
    if (part === "videos") return Studio.scene({...opts, videos: opts.videos || true});
    if (part === "maker") return Studio.maker(opts);
    if (part === "photos") return openPanel({kind: "photos"});
  };
  // (Phase 5, P20) the Photo Sims page: their face, age, when made, whether they're in this neighbourhood's game (with
  // Undo), and Change, Share, Pose in Scene and Put in the game on each row. Change and Put in the game open the photo
  // window in Scene, where the game's own steps are.
  const PHOTO_AGES_WORDS = {"Young Adult": "Young adult"};
  Studio.photosPanel = async () => {
    const shown = panel, hood = current, gone = () => panel !== shown || current !== hood;
    $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("person")}</span><div class="d-title"><h2 id="dName">Photo Sims</h2><p>Sims made from photos, kept in Studio</p></div>` + closeBtn;
    $("#dActions").innerHTML = `<button class="btn small primary" type="button" id="phNew">New from a photo…</button><button class="btn small" type="button" id="phOpen">Open a shared file…</button>`;
    setTabs([]);
    $("#phNew").onclick = () => Studio.scene({maker: "photo"});
    $("#phOpen").onclick = () => Studio.openShared(() => { if (panel?.kind === "photos") renderPanel(); });
    if (!shown.list) $("#dBody").innerHTML = loadingHtml("Reading your photo Sims");
    let list, inGame;
    try { [list, inGame] = await Promise.all([api("/api/studio/photosims"), api(`/api/studio/photosim/ingame?hood=${encodeURIComponent(hood)}`).catch(() => ({sims: []}))]); }
    catch (e) { if (!gone()) $("#dBody").innerHTML = errorCard("Couldn't read your photo Sims", e, () => !gone() && renderPanel()); return; }
    if (gone()) return;
    shown.list = list.sims || [];
    const sims = shown.list.slice().sort((a, b) => (b.made || 0) - (a.made || 0)), recs = inGame.sims || [];
    if (!sims.length) {
      $("#dBody").innerHTML = `<div class="empty"><h2>No photo Sims yet</h2>Make a Sim from one or more photos of a face, then pose them in Scene, share them or put them in the game.`
        + `<p><button class="btn small primary" type="button" data-ph-new>New from a photo…</button></p></div>`;
      return;
    }
    const name = h => (typeof hoods !== "undefined" && hoods.find(x => x.id === h)?.name) || "this neighbourhood";
    $("#dBody").innerHTML = `<p class="hint">${sims.length === 1 ? "1 photo Sim" : `${sims.length} photo Sims`}. In the game means in ${esc(name(hood))}'s Sim Bin.</p>`
      + `<div class="ph-list">` + sims.map(x => {
        const mine = recs.filter(r => r.tag === x.id), last = mine[mine.length - 1];
        return `<div class="ph-row" data-ph="${esc(x.id)}"><div class="ph-who"><b>${esc(x.name || "A photo Sim")}</b>`
          + `<small>${esc(PHOTO_AGES_WORDS[x.age] || x.age || "Adult")}${x.made ? ` · made ${esc(when(x.made))}` : ""}</small>`
          + `<small>${last ? `In the game${last.state === "pending" ? " (waiting for the game to read it)" : ""} <button class="btn link small" type="button" data-ph-undo="${esc(last.file)}" title="Take them out of the Sim Bin again">Undo</button>` : "Not in the game"}</small></div>`
          + `<div class="ph-acts"><button class="btn small" type="button" data-ph-edit>Change…</button>`
          + (last ? "" : `<button class="btn small" type="button" data-ph-game>Put in the game…</button>`)
          + `<button class="btn small" type="button" data-ph-share>Share…</button><button class="btn small" type="button" data-ph-pose>Pose in Scene</button></div></div>`;
      }).join("") + `</div>`;
  };
  document.addEventListener("click", async e => {
    if (panel?.kind !== "photos") return;
    const t = e.target.closest("[data-ph-new],[data-ph-edit],[data-ph-game],[data-ph-share],[data-ph-pose],[data-ph-undo]");
    if (!t || !$("#dBody").contains(t)) return;
    const id = t.closest("[data-ph]")?.dataset.ph;
    if (t.hasAttribute("data-ph-new")) return Studio.scene({maker: "photo"});
    if (t.hasAttribute("data-ph-edit") || t.hasAttribute("data-ph-game")) return Studio.scene({maker: {photo: id, game: t.hasAttribute("data-ph-game")}});
    if (t.hasAttribute("data-ph-share")) return Studio.share("photo", [id]);
    if (t.hasAttribute("data-ph-pose")) return Studio.scene({photos: [id]});
    if (t.dataset.phUndo) {
      t.disabled = true;
      let got;
      try { got = await api("/api/studio/photosim/ingame/undo", {hood: current, file: t.dataset.phUndo}); } catch (er) { got = {error: `Couldn't undo it: ${shWhy(er)}. Try again.`}; }
      if (got?.error) { t.disabled = false; return toast(got.error, true); }
      toast("Taken out of the game's Sim Bin.");
      if (panel?.kind === "photos") renderPanel();
    }
  });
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
    if (!IN_WINDOW && !Studio.here && toWindow(opts)) return;
    return sceneHere(opts);
  };
  async function sceneHere(opts = {}) {
    try {
      loading ||= script("/studio/s3math.js").then(() => script("/studio/s3view.js")).then(() => script("/studio/gamedance.js")).then(() => script("/studio/scene.js"));
      await loading;
    } catch (e) { loading = null; return toast(`Couldn't open Scene: ${e.message}. Try again.`, true); }
    await window.StudioScene.open(opts);
    if (opts.maker) window.StudioScene.forMaker(opts.maker);   // (from Make for the game: Sims from photos, songs)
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
      try { fetch("/api/studio/autosave", {method: "POST", keepalive: true, headers: {"Content-Type": "application/json"}, body: JSON.stringify({scene: doc})}).catch(() => {}); } catch {}   // (7.88: the window closing can cut it off; not an error)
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

  // (0.22) Faces and Babies show the open neighbourhood's Sims: a list by the heading opens another (the tracker's
  // own neighbourhood switch, as its side bar does)
  const hoodSel = () => typeof hoods !== "undefined" && hoods.length > 1
    ? `<label class="studio-hood"><span class="sr">Neighbourhood</span><select id="studioHood" title="Show another neighbourhood's Sims">${hoods.map(h => `<option value="${esc(h.id)}"${h.id === current ? " selected" : ""}>${esc(h.name)}</option>`).join("")}</select></label>` : "";
  // (Part 7, round 2) on the heading's own line, beside the short name, so the line under it reads in full at 1024 px
  const putHood = part => {
    $("#studioHood")?.closest("label")?.remove();
    const html = hoodSel(), h = $("#dHead #dName");
    if (!html || !h) return;
    let row = h.parentElement;
    if (!row.classList.contains("d-title-row")) { row = document.createElement("div"); row.className = "d-title-row"; h.replaceWith(row); row.append(h); }
    row.insertAdjacentHTML("beforeend", html);
    const el = $("#studioHood");
    if (el) el.onchange = async () => {
      const id = el.value; el.disabled = true;
      try { await select(id); } catch {}
      if (current === id) return Studio.open(part, {});
      el.disabled = false; el.value = current;   // (it didn't open: the list shows the one that's open)
    };
  };
  const simsAndPets = () => new Map([...simsByGuid(), ...(data.pets || []).map(p => [p.guid, p])]);

  // Faces: Pose in Scene beside Their children, with the Sims shown (pets too: Scene poses them)
  const facesPanel = renderFacesPanel;
  renderFacesPanel = function () {
    facesPanel();
    if (panel?.kind !== "faces") return;   // (an old Their children link went on to Babies)
    putHood("faces");
    const all = simsAndPets(), A = all.get(panel.a || ""), B = panel.b ? all.get(panel.b) : null;
    const family = A && !A.species && A.family_id ? data.sims.filter(x => x.family_id === A.family_id && f3dAble(x)) : [];
    const who = () => (panel.hh && family.length > 1 ? [A, ...family.filter(x => x.guid !== A.guid)] : [A, B]).filter(Boolean);
    if (!A || !$("#facesGo")) return;
    $("#facesGo").insertAdjacentHTML("afterbegin", `<button type="button" class="btn small primary" id="studioToScene" title="Pose ${who().length > 1 ? "them together" : "them"} in Scene">Pose in Scene</button>`);
    $("#studioToScene").onclick = () => Studio.scene({guids: who().map(x => x.guid)});
  };

  let photoList = null, photoAsked = null;   // (0.68) the photo Sims; (B, 11 Dec) old enough ones are listed as parents in Babies
  const PARENT_AGES = /^(Teen|Young Adult|Adult|Elder)$/;
  const photoParents = () => (photoList || []).filter(x => PARENT_AGES.test(x.age || "Adult"));
  // Babies: Pose in Scene on their children in 3D, photo Sims as parents, and the two-neighbourhood hint
  const babyPanel = renderBabyPanel;
  renderBabyPanel = function () {
    babyPanel();
    putHood("babies");
    const sims = simsByGuid(), A = sims.get(panel.a || ""), B = sims.get(panel.b || "");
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
      `<p class="hint studio-across" id="studioAcross">For parents from two neighbourhoods, add both in Scene and use Add their possible child there. <button type="button" class="btn link small" id="studioAcrossGo">Pose in Scene</button></p>`);
    $("#studioAcrossGo") && ($("#studioAcrossGo").onclick = () => Studio.scene({}));
    if (photoBabies(sims)) return;
    if (!$("#babyF3d") || !A || !B || A.guid === B.guid || !f3dAble(A) || !f3dAble(B)) return;
    // (step 5) both parents and this roll's child (and twin) in Scene, as Babies has them; any age from there. On the
    // 3D card (Part 7), since it takes this child. (Round 2: a plain button while Show their children in 3D is there,
    // so the card has one main button.)
    $("#babyF3d .f3d-head").insertAdjacentHTML("beforeend", `<button type="button" class="btn small${$("#f3dShow") ? "" : " primary"}" id="studioKidsScene" title="Pose them with this possible child in Scene">Pose in Scene</button>`);
    $("#studioKidsScene").onclick = () => {
      const st = panel.f3d || {}, kid = k => ({a: A.guid, b: B.guid, seed: st.seed || 1, sex: st.sex || (st.style && st.styleSex) || "", style: st.style || "", outfit: st.outfit && st.outfit !== "everyday" ? st.outfit : "",
        oseed: st.oseed || 0, pin: (f3dPinParam(st, A, B) || "").replace(/^-+$/, ""), twins: !!st.twins, firstborn: st.firstborn || "",
        carrier: A.gender === B.gender ? (babyCarrier[[A.guid, B.guid].sort().join()] || "") : "", k});
      Studio.scene({guids: [A.guid, B.guid], kids: [kid("k1"), ...(st.twins && !st.firstborn ? [kid("t1")] : [])]});
    };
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
    // (Phase 5, P20) a photo Sim parent can be shared from here
    const who = x => x.photo ? `<div class="parent"><div><b>${esc(x.name)}</b> <span class="tag">Photo Sim</span> <button class="btn small subtle" type="button" data-baby-share="${esc(x.id.slice(1))}" title="One file to send to a friend with the tracker" aria-label="Share ${esc(x.name)}">Share…</button><small>Genes from their photo's colours</small></div></div>`
      : `<div class="parent">${faceHtml(x.sim)}<div><button class="simlink" data-open-sim="${x.id}">${esc(x.name)}</button> ${whereTag(x.sim)}<small>${esc(genesText(x.sim) || "Genes not known")}</small></div></div>`;
    const young = [P, Q].find(x => x && !x.photo && !PARENT_AGES.test(x.sim.age || ""));
    if (!P || !Q || P.id === Q.id) card.innerHTML = `<p class="hint">Choose two different Sims.</p>`;
    else if (young) card.innerHTML = `<div class="parents">${who(P)}<span class="plus">+</span>${who(Q)}</div><p class="hint">${esc(young.first)} is too young to be a parent. Choose a teen or older Sim.</p>`;
    else card.innerHTML = `<div class="parents">${who(P)}<span class="plus">+</span>${who(Q)}</div>`
      + `<section class="f3d-hero" id="babyPhotoF3d" aria-labelledby="babyPhotoH"><h3 id="babyPhotoH">Their children in 3D</h3>`
      + `<p class="lead">A possible child, made from both faces the way the game mixes them, with the photo Sim's colours as their genes. It opens in Scene, where Another child rolls again.</p>`
      + `<div class="f3d-bar"><button class="btn primary big" id="babyPhotoScene" type="button">Pose in Scene</button></div>`
      + `<p class="hint">Colour chances, face parts and hidden genes need genes from a save, so they're shown only for two Sims from your neighbourhood.</p></section>`;
    // (Part 7) the save Sims' children in 3D and their warnings go: this card takes their place
    if ($("#babyF3d")) { f3dCloseViews(); $("#babyF3d").remove(); }
    $("#dBody .baby-warn")?.remove();
    $("#dBody").querySelector(".baby-card, :scope > p.hint:not(.studio-across)")?.replaceWith(card);
    if (!$("#dBody").contains(card)) $("#dBody").append(card);
    card.querySelectorAll("[data-open-sim]").forEach(b => b.onclick = () => openPanel({kind: "sim", guid: b.dataset.openSim}));
    card.querySelectorAll("[data-baby-share]").forEach(b => b.onclick = () => Studio.share("photo", [b.dataset.babyShare]));
    $("#babyPhotoScene") && ($("#babyPhotoScene").onclick = () => Studio.scene({
      guids: [P, Q].filter(x => !x.photo).map(x => x.id), photos: [P, Q].filter(x => x.photo).map(x => x.id.slice(1)),
      kids: [{a: P.id, b: Q.id, seed: 1 + Math.floor(Math.random() * 1e9), sex: "", style: "", outfit: "", oseed: 0, pin: "",
              carrier: P.sex === Q.sex && P.sex === "m" ? P.id : "", twins: false, firstborn: "", k: "k1"}]}));
    return true;
  }

  // ---- Pose in Scene on a Sim's page and a household page
  const simPanel = renderSimPanel;
  renderSimPanel = function () {
    simPanel();
    const s = simsByGuid().get(panel?.guid || "");
    if (!s || !f3dAble(s) || panel.kind !== "sim") return;
    const btn = $("#dActions").querySelector("[data-faces3d]");
    btn?.insertAdjacentHTML("afterend", `<button class="btn small" type="button" data-studio-scene="${s.guid}" title="Pose ${esc(s.first)} in Scene">Pose in Scene</button>`);
    keptStrip(s);
    madeStrip(s);
  };
  // (step 8, G7) pictures from Scene kept with this Sim: shown on their page, with Remove (and Undo); never in the game.
  // The last answer is drawn straight away and asked again only after 15 s: the page is redrawn at each Live reading
  // and each Similar faces step, and the strip blinked and was asked for every 2 s (part 9).
  let keptLast = null, keptGen = 0;   // {key, kept, at}; keptGen: an answer asked for before a change is dropped (Part 9 review)
  const keptForget = () => { keptLast = null; keptGen++; };
  addEventListener("focus", keptForget);   // back from Scene's window, which may have kept a picture
  function keptStrip(s) {
    const body = $("#dBody");
    if (!body) return;
    const key = current + "|" + s.guid, last = keptLast?.key === key ? keptLast : null;
    if (last) keptDraw(s, body, last.kept);
    if (last && Date.now() - last.at < 15000) return;
    const gen = keptGen;
    api(`/api/studio/kept?hood=${encodeURIComponent(current)}&guid=${s.guid}`).then(r => {
      if (gen !== keptGen) return;
      const kept = r?.kept || [], same = last && JSON.stringify(last.kept) === JSON.stringify(kept);
      keptLast = {key, kept, at: Date.now()};
      if (!same) keptDraw(s, body, kept);
    }).catch(() => {});
  }
  function keptDraw(s, body, kept) {
    if (panel?.kind !== "sim" || panel.guid !== s.guid) return;
    $("#studioKept")?.remove();
    if (!kept.length) return;
    body.insertAdjacentHTML("beforeend", `<section class="studio-kept" id="studioKept" aria-label="Studio pictures"><h3>Studio pictures</h3><div class="studio-kept-row">`
      + kept.map(k => `<figure><a href="/api/studio/picture?id=${k.id}" target="_blank" rel="noopener"><img src="/api/studio/picture?id=${k.id}" alt="A Studio picture of ${esc(s.first)}" loading="lazy"></a>`
        + (k.scene ? `<button type="button" class="btn small" data-studio-openscene="${k.scene}" title="Open the scene this picture came from">Open the scene</button>` : "")
        + `<button type="button" class="btn small" data-studio-unkeep="${k.id}">Remove</button></figure>`).join("") + `</div></section>`);
    body.querySelectorAll("[data-studio-openscene]").forEach(b => b.onclick = () => Studio.scene({scene: b.dataset.studioOpenscene}));   // (0.34)
    body.querySelectorAll("[data-studio-unkeep]").forEach(b => b.onclick = async () => {
      try {
        const got = await api("/api/studio/kept/delete", {id: b.dataset.studioUnkeep, guid: s.guid, hood: current});
        if (got?.error) throw new Error(got.error);
        keptForget();
        b.closest("figure")?.remove();
        if (!body.querySelector("#studioKept figure")) $("#studioKept")?.remove();
        toast("Removed from their page", false, 0, {action: {label: "Undo", run: async () => {
          try { await api("/api/studio/kept/restore", {was: got.was}); keptForget(); if (panel?.guid === s.guid) renderPanel(); }
          catch (e) { toast(`Couldn't put the picture back: ${(e.message || "the tracker didn't answer").replace(/[.?!]$/, "")}. Try again.`, true); }
        }}});
      } catch (e) { toast(`Couldn't remove the picture: ${(e.message || "the tracker didn't answer").replace(/[.?!]$/, "")}. Try again.`, true); }
    });
  }
  // (Phase 5, P10) videos made in the video editor with this Sim in a clip from Scene: beside their Studio pictures,
  // to play, open in the editor, or take off this page (with Undo; the video itself stays). Asked for as the
  // pictures are: the last answer drawn at once, asked again after 15 s.
  let madeLast = null, madeGen = 0;
  const madeForget = () => { madeLast = null; madeGen++; };
  addEventListener("focus", madeForget);   // (back from Scene's window, which may have made one)
  function madeStrip(s) {
    const body = $("#dBody");
    if (!body) return;
    const key = current + "|" + s.guid, last = madeLast?.key === key ? madeLast : null;
    if (last) madeDraw(s, body, last.videos);
    if (last && Date.now() - last.at < 15000) return;
    const gen = madeGen;
    api(`/api/studio/edit/sim?hood=${encodeURIComponent(current)}&guid=${s.guid}`).then(r => {
      if (gen !== madeGen) return;
      const videos = r?.videos || [], same = last && JSON.stringify(last.videos) === JSON.stringify(videos);
      madeLast = {key, videos, at: Date.now()};
      if (!same) madeDraw(s, body, videos);
    }).catch(() => {});
  }
  function madeDraw(s, body, videos) {
    if (panel?.kind !== "sim" || panel.guid !== s.guid) return;
    $("#studioMade")?.remove();
    if (!videos.length) return;
    const html = `<section class="studio-kept" id="studioMade" aria-label="Studio videos"><h3>Studio videos</h3><div class="studio-kept-row">`
      + videos.map(v => `<figure><video src="/api/studio/edit/file?id=${v.id}" preload="metadata" controls aria-label="${esc(v.name || "A video")}"></video><figcaption>${esc(v.name || "A video")}</figcaption>`
        + `<button type="button" class="btn small" data-studio-openvideo="${v.id}" title="Open it in the video editor">Open</button>`
        + `<button type="button" class="btn small" data-studio-unmade="${v.id}" title="Takes it off this page; the video is kept">Remove</button></figure>`).join("") + `</div></section>`;
    const pics = body.querySelector("#studioKept");
    if (pics) pics.insertAdjacentHTML("afterend", html); else body.insertAdjacentHTML("beforeend", html);
    body.querySelectorAll("[data-studio-openvideo]").forEach(b => b.onclick = () => Studio.scene({videos: b.dataset.studioOpenvideo}));
    body.querySelectorAll("[data-studio-unmade]").forEach(b => b.onclick = async () => {
      try {
        const got = await api("/api/studio/edit/offpage", {id: b.dataset.studioUnmade, guid: s.guid, hood: current});
        if (got?.error) throw new Error(got.error);
        madeForget();
        b.closest("figure")?.remove();
        if (!body.querySelector("#studioMade figure")) $("#studioMade")?.remove();
        toast("Removed from their page", false, 0, {action: {label: "Undo", run: async () => {
          try { await api("/api/studio/edit/onpage", {was: got.was}); madeForget(); if (panel?.guid === s.guid) renderPanel(); }
          catch (e) { toast(`Couldn't put the video back: ${(e.message || "the tracker didn't answer").replace(/[.?!]$/, "")}. Try again.`, true); }
        }}});
      } catch (e) { toast(`Couldn't remove the video: ${(e.message || "the tracker didn't answer").replace(/[.?!]$/, "")}. Try again.`, true); }
    });
  }
  const familyPanel = renderFamilyPanel;
  renderFamilyPanel = function () {
    familyPanel();
    const f = panel?.kind === "family" && famById(panel.id);
    const who = f ? f.members.map(g => simsByGuid().get(g)).filter(x => x && f3dAble(x)) : [];
    if (!who.length) return;
    $("#dActions").insertAdjacentHTML("beforeend", `<button class="btn small" type="button" data-studio-scene="${who.map(x => x.guid).join(",")}" title="Pose the household together in Scene">Pose in Scene</button>`);
  };
  // (Phase 5, P4) Pose in Scene on the family tree: the people it shows, set out as a family (tallest at the back);
  // on the Legacy view, the founder and each generation's heir in a row, founder first, as Add a household's legacy
  // line-up does. Close family leaves out those who died or left; a legacy's heirs who died come as ghosts.
  function treeWho() {
    const sims = simsByGuid();
    if (treeMode === "legacy") {
      const lg = [...legacyAuto()].filter(([, v]) => v.role === "Founder" || v.role === "Heir").sort((a, b) => a[1].gen - b[1].gen);
      return {guids: lg.map(([g]) => sims.get(g)).filter(s => s && !s.gone && F3D_AGES.includes(s.age)).map(s => s.guid), layout: "row"};
    }
    const shown = [...new Set([...document.querySelectorAll("#tree [data-node]")].map(n => n.dataset.node))];
    return {guids: shown.map(g => sims.get(g)).filter(s => s && f3dAble(s) && !s.dead && !s.gone).map(s => s.guid).slice(0, 64), layout: "family"};
  }
  const treeBar = document.querySelector("#treeview .tv-bar"), treeShut = document.querySelector("#treeClose");
  if (treeBar && treeShut && !document.querySelector("#treeScene")) {
    treeShut.insertAdjacentHTML("beforebegin", `<button class="btn" id="treeScene" type="button" title="Pose the people shown here together in Scene">Pose in Scene</button>`);
    document.querySelector("#treeScene").onclick = () => {
      const w = treeWho();
      if (!w.guids.length) return toast(treeMode === "legacy" ? "Choose a founder first: their heirs are posed in Scene." : "Nobody here can be posed in Scene.");
      Studio.scene(w);
    };
  }
  // (Part 7: Relationships' "Their babies in 3D" link went: Their children opens Babies, whose 3D is a click away)
  $("#drawer").addEventListener("click", e => {
    const b = e.target.closest("[data-studio-scene]");
    if (b) Studio.scene({guids: b.dataset.studioScene.split(",")});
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

  // ---- the family tour: Scene after Faces and Babies
  const famTour = TOURS.family?.steps, famAt = famTour ? famTour.findIndex(s => s.title === "More") : -1;
  if (famAt >= 0 && !famTour.some(s => s.at === "#sceneBtn"))
    famTour.splice(famAt + 1, 0, {at: "#sceneBtn", title: "Scene", text: "Pose Sims together with the game's furniture, lots and animations, and save pictures. <b>Pose in Scene</b> on Faces, Babies and a Sim's page brings them in. Sims made from a photo are listed in <b>Photo Sims</b>."});
  if (famAt >= 0 && !famTour.some(s => s.at === "#videosBtn"))   // (1.07)
    famTour.splice(famTour.findIndex(s => s.at === "#sceneBtn") + 1, 0, {at: "#videosBtn", title: "Videos", text: "Put Scene clips, music videos, pictures, titles and music together, and save one video. In Scene, <b>Save picture</b> then <b>Add to my video</b> makes a clip."});

  api("/api/studio/info").then(r => {
    Studio.version = r.version;
    if (r.version && r.version !== PAGE_VERSION)
      toast("Studio was updated while it was open: close Start Studio (test) and start it again, or videos and photos may not open.", true);
  }).catch(() => {});
  if (panel?.kind === "faces" || panel?.kind === "baby") renderPanel();   // (already open when this arrived)
  syncRail();
})();
