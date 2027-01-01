/* ================= the quick finder (Ctrl+K) ================= */
const FINDER_TABS = [
  ["Birthdays", "Rotation", () => openPanel({kind: "rotation", tab: "bdays"}), "D"],
  ["Days played", "Rotation", () => openPanel({kind: "rotation", tab: "step"})],
  ["Legacy family", "Legacy & challenges", () => openPanel({kind: "challenge", tab: "legacy"})],
  ["Heirs", "Legacy & challenges", () => openPanel({kind: "challenge", tab: "legacy"})],
  ["Rounds and turns", "Rotation", () => openPanel({kind: "rotation", tab: "settings"}), "", "rotation settings"],
  ["Play sessions", "Timeline", () => openPanel({kind: "recent", tab: "log"}), "", "play log"],
  ["Automatic backups", "Versions & backups", () => openPanel({kind: "versions", home: current, tab: "settings"}), "", "backup settings"],
  ["Careers", "Careers & Iconic Sims", () => openPanel({kind: "guides", tab: "careers"})],
  ["Iconic Sims", "Careers & Iconic Sims", () => openPanel({kind: "guides", tab: "legends"}), "I"],
  ["Local stars", "Careers & Iconic Sims", () => openPanel({kind: "guides", tab: "legends"})],
  ["Lots", "Map", () => openPanel({kind: "lots"})],
  ["Find a partner", "Relationships", () => openTool("partnerBtn"), "P", "single date marry match"],
  ["Game stability", "Downloads check", () => openTool("stabBtn"), "", "crash crashes pink soup unstable graphics memory texture"],
  ["Copy details for help", "Help", () => openTool("helpDetBtn"), "", "support log details report problem bug"],
  ["Sims' missing custom content", "Downloads check", () => openCc(undefined, "ccSims")],
  ["Saved mod lists", "Downloads check", () => openCc(undefined, "ccBackups"), "", "copies of your mod list"],
  ["Mod archive", "Downloads check", () => openCc(undefined, "ccArchive")],
  ["TS2 Extender and the Live link", "Live", () => openLiveGame()],
  ["Neighbourhood health", "Today", () => openPanel({kind: "today"})],
  ["Start here", "Today", () => { store.set("startNew", true); store.set("startDone", false); openPanel({kind: "today"}); }],
  ["Arrange Today", "Today", () => { openPanel({kind: "today"}); setTimeout(() => $("#dHead [data-today-arrange]")?.click(), 0); }]];
const SETTING_WORDS = {density: "row height spacing compact", toastLen: "message notification time", keysOn: "keyboard shortcut keys hotkeys", readEasy: "dyslexia font spacing", cbSafe: "color blind colour", railAll: "side bar more tools",
  startToday: "start page opens", gameFocus: "second screen focus"};   // (E21) other words each is looked for by
/* Ctrl+K's Settings entries: each section of the Settings panel, by its id, plus a few other words people look for. */
const FINDER_SETTINGS = [...SET_SECTIONS.filter(([id]) => id !== "setLive").map(([id, label]) => [label, id, id === "setCopies" ? "copies of the game" : ""]), ["Colours", "setLook", "look and colours appearance dark mode light theme high contrast", "theme"], ["Text size", "setLook", "bigger smaller font zoom", "textSize"],
  ["Desktop and Start menu", "setShortcuts", "shortcuts icon"], ["Daily data copies", "setData", "daily copies of your data"],
  ["Try new versions first", "setUpd", "trial beta early updates"], ["Which version you have", "setUpd", "version number latest check for updates"],
  ["Remind me to roll the pacifier", "setRemind", "baby reminder"], ["Add a copy of the game", "setCopies", "install folder"],
  ...[["setLook", [...LOOK_PREFS.filter(p => !["toastLen", "keysOn"].includes(p[0])), ...LOOK_CHECKS]], ["setComfort", [...LOOK_PREFS.filter(p => ["toastLen", "keysOn"].includes(p[0])), ...COMFORT_CHECKS]]]
    .flatMap(([at, list]) => list.filter(p => !["theme", "textSize"].includes(p[0])).map(p => [p[1], at, SETTING_WORDS[p[0]] || "", p[0]]))];
function finderSettings(id, pref) {   // pref: one choice's own box, which gets the keyboard
  openPanel({kind: "settings", section: id, pref});
}
function finderItems(text) {
  const words = searchWords(text), q = words.length ? foldText(text) : "", out = [];
  const keyOf = id => (Object.entries(KEYS).find(([, v]) => v === id) || [])[0];
  const add = (label, where, run, key, kind, also = "") => {   // also: other words it's found by (an old name: Part 8, P15)
    const l = foldText(label), i = l.indexOf(q);
    if (q && (i < 0 || words.some(w => w.starts)) && !hitsAll(`${l} ${foldText(where)} ${also}`, words)) return;
    // (1431) 3: each word starts one of its own words (where it is counts only beside another word); 4: only inside one
    // (1556: of the words it doesn't show, three letters must be a whole one: "son" listed Make for the game, for its "songs")
    const at = (t, w) => ` ${t} `.includes(" " + w), own = w => at(l, w) || at(also, w.length > 3 ? w : w + " "), starts = words.some(own) && words.every(w => own(w) || at(foldText(where), w));
    out.push({label, where, run, key, kind, rank: !q ? 0 : i === 0 ? 0 : l.includes(" " + q) ? 1 : i >= 0 ? 2 : starts ? 3 : 4});
  };
  for (const b of document.querySelectorAll("#rail .rail-item, .top-tools .rail-icon")) {
    if (b.id === "moreBtn") continue;
    // (Phase 5) a tool kept under More tools is still found here, and shows while it's open
    const underMore = document.documentElement.hasAttribute("data-rail-simple") && !!b.closest("[data-more]");
    if (b.hidden || b.closest("[hidden]") || (getComputedStyle(b).display === "none" && !underMore)) continue;   // tools the side bar hides
    const label = (b.querySelector(".lbl")?.textContent || b.getAttribute("aria-label") || "").trim();
    if (label) add(label, "Tool", () => b.click(), (keyOf(b.id) || "").toUpperCase(), "tool", b.dataset.also || "");
  }
  add("Export", "Tool", () => $("#exportBtn").click(), "", "tool");
  add("Tours", "Help", () => tourMenu(), "", "tool");
  add("What's new in the tracker", "Help", () => newsOpen(), "", "tool");
  if (!q) return out.filter(x => !x.label.startsWith("Export"));
  // (8.35) D is Scene's once Studio is there (shell.js), so Birthdays shows it only while D still opens Birthdays
  for (const [label, where, run, key, also] of FINDER_TABS) add(label, where + " tab", run, key === "D" && KEYS.d !== "bdayBtn" ? "" : key, "tab", also);
  for (const [label, id, also, pref] of FINDER_SETTINGS) add(label, "Settings", () => finderSettings(id, pref), "", "setting", also);
  // (8.37, interface item 3) Help's pages, found by their question or any word on them
  if (typeof helpGroups === "function") for (const g of helpGroups()) for (const p of g.pages) {
    const page = foldText(p.t + " " + String(p.b || "").replace(/<[^>]+>/g, " "));
    if (hitsAll(page, words)) out.push({label: p.t, where: "Help", run: () => openPanel({kind: "help", page: p.id}), key: "", kind: "help", rank: foldText(p.t).includes(q) ? 2 : 3});
  }
  if (data) {
    let found = 0;
    for (const x of data.sims) if (!x.species && (x.first || x.last)) {
      const was = out.length, twin = simWhich(x);
      add(fullName(x), twin ? `Sim · ${twin}` : x.dead ? "Sim · died" : x.household ? `Sim · ${x.household}` : "Sim", () => openPanel({kind: "sim", guid: x.guid, tab: "overview"}), "", "sim");
      // (210) a job, Lifetime Want or note, as the search box above the table finds; said beside the name
      const why = out.length === was && q.length > 2 && found < 12 ? simFinds(x, words) : null;
      if (why) { found++; out.push({label: fullName(x), where: `${why.what}: ${why.text}`, run: () => openPanel({kind: "sim", guid: x.guid, tab: why.what === "Note" ? "notes" : "overview"}), key: "", kind: "about", rank: 3}); }
    }
    for (const f of data.families) if (f.household && f.name) {
      const was = out.length, open = tab => () => openPanel({kind: "family", id: f.id, tab});
      add(`The ${famLabel(f)} household`, "Household", open("members"), "", "family");
      const note = out.length === was && q.length > 2 && notesFor("family:" + f.id).find(n => hitsAll(foldText(n.text), words));
      if (note) out.push({label: `The ${famLabel(f)} household`, where: `Note: ${snipAt(note.text, words)}`, run: open("notes"), key: "", kind: "about", rank: 3});
    }
    for (const l of data.lots || []) if (l.name) add(l.name, "Lot", () => openMap(l.id), "", "lot");
  }
  const order = {tool: 0, tab: 1, setting: 2, family: 3, sim: 4, lot: 5, about: 6, help: 7};
  return out.sort((a, b) => a.rank - b.rank || order[a.kind] - order[b.kind] || a.label.localeCompare(b.label)).slice(0, 40);
}
let finderList = [], finderAt = 0;
function finderDraw() {
  finderList = finderItems($("#fq").value);
  finderAt = Math.min(finderAt, Math.max(0, finderList.length - 1));
  $("#fList").innerHTML = finderList.length ? finderList.map((x, i) => `<li role="option" id="fo${i}" class="finder-item" data-i="${i}" aria-selected="${i === finderAt}">`
      + `<span class="fi-label">${esc(x.label)}</span><span class="fi-where">${esc(x.where || "")}</span>${x.key ? `<kbd aria-hidden="true">${esc(x.key)}</kbd>` : ""}</li>`).join("")
    : `<li class="finder-none" role="presentation">Nothing found. Try part of a name.</li>`;
  $("#fq").setAttribute("aria-activedescendant", finderList.length ? "fo" + finderAt : "");
  $("#fList").querySelector('[aria-selected="true"]')?.scrollIntoView({block: "nearest"});
}
function finderOpen() {
  const d = $("#finder");
  if (d.open) return $("#fq").select();
  closeMenus(); swOpen(false); exportOpen(false);
  $("#fq").value = ""; finderAt = 0; finderDraw();
  d.showModal(); $("#fq").focus();
}
function finderGo(i) {
  const x = finderList[i];
  if (!x) return;
  $("#finder").close();
  x.run();
}
$("#fq").addEventListener("input", () => { finderAt = 0; finderDraw(); });
$("#fq").addEventListener("keydown", e => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    if (finderList.length) finderAt = (finderAt + (e.key === "ArrowDown" ? 1 : -1) + finderList.length) % finderList.length;
    finderDraw();
  } else if (e.key === "Enter") { e.preventDefault(); finderGo(finderAt); }
});
$("#fList").addEventListener("click", e => { const li = e.target.closest("[data-i]"); if (li) finderGo(+li.dataset.i); });
$("#finder").addEventListener("click", e => { if (e.target === $("#finder")) $("#finder").close(); });   // a click outside the box

/* ================= peek cards ================= */
/* Over a Sim or household link in a window or the map's side panel: a short card after 600 ms, or straight away
   when the link gets keyboard focus. Never in the main table. Esc closes it. */
function famPeekHtml(f) {
  const members = f.members.map(g => simsByGuid().get(g)).filter(x => x && !x.dead && !x.gone);
  const pos = (rot().order || []).indexOf(f.id) + 1, r = rot();
  const rows = [["Sims", String(members.length)], ["Funds", money(f.funds)], ["Rotation", pos ? `Number ${pos}${r.up_next === f.id ? " · up next" : ""}` : ""],
    ["Played", lastPlayedText(f, false)],
    ["Note", r.passed?.includes(f.id) ? "Passed over this round" : r.skipped?.includes(f.id) ? "Sitting out this round" : ""]].filter(([, v]) => v);
  return `<div class="peek-faces">${members.slice(0, 6).map(m => faceHtml(m)).join("")}</div><h4>The ${esc(f.name)} household</h4>`
    + `<dl>${rows.map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")}</dl>`;
}
let peekTimer = 0, peekFor = null;
function peekShow(el) {
  const g = el.dataset.openSim || el.dataset.mapSim, fid = el.dataset.family;
  const s = g && simsByGuid().get(g), f = fid && famById(+fid);
  if (!s && !f) return;
  const hc = $("#hovercard");
  hc.innerHTML = s ? hoverHtml(s).replace(/<div class="tip">.*?<\/div>/, "") : famPeekHtml(f);
  hc.classList.add("show", "peek"); peekFor = el;
  const b = el.getBoundingClientRect(), w = hc.offsetWidth, h = hc.offsetHeight;
  let x = b.right + 10, y = b.top;
  if (x + w > innerWidth - 8) x = b.left - w - 10;
  if (x < 8) { x = Math.min(innerWidth - w - 8, Math.max(8, b.left)); y = b.bottom + 8; }
  if (y + h > innerHeight - 8) y = Math.max(8, innerHeight - h - 8);
  hc.style.left = x + "px"; hc.style.top = y + "px";
}
function peekHide() { clearTimeout(peekTimer); if (peekFor) { peekFor = null; $("#hovercard").classList.remove("show", "peek"); } }
const PEEK_AT = "[data-open-sim], [data-map-sim], [data-family]";
for (const area of [$("#drawer"), $("#mapSide")]) {
  area.addEventListener("mouseover", e => {
    const el = e.target.closest(PEEK_AT);
    if (!el || el === peekFor) return;
    peekHide();
    peekTimer = setTimeout(() => el.isConnected && el.matches(":hover") && peekShow(el), 600);
  });
  area.addEventListener("mouseout", e => { const el = e.target.closest(PEEK_AT); if (el && !el.contains(e.relatedTarget)) peekHide(); });
  area.addEventListener("focusin", e => { const el = e.target.closest(PEEK_AT); peekHide(); if (el && el.matches(":focus-visible")) peekShow(el); });
  area.addEventListener("focusout", peekHide);
  area.addEventListener("click", peekHide, true);
  area.addEventListener("scroll", peekHide, true);
}
window.addEventListener("keydown", e => { if (e.key === "Escape" && peekFor) { peekHide(); e.stopPropagation(); } }, true);   // before anything else hears Esc

/* ================= sorting, and each heading's ⋯ menu ================= */
/* Sorted by a column: the Sims in each household (households stay in rotation order), or everyone together with All Sims
   in one list (Who's listed ▾). null: rotation order, or by name in one list. */
const oneList = () => $("#showFlat").checked;
const sortNow = () => { const v = store.get("sortBy", null); return v && typeof v === "object" && v.col && cols().some(c => c[0] === v.col) ? v : null; };
const LOOK_RANK = {pretty: 0, "pretty-like": 1, "ugly-like": 3, ugly: 4};
function sortVal(s, key) {
  const num = v => (v === "" || v == null || Number.isNaN(+v)) ? null : +v;
  if (key === "first") return `${s.last || ""} ${s.first || ""}`.trim().toLowerCase() || null;
  if (key === "age") { const i = AGE_ORDER_JS.indexOf(s.age); return i < 0 ? null : i; }
  if (key === "bday") return bday(s)?.days ?? null;
  if (key === "sim_days") return simDays(s);
  if (key === "looks") return LOOK_RANK[mine(s, "looks")] ?? null;
  if (key === "notes") return notesFor(s.guid).length || null;
  if (key === "asp_points" || key === "happiness" || key === "level") return num(s[key]);
  if (key === "generation") return num(autoValue(s.guid, key));
  if (key === "role") return autoValue(s.guid, key) || null;
  if (key.startsWith("sk_")) return num(s.skills?.[key.slice(3)]);
  if (key.startsWith("pe_")) return num(s.personality?.[key.slice(3)]);
  if (key.startsWith("in_")) return num(s.interests?.[+key.slice(3)]);
  if (key.startsWith("ho_")) return num(s.hobbies?.[key.slice(3)]);
  if (key.startsWith("hs_")) { const v = hiddenValue(s, key.slice(3)); return num(v) ?? (v || null); }
  if (key.startsWith("x_")) { const v = moreValue(s, key); return num(v) ?? (v ? String(v).toLowerCase() : null); }
  if (key === "funds") return num(data.families.find(f => f.id === s.family_id && f.household)?.funds);
  if (key === "household") return (s.household || "").toLowerCase() || null;
  const v = s[key];
  return v === "" || v == null ? null : typeof v === "number" ? v : String(v).toLowerCase();
}
function sortSims(list) {
  const sb = sortNow() || (oneList() ? {col: "first", dir: "up"} : null);
  if (!sb) return list;
  const k = sb.dir === "down" ? -1 : 1;
  return list.map((s, i) => [sortVal(s, sb.col), i, s]).sort((a, b) => {
    if (a[0] == null || b[0] == null) return (a[0] == null) - (b[0] == null) || a[1] - b[1];   // empty ones last, either way
    const c = typeof a[0] === "number" && typeof b[0] === "number" ? a[0] - b[0] : String(a[0]).localeCompare(String(b[0]), undefined, {numeric: true});
    return c * k || a[1] - b[1];
  }).map(x => x[2]);
}
function setSort(col, dir) {
  store.set("sortBy", dir ? {col, dir} : null);
  render();
  document.querySelector(`#grid thead th[data-col="${col}"] .th-sort`)?.focus({preventScroll: true});
  const c = cols().find(x => x[0] === col);
  $("#saveSay").textContent = (dir ? `Sorted by ${c ? c[1] : col}, ${dir === "up" ? "lowest" : "highest"} first${oneList() ? "" : ", within each household"}` : oneList() ? "Sorted by name" : "Back in rotation order");
}
document.addEventListener("click", e => {
  const b = e.target.closest("#grid .th-sort");
  if (!b) return;
  const sb = sortNow(), col = b.dataset.sort;
  setSort(col, sb?.col !== col ? "up" : sb.dir === "up" ? "down" : null);
});
/* ⋯ (or right-click) on a heading: what the column is, and sort, move, hide. */
function colCtxOpen(col, at) {
  const C = cols(), i = C.findIndex(c => c[0] === col), c = C[i], sb = sortNow(), m = $("#colCtx");
  if (!c) return;
  const btn = (act, icon, label, off) => `<button type="button" role="menuitem" data-cc="${act}"${off ? " disabled" : ""}><span aria-hidden="true">${icon}</span><span>${label}</span></button>`;
  m.innerHTML = `<div class="ctx-head"><b>${esc(c[1])}</b>${c[3] ? `<small>${esc(c[3])}</small>` : ""}</div>`
    + btn("up", "▲", "Sort lowest first", sb?.col === col && sb.dir === "up") + btn("down", "▼", "Sort highest first", sb?.col === col && sb.dir === "down")
    + (sb ? btn("none", "↺", oneList() ? "Sort by name" : "Rotation order") : "")
    + btn("flat", "☰", oneList() ? "Household by household" : "All Sims in one list")
    + btn("left", "←", "Move left", i === 0) + btn("right", "→", "Move right", i === C.length - 1)
    + (col === "first" ? "" : btn("hide", "✕", "Hide this column"))
    + (colsMoved() ? btn("reset", "⟲", "Columns in the usual order") : "");
  m.dataset.col = col; m.hidden = false;
  const r = at.getBoundingClientRect ? at.getBoundingClientRect() : {left: at.x, bottom: at.y};
  m.style.left = Math.min(innerWidth - m.offsetWidth - 8, Math.max(8, r.left)) + "px";
  m.style.top = Math.min(innerHeight - m.offsetHeight - 8, r.bottom + 4) + "px";
  m.querySelector("button:not([disabled])")?.focus();
}
function colCtxClose(back) {
  const m = $("#colCtx");
  if (m.hidden) return;
  m.hidden = true;
  if (back) document.querySelector(`#grid thead th[data-col="${m.dataset.col}"] .th-more`)?.focus();
}
document.addEventListener("click", e => {
  const more = e.target.closest("#grid .th-more");
  if (more) { e.stopPropagation(); return $("#colCtx").hidden || $("#colCtx").dataset.col !== more.dataset.colMore ? colCtxOpen(more.dataset.colMore, more) : colCtxClose(); }
  const b = e.target.closest("#colCtx [data-cc]");
  if (!b) { if (!e.target.closest("#colCtx")) colCtxClose(); return; }
  const col = $("#colCtx").dataset.col, act = b.dataset.cc, keys = cols().map(c => c[0]), i = keys.indexOf(col);
  colCtxClose(true);
  if (act === "up" || act === "down") setSort(col, act);
  else if (act === "none") setSort(col, null);
  else if (act === "flat") {
    $("#showFlat").click();
    $("#saveSay").textContent = oneList() ? "All Sims in one list" : "Household by household";
    document.querySelector(`#grid thead th[data-col="${CSS.escape(col)}"] .th-more`)?.focus({preventScroll: true});
  }
  else if (act === "left" || act === "right") moveCol(col, i + (act === "left" ? -1 : 1));
  else if (act === "reset") $("#colReset").click();
  else if (act === "hide") {
    const was = store.get("colHide", []), h = colHidden(); h.add(col);
    store.set("colHide", [...h]); showDot(); render();
    undoToast(`${cols().length ? "Column hidden" : "Hidden"}. Columns ▾ brings it back`, () => { store.set("colHide", was); showDot(); render(); });
  }
});
document.addEventListener("contextmenu", e => {
  const th = e.target.closest("#grid thead th[data-col]");
  if (!th) return;
  e.preventDefault();
  colCtxOpen(th.dataset.col, {x: e.clientX, y: e.clientY});
});
$("#colCtx").addEventListener("keydown", e => {
  const items = [...$("#colCtx").querySelectorAll("button:not([disabled])")], i = items.indexOf(document.activeElement);
  if (e.key === "Escape" || e.key === "Tab") { e.preventDefault(); e.stopPropagation(); colCtxClose(true); }
  else if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); items[(i + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]?.focus(); }
});

/* ================= saved views ================= */
const VIEW_KEYS = ["showFlat", "showBin", "showTownies", "showDead", "showGone", "hideUgly", "showFaces", "showAsp", "showSkills", "showPers",
  "showMore", "showInterests", "showHobbies", "showTalents", "showHidden"];
const ONLY = {
  single: ["Only single townies", s => !s.playable && canDate(s) && !s.partner, "No single townies", "There are no single townies old enough to date."],
  heirs: ["Only heirs", s => isHeir(s), "No heirs yet", "In a legacy family, mark each generation's heir on their page. Choose the family in <b>Legacy &amp; challenges</b>."],
  dead: ["Only Sims who died",   /* (E35: in views saved before 8.89) */ s => !!s.dead, "Nobody has died", "Sims who die in this neighbourhood are listed here."],
  chal: ["Only households in a challenge", s => s.family_id != null && !!challengeFor(s.family_id), "Nobody is in a challenge", "Start one for a household in <b>Legacy &amp; challenges</b>."],
  platinum: ["Only permanent platinum", s => !!s.perm_platinum && !s.dead, "No permanent platinum yet", "Sims get it by fulfilling their Lifetime Want."]};
/* (215) What an empty table says: a view's own reason, and the way out of it. */
function emptyTableHtml() {
  const only = ONLY[viewOnly()], fit = only && data.sims.filter(s => !s.species && only[1](s)).length;
  // (432) the Sims are there, but Who's listed leaves them out
  if (fit) return `<h2>None of them are listed</h2>${fit === 1 ? "One Sim fits" : `${fit} Sims fit`} this view, but <b>Who's listed ▾</b> leaves ${fit === 1 ? "them" : "them all"} out. <button class="btn small" type="button" data-view-again>Open the view again</button> <button class="btn small" type="button" data-view-all>Show everyone</button>`;
  if (only === ONLY.single && !data.sims.some(s => !s.species && !s.playable && !s.dead && !s.gone)) return `<h2>No townies</h2>This neighbourhood has none. <button class="btn small" type="button" data-view-all>Show everyone</button>`;
  return only ? `<h2>${only[2]}</h2>${only[3]} <button class="btn small" type="button" data-view-all>Show everyone</button>`
    : `<h2>Nobody to show</h2>Try turning on more groups under <b>Who's listed ▾</b>.`;
}
const VIEW_STARTERS = [
  {id: "s-mine", name: "My households", s: {showBin: true, showTownies: false, showDead: false, showGone: false, only: null, sortBy: null, q: ""}},
  {id: "s-single", name: "Single townies", s: {showBin: false, showTownies: true, showDead: false, showGone: false, hideUgly: false, only: "single", sortBy: {col: "age", dir: "up"}, q: ""}},
  {id: "s-heirs", name: "Heirs", s: {showBin: true, showTownies: false, showDead: true, showGone: false, only: "heirs", sortBy: null, q: ""}},
  {id: "s-chal", name: "In a challenge", s: {showBin: true, showTownies: false, showDead: false, showGone: false, only: "chal", sortBy: null, q: ""}},
  {id: "s-plat", name: "Permanent platinum", s: {showBin: true, showTownies: true, showDead: false, showGone: false, only: "platinum", sortBy: null, q: ""}}];
const viewOnly = () => { const v = store.get("viewOnly", ""); return ONLY[v] ? v : null; };
const myViews = () => (store.get("views", []) || []).filter(v => v && v.id && v.name && v.s);
/* What a view keeps: everything that decides what the table shows. */
function viewNow() {
  const out = {only: viewOnly(), sortBy: store.get("sortBy", null), q: $("#q").value, whereShow: store.get("whereShow", "all"),
    colHide: store.get("colHide", []), colOrder: store.get("colOrder", null), colKnown: COL_ADDED_OFF};
  for (const k of VIEW_KEYS) out[k] = $("#" + k).checked;
  return out;
}
function viewApply(v) {
  const st = v.s;
  searchShow = null;   // a saved view wins over Show them's for-this-search choices
  if (!("showFlat" in st)) { $("#showFlat").checked = false; store.set("showFlat", false); }   // (views from before it, and the ready-made ones: by household)
  for (const k of VIEW_KEYS) if (k in st) { $("#" + k).checked = !!st[k]; store.set(k, !!st[k]); }
  if ("whereShow" in st) { $("#whereShow").value = st.whereShow || "all"; store.set("whereShow", st.whereShow || "all"); }
  // a view saved before a column was added keeps that column unticked (Part 9 review)
  if ("colHide" in st) store.set("colHide", [...new Set([...(st.colHide || []), ...COL_ADDED_OFF.filter(k => !(st.colKnown || []).includes(k))])]);
  if ("colOrder" in st) store.set("colOrder", st.colOrder || null);
  store.set("sortBy", st.sortBy || null);
  store.set("viewOnly", st.only || "");
  if ("q" in st) $("#q").value = st.q || "";
  store.set("viewAt", v.id);
  uglyRow(); showDot(); viewShow(); render();
  $("#saveSay").textContent = `Showing the view ${v.name}`;
}
/* The name on the button: the view you picked, while nothing has changed since. */
function viewShow() {
  const at = [...VIEW_STARTERS, ...myViews()].find(v => v.id === store.get("viewAt", ""));
  const same = at && Object.entries({showFlat: false, ...at.s}).every(([k, v]) => JSON.stringify(viewNow()[k] ?? null) === JSON.stringify(v ?? null));
  $("#viewName").textContent = same ? at.name : "Views";
  $("#viewMenu summary").classList.toggle("on", !!same);
  const only = viewOnly();
  $("#viewOnly").hidden = !only;
  if (only) $("#viewOnly").innerHTML = `${esc(ONLY[only][0])} <span aria-hidden="true">✕</span><span class="sr">: show everyone</span>`;
}
function viewMenuDraw() {
  const at = store.get("viewAt", ""), mine = myViews();
  const row = (v, own) => `<div class="view-row"><button type="button" class="view-go${v.id === at && $("#viewName").textContent === v.name ? " on" : ""}" data-view="${esc(v.id)}">${esc(v.name)}</button>`
    + (own ? `<button type="button" class="btn subtle small" data-view-rename="${esc(v.id)}" aria-label="Rename ${esc(v.name)}" title="Rename">✎</button><button type="button" class="btn subtle small" data-view-del="${esc(v.id)}" aria-label="Delete ${esc(v.name)}" title="Delete">✕</button>` : "") + `</div>`;
  $("#viewPanel").innerHTML = `<div class="menu-head">Ready-made</div>` + VIEW_STARTERS.map(v => row(v, false)).join("")
    + `<div class="menu-head">Your views</div>` + (mine.length ? mine.map(v => row(v, true)).join("") : `<p class="menu-note">None yet. Set the table up the way you like, then save it here.</p>`)
    + `<div class="menu-foot"><button class="btn link small" type="button" data-view-save>＋ Save this view…</button> <button class="btn link small" type="button" data-view-usual>Back to the usual view</button></div>`;
}
$("#viewMenu").addEventListener("toggle", () => { if ($("#viewMenu").open) { closeMenus("viewMenu"); viewMenuDraw(); } });
$("#viewPanel").addEventListener("click", async e => {
  const go = e.target.closest("[data-view]"), ren = e.target.closest("[data-view-rename]"), del = e.target.closest("[data-view-del]");
  if (go) { const v = [...VIEW_STARTERS, ...myViews()].find(x => x.id === go.dataset.view); $("#viewMenu").open = false; if (v) viewApply(v); $("#viewMenu > summary").focus(); return; }   // (1672)
  if (e.target.closest("[data-view-usual]")) { $("#viewMenu").open = false; $("#showReset").click(); $("#viewMenu > summary").focus(); return; }   // (216)
  if (e.target.closest("[data-view-save]")) {
    $("#viewMenu").open = false; $("#viewMenu > summary").focus();   // (1622: where the keyboard comes back to, saved or not)
    const name = await ask({title: "Save this view", html: "<p>Who's listed, the columns, the sort and the search are kept under this name.</p>",
      input: {label: "Name", placeholder: "Such as: Teens to marry off"}, ok: "Save view"});
    if (!name) return;
    const v = {id: "v" + Date.now().toString(36), name: name.slice(0, 40), s: viewNow()};
    // (8.35) a view of the same name is replaced only when you say so, and the 21st isn't saved by dropping the oldest
    const mine = myViews(), same = mine.find(x => x.name.toLowerCase() === v.name.toLowerCase());
    if (!same && mine.length >= 20) return toast("You have 20 views. Delete one to save another.");
    if (same && !await sure(`Replace the view ${same.name}?`, "It's saved again with the table as it is now.", "Replace")) return;
    store.set("views", [...mine.filter(x => x !== same), v]);
    store.set("viewAt", v.id); viewShow(); toast(`View saved: ${v.name}`);
    return;
  }
  if (ren) {
    const v = myViews().find(x => x.id === ren.dataset.viewRename);
    if (!v) return;
    $("#viewMenu").open = false; $("#viewMenu > summary").focus();
    const name = await ask({title: "Rename this view", input: {label: "Name", value: v.name}, ok: "Rename"});
    if (!name) return;
    store.set("views", myViews().map(x => x.id === v.id ? {...x, name: name.slice(0, 40)} : x)); viewShow(); toast("Renamed");
    return;
  }
  if (del) {
    const was = myViews(), v = was.find(x => x.id === del.dataset.viewDel);
    if (!v) return;
    store.set("views", was.filter(x => x.id !== v.id)); viewShow(); viewMenuDraw(); $("#viewPanel [data-view-save]").focus();
    undoToast(`View deleted: ${v.name}`, () => { store.set("views", was); viewShow(); });
  }
});
$("#viewOnly").onclick = () => { store.set("viewOnly", ""); viewShow(); render(); $("#viewMenu > summary").focus(); };   // (1672: it's gone now)
$("#main").addEventListener("click", e => { const v = e.target.closest("[data-view-again]")
  && (VIEW_STARTERS.find(x => x.s.only === viewOnly()) || {id: store.get("viewAt", ""), name: "Sims who died", s: {showBin: true, showTownies: true, showDead: true, showGone: false, only: viewOnly(), sortBy: null, q: ""}});   // (one saved before 8.89)
  if (v) { viewApply({...v, s: {...v.s, whereShow: "all"}}); $("#viewMenu > summary").focus(); } });
$("#main").addEventListener("click", e => { if (e.target.closest("[data-view-all]")) { $("#viewOnly").click(); $("#viewMenu > summary").focus(); } });
/* ================= start ================= */
drawIcons();
// a very wide screen (2560 px and more): offer bigger text once
setTimeout(() => {
  if (store.get("bigTextAsked", false) || innerWidth < 2560 || store.get("textSize", 100) !== 100) return;
  store.set("bigTextAsked", true);
  toast("Your window is very wide. Make the text bigger?", false, 15000, {action: {label: "Make it bigger", run: () => {
    store.set("textSize", 130); window.applyLook?.(); toast("Text is bigger now: Settings → Look & comfort changes it any time.");
  }}});
}, 4000);
/* Keyboard shortcuts (not while typing): / search, ? help, and a letter for each tool. */
$("#main").tabIndex = -1;   // so "Skip to the table" moves the keyboard there
const KEYS = {y: "todayBtn", d: "bdayBtn", e: "chalBtn", o: "relBtn", v: "verBtn", r: "rotBtn", n: "recentBtn", b: "babyBtn", f: "facesBtn", t: "treeBtn", p: "partnerBtn", s: "statsBtn", h: "healthBtn", a: "picsBtn", g: "guidesBtn", l: "liveBtn", m: "mapBtn", i: "famousBtn", c: "ccBtn", "?": "helpBtn"};
/* (E34, E37, E38) Tools with no button of their own in the side bar: each is a tab or a view of the one it belongs to. */
const TOOLS_IN = {
  bdayBtn: ["Birthdays", () => hasData() && openPanel({kind: "rotation", tab: "bdays"})],
  partnerBtn: ["Find a partner", () => hasData() && (panel?.kind === "match" ? closePanel() : openPanel({kind: "match", ...lookSingle()}))],
  lotsBtn: ["Lots", () => hasData() && openPanel({kind: "lots"})],
  famousBtn: ["Iconic Sims", () => hasData() && openPanel({kind: "guides", tab: "legends"})],
  stabBtn: ["Game stability", () => openCc(undefined, "ccStab")],
  helpDetBtn: ["Copy details for help", () => helpDetails()]};
const toolThere = id => !!TOOLS_IN[id] || !!document.getElementById(id);
const toolName = id => TOOLS_IN[id]?.[0] || document.querySelector(`#${id} .lbl`)?.textContent || "";
const openTool = id => TOOLS_IN[id] ? TOOLS_IN[id][1]() : document.getElementById(id)?.click();
for (const [k, id] of Object.entries(KEYS)) document.getElementById(id)?.setAttribute("aria-keyshortcuts", k.toUpperCase());
railTips();
/* Settings → Look and comfort can turn them off, or make them need Alt (WCAG 2.1.4: single-key shortcuts). */
const keyMode = () => store.get("keysOn", "on");
document.addEventListener("keydown", e => {   // Ctrl+K: the quick finder (always on, as in most apps)
  if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === "k") { e.preventDefault(); if (!$("#ask").open && !studioFront()) finderOpen(); }   // (8.37) not over Studio: what it finds would open behind
});
/* (Phase 5) Ctrl shortcuts for common jobs, as in most apps (not while typing, where Ctrl+Z undoes the typing):
   Ctrl+B backs up this neighbourhood, Ctrl+Z is the Undo of the last message that offers one, Ctrl+O opens a shared
   Studio file and Ctrl+, opens Settings. */
document.addEventListener("keydown", e => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || $("#ask").open || tour || e.defaultPrevented || keysInFront()) return;   // (8.37) not for a window in front
  const k = e.key.toLowerCase();
  if (k === "," && $("#settingsBtn")) { e.preventDefault(); $("#settingsBtn").click(); return; }
  if (e.target.closest?.("input, textarea, select, [contenteditable]") && !(k === "z" && e.target.dataset.untouched) || !data) return;   // (untouched: sim_notes.js)
  if (k === "b") {
    e.preventDefault();
    verAction({dataset: {verAct: "backup-live", key: current}}).then(() => { if (panel?.kind === "today") setTimeout(todayExtras, 1500); });
  } else if (k === "z") {
    const act = [...document.querySelectorAll("#toast .toast.show .toast-act:not([disabled])")].filter(b => b.textContent === "Undo").pop();
    if (!act) return;
    e.preventDefault(); act.click();
  } else if (k === "o" && window.Studio?.openShared) { e.preventDefault(); Studio.openShared(); }
});
document.addEventListener("keydown", e => {
  const mode = keyMode();
  if (mode === "off" || e.ctrlKey || e.metaKey || (mode === "alt") !== e.altKey || e.target.closest?.("input, textarea, select, [contenteditable]")) return;
  if (e.defaultPrevented || keysInFront() || $("#lightbox").classList.contains("show")) return;   // (8.37) only the window in front: Studio, a dialog or the big picture
  const key = mode === "alt" && /^Key[A-Z]$/.test(e.code) ? e.code.slice(3).toLowerCase() : e.key;
  if (key === "/" || (mode === "alt" && e.code === "Slash")) { e.preventDefault(); $("#q")?.focus(); return; }
  const id = KEYS[key.length === 1 ? key.toLowerCase() : ""] || (key === "?" ? "helpBtn" : null);
  if (id && toolThere(id) && !$("#ask")?.open) { e.preventDefault(); openTool(id); }
});
(function loadOptions(wait) {
  api("/api/options").then(o => { OPTS = o; optsErr = null; if ((panel?.kind === "sim" && (panel.goalForm || panel.goalItem)) || panel?.kind === "guides") renderPanel(); })
    .catch(e => {   // (8.35) Careers shows why, with Try again, while this keeps trying
      const first = !optsErr && !OPTS;
      optsErr = e;
      if (first && panel?.kind === "guides" && panel.tab === "careers") renderCareers();
      setTimeout(() => loadOptions(Math.min(wait * 2, 30000)), wait);
    });
})(2000);
/* Sims 2 Tracker Studio (stage 1): only a Studio build's server says it's here, and then its own script adds it. */
(function studioBoot(wait) {
  api("/api/status").then(s => { reportsKnown(s); if (studioWin && !s.studio) return location.replace("/");   // (Studio is switched off: the tracker itself)
    if (s.studio && !$("#studioShell")) document.head.appendChild(Object.assign(document.createElement("script"), {id: "studioShell", src: "/studio/shell.js"})); })
    .catch(() => setTimeout(() => studioBoot(Math.min(wait * 2, 30000)), wait));
})(2000);
loadHoods().then(() => { if (!studioWin && openKept()) return; if (store.get("startToday", false) && !studioWin && data && !panel) openPanel({kind: "today"}); }).catch(() => {   // (7.63) Open on Today
  offline = true;
  $("#dot").className = "dot off"; $("#status").textContent = "Tracker not running";
  $("#main").innerHTML = `<div class="welcome"><h2>The tracker isn't running</h2><p>Open <b>Sims 2 Tracker</b> again. This page reconnects by itself.</p></div>`;
});
/* While the window is minimised or hidden the page only checks in once a minute (so the tracker
   knows the window is still open), and catches up the moment it's shown again. */
let lastPoll = 0, polling = false, hoodsPolling = false;
async function poll() {
  if (trackerClosed || polling) return;
  if (Date.now() - lastPoll < (document.hidden ? 60e3 : studioWin && !offline && data ? 10e3 : 0)) return;
  polling = true; lastPoll = Date.now();
  try {
    if (current && data) await refresh(false);
    else if (offline) await loadHoods().then(() => { offline = false; setStopped(false); setHtml($("#banner"), ""); }).catch(() => {});  // keep trying until the tracker is back
  } finally { polling = false; }
}
setInterval(poll, 2500);
document.addEventListener("visibilitychange", () => { if (!document.hidden) { lastPoll = 0; poll(); pollHoods(); } });
setInterval(() => pollHoods(), 5000);
let hoodsSeen = null, hoodsAt = 0;
/* (phase 4c) A check before you play: the game has just started with something new in Downloads since the last
   session that didn't crash, and the one gate found it risky. Said once for each start, while the game loads. */
const preplaySaid = new Set();
function preplayShow(list) {
  for (const p of list || []) {
    const key = `${p.instance}:${p.at}`;
    if (preplaySaid.has(key)) continue;
    preplaySaid.add(key);
    const g = p.gate || {}, n = p.count;
    const why = g.problems?.[0] ? `${String(g.problems[0]).replace(/[.\s]*$/, "")}.${p.advice ? " " + p.advice : ""}` : g.gauge?.near ? g.gauge.line : "";
    toast(`The game is starting with ${n} new file${n === 1 ? "" : "s"} in Downloads since the last time it closed without crashing. ${why} If it crashes, Game stability can find which file.`,
      true, 0, {noDetails: true, action: {label: "Game stability", run: () => openTool("stabBtn")}});
  }
}
let hoodsAsked = 0;
async function pollHoods() {   // pick up neighbourhoods and game folders that appear or go missing
  if (trackerClosed || document.hidden || hoodsPolling || studioWin && hoods.length && Date.now() - hoodsAsked < 30e3) return;
  hoodsAsked = Date.now();
  hoodsPolling = true;
  try {
    // (phase 5.4) the full list only when a save or the game folders changed (the change notices' stamps), and once a
    // minute for the rest (backups made, space); before, every 5 seconds
    const got = await api("/api/changes").catch(() => null), ch = got?.changes || null;
    if (!studioWin || !mainOpen()) preplayShow(got?.preplay);
    const seen = ch ? ch.save + "/" + ch.game_folder : null;
    if (seen !== null && seen === hoodsSeen && hoods.length && Date.now() - hoodsAt < 60e3 && !firstBackupsGoing()) return;
    const res = await api("/api/hoods");
    hoodsSeen = seen; hoodsAt = Date.now();
    showSpace(res.space); showMoved(res.moved); showFirst(res.first); packsInstalled = res.packs || packsInstalled;
    pendingEmpty(res);
    if (!hoods.length) return res.hoods.length ? await loadHoods() : welcomeFrom(res);   // await: a failure stays in here (PG9)
    const sig = (h, i, so, cant) => h.map(x => x.id + x.status + x.name + x.has_image + x.version + "/" + x.backups + "/" + x.stored).join("|") + i.map(x => x.id + x.label + x.enabled + x.hidden + x.available).join("|")
      + (so || []).map(x => x.home + x.versions + x.name).join("|") + (cant || []).map(x => x.instance + x.folder).join("|");
    if (sig(res.hoods, res.instances.filter(i => !i.hidden), res.stored_only, res.unreadable) === sig(hoods, instances, storedOnly, cantRead)) return;
    const backupsWere = hoods.find(h => h.id === current)?.backups;
    hoods = res.hoods; storedOnly = res.stored_only || []; cantRead = res.unreadable || []; instances = res.instances.filter(i => !i.hidden);
    // (8.35) a backup made without the page asking (the one at start) shows on Today too, not only "Not backed up yet"
    if (panel?.kind === "today" && hoods.find(h => h.id === current)?.backups !== backupsWere) todayExtras();
    if (!hoods.find(h => h.id === current) || !hoodsIn(curLoc).length || (pendingLoc && hoodsIn(pendingLoc).length)) return await loadHoods();
    renderHoods();
    if (panel?.kind === "settings" && !$("#drawer").contains(document.activeElement)) renderPanel();
  } catch {} finally { hoodsPolling = false; }
}
window.s2tBoot?.started();   // the whole script has run (page/boot.js)
