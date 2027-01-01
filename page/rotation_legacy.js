/* ================= pictures ================= */
const picByName = n => (data.pictures || []).find(p => p.name === n);
const picUrl = (n, thumb) => esc(`/api/pic/${encodeURIComponent(current)}/${encodeURIComponent(n)}${thumb ? "?thumb=1" : ""}`);
function picHtml(p, caption) {
  const fam = p.family ? famById(p.family) : null;
  const title = [p.caption, fam ? fam.name + " household" : p.album, p.taken ? when(p.taken) : ""].filter(Boolean).join(" · ");
  const btn = `<button class="pic" data-pic="${esc(p.name)}" title="${esc(title || "Photo")}"><img src="${picUrl(p.name, true)}" alt="${esc(p.caption || "Photo from the game")}" loading="lazy"></button>`;
  return caption ? `<figure class="pic-fig">${btn}<figcaption>${esc(p.caption || (p.taken ? when(p.taken) : "Photo"))}</figcaption></figure>` : btn;
}
function openPic(name) {
  hideHover();
  // ← and → go through the photos shown where it was opened (the Album's filter, a note, a household)
  const from = [...document.querySelectorAll("#dBody [data-pic]")].map(b => b.dataset.pic);
  const list = from.includes(name) ? [...new Set(from)] : [name];
  const draw = i => {
    const nm = list[i], p = picByName(nm) || {name: nm}, fam = p.family ? famById(p.family) : null;
    $("#lbTitle").textContent = p.caption || (fam ? `${fam.name} household` : "Neighbourhood story");
    // (8.35) saved as "Goth household, 3 December.jpg", not the game's own snapshot_1a2b….jpg
    const file = `${fam ? fam.name + " household" : "Neighbourhood"}${okTime(p.taken) ? ", " + new Date(p.taken * 1000).toLocaleDateString([], {day: "numeric", month: "long"}) : ""}`
      .replace(/[^\p{L}\p{N} ,'-]/gu, "").trim() + (nm.match(/\.\w+$/) || [".jpg"])[0];
    $("#lbStages").innerHTML = lbArrows(i, list.length, `<img class="bigpic" src="${picUrl(nm)}" alt="${esc(p.caption || "Photo from the game")}">`)
      + `<p class="lb-acts"><a class="btn small" href="${picUrl(nm)}" download="${esc(file)}">Save</a>${list.length > 1 ? ` <span class="hint">${i + 1} of ${list.length}</span>` : ""}</p>`;
    $("#lbStages .bigpic").onerror = e => {   // a photo deleted in the game since the last save
      e.target.replaceWith(Object.assign(document.createElement("p"), {className: "hint", textContent: "This photo isn't in the game folder any more."}));
      $("#lbStages .lb-acts a")?.remove();
    };
    $("#lbNote").textContent = [fam ? `${fam.name} household` : p.album || "Neighbourhood stories", p.lot, p.taken ? "Taken " + when(p.taken) : ""].filter(Boolean).join(" · ");
  };
  showLightbox({n: list.length, i: list.indexOf(name), draw});
}
document.addEventListener("click", e => { const b = e.target.closest("[data-pic]"); if (b) openPic(b.dataset.pic); });
document.addEventListener("keydown", e => { if ((e.key === "Enter" || e.key === " ") && e.target.matches?.("img[data-pic]")) { e.preventDefault(); openPic(e.target.dataset.pic); } });   // (a history's photo)
function renderPicturesPanel() {
  const pics = data.pictures || [];
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("image")}</span><div class="d-title"><h2 id="dName">Album</h2><p>${pics.length} photo${pics.length === 1 ? "" : "s"} from Storytelling mode and family albums in ${esc(data.name)}</p></div>` + closeBtn;
  setTabs([]);
  const groups = new Map();
  for (const p of pics) { const k = p.family && famById(p.family) ? p.family : 0; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(p); }
  const order = [...groups.keys()].sort((a, b) => (a === 0) - (b === 0) || (famById(a)?.name || "").localeCompare(famById(b)?.name || ""));
  if (panel.fam != null && !groups.has(panel.fam)) panel.fam = null;
  $("#dActions").innerHTML = order.length > 1 ? `<label class="pref" style="margin:0"><span class="sr">Household</span><select id="picFam">`
    + `<option value="">All households</option>` + order.map(k => `<option value="${k}"${panel.fam === k ? " selected" : ""}>${k ? esc(famById(k).name) + " household" : "Neighbourhood stories"} (${groups.get(k).length})</option>`).join("")
    + `</select></label>` : "";
  $("#picFam") && ($("#picFam").onchange = e => { panel.fam = e.target.value === "" ? null : +e.target.value; keepFocus(renderPanel); });
  const showing = panel.fam == null ? order : [panel.fam];
  $("#dBody").innerHTML = pics.length ? showing.map(k => `<h3 class="sec">${k ? `<button class="btn link" data-act="family" data-id="${k}" style="padding:0">${esc(famById(k).name)} household</button>` : "Neighbourhood stories"}</h3>`
      + `<div class="pics pics-cap">${groups.get(k).map(p => picHtml(p, true)).join("")}</div>`).join("")
      + `<p class="hint">Select a photo to see it larger, then use ← and → to go through them. To add photos to a note, open a Sim or household, go to <b>Notes</b> and select <b>Add photos</b>.</p>`
    : `<div class="empty"><h2>No photos yet</h2>Take snapshots in the game (the camera in Live mode, or Storytelling mode) and save. They appear here automatically.</div>`;
}
$("#picsBtn").onclick = () => hasData() && openPanel({kind: "pictures", fam: lookFam(() => true) || null});

/* ================= rotation ================= */
/* Everything here is worked out by the tracker (see Store.rotation in db.py): rounds start and
   end by themselves, the order repeats how you played last round unless you type Rotation
   numbers, and each play session's real time and Sim days come from the saves. */
async function setPref(key, value) {
  await api(`/api/prefs/${encodeURIComponent(current)}`, {key, value});
  data.prefs = {...(data.prefs || {}), [key]: value};
  if (key === "legacy_founder") render();   // Role and Generation columns come and go with the founder
}
const dur = secs => { const m = Math.round(secs / 60);   // (112: whole minutes first, so never "60 min")
  return secs == null ? "" : secs < 90 ? "about a minute" : m < 60 ? `about ${m} min` : `about ${Math.floor(m / 60)} h ${m % 60} min`; };
const shortDur = secs => dur(secs).replace("about ", "");
const daysTxt = d => `${d} Sim day${d === 1 ? "" : "s"}`;
const rot = () => data.rotation || {round: {}, order: [], fams: {}, log: []};
const driftTxt = d => !d ? "" : ` · <b style="color:var(--warn)">${daysTxt(Math.abs(d))} ${d > 0 ? "ahead of" : "behind"} the others</b>`;
/* When a household was last played: the end of its last play session the tracker saw, else
   the time the game last saved its lot. Many lots saved in the same second means the game
   saved the whole neighbourhood (e.g. when it was first loaded), not that they were played. */
function lastPlayed(f) {
  const m = memoFor("played");
  if (!m.has(f.id)) m.set(f.id, lastPlayedOf(f));
  return m.get(f.id);
}
function lastPlayedOf(f) {
  const p = rot().fams[f.id];
  if (p?.last) return {at: p.last, secs: p.last_secs, days: p.last_days};
  if (!f.lot_saved) return null;
  const same = data.families.filter(x => x.household && x.lot_saved && Math.abs(x.lot_saved - f.lot_saved) < 2).length;
  return same >= 3 ? null : {at: f.lot_saved, secs: null, days: null};
}
function lastPlayedText(f, long) {
  const lp = lastPlayed(f);
  if (!lp) return "Not played since the tracker started watching";
  const extra = [lp.secs ? `for ${dur(lp.secs)}` : "", lp.days != null ? daysTxt(lp.days) : ""].filter(Boolean).join(", ");
  return `Last played ${ago(lp.at)}${long ? ` (${clock(lp.at)})` : ""}${extra ? " · " + extra : ""}`;
}
const TURN_CHOICES = [1, 2, 3, 4, 5, 6, 7, 10, 14];
function turnBoxHtml() {
  const def = data.prefs?.turn_days || 0;
  return `<div class="turn-box"><label for="turnDays">Each household's turn:</label> <select id="turnDays">${opt(0, "no set length", !def)}`
    + TURN_CHOICES.map(n => opt(n, daysTxt(n), n === def)).join("") + `</select>`
    + `<span class="hint" style="margin:0">${def ? "Change it for one household in its ⋯ menu on This round." : "Choose how many Sim days to play each household per round."}</span></div>`;
}
function turnHtml(f, info) {
  if (!info.target) return "";
  const got = info.round_days || 0, pct = Math.min(100, got / info.target * 100);
  return `<span class="turn-prog" title="Sim days played this turn">${info.turn_done ? "✓ " : ""}${got} of ${daysTxt(info.target)}<span class="turn-bar"><i style="width:${pct}%"></i></span></span>`;
}
function rotRow(f, r, i, n = 0, away = false) {   // n: how many rows, so ▲ and ▼ are off at the ends (8.37); away: the away-from-home list, which has no drag or arrows
  const info = r.fams[f.id] || {}, sims = simsByGuid();
  const members = f.members.map(g => sims.get(g)).filter(s => s && !s.dead);
  const bd = members.map(bday).filter(Boolean).sort((a, b) => a.days - b.days)[0];
  const played = r.round.played?.includes(f.id), next = r.up_next === f.id;
  const skipped = r.skipped?.includes(f.id), passed = r.passed?.includes(f.id);
  const short = played && info.target && !info.turn_done;
  const status = r.joining?.includes(f.id) ? `<span class="tag grey">Joins next round</span>` : skipped ? `<span class="tag grey">Sitting out this round</span>` : (passed ? `<span class="tag warn" title="You played another household while this one was up next">Passed over</span> ` : "") + (short ? `<span class="tag">${next ? "Up next · " : ""}Turn not finished</span>` : played ? `<span class="tag">✓ Played</span>` : next ? `<span class="tag">Up next</span>` : `<span class="tag grey">Waiting</span>`);
  const line = r.marked?.includes(f.id) ? `<span class="rot-note">You marked them as played this round.</span>` : skipped ? `<span class="rot-note">Back in the rotation when the next round starts.</span>` : played
    ? "This round: " + ([info.round_days != null ? daysTxt(info.round_days) : "", info.round_secs ? shortDur(info.round_secs) : ""].filter(Boolean).join(" · ") || "played")
    : lastPlayedText(f);
  const behind = driftTxt(info.drift);
  return `<div class="rot${next ? " next" : ""}${played ? " done" : ""}${skipped ? " skipped" : ""}"${away ? "" : ` draggable="true"`} data-rot-fam="${f.id}">`
    + (away ? "" : `<span class="grip" title="Drag to change the order" aria-hidden="true">⠿</span>`)
    + `<span class="rot-n" title="Number ${i + 1} in the rotation">${i + 1}</span>`
    + `<div class="who2"><button class="simlink" data-act="family" data-id="${f.id}">${esc(famLabel(f))}</button> ${status}`
    + `<small>${line}</small>` + (info.target ? `<small>${turnHtml(f, info)}</small>` : "")
    + `<small>${bd ? `Next birthday in ${bd.days} day${bd.days === 1 ? "" : "s"}` : ""}${behind ? (bd ? behind : behind.replace(/^ · /, "")) : ""}</small></div>`
    + `<span class="faces">${members.slice(0, 6).map(m => faceHtml(m)).join("")}</span>`
    + `<span class="mv">` + (away ? "" : `<span class="arrows"><button class="btn link small" data-rot-move="-1" title="Move up" aria-label="Move ${esc(f.name)} up"${i === 0 ? " disabled" : ""}>▲</button>`
    + `<button class="btn link small" data-rot-move="1" title="Move down" aria-label="Move ${esc(f.name)} down"${i >= n - 1 ? " disabled" : ""}>▼</button></span>`)
    + rotMenuHtml(f) + `</span></div>`;
}
/* What you can do with a household in the rotation: the same menu on Rotation's rows and the Household page. */
function rotMenuHtml(f, label) {
  if (!f || !f.household || !f.lot) return "";
  const r = rot(), info = r.fams[f.id] || {}, out = !!r.fams[f.id] && !info.in;
  const skipped = r.skipped?.includes(f.id), played = r.round?.played?.includes(f.id), away = (r.away?.order || []).includes(f.id);
  const own = data.prefs?.turn_days_fam?.[f.id] || 0, def = data.prefs?.turn_days || 0;
  const item = (attr, t, sub) => `<button type="button" class="menu-item" ${attr}="${f.id}">${t}<small>${sub}</small></button>`;
  const items = out ? item("data-rot-in", "Add back to the rotation", "They count towards rounds again")
    : (skipped ? item("data-rot-unskip", "Undo skip", "Put them back into this round")
      : r.marked?.includes(f.id) ? item("data-rot-unskip", "Not played after all", "Back to waiting for their turn")
      : (played && !(info.target && !info.turn_done) ? "" : item("data-rot-done", "Played, move on", "Counts as their turn this round")) + (played ? "" : item("data-rot-skip", "Skip this round", "They come back by themselves next round")))
      + (away ? "" : item("data-rot-later", "Move to the end", "Played last this round"))
      + item("data-rot-out", "Leave out", "Out of the rotation until you add them back")
      + `<div class="menu-turn"><label>Turn length <select data-turn-fam="${f.id}" aria-label="Turn length for ${esc(f.name)}">`
      + `${opt(0, def ? `usual (${daysTxt(def)})` : "no set length", !own)}${TURN_CHOICES.map(n => opt(n, daysTxt(n), n === own)).join("")}</select></label>`
      + `<button type="button" class="btn small" data-turn-save="${f.id}">Save</button></div>`;   // (8.35) not on every arrow key
  return `<details class="menu rot-more"><summary class="btn ${label ? "small" : "link small"}" data-rot-menu="${f.id}" aria-label="Rotation choices for ${esc(f.name)}" title="Rotation choices">${label ? esc(label) + " ⋯" : "⋯"}</summary>`
    + `<div class="menu-panel menu-right">${items}</div></details>`;
}
/* The rotation actions, from any panel. Each says what it did, with Undo. */
const famNameOf = id => famById(id)?.name || "That household";
async function rotRedo() { await refresh(true); if (panel) keepFocus(renderPanel); }   // (8.35) the keyboard stays on the row's ⋯
/* (1672) The household's row was drawn again somewhere else, with the keyboard left on nothing: it goes to their name there. */
const rotFocus = id => { if (document.activeElement === document.body) $(`#dBody .rot [data-act="family"][data-id="${id}"]`)?.focus(); };
async function rotLeaveOut(id) {
  try {
    const was = data.prefs?.rotation_out || [];
    await setPref("rotation_out", [...new Set(was.concat(id))]); await rotRedo(); rotFocus(id);
    undoToast(`${famNameOf(id)} left out of the rotation`, async () => { await setPref("rotation_out", was.length ? was : null); await rotRedo(); toast(`${famNameOf(id)} is back in the rotation`); });
  } catch (e) { toast(couldnt("leave them out", e), true); }
}
async function rotAddBack(id) {
  // (932) a round that ended without them stays finished, so it isn't the setting put back as it was (Undo does that)
  try {
    await api(`/api/rotation/${encodeURIComponent(current)}`, {back: id}); await rotRedo(); rotFocus(id);
    toast(rot().joining?.includes(id) ? `${famNameOf(id)} joins the next round` : `${famNameOf(id)} is back in the rotation`);
  }
  catch (e) { toast(couldnt("add them back", e), true); }
}
/* "skip" sits a household out of this round, "keep" says a skipped household is fine where it is, null undoes either. */
async function rotChoose(id, kind) {
  const start = rot().round?.start || 0, all = data.prefs?.round_skips || [], list = all.filter(c => !(c.fam === id && c.at >= start));
  if (kind) list.push({fam: id, kind, at: Date.now() / 1000});
  try { await setPref("round_skips", list.slice(-400)); await rotRedo(); return all; } catch (e) { toast(couldnt("save", e), true); return null; }
}
async function rotSkip(id, kind) {
  const was = await rotChoose(id, kind);
  if (!was) return;
  const put = async () => { await setPref("round_skips", was.length ? was : null); await rotRedo(); };
  if (kind === "skip") undoToast(`${famNameOf(id)} will sit this round out`, put);
  else if (kind === "played") undoToast(`${famNameOf(id)} counted as played this round${rot().up_next ? `. Up next: ${famNameOf(rot().up_next)}` : ""}`, put);
  else if (kind === "keep") undoToast(`${famNameOf(id)} stays up next`, put);
  else toast(`${famNameOf(id)} is back in this round`);
}
async function rotToEnd(id) {
  const r = rot(), was = r.order || [], ord = was.filter(x => x !== id), sk = r.skipped || [];
  if (!await saveOrder([...ord.filter(x => !sk.includes(x)), id, ...ord.filter(x => sk.includes(x))], null)) return;
  const own = r.fixed?.length ? was : [];   // the automatic order stays automatic after Undo
  undoToast(`${famNameOf(id)} moved to the end of the order`, () => saveOrder(own, "Order put back"));
}
async function rotTurnLen(id, v) {
  const own = {...(data.prefs?.turn_days_fam || {})};
  if (+v) own[id] = +v; else delete own[id];
  try { await setPref("turn_days_fam", Object.keys(own).length ? own : null); await rotRedo(); toast(+v ? `${famNameOf(id)}'s turn is now ${daysTxt(+v)}` : `${famNameOf(id)} has the usual turn length`); }
  catch (e) { toast(couldnt("save the turn length", e), true); }
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-rot-skip], [data-rot-done], [data-rot-unskip], [data-rot-later], [data-rot-out], [data-rot-in], [data-skip-do], [data-plan-save], [data-turn-save]");
  if (!b) return;
  const menu = b.closest("details.menu");
  menu?.removeAttribute("open");
  if (menu && $("#drawer").contains(menu)) menu.querySelector("summary").focus();   // (8.35) not lost when the menu closes
  const d = b.dataset;
  if (d.turnSave) return rotTurnLen(+d.turnSave, b.parentElement.querySelector("[data-turn-fam]").value);
  if (d.planSave) return planSave(famById(+d.planSave));
  if (d.rotSkip) return rotSkip(+d.rotSkip, "skip");
  if (d.rotDone) return rotSkip(+d.rotDone, "played");
  if (d.rotUnskip) return rotSkip(+d.rotUnskip, null);
  if (d.rotLater) return rotToEnd(+d.rotLater);
  if (d.rotOut) return rotLeaveOut(+d.rotOut);
  if (d.rotIn) return rotAddBack(+d.rotIn);
  const id = +d.id;
  if (d.skipDo === "out") return rotLeaveOut(id);
  if (d.skipDo === "later") return rotToEnd(id);
  return rotSkip(id, d.skipDo);
});
/* A menu in the side panel, the Downloads check or the family tree closes when you click anywhere else. */
document.addEventListener("click", e => { for (const m of document.querySelectorAll("#drawer details.menu[open], #ccview details.menu[open], #treeMore[open]")) if (!m.contains(e.target)) m.open = false; });
/* One opened on a low row of a list (Photo Sims, backups, households) fell below the screen: the list moves up to show it. */
document.addEventListener("toggle", e => { if (e.target.open && e.target.matches?.("#dBody details.menu")) e.target.querySelector(".menu-panel")?.scrollIntoView({block: "nearest"}); }, true);
/* Your own order: drag a household (or use ▲▼) and the whole order is saved at once. */
async function saveOrder(ids, msg) {
  try { await api(`/api/rotation/${encodeURIComponent(current)}`, {order: ids}); }
  catch (e) { toast(couldnt("save the order", e), true); return false; }
  await refresh(true); keepFocus(renderPanel); if (msg) toast(msg);   // (8.35) Move to the end keeps the keyboard on the row's ⋯
  return true;
}
/* (2392) a household moved by hand, with Undo as Move to the end has: a slip used to take a drag back to put right. */
async function rotMoved(id, order) {
  const r = rot(), own = r.fixed?.length ? r.order || [] : [];
  if (!await saveOrder(order, null)) return false;
  undoToast(`${famNameOf(id)} moved`, () => saveOrder(own, "Order put back"));
  return true;
}
function wireRotationDrag(list) {
  if (!list) return;
  const ids = () => [...list.querySelectorAll("[data-rot-fam]")].map(el => +el.dataset.rotFam);
  let dragId = null;
  const clear = () => list.querySelectorAll(".drop-before, .drop-after, .dragging").forEach(el => el.classList.remove("drop-before", "drop-after", "dragging"));
  list.addEventListener("dragstart", e => {
    const row = e.target.closest("[data-rot-fam]");
    if (!row || e.target.closest("input, button, select, label")) return e.preventDefault();
    dragId = +row.dataset.rotFam; row.classList.add("dragging");
    e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(dragId));
  });
  list.addEventListener("dragover", e => {
    const row = e.target.closest("[data-rot-fam]");
    if (dragId == null || !row) return;
    e.preventDefault();
    const b = row.getBoundingClientRect(), after = e.clientY > b.top + b.height / 2;
    list.querySelectorAll(".drop-before, .drop-after").forEach(el => el.classList.remove("drop-before", "drop-after"));
    if (+row.dataset.rotFam !== dragId) row.classList.add(after ? "drop-after" : "drop-before");
  });
  list.addEventListener("drop", e => {
    e.preventDefault();
    const row = e.target.closest("[data-rot-fam]");
    if (dragId == null || !row || +row.dataset.rotFam === dragId) { clear(); dragId = null; return; }
    const after = row.classList.contains("drop-after"), order = ids().filter(x => x !== dragId);
    order.splice(order.indexOf(+row.dataset.rotFam) + (after ? 1 : 0), 0, dragId);
    const id = dragId; clear(); dragId = null;
    rotMoved(id, order);
  });
  list.addEventListener("dragend", () => { clear(); dragId = null; });
  list.addEventListener("keydown", e => {   // (8.37, item 51) Alt+↑ / Alt+↓ on a household moves it, as on Today and the table
    if (!e.altKey || !["ArrowUp", "ArrowDown"].includes(e.key)) return;
    const row = e.target.closest("[data-rot-fam]"), b = row?.querySelector(`[data-rot-move="${e.key === "ArrowUp" ? -1 : 1}"]`);
    if (!b) return;
    e.preventDefault(); e.stopPropagation();
    if (!b.disabled) b.click();
  });
  list.addEventListener("click", e => {
    const b = e.target.closest("[data-rot-move]"); if (!b) return;
    const id = +b.closest("[data-rot-fam]").dataset.rotFam, order = ids(), i = order.indexOf(id), j = i + +b.dataset.rotMove;
    if (j < 0 || j >= order.length) return;
    order.splice(i, 1); order.splice(j, 0, id);
    const dir = b.dataset.rotMove;
    rotMoved(id, order).then(ok => ok && refocus(`[data-rot-fam="${id}"] [data-rot-move="${dir}"]:not([disabled])`, `[data-rot-fam="${id}"] [data-rot-move]:not([disabled])`));
  });
}
/* Households living in an attached area (University, Downtown...): in this rotation, their own, or left out. */
function awayChoiceHtml(r, listOnly) {
  const away = (r.away_fams || []).map(famById).filter(Boolean);
  if (!away.length) return "";
  const mode = r.away_mode || "together";
  const names = away.map(f => esc(f.name)).join(", ");
  if (listOnly && mode !== "separate") return "";
  let html = listOnly ? "" : `<div class="turn-box"><label for="awayMode">Households living away from home</label> <select id="awayMode">`
    + opt("together", "are in this rotation", mode === "together") + opt("separate", "have a rotation of their own", mode === "separate")
    + opt("out", "are left out", mode === "out") + `</select>`
    + `<span class="hint" style="margin:0">${names} ${away.length === 1 ? "lives" : "live"} at a University, Downtown or another area of the neighbourhood.</span></div>`;
  if (!listOnly) return html + (mode === "out" ? `<p class="hint" style="margin:-4px 0 10px">${names} ${away.length === 1 ? "isn't" : "aren't"} counted in the rotation while living away.</p>` : "");
  if (mode === "separate" && r.away) {
    const a = r.away, order = (a.order || []).map(famById).filter(Boolean), next = famById(a.up_next);
    html += `<div class="away-box"><h3 class="sec" style="margin-top:0">Away-from-home rotation</h3>`
      + (next ? `<p style="margin:0 0 8px"><b>▶ Up next here: <button class="simlink" data-act="family" data-id="${next.id}">${esc(next.name)}</button></b> <span class="hint">${lastPlayedText(next)}</span></p>` : "")
      + order.map((f, i) => rotRow(f, a, i, order.length, true)).join("")
      + `<p class="hint" style="margin-bottom:0">These households take turns among themselves, so playing them doesn't hold up the main round.</p></div>`;
  }
  return html;
}
/* The wants and fears each Sim of the next household had when the game last saved them: what they'll want
   when you load them (handy for planning a turn, e.g. a Sim who rolled a want to have a baby). */
/* The same want about different Sims ("Make an Enemy" three times) listed once, with how many; at most max different ones. */
function countedList(xs, max = Infinity) {
  const n = new Map(); (xs || []).forEach(x => n.set(x, (n.get(x) || 0) + 1));
  return [...n].slice(0, max).map(([x, k]) => k > 1 ? `${x} ×${k}` : x).join(", ");
}
function nextWantsHtml(f) {
  const sims = simsByGuid();
  const rows = f.members.map(g => sims.get(g)).filter(m => m && !m.dead && !m.species && (m.wants?.length || m.fears?.length));
  if (!rows.length) return "";
  const list = xs => countedList(xs);
  return `<details class="next-wants" open><summary>Their wants and fears from the last save</summary><ul>`
    + rows.map(m => `<li><button class="simlink" data-open-sim="${m.guid}">${esc(m.first)}</button>: `
      + (m.wants?.length ? `wants ${esc(list(m.wants))}` : "") + (m.wants?.length && m.fears?.length ? "; " : "")
      + (m.fears?.length ? `fears ${esc(list(m.fears))}` : "") + `</li>`).join("") + `</ul></details>`;
}
function renderRotationPanel() {
  const r = rot(), rd = r.round || {};
  const order = (r.order || []).map(famById).filter(Boolean);
  const out = data.families.filter(f => f.household && f.lot && r.fams[f.id] && !r.fams[f.id].in);
  const sims = simsByGuid();
  const bin = data.families.filter(f => f.household && !f.lot && f.members.some(g => sims.get(g) && !sims.get(g).dead));
  const next = famById(r.up_next);
  const done = (rd.played || []).filter(id => order.some(f => f.id === id)).length;
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("arrow_repeat_all")}</span><div class="d-title"><h2 id="dName">Rotation</h2><p>Who to play next in ${esc(data.name)}</p></div>` + closeBtn;
  $("#dActions").innerHTML = ""; setTabs([["now", "This round"], ["bdays", "Birthdays", upcomingBirthdays().filter(x => x.b.days <= 2).length || undefined], ["step", "Days played"], ["settings", "Rounds and turns"]]);
  if (!panel.tab || !["now", "bdays", "step", "settings"].includes(panel.tab)) panel.tab = "now";
  if (panel.tab === "bdays") return birthdaysBody();
  const body = $("#dBody");
  if (panel.tab === "now") {
    const roundLine = !r.tracked ? `Rounds start by themselves the first time you play a household with the tracker running.`
      : rd.complete ? `<b>Round ${rd.n} complete.</b> Round ${rd.n + 1} starts when you play the next household.`
      : `<b>Round ${rd.n}</b>${rd.start ? ` · started ${esc(when(rd.start))}` : ""} · ${done} of ${order.length - (r.skipped || []).length} played${r.skipped?.length ? ` · ${r.skipped.length} sitting out` : ""}`;
    const nextInfo = next ? r.fams[next.id] || {} : null;
    const passedHtml = (r.passed || []).map(famById).filter(Boolean).map(f => `<div class="skip-card" role="status">`
      + `<p><b>${esc(f.name)}</b> was passed over: you played another household while they were up next. What would you like to do?</p>`
      + `<div class="ver-btns"><button class="btn small" data-skip-do="keep" data-id="${f.id}" title="Leave them where they are. They stay up next.">Keep them up next</button>`
      + `<button class="btn small" data-skip-do="later" data-id="${f.id}" title="Played last this round">Move to the end</button>`
      + `<button class="btn small" data-skip-do="skip" data-id="${f.id}" title="They come back by themselves next round">Skip this round</button>`
      + `<button class="btn small" data-skip-do="out" data-id="${f.id}" title="Out of the rotation until you add them back">Leave out</button></div></div>`).join("");
    const early = r.pattern && (rd.tracked || 1) <= 1 && !data.prefs?.round_set && !rd.complete;
    body.innerHTML = passedHtml + (early ? patternHtml(r) : "") + `<div class="banner good" style="margin-bottom:12px">${ic("arrow_repeat_all")} <div>${roundLine}`
      + (rd.typical_days != null ? `<br>Households played <b>${daysTxt(rd.typical_days)}</b> each so far this round.` : "") + `</div></div>`
      + (next ? `<div class="promo" style="margin-bottom:14px"><b style="font-size:15px">▶ Up next: <button class="simlink" data-act="family" data-id="${next.id}">${esc(next.name)}</button></b>`
        + `<div class="hint" style="margin-top:4px">${lastPlayedText(next, true)}`
        + (nextInfo.target ? ` · play <b>${daysTxt(Math.max(1, nextInfo.target - (nextInfo.round_days || 0)))}</b>${nextInfo.round_days ? " more" : ""} this turn`
           : rd.typical_days ? ` · play about <b>${daysTxt(Math.max(1, rd.typical_days - (nextInfo.drift || 0)))}</b> to keep in step` : driftTxt(nextInfo.drift)) + `</div>`
        + sessionPlanHtml(next) + nextWantsHtml(next) + `</div>` : "")
      + awayChoiceHtml(r, true)
      + (order.length > 1 ? `<div class="draghint"><span><b>Drag households</b> by the ⠿ grip to put them in the order you want to play.`
        + (r.fixed?.length ? ` You're using your own order. Rounds and turns can go back to the automatic one.` : ` Until you do, they're numbered in the order you played them.`) + `</span></div>` : "")
      + (order.length ? `<div id="rotList">${order.map((f, i) => rotRow(f, r, i, order.length)).join("")}</div>` : `<p class="hint">No households on a lot yet.</p>`)
      + (out.length ? `<h3 class="sec">Left out of the rotation <span class="count">${out.length}</span></h3><p class="hint" style="margin-top:0">They don't count towards rounds until you add them back.</p>`
        + out.map(f => `<div class="rot left-out"><div class="who2"><button class="simlink" data-act="family" data-id="${f.id}">${esc(famLabel(f))}</button> <span class="tag grey">Left out</span><small>${lastPlayedText(f)}</small></div><button class="btn small" data-rot-in="${f.id}" title="Put ${esc(f.name)} back in the rotation">Add back</button></div>`).join("") : "")
      + (bin.length ? `<p class="hint">Family Bin (not in the rotation until they move in): ${bin.map(f => esc(famLabel(f))).join(", ")}.</p>` : "") + PLAY_SESSIONS;
    wireRotationDrag($("#rotList"));
  } else if (panel.tab === "settings") {
    body.innerHTML = `<h3 class="sec" style="margin-top:0">Turns</h3>` + turnBoxHtml()
      + (awayChoiceHtml(r) ? `<h3 class="sec">Households living away</h3>` + awayChoiceHtml(r) : "")
      + `<h3 class="sec">Order</h3>`
      + (r.fixed?.length ? `<p class="hint" style="margin-top:0">You're using your own order. <button class="btn small" id="rotAuto">Use the automatic order</button></p>`
        : `<p class="hint" style="margin-top:0">Households are numbered in the order you play them, until you drag one on This round.</p>`)
      + (r.tracked ? `<p class="hint"><button class="btn small" id="rotBreak">Start a new round</button> if you want to begin again before everyone has had a turn.</p>` : "")
      + roundNumberHtml(r)
      + `<h3 class="sec">Spreadsheet</h3><p class="hint" style="margin-top:0"><a href="/api/export/${encodeURIComponent(current)}.xlsx?layout=pleasantsims" id="rotExport">Rotation spreadsheet</a>: every household in rotation order, laid out like PleasantSims' rotation sheet, with a tab for the Sims who have died.</p>`
      + `<h3 class="sec">How rounds work</h3><p class="hint" style="margin-top:0">A household counts as played when the game saves its lot. A round ends once every household has been played (or skipped), and the next one starts by itself. A household that moves in joins the round you're on, or the next one if it's finished. Finished rounds stay finished, whoever moves in or out. `
      + `If you play someone else while a household is up next, the tracker notices and asks what to do.</p>`;
  }
  if (panel.tab === "now" || panel.tab === "settings") {
    $("#awayMode")?.addEventListener("change", async e => {
      const v = e.target.value;
      try { await setPref("rotation_away", v === "together" ? null : v); await refresh(true); keepFocus(renderPanel);   // (8.35) the keyboard stays on the list
        toast(v === "separate" ? "Households away from home now have their own rotation" : v === "out" ? "Households away from home are left out of the rotation" : "Households away from home are back in this rotation"); }
      catch (err) { toast(couldnt("save", err), true); }
    });
    $("#turnDays")?.addEventListener("change", async e => {
      const v = +e.target.value;
      try { await setPref("turn_days", v || null); await refresh(true); keepFocus(renderPanel); toast(v ? `Each turn is now ${daysTxt(v)}` : "Turn length off"); } catch (err) { toast(couldnt("save the turn length", err), true); }
    });
    $("#rotAuto")?.addEventListener("click", async () => {
      const was = rot().order || [];   // (8.35) with Undo, as Move to the end
      if (await sure("Go back to the automatic order?", "Households will be numbered in the order you play them. Your own order is replaced; Undo brings it back.", "Use the automatic order")
        && await saveOrder([], null)) undoToast("Using the automatic order", () => saveOrder(was, "Order put back"));
    });
    wireRoundNumber();
    $("#rotBreak")?.addEventListener("click", async () => {
      if (!await sure("Start a new round now?", "Every household goes back to “waiting”, and this round's ticks are cleared.", "Start a new round")) return;
      const was = data.prefs?.round_breaks || [];   // (8.35) with Undo, and the tab shows the new round
      try { await setPref("round_breaks", was.concat(Date.now() / 1000)); await refresh(true); if (panel?.kind === "rotation") keepFocus(renderPanel);
        undoToast("New round started", async () => { await setPref("round_breaks", was.length ? was : null); await rotRedo(); toast("Round put back"); }); }
      catch (e) { toast(couldnt("start a new round", e), true); }
    });
  }
  if (panel.tab === "step") {
    const list = order.map(f => ({f, i: r.fams[f.id] || {}}));
    const max = Math.max(1, ...list.map(x => x.i.total_days || 0));
    body.innerHTML = `<p style="margin-top:0">${offSeen() ? "Here Sims can also age while nobody plays them (a mod is changing this neighbourhood), but played households still drift apart in age." : "Sims only age while their household is being played, so households drift apart in age."} Here's how many <b>Sim days</b> each household has played since the tracker started watching.</p>`
      + `<div class="bars" style="grid-template-columns:max-content 1fr max-content">` + list.map(({f, i}) =>
        `<span class="lbl">${esc(famLabel(f))}</span><span class="bar" title="${esc(famLabel(f))}: ${daysTxt(i.total_days || 0)}"><i style="width:${(i.total_days || 0) / max * 100}%"></i></span>`
        + `<span class="val">${i.total_days || 0}</span>`).join("") + `</div>`
      + `<h3 class="sec">Out of step</h3>` + (list.some(x => x.i.drift)
        ? `<ul class="hint" style="color:var(--ink)">${list.filter(x => x.i.drift).sort((a, b) => a.i.drift - b.i.drift).map(({f, i}) => `<li><b>${esc(f.name)}</b>: ${i.drift < 0 ? `${daysTxt(-i.drift)} behind. Play them ${daysTxt(-i.drift)} longer next time` : `${daysTxt(i.drift)} ahead. Play them ${daysTxt(i.drift)} less next time`}</li>`).join("")}</ul>`
        + `<p class="hint">Compared over finished rounds with a typical household, so a household still waiting for its turn this round doesn't count as behind.</p>`
        : `<p class="hint" style="margin-top:0">${r.round?.tracked > 1 ? "Everyone is in step." : "This compares households once a round has been finished."}</p>`)
      + `<h3 class="sec">Real time played</h3>` + `<div class="bars" style="grid-template-columns:max-content 1fr max-content">`
      + list.map(({f, i}) => `<span class="lbl">${esc(famLabel(f))}</span><span class="bar"><i style="width:${(i.total_secs || 0) / Math.max(1, ...list.map(x => x.i.total_secs || 0)) * 100}%;background:var(--s7)"></i></span><span class="val">${i.total_secs ? shortDur(i.total_secs) : "–"}</span>`).join("") + `</div>`
      + `<p class="hint">Sim days come from each household's age bars before and after you play them. Real time is measured while the tracker is running: from when the game opened, or from when you last saved another household, to this household's save. It includes loading screens.</p>`
      + PLAY_SESSIONS + daysBeforeHtml(r, list);
  }
}
/* Which round you're on: counted from the first play the tracker saw, unless you say otherwise. You can type it,
   or look for it where players write it down: the save's stories, photo albums and captions and your notes
   ("Round 12"), or a rotation spreadsheet, which can bring the household order too (rotimport.py). Nothing
   changes until you choose what to use. */
let roundFound = null;   // {hood, source, ...what was found}
function roundNumberHtml(r) {
  const rd = r.round || {}, set = data.prefs?.round_set, f = roundFound?.hood === current ? roundFound : null;
  let html = `<h3 class="sec">Round number</h3><p class="hint" style="margin-top:0">${set
    ? `You set the round number on ${esc(vDate(set.at))}. <button class="btn link small" id="roundReset" type="button">Count from when the tracker started</button>`
    : "Counted from the first household the tracker saw you play. Further along than that? Say which round this is."}</p>`
    + (r.pattern && r.pattern.verdict !== "unknown" ? patternHtml(r) : "")
    + `<div class="turn-box"><label for="roundNum">${rd.complete ? "The round just finished is round" : "This is round"}</label> `
    + `<input id="roundNum" type="number" min="1" max="9999" step="1" value="${rd.n || 1}" style="width:6em"> `
    + `<button class="btn small" id="roundSave" type="button">Save</button></div>`
    + `<p class="hint">Or find it: <button class="btn small" id="roundFromSave" type="button" title="Looks for “Round 12” in stories, photos and notes">In the save</button> `
    + `<button class="btn small" id="roundFromSheet" type="button" title="Opens Import… with the household order and round ticked">In a spreadsheet</button></p><div id="roundFound">`;
  if (f?.busy) html += progHtml(null, "Looking through the save…");
  else if (f?.error) html += `<div class="banner" role="alert" style="margin:0 0 10px">${esc(f.error)}</div>`;
  else if (f?.source === "save") {
    html += !f.found.length
      ? `<p class="hint">Couldn't find a round number in this neighbourhood's stories, photo albums, captions or your notes. Type it in above instead.</p>`
      : `<div class="away-box"><p style="margin-top:0">Found in the save:</p><ul class="hint" style="color:var(--ink)">` + f.found.map(x =>
        `<li><b>Round ${x.n}</b>, in ${esc(x.where)}${x.when ? ` (${esc(vDate(x.when))})` : ""}: “${esc(x.text)}” `
        + `<button class="btn small" data-round-use="${x.n}" type="button">Use round ${x.n}</button></li>`).join("")
        + `</ul><p class="hint" style="margin-bottom:0">The highest is first, as rounds only go up. Pick the one that's this round.</p></div>`;
  }
  return html + `</div>`;
}
/* Sim days each household played before the tracker, from old copies of the neighbourhood (Store._days_before):
   the drop in its Sims' age bars from one copy to the next. The game keeps no real play time, so there's none. */
function daysBeforeHtml(r, list) {
  const b = r.before, more = `<button class="btn link small" data-old-copies type="button">Add old saves you kept</button>`;
  if (!b) return `<h3 class="sec">Before the tracker</h3><p class="hint" style="margin-top:0">The game doesn't keep how long you play, so time before the tracker can't be read from a save. Sim days can, from old saves you kept: ${more}.</p>`;
  const rows = list.map(({f}) => ({f, x: b.fams[f.id] || {days: 0, turns: 0}}));
  const max = Math.max(1, ...rows.map(y => y.x.days));
  return `<h3 class="sec">Before the tracker</h3><p class="hint" style="margin-top:0">Sim days played from ${esc(vDate(b.from))} to ${esc(vDate(b.to))}, from ${b.copies} old save${b.copies === 1 ? "" : "s"} you kept.</p>`
    + `<div class="bars" style="grid-template-columns:max-content 1fr max-content">` + rows.map(({f, x}) =>
      `<span class="lbl">${esc(f.name)}</span><span class="bar" title="${esc(f.name)}: ${daysTxt(x.days)} before the tracker"><i style="width:${x.days / max * 100}%;background:var(--s3)"></i></span>`
      + `<span class="val">${x.days}</span>`).join("") + `</div>`
    + `<p class="hint">From the drop in each household's age bars between one copy and the next. Played twice between the same two copies counts as one turn, so more copies give a truer picture. Real time isn't kept by the game.</p>`;
}
/* What the saves show about how you've played (Store.rotation's "pattern", rotimport.rotation_pattern): the game
   keeps when each lot was last saved, so one save gives the order households were last played in, and old copies
   give more plays, enough to see rounds. */
function patternHtml(r) {
  const p = r.pattern, rd = r.round || {}, names = ids => ids.map(id => esc(famById(id)?.name || "")).filter(Boolean).join(", ");
  const n = p.rounds_before ? p.rounds_before + (rd.tracked || 1) : 0;
  const more = `<button class="btn link small" data-old-copies type="button">Add old saves you kept</button>`;
  const text = p.verdict === "rotation"
    ? `It looks like you've been playing in rotation: each household played once before any was played again, over at least ${p.rounds} round${p.rounds === 1 ? "" : "s"} in your saves.`
      + (n ? ` Counting those, this is round ${n} or later. <button class="btn small" data-round-use="${n}" type="button">Use round ${n}</button>` : "")
    : p.verdict === "likely"
    ? `Every household has been played on its own lot, so you may already be playing in rotation. They're in the order you last played them, so whoever has waited longest is up next. To see more rounds, ${more.replace("Add", "add")}.`
    : p.verdict === "favourites"
    ? `This doesn't look like a rotation yet: ${p.never.length ? `${names(p.never)} ${p.never.length === 1 ? "hasn't" : "haven't"} been played since the neighbourhood was set up` : "some households were played again before others had a turn"}. Households that have waited longest come first.`
    : "";
  return text ? `<div class="away-box" id="rotPattern" style="margin-bottom:12px"><b>What your saves show</b><p class="hint" style="margin:4px 0 0">${text}</p></div>` : "";
}
document.addEventListener("click", async e => {
  const b = e.target.closest("#rotPattern [data-round-use]");
  if (b) await roundSet(+b.dataset.roundUse);
});
async function roundSet(n) {
  const was = data.prefs?.round_set || null, tracked = rot().round?.tracked || 1;
  try {
    await setPref("round_set", n ? {n, at: Date.now() / 1000} : null); await rotRedo();
    undoToast(n ? `Round number set to ${n}` : `Rounds counted from when the tracker started (round ${tracked})`, async () => {
      try { await setPref("round_set", was); await rotRedo(); } catch (e) { toast(couldnt("put the round number back", e), true); }
    });
    return true;
  } catch (e) { toast(couldnt("save the round number", e), true); return false; }
}
let roundAsk = 0;
async function roundFind(source) {
  const hood = current, mine = ++roundAsk;   // the last one pressed wins, not the last to answer (audit 7.46)
  roundFound = {hood, source, busy: true}; renderPanel();
  let got;
  try { got = {hood, source, ...await api(`/api/roundfind/${encodeURIComponent(hood)}`, {source})}; }
  catch (e) { got = {hood, source, error: couldnt("look through the save", e)}; }
  if (mine !== roundAsk) return;
  roundFound = got;
  if (hood === current && panel?.kind === "rotation") renderPanel();
}
function wireRoundNumber() {
  $("#roundSave")?.addEventListener("click", () => {
    const v = +$("#roundNum").value;
    if (!Number.isInteger(v) || v < 1 || v > 9999) return toast("Type a round number from 1 to 9999", false);
    roundSet(v);
  });
  $("#roundNum")?.addEventListener("keydown", e => { if (e.key === "Enter") $("#roundSave").click(); });
  $("#roundReset")?.addEventListener("click", () => roundSet(null));
  $("#roundFromSave")?.addEventListener("click", () => roundFind("save"));
  $("#roundFromSheet")?.addEventListener("click", () => importSheet({order: true, round: true, notes: false}));   // (Part 8, P9) Import… is the one way
  $("#roundFound")?.addEventListener("click", async e => {
    const b = e.target.closest("[data-round-use]");
    if (b && await roundSet(+b.dataset.roundUse)) { roundFound = null; renderPanel(); refocus("#roundNum"); }   // (8.35) not lost with the box
  });
}
/* ================= challenges ================= */
/* A household's challenge (Legacy Core, Advanced Legacy or the player's own): challenges.py scores it from the
   saves, and every award says where it came from. The page shows it, and saves the player's changes (counts,
   ticks, awards left out or confirmed, items) as the whole challenge, which the server checks. */
let chal = null, chalErr = null;   // {hood, challenges, presets, rules_url, kinds}; chalErr: {hood, e} when they couldn't load
async function loadChallenges() {
  const hood = current;
  if (!hood) return;
  try { const r = await api(`/api/challenges/${encodeURIComponent(hood)}`); if (hood === current) setChal(r, hood); }
  catch (e) { console.warn("challenges", e); chalErr = {hood, e}; if (panel?.kind === "challenge" && hood === current) renderPanel(); }   // the rest of the page works without them
}
function setChal(r, hood) {
  chal = {...r, hood}; chalErr = null;
  render();
  // not while a box in the panel is being typed in or picked from (the edit tab would lose its focus)
  if (panel && ["challenge", "family"].includes(panel.kind) && !panelDirty) { if (typingInPanel()) panelStale = true; else keepFocus(renderPanel); }   // (8.35) the keyboard keeps its place
  chalBridgeCheck();
}
/* A box being typed in or a list in the panel has the focus: redrawing now would take it away. (plan 226: a tick box
   isn't typing. keepFocus puts the keyboard back on it, so a challenge's score changes as it's ticked.) */
const typingInPanel = () => { const a = document.activeElement; return !!a && $("#drawer").contains(a) && a.matches("input:not([type=checkbox]):not([type=radio]), select, textarea, [contenteditable]"); };
let panelStale = false;   // a redraw waited for typing to finish: done when the focus leaves the box
$("#drawer").addEventListener("focusout", e => {
  if (!panelStale || (e.relatedTarget && $("#drawer").contains(e.relatedTarget) && e.relatedTarget.matches("input, select, textarea"))) return;
  setTimeout(() => { if (panelStale && !typingInPanel()) { panelStale = false; keepFocus(renderPanel); } }, 0);
});
/* (8.37, item 16) A household's goals with no challenge running are kept in a "goals" holder on the server: never
   listed, scored or ended as a challenge here, so the household can still start one (which takes its goals in). */
const isGoalsHolder = c => c?.data?.preset === "goals";
const chalList = () => chal && chal.hood === current ? (chal.challenges || []).filter(c => !isGoalsHolder(c)) : [];
const challengeFor = famId => chalList().find(c => c.fam_id === famId && c.ended == null && c.data) || null;
const chalNum = n => (Math.round((n || 0) * 100) / 100).toLocaleString();
const chalPts = n => `${chalNum(n)} point${chalNum(n) === "1" ? "" : "s"}`;
const chalScore = c => !c || !c.score ? "?" : c.score.percent != null ? `${chalNum(c.score.percent)}%` : chalNum(c.score.total);
const chalName = c => chal?.presets?.[c?.data?.preset] || "Challenge";
const chalShort = c => ({core: "Legacy Core", advanced: "Advanced Legacy", custom: "Custom"})[c?.data?.preset] || "Challenge";
function challengeBadge(famId) {
  const c = challengeFor(famId);
  if (!c) return "";
  const left = (c.score?.items || []).filter(i => i.kind === "sim_goal" && !i.done).length;
  const pts = !c.score ? "" : c.score.percent != null ? ` · ${chalScore(c)}` : ` · ${chalScore(c)} point${+c.score.total === 1 ? "" : "s"}`;
  return `<button class="tag chal" data-chal="${c.id}" title="${esc(chalName(c))}: open it">${ic("trophy")} ${esc(chalShort(c))}${pts}${left ? ` · ${left} goal${left === 1 ? "" : "s"} left` : ""}</button>`;
}
/* A target for a household with goals and no challenge: opens the first Sim with a goal still to go (their page has
   Goals at the top). */
function goalsBadge(fam) {
  const gs = (fam.members || []).map(g => [g, simGoals(g)]).filter(([, l]) => l.length);
  if (!gs.length) return "";
  const left = gs.reduce((n, [, l]) => n + l.filter(x => !x.achieved_at).length, 0);
  const first = (gs.find(([, l]) => l.some(x => !x.achieved_at)) || gs[0])[0];
  return `<button class="tag chal" data-sim="${first}" title="Their goals: open the first Sim's page">${ic("target")} ${left ? `${left} goal${left === 1 ? "" : "s"} to go` : "Every goal reached"}</button>`;
}
function challengeLine(f) {
  if (!f.household) return "";
  const c = challengeFor(f.id);
  return c ? `<p class="hint">${ic("trophy")} <button class="simlink" data-chal="${c.id}">${esc(chalName(c))}: ${chalScore(c)}</button></p>` : "";
}
const chalUrl = () => `/api/challenges/${encodeURIComponent(chal.hood)}`;
async function chalPost(body, what = "save") {   // what: the words for an error, such as "start the challenge" (8.35)
  try {
    const r = await api(chalUrl(), body);
    if (body.action === "save" && panel?.kind === "challenge") panel.chalSavedAt = Date.now();
    setChal(r, chal.hood);
    if (body.action === "save" && $("#chalSaved")) $("#chalSaved").textContent = "Saved";
    return true;
  }
  catch (e) { toast(couldnt(what, e), true); renderPanel(); return false; }
}
// Saves go one at a time, each made from the latest saved challenge, so quick clicks all count.
let chalQueue = Promise.resolve();
/* Focus the first of these that's on screen in the open window, if the keyboard was lost in a redraw. */
function refocus(...sels) {
  const a = document.activeElement;
  if (a?.isConnected && $("#dBody").contains(a) && a.matches(sels.join(","))) return;
  for (const s of sels) { const el = $("#dBody").querySelector(s); if (el && !el.disabled && el.getClientRects().length) return el.focus({preventScroll: true}); }
}
function chalSave(c, change) {
  const run = async () => {
    const now = chalList().find(x => x.id === c.id) || c;
    const d = JSON.parse(JSON.stringify(now.data));
    change(d);
    return chalPost({action: "save", id: c.id, data: d});
  };
  chalQueue = chalQueue.then(run, run);
  return chalQueue;
}
const chalBridgeAsked = new Set();   // neighbourhoods whose tracker bridge state the challenge panel has asked for
/* Is the tracker bridge in and up to date? Asked once per neighbourhood when a challenge with game items is
   open (never from drawing it), and again after the bridge or TS2 Extender changes (liveLinkChanged). */
function chalBridgeCheck() {
  const c = panel?.kind === "challenge" && panel.id ? chalList().find(x => x.id === panel.id) : null;
  const hood = current;
  if (!c?.data || fbState[hood] || chalBridgeAsked.has(hood) || !c.data.items.some(i => i.kind === "game_event")) return;
  chalBridgeAsked.add(hood);
  api(`/api/hood/${encodeURIComponent(hood)}/firstborn`).then(st => {
    fbState[hood] = st;
    if (current === hood && panel?.kind === "challenge" && panel.id === c.id && !typingInPanel()) renderPanel();
  }).catch(() => {});
}
function liveLinkChanged(hood) {   // the bridge or TS2 Extender was changed: an open challenge drops its old note at once
  chalBridgeAsked.delete(hood);
  if (hood === current && ["challenge", "live"].includes(panel?.kind) && !typingInPanel()) renderPanel();
  if (hood === current) liveRail();
}
function renderChallengePanel() {
  if (panel.start != null) return renderChallengeStart();
  const c = panel.id ? chalList().find(x => x.id === panel.id) : null;
  if (!c) return panel.tab === "legacy" ? renderLegacyFamily() : renderChallengeList();
  const d = c.data, s = c.score;
  if (!d) { $("#dBody").innerHTML = `<p class="hint">Couldn't read this challenge. Close this panel and open it again.</p>`; return; }
  const founder = d.founder ? simsByGuid().get(d.founder) : null;
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("trophy")}</span><div class="d-title"><h2 id="dName">${esc(c.family || "A household")} · ${esc(chalName(c))}</h2>`
    + `<p>${c.ended ? "Finished " + esc(when(c.ended)) + " · later play doesn't change its score" : "Started " + esc(when(d.started))}${founder ? " · founder " + esc(fullName(founder)) : ""}</p></div>` + closeBtn;
  const rules = chal.rules_url?.[d.preset];
  $("#dActions").innerHTML = `<button class="btn small" data-chal-list title="Every challenge in this neighbourhood">‹ Back</button>`
    + (rules ? `<a class="btn small" href="${esc(rules)}" target="_blank" rel="noopener noreferrer">The official rules</a>` : "")
    + `<details class="menu sim-more"><summary class="btn small" aria-label="More for this challenge" title="More">⋯</summary><div class="menu-panel">`
    + (c.ended ? `<button type="button" class="menu-item" data-chal-resume>Carry on with it<small>Scored from your saves again, from when it started</small></button>` : `<button type="button" class="menu-item" data-chal-end>Finish challenge<small>Its score stays here, and the household can start another</small></button>`)
    + `<button type="button" class="menu-item danger" data-chal-delete>Delete<small>The challenge, your counts and ticks go</small></button></div></details>`;
  setTabs([["score", "Score"], ["edit", "Edit items"]]);
  const body = $("#dBody");
  if (panel.tab === "edit") {
    body.innerHTML = c.ended ? `<p>This challenge is finished, so its items stay as they were.</p>` + chalCarryOn(c) : chalEditHtml(c);
    return;
  }
  if (!s) { body.innerHTML = `<p class="hint">This challenge couldn't be scored. Try Edit items, or start it again.</p>`; return; }
  let html = `<div class="banner good chal-total">${ic("trophy")} <div><b style="font-size:18px">${s.percent != null ? chalNum(s.percent) + "%" : chalPts(s.total)}</b>`
    + (s.max != null ? ` · ${chalNum(s.total)} of ${chalPts(s.max)}` : "") + `</div></div>`
    + (c.ended ? `<p class="hint">This challenge is finished, so its score is locked.</p>` + chalCarryOn(c)
    : `<p class="hint">Untick a point to leave it out. Ones marked <b>confirm</b> count once you tick them. “Before the tracker” means the game kept no date, so check it happened during this challenge.</p>`);
  const items = s.items.map(it => [it, d.items.find(x => x.id === it.id) || {}]);
  if (s.categories) {
    for (const cat of s.categories) {
      html += `<h3 class="sec">${esc(cat.name)} <span class="count">${chalNum(cat.score)} / 10${cat.overflow ? ` · +${chalNum(cat.overflow)} to Overflow` : ""}</span></h3>`;
      html += cat.name === "Mini-challenges" ? chalMiniHtml(d) : items.filter(([, x]) => (x.category || "Other") === cat.name).map(([it, x]) => chalItemHtml(it, x, d)).join("");
    }
    html += `<h3 class="sec">Overflow <span class="count">${chalNum(s.overflow)} / 10</span></h3>`
      + items.filter(([, x]) => x.category === "Overflow").map(([it, x]) => chalItemHtml(it, x, d)).join("")
      + (d.mini.length ? "" : `<h3 class="sec">Mini-challenges</h3>` + chalMiniHtml(d));
  } else {
    html += items.map(([it, x]) => chalItemHtml(it, x, d)).join("") || `<p class="hint">No items yet. Add some in <b>Edit items</b>.</p>`;
    if (d.mini.length) html += `<h3 class="sec">Mini-challenges</h3>` + chalMiniHtml(d);
  }
  body.innerHTML = html;
  if (c.ended) {   // (410) locked: what was counted, ticked and confirmed is shown, and can't be changed
    body.querySelectorAll("[data-chal-count], [data-chal-mini-del], [data-chal-mini-add], #miniName, #miniPts").forEach(x => x.remove());
    body.querySelectorAll("input").forEach(x => { x.disabled = true; x.closest("label")?.removeAttribute("title"); });
  }
}
// (979) what carrying on with a finished challenge does, or why it can't be: the household has another one running
function chalCarryOn(c) {
  const other = chalList().find(x => !x.ended && x.id !== c.id && x.fam_id === c.fam_id);
  return other ? `<p class="hint">To change it, you'd carry on with it, and a household can only have one challenge running. Finish the one they have now first.</p>`
    : `<p class="hint">To count, tick or confirm something, choose <b>Carry on with it</b>, then finish it again. It's scored from your saves again, so anything played since then counts too.</p>`
      + `<p><button class="btn small" type="button" data-chal-resume>Carry on with it</button></p>`;
}
function chalItemHtml(it, x, d) {
  const pts = x.mode === "goal" ? (it.done ? `✓ ${chalNum(it.score)}` : `worth ${chalNum(x.points)}`) : chalNum(it.score);
  let ctl = "", note = "";
  if (it.kind === "manual_count" || it.kind === "game_event") ctl = `<span class="chal-count"><button class="btn small" data-chal-count="${it.id}" data-d="-1" aria-label="One less: ${esc(it.label)}"${(d.manual[it.id] || 0) > 0 ? "" : " disabled"}>−</button> <b>${chalNum(d.manual[it.id] || 0)}</b> <button class="btn small" data-chal-count="${it.id}" data-d="1" aria-label="One more: ${esc(it.label)}">+</button></span>`;
  if (it.kind === "manual_check") ctl = `<label><input type="checkbox" data-chal-tick="${it.id}" ${d.checks[it.id] ? "checked" : ""}> done</label>`;
  const game = it.kind === "game_event", from = game ? "seen in the game" : it.kind === "aspiration_change" ? "from your saves and the game" : "from your saves";
  const counted = it.awards.filter(a => !a.id.endsWith(":count")).length, mine = it.awards.length > counted;
  if (game && !d.ended) {   // seen through the Live link (bridge 3); − / + keeps a count by hand beside it (from before the bridge)
    const br = fbState[current]?.bridge;
    if (fbState[current]?.blocked) note = `<small class="hint">The game can't show these without TS2 Extender, which the tracker can't install for this copy, so count with − / +.</small>`;
    else if (br && !(br.installed && br.current)) note = `<small class="hint">This needs the newer Live link: update it in Live. ${gmLiveLink("Open in Live")} Until then, count with − / +.</small>`;
  }
  if (it.kind === "manual_count" && /kaching|motherlode/i.test(it.label)) note = `<small class="hint">The tracker can't see money change while you play (only at a save), so you keep this count.</small>`;
  const aws = it.auto ? (it.awards.length ? `<details><summary>${counted} ${from}${mine ? ", and your count" : ""}</summary><ul class="chal-awards">${it.awards.map(a => chalAwardHtml(a, d)).join("")}</ul></details>` : `<small class="hint">Nothing ${game ? "seen in the game" : "in your saves"} yet</small>`) : "";
  if (it.kind === "twins_final_gen" && !it.awards.length) note = `<small class="hint">Counted once generation ${Math.max(0, ...d.items.filter(i => i.kind === "generations" && i.on).map(i => i.opts.last || 10)) || 10} is born, or when you finish the challenge.</small>`;
  const src = it.kind === "manual_count" ? "You count" : it.kind === "manual_check" ? "You tick" : game ? (mine ? "Seen in the game · your count" : "Seen in the game") : "From your saves";
  return `<div class="chal-item${x.on === false ? " off" : ""}"><div class="chal-row"><span>${esc(it.label)}${x.on === false ? " (switched off)" : ""} <span class="chal-src">${src}</span></span>${ctl}<b class="chal-pts">${pts}</b></div>${note}${note && aws ? " " : ""}${aws}</div>`;
}
function chalAwardHtml(a, d) {
  return `<li><label title="Untick to leave this out"><input type="checkbox" data-chal-off="${esc(a.id)}" ${a.off ? "" : "checked"}> ${a.sim ? `<button class="simlink" data-open-sim="${esc(a.sim)}">${esc(a.text)}</button>` : esc(a.text)}</label> `
    + `<small>${a.when == null ? (a.day ? `before the tracker · Day ${a.day}` : "before the tracker") : esc(when(a.when))}${a.units !== 1 ? ` · ×${chalNum(a.units)}` : ""}</small>`
    + (a.check ? ` <label class="tag warn" title="The tracker can't tell for sure: tick it if it's right"><input type="checkbox" data-chal-confirm="${esc(a.id)}" ${d.confirm.includes(a.id) ? "checked" : ""}> confirm</label>` : "") + `</li>`;
}
function chalMiniHtml(d) {
  const half = $("#miniName")?.dataset.of === String(panel.id) ? $("#miniName") : null;   // (plan 226: one half typed as something else is ticked is kept)
  return d.mini.map(m => `<div class="chal-item"><div class="chal-row"><span>${esc(m.name)}</span><label><input type="checkbox" data-chal-mini="${esc(m.id)}" ${m.kept ? "checked" : ""}> kept</label><b class="chal-pts">${chalNum(m.points)}</b><button class="btn link small" data-chal-mini-del="${esc(m.id)}" aria-label="Remove ${esc(m.name)}">✕</button></div></div>`).join("")
    + `<div class="chal-row" style="margin-top:6px"><input id="miniName" maxlength="80" placeholder="A mini-challenge you set yourself" aria-label="Mini-challenge" data-of="${esc(panel.id)}" value="${esc(half?.value || "")}"> <input id="miniPts" type="number" min="0" max="10" step="0.5" value="${esc(half && $("#miniPts")?.value || "1")}" aria-label="Points" style="width:64px"> <button class="btn small" data-chal-mini-add>＋ Add</button></div>`;
}
/* An item option's name in plain words ("min_level" → "Lowest level"). */
const OPT_NAMES = {first: "From generation", last: "To generation", step: "A point per §", per_pack: "Less per expansion pack, §", max_step: "At most §",
  highest: "Most at once", kinds: "Memories", once_per_sim: "Once per Sim", match_aspiration: "Matching their aspiration", max_per_sim: "At most per Sim",
  states: "Life states", alien: "Aliens born on the lot", hobby: "Hobby", gold: "Gold badges", died: "Died with them", distinct: "Different careers only",
  platinum: "Platinum graves only", old_age: "Died of old age", event: "Game event"};
const optName = n => OPT_NAMES[n] || (n.charAt(0).toUpperCase() + n.slice(1)).replace(/_/g, " ");
function chalEditHtml(c) {
  const d = c.data, kinds = chal.kinds || {}, adv = d.preset === "advanced";
  const optHtml = (it, name, type) => {
    const v = it.opts[name];
    if (it.kind === "sim_goal") {   // who and what: changed on the Sim's own page
      if (name !== "sim") return "";
      const who = simsByGuid().get(v);
      return `for ${who ? `<button class="simlink" data-open-sim="${esc(v)}">${esc(fullName(who))}</button>` : "a Sim who's gone"} · ${esc(ruleText(it.opts.rule))}`;
    }
    const nm = esc(optName(name));
    if (type === "bool") return `<label><input type="checkbox" data-o="${name}" ${v ? "checked" : ""}> ${nm}</label>`;
    if (type === "int") return `<label>${nm} <input type="number" step="1" min="0" max="1000000000" data-o="${name}" value="${v ?? ""}"></label>`;
    if (type === "strs") return `<label>${nm} <input data-o="${name}" data-list value="${esc((v || []).join(", "))}" title="Separate them with commas"></label>`;
    return `<label>${nm} <input data-o="${name}" value="${esc(v ?? "")}"></label>`;
  };
  return `<p class="hint">Change the points (a minus number takes points off), make an item a goal (its points once, when it happens), cap it, or switch it off. Changes save by themselves. <span id="chalSaved" class="chal-saved" role="status">${Date.now() - (panel.chalSavedAt || 0) < 4000 ? "Saved" : ""}</span></p>`
    + `<p class="chal-set"><label>Founder ${chalFounderPick("chalFounderSet", c.fam_id, d.founder)}</label>`
    + (d.items.some(i => i.opts?.per_pack) ? ` <label>Expansion packs <input id="chalPacks" type="number" min="0" max="50" step="1" style="width:64px" value="${d.packs ?? ""}" placeholder="${chal.packs_found ?? 0}"></label> <span class="hint">The money score uses them. The tracker found ${chal.packs_found ?? 0} in your game; leave the box empty to use that.</span>` : "") + `</p>`
    + `<div class="chal-edit chal-edit-head" aria-hidden="true"><span class="h-mode">Counts as</span><span class="h-num">Points</span><span class="h-num">Cap</span>${adv ? `<span class="h-cat">Category</span>` : ""}<span class="h-on">On</span><span class="h-x"></span></div>`
    + d.items.map(it => `<div class="chal-edit" data-item="${it.id}"><input data-f="label" maxlength="80" value="${esc(it.label)}" aria-label="Item name">`
      + `<select data-f="mode" aria-label="Points or goal: ${esc(it.label)}"><option value="points"${it.mode === "points" ? " selected" : ""}>points each</option><option value="goal"${it.mode === "goal" ? " selected" : ""}>a goal</option></select>`
      + `<input data-f="points" type="number" step="any" min="-100" max="100" value="${it.points}" aria-label="Points for ${esc(it.label)}">`
      + `<input data-f="cap" type="number" step="any" min="0" max="1000" placeholder="no cap" value="${it.cap ?? ""}" aria-label="Cap for ${esc(it.label)}">`
      + (adv ? `<input data-f="category" maxlength="30" value="${esc(it.category || "")}" placeholder="category" aria-label="Category for ${esc(it.label)}">` : "")
      + `<label class="h-on"><input type="checkbox" data-f="on" ${it.on ? "checked" : ""} aria-label="${esc(it.label)} on"></label>`
      + `<button class="btn link small" data-chal-del="${it.id}" aria-label="Remove ${esc(it.label)}">✕</button>`
      + `<small class="hint" style="flex-basis:100%;margin:0">${esc(kinds[it.kind]?.label || it.kind)} ${Object.entries(kinds[it.kind]?.opts || {}).map(([n, t]) => optHtml(it, n, t)).join(" ")}</small></div>`).join("")
    + `<p style="margin-top:12px"><select id="chalKind" aria-label="Kind of item">${Object.entries(kinds).filter(([k]) => k !== "sim_goal").map(([k, v]) => `<option value="${k}">${esc(v.label)}${v.auto ? "" : " (you keep it)"}</option>`).join("")}</select> <button class="btn small" data-chal-add>＋ Add an item</button></p>`;
}
function renderChallengeList() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("trophy")}</span><div class="d-title"><h2 id="dName">Challenges</h2><p>Scored from your saves in ${esc(data.name)}</p></div>` + closeBtn;
  $("#dActions").innerHTML = ""; setTabs(CHAL_TABS);
  if (!chal || chal.hood !== current) {
    if (chalErr?.hood === current) { $("#dBody").innerHTML = errorCard("Couldn't load the challenges", chalErr.e, () => { chalErr = null; if (panel?.kind === "challenge") renderPanel(); }); return; }
    $("#dBody").innerHTML = loadingHtml(); loadChallenges(); return;
  }
  const list = chalList(), row = c => `<div class="chal-item"><div class="chal-row"><span><button class="simlink" data-chal="${c.id}">${esc(c.family || "A household that's gone")}</button> · ${esc(chalName(c))}${c.ended ? ' <span class="tag grey">finished</span>' : ""}</span><b class="chal-pts">${ic("trophy")} ${chalScore(c)}</b></div></div>`;
  const running = list.filter(c => c.ended == null), ended = list.filter(c => c.ended != null);
  const homes = data.families.filter(f => f.household && f.lot && !challengeFor(f.id));
  $("#dBody").innerHTML = (running.length ? running.map(row).join("") : `<div class="empty"><h2>${ended.length ? "No challenge running" : "No challenges yet"}</h2>Start the Legacy Challenge or your own for a household, and the tracker keeps the score from your saves.</div>`)
    + (homes.length ? `<h3 class="sec">Start one</h3><div class="chips">${homes.map(f => `<button class="btn small" data-chal-start="${f.id}">${esc(famLabel(f))}</button>`).join("")}</div>` : "")
    + (ended.length ? `<h3 class="sec">Finished</h3>` + ended.map(row).join("") : "");
}
/* The Sim a challenge's generations count from: anyone in the household, those who died included, or the one it has. */
function chalFounderPick(id, famId, chosen) {
  const sims = simsByGuid(), list = (famById(famId)?.members || []).map(g => sims.get(g)).filter(x => x && !x.species);
  if (chosen && sims.has(chosen) && !list.some(x => x.guid === chosen)) list.unshift(sims.get(chosen));
  return `<select id="${id}"><option value="">No founder</option>${list.map(x => `<option value="${x.guid}"${x.guid === chosen ? " selected" : ""}>${esc(fullName(x))}${x.dead ? " (died)" : ""}</option>`).join("")}</select>`;
}
function renderChallengeStart() {
  const f = famById(panel.start);
  if (!f) return closePanel(true);
  const sims = simsByGuid();
  const members = f.members.map(g => sims.get(g)).filter(x => x && !x.species && !x.dead);
  const lf = data.prefs?.legacy_founder;
  const pick = f.members.includes(lf) ? lf
    : (members.slice().sort((a, b) => AGE_ORDER_JS.indexOf(b.age) - AGE_ORDER_JS.indexOf(a.age))[0] || {}).guid;
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("trophy")}</span><div class="d-title"><h2 id="dName">A challenge for the ${esc(f.name)} household</h2><p>Scored from your saves, counting from the family's first day</p></div>` + closeBtn;
  $("#dActions").innerHTML = panel.fromList ? `<button class="btn small" data-chal-list title="Every challenge in this neighbourhood">‹ Back</button>` : ""; setTabs([]);
  const presets = chal?.presets || {custom: "Custom challenge", core: "Legacy Challenge (Core)", advanced: "Advanced Legacy Challenge"};
  $("#dBody").innerHTML = `<p><label>Which challenge <select id="chalPreset">${Object.entries(presets).map(([k, v]) => `<option value="${k}"${k === "core" ? " selected" : ""}>${esc(v)}</option>`).join("")}</select></label></p>`
    + `<p><label>Founder ${chalFounderPick("chalFounder", f.id, pick)}</label></p>`
    + `<p class="hint">The Legacy presets bring every rule from the official pages; you can change any of them afterwards. A Custom challenge starts empty for your own rules. Generations count from the founder; you can change who that is later, in Edit items.</p>`
    + `<p class="hint">For one Sim's goal, open their page: Goals is at the top.</p>`
    + `<p><button class="btn primary" data-chal-go>Start</button></p>`;
}
function chalFounderBar(fg) {
  const runs = chalList().filter(c => c.ended == null && c.data?.founder && c.data.preset !== "custom");
  if (!runs.length || (runs.length === 1 && runs[0].data.founder === fg)) return "";
  return `<p class="legacy-which">Follow: ${runs.map(c => `<button class="btn small${c.data.founder === fg ? " primary" : ""}" data-chal-founder="${c.data.founder}">${esc(c.family)} (${esc(chalName(c))})</button>`).join(" ")}</p>`;
}
document.addEventListener("click", e => { const b = e.target.closest?.("[data-chal-founder]"); if (b) setFounder(b.dataset.chalFounder, false, true); });
$("#drawer").addEventListener("click", async e => {
  if (panel?.kind !== "challenge") return;
  const t = e.target;
  if (t.closest("[data-chal-list]")) return openPanel({kind: "challenge"});
  const go = t.closest("[data-chal-go]");
  if (go) {
    if (go.disabled) return;
    go.disabled = true;   // (8.35) a second click doesn't start it twice (the server said 409)
    const fam = panel.start, founder = $("#chalFounder").value || null, preset = $("#chalPreset").value;
    if (!await chalPost({action: "create", fam, preset, founder}, "start the challenge")) { go.disabled = false; return; }
    const kept = founder && preset !== "custom" && simsByGuid().get(data.prefs?.legacy_founder);
    if (founder && preset !== "custom" && !kept) setPref("legacy_founder", founder).catch(() => {});
    else if (kept && kept.guid !== founder)   // (E22) it used to say nothing: heirs, Generation and Role are worked out for one legacy family at a time
      toast(`Legacy family still follows the ${kept.last || kept.first} legacy. Heirs, Generation and Role are for one family at a time.`, false, 12000, {one: "founder", action: {label: "Follow this one", run: () => setFounder(founder)}});
    const c = challengeFor(fam);
    return openInstead(c ? {kind: "challenge", id: c.id, tab: "score"} : {kind: "challenge"}, p => p.kind === "challenge" && p.start != null);
  }
  const c = panel.id ? chalList().find(x => x.id === panel.id) : null;
  if (!c || !c.data) return;
  const cnt = t.closest("[data-chal-count]");
  if (cnt) {
    const want = `[data-chal-count="${CSS.escape(cnt.dataset.chalCount)}"][data-d="${cnt.dataset.d}"]`;
    return chalSave(c, d => { const k = cnt.dataset.chalCount; d.manual[k] = Math.max(0, (d.manual[k] || 0) + +cnt.dataset.d); if (!d.manual[k]) delete d.manual[k]; }).then(() => refocus(want, `[data-chal-count="${CSS.escape(cnt.dataset.chalCount)}"]:not([disabled])`));   // (8.35) never below 0
  }
  if (t.closest("[data-chal-end]")) return (await sure("Finish this challenge?", "Its score is locked as it is now, so count, tick or confirm anything first. The household can then start another. You can carry on with this one later, as long as the household hasn't started another.", "Finish challenge")) && chalPost({action: "end", id: c.id}, "finish the challenge");
  if (t.closest("[data-chal-resume]")) return chalPost({action: "resume", id: c.id}, "carry on with the challenge");
  if (t.closest("[data-chal-delete]")) {
    if (!await sure("Delete this challenge?", "Your counts and ticks go too. This can't be undone.", "Delete challenge", true)) return;
    if (await chalPost({action: "delete", id: c.id}, "delete the challenge")) openInstead({kind: "challenge"}, p => p.kind === "challenge" && (p.id === c.id || p.start != null));
    return;
  }
  const del = t.closest("[data-chal-del]");
  if (del) {
    const at = c.data.items.findIndex(i => i.id === del.dataset.chalDel), item = c.data.items[at];
    await chalSave(c, d => { d.items = d.items.filter(i => i.id !== del.dataset.chalDel); });
    if (item) undoToast(`Removed “${item.label}”`, () => chalSave(c, d => { if (!d.items.some(i => i.id === item.id)) d.items.splice(at, 0, item); }));
    return;
  }
  if (t.closest("[data-chal-add]")) return chalAddItem(c);
  const md = t.closest("[data-chal-mini-del]");
  if (md) {   // by id: a second click removes nothing more
    const at = c.data.mini.findIndex(m => m.id === md.dataset.chalMiniDel), mini = c.data.mini[at];
    await chalSave(c, d => { d.mini = d.mini.filter(m => m.id !== md.dataset.chalMiniDel); });
    if (mini) undoToast(`Removed “${mini.name}”`, () => chalSave(c, d => { if (!d.mini.some(m => m.id === mini.id)) d.mini.splice(at, 0, mini); }));
    return;
  }
  if (t.closest("[data-chal-mini-add]")) {
    const name = $("#miniName").value.trim(), points = Math.min(10, Math.max(0, +$("#miniPts").value || 0));
    if (!name) return toast("Give the mini-challenge a name", false);
    $("#miniName").value = "";   // a second click doesn't add it twice
    let id;
    do { id = Math.floor(Math.random() * 0xffffffff).toString(16).padStart(8, "0"); } while (c.data.mini.some(m => m.id === id));
    $("#dBody [data-chal-mini-add]").focus({preventScroll: true});   // (plan 226: out of the box, so the list is drawn with the new one in it)
    await chalSave(c, d => d.mini.push({id, name, points, kept: false}));
    return $("#miniName")?.focus({preventScroll: true});
  }
});
/* (8.37) ＋ Add an item, one at a time: a double-click adds one item, not two. */
const chalAddItem = oneAtATime(c => {
  const kind = $("#chalKind").value, k = chal.kinds[kind];
  let id;
  do { id = Math.floor(Math.random() * 0xffffffff).toString(16).padStart(8, "0"); } while (c.data.items.some(i => i.id === id));
  return chalSave(c, d => d.items.push({id, kind, label: k.label, mode: "points", points: 1, cap: null, round: null, category: null, on: true, opts: {}}));
}, () => $("#dBody [data-chal-add]"));
/* (8.37) Points, caps and whole-number options kept to what the tracker takes. A cleared Points box puts its number
   back; a number past an end goes to that end, and a note says so. False: nothing to save. */
function chalInRange(c, row, t) {
  const it = c.data.items.find(i => i.id === row.dataset.item), f = t.dataset.f;
  const lim = f === "points" ? [-100, 100, "Points go from −100 to 100"] : f === "cap" ? [0, 1000, "A cap goes from 0 to 1,000"]
    : t.dataset.o && t.type === "number" ? [0, 1e9, "These numbers go from 0 to 1,000,000,000"] : null;
  if (!lim || !it) return true;
  if (t.value === "" || !Number.isFinite(+t.value)) {
    if (f !== "points") return true;   // no cap, or the option left at its default
    t.value = it.points;
    return false;
  }
  const v = +t.value, kept = Math.min(lim[1], Math.max(lim[0], v));
  if (kept !== v) { t.value = kept; toast(lim[2]); }
  return true;
}
$("#drawer").addEventListener("keydown", e => {   // (8.35) Enter in a new mini-challenge's boxes adds it
  if (e.key === "Enter" && panel?.kind === "challenge" && e.target.matches("#miniName, #miniPts")) { e.preventDefault(); $("#dBody [data-chal-mini-add]")?.click(); }
});
$("#drawer").addEventListener("change", e => {
  if (panel?.kind !== "challenge" || !panel.id) return;
  const c = chalList().find(x => x.id === panel.id), t = e.target;
  if (!c || !c.data) return;
  if (t.dataset.chalOff) return chalSave(c, d => { d.off = d.off.filter(x => x !== t.dataset.chalOff); if (!t.checked) d.off.push(t.dataset.chalOff); });
  if (t.dataset.chalConfirm) return chalSave(c, d => { d.confirm = d.confirm.filter(x => x !== t.dataset.chalConfirm); if (t.checked) d.confirm.push(t.dataset.chalConfirm); });
  if (t.dataset.chalTick) return chalSave(c, d => { if (t.checked) d.checks[t.dataset.chalTick] = true; else delete d.checks[t.dataset.chalTick]; });
  if (t.dataset.chalMini) return chalSave(c, d => { const m = d.mini.find(x => x.id === t.dataset.chalMini); if (m) m.kept = t.checked; });
  if (t.id === "chalFounderSet") {   // the Legacy tree follows, if it showed the one this challenge had
    const was = c.data.founder, now = t.value || null;
    return chalSave(c, d => { d.founder = now; }).then(ok => { if (ok && now && was && data.prefs?.legacy_founder === was) setPref("legacy_founder", now).catch(() => {}); });
  }
  if (t.id === "chalPacks") {
    const v = t.value === "" || !Number.isFinite(+t.value) ? null : Math.min(50, Math.max(0, Math.round(+t.value)));
    t.value = v ?? "";
    return chalSave(c, d => { d.packs = v; });
  }
  const row = t.closest("[data-item]");
  if (!row) return;
  if (!chalInRange(c, row, t)) return;
  chalSave(c, d => {
    const it = d.items.find(i => i.id === row.dataset.item);
    if (!it) return;
    const f = t.dataset.f, o = t.dataset.o;
    if (f === "on") it.on = t.checked;
    else if (f === "points") it.points = +t.value || 0;
    else if (f === "cap") it.cap = t.value === "" ? null : +t.value;
    else if (f === "category") it.category = t.value.trim() || null;
    else if (f) it[f] = t.value;
    else if (o) {
      if (t.type === "checkbox") it.opts[o] = t.checked;
      else if (t.dataset.list !== undefined) it.opts[o] = t.value.split(",").map(x => x.trim()).filter(Boolean);
      else if (t.type === "number") { if (t.value === "") delete it.opts[o]; else it.opts[o] = Math.round(+t.value); }
      else it.opts[o] = t.value;
    }
  });
});
$("#chalBtn").onclick = () => hasData() && openPanel({kind: "challenge"});
$("#rotBtn").onclick = () => hasData() && openPanel({kind: "rotation", tab: "now"});

/* ================= legacy ================= */
function legacyGens(founder, sims) {
  const gens = [[founder]], seen = new Set([founder.guid]);
  while (gens.length < 12) {
    const next = [];
    for (const s of gens[gens.length - 1])
      for (const c of relatives(s, sims).children) if (!seen.has(c.guid)) { seen.add(c.guid); next.push(c); }
    if (!next.length) break;
    gens.push(next);
  }
  return gens;
}
/* (E33) The whole legacy family laid out by generation, spouses who married in beside their partner, for Save as picture. */
async function legacyPicture() {
  const sims = simsByGuid(), founder = sims.get(data.prefs?.legacy_founder);
  if (!founder) return;
  const gens = legacyGens(founder, sims), all = new Set(gens.flat()), box = document.createElement("div");
  box.className = "tree legacy-picture"; box.setAttribute("aria-hidden", "true");
  box.innerHTML = gens.map((g, i) => `<div class="gen"><p class="gen-label">${i === 0 ? "Founder · generation 1" : `Generation ${i + 1}`}</p><div class="gen-row">` + g.map(s => {
    const card = nodeHtml(s, i === 0 ? "Founder" : ""), sp = relatives(s, sims).spouses.filter(x => !all.has(x));
    return sp.length ? `<div class="cluster">${card}${sp.map(x => nodeHtml(x, gw(x, "Husband", "Wife", "Spouse"))).join("")}</div>` : card;
  }).join("") + `</div></div>`).join("");
  document.body.append(box);
  try { await treePng(box, `The ${founder.last || founder.first} legacy`); } finally { box.remove(); }
}
/* (8.37, item 17) "Choose the founder" anywhere opens the one place it's chosen: Legacy & challenges → Legacy family */
document.addEventListener("click", e => {
  if (!e.target.closest?.("[data-legacy-choose]")) return;
  if ($("#treeview").classList.contains("show")) closeTree();
  openPanel({kind: "challenge", tab: "legacy", pickFounder: true});
  setTimeout(() => $("#legacyPick")?.focus(), 0);
});
async function setFounder(guid, undoing, follow = false) {   // (1386) follow: a family being followed already, switched to in one press
  const was = data.prefs?.legacy_founder || null;
  if ((guid || null) === was) return;
  const redraw = () => {
    if (panel?.kind !== "challenge") return;
    renderPanel();
    setTimeout(() => {   // (1622: the button pressed is drawn again, and the keyboard was on nothing)
      if (panel?.kind !== "challenge" || ![null, document.body].includes(document.activeElement)) return;
      const to = $(`#dBody [data-chal-founder="${guid}"]`) || $("#legacyPick") || $("#dName");
      if (to?.id === "dName") to.tabIndex = -1;
      to?.focus({preventScroll: true});
    }, 0);
  };
  const s = guid && simsByGuid().get(guid);
  if (!undoing && !follow && s && !await sure(`Make ${fullName(s)} the founder?`, "Generation and Role are worked out from them for their whole family. You can undo this straight away.", "Make them the founder")) return redraw();
  try {
    await setPref("legacy_founder", guid || null);
    if (panel?.kind === "challenge") delete panel.pickFounder;   // a new founder is chosen: the picker goes
    redraw();
    const msg = guid ? `${s ? fullName(s) : "They"} ${s ? "is" : "are"} the founder now` : "Founder cleared";
    if (!undoing) undoToast(follow && s ? `Following ${fullName(s)}'s family` : msg, () => setFounder(was, true), {one: "founder"}); else toast(guid ? "Founder put back" : "Founder cleared", false, 0, {one: "founder"});
  }
  catch (e) { toast(couldnt("save the founder", e), true); }
}
/* ================= the Legacy page ================= */
/* The legacy family in one place: its tree, each generation's heir, and its score. */
function legacyHome(founder, gens) {
  const heirs = gens.map(g => g.find(isHeir)).filter(Boolean);
  const last = [...heirs].reverse().find(h => !h.dead && !h.gone) || founder;
  return famById(last.family_id) || famById(founder.family_id) || null;
}
const CHAL_TABS = [["list", "Challenges"], ["legacy", "Legacy family"]];
function renderLegacyFamily() {
  const sims = simsByGuid(), founder = sims.get(data.prefs?.legacy_founder);
  // Change founder only shows the list (panel.pickFounder): the saved founder stays until a new one is confirmed.
  const picking = !founder || !!panel?.pickFounder;
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("trophy")}</span><div class="d-title"><h2 id="dName" tabindex="-1">${founder ? `The ${esc(founder.last || founder.first)} legacy` : "Legacy family"}</h2>`
    + `<p>${founder ? `Founded by ${esc(fullName(founder))}` : "Follow one family through the generations"}</p></div>` + closeBtn;
  $("#dActions").innerHTML = !founder ? "" : picking ? `<button class="btn small" data-legacy-keep>Keep ${esc(fullName(founder))}</button>`
    : `<button class="btn small" data-legacy-picture title="Every generation, in Windows' Downloads folder">Save as picture</button>` + (window.Studio?.scene ? `<button class="btn small" data-legacy-pose title="The founder and heirs in a row">Pose in Scene</button>` : "")
    + `<button class="btn small" data-legacy-change title="Choose the founder again here">Change founder</button>`;
  setTabs(CHAL_TABS);
  const body = $("#dBody");
  if (picking) {
    const all = data.sims.filter(x => (x.first || x.last) && !x.species);
    body.innerHTML = (founder ? `<p class="hint">Choose the new founder. ${esc(fullName(founder))} stays the founder until you do.</p>`
      : `<div class="empty"><h2>No legacy family yet</h2>Choose the <b>founder</b>, the Sim who started the family. The tracker follows their descendants, and you mark each generation's heir. Starting a Legacy Challenge sets the founder too.</div>`)
      + `<p><label for="legacyPick">Founder</label> <select id="legacyPick">${opt("", "Choose a Sim…", true)}${simChoices(all)}</select>`
      + ` <button class="btn small primary" type="button" id="legacyMake" disabled>Make founder</button></p>`;
    simFinder($("#legacyPick"));
    // (8.35) only the button chooses: the list asked "Make … the founder?" at every arrow key
    $("#legacyPick").onchange = e => { $("#legacyMake").disabled = !e.target.value; };
    $("#legacyMake").onclick = () => $("#legacyPick").value && setFounder($("#legacyPick").value);
    return;
  }
  const gens = legacyGens(founder, sims), flat = gens.flat(), heirs = gens.map(g => g.find(isHeir));
  const alive = flat.filter(x => !x.dead && !x.gone).length;
  const home = legacyHome(founder, gens), c = home && challengeFor(home.id);
  const who = (m, btn) => `<div class="member">${faceHtml(m)}<div><button class="simlink" data-open-sim="${m.guid}">${esc(fullName(m))}</button>`
    + `<small>${esc([m.age, isHeir(m) ? "heir" : "", m.dead ? "died" : m.gone ? "left the save" : ""].filter(Boolean).join(" · "))}</small>`
    + (sp => sp.length ? `<small>With ${sp.map(x => `<button class="simlink" data-open-sim="${x.guid}">${esc(fullName(x))}</button>`).join(", ")}</small>` : "")(relatives(m, sims).spouses.filter(x => !flat.includes(x)))
    + `</div>${btn || ""}</div>`;
  body.innerHTML = chalFounderBar(founder.guid) + `<div class="facts"><div class="fact"><b>Generations</b><span>${gens.length}</span></div><div class="fact"><b>Still alive</b><span>${alive} of ${flat.length}</span></div>`
    + `<div class="fact"><b>Heirs chosen</b><span>${heirs.slice(1).filter(Boolean).length} of ${Math.max(0, gens.length - 1)}</span></div>`
    + `<div class="fact"><b>Score</b><span>${c ? `<button class="btn link small" data-chal="${c.id}">${esc(c.score?.percent != null || c.score?.total == null ? chalScore(c) : chalPts(c.score.total))}</button>`
      : home ? `<button class="btn link small" data-chal-start="${home.id}">Start a challenge</button>` : "None"}</span></div></div>`
    + gens.map((g, i) => {
      const h = heirs[i], can = i > 0 ? g : [];   // (1343, 1344: anyone born into it, and another can be chosen instead)
      return `<section class="heir-gen"><h3 class="sec">${i === 0 ? "Founder" : `Generation ${i + 1}`}${i > 0 && !h && can.length ? ` <span class="count">pick an heir</span>` : ""}</h3><div class="members">`
        + g.map(m => who(m, i === 0 ? "" : m === h ? `<button class="btn small" data-heir="${m.guid}" aria-pressed="true" title="No longer the heir">Heir ✓</button>`
          : can.includes(m) && !isHeir(m) ? `<button class="btn small${h ? " link" : ""}" data-heir="${m.guid}"${h ? ` title="In place of ${esc(h.first || "the heir now")}"` : ""} aria-pressed="false">${h ? "Make heir instead" : "Mark as heir"}</button>`
          : isHeir(m) ? `<button class="btn small" data-heir="${m.guid}" aria-pressed="true" title="No longer the heir">Heir ✓</button>` : "")).join("") + `</div></section>`;
    }).join("")
    + (gens.length < 2 ? `<p class="hint">Heirs are chosen from the founder's children, grandchildren and so on, once they're born.</p>` : "");
}
document.addEventListener("click", e => {
  if (e.target.closest("[data-legacy-change]") && panel?.kind === "challenge") { panel.pickFounder = true; renderPanel(); return $("#legacyPick")?.focus(); }
  if (e.target.closest("[data-legacy-keep]") && panel?.kind === "challenge") { delete panel.pickFounder; renderPanel(); return $("#dActions [data-legacy-change]")?.focus(); }
  if (e.target.closest("[data-legacy-picture]")) legacyPicture();
});
$("#treeLegacy").onclick = () => { openPanel({kind: "challenge", tab: "legacy"}); closeTree(); };   // (1384: in this order, so Back knows the tree was open)

/* ================= save the tree as a picture ================= */
async function treePng(root = $("#tree"), title = $("#treeTitle").textContent) {
  const base = root.getBoundingClientRect();
  const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const box = el => { const r = el.getBoundingClientRect(); return {x: r.left - base.left + root.scrollLeft, y: r.top - base.top + root.scrollTop, w: r.width, h: r.height}; };
  const els = [...root.querySelectorAll(".node, .gen-label, .cluster, .none-yet")];
  if (!els.some(e => e.matches(".node"))) return toast("There's no tree to save yet");
  // (8.35) faces further down are lazy and may not be loaded yet: load them all first (a face that fails gets initials)
  await Promise.race([Promise.all([...root.querySelectorAll(".node img.face")].map(i => { i.loading = "eager"; return i.decode().catch(() => {}); })),
                      new Promise(r => setTimeout(r, 8000))]);
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const e of els) { const b = box(e); if (!b.w) continue; x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y); x1 = Math.max(x1, b.x + b.w); y1 = Math.max(y1, b.y + b.h); }
  const pad = 32, head = 56, W = Math.ceil(x1 - x0 + pad * 2), H = Math.ceil(y1 - y0 + pad * 2 + head), k = 2;
  const cv = document.createElement("canvas"); cv.width = W * k; cv.height = H * k;
  const c = cv.getContext("2d"); c.scale(k, k);
  const X = v => v - x0 + pad, Y = v => v - y0 + pad + head;
  c.fillStyle = css("--bg"); c.fillRect(0, 0, W, H);
  c.fillStyle = css("--ink"); c.font = "700 20px Segoe UI, system-ui, sans-serif"; c.textBaseline = "top";
  c.fillText(title, pad, pad - 6);
  c.fillStyle = css("--muted"); c.font = "12px Segoe UI, system-ui, sans-serif";
  c.fillText(`${data.name} · Sims 2 Tracker · ${new Date().toLocaleDateString()}`, pad, pad + 20);
  const rr = (x, y, w, h, r) => { c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); };
  const fit = (t, w) => { if (c.measureText(t).width <= w) return t; while (t.length > 1 && c.measureText(t + "…").width > w) t = t.slice(0, -1); return t + "…"; };
  // connectors between generations
  const gensEl = [...root.querySelectorAll(".gen")].map(box);
  c.strokeStyle = css("--line"); c.lineWidth = 2;
  for (let i = 1; i < gensEl.length; i++) { const a = gensEl[i - 1], b = gensEl[i], mx = X(b.x + b.w / 2); c.beginPath(); c.moveTo(mx, Y(a.y + a.h)); c.lineTo(mx, Y(b.y) + 14); c.stroke(); }
  for (const e of root.querySelectorAll(".cluster")) { const b = box(e); c.setLineDash([5, 4]); c.strokeStyle = css("--line"); rr(X(b.x), Y(b.y), b.w, b.h, 12); c.stroke(); c.setLineDash([]); }
  c.textBaseline = "alphabetic";
  for (const e of root.querySelectorAll(".gen-label, .cluster .of, .none-yet")) {
    const b = box(e); if (!b.w) continue;
    c.fillStyle = css("--muted"); c.font = e.matches(".gen-label") ? "700 11px Segoe UI, system-ui, sans-serif" : "12px Segoe UI, system-ui, sans-serif";
    c.textAlign = "center"; c.fillText(e.textContent, X(b.x + b.w / 2), Y(b.y + b.h - 3)); c.textAlign = "left";
  }
  for (const n of root.querySelectorAll(".node")) {
    const b = box(n), x = X(b.x), y = Y(b.y);
    c.fillStyle = n.classList.contains("focus") ? css("--accent-soft") : css("--panel"); rr(x, y, b.w, b.h, 10); c.fill();
    c.strokeStyle = css("--line"); c.lineWidth = 1; c.stroke();
    c.save(); rr(x, y, b.w, b.h, 10); c.clip();
    c.fillStyle = n.classList.contains("Male") ? css("--male") : n.classList.contains("Female") ? css("--female") : css("--muted"); c.fillRect(x, y, b.w, 4); c.restore();
    c.globalAlpha = n.classList.contains("dead") || n.classList.contains("gone") ? .62 : 1;
    const img = n.querySelector("img.face"), f = n.querySelector(".face");
    let tx = x + 10;
    if (f) {
      const fb = box(f), cx = X(fb.x) + fb.w / 2, cy = Y(fb.y) + fb.h / 2, r = fb.w / 2;
      c.save(); c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.closePath(); c.fillStyle = css("--hh"); c.fill(); c.clip();
      if (img && img.complete && img.naturalWidth) { const s = Math.max(fb.w / img.naturalWidth, fb.h / img.naturalHeight); const iw = img.naturalWidth * s, ih = img.naturalHeight * s; c.drawImage(img, cx - iw / 2, cy - ih / 2, iw, ih); }
      else {   // initials (a picture that didn't load has none of its own: from the Sim's name)
        const s = simsByGuid().get(n.dataset.node), ini = f.textContent || (s ? (([...(s.first || "?")][0]) + ([...(s.last || " ")][0])).trim().toUpperCase() : "");
        c.fillStyle = css("--muted"); c.font = "700 13px Segoe UI, sans-serif"; c.textAlign = "center"; c.fillText(ini, cx, cy + 5); c.textAlign = "left";
      }
      c.restore(); tx = X(fb.x) + fb.w + 9;
    }
    const tw = x + b.w - tx - 8;
    const rel = n.querySelector(".rel")?.textContent || "", nmT = n.querySelector(".nm")?.textContent || "", sub = n.querySelector(".sub")?.textContent || "";
    let ty = y + b.h / 2 - (rel ? 14 : 6);
    if (rel) { c.fillStyle = css("--accent-strong"); c.font = "700 11px Segoe UI, sans-serif"; c.fillText(fit(rel, tw), tx, ty); ty += 15; }
    c.fillStyle = css("--ink"); c.font = "700 14px Segoe UI, sans-serif"; c.fillText(fit(nmT, tw), tx, ty + 2); ty += 16;
    c.fillStyle = css("--muted"); c.font = "12px Segoe UI, sans-serif"; c.fillText(fit(sub, tw), tx, ty + 2);
    if (n.querySelector(".crown")) { c.save(); c.translate(x + 7, y - 16); c.beginPath(); c.arc(10, 10, 11, 0, 7); c.fillStyle = css("--panel"); c.fill(); c.scale(.8, .8); c.translate(2.5, 2.5); c.strokeStyle = css("--gold"); c.lineWidth = 1.5; c.lineJoin = "round"; c.stroke(new Path2D(ICONS.crown.slice(1))); c.restore(); }
    c.globalAlpha = 1;
  }
  cv.toBlob(blob => {
    if (!blob) return toast("Couldn't make the picture: the tree is too big for one. Open it from a Sim in a younger or smaller part of the family, then try again.", true);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = (title.replace(/[^\p{L}\p{N} '-]/gu, "").trim() || "Family tree") + ".png";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    toast("Saved to Windows' Downloads folder");
  }, "image/png");
}
$("#treePng").onclick = () => treePng();

