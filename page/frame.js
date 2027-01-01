/* ================= keyboard ================= */
/* (8.37) Only the window in front acts on a key. While a Studio window is open (Scene with its photo window, the Lot
   maker, Make for the game, the video editor) or a modal dialog (the Ctrl+K finder, Details for help, a question),
   the page's own keys behind it stand aside: its letters, Ctrl+Z, Ctrl+B, Esc, Alt+← and the Tab trap. */
const studioFront = () => !!document.querySelector("#studioScene, #studioLots, #studioMaker, #studioVideos:not([hidden])");
const keysInFront = () => studioFront() || !!document.querySelector("dialog:modal");
document.addEventListener("keydown", e => {
  const f = e.target.closest?.("[data-faces]");
  if (f && (e.key === "Enter" || e.key === " ") && !keysInFront()) { e.preventDefault(); e.stopPropagation(); return openStages(f.dataset.faces); }
  if (e.key !== "Escape") return;
  if ($("#ask").open || keysInFront()) return;   // the pop-up question, the finder and Studio's windows close themselves
  if (e.target.id === "q" && !$("#qList").hidden) return;   // (1471: the search list closes itself, and only itself)
  if (tour) return;   // (8.35) and a tour ends itself, tidying what it opened (closing the panel here first undid that)
  if (!$("#hoodMenu").hidden) { e.stopPropagation(); const id = hoodMenuFor; closeHoodMenu(); return $(`#hoods .hood[data-id="${CSS.escape(id || "")}"]`)?.focus(); }
  if (!$("#rowMenu").hidden) { e.stopPropagation(); return closeRowMenu(true); }
  // (8.35) the small pop-ups close on their own, not the window behind them as well
  if (!$("#hoodCard").hidden) { e.stopPropagation(); const id = hoodCardFor; hideHoodCard(); return $(`#hoods .hood[data-id="${CSS.escape(id || "")}"], #hoods .hood[data-stored="${CSS.escape(id || "")}"]`)?.focus(); }
  if (!$("#colCtx").hidden) { e.stopPropagation(); return colCtxClose(true); }
  if (!$("#exportMenu").hidden) { e.stopPropagation(); exportOpen(false); return $("#exportBtn").focus(); }
  if (!swPanel.hidden) { e.stopPropagation(); swOpen(false); return swBtn.focus(); }
  if ($("#lightbox").classList.contains("show")) { e.stopPropagation(); return closeStages(); }
  if ($("#nodeMenu")?.getClientRects().length) { e.stopPropagation(); return nodeMenuEscape(); }   // (8.35) a tree card's ⋯ menu, not the whole tree
  const menus = [...document.querySelectorAll("details.menu[open]")].filter(m => !m.hidden && m.getClientRects().length);
  const menu = menus.find(m => m.contains(document.activeElement)) || menus.pop();
  if (menu) { e.stopPropagation(); menu.open = false; menu.querySelector("summary")?.focus(); return; }
  if (panel) return closePanel();
  if (ccOpen()) return closeCc();
  if (mapOpen()) return closeMap();
  if ($("#statsview").classList.contains("show")) return closeStats();
  if (treeFocus) return closeTree();
}, true);
function topLayer() {
  if ($("#lightbox").classList.contains("show")) return $("#lightbox");
  if (panel) return $("#drawer");
  if (ccOpen()) return $("#ccview");
  if (mapOpen()) return $("#mapview");
  if ($("#statsview").classList.contains("show")) return $("#statsview");
  if ($("#treeview").classList.contains("show")) return $("#treeview");
  return null;
}
document.addEventListener("keydown", e => {   // Tab and Shift+Tab go round the open window, not the page behind it
  if (e.key !== "Tab" || $("#ask").open || keysInFront()) return;   // (8.37) a modal dialog keeps Tab inside itself; Studio's windows have their own
  const layer = topLayer();
  if (!layer || (layer === $("#drawer") && (panelWide() || panel?.kind === "today"))) return;   // beside the table (or Today, a page of its own: 8.35), Tab goes on to the page
  const items = [...layer.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])')]
    .filter(el => el.getClientRects().length && !el.closest("[hidden], [inert]"));
  if (!items.length) return;
  const first = items[0], last = items[items.length - 1], at = document.activeElement;
  if (!layer.contains(at)) { e.preventDefault(); (e.shiftKey ? last : first).focus(); }
  else if (e.shiftKey && at === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && at === last) { e.preventDefault(); first.focus(); }
});
window.addEventListener("beforeunload", e => { if (panelDirty) { e.preventDefault(); e.returnValue = ""; } });


/* ================= the frame (R3): switcher, rail tabs, notices, Back, Today ================= */
const swPanel = $("#swPanel"), swBtn = $("#switchBtn");
function swUpdate() {
  const h = hoodsIn(curLoc).find(x => x.id === current);
  $("#swName").textContent = h ? hoodLabel(h) : "Choose a neighbourhood";
  const at = h ? liveArea() : null;
  $("#swSub").textContent = at ? `At ${at.name}` : h ? hoodCounts(h) : "";
  $("#swSub").title = at ? `The game is playing at ${at.name} now` : h ? hoodCounts(h) : "";
  $("#swSub").classList.toggle("sw-at", !!at);
  $("#swImg").innerHTML = h?.has_image ? `<img src="/api/hood/${encodeURIComponent(h.id)}/image.png?v=${h.stamp}" alt="">` : `<span class="ph" aria-hidden="true">${esc([...(h?.name || "")][0] || "")}</span>`;
}
function swOpen(open, byKey) {
  swPanel.hidden = !open; swBtn.setAttribute("aria-expanded", String(open));
  const find = $("#swFind");
  find.hidden = $("#hoods").querySelectorAll(".hood").length <= 6;
  if (find.value) { find.value = ""; swFilter(); }
  if (open) {
    const r = swBtn.getBoundingClientRect();
    swPanel.style.left = r.left + "px"; swPanel.style.top = (r.bottom + 4) + "px";
    if (byKey) (swPanel.querySelector(".hood.on") || swPanel.querySelector("button"))?.focus();   // a mouse click leaves focus on the switcher, so no card pops up
  }
}
swBtn.onclick = e => swOpen(swPanel.hidden, e.detail === 0);
function swFilter() {
  const t = $("#swFind").value.trim().toLowerCase();
  for (const b of $("#hoods").querySelectorAll(".hood, .hood-area-row")) b.hidden = !!t && !b.textContent.toLowerCase().includes(t);
  for (const g of $("#hoods").querySelectorAll(".hood-areas")) g.hidden = !!t && !g.querySelector(".hood-area-row:not([hidden])");
}
$("#swFind").addEventListener("input", swFilter);
$("#swFind").addEventListener("keydown", e => { if (e.key === "ArrowDown" || e.key === "Enter") { e.preventDefault(); $("#hoods").querySelector(".hood:not([hidden])")?.focus(); } });
$("#hoods").addEventListener("click", e => { if (e.target.closest(".hood")) setTimeout(() => swOpen(false), 0); });
document.addEventListener("click", e => { if (!swPanel.hidden && !swPanel.contains(e.target) && !swBtn.contains(e.target) && !e.target.closest(".ctx")) swOpen(false); });
swPanel.addEventListener("keydown", e => { if (e.key === "Escape") { e.stopPropagation(); swOpen(false); swBtn.focus(); } });
// (8.35) Tab out of the list closes it (its card and right-click menu are part of it)
swPanel.addEventListener("focusout", e => { if (e.relatedTarget && !e.relatedTarget.closest("#swPanel, #switchBtn, #hoodCard, #hoodMenu")) swOpen(false); });

/* The rail folds to icons below 860 px wide (E25: was 1024), or when you fold it. */
const railFold = on => { document.documentElement.toggleAttribute("data-rail-mini", on); $("#railFold").setAttribute("aria-pressed", String(on)); };
railFold(!!store.get("railMini", false));
$("#railFold").onclick = () => { const on = !document.documentElement.hasAttribute("data-rail-mini"); store.set("railMini", on); railFold(on); };
document.documentElement.dataset.keys = store.get("keysOn", "on");

/* Import (7.55): a fan-made tracking spreadsheet (Pleasant Sims, BellaDovah, Sims2Squared, Serencie93, or the tracker's
   own export). The tracker reads it, says what it found, and adds only what the saves don't have: notes, upcoming
   events and causes of death as notes on those Sims, and if ticked the household order and round. Undo takes the
   notes away again; the order and round have Rotation's own Undo. Since Part 8 (P9) it's the one way to bring in a
   rotation from a spreadsheet: Rotation → Settings → In a spreadsheet opens it with Household order and Round ticked
   (`pre`), where those were found. */
$("#importBtn").onclick = () => importSheet();
async function importSheet(pre = {}) {
  const hood = current;
  if (!hood) return;
  const wait = toast("Choose your spreadsheet in the window that opens. A big one takes a moment to read.", false, 0, {keep: true});
  let r;
  try { r = await api(`/api/import/${encodeURIComponent(hood)}`, {step: "pick"}); }
  catch (e) { return toast(couldnt("read the spreadsheet", e), true); }
  finally { wait.remove(); }
  if (r.cancelled || hood !== current) return;
  if (r.error) return toast(/^Couldn.t/.test(r.error) ? r.error : couldnt("read the spreadsheet", r.error), true);
  const sims = simsByGuid(), who = new Set(r.notes.map(n => n.guid));
  const fams = (r.order || []).map(id => famById(id)?.name).filter(Boolean), missing = (r.missing || []).filter(Boolean);
  const html = `<p>${r.layout ? `This looks like <b>${esc(r.layout)}</b>. ` : ""}${r.matched} Sim${r.matched === 1 ? "" : "s"} in it ${r.matched === 1 ? "was" : "were"} found in ${esc(data.name)}.</p>`
    + `<p class="hint">Ages, careers, aspirations and the rest come from your saves, so only what you typed in is brought over.</p>`
    + `<label class="imp-opt"><input type="checkbox" id="impNotes"${r.notes.length ? (pre.notes ?? true ? " checked" : "") : " disabled"}> <span><b>Notes:</b> ${r.notes.length ? `${r.notes.length} note${r.notes.length === 1 ? "" : "s"} for ${who.size} Sim${who.size === 1 ? "" : "s"} (${[...who].slice(0, 4).map(g => esc(sims.get(g)?.first || "")).filter(Boolean).join(", ")}${who.size > 4 ? "…" : ""})` : "none new to add"}</span></label>`
    + `<label class="imp-opt"><input type="checkbox" id="impOrder"${fams.length > 1 ? (pre.order ? " checked" : "") : " disabled"}> <span><b>Household order:</b> ${fams.length > 1 ? esc(fams.slice(0, 6).join(", ")) + (fams.length > 6 ? "…" : "")
      + (missing.length ? ` <small class="hint">(not in it, so they keep their place after these: ${esc(missing.join(", "))})</small>` : "") : "not found"}</span></label>`
    + `<label class="imp-opt"><input type="checkbox" id="impRound"${r.round ? (pre.round ? " checked" : "") : " disabled"}> <span><b>Round:</b> ${r.round ? `round ${r.round} (from ${esc(r.round_where)})` : "not found"}</span></label>`
    + (r.unmatched?.length ? `<details class="imp-miss"><summary>${r.unmatched.length}${r.unmatched.length >= 30 ? "+" : ""} name${r.unmatched.length === 1 ? "" : "s"} not found in ${esc(data.name)}</summary><p class="hint">${esc(r.unmatched.join(", "))}</p></details>` : "");
  const box = $("#ask");
  const go = ask({title: `Import from ${r.file}`, html, ok: "Import", no: "Cancel"});
  const picks = () => ({notes: box.querySelector("#impNotes")?.checked, order: box.querySelector("#impOrder")?.checked, round: box.querySelector("#impRound")?.checked});
  let chosen = {};
  const okb = box.querySelector("#askOk");   // (8.35) Import works once something is ticked
  const onPick = () => { chosen = picks(); okb.disabled = !(chosen.notes || chosen.order || chosen.round); };
  box.addEventListener("change", onPick);
  onPick();
  const yes = await go;
  box.removeEventListener("change", onPick);   // (the dialog is shared: one listener per import piled up before 7.56)
  if (!yes || hood !== current) return;
  if (!chosen.notes && !chosen.order && !chosen.round) return toast("Nothing was imported: tick what to bring in first.");
  const r0 = rot(), wasOrder = r0.fixed?.length ? r0.order || [] : [];   // (the automatic order stays automatic after Undo)
  try {
    let added = [];
    if (chosen.notes) added = (await api(`/api/import/${encodeURIComponent(hood)}`, {step: "apply", token: r.token})).added || [];
    if (chosen.order) { const rest = (rot().order || []).filter(id => !r.order.includes(id)); await saveOrder([...r.order, ...rest], null); }
    if (chosen.round) await roundSet(r.round);
    await refresh(true);
    const bits = [added.length ? `${added.length} note${added.length === 1 ? "" : "s"}` : "", chosen.order ? "the household order" : "", chosen.round ? `round ${r.round}` : ""].filter(Boolean);
    // (8.35) one Undo for the notes and the order (the round has its own)
    toast(`Imported ${bits.join(", ").replace(/, ([^,]*)$/, " and $1")}`, false, 9000, added.length || chosen.order ? {keep: true, action: {label: "Undo", run: async () => {
      try {
        for (const [subject, id] of added) await api(`/api/journal/${encodeURIComponent(hood)}`, {subject, id, delete: true});
        if (chosen.order && hood === current) await saveOrder(wasOrder, null);
        await refresh(true); toast("Import undone");
      } catch (e) { toast(couldnt("undo the import", e), true); }
    }}} : {});
  } catch (e) { toast(couldnt("import", e), true); }
}

/* (Part 8, P17) Below 600 px wide (a phone, or a very narrow window) the main page shows one line pointing to the
   phone view; CSS shows it only there. Closing it is remembered in this browser. */
$("#phoneHint").hidden = !!store.get("phoneHintOff", false);
$("#phoneHint").addEventListener("click", e => {
  if (e.target.closest("[data-phone-set]")) return openPanel({kind: "settings", section: "setPhone"});
  if (e.target.closest("[data-phone-hint-off]")) { store.set("phoneHintOff", true); $("#phoneHint").hidden = true; $("#viewMenu > summary").focus(); }
});

/* Export: one small menu (the spreadsheet, or the rotation sheet). */
function exportOpen(open) {
  const m = $("#exportMenu"), b = $("#exportBtn");
  m.hidden = !open; b.setAttribute("aria-expanded", String(open));
  if (!open) return;
  const r = b.getBoundingClientRect();
  m.style.left = Math.min(r.left, innerWidth - m.offsetWidth - 8) + "px"; m.style.top = (r.bottom + 6) + "px";
  m.querySelector("a").focus();
}
$("#exportBtn").onclick = () => exportOpen($("#exportMenu").hidden);
$("#exportMenu").addEventListener("click", e => { if (e.target.closest("a")) setTimeout(() => exportOpen(false), 0); });
/* A spreadsheet from the tracker, fetched first: if the tracker can't make it, a message says why and the page stays. */
async function downloadFile(url, what) {
  try {
    const r = await apiRaw(url);
    const blob = await r.blob(), name = (/filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") || "") || [])[1] || "Sims 2 Tracker.xlsx";
    const a = Object.assign(document.createElement("a"), {href: URL.createObjectURL(blob), download: name});
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    toast("Saved to Windows' Downloads folder");
  } catch (e) { toast(couldnt(what, e), true); }
}
document.addEventListener("click", e => {
  const a = e.target.closest?.("#exportXlsx, #exportRot, #rotExport");
  if (!a || e.button || e.ctrlKey || e.shiftKey || e.metaKey) return;
  e.preventDefault();
  downloadFile(a.href, a.id === "exportXlsx" ? "export the spreadsheet" : "export the rotation spreadsheet");
});
$("#exportMenu").addEventListener("keydown", e => {
  const items = [...$("#exportMenu").querySelectorAll("a")], i = items.indexOf(document.activeElement);
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); exportOpen(false); $("#exportBtn").focus(); }
  else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); items[(i + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length].focus(); }
});
document.addEventListener("click", e => { if (!$("#exportMenu").hidden && !e.target.closest("#exportMenu, #exportBtn")) exportOpen(false); });
$("#exportMenu").addEventListener("focusout", e => { if (e.relatedTarget && !e.relatedTarget.closest("#exportMenu, #exportBtn")) exportOpen(false); });   // (8.35) Tab out closes it

/* The open window's tabs, listed under its place in the rail as well. */
const KIND_BTN = {legacy: "chalBtn", today: "todayBtn", live: "liveBtn", rotation: "rotBtn", birthdays: "rotBtn", recent: "recentBtn", challenge: "chalBtn", rels: "relBtn",
  baby: "babyBtn", faces: "facesBtn", match: "relBtn", pictures: "picsBtn", guides: "guidesBtn", graves: "gravesBtn", lots: "mapBtn", famous: "guidesBtn",
  health: "healthBtn", versions: "verBtn", changes: "chgBtn", settings: "settingsBtn", help: "helpBtn", studio: "studioHomeBtn"};
const viewBtn = v => VIEW_BTN[v];
const VIEW_BTN = {map: "mapBtn", tree: "treeBtn", stats: "statsBtn", cc: "ccBtn"};
function syncRail() {
  queueMicrotask(railMoreSync);   // (More tools' count: Studio adds its tools after the page starts)
  for (const el of $("#rail").querySelectorAll(".rail-tabs")) el.remove();
  for (const el of document.querySelectorAll('#rail [aria-current="page"], .top-tools [aria-current="page"]')) el.removeAttribute("aria-current");
  const view = openView();
  if (!panel) {   // a full view (map, tree, Stats, Custom content), or the main screen
    const vb = view ? document.getElementById(viewBtn(view.view)) : $("#homeBtn");
    vb?.setAttribute("aria-current", "page");
    if (view) railMarkUsed(vb);
    return;
  }
  const btn = document.getElementById(KIND_BTN[panel.kind]);
  if (!btn) return;
  btn.setAttribute("aria-current", "page");
  railMarkUsed(btn);
  if (panel.kind === "lots") {   // Lots is listed with the map
    btn.insertAdjacentHTML("afterend", `<div class="rail-tabs"><button type="button" class="rail-tab" data-rgo="map">Map</button><button type="button" class="rail-tab" aria-current="true">Lots</button></div>`);
    return;
  }
  const tabs = [...$("#dTabs").querySelectorAll(".tab")];
  if (tabs.length < 2 || !btn.classList.contains("rail-item")) return;
  btn.insertAdjacentHTML("afterend", `<div class="rail-tabs">${tabs.map(t => `<button type="button" class="rail-tab" data-rtab="${esc(t.dataset.tab)}"${t.getAttribute("aria-selected") === "true" ? ' aria-current="true"' : ""}>${esc(t.textContent)}</button>`).join("")}</div>`);
}
/* What a side bar button has open now ("panel" or a full view's name), so a second click closes it. */
function openBy(id) {
  if (panel) return KIND_BTN[panel.kind] === id && !["lots", "match"].includes(panel.kind) ? "panel" : null;   // (Map opens the map from Lots; 1346: and Relationships its own tab from Find a partner)
  const v = openView();
  return v && viewBtn(v.view) === id && !(v.view === "cc" && ccStabView) ? v.view : null;   // (from Game stability the button goes on to the full check)
}
function goHome() { closePanel(); if (!panel) closeAllViews(); }   // (a window with unsaved typing asks first)
$("#homeBtn").onclick = goHome;
document.addEventListener("click", e => {   // before the button's own handler: clicking what's open closes it
  const b = e.target.closest("#rail .rail-item, .top-tools .rail-icon");
  if (!b || b.id === "homeBtn" || b.id === "studioHomeBtn") return;   // (E31: Studio's own press folds its tools away too)
  const what = openBy(b.id);
  if (!what) return;
  e.preventDefault(); e.stopImmediatePropagation();
  if (what === "panel") closePanel(); else closeAllViews();
}, true);
for (const id of ["mapview", "treeview", "statsview", "ccview"])   // full views open and close in many places
  new MutationObserver(() => syncRail()).observe(document.getElementById(id), {attributes: true, attributeFilter: ["class"]});
$("#rail").addEventListener("click", e => {
  if (e.target.closest('[data-rgo="map"]')) { closePanel(); return $("#mapBtn").click(); }
  const t = e.target.closest("[data-rtab]");
  if (t) $(`#dTabs .tab[data-tab="${CSS.escape(t.dataset.rtab)}"]`)?.click();
});

/* One notice at a time, with "N more" to see the rest. */
function noticesUpdate() {
  const box = $("#notices"), more = $("#noticeMore");
  // (7.64) the update banner is always shown, never folded behind "N more notices"
  // nor are the first backups being made (612), the "drive nearly full" alert and the other neighbourhoods' search matches the empty table points to
  const live = [...box.children].filter(el => el !== more && !["updNote", "spaceBanner", "elsewhere", "firstBackup"].includes(el.id) && !el.hidden && el.innerHTML.trim());
  const all = box.classList.contains("all");
  live.forEach((el, i) => el.classList.toggle("n-later", i > 0 && !all));
  const n = live.length - 1;
  more.classList.toggle("show", n > 0);
  const text = n > 0 ? (all ? "Show one notice" : `${n} more notice${n === 1 ? "" : "s"}`) : "";
  if (more.textContent !== text) more.textContent = text;   // only when it changes: this runs on every change in the bar
}
$("#noticeMore").onclick = () => { $("#notices").classList.toggle("all"); noticesUpdate(); };
new MutationObserver(noticesUpdate).observe($("#notices"), {childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["hidden"]});

/* Back: what you had open before, in the same window (Alt+Left or the mouse's back button too). */
let navStack = [], navBack = false;
const NAV_NAME = {legacy: "Legacy", sim: "the Sim", family: "the household", today: "Today", rotation: "Rotation", recent: "the Timeline",
  challenge: "the challenge", rels: "Relationships", baby: "Babies", faces: "Faces", match: "Find a partner", pictures: "the Album",
  guides: "Careers & Iconic Sims", graves: "the Graveyard", lots: "Lots", health: "the Save check", versions: "Versions & backups", changes: "Tracker's changes", settings: "Settings", help: "Help",
  map: "the map", tree: "the family tree", stats: "Stats", cc: "the Downloads check", photos: "Photo Sims", studio: "Studio", live: "Live"};
function navName(p) {
  const k = p.panel ? p.panel.kind : p.view, pn = p.panel || {};
  try {
    if (k === "sim" && pn.guid) { const s = simsByGuid().get(pn.guid); if (s) return fullName(s); }
    if (k === "family" && pn.id != null) { const f = famById(pn.id); if (f) return `the ${f.name} household`; }
    if (k === "challenge") {
      if (pn.tab === "legacy") return "Legacy family";
      const c = pn.id != null && chalList().find(x => String(x.id) === String(pn.id));
      return c?.family ? `the ${c.family} challenge` : "Challenges";
    }
    if (k === "tree" && p.guid) { const s = simsByGuid().get(p.guid); if (s) return `${s.first || fullName(s)}'s family tree`; }
  } catch {}
  return NAV_NAME[k] || "the last window";
}
/* Where you are now: the open window (with the full view under it, if any), or a full view on its own. */
function openView() {
  if (trackerClosed) return null;
  if (mapOpen()) return {view: "map"};
  if ($("#treeview").classList.contains("show")) return {view: "tree", guid: treeFocus};
  if ($("#statsview").classList.contains("show")) return {view: "stats"};
  if (ccOpen()) return {view: "cc"};
  return null;
}
function navHere() {
  if (panel) return {panel: {...panel}, under: openView(), scroll: $("#dBody").scrollTop};
  return openView();
}
const navSame = (a, b) => a && b && (a.panel ? b.panel && a.panel.kind === b.panel.kind && a.panel.id === b.panel.id && a.panel.guid === b.panel.guid && a.panel.tab === b.panel.tab
  : !b.panel && a.view === b.view && a.guid === b.guid);
/* Called just before something opens: keep where you were, so Back returns there. */
function navRemember(view) {
  if (navBack) return;
  const here = navHere();
  if (!here || (view && !here.panel && here.view === view)) return;
  if (!navSame(here, navStack[navStack.length - 1])) navStack.push(here);
  if (navStack.length > 20) navStack.shift();
  navShow();
}
/* Called after something closes: once nothing is open, the history goes, and so does a way back to what's open now
   (282: closing a Sim's page opened from the family tree left "back to" that same tree over it). */
function navTidy() {
  setTimeout(() => {
    if (trackerClosed) return;
    const here = navHere();
    if (!here) navStack = [];
    else while (navSame(here, navStack.at(-1))) navStack.pop();
    navShow();
  }, 0);
}
/* Where Back goes, as its link says it: the place alone ("Loki's family tree"), with "Back to" for a screen reader. */
const navLink = p => { const n = navName(p).replace(/^the /i, ""); return `<span class="sr">Back to </span>${esc(n[0].toUpperCase() + n.slice(1))}`; };
function navShow() {
  const prev = navStack[navStack.length - 1];
  $("#dNav").hidden = !prev;
  if (prev) $("#dBackTo").innerHTML = navLink(prev);
  // (282) one way back at a time: a full view's own waits while a side panel is open beside it, which has the same one
  for (const b of document.querySelectorAll("[data-nav-back]")) { b.hidden = !prev || !!panel; b.innerHTML = ic("arrow_left") + `<span>${prev ? navLink(prev) : "Back"}</span>`; }
}
function goBack() {
  const prev = navStack.pop();
  if (!prev) return false;
  navBack = true;
  try {
    const view = prev.panel ? prev.under : prev;
    const now = openView();
    if (prev.panel) {
      if (!navSame(view, now)) { if (now) closeAllViews(); if (view) openViewAgain(view); }
      openPanel(prev.panel);
      const top = prev.scroll || 0;
      if (top) setTimeout(() => { $("#dBody").scrollTop = top; }, 80);
    } else {
      if (panel) closePanel(true);
      if (!navSame(view, now)) openViewAgain(view);
    }
  } finally { navBack = false; }
  navShow();
  return true;
}
/* Opens a panel in place of one that's gone (a deleted challenge, the page one was started from): Back never leads
   there, nor to the panel itself (227). gone(panel) says which. */
function openInstead(p, gone) {
  navStack = navStack.filter(x => !(x.panel && gone(x.panel)));
  navBack = true;
  try { openPanel(p); } finally { navBack = false; }
  while (navSame(navHere(), navStack[navStack.length - 1])) navStack.pop();
  navShow();
}
function closeAllViews() { closeMap(); closeTree(); closeStats(); closeCc(); }
function openViewAgain(v) {
  if (v.view === "map") openMap();
  else if (v.view === "tree") openTree(v.guid, false);
  else if (v.view === "stats") openStats();
  else if (v.view === "cc") openCc();
}
document.addEventListener("click", e => { if (e.target.closest("[data-nav-back]")) goBack(); });
$("#dBack").onclick = goBack;
// (8.37) not behind a window in front, nor when something else used the key (Alt+← on a column heading moves the column)
document.addEventListener("keydown", e => { if (e.altKey && e.key === "ArrowLeft" && navStack.length && !e.defaultPrevented && !keysInFront()) { e.preventDefault(); goBack(); } });
document.addEventListener("mouseup", e => { if (e.button === 3 && navStack.length && !keysInFront()) { e.preventDefault(); goBack(); } });

/* On wide screens (1280 px and up) a window sits beside the table, which stays in use; on narrower ones it covers it.
   Settings, which is wider, sits beside it only from 1600 px (Part 8, P16). */
const panelWide = () => matchMedia(document.body.classList.contains("set-open") ? "(min-width: 1600px)" : "(min-width: 1280px)").matches;

/* Today (Phase 5): a page of its own in the main area, made of parts the player can move or hide (Arrange). Each part
   shows only when it has something to say. The game crashed can't be hidden; Start here shows on a new copy until
   it's closed. Order and hidden parts are kept per copy (todayOrder, todayHidden). */
const TODAY_PARTS = [
  {id: "playing", name: "Playing now", what: "Who's on the lot, while the game is open"},
  {id: "up", name: "Up next", what: "The next household in the rotation"},   // (8.37, item 10) who's next comes first
  {id: "start", name: "Start here", what: "The first steps, on a new copy"},
  {id: "crash", name: "The game crashed recently", what: "Only after a crash, until you've looked", fixed: true},
  {id: "backup", name: "Backups", what: "When this neighbourhood was last backed up"},
  {id: "bdays", name: "Birthdays", what: "Birthdays in the next 2 days"},
  {id: "health", name: "Neighbourhood health", what: "The four checks and how they went over the last saves"},
  {id: "since", name: "Since you last played", what: "What happened to your Sims, then what you made"},   // (8.37, item 11) with Last session
  {id: "chal", name: "Your challenge", what: "The score, with − and + for counts you keep"},
  {id: "goals", name: "Goals close to done", what: "Goals at 60% or more"},
];
const todayOrder = () => {
  const ids = TODAY_PARTS.map(p => p.id), kept = (store.get("todayOrder", []) || []).filter(id => ids.includes(id));
  ids.forEach((id, i) => { if (!kept.includes(id)) kept.splice(Math.min(i, kept.length), 0, id); });   // a new part goes where it usually is
  return kept;
};
const todayHidden = () => new Set((store.get("todayHidden", []) || []).filter(id => id !== "crash"));
const todayStartShown = () => !store.get("startDone", false) && !!store.get("startNew", false);
function renderTodayPanel() {
  const last = rot().log?.[0];
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("calendar")}</span><div class="d-title"><h2 id="dName">Today</h2>`
    + `<p>${esc(data.name)}${last?.end ? ` · last played ${esc(dayName(last.end))}, ${esc(clock(last.end))}` : ""}</p></div>`
    + (panel.arrange ? "" : `<button class="btn small subtle d-head-act" type="button" data-today-arrange title="Move or hide the parts of Today">Arrange</button>`) + closeBtn;   // (8.37, item 10) beside the ×
  $("#dActions").innerHTML = "";
  setTabs([]);
  if (!panel.askedLast) {   // the last time on a lot, kept by the tracker (7.53): asked once when Today opens
    panel.askedLast = true;
    api("/api/live").then(r => {   // (only what the tracker has: an empty answer doesn't clear what this page knows)
      if (r.last && Object.keys(r.last).length) { lastVisits = {...lastVisits, ...r.last}; if (panel?.kind === "today" && lastVisits[current] && !panel.arrange) renderPanel(); }
    }).catch(() => {});
  }
  if (panel.arrange) return renderTodayArrange();
  const hidden = todayHidden(), html = {};
  const card = (id, inner, tone = "") => `<section class="card today-card${tone}" data-part="${id}" id="today${id[0].toUpperCase() + id.slice(1)}">${inner}</section>`;
  // (filled in after drawing, each in its own box)
  html.crash = `<section class="card tone-warn today-card" data-part="crash" id="todayCrash" hidden></section>`;
  html.health = `<section class="card today-card" data-part="health" id="todayHealth" hidden></section>`;
  html.backup = `<div class="today-backup" data-part="backup" id="todayBackup"></div>`;
  // (8.37, item 11) one card: what happened to the Sims (todayExtras), then what was made (todaySince)
  html.since = `<section class="card today-card" data-part="since" id="todaySince" hidden><h3 class="sec">Since you last played</h3>`
    + `<div id="todayLast" hidden></div><div id="todaySinceMade" hidden></div></section>`;
  if (todayStartShown()) html.start = card("start", todayStartHtml());
  const ls = liveState();   // playing now: who's on the lot, and anyone in a bad mood, with the way into Live
  if (ls === "on" && liveNow.hood === current) {
    const sims = simsByGuid(), low = Object.entries(liveNow.sims).filter(([g, x]) => !x.visitor && x.mood != null && x.mood < -30).map(([g]) => sims.get(g)).filter(Boolean);
    html.playing = card("playing", `<h3 class="sec">Playing now</h3><p>${playingLotText()}</p>`
      + (low.length ? `<p class="hint">In a bad mood: ${low.map(x => `<button class="simlink" data-open-sim="${x.guid}">${esc(x.first)}</button>`).join(", ")}</p>` : "")
      + `<div class="today-acts"><button class="btn small primary" data-open-live>Open Live</button></div>`);
  } else if (ls === "setup" && gameOpen) html.playing = card("playing", `<h3 class="sec">Playing now</h3><p>Live can show your Sims' mood and needs while you play, once it's set up.</p>`
      + `<div class="today-acts"><button class="btn small" data-open-live>How to set it up</button></div>`);
  else { const lv = lastVisitHtml(); if (lv) html.playing = lv.replace("<section", `<section data-part="playing"`); }
  const nx = famById(rot().up_next);
  if (nx) {
    let plan = "";
    try { plan = sessionPlanHtml(nx); } catch (e) { clientLog(e, "today plan"); }   // the wants are in the plan, so they're shown once
    const playing = ls === "on" && liveNow.hood === current && liveNow.household?.id === nx.id;   // (7.56: their turn is now)
    html.up = card("up", `<h3 class="sec">${playing ? "This turn" : "Up next"}</h3><p><b>The ${esc(nx.name)} household</b>`
      + `<span class="hint"> · ${playing ? "playing now" : esc(lastPlayedText(nx, true))}</span></p>${plan}`
      + `<div class="today-acts"><button class="btn small${html.playing?.includes("btn small primary") ? "" : " primary"}" data-act="family" data-id="${nx.id}">Open household</button><button class="btn small" data-rot-open>Rotation</button></div>`);
  }
  const soon = upcomingBirthdays().filter(x => x.b.days <= 2);   // (8.35) the same 2 days as Rotation's Birthdays
  if (soon.length) html.bdays = card("bdays", `<h3 class="sec">Birthdays in the next 2 days</h3>`
    + soon.map(({s, b, fam}) => `<div class="bd-row">${faceHtml(s)}<div><button class="simlink" data-open-sim="${s.guid}">${esc(fullName(s))}</button>`
      + `<small>${esc(s.age)} → ${esc(b.next)} · ${esc(fam.name)} household</small></div><span class="bd-days">${b.days}<small> day${b.days === 1 ? "" : "s"}</small></span></div>`).join(""));
  const cl = todayChalHtml();
  if (cl) html.chal = card("chal", cl);
  const near = goalsNearlyDone();
  if (near.length) html.goals = card("goals", `<h3 class="sec">Goals close to done</h3>`
    + near.map(({s, g, p}) => `<div class="bd-row">${faceHtml(s)}<div><button class="simlink" data-goal-sim="${s.guid}">${esc(fullName(s))}</button>`
      + `<small>${esc(g.title)} · ${esc(p.text)}</small></div><span class="goal-bar"><span class="bar"><i style="width:${p.pct}%"></i></span></span></div>`).join(""));
  const shown = todayOrder().filter(id => html[id] && (id === "crash" || !hidden.has(id)));
  const later = ["crash", "health", "backup", "since"], said = shown.filter(id => !later.includes(id)).length;
  // (8.35) parts with something to say that are hidden aren't "nothing", and the save check speaks only once it has answered
  const hush = todayOrder().some(id => html[id] && !later.includes(id) && hidden.has(id)), checked = healthSummary.hoods[current] && !healthProblems();   // (E30: said once, in Neighbourhood health)
  $("#dBody").innerHTML = `<div class="today-grid">${shown.map(id => html[id]).join("")}</div>`
    + (said ? "" : `<div class="empty" id="todayEmpty">` + (hush ? `<h2>Nothing else needs you today</h2>Some parts are hidden: Arrange shows them again. `
      : `<h2>Nothing needs you today</h2>No one is up next in the rotation and no birthdays are close. `)
      + (healthFailed ? `The Save check couldn't run. <button class="btn small" data-today="health">Open the Save check</button> to try again.` : checked ? `The Save check found nothing.` : "") + `</div>`);
  todayPack();
  if (shown.includes("crash")) queueMicrotask(todayCrash);
  if (shown.includes("backup") || shown.includes("since")) queueMicrotask(todayExtras);
  if (shown.includes("health")) queueMicrotask(todayHealth);
  if (shown.includes("since")) queueMicrotask(todaySince);
}
/* (284) The cards fill the width: each goes to the column with the most room, in their order, by telling the grid how
   many of its small rows it takes. Watched, since some fill in later and a window can change size. */
const todaySizes = window.ResizeObserver ? new ResizeObserver(all => requestAnimationFrame(() => {   // (the next frame: a size set while sizes are being told is an error)
  const sized = all.map(({target: el}) => [el, el.isConnected && Math.max(1, Math.ceil((el.offsetHeight + 12) / 4))]);
  for (const [el, n] of sized) if (n) el.style.gridRow = `span ${n}`;
})) : null;
function todayPack() {
  if (!todaySizes) return;
  todaySizes.disconnect();
  for (const el of document.querySelectorAll("#dBody .today-grid > *")) todaySizes.observe(el);
}
/* Arrange: every part (also those with nothing to say now) with ↑, ↓ and Hide; hidden ones at the end. */
function renderTodayArrange() {
  const hidden = todayHidden(), order = todayOrder().filter(id => id !== "start" || todayStartShown());
  const on = order.filter(id => !hidden.has(id)), off = [...order.filter(id => hidden.has(id)), ...(todayStartShown() ? [] : ["start"])], part = id => TODAY_PARTS.find(p => p.id === id);
  $("#dBody").innerHTML = `<p class="hint">Move a part with ↑ and ↓ (or Alt+↑ and Alt+↓), or hide it. Parts only show when they have something to say.</p>`
    + `<div class="today-grid arranging">` + on.map((id, i) => { const p = part(id);
      return `<section class="card today-card" data-part="${id}"><h3 class="sec">${esc(p.name)}</h3><p class="hint">${esc(p.what)}</p>`
        + `<div class="today-acts"><button class="btn small" type="button" data-today-move="${id}" data-d="-1" aria-label="Move ${esc(p.name)} up"${i ? "" : " disabled"}>↑</button>`
        + `<button class="btn small" type="button" data-today-move="${id}" data-d="1" aria-label="Move ${esc(p.name)} down"${i < on.length - 1 ? "" : " disabled"}>↓</button>`
        + (p.fixed ? `<span class="hint">Can't be hidden</span>` : `<button class="btn small" type="button" data-today-hide="${id}">Hide</button>`) + `</div></section>`; }).join("")
    + `<section class="card today-card today-wide today-hidden-list"><h3 class="sec">Hidden</h3>`
    + (off.length ? `<p>${off.map(id => `${esc(part(id).name)} <button class="btn small" type="button" data-today-show="${id}">Show again</button>`).join(" · ")}</p>` : `<p class="hint">Nothing hidden.</p>`)
    + `<div class="today-acts"><button class="btn small primary" type="button" data-today-done>Done</button><button class="btn small" type="button" data-today-usual>Back to the usual order</button></div></section></div>`;
  todayPack();
}
function todayMove(id, d) {
  const hidden = todayHidden(), order = todayOrder(), on = order.filter(x => !hidden.has(x) && (x !== "start" || todayStartShown()));
  const i = on.indexOf(id), j = i + d;
  if (i < 0 || j < 0 || j >= on.length) return;
  const a = order.indexOf(id), b = order.indexOf(on[j]);   // swapped with the next shown part, hidden ones staying put
  [order[a], order[b]] = [order[b], order[a]];
  store.set("todayOrder", order);
  renderPanel();
  const btn = $(`#dBody [data-today-move="${id}"][data-d="${d}"]`);
  (btn && !btn.disabled ? btn : $(`#dBody [data-today-move="${id}"]:not([disabled])`))?.focus();
  $("#saveSay").textContent = (`${TODAY_PARTS.find(p => p.id === id).name} moved ${d < 0 ? "up" : "down"}`);
}
$("#dBody").addEventListener("click", e => {
  if (panel?.kind !== "today") return;
  const t = e.target.closest("[data-today-move],[data-today-hide],[data-today-show],[data-today-done],[data-today-usual],[data-today-start-close],[data-today-start]");
  if (!t) return;
  if (t.dataset.todayMove) return todayMove(t.dataset.todayMove, +t.dataset.d);
  if (t.dataset.todayHide) { store.set("todayHidden", [...todayHidden(), t.dataset.todayHide]); renderPanel(); return $("#dBody [data-today-done]")?.focus(); }
  if (t.dataset.todayShow === "start") { store.set("startNew", true); store.set("startDone", false); }   // (235) closed with Close this, or never shown
  if (t.dataset.todayShow) { store.set("todayHidden", [...todayHidden()].filter(x => x !== t.dataset.todayShow)); renderPanel(); return $(`#dBody [data-today-hide="${t.dataset.todayShow}"]`)?.focus(); }
  if (t.hasAttribute("data-today-usual")) { store.set("todayOrder", []); store.set("todayHidden", []); renderPanel(); return $("#dBody [data-today-done]")?.focus(); }
  if (t.hasAttribute("data-today-done")) { panel.arrange = false; renderPanel(); return $("#dHead [data-today-arrange]")?.focus(); }
  if (t.hasAttribute("data-today-start-close")) { store.set("startDone", true); return renderPanel(); }
  const go = t.dataset.todayStart;
  if (go === "sims") { const s = data?.sims.find(x => x.family_id === rot().up_next && x.playable && !x.dead) || firstSim(); return s ? openPanel({kind: "sim", guid: s.guid}) : closePanel(); }
  if (go === "rotation") return openPanel({kind: "rotation"});
  if (go === "studio") return openPanel({kind: "studio"});
  if (go === "live") return openPanel({kind: "live"});
  if (go === "backup" && t.getAttribute("aria-disabled")) return;
  if (go === "backup") return verAction({dataset: {verAct: "backup-live", key: current}}).then(() => setTimeout(() => panel?.kind === "today" && renderPanel(), 1500));
  if (go === "tour") return startTour("basics");
});
$("#dHead").addEventListener("click", e => {
  if (!e.target.closest("[data-today-arrange]") || panel?.kind !== "today") return;
  panel.arrange = true; renderPanel(); $("#dBody [data-today-move]:not([disabled])")?.focus();
});
$("#dBody").addEventListener("keydown", e => {   // Alt+↑ / Alt+↓ in a part moves it (8.37, item 51: not only while arranging)
  if (panel?.kind !== "today" || !e.altKey || !["ArrowUp", "ArrowDown"].includes(e.key)) return;
  const id = e.target.closest("[data-part]")?.dataset.part;
  if (!id) return;
  e.preventDefault(); todayMove(id, e.key === "ArrowUp" ? -1 : 1);
  if (panel.arrange) return;   // (arranging: todayMove keeps the keyboard on the part's arrow)
  const part = $(`#dBody [data-part="${CSS.escape(id)}"]`);
  if (part) { part.tabIndex = -1; part.focus(); }
});
/* Start here, on a new copy: the first steps, each ticked off when done. (8.37, item 7) Nothing is ticked before the
   player has done it: save in the game, open a Sim, see who's next, back up, try Studio, and Live if they want it. */
function todayStartHtml() {
  const st = fbState[current], live = st?.bridge?.installed, noLive = st && (!st.install || st.blocked);
  const step = (done, text, btn) => `<li>${done ? `<s>${text}</s> <span class="hint">done</span>` : `${text} ${btn}`}</li>`;
  const b = (go, t) => `<button class="btn small" type="button" data-today-start="${go}">${t}</button>`;
  return `<h3 class="sec">Start here</h3><ol class="today-steps">`
    + step(!!store.get("startSaved", false), "Save in the game", `<span class="hint">· the tracker updates a few seconds after each save</span>`)
    + step(!!store.get("startLooked", false), "Open a Sim's page", b("sims", "Open one"))
    + step(!!store.get("startRotation", false), "See who's next", b("rotation", "Rotation"))
    + step(!!store.get("startBackedUp", false), "Back up this neighbourhood", b("backup", "Back up now"))
    + (window.Studio ? step(!!store.get("startStudio", false), "Try Studio", b("studio", "Studio")) : "")
    + (noLive ? "" : step(!!live, "Set up Live <span class=\"hint\">(optional)</span>", b("live", "Live")))
    + `</ol><p class="hint">Tools you'll use less often are under More tools in the side bar. ${b("tour", "Take the tour").replace("btn small", "btn link small")}</p>`
    + `<div class="today-acts"><button class="btn link small" type="button" data-today-start-close>Close this</button></div>`;
}
/* Your challenge: the up-next household's challenge (or the first one running here), its score and its counts. */
function todayChalHtml() {
  const list = chalList().filter(c => c.ended == null && c.data);
  const c = list.find(x => x.fam_id === rot().up_next) || list.find(x => x.data.founder && x.data.founder === data.prefs?.legacy_founder) || list[0];   // (1387: then the family followed in Legacy)
  if (!c) return "";
  const counts = (c.score?.items || []).filter(it => it.kind === "manual_count" || it.kind === "game_event").slice(0, 4);
  return `<h3 class="sec">Your challenge <span class="hint">${esc(c.family || "")} · ${esc(chalName(c))}</span></h3><p>Score <b>${chalScore(c)}</b></p>`
    + counts.map(it => `<div class="today-count"><span>${esc(it.label)}</span><span class="chal-count"><button class="btn small" type="button" data-today-count="${it.id}" data-chal-id="${c.id}" data-d="-1" aria-label="One less: ${esc(it.label)}"${(c.data.manual?.[it.id] || 0) > 0 ? "" : " disabled"}>−</button> `
      + `<b>${chalNum(c.data.manual?.[it.id] || 0)}</b> <button class="btn small" type="button" data-today-count="${it.id}" data-chal-id="${c.id}" data-d="1" aria-label="One more: ${esc(it.label)}">+</button></span></div>`).join("")
    + `<div class="today-acts"><button class="btn small" type="button" data-chal="${c.id}">Open the challenge</button></div>`;
}
$("#dBody").addEventListener("click", e => {
  const b = e.target.closest("[data-today-count]");
  if (!b || panel?.kind !== "today") return;
  const c = chalList().find(x => x.id === b.dataset.chalId);
  if (!c) return;
  const k = b.dataset.todayCount, want = `[data-today-count="${CSS.escape(k)}"][data-d="${b.dataset.d}"]`;
  chalSave(c, d => { d.manual ||= {}; d.manual[k] = Math.max(0, (d.manual[k] || 0) + +b.dataset.d); if (!d.manual[k]) delete d.manual[k]; })   // (8.35) never below 0
    .then(() => { if (panel?.kind === "today" && !panel.arrange) { renderPanel(); refocus(want, `[data-today-count="${CSS.escape(k)}"]:not([disabled])`); } });
});
/* Neighbourhood health (Phase 5): the save check, the Downloads check, game stability and the game's memory, each in
   words, one line each, and a strip of how each went over the last saves. The server keeps each save's raw facts
   (healthline.py); what they mean is worked out here, so findings hidden in the Save check count as clear. */
const HEALTH_PARTS = [["save", "Save check"], ["downloads", "Downloads check"], ["crash", "Game stability"], ["memory", "Game memory"]];
const SAVE_UNREADABLE = /^(No neighbourhood file|The neighbourhood file can't be opened|The family tree can't be read)$/;
function healthStates(snap, hood, at) {
  const out = {}, s = snap || {}, n = (k, one, many = one + "s") => `${k} ${k === 1 ? one : many}`;
  const sv = s.save;
  if (!sv) out.save = {state: "none", text: "Not checked yet"};
  else {
    const warn = (sv.warn || []).filter(t => !isHidden("hood:" + hood, t));
    out.save = warn.some(t => SAVE_UNREADABLE.test(t)) ? {state: "bad", text: "Part of the save can't be read"}
      : warn.length ? {state: "look", text: `${n(warn.length, "thing")} to look at`} : {state: "ok", text: "Nothing found"};
  }
  const dl = s.downloads;
  out.downloads = !dl ? {state: "none", text: "Not run yet"}
    : dl.damaged ? {state: "bad", text: `${n(dl.damaged, "file")} the game can't read`}
    : dl.problems ? {state: "look", text: `${n(dl.problems, "file")} to look at`}
    : dl.changed ? {state: "look", text: "Downloads changed since the check"}
    : {state: "ok", text: dl.exists === false ? "No Downloads folder" : "Nothing found"};
  const cr = s.crash, day = 86400;
  if (!cr) out.crash = {state: "none", text: "No session recorded yet"};
  else if (cr.last && cr.last > at - 30 * day && (!cr.good_end || cr.last > cr.good_end)) out.crash = {state: "bad", text: `Crashed ${stabDay(cr.last)}`};
  else if (cr.last && cr.last > at - 7 * day) out.crash = {state: "look", text: `Crashed ${stabDay(cr.last)}, fine since`};
  else out.crash = {state: "ok", text: cr.last ? `No crash since ${dayName(cr.last)}` : "No crashes found"};
  const m = s.memory, pct = m && m.limit_mb ? Math.round(100 * m.mb / m.limit_mb) : null;
  out.memory = pct == null ? {state: "none", text: "No session measured yet"}
    : {state: pct >= 90 ? "bad" : pct >= 80 ? "look" : "ok", text: `${pct}% of its limit at the peak`};
  return out;
}
const healthLines = {};   // neighbourhood -> the last answer, for the side bar's Look after heading
async function healthLineLoad(hood = current) {
  const r = await api(`/api/hood/${encodeURIComponent(hood)}/healthline`);
  healthLines[hood] = r;
  if (hood === current) healthRail();
  return r;
}
function healthRail() {   // a dot on any check with something to look at (8.37, item 10: no score on the Look after heading)
  const r = healthLines[current], head = $("#lookHead");
  if (!head) return;
  const st = r ? healthStates(r.now, current, Date.now() / 1000) : null;
  head.querySelector(".rail-score")?.remove();
  head.parentElement.setAttribute("aria-label", "Look after");
  const dot = (id, on) => { const b = $("#" + id); if (!b) return; b.querySelector(".rail-dot")?.remove(); if (on) b.insertAdjacentHTML("beforeend", `<span class="rail-dot" aria-hidden="true"></span>`); };
  dot("healthBtn", st && st.save.state !== "ok" && st.save.state !== "none");
  dot("ccBtn", st && (st.downloads.state === "look" || [st.downloads, st.crash, st.memory].some(x => x.state === "bad")));   // (E37: Game stability is part of the Downloads check)
  dot("verBtn", r?.restore_check?.ok === false);   // (Phase 7) its newest backup didn't open in the weekly check
  chgRail();
  queueMicrotask(railMoreSync);
}
/* (8.37, item 2) a dot on Tracker's changes while something changed in the last week can still be undone */
let chgRailAt = 0;
async function chgRail() {
  const inst = hoods.find(h => h.id === current)?.instance, b = $("#chgBtn");
  if (inst == null || !b || Date.now() - chgRailAt < 5000) return;
  chgRailAt = Date.now();
  let r;
  try { r = await api(`/api/gamechanges?instance=${inst}`); } catch { return; }
  const week = Date.now() / 1000 - 7 * 86400, on = (r?.changes || []).some(x => !x.undone && +x.at > week && !!x.undo);
  b.querySelector(".rail-dot")?.remove();
  if (on) b.insertAdjacentHTML("beforeend", `<span class="rail-dot" aria-hidden="true" title="Something to undo"></span>`);
  railMoreSync();
}
async function todayHealth() {
  const hood = current, box = $("#todayHealth"), still = () => panel?.kind === "today" && current === hood && $("#todayHealth");
  if (!box) return;
  let r;
  try { r = await healthLineLoad(hood); } catch (e) { if (still()) { box.innerHTML = errorCard("Couldn't work out the neighbourhood's health", e, () => still() && todayHealth(), true); box.hidden = false; } return; }
  if (!still()) return;
  // (8.37, item 10) one line per check, each opening it, its date said once; no "N of M clear" score anywhere
  const now = healthStates(r.now, hood, Date.now() / 1000);
  const OPEN = {save: "health", downloads: "cc", crash: "stab", memory: "stab"};
  let html = `<h3 class="sec">Neighbourhood health</h3><ul class="health-lines">${HEALTH_PARTS.map(([k, name]) => `<li><button type="button" class="health-line ${now[k].state}" data-health-open="${OPEN[k]}" title="Open ${name === "Game memory" ? "Game stability" : name}">`
      + `<span class="dot" aria-hidden="true"></span><b>${name}:</b> ${esc(now[k].text.charAt(0).toLowerCase() + now[k].text.slice(1))}<span class="sr">${{ok: " (clear)", look: " (worth a look)", bad: " (a problem)", none: ""}[now[k].state]}</span></button></li>`).join("")}</ul>`;
  const saves = r.saves || [];
  if (saves.length > 1) {
    const cols = saves.map(x => ({at: x.stamp, st: healthStates(x.snap, hood, x.stamp)}));
    const say = HEALTH_PARTS.map(([k, name]) => `${name}: clear at ${cols.filter(c => c.st[k].state === "ok").length} of ${cols.length} saves`).join("; ");
    const label = i => i === 0 || i === cols.length - 1 || i % 4 === 0;
    html += `<div class="health-strip" style="--cols:${cols.length}" role="img" aria-label="The last ${cols.length} saves. ${esc(say)}.">`
      + HEALTH_PARTS.map(([k, name]) => `<span class="rn">${name}</span>` + cols.map(c => `<i class="c ${c.st[k].state}" title="${esc(`${dayName(c.at)}, ${clock(c.at)}: ${c.st[k].text}`)}"></i>`).join("")).join("")
      + `<span></span>` + cols.map((c, i) => `<span class="d">${label(i) ? esc(dayMonth(c.at)) : ""}</span>`).join("") + `</div>`
      + `<p class="health-key hint"><span><i class="c ok"></i>Clear</span><span><i class="c look"></i>Something to look at</span><span><i class="c bad"></i>A problem</span><span><i class="c none"></i>Not checked then</span></p>`;
  } else html += `<p class="hint">Each save adds a column here, so you can see how the neighbourhood is doing over time.</p>`;
  box.innerHTML = html;
  box.hidden = false;
}
$("#dBody").addEventListener("click", e => {
  const b = e.target.closest("[data-health-open]");
  if (!b) return;
  const inst = hoods.find(h => h.id === current)?.instance, k = b.dataset.healthOpen;
  if (k === "health") return $("#healthBtn").click();
  openCc(inst, k === "stab" ? "ccStab" : null);
});
/* Since you last played (P5, P18): what the tracker put in the game, and Studio work made since the last session.
   (Phase 5, P18) Made items waiting to go in the game (from friends' shared files: anything made in Make for the game
   goes in when it's made) are listed whenever they wait, each with Put in the game. */
/* The Since you last played card shows once either of its parts has something. */
function sinceShow() {
  const card = $("#todaySince");
  if (!card) return;
  card.hidden = $("#todayLast").hidden && $("#todaySinceMade").hidden;
  if (!card.hidden) $("#todayEmpty")?.remove();
}
async function todaySince() {
  const hood = current, box = $("#todaySinceMade"), still = () => panel?.kind === "today" && current === hood && $("#todaySinceMade");
  const since = rot().log?.[0]?.end, inst = hoods.find(h => h.id === hood)?.instance, studio = !!window.Studio;
  if (!box || (!since && !studio)) return;
  const get = url => api(url).catch(() => null);
  const [gc, sc, vid, ph, sh] = await Promise.all([inst == null ? null : get(`/api/gamechanges?instance=${inst}`),
    studio ? get("/api/studio/scenes") : null, studio ? get("/api/studio/edit/list") : null, studio ? get("/api/studio/photosims") : null, studio ? get("/api/studio/share/made") : null]);
  if (!still()) return;
  const after = t => !!since && +t > since, rows = [];
  for (const x of (gc?.changes || []).filter(x => after(x.at) && !x.undone).slice(0, 4)) rows.push(`<li>${esc(x.what)}${x.detail ? ` <span class="hint">${esc(x.detail)}</span>` : ""}</li>`);
  for (const x of (sc?.scenes || []).filter(x => after(x.saved) && (!x.hood || x.hood === hood)).slice(0, 3)) rows.push(`<li>Saved scene <button class="simlink" type="button" data-since-scene="${esc(x.id)}">${esc(x.name || "A scene")}</button></li>`);
  for (const x of (vid?.videos || []).filter(x => after(x.at)).slice(0, 3)) rows.push(`<li>Worked on video <button class="simlink" type="button" data-since-video="${esc(x.id)}">${esc(x.name || "A video")}</button></li>`);
  for (const x of (ph?.sims || []).filter(x => after(x.made)).slice(0, 3)) rows.push(`<li>Made photo Sim <b>${esc(x.name || "A photo Sim")}</b> <button class="btn small" type="button" data-since-photos>Photo Sims</button></li>`);
  const waiting = (sh?.items || []).filter(x => !x.done);
  for (const x of waiting.slice(0, 3)) rows.push(`<li>Waiting to go in the game: <b>${esc(x.recipe?.what || `${x.recipe?.kind || "A"} colour “${x.recipe?.name || ""}”`)}</b>`
    + `${x.from ? ` <span class="hint">from “${esc(x.from)}”</span>` : ""} <span class="since-put"><button class="btn small" type="button" data-since-put="${esc(x.id)}" title="Made from your game's files, checked, with Undo">Put in the game</button></span></li>`);
  if (waiting.length > 3) rows.push(`<li>${waiting.length - 3} more made items waiting to go in the game <button class="btn small" type="button" data-since-maker>Make for the game</button></li>`);
  if (!rows.length) { box.hidden = true; sinceShow(); return; }
  box.innerHTML = `<h4 class="since-sub">What you made</h4><ul class="since-list">${rows.join("")}</ul>`
    + ((gc?.changes || []).some(x => after(x.at)) ? `<div class="today-acts"><button class="btn small" type="button" data-since-changes>Tracker's changes</button></div>` : "");
  box.hidden = false;
  sinceShow();
}
$("#dBody").addEventListener("click", e => {
  const t = e.target.closest("[data-since-scene],[data-since-video],[data-since-photos],[data-since-maker],[data-since-changes],[data-since-put],[data-since-pose]");
  if (!t || panel?.kind !== "today") return;
  if (t.dataset.sincePut) return todaySincePut(t);
  if (t.dataset.sinceScene) return window.Studio?.scene({scene: t.dataset.sinceScene});
  if (t.dataset.sinceVideo) return window.Studio?.open("videos", {videos: t.dataset.sinceVideo});
  if (t.hasAttribute("data-since-pose")) { const near = lookPlayed(); return near && window.Studio?.scene({near}); }
  if (t.hasAttribute("data-since-photos")) return window.Studio?.open("photos", {});
  if (t.hasAttribute("data-since-maker")) return window.Studio?.maker({});
  if (t.hasAttribute("data-since-changes")) return $("#chgBtn")?.click();
});
/* (Phase 5, P18) Put in the game on a waiting made item: Make for the game's own question and way in, then the list
   again (what went in is under Tracker's changes, with Undo). */
async function todaySincePut(btn) {
  const slot = btn.closest(".since-put"), was = slot.innerHTML;
  btn.disabled = true;
  const got = await window.Studio?.putWaiting(btn.dataset.sincePut, () => { slot.innerHTML = progHtml(null, "Making it from your game's files and checking it"); });
  if (!got) { btn.disabled = false; return btn.focus(); }   // (they said no)
  if (got.error && !got.already) { slot.innerHTML = was; toast(couldnt("put it in the game", got.error), true); return; }
  toast(got.already ? got.error : `Put in the game as “${got.file}”. Undo is in Tracker's changes.`, false, 8000);
  if (panel?.kind === "today" && !panel.arrange) todaySince();
}
/* Goals at 60% or more that haven't come true yet, closest first (at most 5). */
function goalsNearlyDone() {
  const sims = simsByGuid(), out = [];
  for (const guid of Object.keys(data.goals || {})) {
    const s = sims.get(guid);
    if (!s || s.dead || s.gone) continue;
    for (const g of simGoals(guid)) {
      if (g.achieved_at) continue;
      const p = goalProgress(s, g.rule);
      if (p?.pct != null && p.pct >= 60 && p.pct < 100) out.push({s, g, p});
    }
  }
  return out.sort((a, b) => b.p.pct - a.p.pct).slice(0, 5);
}
$("#todayBtn").onclick = () => hasData() && openPanel({kind: "today"});
/* (Phase 5) More tools: opens the tools marked data-more in place (until the tracker is closed), with Keep every tool
   showing, the same as the Settings tick. A tool that's open, or opened by its key or Find anything, shows anyway. */
/* (8.37, interface item 2) Under More tools, a tool shows by itself while it has something to say (its dot: a recent
   crash, something to undo), and stays out for good once it has been used; More tools carries a dot when a tool
   still inside needs you. */
const railUsed = () => new Set(store.get("railUsed", []) || []);
function railMarkUsed(btn) {
  if (!btn?.classList.contains("rail-item") || !btn.closest("[data-more]")) return;
  const used = railUsed();
  if (used.has(btn.id)) return;
  used.add(btn.id); store.set("railUsed", [...used]);
}
function railMoreSync() {
  const simple = !store.get("railAll", true), root = document.documentElement, used = railUsed();
  root.toggleAttribute("data-rail-simple", simple);
  for (const b of document.querySelectorAll("#rail .rail-item")) b.toggleAttribute("data-used", used.has(b.id));
  for (const g of document.querySelectorAll("#rail .rail-group[data-more]")) g.toggleAttribute("data-used", [...g.querySelectorAll(".rail-item")].some(b => used.has(b.id)));
  const open = root.hasAttribute("data-more-open");
  const inside = b => !b.hidden && b.closest("[data-more]") && !b.closest(".rail-sub") && b.id !== "moreBtn" && !b.closest("[data-used]") && !b.querySelector(".rail-dot");
  const n = [...document.querySelectorAll("#rail .rail-item")].filter(inside).length;
  const mb = $("#moreBtn"), needs = [...document.querySelectorAll("#rail [data-more] .rail-item .rail-dot")].some(d => !d.closest(".rail-item").getClientRects().length);
  if (!!mb.querySelector(".rail-dot") !== needs) { mb.querySelector(".rail-dot")?.remove(); if (needs) mb.insertAdjacentHTML("beforeend", `<span class="rail-dot" aria-hidden="true"></span>`); }
  $("#moreCount").textContent = n || "";
  $("#moreBtn").setAttribute("aria-expanded", String(open));
  $("#moreBtn").title = open ? "Put the extra tools away again" : `Show ${n} more tool${n === 1 ? "" : "s"}`;
  $("#moreBtn .lbl").textContent = open ? "Fewer tools" : "More tools";
  $("#railKeep").hidden = !open;
  $("#railKeepBox").checked = !simple;
}
$("#moreBtn").onclick = () => { document.documentElement.toggleAttribute("data-more-open"); railMoreSync(); };
$("#railKeepBox").onchange = e => {
  store.set("railAll", e.target.checked);
  document.documentElement.removeAttribute("data-more-open");
  railMoreSync();
  if (e.target.checked) toast("Every tool now shows in the side bar. You can change this in Settings.", false, 6000);
};
railMoreSync();
/* After the panel is drawn: when this neighbourhood was last backed up, and what happened in the last session. */
/* (Game stability) A card on Today for a crash in the last week, until it's opened or put off with Not now. */
async function todayCrash() {
  const hood = current, inst = hoods.find(h => h.id === hood)?.instance, still = () => panel?.kind === "today" && current === hood;
  if (inst == null) return;
  let s, h = null;
  try { s = await stabLoad(inst); } catch { s = null; }
  try { h = (await api("/api/halves", {instance: inst, action: "status"})).halves; } catch {}   // (8.37, item 19) a round waiting
  const c = stabRecent(s), box = $("#todayCrash");
  const crash = c && s.seen !== c.file && c.t >= Date.now() / 1000 - 7 * 86400;   // (Today: the last week only)
  const halves = h && !h.result;
  if (!still() || !box || (!crash && !halves)) return;
  box.innerHTML = (crash ? `<h3 class="sec">The game crashed recently</h3>`
    + `<p>It stopped ${esc(stabDay(c.t))} at ${esc(clock(c.t))}${stabWhere(c)}. ${stabWhy(c)}</p>`
    + `<div class="today-acts"><button class="btn small" type="button" data-stab-open="${inst}">Open Game stability</button>`
    + `<button class="btn small" type="button" data-stab-later="${inst}">Not now</button></div>` : "")
    + (halves ? `<p class="today-halves" id="todayHalves">${crash ? "" : `<b>Finding the problem file</b> · `}Round ${h.round + 1} is waiting: ${h.aside.toLocaleString()} of your Downloads files are set aside. Play, close the game, then say whether the problem still happens. `
      + `<button class="btn small" type="button" data-today-halves="${inst}">Open the Downloads check</button></p>` : "");
  box.hidden = false;
  $("#dBody .empty")?.remove();
}
$("#dBody").addEventListener("click", e => {
  const hs = e.target.closest("[data-h-stab]");   // the Save check's line
  if (hs) return openCc(+hs.dataset.hStab, "ccStabCrash");
  const o = e.target.closest("[data-stab-open]"), l = e.target.closest("[data-stab-later]"), b = o || l;
  if (!b) return;
  const inst = +(o ? o.dataset.stabOpen : l.dataset.stabLater), c = stabCache[inst]?.last;
  if (c) stabSeen(inst, c.file);
  $("#todayCrash")?.setAttribute("hidden", "");
  if (o) openCc(inst, "ccStabCrash");   // (8.37, item 18) at the crash
});
$("#dBody").addEventListener("click", e => { const t = e.target.closest("[data-today-halves]"); if (t) openCc(+t.dataset.todayHalves); });
async function todayExtras() {
  const hood = current, still = () => panel?.kind === "today" && current === hood;
  try {
    const r = await api(`/api/hood/${encodeURIComponent(hood)}/backups`);
    if (!still() || !$("#todayBackup")) return;
    if (r.backups?.length && !hoods.find(h => h.id === hood)?.backups) { hoodsAt = 0; pollHoods(); }   // (8.39) the switcher's "no backups" catches up now, not at the next minute's look
    const last = r.backups?.[0]?.made, behind = !last || (data.stamp && data.stamp > last);
    if (last && !store.get("startBackedUp", false)) {   // (Start here: its backup step is done, ticked now: 8.35)
      store.set("startBackedUp", true);
      if ($("#todayStart")) keepFocus(() => { $("#todayStart").innerHTML = todayStartHtml(); });
    }
    $("#todayBackup").innerHTML = `<span class="ic-slot" data-ic="shield_checkmark" aria-hidden="true"></span>`
      + `<span>${last ? `Backed up ${esc(ago(last))}` : "Not backed up yet"}${behind && last ? " · saved since" : ""}</span>`
      + (r.busy ? backupProgHtml(hood, r.progress) : `<button class="btn small" data-today="backup">Back up now</button>`);
    if (r.busy) watchBackup(hood);
    $("#todayBackup").classList.toggle("behind", !!behind);
    drawIcons($("#todayBackup"));
  } catch (e) {
    if (still() && $("#todayBackup")) $("#todayBackup").innerHTML = `<span role="alert">${esc(couldnt("check your backups", e).replace(/ Try again\.$/, ""))}</span>`
      + `<button class="btn small" data-today-again type="button">Try again</button><button class="btn small" data-today="backup">Back up now</button>`;
  }
  const log = rot().log || [], ses = log[0], f = ses && famById(ses.fam);
  if (!f || !$("#todayLast")) return;
  try {
    const changes = await turnChanges(f);
    if (!still() || !$("#todayLast")) return;
    const html = lastTurnHtml(f, changes, new Set(f.members.concat("family:" + f.id)));
    if (!html) return;
    $("#todayLast").innerHTML = html.replace(/<h3 class="sec">Last turn[^<]*/, `<h4 class="since-sub">Your Sims: the ${esc(f.name)} household `).replace(/<\/h3>/, "</h4>");
    if (window.Studio && lookPlayed()) $("#todayLast").insertAdjacentHTML("beforeend", `<div class="today-acts"><button class="btn small" type="button" data-since-pose title="The household outside their home, in a new scene">Pose them in Scene</button></div>`);
    $("#todayLast").hidden = false;
    sinceShow();
  } catch (e) {
    if (still() && $("#todayLast")) { $("#todayLast").innerHTML = errorCard("Couldn't load the last session", e, () => still() && todayExtras(), true); $("#todayLast").hidden = false; sinceShow(); }
  }
}
$("#dBody").addEventListener("click", e => { if (e.target.closest("[data-today-again]") && panel?.kind === "today") todayExtras(); });
$("#dBody").addEventListener("click", e => {
  const b = e.target.closest('[data-today="backup"]');
  if (b && !b.getAttribute("aria-disabled")) verAction({dataset: {verAct: "backup-live", key: current}});   // (its bar takes its place, and watchBackup draws this again at the end)
});
$("#dBody").addEventListener("click", e => { if (e.target.closest('[data-today="health"]')) $("#healthBtn").click(); });
$("#dBody").addEventListener("click", e => {   // a goal on Today opens the Sim at their goal card
  const b = e.target.closest("[data-goal-sim]");
  if (b) openPanel({kind: "sim", guid: b.dataset.goalSim, tab: "goal"});
});

