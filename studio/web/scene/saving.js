  // ---------------------------------------------------------------- saving and opening
  function sceneDoc() {   // the scene object as it's saved: poses written in from the skeletons
    const sc = S.scene;
    return {...sc, sims: sc.sims.map((r, i) => {
      const a = act(i), pose = a?.sk ? {q: a.sk.q.map(x => x.map(c => Math.round(c * 1e5) / 1e5)), t: a.sk.t.map(x => x.map(c => Math.round(c * 1e5) / 1e5)), ...(a.sk.shut ? {shut: true} : {})} : r.pose || null;
      const {oneSpot, ...kept} = r;   // (1.04: asMade's flag isn't saved; a partner that never opened would keep it, and the server refuses it)
      const spot = oneSpotOf(r);   // (1.06 review: a couple half moved is saved on the spot they shared, to be moved again when it opens)
      const {deep, ...place} = {...r.place, ...(spot || {}), ...deepOf(r)};   // (Part 9: a turn past half a circle is saved as its own within one, so it never grows out of range)
      if (Number.isFinite(place.turn) && Math.abs(place.turn) > Math.PI) place.turn = M.wrap(place.turn);
      return {...kept, ...(spot || deep || place.turn !== r.place.turn ? {place} : {}), pose};
    }), items: sc.items.map(it => ({key: it.key, label: it.label || "", place: it.place.off ? (({off, ...p}) => p)(it.place) : it.place, hidden: !!it.hidden, locked: !!it.locked, model: it.model || "", ...(it.dress ? {dress: it.dress} : {})})),
      camera: {...sc.camera, pan: [...sc.camera.pan]}};
  }
  async function autosave(force) {
    if (!S.open && !force) return;
    if (S.playing?.timeline && !force) return;   // (mid-play the places move: kept once it stops)
    if (!S.scene) return;
    if (!S.scene.sims.length && !S.scene.items.length) {   // emptied on purpose: the old one mustn't come back
      if (S.lastAuto !== "empty") try { await api("/api/studio/autosave", {clear: true}); S.lastAuto = "empty"; } catch {}
      return;
    }
    const doc = sceneDoc(), sig = JSON.stringify(doc);
    if (sig === S.lastAuto) return;
    // (plan 302) the first copy of a scene started without opening the last one: the last one goes with the unsaved scenes first
    try { await api("/api/studio/autosave", {scene: doc, ...(S.keepLast ? {aside: true} : {})}); S.lastAuto = sig; S.autoFail = 0; S.keepLast = false; }
    catch (e) {   // (tried again in a few seconds; said once if it keeps failing, so a crash doesn't lose the scene unannounced)
      if (++S.autoFail === 3) toast(`Couldn't keep a copy of this scene: ${(e.message || "the tracker didn't answer").replace(/\.$/, "")}. Try Save.`, true);
    }
  }
  // keep (Part 9): an empty scene opened in place of the last one (another neighbourhood's, or one that couldn't be
  // read) leaves its autosave alone: only emptying a scene on purpose clears it
  // (8.37, item 25) the scene about to be replaced, when it was never saved (or changed since), set aside: it's kept at
  // the top of Open a scene, so a new scene never quietly takes the place of one that wasn't saved
  async function setAside() {
    if (!S.scene || !(S.scene.sims.length || S.scene.items.length) || (S.id && !S.dirty)) return;
    const doc = sceneDoc(), key = JSON.stringify(doc);
    if (key === S.asideKey) return;
    try { await api("/api/studio/unsaved", {scene: doc}); S.asideKey = key; }
    catch (e) { S.keepLast = true; toast(couldnt("keep the scene you had open", e.message), true); }
  }
  async function newScene() {
    if (held()) return;
    if (await openDoc(blank()) && S.open) toast("Started a new scene. To go back to your last one, click the scene's name at the top, then Open or start a scene.", false, 8000);
  }
  async function openDoc(doc, id = "", keep = false) {
    if (held()) return false;   // (0.74: a change still being made would otherwise land in the new scene's Undo)
    await setAside();
    if (held()) return false;
    if (doc.hood && doc.hood !== current) {
      const h = hoods.find(x => x.id === doc.hood);
      if (!h) { toast("Couldn't open that scene: its neighbourhood isn't here any more.", true); return false; }
      const note = toast(`Opening ${h.name}…`);
      await select(doc.hood);
      note?.remove();
      if (current !== doc.hood || !data) { toast(`Couldn't open ${h.name}. The message at the top of the tracker says why.`, true); return false; }
    }
    if (!S.open || held()) return false;   // (closed, or a change started, while it was opening)
    stopPlay();
    clearTimeout(keyStepT); dragStep = null; S.capDraft = null; S.docN = (S.docN || 0) + 1;
    S.scene = {...blank(), ...doc, camera: {...blank().camera, ...doc.camera}};
    cam().cas = casOk(cam().cas);   // (B: Create-a-Sim's camera is kept with the scene it was chosen in)
    S.scene.sims = S.scene.sims.map(r => ({...r, place: {...r.place}, seat: r.seat && {...r.seat}}));
    S.scene.items = S.scene.items.map(r => ({...r, place: {...r.place}}));
    S.actors = S.scene.sims.map(newActor);
    S.items = []; syncItems();
    S.id = id; S.sel = []; S.done = []; S.undone = []; S.dirty = false; S.err = ""; S.keepLast ||= keep; S.lastAuto = S.keepLast && !S.scene.sims.length && !S.scene.items.length ? "empty" : JSON.stringify(doc); S.time = 0;
    S.viewKey = "";
    shell();
    $("#scCv")?.focus({preventScroll: true});   // (the window was rebuilt: keyboard users keep their place)
    await refresh();
    bedOpened();
    missingSay();
    return true;
  }
  // (Phase 5, P14) a scene that names Sims this version of the neighbourhood doesn't have (an older save put back, or
  // a Sim gone from the game) says so once it's open, with the choice to leave them out: one step of Undo
  async function missingSay() {
    const n = S.docN, gone = [];
    for (const r of S.scene.sims) {
      if (r.photo || r.kid) continue;
      const h = hoodOf(r);
      try { await hoodData(h); } catch { continue; }   // (a neighbourhood that can't be read says so on the Sim)
      if (!whoOf(r.guid, h)) gone.push(r);
    }
    if (!gone.length || !S.open || S.docN !== n) return;
    toast(`${gone.length === 1 ? "1 Sim in this scene isn't" : `${gone.length} Sims in this scene aren't`} in this version of the neighbourhood.`, false, 12000,
      {action: {label: gone.length === 1 ? "Leave them out" : "Leave them all out", run: () => leaveOut(gone, n)}});
  }
  async function leaveOut(gone, n) {
    if (!S.open || S.docN !== n) return;
    const keys = new Set(gone.map(r => hoodOf(r) + "|" + r.guid));   // (by who they are: Undo may have copied the records)
    const si = S.scene.sims.map((r, i) => !r.photo && !r.kid && keys.has(hoodOf(r) + "|" + r.guid) && !whoOf(r.guid, hoodOf(r)) ? i : -1).filter(i => i >= 0);
    if (!si.length) return;
    S.sel = si.map(i => "s" + i);
    await removeSel();
  }
  // (Part 7, problem 11) a dialog gives the focus back to the button that opened it (or the picture, if that's gone)
  let dlgFrom = null;
  // o.side (E12): at the side, over the panel, so the Sim it's for stays in sight and the view can still be turned; it
  // closes when they're no longer the one selected (o.who: them). o.end: called as it closes
  let dlgSide = null;
  const dialog = (title, body, wire, o = {}) => {
    dlgSide?.end?.(); dlgSide = null;
    PH.dlgView?.close?.(); PH.dlgView = null;
    const box = $("#scDialog");
    if (!box) return;   // (8.37: Scene closed before a late answer, such as an Undo's, came back)
    const from = document.activeElement;
    if (box.hidden || !box.contains(from)) dlgFrom = from && from !== document.body && !box.contains(from) ? {el: from, id: from.id, menu: from.closest?.(".sc-menu-pop") ? S.menu : ""} : null;
    box.innerHTML = `<div class="sc-dlg" role="dialog"${o.side ? "" : ` aria-modal="true"`} aria-labelledby="scDlgT"><div class="sc-dlg-head"><h3 id="scDlgT">${title}</h3>`
      + `<button type="button" class="x" data-sc-dlg-close aria-label="Close">×</button></div>${body}</div>`;
    box.hidden = false; box.classList.toggle("side", !!o.side); dlgSide = o.side ? o : null;
    box.querySelector("[data-sc-dlg-close]").onclick = closeAsked;
    wire?.(box.querySelector(".sc-dlg"));   // (0.19: the dialog's own box, so what it listens for goes with it when it closes)
    // (2391: the first that shows: Change… for a photo Sim has some hidden first, and the keyboard stayed behind the window)
    ([...box.querySelectorAll("input, select, .btn.primary")].find(x => x.offsetWidth && !x.disabled) || box.querySelector("button"))?.focus();
  };
  // the photo Sim window open with a Sim, or changes to one, that isn't saved
  const photoLeft = () => { const ph = PH.open; return !!($("#scDialog #scPhSteps") && ph?.spec && (ph.id ? photoUnsaved(ph) : ph.untouched !== photoKey(ph))); };
  // (audit of 8.47, item 46) a window opened only for a photo Sim or a song closes with it, rather than leaving an empty Scene
  const shut = () => {
    const leaving = !!PH.leaving, back = S.backTo;   // (2358: something else opens in this window next)
    closeDialog();
    if (leaving) return;
    if (back || S.onlyMaker && window.Studio?.inWindow && !S.scene?.sims.length && !S.scene?.items.length) { close(); if (back) openPanel({kind: back}); }
  };
  // (8.35) × and Esc on the photo Sim window ask before a Sim that isn't saved is lost
  const closeAsked = () => {
    const box = $("#scDialog"), ph = PH.open;
    if (!photoLeft()) return shut();
    const was = box.querySelector("#scPhLeave");
    if (was && !PH.leaving) return was.querySelector("#scPhLeaveKeep")?.focus();
    was?.remove();
    const ask = document.createElement("div");
    ask.className = "banner"; ask.id = "scPhLeave"; ask.setAttribute("role", "alert");
    ask.innerHTML = `⚠ <div><b>${PH.leaving ? "Open something else without saving this Sim?" : "Close without saving?"}</b> ${ph.id ? "Your latest changes aren't saved." : "This Sim isn't saved yet."}<div class="sc-tools"><button type="button" class="btn small primary" id="scPhLeaveKeep">Keep working</button><button type="button" class="btn small" id="scPhLeaveSave">Save and ${PH.leaving ? "go on" : "close"}</button><button type="button" class="btn small" id="scPhLeaveGo">${PH.leaving ? "Go on without saving" : "Close"}</button></div></div>`;
    box.querySelector(".sc-dlg-head").after(ask);
    ask.querySelector("#scPhLeaveKeep").onclick = () => { leftSaid(false); ask.remove(); box.querySelector("[data-sc-dlg-close]")?.focus(); };
    ask.querySelector("#scPhLeaveGo").onclick = () => shut();
    // (plan 264) saved as Save does, then closed; anything that stops the save is said and the window stays
    ask.querySelector("#scPhLeaveSave").onclick = () => {
      ph.thenShut = true;   // (read and cleared by the Save button's own work, which may not start at once: scene/online.js)
      const save = box.querySelector("#scPhSave");
      if (save) save.click(); else { ph.thenShut = false; leftSaid(false); }
    };
    ask.querySelector("#scPhLeaveKeep").focus();
  };
  // (2358) something else asked for while a photo Sim here isn't saved (the tracker's window opens things in this one):
  // asked first, in their window. True when it may go on: nothing was unsaved, or they saved it or let it go
  const leftSaid = yes => { const f = PH.leaving; PH.leaving = null; f?.(yes); };
  const leavePhoto = () => {
    if (!photoLeft()) return Promise.resolve(true);
    leftSaid(false);
    return new Promise(ok => { PH.leaving = ok; closeAsked(); });
  };
  const closeDialog = () => {
    soundStop(); mvStop(); S.backTo = "";
    dlgSide?.end?.(); dlgSide = null;
    PH.onlineEnd?.(); PH.onlineEnd = PH.onlineUnkept = null;   // (Phase 4b, 2c: a try ends with the photo window)
    PH.dlgView?.close?.(); PH.dlgView = null;   // (13 Dec 2026: the photo window's 3D view)
    const box = $("#scDialog"); if (box) { box.hidden = true; box.innerHTML = ""; }
    // (a button redrawn meanwhile is found again by its id; one in a menu that has closed: the menu's own button)
    leftSaid(true);
    const f = dlgFrom; dlgFrom = null;
    const back = f && (f.el?.isConnected && f.el.offsetParent !== null ? f.el : f.menu ? $("#" + f.menu) : f.id ? document.getElementById(f.id) : null);
    (back && back.offsetParent !== null ? back : $("#scCv"))?.focus({preventScroll: true});
  };
  // (8.35) a name left empty is said under the Name box, not as an error; a save under way can't start twice
  function nameAsk(box, sel, what) {
    const inp = box.querySelector(sel);
    let p = box.querySelector(".sc-namehint");
    if (!p) {
      p = Object.assign(document.createElement("p"), {className: "hint sc-namehint", id: "scNameHint"});
      p.setAttribute("role", "status"); (inp.closest(".sc-field") || inp).after(p); inp.setAttribute("aria-describedby", p.id);
    }
    p.textContent = `Give the ${what} a name.`;
    inp.focus();
  }
  function saveBusy(box, on) {
    if (on === undefined) return box.dataset.saving === "1";
    box.dataset.saving = on ? "1" : "";
    box.querySelectorAll(".sc-dlg-end .btn").forEach(b => { b.disabled = on; });
  }
  // (8.35) a scene whose saved copy was deleted meanwhile is saved as a new one next time, not refused for ever
  function sceneSaveErr(e) {
    const m = (e.message || "the tracker didn't answer").replace(/\.$/, "");
    if (/isn't there any more/.test(m)) { S.id = ""; sideAndTop(); return toast("Couldn't save the scene: its saved copy was deleted. Press Save scene to keep it as a new one.", true); }
    toast(couldnt("save the scene", m), true);
  }
  function saveDialog(asNew = false) {
    if (!S.scene.sims.length && !S.scene.items.length) return toast("Add a Sim or a piece of furniture first.");
    if (asNew === true && S.id) return saveNewDialog();
    const names = S.scene.sims.map(r => r.name.split(" ")[0]).filter(Boolean);
    const guess = S.scene.name || (names.length > 2 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names.join(" and ")) || "My scene";
    dialog("Save scene", `<label class="sc-field"><span>Name</span><input type="text" id="scSaveName" maxlength="80" value="${esc(guess)}"></label>`
      + `<p class="hint">Saved scenes are kept in the tracker's data folder, never in the game.</p>`
      + `<div class="sc-dlg-end">${S.id ? `<button type="button" class="btn" id="scSaveAsNew">Save as a new scene</button>` : ""}<button type="button" class="btn primary" id="scSaveGo">${S.id ? "Save" : "Save scene"}</button></div>`, box => {
      const go = async asNew => {
        if (saveBusy(box)) return;   // (8.35: a double click saves once)
        const name = box.querySelector("#scSaveName").value.trim();
        if (!name) return nameAsk(box, "#scSaveName", "scene");
        S.scene.name = name;
        saveBusy(box, true);
        try {
          const r = await api("/api/studio/scene", {id: asNew ? "" : S.id, scene: sceneDoc()});
          S.id = r.id; S.dirty = false; closeDialog(); toast("Saved"); sideAndTop();
        } catch (e) { sceneSaveErr(e); }
        saveBusy(box, false);
      };
      box.querySelector("#scSaveGo").onclick = () => go(false);
      box.querySelector("#scSaveAsNew") && (box.querySelector("#scSaveAsNew").onclick = () => go(true));
      box.querySelector("#scSaveName").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); go(false); } };
    });
  }
  // (Part 7) File, Save as a new scene: a copy under another name; this one stays as it was saved
  function saveNewDialog() {
    const guess = `${S.scene.name || "My scene"} (copy)`.slice(0, 80);
    dialog("Save as a new scene", `<label class="sc-field"><span>Name</span><input type="text" id="scSaveName" maxlength="80" value="${esc(guess)}"></label>`
      + `<p class="hint">The scene saved before stays as it was.</p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="scSaveGo">Save as a new scene</button></div>`, box => {
      const go = async () => {
        if (saveBusy(box)) return;
        const name = box.querySelector("#scSaveName").value.trim();
        if (!name) return nameAsk(box, "#scSaveName", "scene");
        const was = S.scene.name;
        S.scene.name = name;
        saveBusy(box, true);
        try {
          const r = await api("/api/studio/scene", {id: "", scene: sceneDoc()});
          S.id = r.id; S.dirty = false; closeDialog(); toast("Saved"); sideAndTop();
        } catch (e) { S.scene.name = was; sceneSaveErr(e); }
        saveBusy(box, false);
      };
      box.querySelector("#scSaveGo").onclick = go;
      box.querySelector("#scSaveName").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); go(); } };
    });
  }
  // (2392) another name for a saved scene; nothing else of it is changed, and the one open now stays open
  function renameDialog(id, was) {
    dialog("Rename the scene", `<label class="sc-field"><span>Name</span><input type="text" id="scSaveName" maxlength="80" value="${esc(was)}"></label>`
      + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="scSaveGo">Rename</button></div>`, box => {
      const go = async () => {
        if (saveBusy(box)) return;
        const name = box.querySelector("#scSaveName").value.trim();
        if (!name) return nameAsk(box, "#scSaveName", "scene");
        saveBusy(box, true);
        try {
          const r = await api(`/api/studio/scene?id=${id}`);
          await api("/api/studio/scene", {id, scene: {...r.scene, name}});
          if (S.id === id) { S.scene.name = name; sideAndTop(); }
          await openDialog(); toast("Renamed");
        } catch (e) { toast(couldnt("rename the scene", e.message), true); }
        saveBusy(box, false);
      };
      box.querySelector("#scSaveGo").onclick = go;
      box.querySelector("#scSaveName").onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); go(); } };
    });
  }
  async function openDialog() {
    let list = [], aside = [];
    try { [list, aside] = await Promise.all([api("/api/studio/scenes").then(r => r.scenes), api("/api/studio/unsaved").then(r => r.scenes || []).catch(() => [])]); }
    catch (e) { return toast(couldnt("list the saved scenes", e.message), true); }
    const hoodName = id => hoods.find(h => h.id === id)?.name || "another neighbourhood";
    const when = t => `${dayMonth(t)}, ${clock(t)}`;   // (D15: as the tracker writes dates and times)
    const asideHtml = aside.length ? `<ul class="sc-list sc-aside">` + aside.map(x => {   // (8.37, item 25: unsaved ones first)
      const who = x.scene.sims.map(r => r.name).filter(Boolean);
      return `<li class="sc-row"><div><b>Unsaved scene, ${esc(when(x.at / 1000))}</b><small>${esc(who.slice(0, 4).join(", ") || "No Sims")}${who.length > 4 ? ` and ${who.length - 4} more` : ""}`
        + `${x.scene.items.length ? ` · ${x.scene.items.length} piece${x.scene.items.length === 1 ? "" : "s"} of furniture` : ""}${x.scene.hood === current ? "" : " · " + esc(hoodName(x.scene.hood))}</small></div>`
        + `<button type="button" class="btn small primary" data-sc-aside="${x.at}">Open</button>`
        + `<button type="button" class="btn small sq" data-sc-asidedel="${x.at}" aria-label="Delete this unsaved scene" title="Delete this unsaved scene">✕</button></li>`;
    }).join("") + `</ul>` : "";
    dialog("Open a scene", asideHtml + (list.length ? `<ul class="sc-list">` + list.map(s => s.error
        ? `<li class="sc-row bad"><span>${esc(s.error)}</span></li>`
        : `<li class="sc-row"><div><b>${esc(s.name)}</b><small>${esc(s.who.join(", ") || "No Sims")}${s.sims > s.who.length ? ` and ${s.sims - s.who.length} more` : ""}`
          + `${s.items ? ` · ${s.items} piece${s.items === 1 ? "" : "s"} of furniture` : ""} · ${s.hood === current ? "" : esc(hoodName(s.hood)) + " · "}${esc(when(s.saved))}</small></div>`
          + `<button type="button" class="btn small primary" data-sc-open="${s.id}">Open</button>`
          + `<button type="button" class="btn small" data-sc-rename="${s.id}" aria-label="Rename ${esc(s.name)}">Rename</button>`
          + `<button type="button" class="btn small" data-sc-share="${s.id}" title="One file to send to a friend with the tracker">Share</button>`
          + `<button type="button" class="btn small sq" data-sc-del="${s.id}" aria-label="Delete ${esc(s.name)}" title="Delete this saved scene">✕</button></li>`).join("") + `</ul>`
      : `<p class="hint">No saved scenes yet: Save scene keeps the one you're working on.</p>`)
      + `<div class="sc-dlg-end"><button type="button" class="btn" id="scOpenShared" title="A scene, photo Sim or video a friend shared">Open a shared file…</button><button type="button" class="btn" id="scNew">New scene</button></div>`, box => {
      box.querySelectorAll("[data-sc-share]").forEach(b => b.onclick = () => window.Studio?.share("scene", [b.dataset.scShare]));   // (phase 4.3)
      box.querySelectorAll("[data-sc-rename]").forEach(b => b.onclick = () => renameDialog(b.dataset.scRename, list.find(s => s.id === b.dataset.scRename)?.name || ""));   // (2392)
      box.querySelectorAll("[data-sc-aside]").forEach(b => b.onclick = async () => {   // (8.37, item 25)
        const at = +b.dataset.scAside, x = aside.find(y => y.at === at);
        if (!x) return;
        closeDialog();
        // (2392: forgotten only once the copy kept every few seconds is this scene: closed again unchanged, it could be in neither)
        if (await openDoc(x.scene)) { S.dirty = true; S.lastAuto = ""; sideAndTop(); await autosave(true); if (S.lastAuto) api("/api/studio/unsaved", {forget: at}).catch(() => {}); }
      });
      box.querySelectorAll("[data-sc-asidedel]").forEach(b => b.onclick = async () => {
        try { await api("/api/studio/unsaved", {forget: +b.dataset.scAsidedel}); openDialog(); }
        catch (e) { toast(couldnt("forget it", e.message), true); }
      });
      box.querySelector("#scOpenShared").onclick = () => window.Studio?.openShared(() => { PH.sims = null; if ($("#scDialog")?.hidden === false) openDialog(); });
      box.querySelectorAll("[data-sc-open]").forEach(b => b.onclick = async () => {
        try {
          const r = await api(`/api/studio/scene?id=${b.dataset.scOpen}`);
          const prev = S.scene && (S.scene.sims.length || S.scene.items.length) ? {doc: sceneDoc(), id: S.id} : null;
          closeDialog();
          if (await openDoc(r.scene, r.id) && prev && prev.id !== r.id) toast(`Opened ${r.scene.name}.`, false, 0, {action: {label: "Back to the last one", run: () => openDoc(prev.doc, prev.id)}});
        } catch (e) { toast(couldnt("open the scene", e.message), true); }
      });
      box.querySelectorAll("[data-sc-del]").forEach(b => b.onclick = async () => {
        const id = b.dataset.scDel;
        try {
          await api("/api/studio/scene/delete", {id});
          const wasOpen = S.id === id;
          if (wasOpen) S.id = "";
          openDialog();
          toast("Scene deleted", false, 8000, {action: {label: "Undo", run: () => api("/api/studio/scene/restore", {id}).then(() => { if (wasOpen && !S.id) S.id = id; if ($("#scDialog")?.hidden === false) openDialog(); }).catch(e => toast(couldnt("put it back", e.message), true))}});
        } catch (e) { toast(couldnt("delete the scene", e.message), true); }
      });
      box.querySelector("#scNew").onclick = () => {
        const prev = S.scene.sims.length || S.scene.items.length ? {doc: sceneDoc(), id: S.id} : null;
        closeDialog(); openDoc(blank());
        if (prev) toast("Started a new scene.", false, 0, {action: {label: "Back to the last one", run: () => openDoc(prev.doc, prev.id)}});
      };
    });
  }
  // the picture, at least 1080 pixels tall, drawn again off-screen with the same camera (no handles)
  // (G7) a copy kept in the tracker's data folder, shown on each pictured Sim's page; never written to the game
  async function keepPicture(out, have) {
    const people = have.filter(a => a.sim && !isKid(a) && !a.rec.photo);
    if (!people.length) return 0;
    const k = Math.min(1, 2048 / Math.max(out.width, out.height)), small = document.createElement("canvas");
    small.width = Math.round(out.width * k); small.height = Math.round(out.height * k);
    small.getContext("2d").drawImage(out, 0, 0, small.width, small.height);
    const jpeg = await new Promise(r => small.toBlob(r, "image/jpeg", 0.88));
    const data64 = await blobB64(jpeg);   // (kept with each Sim's page in their own neighbourhood)
    for (const h of new Set(people.map(a => hoodOf(a.rec)))) await api("/api/studio/keep", {data: data64, guids: [...new Set(people.filter(a => hoodOf(a.rec) === h).map(a => a.sim.guid))], hood: h, ...(S.id ? {scene: S.id} : {})});   // (0.34: the saved scene it came from)
    return people.length;
  }
  // (0.25) the tracker's own free-space check (always leaving room for the game to save) before a big file goes to
  // Downloads; false (with the reason shown) when there isn't room
  async function spaceFor(mb, what) {
    try {
      const r = await api(`/api/studio/space?mb=${Math.ceil(mb)}&what=${encodeURIComponent(what)}`);
      if (r?.error) { S.err = r.error; sideAndTop(); return false; }
    } catch {}   // (the check itself failing never stops the player)
    return true;
  }
  async function photo(o = {size: "1080", fmt: "png"}) {
    const have = shown(), its = drawnItems();
    if (!have.length && !its.length) return toast("Add a Sim or a piece of furniture first.");
    if (!S.view) return toast("Couldn't save the picture: the 3D view isn't ready yet. Try again in a moment.", true);   // (8.35)
    if ((o.size === "2160" || (o.size === "custom" && o.h > 1440)) && !await spaceFor(o.fmt === "png" ? 80 : 20, "this picture")) return;
    const cv = $("#scCv"), ids = new Set();
    const walk = o => { if (Array.isArray(o)) o.forEach(walk); else if (o && typeof o === "object") for (const [k, v] of Object.entries(o)) {
      if (k === "tex" || k === "coat") (Array.isArray(v) ? v.flat(2) : [v]).forEach(t => typeof t === "string" ? ids.add(t) : walk(t)); else if (k !== "pos" && k !== "uv" && k !== "tri") walk(v); } };
    walk([have.map(a => a.stage), its.map(it => it.stage)]);
    busy("Making the picture");
    let blob = null, keepOut = null;
    try {
      await Promise.all([...ids].map(f3dTex));
      // drawn big enough that the frame (or the whole view) is at least 1080 pixels tall, then cut to the frame
      const fr = frameRect(), tall = o.size === "window" ? fr.h * (cv.height / cv.clientHeight) : o.size === "custom" ? o.h : +o.size || 1080;
      const k = Math.min(tall / fr.h, 8192 / Math.max(cv.clientWidth, cv.clientHeight));   // (as tall as asked, within what a graphics card draws)
      const w = Math.round(cv.clientWidth * k), h = Math.round(cv.clientHeight * k), big = document.createElement("canvas");
      const c = {...S.view.camera}, vz = S.view.zoom, vl = S.view.lift, vp = [...S.view.pan];
      let done; const ready = new Promise(r => { done = r; });
      const v2 = S3View(big, [...have.map(a => a.stage), ...its.map(it => it.stage)], {backdrop: backdropOf, size: [w, h], onReady: () => done(), frame: S.view.frame, shadows: () => !S.scene.noshadows,
                        ghost: k => k < have.length ? ghostOfActor(have[k]) : null,   // (this view numbers them in order, not by the scene view's slots)
                        places: [...have.map(a => a.rec.place), ...its.map(it => it.rec.place)], lot: lotView, gaps: hiddenTubs, wide: () => !!lotInfo()});   // (328: a lot's walls as they show)
      if (!v2) throw new Error("this window can't use the PC's graphics");
      heldFollow(v2, k => { const j = have[k] ? its.indexOf(have[k].held) : -1; return j >= 0 ? have.length + j : undefined; }, it => { const j = its.indexOf(it); return j >= 0 ? have.length + j : undefined; });
      try {
      await Promise.race([ready, new Promise(r => setTimeout(r, 4000))]);
      await new Promise(r => setTimeout(r, 150));
      lightUp(v2);
      have.forEach((a, k) => {
        if (a.shown) { if (a.shown.face) v2.express(a.shown.face, k); v2.poseActor(k, a.shown.bones); return; }
        if (a.sk) { const sk = a.rec.look ? looking(a) : a.sk; v2.poseActor(k, M.bonesOf(sk, M.world(sk))); }
        v2.express(faceWeights(a), k);
      });
      v2.draw(c.yaw, c.tilt, vz, vl, vp);
      const out = document.createElement("canvas");
      out.width = Math.round(fr.w * k); out.height = Math.round(fr.h * k);
      // (the effects and captions as the screen shows them, at this size)
      compose(big, out.getContext("2d"), out.width, out.height, {sx: Math.round(fr.x * k), sy: Math.round(fr.y * k), sw: out.width, sh: out.height, frame: fr});
      blob = await new Promise(r => out.toBlob(r, o.fmt === "jpg" ? "image/jpeg" : "image/png", 0.92));
      if (o.keep) keepOut = out;
      } finally { v2.close(); }
      if (!blob) throw new Error("the picture came out empty");
      if (o.story) {   // (0.36: a shot for the story page, kept while Scene is open, not downloaded)
        // (a data URL: the page's rules show pictures from the tracker or data: only, not blob:)
        const url = await new Promise((ok, no) => { const f = new FileReader(); f.onload = () => ok(f.result); f.onerror = () => no(new Error("the shot couldn't be kept")); f.readAsDataURL(blob); });
        STORY.shots.push({url, caption: ""});
        busy("");
        toast(`Added to the story page (${STORY.shots.length} of ${STORY_MAX}).`, false, 0, {action: {label: "Open the story page", run: storyDialog}});
        return;
      }
      const l = document.createElement("a");
      l.href = URL.createObjectURL(blob);
      l.download = `${S.scene.name || sceneTitle()}.${o.fmt === "jpg" ? "jpg" : "png"}`.replace(/[^\p{L}\p{N} .'-]/gu, "");
      document.body.appendChild(l); l.click(); l.remove();
      setTimeout(() => URL.revokeObjectURL(l.href), 4000);
      toast(savingNote(l.download));
    } catch (e) { toast(couldnt("save the picture", e.message || ""), true); }
    busy("");
    if (keepOut) {
      try { if (await keepPicture(keepOut, have)) toast("Kept on their pages too."); }
      catch (e) { toast(couldnt("keep the picture on their pages", e.message || "the tracker didn't answer"), true); }
    }
  }

  // ---------------------------------------------------------------- pictures and videos (step 8)
  // Camera effects (G14): the game's cinematic camera has bloom, vignette, film grain and letterbox settings on its
  // post-processing material ("cameraBloom", "cameraVignette", "camerafilmgrain", "cameraletterbox", read at
  // Code.c:2504062), keyed differently in each cinematic's own camera animation ("cinecam", Sims00.package), so the
  // amounts here are ours. Plus colour looks (ours). The same picture is made
  // live over the 3D view, for Photo and for videos, with the captions on top.
  const LOOKS = [["", "As it is"], ["warm", "Warm"], ["cool", "Cool"], ["bw", "Black and white"], ["old", "Old photo"]];
  const LOOK_FILTER = {warm: "sepia(0.22) saturate(1.18) hue-rotate(-8deg)", cool: "saturate(0.92) hue-rotate(12deg) brightness(1.02)",
                       bw: "grayscale(1) contrast(1.08)", old: "sepia(0.75) contrast(0.9) brightness(1.05) saturate(0.85)"};
  const fxOf = () => S.scene.fx || {};
  const fxOn = () => { const f = fxOf(); return !!(f.look || f.bloom || f.vignette || f.grain || f.letterbox || (S.scene.captions || []).length); };
  let grainPat = null;
  function compose(src, ctx, w, h, opts = {}) {
    const f = fxOf();
    ctx.save();
    ctx.filter = LOOK_FILTER[f.look] || "none";
    ctx.drawImage(src, opts.sx || 0, opts.sy || 0, opts.sw || src.width, opts.sh || src.height, 0, 0, w, h);
    ctx.filter = "none";
    if (f.bloom) {   // the light parts glowing: a soft, brightened copy laid over the top
      ctx.globalCompositeOperation = "screen"; ctx.globalAlpha = 0.32;
      ctx.filter = `blur(${Math.max(2, Math.round(w * 0.012))}px) brightness(1.15) ${LOOK_FILTER[f.look] || ""}`;
      ctx.drawImage(src, opts.sx || 0, opts.sy || 0, opts.sw || src.width, opts.sh || src.height, 0, 0, w, h);
      ctx.filter = "none"; ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
    }
    // (live with a frame guide on: the vignette and letterbox inside the frame, where Photo puts them)
    const R = opts.live && S.scene.guide ? (fr => ({x: fr.x * opts.scale, y: fr.y * opts.scale, w: fr.w * opts.scale, h: fr.h * opts.scale}))(frameRect()) : {x: 0, y: 0, w, h};
    if (f.vignette) {   // darker towards the corners
      const g = ctx.createRadialGradient(R.x + R.w / 2, R.y + R.h / 2, Math.min(R.w, R.h) * 0.35, R.x + R.w / 2, R.y + R.h / 2, Math.hypot(R.w, R.h) / 2);
      g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,0.55)");
      ctx.fillStyle = g; ctx.fillRect(R.x, R.y, R.w, R.h);
    }
    if (f.grain) {
      if (!grainPat) {
        const n = document.createElement("canvas"); n.width = n.height = 128;
        const nc = n.getContext("2d"), img = nc.createImageData(128, 128);
        let z = 0x2545F491; for (let i = 0; i < img.data.length; i += 4) { z ^= z << 13; z ^= z >>> 17; z ^= z << 5; const v = (z >>> 0) % 256; img.data.set([v, v, v, 40], i); }   // (seeded: a music video carried on later keeps the same grain)
        nc.putImageData(img, 0, 0); grainPat = n;
      }
      ctx.globalCompositeOperation = "overlay"; ctx.fillStyle = ctx.createPattern(grainPat, "repeat"); ctx.fillRect(0, 0, w, h);
      ctx.globalCompositeOperation = "source-over";
    }
    if (f.letterbox) { ctx.fillStyle = "#000"; const b = Math.round(R.h * 0.1); ctx.fillRect(R.x, R.y, R.w, b); ctx.fillRect(R.x, R.y + R.h - b, R.w, b); }
    drawCaptions(ctx, w, h, opts);
    ctx.restore();
  }
  // the live picture: drawn over the 3D view whenever there's an effect or a caption
  function fxLive() {
    const fx = $("#scFx"), cv = $("#scCv");
    if (!fx || !cv) return;
    const on = fxOn() && !!S.view;
    fx.hidden = !on;
    placeCaptions();
    if (!on) return;
    if (fx.width !== cv.width || fx.height !== cv.height) { fx.width = cv.width; fx.height = cv.height; }
    fx.style.width = cv.style.width; fx.style.height = cv.style.height;
    compose(cv, fx.getContext("2d"), fx.width, fx.height, {scale: cv.width / (cv.clientWidth || cv.width), live: true});
  }

  // Captions and bubbles (G6): text on the picture, a speech or thought bubble pointing at a Sim. Each is placed by
  // the middle of its box as a share of the picture (x, y from 0 to 1), so it lands in the same place in Photo.
  const CAPTION_KINDS = [["caption", "Caption"], ["speech", "Speech bubble"], ["thought", "Thought bubble"]];
  const capsOf = () => S.scene.captions || [];
  const capText = v => String(v || "").replace(/\t/g, " ").replace(/[\x00-\x08\x0b-\x1f]/g, "").slice(0, 200);   // (a pasted tab or control character never stops a save)
  function headPx(guid) {   // where a Sim's head is on the picture, in CSS pixels, or null
    const j = S.scene.sims.findIndex(r => r.guid === guid), a = j >= 0 && act(j);
    if (!a?.sk || a.slot === undefined || !S.view) return null;
    const i = a.sk.at.head; if (i === undefined) return null;
    const t = a.shown?.sk ? M.world(a.shown.sk)[i].t : a.shown?.bones?.[a.sk.num[i]]?.t || M.world(a.sk)[i].t;   // (as it plays: the bones shown)
    const p = S.view.project([t[0], t[1], t[2] + 0.12], a.slot);
    return p && p.depth > 0.01 ? p : null;   // (Part 9: a head behind the camera has no place on the picture)
  }
  // (plan 259) a caption's lines as typed, each broken where it would run off the picture (a long word, wherever it must)
  function capLines(ctx, text, most) {
    const out = [];
    for (const typed of String(text || "").split("\n").slice(0, 4)) {
      let line = "";
      for (let word of typed.split(" ")) {
        if (line && ctx.measureText(line + " " + word).width > most) { out.push(line); line = ""; }
        while (ctx.measureText(word).width > most && word.length > 1) {
          let k = word.length - 1;
          while (k > 1 && ctx.measureText(word.slice(0, k)).width > most) k--;
          out.push(word.slice(0, k)); word = word.slice(k);
        }
        line = line ? line + " " + word : word;
      }
      out.push(line);
    }
    return out;
  }
  const CAP_AT = new Map();
  function drawCaptions(ctx, w, h, opts = {}) {
    const list = capsOf();
    if (!list.length) return;
    const cv = $("#scCv"), cw = cv?.clientWidth || w, ch = cv?.clientHeight || h;
    // (in Photo the picture is the frame cut out of the view: places are mapped into it)
    const fr = opts.frame || {x: 0, y: 0, w: cw, h: ch}, sx = w / fr.w, sy = h / fr.h;
    const font = Math.max(12, Math.round(18 * sx));
    ctx.font = `600 ${font}px "Segoe UI", system-ui, sans-serif`; ctx.textBaseline = "middle"; ctx.textAlign = "center";
    for (const c0 of list) {
      const c = S.capDraft?.id === c0.id ? {...c0, text: S.capDraft.text} : c0;
      const lines = capLines(ctx, c.text, w * 0.86 - font * 1.4), tw = Math.max(...lines.map(l => ctx.measureText(l).width), font * 2);
      const bw = tw + font * 1.4, bh = lines.length * font * 1.3 + font * 0.8;
      // (plan 259: a wide one is kept inside the picture; one placed off this frame altogether stays off it)
      const x0 = (c.x * cw - fr.x) * sx, y0 = (c.y * ch - fr.y) * sy, wide = c.kind === "thought" ? bw * 0.6 : bw / 2, high = c.kind === "thought" ? bh * 0.75 : bh / 2;
      const inside = (v, half, most) => v < 0 || v > most ? v : 2 * half >= most ? most / 2 : Math.max(half, Math.min(most - half, v));
      const x = inside(x0, wide, w), y = inside(y0, high, h);
      if (!opts.frame && !opts.headShare) CAP_AT.set(c.id, [x / w, y / h]);   // (its handle goes where it's drawn: placeCaptions)
      if (c.kind === "caption") {
        ctx.fillStyle = "rgba(0,0,0,0.55)"; roundRect(ctx, x - bw / 2, y - bh / 2, bw, bh, font * 0.3); ctx.fill();
        ctx.fillStyle = "#fff";
      } else {
        // (1.05: opts.headShare, a picture drawn elsewhere (a music video): where the Sim's head is there, as shares)
        const hs = c.who && opts.headShare ? opts.headShare(c.who) : null, hp = hs ? {x: hs.x * cw, y: hs.y * ch} : c.who && !opts.headShare && headPx(c.who);
        ctx.fillStyle = "#fff"; ctx.strokeStyle = "#222"; ctx.lineWidth = Math.max(1.5, 2 * sx);
        if (hp) {   // the tail: to the Sim's head (a speech bubble), or little circles (a thought)
          const hx = (hp.x - fr.x) * sx, hy = (hp.y - fr.y) * sy, ax = x, ay = y + (hy > y ? bh / 2 : -bh / 2);
          if (c.kind === "speech") {
            const dx = hx - ax, dy = hy - ay, L = Math.hypot(dx, dy) || 1, nx = -dy / L * font * 0.45, ny = dx / L * font * 0.45;
            const ex = ax + dx * 0.75, ey = ay + dy * 0.75;
            ctx.beginPath(); ctx.moveTo(ax + nx, ay + ny); ctx.lineTo(ex, ey); ctx.lineTo(ax - nx, ay - ny); ctx.closePath(); ctx.fill(); ctx.stroke();
          } else {
            for (const [f, r] of [[0.35, 0.28], [0.6, 0.18], [0.8, 0.1]]) { ctx.beginPath(); ctx.arc(ax + (hx - ax) * f, ay + (hy - ay) * f, font * r, 0, 2 * Math.PI); ctx.fill(); ctx.stroke(); }
          }
        }
        ctx.beginPath();
        if (c.kind === "thought") ctx.ellipse(x, y, bw * 0.6, bh * 0.75, 0, 0, 2 * Math.PI); else roundRect(ctx, x - bw / 2, y - bh / 2, bw, bh, font * 0.7);
        ctx.fill(); ctx.stroke();
        ctx.fillStyle = "#111";
      }
      lines.forEach((l, k) => ctx.fillText(l, x, y + (k - (lines.length - 1) / 2) * font * 1.3));
    }
  }
  function roundRect(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }
  // invisible handles over each caption, to drag it into place
  function placeCaptions() {
    const box = $("#scCaps"), cv = $("#scCv");
    if (!box || !cv) return;
    const list = capsOf(), key = list.map(c => c.id).join(",");
    if (box.dataset.key !== key) {
      box.dataset.key = key;
      box.innerHTML = list.map(c => `<button type="button" class="sc-cap" data-sc-cap="${c.id}" title="Drag to move it" aria-label="Move the ${esc(c.kind === "caption" ? "caption" : "bubble")}"></button>`).join("");
      box.querySelectorAll("[data-sc-cap]").forEach(b => b.onpointerdown = e => {
        e.preventDefault(); e.stopPropagation(); try { b.setPointerCapture(e.pointerId); } catch {}
        if (!capsOf().some(x => x.id === b.dataset.scCap)) return;
        if (!dragStart(["bg"])) return;
        S.scene.captions = capsOf().map(x => ({...x}));   // (its own copies: history keeps the ones from before)
        const c = capsOf().find(x => x.id === b.dataset.scCap);
        const r = cv.getBoundingClientRect();
        b.onpointermove = ev => { c.x = Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width)); c.y = Math.min(1, Math.max(0, (ev.clientY - r.top) / r.height)); fxLive(); };
        b.onpointerup = b.onpointercancel = () => { b.onpointermove = null; dragEnd(); };
      });
    }
    for (const b of box.children) {
      const c = list.find(x => x.id === b.dataset.scCap); if (!c) continue;
      const at = CAP_AT.get(c.id) || [c.x, c.y];
      b.style.left = (at[0] * 100) + "%"; b.style.top = (at[1] * 100) + "%";
    }
  }
  async function addCaption(kind) {
    if (capsOf().length >= 10) return toast("A scene can have up to 10 captions and bubbles.");
    const who = selSims().length === 1 ? simRec(selSims()[0]).guid : (S.scene.sims[0]?.guid || "");
    await change(["bg"], () => {
      S.scene.captions = [...capsOf(), {id: Math.random().toString(16).slice(2, 10), kind, text: kind === "caption" ? "A caption" : kind === "speech" ? "Hello" : "Hmm…",
                                        x: 0.5, y: kind === "caption" ? 0.88 : 0.18, who: kind === "caption" ? "" : who}];
    });
    sideAndTop(); draw();
  }
  const captionsHtml = () => capsOf().map((c, n) => `<div class="sc-capedit" data-sc-capid="${c.id}">`
      + field(n ? `${CAPTION_KINDS.find(k => k[0] === c.kind)?.[1] || "Caption"} ${n + 1}` : (CAPTION_KINDS.find(k => k[0] === c.kind)?.[1] || "Caption"),
              `<textarea rows="2" maxlength="200" id="scCapText-${esc(c.id)}" data-sc-captext="${c.id}" aria-label="Its words" aria-describedby="scCapMost">${esc(S.capDraft?.id === c.id ? S.capDraft.text : c.text)}</textarea>`)
      + (c.kind !== "caption" ? field("Pointing at", `<select data-sc-capwho="${c.id}"><option value="">No one</option>${S.scene.sims.map((r, j) => `<option value="${esc(r.guid)}"${r.guid === c.who ? " selected" : ""}>${esc(who(j))}</option>`).join("")}</select>`) : "")
      + `<button type="button" class="btn small" data-sc-capdel="${c.id}">Remove</button></div>`).join("")
    + `<div class="sc-tools">${CAPTION_KINDS.map(([k, t]) => `<button type="button" class="btn small" data-sc-capadd="${k}">Add a ${t.toLowerCase()}</button>`).join("")}</div>`
    + `<p class="hint">Drag one on the picture to move it; saved pictures and videos show them as they are.${capsOf().length ? ` <span id="scCapMost">Each can be up to 200 characters.</span>` : ""}</p>`;
  const effectsHtml = () => { const f = fxOf(); return field("Look", `<select id="scFxLook">${LOOKS.map(([k, t]) => `<option value="${k}"${(f.look || "") === k ? " selected" : ""}>${t}</option>`).join("")}</select>`)
    + [["bloom", "Bloom"], ["vignette", "Vignette"], ["grain", "Film grain"], ["letterbox", "Letterbox"]].map(([k, t]) => `<label class="sc-check"><input type="checkbox" data-sc-fx="${k}"${f[k] ? " checked" : ""}> ${t}</label>`).join("")
    + `<p class="hint">As the game's cinematic camera has them; the amounts are Studio's.</p>`; };

  // Photo (step 8): a size, PNG or JPG, and whether to keep it with the Sims in it (G7)
  const SIZES = [["window", "As the window"], ["1080", "1080p (1080 pixels tall)"], ["2160", "4K (2160 pixels tall)"], ["custom", "Another height…"]];
  // the height a size gives, shown greyed out beside it (1.04: it showed the custom 1440 whatever was chosen)
  const sizeH = (size, own) => size === "custom" ? own || 1440 : size === "window" ? (fr => Math.round(fr.h * ($("#scCv").height / ($("#scCv").clientHeight || 1))))(frameRect()) : +size || 1080;
  function pictureDialog() {   // (the picture saved from the scene; photoDialog is a Sim from a photo)
    const have = shown();
    if (!have.length && !drawnItems().length) return toast("Add a Sim or a piece of furniture first.");
    if (!S.view) return toast("Couldn't save the picture: the 3D view isn't ready yet. Try again in a moment.", true);
    const p = store.get("scPhoto", {size: "1080", fmt: "png", h: 1440});
    const keepable = have.filter(a => a.sim && !isKid(a) && !a.rec.photo);   // (photo Sims have no page in the tracker)
    // (Part 7) one box for a picture or a video: what's playing, one loop (Record one loop before), or the timeline
    // (8.37, item 29) it opens on A video when the timeline has movement (copied moves, two or more poses, a camera path)
    const moving = S.scene.sims.some(r => r.motion || (r.keys || []).length > 1) || !!S.scene.camtrack;
    const loop = !!S.playing?.loopMs && !S.playing.rec, kind = moving ? "video" : loop ? store.get("scSaveKind", "picture") : "picture";
    const vidOpts = (loop ? `<option value="loop">What's playing, one loop</option>` : "") + `<option value="timeline">The timeline, played once</option>`;
    dialog("Save picture or video", `<div class="sc-seg" role="group" aria-label="Save">`
        + `<button type="button" class="chip-btn${kind === "picture" ? " on" : ""}" data-sc-kind="picture" aria-pressed="${kind === "picture"}">A picture</button>`
        + `<button type="button" class="chip-btn${kind === "video" ? " on" : ""}" data-sc-kind="video" aria-pressed="${kind === "video"}">A video</button></div>`
      + `<div id="scPPic"${kind === "picture" ? "" : " hidden"}>`
      + field("Size", `<select id="scPSize">${SIZES.map(([k, t]) => `<option value="${k}"${p.size === k ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + `<div id="scPHBox"${p.size === "custom" ? "" : " hidden"}>${field("Height in pixels", `<input type="number" id="scPH" min="200" max="4320" step="10" value="${sizeH(p.size, p.h)}">`)}</div>`
      + field("Format", `<select id="scPFmt"><option value="png"${p.fmt !== "jpg" ? " selected" : ""}>PNG (sharpest)</option><option value="jpg"${p.fmt === "jpg" ? " selected" : ""}>JPG (smaller file)</option></select>`)
      + (keepable.length ? `<label class="sc-check"><input type="checkbox" id="scPKeep"${p.keep ? " checked" : ""}> Keep it with ${esc(keepable.length > 2 ? "the Sims in it" : keepable.map(a => a.sim.first).join(" and "))} too</label>` : "")
      + `<p class="hint">It goes to Windows' Downloads folder; kept pictures also show on each Sim's page, never in the game.</p>`
      + `<div class="sc-dlg-end">${STORY.shots.length ? `<button type="button" class="btn" id="scPStory">Story page (${STORY.shots.length})…</button>` : ""}`
      + `<button type="button" class="btn" id="scPAdd" title="Collect this shot for a page of several, with captions"${STORY.shots.length >= STORY_MAX ? " disabled" : ""}>Add to a story page</button>`
      + `<button type="button" class="btn" id="scPVe" title="Hold this picture still as a clip of your video">Add to my video</button>`
      + `<button type="button" class="btn primary" id="scPGo">Save picture</button></div></div>`
      + `<div id="scPVid"${kind === "video" ? "" : " hidden"}>` + field("What to record", `<select id="scPVWhat">${vidOpts}</select>`)
      + `<p class="hint">${loop ? "One run of what's playing, or the timeline from the start, as a clip in Windows' Downloads folder." : "The timeline from the start, as a clip in Windows' Downloads folder. Play a move or interaction first to record one loop of it."} For a finished video with titles and music, use Add to my video.</p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn" id="scPVVe" title="Draw it as a clip of a video you're putting together">Add to my video</button>`
      + `<button type="button" class="btn primary" id="scPVGo">Record a clip</button></div></div>`, box => {
      box.querySelectorAll("[data-sc-kind]").forEach(b => b.onclick = () => {
        const k = b.dataset.scKind;
        box.querySelectorAll("[data-sc-kind]").forEach(x => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", String(x === b)); });
        box.querySelector("#scPPic").hidden = k !== "picture"; box.querySelector("#scPVid").hidden = k !== "video";
        store.set("scSaveKind", k);
      });
      // (1.07) a clip of the player's video, drawn frame by frame (videomake.js)
      const toVideo = kind => async () => {
        closeDialog();
        try { await veLoad(); } catch (e) { return toast(couldnt("open the video editor", e.message), true); }
        window.StudioVideoMake.addDialog(kind);
      };
      box.querySelector("#scPVe").onclick = toVideo("still");
      box.querySelector("#scPVVe").onclick = () => toVideo(box.querySelector("#scPVWhat").value === "loop" ? "playing" : "timeline")();
      box.querySelector("#scPVGo").onclick = async () => {
        const what = box.querySelector("#scPVWhat").value;
        closeDialog();
        if (what === "loop") return recordLoop();
        stopPlay();
        if (!S.anim) { S.anim = true; sideAndTop(); onResize(); }
        playTimeline(true);
      };
      const sz = box.querySelector("#scPSize"), hi = box.querySelector("#scPH");
      sz.onchange = () => { box.querySelector("#scPHBox").hidden = sz.value !== "custom"; hi.value = sizeH(sz.value, store.get("scPhoto", {}).h); };
      box.querySelector("#scPAdd").onclick = () => { closeDialog(); photo({size: "1080", fmt: "jpg", story: true}); };
      box.querySelector("#scPStory") && (box.querySelector("#scPStory").onclick = storyDialog);
      box.querySelector("#scPGo").onclick = () => {
        const o = {size: sz.value, h: sz.value === "custom" ? Math.max(200, Math.min(4320, +hi.value || 1440)) : p.h || 1440, fmt: box.querySelector("#scPFmt").value, keep: !!box.querySelector("#scPKeep")?.checked};
        store.set("scPhoto", o); closeDialog(); photo(o);
      };
    });
  }

  // (0.36) Story pages (G6): up to six shots collected from Photo, laid out two across (one for a single shot) with a
  // caption under each and a title on top, saved as one picture. The shots last while Scene is open.
  const STORY = {shots: [], title: ""}, STORY_MAX = 6;
  function storyDialog(focus = "") {   // (8.35: focus, the button to be on after Up or Remove)
    if (!STORY.shots.length) return toast("Add a shot first with Save picture or video, Add to a story page.");
    const rows = STORY.shots.map((s, i) => `<li class="sc-row sc-storyrow"><img src="${s.url}" alt="Shot ${i + 1}" class="sc-storythumb">`
      + `<label class="sc-field"><span>Caption</span><input type="text" maxlength="120" data-sc-cap="${i}" value="${esc(s.caption)}"></label>`
      + `<div class="sc-tools"><button type="button" class="btn small" data-sc-up="${i}" title="Earlier on the page"${i ? "" : " disabled"}>Up</button>`
      + `<button type="button" class="btn small" data-sc-drop="${i}" title="Take this shot off the page">Remove</button></div></li>`).join("");
    dialog("Story page", field("Title", `<input type="text" id="scStTitle" maxlength="80" value="${esc(STORY.title)}">`) + `<ul class="sc-list">${rows}</ul>`
      + `<p class="hint">Shots are laid out two across with their captions, and saved in Windows' Downloads folder as one picture. Shots are kept until Scene closes.</p>`
      + `<div class="sc-dlg-end"><button type="button" class="btn primary" id="scStGo">Save story page</button></div>`, box => {
      const keep = () => { STORY.title = box.querySelector("#scStTitle").value.trim(); box.querySelectorAll("[data-sc-cap]").forEach(c => { STORY.shots[+c.dataset.scCap].caption = c.value.trim(); }); };
      box.querySelectorAll("[data-sc-up]").forEach(b => b.onclick = () => { keep(); const i = +b.dataset.scUp; [STORY.shots[i - 1], STORY.shots[i]] = [STORY.shots[i], STORY.shots[i - 1]]; storyDialog(i > 1 ? `[data-sc-up="${i - 1}"]` : `[data-sc-drop="0"]`); });
      box.querySelectorAll("[data-sc-drop]").forEach(b => b.onclick = () => {
        keep(); const i = +b.dataset.scDrop, [gone] = STORY.shots.splice(i, 1);
        STORY.shots.length ? storyDialog(`[data-sc-drop="${Math.min(i, STORY.shots.length - 1)}"]`) : closeDialog();
        toast(`Removed shot ${i + 1}.`, false, 8000, {action: {label: "Undo", run: () => {   // (8.35)
          if (!S.open || STORY.shots.length >= STORY_MAX) return;
          STORY.shots.splice(Math.min(i, STORY.shots.length), 0, gone);
          if ($("#scStTitle") || $("#scDialog")?.hidden) storyDialog(`[data-sc-drop="${Math.min(i, STORY.shots.length - 1)}"]`);
        }}});
      });
      box.querySelector("#scStGo").onclick = async () => { keep(); closeDialog(); await saveStory(); };
    });
    if (focus) $("#scDialog")?.querySelector(focus)?.focus();   // (after dialog's own focus on the Title)
  }
  async function saveStory() {
    busy("Making the story page");
    try {
      const imgs = await Promise.all(STORY.shots.map(s => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error("a shot couldn't be read")); i.src = s.url; })));
      const cols = imgs.length > 1 ? 2 : 1, W = 2000, pad = 40, cw = (W - pad * (cols + 1)) / cols, font = "Segoe UI, system-ui, sans-serif";
      const titleH = STORY.title ? 110 : 0, capH = STORY.shots.some(s => s.caption) ? 80 : 0;
      const rows = [];
      for (let i = 0; i < imgs.length; i += cols) rows.push(imgs.slice(i, i + cols).map((im, j) => ({im, i: i + j, h: cw * im.height / im.width})));
      const H = Math.round(pad + titleH + rows.reduce((t, r) => t + Math.max(...r.map(c => c.h)) + capH + pad, 0));
      const cv = document.createElement("canvas"); cv.width = W; cv.height = Math.min(16000, H);
      const g = cv.getContext("2d");
      g.fillStyle = "#f6f3ee"; g.fillRect(0, 0, W, cv.height);
      g.fillStyle = "#222"; g.textAlign = "center"; g.textBaseline = "middle";
      if (STORY.title) { g.font = `600 64px ${font}`; g.fillText(STORY.title, W / 2, pad + titleH / 2 - 10, W - 2 * pad); }
      let y = pad + titleH;
      for (const r of rows) {
        const rh = Math.max(...r.map(c => c.h)), x0 = r.length < cols ? (W - cw) / 2 : pad;   // (an odd one out sits in the middle)
        r.forEach((c, j) => {
          const x = x0 + j * (cw + pad);
          g.drawImage(c.im, x, y + (rh - c.h) / 2, cw, c.h);
          const cap = STORY.shots[c.i].caption;
          if (cap) { g.font = `400 36px ${font}`; g.fillStyle = "#333"; g.fillText(cap, x + cw / 2, y + rh + capH / 2, cw); }
        });
        y += rh + capH + pad;
      }
      const blob = await new Promise(r => cv.toBlob(r, "image/png"));
      if (!blob) throw new Error("the picture came out empty");
      const l = document.createElement("a");
      l.href = URL.createObjectURL(blob);
      l.download = `${STORY.title || S.scene.name || sceneTitle()} story page.png`.replace(/[^\p{L}\p{N} .'-]/gu, "");
      document.body.appendChild(l); l.click(); l.remove();
      setTimeout(() => URL.revokeObjectURL(l.href), 4000);
      toast(savingNote(l.download));
    } catch (e) { toast(couldnt("save the story page", e.message || ""), true); }
    busy("");
  }
  // Recording (step 8): whatever plays (an interaction, a pose or dance, the timeline), from the picture with its
  // effects and captions, for one loop of it or a set length
  // (8.35) one wording for a file the browser saves: "Downloads" in this app is the game's folder
  function savingNote(name, part = "") { return `Saving ${part || `“${name}”`} to Windows' Downloads folder.`; }
  function recordFrom() { return fxOn() ? $("#scFx") : $("#scCv"); }
  function startRecording(ms, onDone) {
    const src = recordFrom();
    if (typeof MediaRecorder === "undefined" || !src?.captureStream) { S.err = "Couldn't record the clip: this window can't record one. Save picture still works."; sideAndTop(); return null; }
    try {
      const chunks = [], rt = recType(false);
      const rec = new MediaRecorder(src.captureStream(30), {mimeType: rt.mime});
      rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      rec.onstop = () => {
        if (!chunks.length) { S.err = "Couldn't record the clip: the recording stopped by itself. Try again."; sideAndTop(); onDone?.(); return; }   // (0.33)
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob(chunks, {type: rt.type}));
        a.download = `${(sceneTitle() || "Scene").replace(/[^\p{L}\p{N} .'-]/gu, "")} video.${rt.ext}`;
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 4000);
        toast(savingNote(a.download));
        onDone?.();
      };
      rec.start();
      if (ms) setTimeout(() => { if (rec.state !== "inactive") rec.stop(); }, ms);
      return rec;
    } catch (e) { S.err = couldnt("record the clip", e.message || "the recording didn't start"); sideAndTop(); return null; }
  }
  async function recordLoop() {
    const p = S.playing;
    if (!p?.loopMs || p.rec) return;
    if (!await spaceFor(100, "this video") || S.playing !== p || p.rec) return;
    p.rec = startRecording(p.loopMs, () => { if (S.playing === p) p.rec = null; sideAndTop(); });
    sideAndTop();
  }

  // Camera points on the timeline (step 8): 2 to 5 views the camera moves smoothly between while it plays
  const camKeys = () => S.scene.camkeys || [];
  function camAt(at) {
    const ks = camKeys().filter(k => k.at <= tl().len);
    if (ks.length < 2) return null;
    let k0 = ks[0], k1 = ks[ks.length - 1], w = 0;
    if (at <= k0.at) k1 = k0; else if (at >= k1.at) k0 = k1;
    else { const n = ks.findIndex(k => k.at > at); k0 = ks[n - 1]; k1 = ks[n]; w = ease((at - k0.at) / Math.max(1e-6, k1.at - k0.at)); }
    const a = k0.camera, b = k1.camera, mix = (x, y) => x + (y - x) * w;
    return {yaw: a.yaw + M.wrap(b.yaw - a.yaw) * w, pitch: mix(a.pitch, b.pitch), zoom: a.zoom * Math.pow(b.zoom / a.zoom, w), lift: mix(a.lift, b.lift), pan: [mix(a.pan[0], b.pan[0]), mix(a.pan[1], b.pan[1])]};
  }
  async function setCamKey() {
    const at = Math.round(S.time * 100) / 100, c = camUsual(), have = camKeys().filter(k => Math.abs(k.at - at) >= 0.05);
    if (have.length >= 5) return toast("The camera can have up to 5 points.");
    await change(["bg"], () => { S.scene.camkeys = [...have, {at, camera: {yaw: c.yaw, pitch: c.pitch, zoom: c.zoom, lift: c.lift, pan: [...c.pan]}}].sort((x, y) => x.at - y.at); });
    timeBar();
  }
  async function dropCamKey() {
    const at = S.time;
    if (!camKeys().some(k => Math.abs(k.at - at) < 0.05)) return;
    await change(["bg"], () => { S.scene.camkeys = camKeys().filter(k => Math.abs(k.at - at) >= 0.05); });
    timeBar();
  }

  // ---------------------------------------------------------------- the window
  const sceneTitle = () => {
    // (plan 264: each name once, and at most three of them)
    const all = [...new Set(S.scene.sims.map(r => (r.name || "").split(" ")[0]).filter(Boolean))], n = all.length > 4 ? [...all.slice(0, 3), `${all.length - 3} others`] : all;
    return S.scene.name || (n.length ? (n.length > 2 ? `${n.slice(0, -1).join(", ")} and ${n.at(-1)}` : n.join(" and ")) : "New scene");
  };
  // (the empty scene's card hidden; the focus on its Add… goes to the picture rather than nowhere)
  function hideEmpty() {
    const e = $("#scEmpty"); if (!e || e.hidden) return;
    const had = e.contains(document.activeElement);
    e.hidden = true;
    if (had) $("#scCv")?.focus({preventScroll: true});
  }
  function busy(text, pct = null) {   // (a moving bar unless the real share done is known: no made-up percentages)
    S.busy = text;
    const box = $("#scBusy");
    if (!box) return;
    box.hidden = !text;
    if (text) { box.innerHTML = progHtml(pct, text); hideEmpty(); }
  }
  // the whole window, once; then render() and sideAndTop() fill its parts
