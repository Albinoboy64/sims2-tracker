/* ================= state ================= */
let storedOnly = [], cantRead = [], diskSpace = null, packsInstalled = null;
/* Every kind of area a neighbourhood can have attached, and the pack each one needs. */
const AREA_TYPES = [["university", "", "University", "EP1", "University"], ["downtown", "", "Downtown", "EP2", "Nightlife"],
  ["shopping", "", "Shopping district", "EP3", "Open for Business"], ["vacation", "", "Holiday destination", "EP6", "Bon Voyage"],
  ["secret", "", "Secret society", "EP7", "FreeTime"], ["magic", "", "Magic realm", "EP8", "Apartment Life"]];
const gbTxt = n => n >= 1e9 ? (n / 1e9).toFixed(1) + " GB" : Math.max(1, Math.round(n / 1e6)) + " MB";
/* A warning on the main screen when a drive with saves or the tracker's data is nearly full. */
function showSpace(sp) {
  diskSpace = sp || diskSpace;
  const el = $("#spaceBanner");
  if (!el) return;
  const low = (diskSpace?.drives || []).filter(d => d.free < 3e9).sort((a, b) => a.free - b.free)[0];
  if (!low) { setHtml(el, ""); return; }
  const k = low.kinds || [low.kind];
  const what = k.includes("game") && k.includes("tracker") ? "the drive with your Sims 2 saves and the tracker's data"
    : k.includes("game") ? "the drive with your Sims 2 saves" : "the drive with the tracker's data";
  const critical = low.free < (diskSpace.reserve || 1e9) * 1.5;
  if (!critical && store.get("spaceHidden", "") === new Date().toDateString()) { setHtml(el, ""); return; }
  setHtml(el, `<div class="banner${critical ? " critical" : ""}" role="alert" style="margin:10px 20px 0">⚠ <div><b>${esc(low.drive)} is ${critical ? "almost out of space" : "nearly full"}</b>: ${gbTxt(low.free)} free on ${what}.`
    + (critical ? " Automatic backups and version changes are paused, so there's room for The Sims 2 to save. Free up some space." : " Backups and version changes will stop when it gets very low, so The Sims 2 always has room to save.")
    + ` <button class="btn link small" data-open-versions style="padding:0">See what the tracker uses</button>`
    + (critical ? "" : ` <button class="btn link small" data-space-hide style="padding:0">Hide for today</button>`) + `</div></div>`);
}   // neighbourhoods that are only stored in the tracker right now (none in the game)
let hoods = [], instances = [], current = store.get("hood", null), curLoc = store.get("loc", null), data = null, stamp = null, OPTS = null;
let prevVals = new Map(), panel = null, panelDirty = false;
/* Lookups built once per neighbourhood load (data is replaced on every save, which resets them). */
const memo = new WeakMap();
function cached(name, build) {
  let m = memo.get(data);
  if (!m) memo.set(data, m = {});
  return m[name] ??= build();
}
const simsByGuid = () => cached("sims", () => new Map(data.sims.map(s => [s.guid, s])));
const fullName = s => `${s?.first ?? ""} ${s?.last ?? ""}`.trim() || "Unnamed Sim";
/* A progress bar: pct 0-100, or null when how far it has got can't be known (then a moving stripe). */
function progHtml(pct, text, cls = "") {
  const known = pct != null && isFinite(pct), p = known ? Math.max(2, Math.min(100, Math.round(pct))) : 0;
  return `<div class="prog${known ? "" : " busy"} ${cls}" role="progressbar" aria-valuemin="0" aria-valuemax="100"${known ? ` aria-valuenow="${p}"` : ""} aria-label="${esc(text || "Working")}">`
    + `<div class="track"><div class="fill" style="width:${known ? p : 35}%"></div></div><small>${esc(text || "Working…")}${known ? ` · ${p}%` : ""}</small></div>`;
}
/* (Phase 5, D12) a progress answer from the tracker, whichever shape its job gives: {pct, text}, {pct, message} (the
   save scan), a fraction 0-1 with its own text (frac: true), or a bare percentage. -> {pct (0-100 or null), text}. */
function progOf(p, text = "", frac = false) {
  if (p == null) return {pct: null, text};
  if (typeof p === "number") return {pct: frac ? p * 100 : p, text};
  return {pct: p.pct ?? (p.progress != null ? p.progress * 100 : null), text: p.text || p.message || text};
}
const progOfHtml = (p, text, frac, cls) => { const g = progOf(p, text, frac); return progHtml(g.pct, g.text, cls); };
/* (8.38) a wait's own words in el, as a progress bar: "Comparing the outfits: 40%" fills to 40%, words without a
   percentage get the moving bar. What comes after (a result, an error) is put in as plain text and takes the bar away. */
function waitText(el, text) {
  if (!el) return;
  const m = /^(.*?)[\s:,…(]*(\d{1,3})%\)?[\s,.:]*(.*)$/.exec(text);
  el.innerHTML = m ? progHtml(+m[2], m[1] + (m[3] ? ". " + m[3] : "")) : progHtml(null, text.replace(/…$/, ""));
}
/* (8.38) while the tracker draws a Sim in 3D, how far it has got: onBar(pct or null, text), first after `after` ms so
   a quick one shows nothing. */
async function whileDrawing(promise, onBar, after = 350) {
  let done = false;
  (async () => {
    await new Promise(r => setTimeout(r, after));
    while (!done) {
      try { const p = (await api("/api/face3d/status")).progress; if (!done) onBar(p?.pct ?? null, p?.text || ""); } catch { /* keep the last bar */ }
      await new Promise(r => setTimeout(r, 300));
    }
  })();
  try { return await promise; } finally { done = true; }
}
/* The one "loading" look for panels: a moving bar with what is being fetched. */
const loadingHtml = (what = "Loading") => progHtml(null, what + "…", "loading");
/* While a slow request runs, ask the tracker how far it has got (App.progress on the server) and show it in el. */
async function withProgress(key, el, first, promise, onBar) {   // el: an element, or a function giving the current one (it may be drawn again)
  const at = () => typeof el === "function" ? el() : el;
  const bar = html => { onBar?.(html); const x = at(); if (x?.isConnected) x.innerHTML = html; };
  bar(progHtml(null, first));
  let done = false;
  const tick = async () => {
    while (!done) {
      await new Promise(r => setTimeout(r, 400));
      if (done) break;
      try { const p = (await api(`/api/progress?key=${encodeURIComponent(key)}`)).progress; if (p && !done) bar(progOfHtml(p)); } catch { /* keep the last bar */ }
    }
  };
  tick();
  try { return await promise; } finally { done = true; }
}
const famById = id => data.families.find(f => f.id === id);
const notesFor = subject => data.journal?.[subject] || [];
const mine = (s, f) => data.notes?.[s.guid]?.[f] ?? "";

for (const id of ["showFaces", "showFlat", "showBin", "showTownies", "showDead", "showGone", "hideUgly", "showAsp", "showSkills", "showPers", "showMore", "showInterests", "showHobbies", "showTalents", "showHidden"]) {
  const el = $("#" + id);
  el.checked = store.get(id, el.checked);
  el.addEventListener("change", () => { store.set(id, el.checked); render(); });
}
/* Columns you've unticked (kept in this browser). Name always shows. New players start with the suggested set;
   players who had the tracker before 6.85 keep every column they had (they can try the suggested set). */
const COL_SUGGEST_HIDE = ["last", "level", "job", "hobby", "zodiac", "funds", "asp2", "sim_days"];
if (store.get("colHide", null) === null) {
  const before = !!(store.get("seenVersion", "") || store.get("toured", false));
  store.set("colHide", before ? [] : COL_SUGGEST_HIDE);
  if (before && localStorage.getItem("s2t.showAsp") === null) store.set("showAsp", true);   // it was on by default before
}
/* Columns added later start unticked for everyone, also for players with their own choice of columns (Part 9). */
const COL_ADDED_OFF = ["sim_days"];
if (COL_ADDED_OFF.some(k => !(store.get("colAddedOff", []) || []).includes(k))) {
  const seen = store.get("colAddedOff", []) || [];
  store.set("colHide", [...new Set([...(store.get("colHide", []) || []), ...COL_ADDED_OFF.filter(k => !seen.includes(k))])]);
  store.set("colAddedOff", COL_ADDED_OFF);
}
const colHidden = () => new Set((store.get("colHide", []) || []).filter(k => k !== "first"));
/* A small dot on "Who's listed" when anything other than the usual view is switched on. */
const SHOW_DEFAULTS = {showFaces: true, showFlat: false, showBin: true, showTownies: false, showDead: false, showGone: false, hideUgly: false, showAsp: false, showSkills: false, showPers: false, showMore: false, showInterests: false, showHobbies: false, showTalents: false, showHidden: false};
const colsMoved = () => (store.get("colOrder", null) || []).length > 0;
const colsUsual = () => { const h = store.get("colHide", []) || []; return h.length === COL_SUGGEST_HIDE.length && COL_SUGGEST_HIDE.every(k => h.includes(k)); };
function showDot() {
  $("#colReset").hidden = !colsMoved();
  $("#showDot").hidden = Object.entries(SHOW_DEFAULTS).every(([id, v]) => $("#" + id).checked === v) && ($("#whereBox").hidden || $("#whereShow").value === "all") && !colsMoved() && colsUsual();
}
for (const id of Object.keys(SHOW_DEFAULTS)) $("#" + id).addEventListener("change", showDot);
function uglyRow() {   // "Hide ugly" only means something while townies are listed
  const on = $("#showTownies").checked;
  $("#hideUgly").disabled = !on; $("#hideUglyRow").classList.toggle("off", !on);
  $("#hideUglyRow").title = on ? "" : "Only for townies: list them first (above).";
}
$("#showTownies").addEventListener("change", uglyRow); uglyRow();
$("#showReset").onclick = () => {
  const was = Object.fromEntries([...Object.keys(SHOW_DEFAULTS), "whereShow", "colOrder", "colHide"].map(k => [k, store.get(k, null)]));
  const wasOnly = store.get("viewOnly", ""), wasSort = store.get("sortBy", null);   // (8.35) an "Only …" and a sort go too
  searchShow = null;   // a choice made since Show them is kept when the search clears (review of 8617a8e)
  undoToast("Back to the usual view", () => {
    searchShow = null;
    for (const [k, v] of Object.entries(was)) { store.set(k, v); const el = $("#" + k); if (el && v != null) el.type === "checkbox" ? el.checked = v : el.value = v; }
    store.set("viewOnly", wasOnly); store.set("sortBy", wasSort);
    uglyRow(); showDot(); viewShow(); render();
  });
  store.set("viewOnly", ""); store.set("sortBy", null); viewShow();
  for (const [id, v] of Object.entries(SHOW_DEFAULTS)) { $("#" + id).checked = v; store.set(id, v); } $("#whereShow").value = "all"; store.set("whereShow", "all"); store.set("colOrder", null); store.set("colHide", COL_SUGGEST_HIDE); uglyRow(); showDot(); render(); };
$("#colReset").onclick = () => {
  const was = store.get("colOrder", null);
  store.set("colOrder", null); showDot(); render();
  undoToast("Columns back in the usual order", () => { store.set("colOrder", was); showDot(); render(); });
};
$("#whereShow").value = store.get("whereShow", "all");
$("#whereShow").addEventListener("change", e => { store.set("whereShow", e.target.value); showDot(); render(); renderHoods(); });
/* Where a household lives: "" for the home neighbourhood, else the attached area its lot is in. */
const AREA_TAG = {university: ["", "At university", "Lives at the neighbourhood's University"],
  downtown: ["", "Downtown", "Lives Downtown"], vacation: ["", "Holiday destination", "Lives at a holiday destination"],
  shopping: ["", "Shopping district", "Lives in a shopping district"], secret: ["", "Secret society", "Lives in the secret society area"],
  magic: ["", "Magic realm", "Lives in the magic realm"],
  other: ["", "Other area", "Lives in another area attached to the neighbourhood"]};
function areaOf(fam, members) {
  if (fam.area) return fam.area;
  const living = (members || []).filter(m => !m.dead && !m.gone);   // older saves read before areas were known
  return fam.lot && living.length && living.every(m => m.age === "Young Adult") ? "university" : "";
}
showDot();
let searchTimer = 0;   // (set while what's typed isn't in the table yet)
function searchNow() { clearTimeout(searchTimer); searchTimer = 0; if (!$("#q").value.trim()) restoreShown(); renderSearch(); searchElsewhere(); qListAgain(); }
$("#q").addEventListener("input", () => { clearTimeout(searchTimer); searchTimer = setTimeout(searchNow, 120); });
/* While searching: Sims with that name in your other neighbourhoods, one click away. */
let elsewhereFor = "";
async function searchElsewhere() {
  const q = $("#q").value.trim(), box = $("#elsewhere");
  elsewhereFor = q;
  if (q.length < 2) { box.hidden = true; return; }
  let found = [];
  try { found = (await api(`/api/search?q=${encodeURIComponent(q)}`)).sims.filter(s => s.hood !== current); } catch {}
  if (elsewhereFor !== q) return;   // typed more meanwhile
  box.hidden = !found.length;
  box.innerHTML = found.length ? `<span>Also in your other neighbourhoods:</span> ` + found.slice(0, 12).map(s =>
    `<button class="chip-btn" data-else-hood="${esc(s.hood)}" data-else-sim="${esc(s.guid)}" data-else-name="${esc(`${s.first || ""} ${s.last || ""}`.trim() || "A Sim")}" data-else-where="${esc(s.hood_name || "the other neighbourhood")}">${esc(`${s.first || ""} ${s.last || ""}`.trim() || "A Sim")}`
    + ` <small>${esc([s.hood_name, s.dead ? "died" : s.gone ? "left the save" : s.household ? s.household + " household" : s.age].filter(Boolean).join(" · "))}</small></button>`).join("")
    + (found.length > 12 ? ` <small>and ${found.length - 12} more: type more of the name</small>` : "") : "";
}
$("#elsewhere").addEventListener("click", async e => {
  const b = e.target.closest("[data-else-sim]");
  if (!b) return;
  const guid = b.dataset.elseSim, hood = b.dataset.elseHood, where = b.dataset.elseWhere;
  const note = toast(`Opening ${b.dataset.elseName} in ${where}…`);
  await select(hood);   // reads that neighbourhood
  note?.remove();
  if (current !== hood) return;   // something else was picked meanwhile
  if (!data) return toast(`Couldn't open ${where}: its save couldn't be read. Try again, or pick another neighbourhood.`, true);
  openPanel({kind: "sim", guid, tab: "overview"});
  searchElsewhere();
});
document.addEventListener("click", e => { for (const m of [$("#showMenu"), $("#colMenu"), $("#viewMenu")]) if (m.open && !e.composedPath().includes(m)) m.open = false; });   // (1722: the path, as what was clicked may be gone from the menu by now)
$("#showMenu").addEventListener("toggle", () => { if ($("#showMenu").open) closeMenus("showMenu"); });

/* ================= faces & life stages ================= */
function faceHtml(s, cls = "", plain = false) {
  const stages = data.face_stages?.[s.guid];
  const click = !plain && stages && stages.length ? ` data-faces="${s.guid}" role="button" tabindex="0" title="See ${esc(s.first)} at every life stage" aria-label="See ${esc(fullName(s))} at every life stage"` : "";
  if (data.faces?.includes(s.guid))
    return `<img class="face ${esc(s.gender || "")} ${cls}" src="/api/face/${encodeURIComponent(current)}/${s.guid}.jpg?v=${data.stamp}" alt="" loading="lazy"${click}>`;
  const ini = (([...(s.first || "?")][0]) + ([...(s.last || " ")][0])).trim().toUpperCase();   // whole characters: emoji aren't split
  return `<span class="face ${esc(s.gender || "")} ${cls}"${click || ' aria-hidden="true"'}>${esc(ini)}</span>`;
}
const STAGES = ["Baby", "Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"];
function openStages(guid) {
  const s = simsByGuid().get(guid);
  if (!s) return;
  hideHover(); $("#nodeMenu")?.remove();
  const have = new Set(data.face_stages?.[guid] || []);
  const nowIdx = STAGES.indexOf(s.age);
  // Young Adult only for Sims who've been one (it's a University stage); later stages show as "Not yet"
  const show = STAGES.filter(st => have.has(st) || st !== "Young Adult" || s.age === "Young Adult");
  lbCleanup?.(); lbCleanup = null;
  $("#lbTitle").textContent = `${fullName(s)} through the years`;
  const url = st => `/api/face/${encodeURIComponent(current)}/${guid}/${encodeURIComponent(st)}.jpg?v=${data.stamp}`;
  const missing = st => STAGES.indexOf(st) < nowIdx || nowIdx < 0 ? "Before the tracker started" : st === s.age ? "No picture yet" : "Not yet";
  const early = new Set(data.stages_before?.[guid] || []);   // already in the save when the tracker first saw them (H4)
  const tile = (st, big) => `<div class="stage${st === s.age ? " now" : ""}${big ? " big" : ""}">`
    + (have.has(st) ? `<img src="${url(st)}" alt="${esc(s.first)} as ${aAge(st)}">` : `<div class="missing">${missing(st)}</div>`)
    + `<div class="lbl">${st}${have.has(st) && early.has(st) ? ` <small class="before">before the tracker</small>` : ""}</div></div>`;
  const draw = i => {
    $("#lbStages").innerHTML = lbArrows(i, show.length, tile(show[i], true))
      + `<div class="stage-strip">${show.map((st, k) => `<button type="button" class="stage-pick" data-lb-go="${k}" aria-pressed="${k === i}" aria-label="${st}">${tile(st)}</button>`).join("")}</div>`;
  };
  $("#lbNote").textContent = "The tracker keeps every portrait it sees, so this fills in as your Sims grow up. Use ← and → to go through the stages.";
  showLightbox({n: show.length, i: Math.max(0, show.indexOf(s.age)), draw});
}
let lbReturn = null, lbCleanup = null;   // lbCleanup: what to tidy up when the pop-up closes (the 3D view)
let lbNav = null;   // {n, i, draw(i)}: a viewer that goes through several pictures with ← and →
function showLightbox(nav) {
  if (!$("#lightbox").classList.contains("show")) lbReturn = document.activeElement;
  lbNav = nav || null;
  if (lbNav) lbNav.draw(lbNav.i);
  $("#lightbox").classList.add("show");
  $("#lbClose").focus();
}
const lbArrows = (i, n, inner) => n < 2 ? inner : `<div class="lb-nav"><button type="button" class="btn lb-arrow" data-lb-step="-1" aria-label="Previous"${i ? "" : " disabled"}>←</button>`
  + inner + `<button type="button" class="btn lb-arrow" data-lb-step="1" aria-label="Next"${i < n - 1 ? "" : " disabled"}>→</button></div>`;
function lbGo(i) {
  if (!lbNav || i < 0 || i >= lbNav.n) return;
  lbNav.i = i; lbNav.draw(i);
  ($("#lbStages [data-lb-step]:not([disabled])") || $("#lbClose")).focus({preventScroll: true});
}
$("#lightbox").addEventListener("click", e => {
  const st = e.target.closest("[data-lb-step]"); if (st && lbNav) { lbGo(lbNav.i + +st.dataset.lbStep); return; }
  const go = e.target.closest("[data-lb-go]"); if (go && lbNav) lbGo(+go.dataset.lbGo);
});
document.addEventListener("keydown", e => {
  if (!lbNav || !$("#lightbox").classList.contains("show") || e.target.closest?.("input, textarea, select")) return;
  if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); lbGo(lbNav.i + (e.key === "ArrowLeft" ? -1 : 1)); }
});
function closeStages() {
  if (!$("#lightbox").classList.contains("show")) return;
  $("#lightbox").classList.remove("show");
  lbNav = null;
  lbCleanup?.(); lbCleanup = null;
  if (lbReturn?.isConnected) lbReturn.focus();
  lbReturn = null;
}
$("#lbClose").onclick = closeStages;
$("#lightbox").addEventListener("click", e => { if (e.target.id === "lightbox") closeStages(); });
document.addEventListener("click", e => {   // capture: clicking a face only opens the gallery
  const f = e.target.closest("[data-faces]");
  if (f) { e.stopPropagation(); e.preventDefault(); openStages(f.dataset.faces); }
}, true);

/* ================= neighbourhoods ================= */
/* locations ("games") and their neighbourhoods */
function locLabel(inst) {
  const same = instances.filter(i => i.label === inst.label);
  if (same.length < 2) return inst.label;
  // two folders with one name: the game edition tells them apart (Ultimate Collection, Legacy Collection on Steam…)
  if (inst.edition && same.filter(i => i.edition === inst.edition).length < 2) return `${inst.label} (${inst.edition})`;
  const parts = inst.path.split(/[\\/]/).filter(Boolean);
  return `${inst.label} (${parts.length > 2 ? parts[0] + "\\…\\" + parts[parts.length - 2] : inst.path})`;
}
const hoodsIn = loc => hoods.filter(h => h.instance === loc);
function hoodLabel(h) {
  const twins = hoodsIn(h.instance).filter(x => x.name === h.name);
  return twins.length > 1 ? `${h.name} · ${h.folder}` : h.name;
}
const newestIn = loc => {
  const inLoc = hoodsIn(loc), remembered = store.get("hoodIn" + loc, null);
  return (inLoc.find(h => h.id === remembered) || inLoc.slice().sort((a, b) => b.stamp - a.stamp)[0] || {}).id;
};
async function loadHoods(go) {   // go: finds the neighbourhood to show, in the new lists
  const res = await api("/api/hoods");
  hoods = res.hoods; storedOnly = res.stored_only || []; cantRead = res.unreadable || []; instances = res.instances.filter(i => !i.hidden);
  showSpace(res.space); showMoved(res.moved); showFirst(res.first); packsInstalled = res.packs || packsInstalled;
  if (!hoods.length) return welcomeFrom(res);
  if (pendingLoc && hoodsIn(pendingLoc).length) {   // a folder just added: show it as soon as it has neighbourhoods
    const n = hoodsIn(pendingLoc).length, inst = instances.find(i => i.id === pendingLoc);
    curLoc = pendingLoc; store.set("loc", curLoc); current = newestIn(curLoc); pendingLoc = null;
    if (inst) toast(`${locLabel(inst)}: ${n} neighbourhood${n === 1 ? "" : "s"} found`);
  }
  current = go?.() || current;
  const cur = hoods.find(h => h.id === current);
  if (cur) curLoc = cur.instance;
  if (!hoodsIn(curLoc).length)
    curLoc = (hoods.filter(h => h.status === "live" && instances.some(i => i.id === h.instance && i.enabled)).sort((a, b) => b.stamp - a.stamp)[0]   // (113) the game played last
      || hoods.find(h => instances.some(i => i.id === h.instance)) || {}).instance;
  if (!cur || cur.instance !== curLoc) current = newestIn(curLoc);
  renderHoods();
  await select(current);
}
/* "Backed up today · 1 other version" under each neighbourhood's name. */
function hoodCounts(h, long) {
  if (h.copy_of && !long) return `probably a copy of ${h.copy_of}`;
  const b = h.backups || 0, v = h.stored || 0;
  const bk = !b ? "No backups yet" : !long && h.last_backup ? `Backed up ${ago(h.last_backup)}` : `${b} backup${b === 1 ? "" : "s"}${h.last_backup ? `, last ${ago(h.last_backup)}` : ""}`;   // (2413)
  const vs = v ? `${v} other version${v === 1 ? "" : "s"}${long ? " stored in the tracker" : ""}` : "";
  return [bk, vs].filter(Boolean).join(" · ");
}
function renderHoods() {
  const inst = instances.find(i => i.id === curLoc);
  $("#locMenu").hidden = !inst;
  if (inst) $("#locName").textContent = locLabel(inst);
  $("#locPanel").innerHTML = instances.filter(i => hoodsIn(i.id).length).map(i => `<button class="loc-item${i.id === curLoc ? " on" : ""}" data-loc="${esc(i.id)}">`
      + `<span aria-hidden="true">${ic(i.available ? "games" : "archive")}</span><span><b>${esc(locLabel(i))}</b><small>${hoodsIn(i.id).length} neighbourhood${hoodsIn(i.id).length === 1 ? "" : "s"}`
      + `${i.available ? "" : " · folder not found, showing what the tracker remembers"}${i.enabled ? "" : " · not being watched"}</small><small>${esc(i.path)}</small></span></button>`).join("")
    + `<hr class="loc-sep"><button class="loc-item" data-act="add-loc"><span aria-hidden="true">${ic("add")}</span><span><b>Add a game folder…</b><small>For a game or backup the tracker didn't find by itself</small></span></button>`
    + `<button class="loc-item" data-act="settings"><span aria-hidden="true">${ic("settings")}</span><span><b>Manage game folders</b></span></button>`;
  $("#hoods").innerHTML = hoodsIn(curLoc).map(h => `<button class="hood${h.id === current ? " on" : ""}${h.status === "missing" ? " missing" : ""}" data-id="${esc(h.id)}"`
    + (h.id === current ? ` aria-current="page"` : "")
    + (h.copy_of ? ` title="${esc(`Probably a copy the game skips: its files are named ${h.copy_of}`)}"` : "")
    + ` aria-description="${esc(hoodCounts(h, true))}${h.copy_of ? `. Probably a backup copy the game doesn't load: its files are named ${h.copy_of}, not ${h.folder}` : ""}. Right-click (or Shift+F10) for Back up, New version and the rest.">`
    + (h.has_image ? `<img src="/api/hood/${encodeURIComponent(h.id)}/image.png?v=${h.stamp}" alt="">` : `<span class="ph" aria-hidden="true">${esc([...(h.name || "")][0] || "")}</span>`)
    + `<span class="hood-txt">${esc(hoodLabel(h))}<span class="hood-sub">${esc(hoodCounts(h))}${h.copy_of ? " · probably a copy the game skips" : ""}</span></span>${areaKindsHtml(h)}${(healthSummary.hoods[h.id] || {}).warn ? '<span class="warn-dot" title="The save check found something worth a look"><span class="sr">save check: worth a look</span></span>' : ""}</button>`).join("")
    + storedOnly.filter(x => x.instance === curLoc).map(x => `<button class="hood stored-only" data-stored="${esc(x.home)}" aria-description="Not in your game right now. ${x.versions} version${x.versions === 1 ? "" : "s"} stored in the tracker.">`
      + `<span class="ph" aria-hidden="true">${ic("archive")}</span><span class="hood-txt">${esc(x.name)}<span class="hood-sub">only stored · not in your game</span></span></button>`).join("")
    + cantRead.filter(x => x.instance === curLoc).map(x => `<p class="hint hood-cant">⚠ ${esc(x.folder)} can't be read: its file looks damaged. The save check says more.</p>`).join("");   // (2364)
  $("#hoods").querySelector(".hood.on")?.insertAdjacentHTML("afterend", areaRowsHtml());
  $("#swLegend").hidden = !hoodsIn(curLoc).length;
  swUpdate();
  requestAnimationFrame(showCurrentHood);
}
/* The areas attached to the neighbourhood shown (University, Downtown...), listed under it in the switcher. They
   share its save and its Sims, so the neighbourhood stays chosen: an area with households narrows the table to
   them (the Who's listed menu's "Where they live"), one without opens its map. Hidden areas (hobby lots, the magic realm)
   are only listed when someone lives there or the game is there now. */
const WHERE_OF = kind => ["secret", "magic", "other"].includes(kind) ? "hidden" : kind;
function areaList() {
  const h = hoods.find(x => x.id === current);
  if (!h?.areas?.length || !data) return [];
  const at = liveArea();
  return h.areas.map(a => ({...a, homes: data.families.filter(f => f.household && f.lot && (a.lots || []).includes(f.lot)).length,
    here: !!at && at.name === a.name && at.kind === a.kind}))
    .filter(a => a.homes || a.here || !["secret", "magic"].includes(a.kind));
}
/* The little icons on a neighbourhood's row for the areas attached to it. */
const pillAreas = h => (h.areas || []).filter(a => !["secret", "magic"].includes(a.kind) || (a.lots || []).length);   // the row's count and its card's
function areaKindsHtml(h) {
  const as = pillAreas(h);
  if (!as.length) return "";
  const names = as.map(a => a.name || areaKindName(a.kind)).join(", ");
  return `<span class="hood-kinds" title="Attached: ${esc(names)}" aria-label="Attached areas: ${esc(names)}">${ic("building")}${as.length}</span>`;
}
const areaKindName = kind => (AREA_TYPES.find(t => t[0] === kind) || [])[2] || "Area";
function areaRowsHtml() {
  const rows = areaRowList();
  if (!rows) return "";
  const h = hoods.find(x => x.id === current);
  return `<div class="hood-areas" role="group" aria-label="Areas attached to ${esc(hoodLabel(h))}"><div class="area-head">Attached to ${esc(hoodLabel(h))}</div>${rows}</div>`;
}
function areaRowList() {
  const where = $("#whereBox").hidden ? "all" : $("#whereShow").value;
  return areaList().map(a => {
    const on = a.homes && where === WHERE_OF(a.kind);
    const sub = [a.here ? "Playing here now" : "", a.homes ? `${a.homes} household${a.homes === 1 ? "" : "s"}` : a.here ? "open its map" : "No households · open its map"].filter(Boolean).join(" · ");
    const name = a.name || areaKindName(a.kind);
    return `<div class="hood-area-row"><button class="hood-area${on ? " on" : ""}${a.here ? " here" : ""}" type="button" data-area-kind="${esc(a.kind)}" data-area-name="${esc(a.name)}"`
      + ` aria-pressed="${on}" title="${a.homes ? (on ? "Show every household again" : "Show only the households living here") : "Open this area's map"}">`
      + `${ic("building")}<span class="hood-txt">${esc(name)}<span class="hood-sub">${esc(areaKindName(a.kind) !== name ? areaKindName(a.kind) + " · " : "")}${esc(sub)}</span></span></button>`
      + (a.homes ? `<button class="area-map" type="button" data-area-map-kind="${esc(a.kind)}" data-area-map-name="${esc(a.name)}" aria-label="Open the map of ${esc(name)}" title="Open this area's map">Map</button>` : "") + `</div>`;
  }).join("");
}
$("#hoods").addEventListener("click", e => {
  const m = e.target.closest("[data-area-map-kind]");
  if (m) { swOpen(false); return openMap(null, {kind: m.dataset.areaMapKind, name: m.dataset.areaMapName}); }
  const b = e.target.closest(".hood-area"); if (!b) return;
  const a = areaList().find(x => x.kind === b.dataset.areaKind && x.name === b.dataset.areaName); if (!a) return;
  swOpen(false);
  if (!a.homes) return openMap(null, a);
  const want = $("#whereShow").value === WHERE_OF(a.kind) ? "all" : WHERE_OF(a.kind);
  if (searchShow) delete searchShow.where;   // chosen here, so clearing the search doesn't undo it
  $("#whereShow").value = want; store.set("whereShow", want); showDot(); render(); renderHoods();
  toast(want === "all" ? "Showing every household again" : `Showing households living at ${a.name}`);
});
/* The mouse wheel scrolls the neighbourhood strip sideways when it doesn't all fit. */
$("#hoods").addEventListener("wheel", e => {
  const el = e.currentTarget;
  if (el.scrollWidth > el.clientWidth && Math.abs(e.deltaY) > Math.abs(e.deltaX)) { el.scrollLeft += e.deltaY; e.preventDefault(); }
}, {passive: false});
function showCurrentHood() {
  const el = $("#hoods");
  el.querySelector(".hood.on")?.scrollIntoView({block: "nearest", inline: "nearest"});
  hoodFade();
}
/* Fade the strip's edges when there are more neighbourhoods to scroll to, so a cut-off name reads as "more this way". */
function hoodFade() {
  const el = $("#hoods");
  el.classList.toggle("fade-l", el.scrollLeft > 2);
  el.classList.toggle("fade-r", el.scrollLeft + el.clientWidth < el.scrollWidth - 2);
}
$("#hoods").addEventListener("scroll", hoodFade);
addEventListener("resize", hoodFade);
$("#hoods").onclick = e => {
  const b = e.target.closest(".hood"); if (!b) return;
  if (b.dataset.stored) return openPanel({kind: "versions", home: b.dataset.stored});
  if (b.dataset.id !== current) select(b.dataset.id);
};
$("#hoods").addEventListener("contextmenu", e => {
  const b = e.target.closest(".hood"); if (!b) return;
  e.preventDefault();
  if (lastPointer === "touch") return;
  if (b.dataset.stored) { hideHoodCard(); return openPanel({kind: "versions", home: b.dataset.stored}); }
  const r = b.getBoundingClientRect();
  openHoodMenu(b.dataset.id, e.clientX || r.left, e.clientY || r.bottom);
});
$("#hoods").addEventListener("keydown", e => {
  const b = e.target.closest(".hood");
  if (b && !b.dataset.stored && (e.key === "ContextMenu" || (e.shiftKey && e.key === "F10"))) { e.preventDefault(); const r = b.getBoundingClientRect(); openHoodMenu(b.dataset.id, r.left, r.bottom + 4); }
});
let hoodMenuFor = null;
function closeHoodMenu() { const m = $("#hoodMenu"); if (m.hidden) return; m.hidden = true; hoodMenuFor = null; }
function placeHoodMenu(x, y) {
  const m = $("#hoodMenu"), w = m.offsetWidth, hgt = m.offsetHeight;
  m.style.left = Math.max(8, Math.min(x, innerWidth - w - 8)) + "px";
  m.style.top = Math.max(8, Math.min(y, innerHeight - hgt - 8)) + "px";
}
async function openHoodMenu(id, x, y) {
  const h = hoods.find(x => x.id === id); if (!h) return;
  hideHoodCard();
  const m = $("#hoodMenu");
  hoodMenuFor = id;
  const head = `<div class="ctx-head">${h.has_image ? `<img class="ver-thumb" src="/api/hood/${encodeURIComponent(id)}/image.png?v=${h.stamp}" alt="">` : `<span aria-hidden="true">${ic("home")}</span>`}`
    + `<div><b>${esc(hoodLabel(h))}</b><small>${h.version && h.version !== h.name ? `Version in your game: ${esc(h.version)}` : `Folder ${esc(h.folder)}`}</small></div></div>`;
  const top = (id !== current ? `<button role="menuitem" data-hm="show"><span>${ic("eye")}</span><span>Show this neighbourhood</span></button>` : "")
    + `<button role="menuitem" data-hm="panel"><span>${ic("archive")}</span><span>Versions &amp; backups…<small>Everything for this neighbourhood in one place</small></span></button>`;
  m.innerHTML = head + top + `<p class="hint" style="margin:6px 8px"><span class="spinner"></span> Looking for backups…</p>`;
  m.hidden = false; placeHoodMenu(x, y);
  m.querySelector("button")?.focus();
  let r;
  try { r = await api(`/api/versions?inst=${h.instance}`); } catch (e) { if (hoodMenuFor === id) m.querySelector(".hint").outerHTML = errorCard("Couldn't look for backups", e, () => hoodMenuFor === id && openHoodMenu(id, parseFloat(m.style.left), parseFloat(m.style.top)), true); return; }
  if (hoodMenuFor !== id) return;
  verData = r;
  const vh = r.hoods.find(x => x.home === id), live = vh?.live, locked = r.job?.running || r.game;
  let html = head + top;
  if (live) {
    html += `<div class="menu-head">What would you like to do?</div>`
      + ["backup", "version", "maxis"].map(k => kindHtml(k, `data-hm="do" data-kind="${k}"`, {role: "menuitem",
          name: k === "backup" && live.busy ? "Backing up…" : null,
          why: k === "backup" && live.busy ? "A backup is being made" : kindWhy(k, {live: true, maxis: vh.maxis, busy: k !== "backup" && locked && !r.game})})).join("");
    html += `<div class="menu-head">Backups · ${live.backups.length}</div>` + (live.backups.length ? `<p class="menu-note">Of the version in your game. Pick one to restore it, or to make a new version from it.</p>` : "");
    html += live.backups.length ? live.backups.slice(0, 6).map(b => `<button role="menuitem" data-hm="bk" data-key="${esc(live.key)}" data-backup="${esc(b.name)}"><span>${ic("history")}</span><span>${esc(when(b.made))}<small>${vSize(b.size)}${/\(before restoring\)/.test(b.name) ? " · made before a restore" : ""}</small></span></button>`).join("")
        + (live.backups.length > 6 ? `<button role="menuitem" data-hm="bk" data-key="${esc(live.key)}"><span></span><span>See all ${live.backups.length} backups…</span></button>` : "")
      : `<p class="hint" style="margin:2px 8px 4px">None yet.</p>`;
  }
  const stored = vh?.stored || [];
  html += `<div class="menu-head">Other versions · ${stored.length}</div>` + (stored.length ? `<p class="menu-note">Stored safely in the tracker. Pick one to see it or put it in your game.</p>` : "");
  html += stored.length ? stored.map(v => `<button role="menuitem" data-hm="ver" data-key="${esc(v.key)}"><span>${ic("copy")}</span><span>${esc(v.name)}<small>${esc([verMeta(v.summary, false), v.backups.length ? `${v.backups.length} backup${v.backups.length === 1 ? "" : "s"}` : ""].filter(Boolean).join(" · ") || v.made_from || "")}</small></span></button>`).join("")
    : `<p class="hint" style="margin:2px 8px 4px">None yet.${live ? " Choose New version above to make one." : ""}</p>`;
  if (r.game) html += `<p class="ctx-note">The Sims 2 is open, so versions can't be swapped right now.</p>`;
  else html += `<p class="ctx-note">Making a new version never deletes or changes the old one.</p>`;
  m.innerHTML = html;
  placeHoodMenu(parseFloat(m.style.left), parseFloat(m.style.top));
  if (m.contains(document.activeElement) || document.activeElement === document.body) m.querySelector("button")?.focus();
}
/* The three things that are easy to mix up, named and explained the same way in every menu, button
   and pop-up: what each one makes, and what it does to the neighbourhood in your game. */
const KINDS = {
  backup: {icon: "save", name: "Back up", what: "A copy of how it is now, to go back to if something goes wrong.", game: "Your game isn't changed", fx: "ok"},
  version: {icon: "copy", name: "New version", what: "A second, separate copy you can switch to and play, made from now or from a backup.", game: "Your game isn't changed", fx: "ok"},
  maxis: {icon: "home", name: "Fresh Maxis start", what: "A brand-new copy, as it came with the game. Yours is stored as a version first.", game: "Swaps the one in your game", fx: "swap"},
  // (8.37, item 23) the fourth choice: opens the Backups tab at the newest, where Restore… asks before anything changes
  restore: {icon: "history", name: "Go back to a backup", what: "Put back how it was when a backup was made. What's there now is backed up first.", game: "Asks before it changes your game", fx: "swap"},
};
const effectHtml = (k, why, d = KINDS[k]) => why ? `<span class="effect no">${esc(why)}</span>` : `<span class="effect ${d.fx}">${d.fx === "ok" ? "✓ " : ""}${d.game}</span>`;
function kindHtml(k, attrs, {why, name, role, what, game, fx} = {}) {
  const d = {...KINDS[k], ...(what ? {what} : {}), ...(game ? {game} : {}), ...(fx ? {fx} : {})};
  return `<button class="kind"${role ? ` role="${role}"` : ""} ${attrs}${why ? " disabled" : ""}><span class="ki" aria-hidden="true">${ic(d.icon)}</span>`
    + `<span><b>${esc(name || d.name)}</b><small>${esc(d.what)}</small>${effectHtml(k, why, d)}</span></button>`;
}
/* Why one of the three can't be used right now (or nothing, if it can). */
function kindWhy(k, {live, maxis, busy}) {
  if (!live) return "Not in your game right now";
  if (k === "maxis" && !maxis) return "Only for neighbourhoods that came with the game";
  if (busy) return "Another change is running";
  if (k !== "backup" && k !== "restore" && gameOpen) return CLOSE_FIRST;   // (Go back only opens the list: Restore… says so)
  return "";
}
/* A Fresh Maxis start for a neighbourhood that's only stored (nothing in the game to store first). */
async function hoodFresh(home) {
  const x = storedOnly.find(s => s.home === home) || {}, nm = x.name ? `a brand-new ${esc(x.name)}` : "a brand-new copy of this neighbourhood";
  const ok = await ask({title: `Fresh Maxis start for ${x.name || "this neighbourhood"}`, ok: "Copy in a fresh one",
    html: `<p>The tracker copies ${nm} into your game from the game's own original files, exactly as it came with the game.</p>
           <p class="safe-note">✓ Your other versions aren't changed. You can put one back any time.</p>`});
  if (ok) verRun({action: "maxis", home});
}
/* Do one of the three for a neighbourhood from the strip (hover card or right-click menu). */
async function hoodDo(id, k) {
  const h = hoods.find(x => x.id === id); if (!h) return;
  try { verData = await api(`/api/versions?inst=${h.instance}`); } catch (e) { return toast(couldnt("look for backups", e), true); }
  verAction({dataset: {verAct: {backup: "backup-live", version: "newver", maxis: "maxis"}[k], key: id}});
}

/* Pointing at a neighbourhood shows a small card: what it has (areas, backups, other versions) and one way to
   Versions & backups. It waits a moment, so it doesn't pop up while the mouse is just passing over the strip.
   (Part 8, P11) The card used to repeat the right-click menu's actions; they're in that menu and the panel. */
let hoodCardTimer = null, hoodCardFor = null;
function hideHoodCard() { clearTimeout(hoodCardTimer); $("#hoodCard").hidden = true; hoodCardFor = null; }
const hcOpenBtn = `<button data-hc="ver"><span>${ic("archive")}</span><span><b>Open Versions &amp; backups</b></span><span class="go">›</span></button>`;
function showHoodCard(pill) {
  if (pill.dataset.stored) return showStoredCard(pill);
  const id = pill.dataset.id, h = hoods.find(x => x.id === id); if (!h || !$("#hoodMenu").hidden) return;
  const b = h.backups || 0, v = h.stored || 0, as = pillAreas(h), c = $("#hoodCard");
  hoodCardFor = id;
  const lines = [
    as.length ? `<b>${as.length} attached area${as.length === 1 ? "" : "s"}</b>: ${esc(as.map(a => a.name || areaKindName(a.kind)).join(", "))}` : "No attached areas",
    b ? `<b>${b} backup${b === 1 ? "" : "s"}</b>${h.last_backup ? `, last ${esc(ago(h.last_backup))}` : ""}` : "No backups yet",
    v ? `<b>${v} other version${v === 1 ? "" : "s"}</b> stored in the tracker` : "No other versions"];
  c.innerHTML = `<div class="ctx-head"><div><b title="Folder ${esc(h.folder)}">${esc(hoodLabel(h))}</b><small>${h.status === "missing" ? "Not in your game right now. Showing what the tracker remembers." : id === current ? "Showing now" : "Click to show it"}</small>${h.version && h.version !== h.name ? `<small>Version in your game: <b>${esc(h.version)}</b></small>` : ""}</div></div>`
    + `<ul class="hc-counts">${lines.map(l => `<li>${l}</li>`).join("")}</ul>` + hcOpenBtn
    + `<p class="ctx-note">Right-click (or Shift+F10) for Back up, New version and the rest.</p>`;
  c.hidden = false;
  placeHoodCard(c, pill);
}
/* Beside the switcher's list (to its right), so the list stays in view. */
function placeHoodCard(c, pill) {
  const r = pill.getBoundingClientRect(), list = pill.closest("#swPanel")?.getBoundingClientRect();
  if (list) {
    c.style.left = Math.min(list.right + 6, innerWidth - c.offsetWidth - 8) + "px";
    c.style.top = Math.max(8, Math.min(r.top, innerHeight - c.offsetHeight - 8)) + "px";
    return;
  }
  c.style.left = Math.max(8, Math.min(r.left, innerWidth - c.offsetWidth - 8)) + "px";
  c.style.top = (r.bottom + 6) + "px";
}
/* The card for a neighbourhood that's only stored in the tracker. */
function showStoredCard(pill) {
  const x = storedOnly.find(s => s.home === pill.dataset.stored), c = $("#hoodCard"); if (!x || !$("#hoodMenu").hidden) return;
  hoodCardFor = x.home;
  c.innerHTML = `<div class="ctx-head"><div><b title="Folder ${esc(x.folder)}">${esc(x.name)}</b><small>Not in your game right now</small></div></div>`
    + `<ul class="hc-counts"><li><b>${x.versions} version${x.versions === 1 ? "" : "s"}</b> stored in the tracker</li></ul>` + hcOpenBtn
    + `<p class="ctx-note">Put a version back to play it again${x.maxis ? ", or start fresh from Maxis" : ""} in Versions &amp; backups.</p>`;
  c.hidden = false;
  placeHoodCard(c, pill);
}
$("#hoods").addEventListener("mouseover", e => {
  const pill = e.target.closest(".hood"); if (!pill) return;
  if (hoodCardFor === (pill.dataset.id || pill.dataset.stored)) return clearTimeout(hoodCardTimer);
  clearTimeout(hoodCardTimer);
  hoodCardTimer = setTimeout(() => showHoodCard(pill), $("#hoodCard").hidden ? 450 : 120);
});
const hoodCardLeave = e => {
  if (e.relatedTarget?.closest?.("#hoodCard, #hoods .hood")) return;
  clearTimeout(hoodCardTimer); hoodCardTimer = setTimeout(hideHoodCard, 250);
};
$("#hoods").addEventListener("mouseout", hoodCardLeave);
$("#hoodCard").addEventListener("mouseout", hoodCardLeave);
$("#hoodCard").addEventListener("mouseover", () => clearTimeout(hoodCardTimer));
$("#hoodCard").addEventListener("click", async e => {
  const b = e.target.closest("[data-hc]"), id = hoodCardFor; if (!b || !id) return;
  hideHoodCard();
  openPanel({kind: "versions", home: id});
});
/* Keyboard: the card appears when a neighbourhood button gets focus (Tab), ↓ moves into it, Esc closes it. */
$("#hoods").addEventListener("focusin", e => {
  const pill = e.target.closest(".hood"); if (!pill || pill.matches(":hover")) return;
  clearTimeout(hoodCardTimer);
  hoodCardTimer = setTimeout(() => showHoodCard(pill), 300);
});
const hoodCardBlur = e => { if (!e.relatedTarget?.closest?.("#hoodCard, #hoods .hood")) { clearTimeout(hoodCardTimer); hideHoodCard(); } };
$("#hoods").addEventListener("focusout", hoodCardBlur);
$("#hoodCard").addEventListener("focusout", hoodCardBlur);
$("#hoods").addEventListener("keydown", e => {
  if (e.key === "ArrowDown" && !$("#hoodCard").hidden) { e.preventDefault(); $("#hoodCard").querySelector("button:not(:disabled)")?.focus(); }
});
$("#hoodCard").addEventListener("keydown", e => {
  const items = [...$("#hoodCard").querySelectorAll("button:not(:disabled)")], i = items.indexOf(document.activeElement);
  if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); items[(i + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]?.focus(); }
  else if (e.key === "Escape") {
    e.preventDefault(); e.stopPropagation();
    const id = hoodCardFor; hideHoodCard();
    $(`#hoods .hood[data-id="${CSS.escape(id || "")}"], #hoods .hood[data-stored="${CSS.escape(id || "")}"]`)?.focus();
  }
});
/* Touch: press and hold a neighbourhood to see its card (a quick tap still shows the neighbourhood). */
let hoodPress = null, hoodPressed = false, lastPointer = "mouse";
$("#hoods").addEventListener("pointerdown", e => {
  lastPointer = e.pointerType;
  const pill = e.target.closest(".hood");
  if (e.pointerType !== "touch" || !pill) return;
  hoodPressed = false;
  clearTimeout(hoodPress);
  hoodPress = setTimeout(() => { hoodPressed = true; showHoodCard(pill); }, 500);
});
["pointerup", "pointercancel", "pointerleave"].forEach(t => $("#hoods").addEventListener(t, () => clearTimeout(hoodPress)));
$("#hoods").addEventListener("pointermove", e => { if (e.pointerType === "touch" && Math.abs(e.movementX) + Math.abs(e.movementY) > 6) clearTimeout(hoodPress); });
$("#hoods").addEventListener("click", e => { if (hoodPressed) { hoodPressed = false; e.stopImmediatePropagation(); e.preventDefault(); } }, true);
document.addEventListener("pointerdown", e => { if (e.pointerType === "touch" && !e.target.closest("#hoodCard, #hoods")) hideHoodCard(); });
$("#hoods").addEventListener("mousedown", hideHoodCard);
$("#hoods").addEventListener("scroll", hideHoodCard);
addEventListener("blur", hideHoodCard);
$("#hoodMenu").addEventListener("click", e => {
  const b = e.target.closest("button[data-hm]"); if (!b || b.disabled) return;
  const id = hoodMenuFor, kind = b.dataset.hm;
  closeHoodMenu();
  if (kind === "show") return select(id);
  if (kind === "panel") return openPanel({kind: "versions", home: id});
  if (kind === "do") return hoodDo(id, b.dataset.kind);
  if (kind === "bk") return openPanel({kind: "versions", home: id, openBk: b.dataset.key, focus: b.dataset.key, focusBk: b.dataset.backup});
  if (kind === "ver") return openPanel({kind: "versions", home: id, openBk: b.dataset.key, focus: b.dataset.key});
});
$("#hoodMenu").addEventListener("keydown", e => {
  const items = [...$("#hoodMenu").querySelectorAll("button:not(:disabled)")], i = items.indexOf(document.activeElement);
  if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); items[(i + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]?.focus(); }
  else if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); e.stopPropagation(); const id = hoodMenuFor; closeHoodMenu(); $(`#hoods .hood[data-id="${CSS.escape(id || "")}"]`)?.focus(); }
});
document.addEventListener("mousedown", e => { if (!e.target.closest("#hoodMenu")) closeHoodMenu(); });
addEventListener("resize", closeHoodMenu);
addEventListener("blur", closeHoodMenu);
$("#hoods").addEventListener("scroll", closeHoodMenu);
$("#locPanel").onclick = e => {
  const b = e.target.closest(".loc-item"); if (!b) return;
  $("#locMenu").open = false;
  if (b.dataset.act === "add-loc") return addLocation();
  if (b.dataset.act === "settings") return swOpen(false), openPanel({kind: "settings", section: "setGames"});   // (247) the page it names
  const loc = +b.dataset.loc;
  if (loc === curLoc) return;
  curLoc = loc; store.set("loc", loc);
  select(newestIn(loc));
};
$("#locMenu").addEventListener("toggle", () => { if ($("#locMenu").open) $("#locPanel").scrollIntoView({block: "nearest"}); });   // (247) it opens at the foot of the switcher, out of sight
document.addEventListener("click", e => { const m = $("#locMenu"); if (m.open && !m.contains(e.target)) m.open = false; });

async function addLocation() {
  toast("Choose the game folder in the window that opens…");
  try {
    const r = await api("/api/locations/add", {dialog: true});
    if (r.cancelled) return toast("No folder chosen");
    curLoc = r.id; store.set("loc", r.id);
    if (!r.new) {   // nothing new to read: show it now
      toast("That folder is already in the tracker");
      return await loadHoods().catch(() => {});
    }
    toast("Folder added. Reading its neighbourhoods…");
    pendingLoc = r.id; pendingAt = Date.now();   // shown once its neighbourhoods have been read (PG8)
    setTimeout(() => loadHoods().catch(() => {}), 3000);
  } catch (e) { toast(couldnt("add the folder", e), true); }
}
async function rescan() {
  try { const r = await api("/api/rescan", {}); toast(r.started ? "Searching this PC for Sims 2 games…" : "Already searching…"); if (panel?.kind === "settings") setTimeout(renderPanel, 300); }
  catch (e) { return toast(couldnt("search this PC", e), true); }
  if (!hoods.length) watchDeep();
}
/* (8.35) The PC search from the welcome screen: its bar while it runs, then what it found (it said nothing before). */
let welcomeDeep = null, welcomeProg = null, deepWatching = false;
async function watchDeep() {
  if (deepWatching) return;
  deepWatching = true;
  try {
    for (;;) {
      let st;
      try { st = await api("/api/status"); } catch { return; }
      welcomeDeep = st.deep || null;
      if (hoods.length) return;
      showWelcome(welcomeProg);
      if (!welcomeDeep?.running) { await loadHoods().catch(() => {}); return; }
      await new Promise(r => setTimeout(r, 1500));
    }
  } finally { deepWatching = false; }
}

/* (115, 247) The welcome screen from the list of neighbourhoods: with the PC search it started by itself, and whether
   the only game folders are ones the player hid. */
let welcomeHidden = 0;
function welcomeFrom(res) {
  cantRead = res.unreadable || [];
  welcomeHidden = res.instances.some(i => !i.hidden) ? 0 : res.instances.length;
  if (!deepWatching && res.deep) welcomeDeep = {...welcomeDeep, ...res.deep};
  showWelcome(res.progress);
  if (res.deep?.running) watchDeep();
}
function showWelcome(progress) {
  welcomeProg = progress;
  if ($("#hoods").innerHTML) $("#hoods").innerHTML = "";
  $("#locMenu").hidden = true;
  $("#dot").className = "dot idle";
  const busy = progress && progress.busy;
  $("#status").textContent = busy ? "Reading your saves" : "No neighbourhoods yet";   // the one progress bar is in the page
  const games = instances.filter(i => i.available);
  const lost = cantRead.filter(x => games.some(i => i.id === x.instance)).map(x => x.folder);   // (2364)
  const where = games.map(i => `<li><b>${esc(i.label || "The Sims 2")}</b>${i.edition ? ` (${esc(i.edition)})` : ""}<br><code>${esc(i.path)}\\Neighborhoods</code></li>`).join("");
  const m = $("#main"), html = `<div class="welcome"><h2>Welcome to Sims 2 Tracker</h2>`
    + (busy ? progOfHtml(progress, "Looking for your Sims 2 games…") + `<p>The first time takes a moment for each neighbourhood.</p>`
    : games.length ? `<p>Found your game. The tracker is watching:</p><ul class="welcome-where">${where}</ul>
      ${lost.length ? `<p><b>${esc(lost.join(", "))} can't be read.</b> ${lost.length === 1 ? "Its neighbourhood file looks" : "Their neighbourhood files look"} damaged, or the game is using ${lost.length === 1 ? "it" : "them"}. The tracker tries again at the next save. See whether the game still opens ${lost.length === 1 ? "it; if it doesn't, put back a copy of that folder" : "them; if it doesn't, put back copies of those folders"} if you have one.</p>
      <p>There are no other` : "<p>There are no"} saved neighbourhoods there yet. Start The Sims 2, open a neighbourhood (Pleasantview, for example), play for a moment and <b>save</b>. It appears here a few seconds after the game finishes saving.</p>
      <p class="hint">Saves somewhere else? <button class="btn small" data-act="add-loc">Add a game folder…</button></p>`
    : welcomeHidden ? `<p><b>${welcomeHidden === 1 ? "Your game folder is" : `Your ${welcomeHidden} game folders are`} hidden from the tracker.</b> Nothing was deleted: show ${welcomeHidden === 1 ? "it" : "one"} again in Settings.</p>
      <p><button class="btn primary" data-act="games">Game folders</button></p>`
    : welcomeDeep?.running ? `<p><b>Still looking for The Sims 2 on this PC.</b> It isn't in the usual places, so the tracker is searching your drives. It only reads folder names.</p>`
      + progHtml(null, "Searching this PC's drives (a minute or two)") + `<p>Know where it is? <button class="btn small" data-act="add-loc">Add a game folder…</button></p>`
    : `<p><b>No Sims 2 game was found on this PC yet.</b> The tracker looks in the usual places: Documents\\EA Games\\The Sims 2 (and the Ultimate and Legacy Collection folders).</p>
      <ol><li>If the game is installed but has never been started, start it once and save a neighbourhood.</li>
      <li>If your saves are somewhere unusual: <button class="btn small" data-act="add-loc">Add a game folder…</button></li>
      <li>Or <button class="btn small" data-act="rescan">Search this PC again</button> (a minute or two; it only reads folder names).</li></ol>`
      + (welcomeDeep?.last ? `<p role="status">Searched this PC ${esc(when(welcomeDeep.last))}: no Sims 2 saves found. <button class="btn small" data-act="add-loc">Add a game folder…</button> if they're somewhere unusual.</p>` : ""))
    + `<p><button class="btn" data-act="tour">Take the tour</button></p></div>`;
  // redrawn only when it changes: the 5-second check kept rebuilding it, losing the keyboard's place (PG5)
  if (m._welcome !== html || !m.querySelector(":scope > .welcome")) { m.innerHTML = html; m._welcome = html; }
}
$("#main").addEventListener("click", e => {
  if (e.target.closest("[data-clear-search]")) { $("#q").value = ""; restoreShown(); renderSearch(); searchElsewhere(); $("#q").focus(); return; }
  const sh = e.target.closest("[data-show-hidden]");
  if (sh) return showHidden(sh.dataset.showHidden.split(" "));
  const a = e.target.closest("[data-act]"); if (!a) return;
  if (a.dataset.act === "add-loc") addLocation();
  if (a.dataset.act === "rescan") rescan();
  if (a.dataset.act === "games") openPanel({kind: "settings", section: "setGames"});
  if (a.dataset.act === "tour") startTour("basics");
});

async function select(id) {
  if (panel && panelDirty && !await leaveTyping()) return;   // (8.35) a half-typed note isn't lost without asking
  const stays = !data && panel && NO_HOOD.has(panel.kind);   // (audit of 8.47, item 4) opened while there was nothing to show: the first reading doesn't close it
  current = id; hoodGen++; store.set("hood", id); stamp = null; data = null; prevVals = new Map(); changedIds = new Set(); pendingSave = false; $("#saveWait").hidden = true;
  delete fbState[id]; chalBridgeAsked.delete(id);   // the Live link state is read again for the neighbourhood shown
  const h = hoods.find(x => x.id === id);
  if (h) { curLoc = h.instance; store.set("loc", curLoc); store.set("hoodIn" + curLoc, id); }
  // The map belongs to the old neighbourhood (its lots, households and Back), and Back's history can't be followed in
  // another one: family ids repeat between neighbourhoods, so it would open the wrong household (part 9).
  if (!stays) closePanel(true);
  closeTree(); closeStats(); closeMap(true);
  navStack = []; navShow();
  renderHoods();
  $("#exportXlsx").href = `/api/export/${encodeURIComponent(id)}.xlsx`;
  $("#exportRot").href = `/api/export/${encodeURIComponent(id)}.xlsx?layout=pleasantsims`;
  document.title = h ? `${hoodLabel(h)} · Sims 2 Tracker` : "Sims 2 Tracker";
  $("#main").innerHTML = `<div class="empty">${loadingHtml("Reading your neighbourhood")}</div>`;
  await refresh(true);
  if (current === id && ccOpen()) renderCc();   // its Sims part is this neighbourhood's (or gone, for another game's)
}

/* ================= live refresh ================= */
let offline = false, hoodGen = 0;
async function refresh(force) {
  // A reply for the neighbourhood shown before a switch is dropped: it would show the old one's data (and send
  // edits to the wrong one). hood and gen are this call's; after each wait they must still be the current ones.
  const hood = current, gen = hoodGen, stale = () => hood !== current || gen !== hoodGen;
  try {
    const s = await api(`/api/hood/${encodeURIComponent(hood)}/stamp`);
    if (stale()) return;
    const wasBusy = !!(progress && progress.busy);
    // The tracker was updated while this window was open: load the new version of the page.
    if (s.version && pageVersion && s.version !== pageVersion && !panelDirty && !panel && !document.hidden) {
      toast("Updated · reloading…", false, 3000); setTimeout(() => location.reload(), 1200); pageVersion = s.version; return;
    }
    pageVersion = pageVersion || s.version;
    const wasGame = gameOpen, wasPlaying = JSON.stringify(playingNow);
    progress = s.progress; gameOpen = !!s.game; playingNow = s.playing || null;
    if (wasPlaying !== JSON.stringify(playingNow)) setStatus();
    if (gameOpen && !wasGame && !studioWin) showPacifierTip();
    // (audit of 8.47) and as a long read gets further: the bar used to keep its first words until the end
    if (wasBusy !== !!(progress && progress.busy) || wasGame !== gameOpen || (progress?.busy && progOfHtml(progress) !== progSaid)) setStatus();
    progSaid = progress?.busy ? progOfHtml(progress) : "";
    if (offline) { offline = false; force = true; setStopped(false); setHtml($("#banner"), ""); toast("Reconnected"); }
    if (hoodError) { hoodError = false; setHtml($("#banner"), ""); }
    if (!force && s.stamp === stamp) return;
    if (!force && document.hidden && stamp !== null) return;   // a save while the window is hidden: drawn when it's shown again
    const d = await api(`/api/hood/${encodeURIComponent(hood)}`);
    if (stale()) return;
    const first = stamp === null, newSave = !first && d.stamp !== stamp;
    data = splitPets(d); stamp = d.stamp;
    if (newSave && !studioWin) { saveSummary(d); store.set("startSaved", true); }   // (8.37) Start here's "Save in the game" is done
    try {   // a drawing problem must not look like "the tracker has stopped"
      render(newSave);
      setStatus();
      updateBadges();
      if (first || newSave) renderHoods();   // the areas under it in the switcher count its households
      if (treeFocus) renderTree();
      if (panel && !panelDirty && !$("#drawer").contains(document.activeElement)) calmPanel();
    } catch (err) { console.error(err); toast("Couldn't show part of the page: something in this save looked unexpected. The rest still works.", true); }
    if (studioWin) return;   // (the rest is the tracker window's: its checks, badges and notices)
    if (first || newSave) setTimeout(loadHealth, newSave ? 3000 : 0);
    if (first || newSave) loadChallenges();
    healthRail();   // (Phase 5) Look after's dots, asked again after each save
    if (first || newSave) { const hk = current; setTimeout(() => { if (current === hk) healthLineLoad(hk).catch(() => {}); }, newSave ? 3500 : 800); }
    renderOffNote();
    if (first) loadModsNote();
    if (first && !welcomed) {   // once per start: the basics tour for a new player, or what's new after an update
      welcomed = true;
      if (!store.get("toured", false)) { store.set("seenVersion", pageVersion || ""); setTimeout(() => { if (!tour && !$("#ask").open) { firstRunTour = true; startTour("basics"); } }, 600); }
      else whatsNewCheck(pageVersion);
    }
  } catch (e) {
    if (stale()) return;
    if (e.raw === "no such neighbourhood") {   // it left the game (Versions & backups): show another one
      if (!verReopen) await loadHoods().catch(() => {});
      return;
    }
    if (e.status) {   // the tracker answered but couldn't read this neighbourhood: it hasn't stopped, and the
      if (offline) { offline = false; setStopped(false); }   // switcher stays usable so another one can be picked (PG2)
      hoodError = true;
      setHtml($("#banner"), `<div class="banner" role="alert">⚠ <div><b>Couldn't read this neighbourhood${errWhy(e) ? ":" : "."}</b> ${esc(errWhy(e))}${errWhy(e) && !/[?!]$/.test(errWhy(e)) ? "." : ""} Try again in a moment, or pick another neighbourhood.</div></div>`);
      return;
    }
    offline = true;
    setStopped(true);
    $("#dot").className = "dot off";
    $("#status").textContent = "Tracker has stopped";
    setHtml($("#banner"), `<div class="banner" role="alert">⚠ <div><b>The tracker has stopped.</b> Open <b>Sims 2 Tracker</b> again to continue. This page reconnects by itself.</div></div>`);
  }
}
let progress = null, trackerClosed = false, gameOpen = false, pageVersion = null, welcomed = false, hoodError = false, pendingLoc = null, pendingAt = 0;
/* (8.35) A side-bar button before the neighbourhood is read says why nothing opens yet. */
const hasData = () => !!data || (toast(!hoods.length && !progress?.busy ? "There's no neighbourhood to show yet. Play one in the game and save, and it appears here." : hoodError ? "This neighbourhood couldn't be read. Pick another one, or try again in a moment." : "Still reading this neighbourhood. It opens in a moment."), false);
/* A folder just added that turned out to have no neighbourhoods: say so once its reading is over (I-PG3). */
function pendingEmpty(res) {
  if (!pendingLoc || res.hoods.some(h => h.instance === pendingLoc) || res.progress?.busy || Date.now() - pendingAt < 12000) return;
  pendingLoc = null;
  toast("No neighbourhoods in that folder yet. Choose the folder with a Neighborhoods folder inside.");
}
/* While the tracker has stopped, the table and panels can't be used (inert) and are dimmed. */
document.addEventListener("click", e => { if (e.target.closest("[data-open-health]")) $("#healthBtn").click(); });
function setStopped(on) {
  document.body.classList.toggle("stopped", on);
  for (const id of ["main", "drawer", "rail"]) { const el = document.getElementById(id); if (el) el.inert = on; }
}
/* A reminder when the game opens: babies born early in a session can copy an older sibling's
   looks ("first-born syndrome"), so roll the pacifier in Create-a-Sim first. Once per 6 hours. */
function showPacifierTip() {
  if (store.get("pacifierOff", false) || Date.now() - store.get("pacifierShown", 0) < 6 * 3600e3) return;
  // only when it matters: someone in a household on a lot is expecting, or has a partner and is old enough for a baby
  const grown = new Set(["Young Adult", "Adult"]);
  if (data && !data.sims.some(x => !x.dead && !x.gone && famById(x.family_id)?.lot && (x.expecting || (x.partner && grown.has(x.age))))) return;
  store.set("pacifierShown", Date.now());
  $("#tipBanner").innerHTML = `<div class="banner" role="status">${ic("info")} <div><b>The Sims 2 is open.</b> Expecting a baby this session? Roll the pacifier in Create-a-Sim first (randomise a few Sims, then leave without saving) or use a resetter, so the new baby doesn't copy an older sibling's looks.`
    + `<div style="margin-top:6px;display:flex;gap:8px;flex-wrap:wrap"><button class="btn small" id="tipOk">Got it</button><button class="btn link small" id="tipOff">Don't remind me</button></div></div></div>`;
  $("#tipOk").onclick = () => { $("#tipBanner").innerHTML = ""; };
  $("#tipOff").onclick = () => { store.set("pacifierOff", true); $("#tipBanner").innerHTML = ""; toast("Pacifier reminder off. Turn it back on in Settings."); };
}
let progSaid = "";
function setStatus() {
  if (!data) return;
  const live = data.status === "live";
  if (progress && progress.busy) {
    $("#dot").className = "dot busy";   // the dot only pulses while the tracker is working
    $("#status").innerHTML = progOfHtml(progress);
    return;
  }
  $("#dot").className = "dot" + (live ? "" : " idle");
  const saved = new Date(data.stamp * 1000).toDateString() === new Date().toDateString() ? clock(data.stamp) : when(data.stamp);
  // the words that change rarely are announced (#status is a live region); clocks and times sit beside it (#stClock)
  $("#status").innerHTML = live ? `${gameOpen ? (playingNow ? (playingNow.where === "lot" ? `Playing now: <button class="btn link st-live" data-open-live title="See everyone on the lot, live">${playingLotText(false)}</button>` : "Playing now: in the neighbourhood view") : "Game running<span class=\"st-more\"> · the tracker waits until you save</span>") : "Up to date"}`
    : `Not in your game folder`;
  $("#stClock").innerHTML = live ? `${gameOpen && playingNow ? `${playingNow.where === "lot" ? playingClock() : ""} · since ${esc(clock(playingNow.since))}` : ""} · last save ${esc(saved)}`
    : ` · copy from ${esc(when(data.stamp))}`;   // the rest is in the tooltip on narrow windows
  liveRail();
  $("#status").title = !live ? "This neighbourhood isn't in your game's save folder right now, so you're seeing what the tracker remembers."
    : gameOpen ? `The Sims 2 is open, so the tracker keeps out of its way. Saves still show here within a few seconds; the Save check and new Album pictures wait until you close it. Last save ${when(data.stamp)}.`
    : `Watching your game. Last save ${when(data.stamp)}. Save in The Sims 2 and this page updates within a few seconds.`;
  setHtml($("#banner"), data.online_only ? `<div class="banner" role="alert">⚠ <div><b>The tracker can't read this neighbourhood's latest save: OneDrive keeps it online only.</b> It shows the save it last read OK (${esc(when(data.stamp))}). In File Explorer, right-click the neighbourhood's folder and choose Always keep on this device.</div></div>`
    : data.warning ? `<div class="banner" role="alert">⚠ <div><b>The tracker couldn't read your latest save.</b> It keeps trying, and shows the save it last read OK (${esc(when(data.stamp))}).`
    + (data.read_fails >= 2 ? ` <b>It has failed on ${data.read_fails} saves in a row, which can be a sign of damage:</b> keep your backups, and check before playing on.` : "")
    + ` <button class="btn link small" data-open-health style="padding:0">Open the Save check</button></div></div>` : "");
}

