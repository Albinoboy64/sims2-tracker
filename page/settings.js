/* ================= careers and Iconic Sims, and the graveyard ================= */
function renderGuidesPanel() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("book")}</span><div class="d-title"><h2 id="dName">Careers &amp; Iconic Sims</h2><p>Every job in your game, and the Sims fans love</p></div>` + closeBtn;
  $("#dActions").innerHTML = "";
  if (panel.tab === "stars") panel.tab = "legends";   // Local stars is part of the Iconic tab now
  setTabs([["careers", "Careers"], ["legends", "Iconic"]]);
  if (panel.tab === "careers") renderCareers();
  else {   // this neighbourhood's own stars first, then the fan favourites from the game's neighbourhoods
    $("#dBody").innerHTML = `<h3 class="sec" style="margin-top:0">Stars of ${esc(data.name)}</h3><div id="gStars"></div><h3 class="sec">Iconic Sims</h3><div id="gIconic"></div>`;
    renderLocalStars($("#gStars"), data.sims.filter(s => !s.species));
    renderIconic($("#gIconic"));
  }
}

function renderGravesPanel() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("headstone")}</span><div class="d-title"><h2 id="dName">Graveyard</h2><p>The Sims who have died in ${esc(data.name)}</p></div>` + closeBtn;
  $("#dActions").innerHTML = "";
  setTabs([]);
  renderGraves(data.sims.filter(x => x.dead && (x.first || x.last)));
}
/* Graveyard & lineage: every Sim who has died, with their family branch, grouped by family name. */
let graveQ = "", graveLegacy = false;
async function renderGraves(dead) {
  const body = $("#dBody");
  const sims = simsByGuid();
  const nm = g => sims.get(g) ? `<button class="simlink" data-open-sim="${g}">${esc(fullName(sims.get(g)))}</button>` : "";
  const list = gs => gs.map(nm).filter(Boolean).join(", ");
  const founder = sims.get(data.prefs?.legacy_founder);
  const gen = new Map();
  if (founder) legacyGens(founder, sims).forEach((g, i) => g.forEach(x => gen.set(x.guid, i + 1)));
  const draw = died => {
    const q = graveQ.trim();
    const shown = dead.filter(x => searchHit(`${fullName(x)} ${x.household || ""}`, q) && (!graveLegacy || !founder || gen.has(x.guid)));
    const groups = new Map();
    for (const x of shown.sort((a, b) => (died.get(b.guid) || 0) - (died.get(a.guid) || 0) || fullName(a).localeCompare(fullName(b)))) {
      const k = x.last || "No family name";
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(x);
    }
    const keys = [...groups.keys()].sort((a, b) => a.localeCompare(b));
    $("#graveList").innerHTML = keys.length ? keys.map(k => `<h3 class="sec">${esc(k)} <span class="count">${groups.get(k).length}</span></h3>` + groups.get(k).map(x => {
        const t = x.tree || {};
        const facts = [t.parents?.length ? `Child of ${list(t.parents)}` : "", t.spouses?.length ? `Partner of ${list(t.spouses)}` : "",
          t.children?.length ? `Parent of ${list(t.children)}` : ""].filter(Boolean);
        const meta = [(x.age || x.death) && ["Died", x.death || "", x.age ? `as ${an(x.age).toLowerCase()}` : ""].filter(Boolean).join(" "), died.get(x.guid) ? `seen ${when(died.get(x.guid))}` : "",
          x.household && `${x.household} household`, gen.has(x.guid) ? `generation ${gen.get(x.guid)} of the ${founder.last || fullName(founder)} legacy` : ""].filter(Boolean);
        return `<div class="grave">${faceHtml(x)}<div><span class="g-name">${nm(x.guid)}</span><small>${esc(meta.join(" · "))}</small>`
          + (facts.length ? `<small>${facts.join(" · ")}</small>` : "") + `</div></div>`;
      }).join("")).join("") : `<p class="hint">${q ? "Nobody matches that search." : graveLegacy ? "Nobody in the legacy family has died." : ""}</p>`;
  };
  if (!dead.length) { body.innerHTML = `<div class="empty"><h2>No graves yet</h2>Sims who die in ${esc(data.name)} are listed here with their family, so you always know who they were.</div>`; return; }
  body.innerHTML = `<div class="search" style="margin-bottom:8px">${ic("search")}<label class="sr" for="graveQ">Search the Graveyard</label><input type="search" id="graveQ" placeholder="Search by name or household…" value="${esc(graveQ)}"></div>`
    + (founder ? `<label class="switch" style="margin-bottom:8px"><input type="checkbox" id="graveLegacy"${graveLegacy ? " checked" : ""}> This legacy only <small class="hint">(the ${esc(founder.last || fullName(founder))} family)</small></label>` : "")
    + `<p class="hint" style="margin-top:0">${dead.length} Sim${dead.length === 1 ? "" : "s"} who have died, grouped by family name, newest first. Select a name for their full story and family tree.</p><div id="graveList"></div>`
    + `<p class="hint">Where a grave or urn sits isn't stored in a way the tracker can read yet, so jot it in a Sim's Notes if you like.</p>`;
  let died = new Map();
  draw(died);
  $("#graveQ").oninput = e => { graveQ = e.target.value; draw(died); };
  $("#graveLegacy") && ($("#graveLegacy").onchange = e => { graveLegacy = e.target.checked; draw(died); });
  try {
    const {changes} = await api(`/api/hood/${encodeURIComponent(current)}/history?limit=2000&field=dead`);
    died = new Map(changes.filter(c => c.field === "dead" && c.new === "Yes").map(c => [c.subject, c.stamp]));
    if (panel?.kind === "graves" && $("#graveList")) draw(died);
  } catch { /* dates are a bonus */ }
}

/* Careers, read from your own game: pay, hours and what each promotion needs. */
let careerPick = store.get("careerPick", "");
const hourTxt = h => { h = ((h % 24) + 24) % 24; return h === 0 ? "midnight" : h === 12 ? "noon" : h < 12 ? `${h} am` : `${h - 12} pm`; };
let careersWait = 0;
let optsErr = null;   // (8.35) why /api/options last failed, until it loads: Careers says so instead of waiting for ever
function renderCareers() {
  const body = $("#dBody");
  const again = () => panel?.kind === "guides" && panel.tab === "careers" && renderCareers();
  if (!OPTS && optsErr) {
    body.innerHTML = errorCard("Couldn't load the careers", optsErr, () => api("/api/options").then(o => { OPTS = o; optsErr = null; }, e => { optsErr = e; }).finally(again));
    return;
  }
  if (!OPTS) { body.innerHTML = loadingHtml("Loading the careers"); return; }
  const all = Object.entries(OPTS?.career_reqs || {}).filter(([, c]) => !/School|Pet|Owned Business/.test(c.object || ""));
  if (!all.length) {
    body.innerHTML = `<div class="empty"><h2>Careers aren't ready yet</h2>The tracker reads them from your game's own files. If it has just started, they appear here by themselves. If they don't, check it has found your game under <b>Settings → Game folders</b>.</div>`;
    clearTimeout(careersWait);   // (428) looked for again while this shows
    careersWait = setTimeout(() => { if (panel?.kind === "guides" && panel.tab === "careers") api("/api/options").then(o => { OPTS = o; }, () => {}).finally(again); }, 5000);
    return;
  }
  const teenOf = c => /Teen/.test(c.object || "");
  all.sort((a, b) => teenOf(a[1]) - teenOf(b[1]) || a[1].name.localeCompare(b[1].name));
  if (!all.some(([g]) => g === careerPick)) careerPick = all[0][0];
  const c = OPTS.career_reqs[careerPick], j = c.job || {};
  const label = ([, x]) => x.name;
  const workers = data.sims.filter(x => x.career_id === careerPick && !x.dead && !x.gone && x.job !== "Retired");
  const SK = {cooking: "Cooking", mechanical: "Mechanical", charisma: "Charisma", body: "Body", logic: "Logic", creativity: "Creativity", cleaning: "Cleaning"};
  const rows = c.titles.map((t, i) => {
    const lv = i + 1;
    const skills = Object.entries(c.req || {}).filter(([k, v]) => k !== "friends" && v[lv] > 0).map(([k, v]) => `${SK[k] || k} ${Math.round(v[lv] / 100)}`);
    const friends = c.req?.friends?.[lv] || 0;
    const hrs = j.hours?.[lv] ? `${hourTxt(j.start[lv])} – ${hourTxt(j.start[lv] + j.hours[lv])}` : "";
    const here = workers.filter(x => +x.level === lv);
    const needs = [skills.join(", "), friends ? `${friends} family friend${friends === 1 ? "" : "s"}` : ""].filter(Boolean).join(" · ");
    return `<tr><td>${lv}</td><td><b>${esc(t)}</b><div class="needs">${needs ? "Needs " + esc(needs) : "No skills needed"}</div>`
      + `${here.length ? `<div class="here">${here.map(x => `<button class="simlink" data-open-sim="${x.guid}">${esc(x.first)}</button>`).join(", ")}</div>` : ""}</td>`
      + `<td>${j.pay?.[lv] ? `<b>${money(j.pay[lv])}</b> a day` : ""}${hrs ? `<br><small>${hrs}</small>` : ""}${j.days?.[lv] ? `<br><small>${j.days[lv]} days a week</small>` : ""}</td></tr>`;
  }).join("");
  body.innerHTML = `<div class="match-pick"><label for="careerSel">Career</label> <select id="careerSel"><optgroup label="Adults">${all.filter(e => !teenOf(e[1])).map(e => opt(e[0], label(e), e[0] === careerPick)).join("")}</optgroup>`
    + `<optgroup label="Teens and elders (part-time)">${all.filter(e => teenOf(e[1])).map(e => opt(e[0], label(e), e[0] === careerPick)).join("")}</optgroup></select></div>`
    + `<div class="table-wrap"><table class="careers"><thead><tr><th>Level</th><th>Job and what's needed</th><th>Pay and hours</th></tr></thead><tbody>${rows}</tbody></table></div>`
    + `<p class="hint">${workers.length ? `In ${esc(data.name)}: ${workers.length} Sim${workers.length === 1 ? "" : "s"} in this career (shown on their level). ` : ""}Read from your own game, so it includes every pack you have. Skills and family friends are what's needed to be promoted to that level.</p>`;
  $("#careerSel").onchange = e => { careerPick = e.target.value; store.set("careerPick", careerPick); renderCareers(); };
}

/* ---------- settings ---------- */
/* Every Expansion and Stuff pack, ticked when it's installed (one list per install the tracker found). */
function packsHtml(st) {
  const installs = st.packs || [], list = st.pack_list || [];
  if (!installs.length) return `<h3 class="sec" id="setPacks">Packs</h3><p class="hint" style="margin-top:0">The tracker couldn't find where The Sims 2 is installed, so it can't list your packs. Add it under Game folders.</p>`;
  const ticks = (have, kind) => list.filter(p => p[2] === kind).map(([id, name]) =>
    `<span class="${have.has(id) ? "on" : "off"}">${have.has(id) ? "✓ " : ""}${esc(name)}${have.has(id) ? "" : `<span class="sr"> (not installed)</span>`}</span>`).join("");
  return `<h3 class="sec" id="setPacks">Packs</h3>` + installs.map(i => {
    const have = new Set(i.packs), eps = list.filter(p => p[2] === "Expansion" && have.has(p[0])).length, sps = list.filter(p => p[2] === "Stuff" && have.has(p[0])).length;
    return `<p class="hint" style="margin:4px 0 0;overflow-wrap:anywhere">${esc(i.path)}</p>`
      + `<p style="margin:4px 0 0"><b>Expansion packs</b> <span class="hint">${eps} of ${list.filter(p => p[2] === "Expansion").length}</span></p><div class="pack-ticks">${ticks(have, "Expansion")}</div>`
      + `<p style="margin:6px 0 0"><b>Stuff packs</b> <span class="hint">${sps} of ${list.filter(p => p[2] === "Stuff").length}</span></p><div class="pack-ticks">${ticks(have, "Stuff")}</div>`;
  }).join("") + `<p class="hint">Found from the folders in the game's program folder. The tracker only reads folder names here.</p>`;
}
const SET_SECTIONS = [["setLook", "Look"], ["setComfort", "Comfort"], ["setUpd", "Updates"], ["setRemind", "Reminders"], ["setPhone", "Phone view"],
  ["setGames", "Game folders"], ["setLive", "TS2 Extender and the Live link"], ["setCopies", "Installed games"], ["setPacks", "Packs"], ["setData", "Your data"], ["setQuit", "Close the tracker"]];
/* (7.66) "More about this" (CLAUDE.md: a hint is one sentence, the rest behind "More about this"): a long hint keeps
   its first sentence and folds the rest; a long Help topic keeps its first paragraph. Searching still finds folded text. */
function foldMore(root, maxChars = 170) {
  if (!root) return;
  const more = key => { const d = document.createElement("details"); d.className = "more"; d.innerHTML = "<summary>More about this</summary>";
    if (key) { d.dataset.moreKey = key; d.open = moreOpen.has(key); } return d; };
  for (const p of root.querySelectorAll("p.hint")) {
    if (p.closest("details.more, .menu-panel, [role=alert], [role=status]") || p.querySelector(":scope > details.more") || p.textContent.length <= maxChars) continue;
    // the first top-level text after which a sentence ends, at least 40 characters in
    let seen = 0, cut = null;
    for (const n of p.childNodes) {
      if (n.nodeType === 3) {
        const m = /[.!?]\s+(?=[A-Z(“"])/.exec(n.data.slice(Math.max(0, 40 - seen)));
        if (m) { cut = {node: n, at: Math.max(0, 40 - seen) + m.index + 1}; break; }
      }
      seen += n.textContent.length;
    }
    if (!cut || p.textContent.length - (seen + cut.at) < 40) continue;
    // a button or link after the first sentence stays in sight: what can be done isn't hidden behind More about this
    let after = false;
    for (let n = cut.node.nextSibling; n; n = n.nextSibling) if (n.nodeType === 1 && (n.matches(MORE_KEEP) || n.querySelector(MORE_KEEP))) { after = true; break; }
    if (after) continue;
    const rest = cut.node.splitText(cut.at), d = more(p.textContent.slice(0, 80)), span = document.createElement("span");
    for (let n = rest; n;) { const next = n.nextSibling; span.append(n); n = next; }
    d.append(span); p.append(" ", d);
  }
  for (const t of root.querySelectorAll(".help-topic")) {
    const ps = [...t.children].filter(x => x.tagName !== "H3" && !x.matches("details.more, .help-open"));
    if (ps.length < 2 || t.textContent.length <= 420) continue;
    const d = more(); d.classList.add("block");
    ps.slice(1).forEach(x => d.append(x));
    t.append(d);
  }
}
const MORE_KEEP = "button, a[href], input, select, textarea";
/* (Part 8, P1) Every side window and full view folds its long hints as it's drawn, not only Settings and Help: a
   watcher on each runs foldMore after any change, before the page is painted, so a hint never shows unfolded first.
   A More about this the player opened stays open when the window draws itself again (Live does every few seconds).
   Faces and Babies (the 3D screens, Part 7) are left as they are. */
const moreOpen = new Set();
document.addEventListener("toggle", e => {
  const k = e.target.dataset?.moreKey;
  if (k) e.target.open ? moreOpen.add(k) : moreOpen.delete(k);
}, true);
for (const id of ["dBody", "dActions", "ccview", "statsview", "mapview", "treeview"]) {
  const root = $("#" + id);
  if (!root) continue;
  new MutationObserver(() => { if (id.startsWith("d") && ["faces", "baby"].includes(panel?.kind)) return; foldMore(root); })
    .observe(root, {childList: true, subtree: true});
}
/* (7.64) Settings as pages, one at a time, instead of one long scroll of 11 sections: each page holds the sections
   listed here, by their ids. The list on the left switches page; the search box finds the page with what you type;
   a section asked for by id (Ctrl+K, a link) opens its page and scrolls to it. */
const SET_PAGES = [["look", "Look & comfort", ["setLook", "setComfort", "setRemind", "setShortcuts"]], ["upd", "Updates", ["setUpd"]],
  ["live", "TS2 Extender & Live link", ["setLive"]], ["games", "Game folders & packs", ["setGames", "setCopies", "setPacks"]],
  ["data", "Your data", ["setData"]], ["phone", "Phone view", ["setPhone"]], ["quit", "Close the tracker", ["setQuit"]]];
const setPageOf = id => (SET_PAGES.find(([, , ids]) => ids.includes(id)) || SET_PAGES[0])[0];
function setShowPage(key) {
  const body = $("#dBody");
  if (!body.querySelector(".set-page")) return;
  if (!SET_PAGES.some(([k]) => k === key)) key = "look";
  store.set("setPage", key);
  body.querySelectorAll(".set-page").forEach(p => { p.hidden = p.dataset.page !== key; });
  foldMore(body);   // (boxes filled in after the page was drawn: fold their long hints too)
  body.querySelectorAll("[data-set-page]").forEach(b => b.setAttribute("aria-current", String(b.dataset.setPage === key)));
  const q = $("#setQ"); if (q && q.value) { q.value = ""; setSearch(""); }
}
function setSearch(text) {
  const q = text.trim().toLowerCase(), body = $("#dBody");
  let found = 0;
  body.querySelectorAll(".set-page").forEach(p => {
    const hit = !q || p.textContent.toLowerCase().includes(q) || [...p.querySelectorAll("input, select")].some(x => (x.value || "").toLowerCase().includes(q));
    p.hidden = q ? !hit : p.dataset.page !== store.get("setPage", "look");
    if (q && hit) found++;
  });
  body.querySelectorAll("[data-set-page]").forEach(b => b.setAttribute("aria-current", String(!q && b.dataset.setPage === store.get("setPage", "look"))));
  const none = $("#setNone"); if (none) none.hidden = !q || found > 0;
}
/* (7.67) Saves OneDrive keeps online only can't be read: their files look normal, but opening one fails (often
   "[Errno 22]") when OneDrive no longer looks after that folder, such as an old OneDrive folder on another drive. */
function onlineOnlyHtml(folders) {
  if (!folders?.length) return "";
  const n = folders.length;
  return `<p class="hint cc-bad" data-online-only title="${esc(folders.join(", "))}">⚠ ${n === 1 ? "1 neighbourhood here is" : n + " neighbourhoods here are"} stored online only in OneDrive, so the tracker can't read ${n === 1 ? "it" : "them"}.`
    + ` If you play ${n === 1 ? "it" : "them"}, right-click this folder in File Explorer and choose Always keep on this device. If that does nothing, OneDrive no longer looks after this folder: copy the saves back from OneDrive online, or hide this game folder if it's an old copy you don't play. The tracker tries again by itself.</p>`;
}
async function renderSettingsPanel() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("settings")}</span><div class="d-title"><h2 id="dName">Settings</h2><p>How the tracker looks, updates, reminders and your game folders</p></div>` + closeBtn;
  $("#dActions").innerHTML = ""; setTabs([]);
  let st, ver = null;
  try { [st, ver] = await Promise.all([api("/api/status"), (curLoc ?? instances[0]?.id) == null ? null : api(`/api/versions?inst=${curLoc ?? instances[0].id}`).catch(() => null)]); }
  catch (e) { if (panel?.kind === "settings") $("#dBody").innerHTML = errorCard("Couldn't load the settings", e, () => panel?.kind === "settings" && renderSettingsPanel()); return; }
  if (panel?.kind !== "settings") return;
  const all = st.instances;
  const shown = all.filter(i => !i.hidden), hidden = all.filter(i => i.hidden);
  const deep = st.deep;
  const sec = (id, title) => `<h3 class="sec" id="${id}">${title}</h3>`;
  const gamesHtml = sec("setGames", "Game folders")
    + `<p class="hint" style="margin-top:0">Found by the tracker. Each keeps its own neighbourhoods, so copies and backups never get mixed up.</p>`
    + shown.map(i => `<div class="loc-row${i.enabled ? "" : " off"}" data-inst="${i.id}">
        <div class="loc-name"><label class="sr" for="ln-${i.id}">Name of this game folder</label><input class="name" id="ln-${i.id}" value="${esc(i.label)}" maxlength="80" data-inst-label="${i.id}" title="Click to rename"><span class="ic-slot" aria-hidden="true">${ic("edit")}</span></div>
        <div class="path">${esc(i.path)}<br>${(e => e ? esc(e) + " · " : "")(instances.find(x => x.id === i.id)?.edition)}${i.hood_count} neighbourhood${i.hood_count === 1 ? "" : "s"} · ${i.available ? "folder found" : "⚠ folder not found right now"} · ${i.source === "manual" ? "added by you" : "found automatically"}</div>
        ${onlineOnlyHtml(st.online_only?.[i.id])}${movedRowHtml(i)}
        <div class="btns"><label class="switch"><input type="checkbox" data-inst-watch="${i.id}" ${i.enabled ? "checked" : ""}> Watch for new saves</label>
        <span class="spacer"></span>${i.available ? `<button class="btn small" data-inst-open="${i.id}">Open folder</button>` : ""}
        <button class="btn small" data-inst-hide="${i.id}" title="Hide this folder from the tracker. Nothing is deleted.">Hide…</button></div></div>`).join("")
    + (hidden.length ? `<details style="margin:4px 0 12px"><summary class="hint" style="cursor:pointer">${hidden.length} hidden folder${hidden.length > 1 ? "s" : ""}</summary>`
        + hidden.map(i => `<div class="loc-row off"><b>${esc(i.label)}</b><div class="path">${esc(i.path)}</div><button class="btn small" data-inst-unhide="${i.id}">Show again</button></div>`).join("") + `</details>` : "")
    + `<div class="btns" style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn" data-act2="add-loc">Add a game folder…</button>
       <button class="btn" data-act2="rescan" ${deep.running ? "disabled" : ""}>${deep.running ? "Searching this PC…" : "Search this PC again"}</button></div>${deep.running ? progHtml(null, "Searching this PC's drives for Sims 2 saves (a minute or two)") : ""}
       <p class="hint">${deep.last ? "Last full search: " + when(deep.last) + ". " : ""}The tracker searches your drives about once a week, reading folder names only.</p>`;
  const copies = ver ? `<label class="pref stack"><span>Daily data copies</span><select id="dataCopies">${[["auto", "3 days, then weekly for a month (best)"], [3, "The last 3 days"], [7, "The last 7 days"], [14, "The last 14 days"]].map(([v, t]) => `<option value="${v}" ${String(v) === String(ver.data_copies || "auto") ? "selected" : ""}>${t}</option>`).join("")}</select></label>
    <p class="hint">Your notes, goals and history are copied once a day (<span title="In the backups folder in the tracker's data folder">data copies</span>) in case the data is ever damaged or you delete something by mistake. A mistake may only be noticed weeks later, so the recommended choice keeps a month with at most 7 copies (each often 20 to 50 MB).</p>` : "";
  const page = (key, html) => `<section class="set-page" data-page="${key}" aria-label="${esc(SET_PAGES.find(p => p[0] === key)[1])}">${html}</section>`;
  $("#dBody").innerHTML = `<div class="search set-search">${ic("search")}<label class="sr" for="setQ">Search settings</label><input type="search" id="setQ" placeholder="Search settings…" autocomplete="off"></div>`
    + `<div class="set-wrap"><nav class="set-toc" aria-label="Settings pages">${SET_PAGES.map(([k, t]) => `<button type="button" class="set-tab" data-set-page="${k}">${t}</button>`).join("")}</nav><div class="set-main">`
    + `<p class="hint" id="setNone" hidden>No settings match that. Try another word, or press Ctrl+K to find anything.</p>`
    + page("look", lookHtml()
    + sec("setRemind", "Reminders")
    + `<label style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="pacifierChk" ${store.get("pacifierOff", false) ? "" : "checked"}> Remind me to roll the pacifier when the game opens</label>
    <p class="hint" style="margin:2px 0 0 26px">Only when someone is expecting or a couple lives together, so a new baby gets their own looks instead of copying an older sibling.</p>`
    + (st.portable ? `<h3 class="sec" id="setShortcuts">Desktop and Start menu</h3><p style="margin:0 0 8px">Start the tracker from your desktop or the Start menu.</p>
    <button class="btn" data-act2="shortcuts">Add desktop and Start menu shortcuts</button>` : ""))
    + page("upd", sec("setUpd", "Updates") + `<div id="updBox">${loadingHtml("Checking")}</div>`)
    + page("live", sec("setLive", "TS2 Extender and the Live link")
    + (gmState()?.install ? gmStatusHtml(gmState())
       : `<p class="hint" style="margin-top:0">The tracker hasn't found the game that plays this neighbourhood yet. <button class="btn link small" data-open-live>Open Live</button></p>`))
    + page("games", gamesHtml + sec("setCopies", "Installed games") + `<div id="copiesBox">${loadingHtml("Checking")}</div>` + packsHtml(st))
    + page("phone", sec("setPhone", "Phone view") + `<div id="phoneBox">${loadingHtml("Checking")}</div>`)
    + page("data", sec("setData", "Your data")
    + `<p style="margin:0">Your notes, heirs, goals, history and photos are kept in:</p>
    <p class="hint" style="overflow-wrap:anywhere;margin-top:4px">${esc(st.data)}</p>
    <p><button class="btn small" data-act2="open-data">Open data folder</button> <button class="btn small" data-open-versions>Versions &amp; backups</button></p>
    <p class="hint">If something goes wrong, the tracker's log (tracker.log in that folder) says what happened.</p>` + copies)
    + page("quit", sec("setQuit", "Close the tracker")
    + `<p style="margin:0 0 8px">The tracker uses very little power, but you can close it when you're done playing.</p>
    <button class="btn danger" data-act2="quit">Close the tracker</button>
    <p class="hint">Sims 2 Tracker ${esc(st.version)}</p>`) + `</div></div>`;
  setShowPage(panel.section ? setPageOf(panel.section) : store.get("setPage", "look"));
  $("#setQ").oninput = e => setSearch(e.target.value);
  renderUpdBox();
  renderPhoneBox();
  renderCopiesBox();
  $("#pacifierChk").onchange = e => { store.set("pacifierOff", !e.target.checked); toast(e.target.checked ? "Pacifier reminder on" : "Pacifier reminder off"); };
  foldMore($("#dBody"));
  if (panel.section) { const t = $("#" + panel.section); panel.section = null; t?.scrollIntoView({block: "start"}); }
  if (panel.pref) { const b = $(`#dBody [data-pref="${panel.pref}"]`); panel.pref = null; b?.focus(); }   // (1553: once it's drawn, however long that took)
}
$("#dBody").addEventListener("click", e => { const b = e.target.closest("[data-set-page]"); if (b && panel?.kind === "settings") setShowPage(b.dataset.setPage); });
/* Settings → Installed games: each installed copy (found by the tracker or added by you), when it was last seen
   running, and which copy plays a save folder when more than one could. Adding uses Windows' folder picker only;
   removing only takes a copy off the list. Nothing here touches the game's files. */
const packWords = packs => { const n = (packs || []).filter(p => p !== "BASE").length;
  return (packs || []).includes("BASE") ? `base game${n ? ` + ${n} pack${n === 1 ? "" : "s"}` : " only"}` : n ? `${n} pack${n === 1 ? "" : "s"}` : "no packs found"; };
async function renderCopiesBox(r) {
  const box = $("#copiesBox");
  if (!box) return;
  try { r = r || await api("/api/games"); } catch (e) { box.innerHTML = errorCard("Couldn't list the installed games", e, () => renderCopiesBox(), true); return; }
  if (!$("#copiesBox")) return;
  const row = g => `<div class="loc-row${g.exists ? "" : " off"}"><div class="loc-name"><b>${esc(g.name)}</b></div>
      <div class="path">${g.exists ? esc(packWords(g.packs)) + " · " : "Not found right now (a drive that isn't plugged in?) · "}${g.found === "added" ? "added by you" : g.found === "learnt" ? "found while you played it" : "found automatically"}`
      + ` · ${g.last_seen ? "seen running " + esc(when(g.last_seen)) : "not seen running yet"}`
      + (g.exists && g.saves === false ? " · no save folder yet (the game makes it the first time it starts)" : "") + `<br>${esc(g.root)}</div>`
      + (g.ikea === false ? `<p class="hint" style="margin:4px 0 0">IKEA Home Stuff isn't in this copy. EA leaves it out of the Legacy Collection. The Legacy Collection Fixer can put it back: see TS2 Extender and the Live link in the Live panel.</p>` : "")
      + (g.registry?.missing?.length ? `<p class="hint" style="margin:4px 0 0">Windows' record of this copy lists ${esc(g.registry.missing.join(", "))}, but the tracker can't find ${g.registry.missing.length === 1 ? "its folder" : "their folders"}.</p>` : "")
      + (g.registry?.not_listed?.length ? `<p class="hint" style="margin:4px 0 0">${esc(g.registry.not_listed.join(", "))} ${g.registry.not_listed.length === 1 ? "is" : "are"} here but not in Windows' record of this copy's packs.</p>` : "")
      + (g.folders?.length > 1 ? `<details><summary class="hint" style="cursor:pointer">${g.folders.length} folders</summary>${g.folders.map(f => `<div class="path">${esc(f)}</div>`).join("")}</details>` : "")
      + (g.found !== "auto" ? `<p class="hint" style="margin:4px 0 0">TS2 Extender hasn't been tried with copies in unusual places. The Live panel can install it, with a warning first.</p>` : "")
      + (g.found !== "auto" ? `<div class="btns"><span class="spacer"></span><button class="btn small" type="button" data-copy-remove="${esc(g.root)}" title="Takes it off this list. No files are touched.">Remove from the list</button></div>` : "")
      + `</div>`;
  const pick = l => `<label class="pref stack"><span>Game used for ${esc(l.label || l.path)}</span><select data-copy-for="${esc(l.path)}">`
      + `<option value="">Pick automatically</option>` + l.choices.map(c => `<option value="${esc(c.root)}"${l.picked === c.root ? " selected" : ""}>${esc(c.name)}</option>`).join("") + `</select></label>`;
  box.innerHTML = (r.games.length ? r.games.map(row).join("") : `<p class="hint" style="margin-top:0">The tracker hasn't found The Sims 2 installed on this PC.</p>`)
    + (r.locations?.length ? `<p style="margin:10px 0 4px">More than one copy could play these save folders. Pick the one you play, so mods, the Live link and the Save check use the right game.</p>` + r.locations.map(pick).join("") : "")
    + `<div class="btns" style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px"><button class="btn" type="button" data-copy-add>Add a copy of the game…</button></div>`
    + `<p class="hint">For a copy the tracker didn't find by itself: pick the folder The Sims 2 is installed in (with the base game and the game's own program in it). The tracker only reads it.</p>`;
}
document.addEventListener("click", async e => {
  const add = e.target.closest?.("[data-copy-add]"), rm = e.target.closest?.("[data-copy-remove]");
  if (!add && !rm) return;
  try {
    const r = await api("/api/games", add ? {action: "add", dialog: true} : {action: "remove", root: rm.dataset.copyRemove});
    if (r.cancelled) return;
    toast(add ? (r.already ? "The tracker already knows that copy" : "Copy of the game added") : "Taken off the list. No files were touched.");
    renderCopiesBox(r);
  } catch (err) { toast(couldnt("change the list", err), true); }
});
document.addEventListener("change", async e => {
  const sel = e.target.closest?.("[data-copy-for]");
  if (!sel) return;
  try { renderCopiesBox(await api("/api/games", {action: "for", location: sel.dataset.copyFor, root: sel.value || null})); toast("Saved"); loadModsNote(); }
  catch (err) { toast(couldnt("save", err), true); }
});
/* Settings → Look and comfort. Each choice is a store key, applied at once (window.applyLook, in <head>, does the
   colours and text before the first paint). */
const LOOK_PREFS = [
  ["theme", "Colours", [["auto", "Match Windows"], ["light", "Light"], ["dark", "Dark"], ["contrast", "High contrast"]], "auto"],
  ["textSize", "Text size", [[100, "Normal"], [115, "Large (115%)"], [130, "Larger (130%)"], [150, "Largest (150%)"]], 100],
  ["density", "Table rows", [[40, "Comfortable"], [32, "Compact"], [48, "Roomy"]], 40],
  ["toastLen", "Messages at the bottom stay", [[1, "The usual time"], [2, "Twice as long"], [0, "Until I close them"]], 1],
  ["keysOn", "Single-key shortcuts (/ to search, R, B, T…)", [["on", "On"], ["alt", "Only with Alt held"], ["off", "Off"]], "on"],
];
const LOOK_CHECKS = [
  ["readEasy", "Easier reading", "More space between lines and letters, and no capital-letter labels."],
  ["cbSafe", "Colour-blind safe colours", "Colours told apart by most colour-blind players, with a dashed ring for girls and a mark on warning dots."],
];
const COMFORT_CHECKS = [
  ["railAll", "Keep every tool showing", "Show every tool in the side bar, rather than some under More tools."],
  ["startToday", "Open on Today", "Start on Today when the tracker opens: who you're playing, who's up next and birthdays."],
  ["gameFocus", "Give the game the mouse and keyboard back after a click", "For a second screen: the game reacts at once after you click here, except while you type."],
];
function lookHtml() {
  const sel = ([k, label, opts, d]) => `<label class="pref"><span>${esc(label)}</span><select data-pref="${k}">`
    + opts.map(([v, t]) => `<option value="${esc(String(v))}"${store.get(k, d) === v ? " selected" : ""}>${esc(t)}</option>`).join("") + `</select></label>`;
  const chk = ([k, label, hint]) => `<label class="pref-check"><input type="checkbox" data-pref="${k}"${store.get(k, false) ? " checked" : ""}> <span>${esc(label)}<small class="hint">${esc(hint)}</small></span></label>`;
  const comfort = ["toastLen", "keysOn"];
  return `<h3 class="sec" id="setLook" style="margin-top:0">Look</h3><div class="prefs" id="lookBox">${LOOK_PREFS.filter(p => !comfort.includes(p[0])).map(sel).join("")}${LOOK_CHECKS.map(chk).join("")}</div>`
    + `<h3 class="sec" id="setComfort">Comfort</h3><div class="prefs">${LOOK_PREFS.filter(p => comfort.includes(p[0])).map(sel).join("")}${COMFORT_CHECKS.map(chk).join("")}</div>`
    + (prefSync.aside() ? `<p class="hint" id="setAside">Another set of settings is kept from this window: colours, columns and saved views. <button type="button" class="btn small" data-pref-swap>Use them instead</button></p>` : "");
}
document.addEventListener("click", e => { if (e.target.closest?.("[data-pref-swap]")) prefSync.swap(); });   // (plan 303)
document.addEventListener("change", e => {
  const el = e.target.closest?.("[data-pref]");
  if (!el) return;
  const k = el.dataset.pref, def = LOOK_PREFS.find(p => p[0] === k);
  const v = el.type === "checkbox" ? el.checked : typeof def[3] === "number" ? +el.value : el.value;
  store.set(k, v);
  window.applyLook?.();
  if (k === "keysOn") { document.documentElement.dataset.keys = v; railTips(); }   // (8.37) the side bar's letters follow at once
  if (k === "railAll") railMoreSync();
  if (k === "keysOn") toast(v === "off" ? "Single-key shortcuts off: Ctrl and the buttons still work" : v === "alt" ? "Shortcuts now need Alt held (Alt+R, Alt+B…)" : "Single-key shortcuts on");
});
/* Settings → Comfort → "Give the game the mouse and keyboard back" (gamefocus.py): a moment after a click in the
   tracker, unless it left you typing, opened a dialog or selected text. The server only does it when the tracker
   doesn't overlap the game (a second screen), so the game never covers what was just clicked. */
let gameFocusTimer = 0;
document.addEventListener("pointerup", e => {
  if (!store.get("gameFocus", false) || !gameOpen || e.button !== 0) return;
  clearTimeout(gameFocusTimer);
  gameFocusTimer = setTimeout(() => {
    const a = document.activeElement;
    if (!document.hasFocus() || a?.matches?.('input:not([type="checkbox"]):not([type="radio"]):not([type="button"]), textarea, select, [contenteditable]')
        || document.querySelector("dialog[open]") || getSelection().toString()) return;
    fetch("/api/game/focus", {method: "POST", headers: {"Content-Type": "application/json"}, body: "{}"}).catch(() => {});   // not api(): it would drop the page's cache on every click
  }, 400);
}, true);
const phoneNet = name => name ? `“${esc(name)}”` : "this network";
/* The phone view: a read-only copy of the tracker for a phone or tablet on the same home network (phone.py). */
async function renderPhoneBox(r) {
  const box = $("#phoneBox");
  if (!box) return;
  try { r = r || await api("/api/phone"); } catch (e) { box.innerHTML = errorCard("Couldn't check the phone view", e, () => renderPhoneBox(), true); return; }
  box.innerHTML = `<p style="margin:0 0 8px">See your households, birthdays, the Timeline and your last backup on your phone or tablet, and who's on the lot while you play. It only shows things: nothing can be changed from the phone.</p>
    <label style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="phoneOn" ${r.on ? "checked" : ""}> Turn on the phone view</label>`
    + (r.on ? (r.state === "ask" ? `<div class="banner" id="phoneAsk" style="margin:10px 0 0"><div><b>Is ${phoneNet(r.network)} your home network?</b> The phone view answers only on the one you choose. Windows marks this one as public, so check before you say yes: don't choose a café's, a hotel's or a campus's.`
          + `<div style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap"><button type="button" class="btn small primary" data-phone-home>Yes, it's my home network</button><button type="button" class="btn small" data-phone-no>No, turn it off</button></div></div></div>`
      : r.state === "away" ? `<p class="hint" id="phoneAway">Waiting for your home network${r.home ? `, ${phoneNet(r.home)}` : ""}. This PC is on ${phoneNet(r.network)}, so nothing can reach the phone view here. <button type="button" class="btn link small" data-phone-home="move">Use this network instead</button></p>`
      : r.state === "unknown" ? `<p class="hint">Windows can't say which network this PC is on, so the phone view is waiting. It looks again every few seconds.</p>`
      : r.links.length
        ? `<p style="margin:10px 0 4px">On your phone, connected to the same Wi-Fi as this PC, point the camera at this code, or open the address below:</p>`
          + `<img class="phone-qr" id="phoneQr" src="/api/phone/qr.svg?i=0&t=${Date.now()}" alt="QR code of the phone view's address" width="180" height="180">`
          + r.links.map((u, i) => `<p class="phone-link"><code>${esc(u)}</code> <button class="btn link small" data-phone-copy="${esc(u)}">Copy</button>`
            + (r.links.length > 1 ? ` <button class="btn link small" data-phone-qr="${i}" aria-pressed="${i === 0}">QR code</button>` : "") + `</p>`).join("")
          + (r.links.length > 1 ? `<p class="hint" style="margin-top:2px">This PC has more than one network address; the first usually works. If it doesn't, try another one's QR code.</p>` : "")
          + `<p class="hint">Keep this address to yourself: anyone with it on your home network can see your neighbourhoods. <button class="btn link small" data-phone-key>Make a new address</button> stops the old one working.</p>`
          + (r.home ? `<p class="hint">It answers only on ${phoneNet(r.home)}, and waits while this PC is on any other network.</p>` : "")
          + `<p class="hint">If the phone can't open it, Windows Firewall may be asking on this PC whether to allow the tracker, which it calls Python: choose <b>${r.public ? "Public networks" : "Private networks"}</b>${r.public ? ", as Windows marks this network as public" : ""}. The tracker must be running on the PC.</p>`
        : `<p class="hint">This PC doesn't seem to be on a home network right now (no Wi-Fi or network cable), so the phone has no way to reach it.</p>`)
      : `<p class="hint">Off. When it's on, it only answers phones and tablets on the home network you choose, never the internet, and only with a secret address.</p>`)
    + (r.error ? `<p class="hint" style="color:var(--danger)">${esc(/^(Couldn.t|The phone view)/.test(r.error) ? r.error : couldnt("start the phone view", r.error))}</p>` : "");
}
document.addEventListener("change", async e => {
  if (e.target.id !== "phoneOn") return;
  try { renderPhoneBox(await api("/api/phone", {on: e.target.checked})); if (!e.target.checked) toast("Phone view off"); else if ($("#phoneQr")) toast("Phone view on"); }
  catch (err) { toast(couldnt(e.target.checked ? "turn on the phone view" : "turn off the phone view", err), true); e.target.checked = !e.target.checked; }
});
document.addEventListener("click", async e => {
  const qb = e.target.closest("[data-phone-qr]");
  if (qb) {   // the QR code of another of this PC's addresses
    $("#phoneQr").src = `/api/phone/qr.svg?i=${+qb.dataset.phoneQr}&t=${Date.now()}`;
    document.querySelectorAll("[data-phone-qr]").forEach(b => b.setAttribute("aria-pressed", b === qb));
    return;
  }
  const c = e.target.closest("[data-phone-copy]");
  if (c) { try { await navigator.clipboard.writeText(c.dataset.phoneCopy); toast("Copied"); } catch { toast("Couldn't copy the address: select it and press Ctrl+C instead.", true); } return; }
  const hb = e.target.closest("[data-phone-home]");   // (8.44) this network is home
  if (hb) {
    if (hb.dataset.phoneHome === "move" && !await ask({title: "Use this network instead?", html: "<p>The phone view will answer on this network and stop answering on the old one. Choose it only if it's your home network, not a café's, a hotel's or a campus's.</p>", ok: "Use this network"})) return;
    try { renderPhoneBox(await api("/api/phone", {home: true, on: true})); toast("Home network saved"); } catch (err) { toast(couldnt("save your home network", err), true); }
    return;
  }
  if (e.target.closest("[data-phone-no]")) {
    try { renderPhoneBox(await api("/api/phone", {on: false})); toast("Phone view off"); } catch (err) { toast(couldnt("turn off the phone view", err), true); }
    return;
  }
  if (!e.target.closest("[data-phone-key]")) return;
  if (!await ask({title: "Make a new phone address?", html: "<p>The old address stops working straight away. Open the new one on your phone.</p>", ok: "Make a new address"})) return;
  try { renderPhoneBox(await api("/api/phone", {new_key: true})); toast("New address made"); } catch (err) { toast(couldnt("make a new address", err), true); }
});
/* A question with several answers (buttons); resolves to the chosen value, or null if closed. */
function choose({title, html, options}) {
  return new Promise(resolve => {
    const d = $("#ask");
    d.innerHTML = `<form><h2 id="askTitle">${esc(title)}</h2><div class="ask-body">${html || ""}</div><div class="ask-btns ask-col">`
      + options.map(([v, label, primary]) => `<button type="button" class="btn ${primary ? "primary" : ""}" data-choose="${esc(v)}">${esc(label)}</button>`).join("") + `</div></form>`;
    let done = false;
    const finish = v => { if (done) return; done = true; d.close(); resolve(v); };
    d.querySelectorAll("[data-choose]").forEach(b => { b.onclick = () => finish(b.dataset.choose); });
    d.oncancel = e => { e.preventDefault(); finish(null); };
    d.showModal();
    d.querySelector("[data-choose]").focus();
  });
}
