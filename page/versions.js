/* ---------- neighbourhood versions & backups ---------- */
/* A question in a pop-up box. Resolves to the typed text (or true when there's nothing to type), or null if cancelled.
   mustType: the OK button only works once that exact text (any capitals) is typed. */
/* What you typed in a window isn't saved yet: leave it, or keep typing (the safe choice has focus). */
const leaveTyping = () => ask({title: "Leave without saving?", html: "<p>What you typed here isn't saved yet.</p>",
  ok: "Leave without saving", no: "Keep typing", danger: true});
/* A small helper for "are you sure?": the question, one line on what happens, and the button's words. */
const sure = (title, line, ok, danger = false) => ask({title, html: `<p>${line}</p>`, ok, danger});
/* A message with Undo, for quick changes that are easy to put back. */
/* Undo belongs to the neighbourhood it was done in: after switching to another one it isn't run there (audit PG1). */
const undoToast = (msg, run, opts = {}) => { const hoodThen = current, nameThen = data?.name || "the other neighbourhood";
  toast(msg, false, 8000, {...opts, action: {label: "Undo", run: async () => {
    if (current !== hoodThen) return toast(`That change was in ${nameThen}. Switch back to it to change it again.`, true);
    try { await run(); } catch (e) { toast(couldnt("undo that", e), true); } }}}); };
/* (phase 4.1) Copy details for help: the report the tracker makes, names and folders already swapped for stand-ins,
   shown in full and copied only on Copy. err: the message the player was looking at, if any. */
let helpDetErr = "", helpDetFrom = null;
/* (audit of 8.47, item 42) Until reports can be sent there's one way to get help, Copy details: Report a problem and
   Report it wait for the report service (/api/status says when it's there). */
let reportsOn = false, issuesUrl = "https://github.com/Albinoboy64/sims2-tracker/issues";
function reportsKnown(s) {
  reportsOn = !!s?.reports; issuesUrl = s?.issues || issuesUrl;
  $("#reportBtn").hidden = !reportsOn;
}
async function helpDetails(err = "") {
  const d = $("#helpDet");
  helpDetErr = String(err || "").slice(0, 2000);
  d.innerHTML = `<form><h2 id="helpDetTitle">Details for help</h2><div class="ask-body">`
    + `<p>This is what will be copied. Names and folders are swapped for stand-ins like &lt;user&gt;, &lt;Sim 2&gt; and &lt;neighbourhood 1&gt;. Read it through before you share it.</p>`
    + (reportsOn ? "" : `<p>Paste it into a message to whoever is helping you, or, with a GitHub account, into a new issue on <a href="${esc(issuesUrl)}" target="_blank" rel="noopener">the project's issues page</a>. Say what went wrong and what you were doing.</p>`)
    + `<textarea id="helpDetText" readonly aria-label="The details that will be copied" spellcheck="false">Getting the details…</textarea>`
    + `<label class="chk"><input type="checkbox" id="helpDetLog" checked> Include recent log lines</label></div>`
    + `<div class="ask-btns"><button type="button" class="btn" id="helpDetNo">Close</button><button type="button" class="btn" id="helpDetReport"${reportsOn ? "" : " hidden"}>Report it</button><button type="submit" class="btn primary" id="helpDetOk" disabled>Copy</button></div></form>`;
  const ta = $("#helpDetText"), okb = $("#helpDetOk");
  $("#helpDetReport").onclick = () => reportProblem({error: helpDetErr});
  const load = async () => {
    okb.disabled = true; ta.value = "Getting the details…";
    try { ta.value = (await api("/api/helpdetails", {error: helpDetErr, log: $("#helpDetLog").checked})).text; okb.disabled = false; }
    catch (e) { ta.value = couldnt("get the details", e); }
  };
  $("#helpDetLog").onchange = load;
  $("#helpDetNo").onclick = () => d.close();
  d.querySelector("form").onsubmit = async e => {
    e.preventDefault();
    if (okb.disabled) return;
    try { await navigator.clipboard.writeText(ta.value); d.close(); toast("Copied"); }
    catch { ta.focus(); ta.select(); toast("Couldn't copy: the text is selected, so press Ctrl+C.", true, 0, {noDetails: true}); }
  };
  if (!d.open) { helpDetFrom = document.activeElement; d.showModal(); }
  okb.focus();
  await load();
  if (d.open) okb.focus();
}
document.addEventListener("click", e => {
  const b = e.target.closest?.("[data-help-details]");
  if (b) helpDetails(b.dataset.helpDetails);
});
/* (phase 4c) Report a problem and Send this crash: the whole report is shown, the player writes one line (and can add
   more), and only Send sends it, through the tracker to the report service. Until that service is set up, Copy and a
   link to the project's issues page stand in. Nothing is sent without the click. */
async function reportProblem({error = "", crash = null, inst = null} = {}) {
  const d = $("#helpDet");
  const title = crash ? (reportsOn ? "Send this crash" : "Report this crash") : "Report a problem";
  d.innerHTML = `<form><h2 id="helpDetTitle">${title}</h2><div class="ask-body">`
    + `<p>This is ${reportsOn ? "everything that will be sent" : "the whole report"}. Names and folders are swapped for stand-ins like &lt;user&gt;, &lt;Sim 2&gt; and &lt;neighbourhood 1&gt;.</p>`
    + `<label class="ask-field">What went wrong, in a line<input id="repSum" maxlength="300" autocomplete="off" value="${esc(crash ? "The game crashed" : String(error || "").slice(0, 300))}"></label>`
    + `<label class="ask-field">Anything to add (optional)<textarea id="repMore" maxlength="2000" rows="2"></textarea></label>`
    + `<textarea id="helpDetText" class="rep" readonly aria-label="The report" spellcheck="false">Getting the details…</textarea>`
    + `<label class="chk"><input type="checkbox" id="helpDetLog" checked> Include recent log lines</label>`
    + `<p class="hint" id="repSaid" role="status"></p></div>`
    + `<div class="ask-btns"><button type="button" class="btn" id="helpDetNo">Close</button><button type="button" class="btn" id="repCopy" disabled>Copy</button><button type="submit" class="btn primary" id="helpDetOk" disabled>Send</button></div></form>`;
  const ta = $("#helpDetText"), send = $("#helpDetOk"), copy = $("#repCopy"), said = $("#repSaid");
  let rep = null, gen = 0, timer = 0;
  const load = async () => {
    const mine = ++gen;
    send.disabled = copy.disabled = true;
    try {
      const got = await api("/api/report", {action: "preview", summary: $("#repSum").value, details: $("#repMore").value,
        error, log: $("#helpDetLog").checked, ...(inst != null ? {instance: inst} : {}), ...(crash ? {crash} : {})});
      if (mine !== gen) return;
      rep = got.report; ta.value = got.text; copy.disabled = false;
      send.disabled = !got.relay || !rep.summary;
      send.hidden = !got.relay; copy.classList.toggle("primary", !got.relay);   // (8.35) no Send that can't send: Copy leads
      if (!got.relay) said.innerHTML = `Reports can't be sent from the tracker yet. Copy the report and paste it into a new issue on <a href="${esc(got.issues)}" target="_blank" rel="noopener">the project's issues page</a>.`;
      else if (!rep.summary) said.textContent = "Write what went wrong in a line first.";
      else said.textContent = "";
    } catch (e) { if (mine === gen) ta.value = couldnt("get the details", e); }
  };
  const later = () => { clearTimeout(timer); gen++; send.disabled = copy.disabled = true; timer = setTimeout(load, 400); };   // (never sent or copied a step behind)
  $("#repSum").oninput = later; $("#repMore").oninput = later; $("#helpDetLog").onchange = load;
  $("#helpDetNo").onclick = () => d.close();
  copy.onclick = async () => {
    try { await navigator.clipboard.writeText(ta.value); toast("Copied"); }
    catch { ta.focus(); ta.select(); toast("Couldn't copy: the text is selected, so press Ctrl+C.", true, 0, {noDetails: true}); }
  };
  d.querySelector("form").onsubmit = async e => {
    e.preventDefault();
    if (send.disabled || !rep) return;
    send.disabled = true; said.textContent = "Sending…";
    let r;
    try { r = await api("/api/report", {action: "send", report: rep}); }
    catch (err) { said.textContent = couldnt("send the report", err); send.disabled = false; return; }
    if (r.ok) { d.close(); return toast(`Sent. Reference ${r.id}.`, false, 0); }
    said.textContent = `Couldn't send the report: ${r.why.replace(/\.$/, "")}. ${r.later ? "Try again later, or copy the report instead." : r.status === 429 ? "Try again tomorrow." : "Copy the report instead."}`;
    send.disabled = !r.later;
  };
  if (!d.open) { helpDetFrom = document.activeElement; d.showModal(); }
  $("#repSum").focus();
  await load();
}
$("#reportBtn").onclick = () => reportProblem();
document.addEventListener("click", e => {
  const b = e.target.closest?.("[data-report-crash]");
  if (b) reportProblem({crash: b.dataset.reportCrash, inst: ccInst});
});
$("#helpDet").addEventListener("close", () => { const f = helpDetFrom; helpDetFrom = null; if (f?.isConnected) f.focus(); });
window.addEventListener("keydown", e => { if (e.key === "Escape" && $("#helpDet").open) { e.preventDefault(); e.stopPropagation(); $("#helpDet").close(); } }, true);
function ask({title, html, ok, no, danger, input, mustType, blocked, info}) {
  return new Promise(resolve => {
    const d = $("#ask");
    d.innerHTML = `<form><h2 id="askTitle">${esc(title)}</h2><div class="ask-body">${html || ""}</div>`
      + (input ? `<label class="ask-field">${esc(input.label)}<input id="askIn" maxlength="80" autocomplete="off" spellcheck="false" value="${esc(input.value || "")}" placeholder="${esc(input.placeholder || "")}"></label>` : "")
      + `<div class="ask-btns">${info ? "" : `<button type="button" class="btn" id="askNo">${esc(no || "Cancel")}</button>`}<button type="submit" class="btn ${danger ? "danger-fill" : "primary"}" id="askOk">${esc(ok || "Close")}</button></div></form>`;
    const inp = $("#askIn"), okb = $("#askOk");
    const same = (a, b) => a.trim().toLowerCase() === b.trim().toLowerCase();
    const check = () => { okb.disabled = !!blocked || (mustType != null ? !same(inp.value, mustType) : !!inp && !inp.value.trim()); };
    if (inp) inp.oninput = check;
    check();
    let done = false;
    const finish = v => { if (done) return; done = true; d.close(); resolve(v); };
    if ($("#askNo")) $("#askNo").onclick = () => finish(null);   // (an info message has only its OK button)
    d.querySelector("form").onsubmit = e => { e.preventDefault(); if (!okb.disabled) finish(inp ? inp.value.trim() : true); };
    d.oncancel = e => { e.preventDefault(); finish(null); };
    d.showModal();
    if (inp) { inp.focus(); if (mustType == null) inp.select(); } else ($("#askNo") || okb).focus();
  });
}

let verData = null, verTimer = null, verJobTimer = null, verResult = null, verReopen = null, verJobFails = 0, verFollowing = false;
const verOpenBk = new Set(), verSeenHome = new Set();   // which backup lists are open, and which neighbourhoods have been shown
const vSize = n => !n ? "" : n > 1e9 ? (n / 1e9).toFixed(1) + " GB" : Math.max(1, Math.round(n / 1e6)) + " MB";
// (Phase 5, D15) dates on screen, in the PC's own way of writing them, the same in the tracker and Studio
const vDate = t => new Date(t * 1000).toLocaleDateString([], {day: "numeric", month: "short", year: "numeric"});
const dayMonth = t => new Date(t * 1000).toLocaleDateString([], {day: "numeric", month: "short"});
function verMeta(sm, saved = true) {
  return [sm?.households != null ? `${sm.households} household${sm.households === 1 ? "" : "s"}` : "",
          sm?.sims != null ? `${sm.sims} Sim${sm.sims === 1 ? "" : "s"} in them` : "", saved && sm?.saved ? `last saved ${when(sm.saved)}` : ""].filter(Boolean).join(" · ");
}
function verFind(key) {
  for (const h of verData?.hoods || []) {
    if (h.live?.key === key) return {h, v: h.live, live: true};
    if (h.kept?.key === key) return {h, v: {...h.kept, present: false, away: true}, live: false};   // (2366)
    const v = h.stored.find(x => x.key === key || x.id === key);
    if (v) return {h, v, live: false};
  }
  return {};
}

/* (audit of 8.47, item 4) Versions & backups and Tracker's changes before any game folder is known. */
const noGameHtml = () => `<div class="empty"><h2>No game folder yet</h2>The tracker hasn't found your Sims 2 saves. `
  + `<button class="btn link small" type="button" data-set-games>Settings → Game folders</button> lets you add the folder yourself.</div>`;
async function renderVersionsPanel() {
  clearTimeout(verTimer);
  const inst = curLoc ?? instances[0]?.id;
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("archive")}</span><div class="d-title"><h2 id="dName">Versions &amp; backups</h2><p>Every copy of your neighbourhoods, and their backups</p></div>` + closeBtn;
  $("#dActions").innerHTML = "";
  panel.tab ||= "versions";
  setTabs([["backups", "Backups", verData ? verBkCount(verData, panel.home) : 0], ["versions", "Versions"], ["storage", "Storage"], ["settings", "Automatic backups"]]);
  if (inst == null) {   // (audit of 8.47, item 4) no game found yet
    $("#dBody").innerHTML = noGameHtml();
    return;
  }
  if (!verData) $("#dBody").innerHTML = loadingHtml();
  else renderVersionsBody();   // what we had last time at once, then the fresh copy (never the previous window's contents)
  try { verData = await api(`/api/versions?inst=${inst}`); }
  catch (e) {
    if (panel?.kind !== "versions") return;
    const again = () => panel?.kind === "versions" && renderVersionsPanel();
    if (verData) toast(couldnt("refresh your versions", e, ""), true, 0, {action: {label: "Try again", run: again}});   // what's shown stays
    else $("#dBody").innerHTML = errorCard("Couldn't load your versions", e, again);
    return;
  }
  if (panel?.kind !== "versions") return;
  const n = $("#dTabs [data-tab=backups] .count"), c = verBkCount(verData, panel.home && verData.hoods.some(h => h.home === panel.home) ? panel.home : null);
  if (n) n.textContent = c; else if (c) $("#dTabs [data-tab=backups]")?.insertAdjacentHTML("beforeend", ` <span class="count">${c}</span>`);
  renderVersionsBody();
  if (verData.job?.running && !verFollowing) watchVersionJob();   // (opened while one runs, after a reload or from another window)
}
function renderVersionsBody() {
  const a = document.activeElement;
  if (a?.matches?.("input.vname") && $("#dBody").contains(a)) return;   // don't redraw under someone renaming
  const r = verData, job = r.job || {};
  if (panel.home && !r.hoods.some(h => h.home === panel.home)) panel.home = null;
  let html = "";
  if (job.running) html += `<div class="banner" role="status" style="margin:0 0 12px"><div style="flex:1"><b>${esc(job.title)}…</b>`
    + progHtml(job.pct != null ? Number(job.pct) : null, job.message || "Working")
    + `Don't start The Sims 2 until this is done.</div></div>`;
  else if (verResult && verResult.loc === curLoc && Date.now() / 1000 - verResult.at < 300)
    html += `<div class="banner${verResult.ok ? " good" : ""}" role="status" style="margin:0 0 12px">${verResult.ok ? "✓" : "⚠"} <div>${esc(verResult.message)}</div></div>`;
  const keptNote = Object.values(r.last || {}).filter(x => x?.kept && Date.now() / 1000 - x.at < 86400).map(x => x.kept);
  keptNote.forEach(m => { html += `<div class="banner" role="status" style="margin:0 0 12px">${ic("info")} <div><b>An older backup was kept.</b> ${esc(m)}</div></div>`; });
  for (const [key, c] of Object.entries(r.restore_checks || {})) {   // (Phase 7) the weekly backup check
    if (c?.ok !== false) continue;
    const name = hoods.find(h => h.id === key)?.name || "a neighbourhood";
    html += `<div class="banner" role="status" style="margin:0 0 12px" data-restore-bad="${esc(key)}">${ic("warning")} <div><b>A backup of ${esc(name)} didn't open.</b> `
      + `Each week the tracker opens your newest backup in a folder of its own, to make sure Restore could use it. It couldn't open ${esc(String(c.name || "").replace(/\.zip$/i, ""))}: ${esc(c.why || "it seems to be damaged")}. `
      + `Your neighbourhood itself isn't affected. A new backup is made after you next play, or you can back up now.</div></div>`;
  }
  if (r.game && !job.running) html += `<div class="banner" role="status" style="margin:0 0 12px">${ic("info")} <div><b>The Sims 2 is open.</b> You can look around and rename versions. Close the game to switch, restore or store neighbourhoods.</div></div>`;
  const hh = panel.home && r.hoods.find(h => h.home === panel.home);
  if (hh && !verSeenHome.has(hh.home)) { verSeenHome.add(hh.home); if (hh.live?.backups.length) verOpenBk.add(hh.live.key); }
  if (panel.openBk) { verOpenBk.add(panel.openBk); panel.openBk = null; }
  const tab = panel.tab || "versions";
  if (tab === "storage") html += verWhereHtml(r, hh);
  else if (tab === "settings") html += verSettingsHtml(r);
  else if (tab === "backups") html += hh ? verBackupsHtml(hh, r) : verListHtml(r, true);
  else html += hh ? verHoodHtml(hh, r) : verListHtml(r);
  const scroll = $("#dBody").scrollTop;
  keepFocus(() => {   // redrawn every 2 s while a backup runs: the keyboard keeps its place (part 9)
    $("#dBody").innerHTML = html;
    $("#dBody").querySelectorAll("details[data-ver-bk]").forEach(d => {
      d.open = verOpenBk.has(d.dataset.verBk);
      d.addEventListener("toggle", () => d.open ? verOpenBk.add(d.dataset.verBk) : verOpenBk.delete(d.dataset.verBk));
    });
  });
  $("#dBody").scrollTop = scroll;
  if (panel.focus) {
    const card = $("#dBody").querySelector(`.ver-card[data-ver-card="${CSS.escape(panel.focus)}"]`);
    const row = panel.focusBk && card?.querySelector(`li[data-bk-row="${CSS.escape(panel.focusBk)}"]`);
    const el = row || card;
    if (el) { el.scrollIntoView({block: "center"}); el.classList.add("flash"); }
    panel.focus = panel.focusBk = null;
  }
  if (panel.then && !job.running) { const t = panel.then; panel.then = null; setTimeout(() => verAction({dataset: t}), 50); }
  const busyBackup = r.hoods.some(h => h.live?.busy);
  if (busyBackup && !job.running) verTimer = setTimeout(() => { if (panel?.kind === "versions") keepFocus(renderVersionsPanel); }, 2000);
}
const verBkCount = (r, home) => r.hoods.filter(h => !home || h.home === home).reduce((n, h) => n + ((h.live || h.kept)?.backups.length || 0) + h.stored.reduce((m, v) => m + v.backups.length, 0), 0);
function verListHtml(r, forBackups) {
  if (!r.hoods.length) return `<div class="empty"><h2>No neighbourhoods</h2>This game folder has no neighbourhoods yet. Make one in the game and save it, and it shows here.</div>`;
  return `<p class="ver-intro">Choose a neighbourhood to see its ${forBackups ? "backups" : "versions and backups"}.</p>` + (forBackups ? "" : verHowHtml())
    + r.hoods.map(h => {
      const live = hoods.find(x => x.id === h.home);
      const pic = live?.has_image ? `<img class="ver-thumb" src="/api/hood/${encodeURIComponent(h.home)}/image.png?v=${live.stamp}" alt="">` : `<span class="face icon" aria-hidden="true">${ic("home")}</span>`;
      const nBk = ((h.live || h.kept)?.backups.length || 0) + h.stored.reduce((n, v) => n + v.backups.length, 0);
      const bits = [h.live ? `In your game: ${h.live.name}` : "Not in your game right now",
                    h.stored.length ? `${h.stored.length} version${h.stored.length === 1 ? "" : "s"} stored` : "",
                    `${nBk} backup${nBk === 1 ? "" : "s"}`].filter(Boolean);
      const names = h.stored.length ? `<small>Stored: ${esc(h.stored.map(v => v.name).join(", "))}</small>` : "";
      return `<button class="pick-row" data-ver-home="${esc(h.home)}">${pic}<span><b>${esc(h.hood)}</b><small>${esc(bits.join(" · "))}</small>${names}</span><span class="go">Open ›</span></button>`;
    }).join("");
}
/* The difference between the three, in plain words. */
function verHowHtml(h) {
  const nm = h ? esc(h.hood) : "a neighbourhood";
  return `<details class="ver-how-box"><summary>Backups, versions, attached areas and fresh starts: what's the difference?</summary><dl class="ver-how">
    <dt>Backup</dt><dd>A copy to go back to. You can't play it directly: you <b>restore</b> it to go back in time, or make a new version from it.</dd>
    <dt>Version</dt><dd>A whole, separate copy of ${nm}, with its own Sims, notes, history and backups. Your game holds one version at a time; the others wait here until you swap one in.</dd>
    <dt>Attached area</dt><dd>A University, Downtown, shopping district or holiday destination you attached to ${nm} in the game. It's part of ${nm}, not a copy: backups and versions always include it.</dd>
    <dt>Fresh Maxis start</dt><dd>A brand-new copy of ${nm}, as it came with the game. The version you're playing is stored as a version first.</dd>
    <dt>Nothing is lost</dt><dd>Making a backup or a version never changes or deletes anything. A version is only deleted if you choose Delete and type its name.</dd></dl></details>`;
}
/* Why this drive's Recycle Bin won't take so many bytes, or "" when it will: Windows deletes for good instead (802, 920). */
const binWont = n => { const room = verData?.space?.bin_room ?? Infinity; return room === 0 ? "this drive has no Recycle Bin" : n > room ? "it's more than the Recycle Bin takes" : ""; };
/* Where everything is kept on this PC, with buttons to look. */
/* What's using space in the tracker's data folder (every part of it: stage 10), with tidy-ups that use the
   Recycle Bin, or say first that this drive has none (802). A row's last part, when it has one, is its clear button: [what, its words]. */
function spaceHtml(sp) {
  const noBin = sp.bin_room === 0, later = n => noBin ? "Stay until you clear them, as this drive has no Recycle Bin"
    : n > sp.bin_room ? "More than the Recycle Bin takes, so they stay until you clear them" : "Kept for at least 30 days, then go to the Recycle Bin";   // (920; 983: longer if the tracker isn't opened for weeks)
  const rows = [["", "Backups", sp.backups, [sp.kept && `${vSize(sp.kept)} kept because something went missing`, sp.safety && `${vSize(sp.safety)} made before a restore`].filter(Boolean).join(", ")],
    ["", "Versions", sp.versions, ""],
    ["", "Your notes and history", sp.db, sp.damaged ? `plus ${vSize(sp.damaged)} of damaged copies, kept for a look` : ""],
    ["", "Daily copies of them", sp.daily, "How many are kept is in Settings"],
    ["", "Photos and portraits", sp.pictures, noBin ? "" : "Any that nothing uses go to the Recycle Bin after at least 30 days"],
    ["", "Studio's scenes, videos and lots", sp.studio, "Clear videos and pictures in Studio, under Keys and help"],
    ["", "Studio's models", sp.models, "Fetched again if they're needed"],
    ["", "Things you deleted in Studio", sp.removed, later(sp.removed), ["removed", "Clear"]],
    ["", "Copies of made items you undid", sp.undone, later(sp.undone), ["undone", "Clear"]],
    ["", "Custom content set aside", sp.aside, "Empty it in the Downloads check"],
    ["", "Custom content archive and backups", sp.archive, "Delete them in the Downloads check"],
    ["", "Game mods", sp.mods, "TS2 Extender's downloads, and what it replaced"],
    ["", "Files the tracker's window keeps", sp.window, ""],
    ["", "Indexes of your game", sp.working, "Made again when they're needed"],
    ["", "Logs", sp.logs, ""], ["", "Everything else", sp.other, ""],
    ["", "The tracker itself", sp.program, ""],
    ["", "The version before this one", sp.previous, "Kept so you can go back to it, in Settings"]];
  const tidy = [sp.kept_extra > 0 && `<button class="btn small" data-ver-tidy="kept" data-size="${Number(sp.kept_extra)}">Clear older kept backups (${vSize(sp.kept_extra)})</button>`,
    sp.orphans > 0 && `<button class="btn small" data-ver-tidy="orphans" data-size="${Number(sp.orphans)}">Clear backups of neighbourhoods that are gone (${vSize(sp.orphans)})</button>`].filter(Boolean);
  return `<div class="space-list"><h4>What's using space</h4>${rows.filter(r => r[2]).map(([, t, n, note, clear]) =>
      `<div class="row"><span>${t}${note ? `<small>${esc(note)}</small>` : ""}</span>`
      + (clear ? `<button class="btn small" data-ver-tidy="${clear[0]}" data-size="${Number(n)}" aria-label="Clear ${esc(t.toLowerCase())}">${clear[1]}…</button>` : "")
      + `<b>${vSize(n)}</b></div>`).join("")}`
    + (sp.free != null ? `<div class="row"><span>Free on this drive</span><b>${vSize(sp.free)}</b></div>` : "")
    + (tidy.length ? `<div class="tidy">${tidy.join("")}</div><p class="hint">${noBin ? "This drive has no Recycle Bin, so what you clear is deleted for good." : "Tidying moves files to the Recycle Bin, so you can get them back."}</p>` : "") + `</div>`;
}
function verWhereHtml(r, h) {
  const row = (icon, title, path, what, extra = {}) => `<div class="row"><span>${icon} <b>${title}</b><small>${esc(path || "")}</small></span>`
    + `<button class="btn small" data-ver-open="${what}"${extra.home ? ` data-home="${esc(extra.home)}"` : ""}>Open</button></div>`;
  const gh = h?.home || r.hoods.find(x => x.live)?.home;
  return `<div class="ver-where"><h3>Where everything is kept</h3>`
    + (r.game_folder && gh ? row(ic("games"), h ? `${esc(h.hood)} in your game` : "Your game's neighbourhoods", h ? `${r.game_folder}\\${h.folder}` : r.game_folder, "game", {home: gh}) : "")
    + row(ic("copy"), "Versions", r.folder, "versions")
    + row(ic("save"), "Backups", r.backups_folder, "backups")
    + (r.space ? spaceHtml(r.space)
      + (r.space.free != null && r.space.free < 3e9 ? `<div class="banner" role="status" style="margin:8px 0 0">⚠ <div><b>This drive is nearly full.</b> New backups need room: delete backups or versions you don't need, or free up space on the drive.</div></div>` : "") : "")
    + (window.Studio?.share ? `<div class="space-list" id="verStudio"><h4>Studio work</h4><p class="hint">Scenes, photo Sims, videos and the record of made items. A copy (without video files) goes with each daily data copy.</p>`
      + `<div class="tidy"><button class="btn small" data-ver-studio="export" title="One file to move to another PC or keep safe">Export all my Studio work</button>`
      + `<button class="btn small" data-ver-studio="open" title="An export, or something a friend shared">Open a shared file</button></div></div>` : "")
    + `<p class="hint" style="margin:6px 0 2px">Backups, and versions that aren't in your game, are kept in the tracker's data folder, apart from the game, so they stay safe. Leave their files as they are: use this screen to switch, restore or delete.</p></div>`;
}
function verHoodHtml(h, r) {
  const locked = r.job?.running || r.game;
  let html = `<button class="btn link small" data-ver-home="" style="padding:0 0 8px">‹ All neighbourhoods</button>`
    + `<h3 class="ver-title" title="Folder ${esc(h.folder)} in your game's Neighborhoods folder">${esc(h.hood)}</h3>`
    + verHowHtml(h)   // (8.37, item 23) what each one is, before the choices
    + `<h3 class="sec">In your game now</h3>`;
  html += h.live ? verCard(h, h.live, true, locked)
    : `<div class="ver-card gone-card"><b>Nothing in your game right now.</b><p class="hint">${h.maxis
        ? `Get a brand-new ${esc(h.hood)}, as it came with the game, or put a version back below.`
        : h.stored.length ? "Put a version back below to play it again."
        : h.kept?.backups?.length ? "Restore one of its backups, in the Backups tab, to play it again." : "It has no backups or other versions here, so there's nothing to put back."}</p>`
      + (h.maxis ? `<div class="kind-grid">${kindHtml("maxis", `data-ver-act="maxis-fresh" data-home="${esc(h.home)}"`, {why: locked ? (r.game ? CLOSE_FIRST : "Another change is running") : "",
          what: "Copies a brand-new one into your game, as it came with the game.", game: "Your other versions aren't changed", fx: "ok"})}</div>` : "") + `</div>`;
  html += `<h3 class="sec">Stored in the tracker <span class="count">${h.stored.length}</span></h3>`;
  html += h.stored.length ? `<p class="hint ver-stored-note">Waiting safely in the tracker. Choose <b>▶ Switch to…</b> to play one; the version in your game is stored in its place.</p>` + h.stored.map(v => verCard(h, v, false, locked)).join("")
    : `<p class="hint" style="margin-top:0">None yet.${h.live ? ` Choose <b>New version</b> above to make one${h.maxis ? `. <b>Fresh Maxis start</b> also stores the one you're playing here` : ""}.` : ""}</p>`;
  return html;
}
/* The Backups tab: every version's backups, the one in your game first. */
function verBackupsHtml(h, r) {
  const locked = r.job?.running || r.game;
  const list = (h.live ? [[h.live, true]] : []).concat(h.stored.map(v => [v, false]));
  return `<button class="btn link small" data-ver-home="" style="padding:0 0 8px">‹ All neighbourhoods</button><h3 class="ver-title">${esc(h.hood)}</h3>`
    + list.map(([v, live]) => `<div class="ver-card${live ? " live" : ""}" data-ver-card="${esc(v.key)}"><div class="ver-head"><span class="ver-badge">${live ? "▶ In your game" : "Stored"}</span><b>${esc(v.name)}</b>`
      + (live ? `<button class="btn small" style="margin-left:auto" data-ver-act="backup-live" data-key="${esc(v.key)}"${v.busy || r_jobRunning() ? " disabled" : ""}>${v.busy ? "Backing up…" : "Back up now"}</button>` : "") + `</div>`
      + (live && v.busy ? backupProgHtml(v.key, r.backup_progress?.[v.key]) : "")
      + verBkList(h, v, live, locked)
      + `<div class="ver-btns" style="margin-top:6px"><button class="btn link small" data-ver-open="backups" data-key="${esc(v.key)}" title="Show this version's backups folder in File Explorer">Backups folder</button></div></div>`).join("")
    + (h.kept ? `<div class="ver-card" data-ver-card="${esc(h.kept.key)}"><div class="ver-head"><span class="ver-badge">Not in your game</span><b>${esc(h.kept.name)}</b></div>`   // (605)
      + `<p class="hint">Kept from when it was in this game folder. Restore puts it back in your game.</p>`
      + verBkList(h, {...h.kept, present: false, away: true}, false, locked)
      + `<div class="ver-btns" style="margin-top:6px"><button class="btn link small" data-ver-open="backups" data-key="${esc(h.kept.key)}" title="Show these backups in File Explorer">Backups folder</button></div></div>` : "");
}
function verBkList(h, v, live, locked) {
  const turns = v.present === false ? `Puts ${v.name} back as it was then` : `Turns ${v.name} back to then, after backing up how it is now`;
  const dis = locked ? " disabled" : "", canCheck = live && h.home === current;
  return v.backups.length
    ? `<ul class="bk-list">${v.backups.map(b => `<li data-bk-row="${esc(b.name)}"><div class="bk-top"><b>${esc(when(b.made))}</b>${/\(before restoring\)/.test(b.name) ? ` <span class="tag grey" title="Made just before a restore; the newest 3 stay">before a restore</span>` : ""}${/ \(kept\)\.zip$/.test(b.name) ? ` <span class="tag warn" title="Kept because something went missing after it; the newest 3 stay">kept</span>` : ""}`
        + `<span class="hint" style="margin:0 0 0 auto">${vSize(b.size)}</span></div><div class="bk-acts">`
        + `<button class="btn small" data-ver-act="restore" data-key="${esc(v.key)}" data-backup="${esc(b.name)}"${dis} title="${esc(turns)}">Restore…</button>`
        + (canCheck ? `<button class="btn small" data-ver-check="${esc(b.name)}" title="See whether anything in this backup is missing now">Check</button>` : "")
        + `<details class="menu bk-more"><summary class="btn small" aria-label="More for the backup from ${esc(when(b.made))}" title="More">⋯</summary><div class="menu-panel">`
        + `<button type="button" class="menu-item" data-ver-act="frombk" data-key="${esc(v.key)}" data-backup="${esc(b.name)}"${r_jobRunning() ? " disabled" : ""}>New version from this…<small>${v.present === false ? "Kept in the tracker, ready to switch to" : `${esc(v.name)} isn't changed`}</small></button>`
        + `<button type="button" class="menu-item danger" data-ver-act="delbk" data-key="${esc(v.key)}" data-backup="${esc(b.name)}"${r_jobRunning() ? " disabled" : ""}>Delete this backup<small>${binWont(b.size) ? "Deleted for good" : "It goes to the Recycle Bin"}</small></button></div></details></div></li>`).join("")}</ul>`
      + (canCheck ? `<div id="bkCheck">${verChecked?.hood === current ? verChecked.html : ""}</div>` : "")
    : `<p class="hint" style="margin:4px 0 0">No backups of this version yet.${live ? " Back up now, or turn on automatic backups in the Automatic backups tab." : ""}</p>`;
}
let verRenamed = null;   // {key, at}: "Saved" next to a name just changed
let verChecked = null;   // {hood, html}: a backup Check's answer, kept when the Versions panel redraws itself
function verCard(h, v, live, locked) {
  const dis = locked ? " disabled" : "";
  const meta = live ? verMeta(v.summary) : [verMeta(v.summary, false), vSize(v.size)].filter(Boolean).join(" · ");
  const canCheck = live && h.home === current;
  const why = k => k === "backup" ? (v.busy ? "A backup is being made" : r_jobRunning() ? "Another change is running" : "")
    : kindWhy(k, {live: true, maxis: h.maxis, busy: r_jobRunning()}) || (verData?.game ? CLOSE_FIRST : "");
  const btns = live
    ? `<div class="kind-q" style="flex-basis:100%">What would you like to do with it?</div><div class="kind-grid" style="flex-basis:100%">`
      + ["backup", "version", "maxis", "restore"].map(k => kindHtml(k, `data-ver-act="${{backup: "backup-live", version: "newver", maxis: "maxis", restore: "goback"}[k]}" data-key="${esc(v.key)}"`,
          {why: k === "restore" ? (v.backups?.length ? "" : "No backups yet") : why(k), name: k === "backup" && v.busy ? "Backing up…" : null})).join("") + `</div>`
      + (v.busy ? backupProgHtml(v.key, verData?.backup_progress?.[v.key]) : "")
    : `<button class="btn small primary" data-ver-act="switch" data-key="${esc(v.key)}"${dis || (v.present ? "" : " disabled")} title="Play this version; the one there now is stored first">▶ Switch to…</button>`
      + `<button class="btn small" data-ver-act="backup-stored" data-key="${esc(v.key)}"${dis || (v.present ? "" : " disabled")} title="Backs up this version. Nothing is changed.">Back up</button>`
      + `<span class="spacer" style="flex:1"></span><details class="menu bk-more"><summary class="btn small" aria-label="More for ${esc(v.name)}" title="More">⋯</summary><div class="menu-panel">`
      + `<button type="button" class="menu-item danger" data-ver-act="delete" data-key="${esc(v.key)}"${r_jobRunning() ? " disabled" : ""}>Delete this version…<small>You'll be asked to type its name</small></button></div></details>`;
  return `<div class="ver-card${live ? " live" : ""}" data-ver-card="${esc(v.key)}">
    <div class="ver-head"><span class="ver-badge">${live ? "▶ In your game" : "Stored"}</span>
      <label class="sr" for="vn-${esc(v.key)}">Name of this version</label><input class="vname" id="vn-${esc(v.key)}" value="${esc(v.name)}" maxlength="80" data-ver-rename="${esc(v.key)}" title="Click to rename this version"><span class="ic-slot ver-pen" aria-hidden="true">${ic("edit")}</span>${verRenamed?.key === v.key && Date.now() - verRenamed.at < 6000 ? `<small class="ver-saved" role="status">Renamed</small>` : ""}</div>
    <div class="ver-meta">${esc(meta)}${!live && v.made_from ? `<br>${esc(v.made_from)}` : ""}</div>
    ${!live && !v.present ? `<p class="hint" style="color:var(--danger)">⚠ This version's folder is missing from the tracker's Neighborhood Versions folder.${v.backups.length ? " Restore one of its backups to bring it back, under See backups." : ""}</p>` : ""}
    <div class="ver-btns">${btns}</div>
    ${v.history?.length ? `<details class="ver-bk" data-ver-bk="hist~${esc(v.key)}"><summary>History of this version <span class="count">${v.history.length}</span></summary>`
      + `<ul class="ver-hist">${v.history.map(e => `<li>${esc(e.text)}<small>${esc(when(e.at))}</small></li>`).join("")}</ul></details>` : ""}
    <div class="ver-btns ver-foot"><small class="hint">${v.backups.length ? `${v.backups.length} backup${v.backups.length === 1 ? "" : "s"}, newest ${esc(when(v.backups[0].made))}` : "No backups yet"}</small>
      <button class="btn link small" data-ver-tab="backups">See backups</button>${v.present !== false ? `<button class="btn link small" data-ver-open="version" data-key="${esc(v.key)}" title="Show this version's neighbourhood folder in File Explorer">Version's files</button>` : ""}</div></div>`;
}
const r_jobRunning = () => !!verData?.job?.running;
function verSettingsHtml(r) {
  const last = Object.values(r.last || {}).filter(x => x && Date.now() / 1000 - x.at < 3600 && (!x.ok || x.copy_error)).pop();
  return `<div class="ver-settings"><h3 class="sec" style="margin-top:0">Automatic backups</h3>
    <label style="display:flex;gap:8px;align-items:center;margin-top:8px"><input type="checkbox" id="bkAuto" ${r.auto ? "checked" : ""}> Back up automatically after you play</label>
    <p class="hint" style="margin:2px 0 10px 26px">Once the game is closed, for every neighbourhood you saved or that has no backup yet.</p>
    <label style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px">Backups to keep for each version: <select id="bkKeep" class="bk-keep">${[["auto", "the newest 3 and one a week for a month"], [1, "only the newest"], [2, "the newest 2"], [3, "the newest 3"], [5, "the newest 5"], [10, "the newest 10"]].map(([v, t]) => `<option value="${v}" ${v === r.keep ? "selected" : ""}>${t}</option>`).join("")}</select></label>
    <p class="hint" style="margin:-6px 0 10px">The usual choice lets you go back weeks if a problem isn't spotted straight away. Older backups go to the Recycle Bin.</p>
    <div class="bk-copy"><span>Second copy: <b>${r.copy_dir ? "on" : "off"}</b></span>
    <button class="btn small" id="bkCopyPick">${r.copy_dir ? "Change folder…" : "Choose a folder…"}</button>${r.copy_dir ? `<button class="btn link small danger" id="bkCopyOff">Stop copying</button>` : ""}</div>
    ${r.copy_dir ? `<p class="hint" style="margin:2px 0 0;overflow-wrap:anywhere">${esc(r.copy_dir)}</p>` : ""}
    <p class="hint" style="margin:2px 0 10px">Also keeps each new backup on another drive, a USB stick or OneDrive, in case this PC's drive ever fails. Two PCs can share the folder: each clears out only its own.</p>
    ${last ? `<p class="hint" style="color:var(--danger)">⚠ ${esc(last.copy_error || couldnt("back up", last.message))}</p>` : ""}
    <p class="hint" style="margin-bottom:0">Only the oldest automatic backups, and ones you made with <b>Back up</b>, are cleared out. Versions are never removed by themselves. Of the backups made before a restore, and the ones kept because something went missing, the newest 3 of each stay and older ones go to the Recycle Bin.</p>
    <p class="hint">The tracker's own daily data copies are in <button class="btn link small" data-open-settings style="padding:0">Settings → Your data</button>.</p></div>`;
}

/* Start a change and follow it until it's done. */
const VER_DOING = {maxis: "make a fresh Maxis start", backup: "back up", switch: "switch to it", delete: "delete it", restore: "restore the backup", from_backup: "make a version from the backup"};
/* After Back up now: follow the backup until it's done, then say "Backed up" or "Couldn't back up …" (the server
   keeps the last result for each neighbourhood). */
const backupWatched = new Set();
/* (1672) The keyboard was on Back up now, which goes while the backup is made: it waits on the backup's bar, and is on the
   button again after, unless it's been moved meanwhile. */
let backupKey = false;
const BACKUP_BTN = '[data-ver-act="backup-live"], [data-today="backup"], [data-h-backup], [data-today-start="backup"]';
/* (1672, 2400) Every Back up now in sight for this neighbourhood says it's being done as it's pressed: the tracker takes a second or two
   to answer. What comes back is called with true once the backup's started (each has its bar in its place, or beside it in the
   Save check), or with false to put the words back. */
function backupSaid(hood) {
  const on = [...document.querySelectorAll(BACKUP_BTN)].filter(b => (b.dataset.key || current) === hood && b.getClientRects().length && !b.disabled && !b.getAttribute("aria-disabled"))
    .map(b => { const words = b.querySelector("b") || b, was = words.textContent; words.textContent = "Backing up…"; b.setAttribute("aria-disabled", "true"); return {b, words, was}; });
  return started => {
    for (const {b, words, was} of on.filter(x => x.b.isConnected)) {
      if (started && b.dataset.today) { b.outerHTML = backupProgHtml(hood, 0); continue; }
      if (started && b.matches("[data-h-backup]")) { b.disabled = true; if (!$("#dActions [data-backup-prog]")) $("#dActions").insertAdjacentHTML("beforeend", backupProgHtml(hood, 0)); }
      if (!started || !b.dataset.verAct) { words.textContent = was; b.removeAttribute("aria-disabled"); }
    }
  };
}
function backupKeys(done) {
  const on = document.activeElement, lost = !on || on === document.body || on.disabled;   // (a button just greyed still counts as having the keyboard for a moment)
  if (backupKey && !lost && !on.matches("[data-backup-prog]")) backupKey = on.matches(BACKUP_BTN);
  if (!backupKey) return;
  const seen = sel => [...document.querySelectorAll(sel)].find(x => x.getClientRects().length && !x.disabled);
  if (done || lost) { const at = !done && seen("[data-backup-prog]") || seen(BACKUP_BTN) || (done ? $("#dName") : null); if (at && at !== on) { if (!at.matches("button")) at.tabIndex = -1; at.focus({preventScroll: true}); } }
  if (done) backupKey = false;
}
/* (Part 8, P12) A backup's bar: how much of the neighbourhood is in the zip so far (savebackup.percent), redrawn by
   watchBackup wherever it shows (a version card, the Save check, Today). */
function backupProgHtml(hood, pct) {
  setTimeout(() => watchBackup(hood));   // one watcher per neighbourhood, so an automatic backup's bar moves too
  return `<div class="backup-prog" data-backup-prog="${esc(hood)}">${progHtml(pct ?? null, "Backing up. Your game isn't changed")}</div>`;
}
function backupProgress(hood, pct) {
  for (const el of document.querySelectorAll(`[data-backup-prog="${CSS.escape(hood)}"]`)) el.innerHTML = progHtml(pct ?? null, "Backing up. Your game isn't changed");
}
async function watchBackup(hood) {
  if (!hood || backupWatched.has(hood)) return;
  backupWatched.add(hood);
  const since = Date.now() / 1000 - 5, name = hoods.find(h => h.id === hood)?.name || "the neighbourhood";
  try {
    for (let i = 0; i < 720; i++) {   // up to about 12 minutes
      await new Promise(r => setTimeout(r, 1000));
      let r;
      try { r = await api(`/api/hood/${encodeURIComponent(hood)}/backups`); } catch { continue; }
      if (r.busy) { backupProgress(hood, r.progress); backupKeys(); continue; }
      document.querySelectorAll(`[data-backup-prog="${CSS.escape(hood)}"]`).forEach(el => el.remove());
      if (panel?.kind === "health" && current === hood) $("#dActions [data-h-backup]")?.removeAttribute("disabled");
      const last = r.last;
      if (!last || last.at < since) { if (i < 4) continue; if (panel?.kind === "today" && current === hood) await todayExtras(); return backupKeys(true); }
      if (!last.ok) toast(couldnt(`back up ${name}`, last.message), true);
      else if (last.copy_error) toast(last.copy_error, true);
      else toast(`Backed up ${name}${last.kept ? `. ${last.kept}` : ""}`, false, last.kept ? 12000 : 0);
      if (panel?.kind === "versions") await renderVersionsPanel();
      if (panel?.kind === "today" && current === hood) await todayExtras();
      return backupKeys(true);
    }
  } finally { backupWatched.delete(hood); }
}
async function verRun(body) {
  try {
    const r = await api("/api/versions", body);
    if (r.started) { verResult = null; verReopen = {kind: "versions", home: panel?.home ?? (body.home || verFind(body.key || "").h?.home || null)}; watchVersionJob(); }
    return r;
  } catch (e) { toast(couldnt(VER_DOING[body.action] || "do that", e), true); return null; }
}
async function watchVersionJob() {
  clearTimeout(verJobTimer);
  verFollowing = true;
  let r;
  try { r = await api(`/api/versions?inst=${curLoc}`); verJobFails = 0; }
  catch {   // the tracker is busy or restarting: keep asking for a while, then stop
    if (++verJobFails < 60) verJobTimer = setTimeout(watchVersionJob, 1500);
    else { verJobFails = 0; verFollowing = false; toast("⚠ The tracker stopped answering. Open Versions & backups again to see how the change went.", true, 9000); }
    return;
  }
  if (panel?.kind === "versions") { verData = r; renderVersionsBody(); }
  if (r.job?.running) { verJobTimer = setTimeout(watchVersionJob, 800); return; }
  verFollowing = false;
  // A tracker that restarted has no record of the job: the Versions screen shows how things stand.
  verResult = r.job?.message ? {...r.job, loc: curLoc} : null;   // (512) said in that game folder only
  if (verResult) toast((verResult.ok ? "✓ " : "⚠ ") + verResult.message, !verResult.ok);
  // The neighbourhood strip and table follow the change (the one shown may have left the game).
  try {
    const res = await api("/api/hoods");
    hoods = res.hoods; storedOnly = res.stored_only || []; cantRead = res.unreadable || [];
    if (!hoods.some(h => h.id === current)) await loadHoods();
    else { renderHoods(); stamp = null; await refresh(true); }
  } catch { /* the next refresh catches up */ }
  // Showing another neighbourhood closes panels; bring this screen back if it was open.
  if (verReopen && !panel) openPanel(verReopen);
  else if (panel?.kind === "versions") renderVersionsPanel();
  verReopen = null;
}

/* "Needs about 210 MB · 419.5 GB free". `need` is a rough size in bytes. Returns {html, blocked}. */
function spaceCheck(need) {
  const free = verData?.space?.free, reserve = diskSpace?.reserve || 1e9;
  if (free == null || !need) return {html: "", blocked: ""};
  const blocked = free - need * 1.1 < reserve
    ? `There isn't enough free space: this needs about ${gbTxt(need)} and the drive has ${gbTxt(free)} free. The tracker always leaves at least ${gbTxt(reserve)} free so The Sims 2 can save safely.` : "";
  const tight = !blocked && free - need < 3e9;
  return {blocked, html: `<p class="space-need${blocked || tight ? " bad" : ""}">Needs about ${gbTxt(need)} · ${gbTxt(free)} free on this drive${tight ? ". That will leave the drive nearly full." : "."}</p>`
    + (blocked ? `<p class="warnbox">⚠ ${blocked}</p>` : "")};
}
async function refreshHoodCounts() {
  try { const res = await api("/api/hoods"); hoods = res.hoods; storedOnly = res.stored_only || []; cantRead = res.unreadable || []; renderHoods(); } catch { /* the next poll catches up */ }
}
async function verAction(btn) {
  if (btn.dataset.verAct === "maxis-fresh") return hoodFresh(btn.dataset.home);
  if (btn.dataset.verAct === "goback") {   // (8.37, item 23) the Backups tab, at the newest backup
    const f = verFind(btn.dataset.key), newest = (f.v?.backups || []).slice().sort((a, b) => (b.made || 0) - (a.made || 0))[0];
    panel.tab = "backups"; panel.openBk = btn.dataset.key; panel.focus = btn.dataset.key; panel.focusBk = newest?.name || null;
    return renderPanel();
  }
  const act = btn.dataset.verAct, key = btn.dataset.key, {h, v, live} = verFind(key);
  const hoodName = h ? esc(h.hood) : "this neighbourhood";
  // (a backup needs only the neighbourhood: Today's Back up now and Ctrl+B come here before Versions has read its list,
  // and did nothing at all; audit 20 Dec)
  if (!v && act !== "backup-live") return;
  const today = vDate(Date.now() / 1000);
  if (act === "backup-live") {
    backupKey = !!document.activeElement?.matches(BACKUP_BTN);
    if (btn.matches?.("[aria-disabled]")) return;   // (pressed already)
    const said = backupSaid(key);
    try {
      let r = await api(`/api/backup/${encodeURIComponent(key)}`, {});
      if (r.game && await sure("Back up while the game is open?", "A backup is safest with the game closed, or at least not while it's saving.", "Back up anyway"))
        r = await api(`/api/backup/${encodeURIComponent(key)}`, {anyway: true});
      said(!!r.started);
      if (r.started) {   // the bar says it where one is drawn; a message only where none is (it covered the bar's words: review of 8617a8e)
        watchBackup(key);
        setTimeout(() => { if (![...document.querySelectorAll("[data-backup-prog]")].some(b => b.dataset.backupProg === key && b.getClientRects().length)) toast("Backing up. Your game isn't changed, and you can keep using the tracker"); }, 400);
      }
      if (r.busy) toast("A backup is already being made");
      if (panel?.kind === "versions") await renderVersionsPanel();
      backupKeys(!r.started && !r.busy);
    } catch (e) { said(false); toast(couldnt("back up", e), true); if (panel?.kind === "versions") keepFocus(renderVersionsPanel); }
    return;
  }
  if (act === "backup-stored") return verRun({action: "backup", key});
  if (act === "newver") {
    const safety = n => /\(before restoring\)/.test(n) ? " · made before a restore" : "";
    const opt = (val, title, sub, on) => `<label class="ask-opt"><input type="radio" name="nvFrom" value="${esc(val)}"${on ? " checked" : ""}><span><b>${esc(title)}</b><small>${esc(sub)}</small></span></label>`;
    const sp = spaceCheck(v.size || 0);
    const done = ask({title: `New version of ${h.hood}`, ok: "Make the new version", blocked: sp.blocked,
      html: `<p>A second, separate copy of ${hoodName} that you can switch to and play whenever you like. It gets its own notes, history and backups.</p>
             <p class="safe-note">✓ <b>${esc(v.name)}</b> isn't changed or deleted, and stays in your game. Nothing is swapped.</p>
             <div class="ask-label">Make it from:</div><div class="ask-list">`
        + opt("", "Your game, as it is now", `${v.name}${verMeta(v.summary) ? " · " + verMeta(v.summary) : ""}`, true)
        + v.backups.map(b => opt(b.name, `The backup from ${when(b.made)}`, `${vSize(b.size)}${safety(b.name)}`)).join("") + `</div>` + sp.html,
      input: {label: "Name for the new version", value: `${h.hood} (${today})`}});
    $("#ask").querySelectorAll('input[name="nvFrom"]').forEach(r => r.onchange = () => {
      const b = v.backups.find(x => x.name === r.value);
      $("#askIn").value = b ? `${h.hood} (backup ${vDate(b.made)})` : `${h.hood} (${today})`;
    });
    const name = await done;
    if (!name) return;
    const from = $("#ask").querySelector('input[name="nvFrom"]:checked')?.value || "";
    verRun(from ? {action: "from_backup", key, backup: from, name} : {action: "copy", home: key, name});
    return;
  }
  if (act === "maxis") {
    const name = await ask({title: `Fresh Maxis start for ${h.hood}`, ok: "Store mine and start fresh",
      html: `<p>This gives you a brand-new ${hoodName}, exactly as it came with the game. What happens:</p>
             <ol style="margin:0 0 10px;padding-left:20px"><li><b>${esc(v.name)}</b> is taken out of your game and stored here as a version, with its notes, history and backups. <b>It isn't deleted.</b></li>
             <li>A brand-new ${hoodName} is copied into your game from the game's own original files.</li>
             <li>To go back, choose <b>▶ Switch to…</b> on the version you stored.</li></ol>
             <p class="warnbox" style="margin-bottom:0">This swaps the neighbourhood in your game. If you only want a backup, cancel and choose Back up; to keep a copy alongside, choose New version.</p>`,
      input: {label: "Name for the version being stored", value: v.name === h.hood ? `${v.name} (my game, ${today})` : v.name}});
    if (name) verRun({action: "maxis", home: key, store_as: name});
    return;
  }
  if (act === "switch") {
    const cur = h.live;
    const name = await ask({title: `Switch to “${v.name}”?`, ok: "Switch to it",
      html: `<p><b>${esc(v.name)}</b> goes into your game as ${hoodName}.</p>`
        + (cur ? `<p class="safe-note">✓ The version there now, <b>${esc(cur.name)}</b>, isn't deleted. It's stored in the tracker first, with its notes, history and backups, so you can swap back any time.</p>` : ""),
      input: cur ? {label: "Name for the version being stored", value: cur.name === h.hood ? `${cur.name} (stored ${today})` : cur.name} : null});
    if (name) verRun({action: "switch", id: v.id, store_as: typeof name === "string" ? name : null});
    return;
  }
  if (act === "delete") {
    const gone = binWont((v.size || 0) + v.backups.reduce((n, b) => n + b.size, 0));
    const ok = await ask({title: `Delete “${v.name}”?`, ok: "Delete", danger: true,
      html: `<p class="warnbox">This deletes the version <b>${esc(v.name)}</b> of ${hoodName}${v.backups.length ? `, its ${v.backups.length} backup${v.backups.length === 1 ? "" : "s"},` : ""} and its notes and history in the tracker. The files ${gone ? `are deleted for good, as ${gone}` : "go to the Recycle Bin"}.</p>
             <p>To be sure, type the name of this neighbourhood version: <b>${esc(v.name)}</b></p>`,
      input: {label: "Name", value: "", placeholder: v.name}, mustType: v.name});
    if (ok) verRun({action: "delete", id: v.id, confirm: ok});
    return;
  }
  const b = v.backups.find(x => x.name === btn.dataset.backup);
  if (!b) return;
  if (act === "restore") {
    const sp = spaceCheck((v.size || 0) * 0.7 + b.size * 2.5);
    if (v.present === false) {   // (2366) its folder has gone: nothing to replace
      if (await ask({title: "Put this neighbourhood back?", ok: "Restore the backup", blocked: sp.blocked,
        html: `<p><b>${esc(v.name)}</b> goes back ${v.away ? "in your game" : "among the stored versions"} as it was in the backup from <b>${esc(when(b.made))}</b>. Nothing that's there now is changed, and the backup is kept.</p>` + sp.html}))
        verRun({action: "restore", key, backup: b.name});
      return;
    }
    const ok = await ask({title: "Restore this backup?", ok: "Restore the backup", danger: true, blocked: sp.blocked,
      html: `<p class="warnbox">⚠ This replaces <b>${esc(v.name)}</b>${live ? " in your game" : ""} with the backup from <b>${esc(when(b.made))}</b>. Anything played in this version since then will be gone from it.</p>
             <p>To be safe, the tracker first makes a backup of how it is now, so you can change your mind. If you'd rather keep both, cancel and choose <b>New version from this…</b> instead.</p>` + sp.html});
    if (ok) verRun({action: "restore", key, backup: b.name});
    return;
  }
  if (act === "delbk") {
    const only = v.backups.length === 1, gone = binWont(b.size);
    const ok = await ask({title: "Delete this backup?", ok: "Delete the backup", danger: true,
      html: `<p>The backup of <b>${esc(v.name)}</b> from <b>${esc(when(b.made))}</b> ${gone ? `is deleted for good, as ${gone}` : "goes to the Recycle Bin"}. Nothing in your game or in any version is changed.</p>`
        + (only ? `<p class="warnbox">⚠ It's the only backup of ${esc(v.name)}. Without it, there's nothing to go back to if something goes wrong.</p>` : "")});
    if (!ok) return;
    try { const r = await api("/api/versions", {action: "delete_backup", key, backup: b.name, for_good: !!gone}); toast(r.gone ? "Backup deleted" : "Backup moved to the Recycle Bin"); renderVersionsPanel(); refreshHoodCounts(); }
    catch (e) { toast(couldnt("delete the backup", e), true); }
    return;
  }
  if (act === "frombk") {
    const sp = spaceCheck(b.size * 2.5);
    const name = await ask({title: "New version from this backup", ok: "Make the new version", blocked: sp.blocked,
      html: `<p>The backup from <b>${esc(when(b.made))}</b> becomes a second, separate version of ${hoodName} that you can switch to and play, with the notes and history from up to then.</p>
             <p class="safe-note">✓ ${v.present === false ? "" : `<b>${esc(v.name)}</b> isn't changed or deleted${live ? ", and stays in your game" : ""}. `}The backup is kept${v.present === false ? "" : " too"}.</p>` + spaceCheck(b.size * 2.5).html,
      input: {label: "Name for the new version", value: `${h.hood} (backup ${vDate(b.made)})`}});
    if (name) verRun({action: "from_backup", key, backup: b.name, name});
  }
}

$("#dBody").addEventListener("click", async e => {
  if (panel?.kind !== "versions") return;
  const vt = e.target.closest("[data-ver-tab]");
  if (vt) { panel.tab = vt.dataset.verTab; return renderPanel(); }
  e.target.closest("details.bk-more")?.removeAttribute("open");
  const home = e.target.closest("[data-ver-home]");
  if (home) { panel.home = home.dataset.verHome || null; $("#dBody").scrollTop = 0; return renderVersionsBody(); }
  const btn = e.target.closest("[data-ver-act]");
  if (btn && !btn.disabled) return verAction(btn);
  const td = e.target.closest("[data-ver-tidy]");
  if (td) {
    const size = vSize(+td.dataset.size), what = td.dataset.verTidy, room = verData?.space?.bin_room ?? Infinity, most = verData?.space?.most?.[what] ?? 0;
    // (802) Windows deletes for good what its Recycle Bin can't take, so that's said first (the older backups go one by one)
    const gone = room === 0 ? "this drive has no Recycle Bin" : (what === "removed" || what === "undone") && +td.dataset.size > room ? "it's more than the Recycle Bin takes" : "";
    const some = !gone && most > room;   // (951: these go one by one, so only one bigger than the Bin is deleted)
    const go = gone ? `are deleted for good, as ${gone}` : some ? `go to the Recycle Bin, except any bigger than it takes (the biggest is ${vSize(most)}), which are deleted for good` : "go to the Recycle Bin";
    const [title, text, one] = {
      kept: ["Clear older kept backups", `For each neighbourhood, the newest backup kept because something went missing stays. Older ones (${size}) ${go}.`, "backup"],
      orphans: ["Clear backups of neighbourhoods that are gone", `These backups belong to neighbourhoods the tracker no longer has (${size}). They ${go}.`, "backup"],
      removed: ["Clear what you deleted in Studio", `Scenes, lots, drafts and videos you deleted in Studio (${size}) ${go}. Undo in Studio can't bring them back after that.`, "thing"],
      undone: ["Clear copies of made items you undid", `The kept copies of made items you took out of the game (${size}) ${go}. Put it back, in Tracker's changes, won't work for them after that.`, "copy"]}[what];
    if (!await ask({title, ok: gone ? "Delete for good" : some ? "Clear them" : "Move to the Recycle Bin", danger: !!(gone || some), html: `<p>${text}</p>`})) return;
    try {
      const res = await api("/api/versions", {action: "tidy", what, for_good: !!(gone || some)});
      if (what === "removed") dispatchEvent(new Event("studio-removed-cleared"));
      toast(res.error || `${res.moved} ${res.moved === 1 ? one : one === "copy" ? "copies" : one + "s"} ${gone ? "deleted" : some ? "cleared" : "moved to the Recycle Bin"}`, !!res.error); renderVersionsPanel();
    }
    catch (err) { toast(couldnt("tidy up", err), true); }
    return;
  }
  const stu = e.target.closest("[data-ver-studio]");   // (phase 4.4)
  if (stu) return stu.dataset.verStudio === "export" ? window.Studio?.share("all") : window.Studio?.openShared();
  const op = e.target.closest("[data-ver-open]");
  if (op) return api("/api/versions", {action: "open", what: op.dataset.verOpen, key: op.dataset.key || "", home: op.dataset.home || ""}).catch(err => toast(couldnt("open the folder", err), true));
  const chk = e.target.closest("[data-ver-check]");
  if (chk) {
    const hood = current, name = chk.dataset.verCheck, made = verFind(current).v?.backups.find(x => x.name === name)?.made;
    const show = html => { verChecked = {hood, html}; if (current === hood && $("#bkCheck")) $("#bkCheck").innerHTML = html; };
    show(progHtml(null, `Reading the backup from ${when(made)} and comparing it with your save`));
    try { show(backupCheckHtml(await api(`/api/backup/${encodeURIComponent(hood)}`, {compare: name}), made)); }
    catch (err) { show(errorCard("Couldn't check the backup", err, () => document.querySelector(`[data-ver-check="${CSS.escape(name)}"]`)?.click(), true)); }
  }
});
$("#dBody").addEventListener("change", async e => {
  if (panel?.kind !== "versions") return;
  const t = e.target;
  if (t.matches("input[data-ver-rename]")) {
    const name = t.value.trim();
    if (!name) { t.value = verFind(t.dataset.verRename).v?.name || ""; return toast("A version needs a name", true); }
    try { await api("/api/versions", {action: "rename", key: t.dataset.verRename, name}); verRenamed = {key: t.dataset.verRename, at: Date.now()}; const res = await api("/api/hoods"); hoods = res.hoods; storedOnly = res.stored_only || []; cantRead = res.unreadable || []; renderHoods(); renderVersionsPanel(); }
    catch (err) { t.value = verFind(t.dataset.verRename).v?.name || t.defaultValue; toast(couldnt("rename it", err), true); }   // the old name back
  } else if (t.id === "bkAuto") {
    api("/api/backup-settings", {auto: t.checked}).then(() => toast(t.checked ? "Automatic backups on" : "Automatic backups off")).catch(err => toast(couldnt("save", err), true));
  } else if (t.id === "bkKeep") {
    api("/api/backup-settings", {keep: t.value === "auto" ? "auto" : +t.value}).then(() => { toast("Saved"); renderVersionsPanel(); }).catch(err => toast(couldnt("save", err), true));
  }
});
$("#dBody").addEventListener("keydown", e => { if (panel?.kind === "versions" && e.key === "Enter" && e.target.matches("input[data-ver-rename]")) e.target.blur(); });
window.addEventListener("keydown", e => {   // (8.35) Esc while renaming puts the old name back (before Esc closes the panel)
  const t = e.target;
  if (e.key !== "Escape" || panel?.kind !== "versions" || !t.matches?.("#dBody input[data-ver-rename]")) return;
  e.preventDefault(); e.stopPropagation();
  t.value = t.defaultValue; t.blur();
}, true);
$("#dBody").addEventListener("click", async e => {
  if (panel?.kind !== "versions") return;
  if (e.target.closest("#bkCopyPick")) {
    try { const r = await api("/api/backup-settings", {copy_dir: "pick"}); if (r.ok) toast("New backups will also be copied there"); renderVersionsPanel(); }
    catch (err) { toast(couldnt("save the folder", err), true); }
  } else if (e.target.closest("#bkCopyOff")) {
    sure("Stop copying backups?", "New backups stay only in the tracker's own folder. Copies already made are kept.", "Stop copying").then(yes => yes && api("/api/backup-settings", {copy_dir: null}).then(() => { toast("Stopped copying backups"); renderVersionsPanel(); }).catch(err => toast(couldnt("save", err), true)));
  }
});
$("#verBtn").onclick = () => openPanel({kind: "versions", home: current, tab: "backups"});   // (E24) the common job first
/* Tracker's changes (phase 3.1): one list, newest first, of what the tracker changed in a game's folders, read
   from each part's own record. Each line's Undo is that part's own (Downloads' open set is undone as a whole). */
$("#chgBtn").onclick = () => openPanel({kind: "changes"});
const CHG_SRC = {downloads: "Downloads check", extender: "TS2 Extender", livelink: "Live link", studio: "Studio", versions: "Versions & backups"};
function chgHood(inst) { return (hoods.find(h => h.id === current && h.instance === inst) || hoods.find(h => h.instance === inst))?.id || ""; }
function chgRow(c, i) {
  const u = c.undo, at = esc(when(c.at));
  let btn = "";
  if (c.undone && c.put_back) btn = `<span class="hint">Undone</span> <button class="btn small" type="button" data-chg-back="${i}" title="Saves the kept copy into the game again, checked">Put it back</button>`;   // (8.37, item 27)
  else if (c.undone) btn = `<span class="hint">Undone</span>`;
  else if (u?.needs_studio) btn = `<span class="hint">Switch Studio on to undo it</span>`;
  else if (u?.kind === "versions") btn = `<button class="btn small" type="button" data-chg-versions="${esc(u.hood)}">Open Versions &amp; backups</button>`;
  else if (u) btn = `<button class="btn small" type="button" data-chg-undo="${i}">Undo</button>`;
  return `<li class="chg-row${c.undone ? " chg-undone" : ""}"><div class="chg-what"><b>${esc(c.what)}</b><span class="hint">${esc([CHG_SRC[c.source] || "", c.detail].filter(Boolean).join(" · "))}</span></div>`
    + `<span class="chg-at">${at}</span><span class="chg-do">${btn}</span></li>`;
}
async function renderChangesPanel() {
  const games = instances.filter(i => !i.hidden);
  const inst = panel.inst ?? hoods.find(h => h.id === current)?.instance ?? games[0]?.id;
  panel.inst = inst;
  const game = instances.find(i => i.id === inst);
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("history")}</span><div class="d-title"><h2 id="dName">Tracker's changes</h2><p>${esc(game?.label || game?.path || "")}</p></div>` + closeBtn;
  $("#dActions").innerHTML = games.length > 1 ? `<select id="chgGame" aria-label="Game">${games.map(i => `<option value="${i.id}"${i.id === inst ? " selected" : ""}>${esc(i.label || i.path)}</option>`).join("")}</select>` : "";
  setTabs([]);
  if (inst == null) {   // (audit of 8.47, item 4) no game found yet
    $("#dBody").innerHTML = noGameHtml();
    return;
  }
  $("#dBody").innerHTML = loadingHtml();
  const shown = panel;
  let r;
  try { r = await api(`/api/gamechanges?instance=${inst}`); }
  catch (e) { if (panel === shown) $("#dBody").innerHTML = errorCard("Couldn't list the changes", e, () => panel === shown && renderChangesPanel()); return; }
  if (panel !== shown) return;
  shown.changes = r.changes;
  const open = r.changes.map((c, i) => [c, i]).filter(([c]) => c.group === "open"), rest = r.changes.map((c, i) => [c, i]).filter(([c]) => c.group !== "open");
  let html = `<p class="hint">Everything the tracker changed in this game's folders, newest first. Undo puts each one back. Undone lines stay for 30 days.</p>`;
  if (r.game) html += `<div class="banner" role="status">⚠ <div>The game is open. Close it before undoing anything.</div></div>`;
  if (open.length) {
    const first = Math.min(...open.map(([c]) => c.at));
    html += `<section class="chg-set"><div class="chg-set-head"><b>Downloads: changes not confirmed yet, started ${esc(when(first))}</b>`
      + `<span class="chg-do"><button class="btn small" type="button" data-chg-cc>Everything works</button> <button class="btn small" type="button" data-chg-setundo>Undo all ${open.length}</button></span></div>`
      + `<ul class="chg-list">${open.map(([c, i]) => chgRow(c, i)).join("")}</ul></section>`;
  }
  html += rest.length ? `<ul class="chg-list">${rest.map(([c, i]) => chgRow(c, i)).join("")}</ul>`
    : open.length ? "" : `<div class="empty">The tracker hasn't changed anything in this game yet.</div>`;
  $("#dBody").innerHTML = html;
}
$("#drawer").addEventListener("change", e => { if (e.target.id === "chgGame" && panel?.kind === "changes") { panel.inst = +e.target.value; renderChangesPanel(); } });
$("#drawer").addEventListener("click", async e => {
  if (panel?.kind !== "changes") return;
  const inst = panel.inst, hood = chgHood(inst);
  const v = e.target.closest("[data-chg-versions]");
  if (v) return openPanel({kind: "versions", home: v.dataset.chgVersions});
  // (8.35) the open Downloads set's two buttons do what the Downloads check's do: its confirm, the files named, a bar
  const setBtn = e.target.closest("[data-chg-cc], [data-chg-setundo]");
  if (setBtn) {
    setBtn.disabled = true;
    const done = setBtn.hasAttribute("data-chg-cc") ? await ccWorks(inst) : await ccUndo(inst, {host: $("#dBody")});
    if (panel?.kind !== "changes") return;
    if (done) return renderChangesPanel();
    setBtn.disabled = false;
    return;
  }
  const back = e.target.closest("[data-chg-back]");
  if (back) {
    const pb = panel.changes?.[+back.dataset.chgBack]?.put_back;
    if (!pb) return;
    back.disabled = true;
    if (await madePutBack(hood, pb) && panel?.kind === "changes") renderChangesPanel();
    else back.disabled = false;
    return;
  }
  const btn = e.target.closest("[data-chg-undo]");
  if (!btn) return;
  const c = panel.changes?.[+btn.dataset.chgUndo], u = c?.undo;
  if (!u) return;
  if (u.kind !== "extender" && !await ask({title: "Undo this change?", ok: "Undo", html: `<p>${u.kind === "livelink" ? "The tracker takes the Live link out of the game again." : u.kind === "downloads" ? "The tracker takes the game's Downloads folder away again, if it's still empty."
    : `<b>${esc(c.what)}.</b> The tracker takes it out of the game again and keeps a copy.${c.worn_by?.length ? ` ${esc(c.worn_by.length > 3 ? `${c.worn_by.slice(0, 3).join(", ")} and ${c.worn_by.length - 3} more` : c.worn_by.join(", "))} in the Sim Bin ${c.worn_by.length === 1 ? "wears" : "wear"} it, and will be without it until ${c.worn_by.length === 1 ? "that Sim is" : "those Sims are"} put in the game again from Studio.` : ""}`} The game must be closed.</p>`})) return;   // (plan 278f: it said "puts back" of things it takes out)
  btn.disabled = true;
  try {
    if (u.kind === "livelink") {
      fbState[hood] = await api("/api/gamemods", {hood, action: "bridge", on: false});
      toast("Live link taken out. The game stops using it the next time it starts.");
      liveLinkChanged(hood); liveRail();
    } else if (u.kind === "extender") {
      const r = await gmUndo(hood, u.backup);   // (8.35) its own confirm: the files named, Windows' prompt said
      if (!r) { btn.disabled = false; return; }
      toast(r.left?.length ? `Undone, except ${r.left.length} file${r.left.length === 1 ? "" : "s"} changed since` : "Undone: your game is as it was before.", false, 7000);
      liveLinkChanged(hood); liveRail();
    } else if (u.kind === "downloads") {   // (1365)
      const r = await api(u.route, {hood});
      if (r.error) throw Object.assign(new Error(r.error), {body: r});
      toast("The game's empty Downloads folder is taken away again.");
    } else if (u.kind === "made") {
      const body = {hood, file: u.file, ...(u.station ? {station: u.station} : {})};
      const r = await madeUndo(u.route, body);
      if (!r) { btn.disabled = false; return; }
      madeUndoneToast(r, hood, u);
    }
  } catch (err) { btn.disabled = false; return toast(couldnt("undo it", err), true); }
  if (panel?.kind === "changes") renderChangesPanel();
});

/* (8.37, item 27) Undo of something Studio made, the same everywhere: a skin tone or eye colour first names the Sims
   who have it (children inherit them) and asks; null when the player said no. */
async function madeUndo(route, body) {
  let r = await api(route, body);
  if (r?.ask) {
    const word = r.what === "skin" ? "skin tone" : "eye colour";
    const more = r.count > r.sims.length ? `<li>and ${r.count - r.sims.length} more</li>` : "";
    if (!await ask({title: `Take this ${word} out of the game?`, ok: "Take it out", danger: true,
      html: `<p>These Sims ${r.what === "skin" ? "have it or carry it" : "carry it"}, and their children can inherit it. The game won't have the ${r.what === "skin" ? "tone" : "colour"} for them any more.</p><ul>${r.sims.map(x => `<li>${esc(x.name)} (${esc(x.hood)})</li>`).join("")}${more}</ul>`})) return null;
    r = await api(route, {...body, confirm: true});
  }
  if (r?.error) throw new Error(r.error);
  return r;
}
/* After Undo: the message, with Put it back where the kept copy can go in again. */
/* (1406, 1453, 1493) r.from: what a thing made with Change it again was changed from, when that's out of the game too (the tracker keeps
   which: made_again.py). Either can go back, or the game would be left with neither. */
function madeUndoneToast(r, hood, it) {   // (it: {file, place, station})
  // (1646: after one of the two, the other is still offered)
  const back = (x, other) => async () => { if (await madePutBack(hood, x, other && {...other, run: back(other.it)}) && panel?.kind === "changes") renderChangesPanel(); };
  const one = r?.put_back && {label: "Put it back", it}, two = r?.from && {label: "Put the old one back", it: {file: r.from.file, sha: r.from.sha}};
  const mine = one && {label: one.label, run: back(it, two && {...two, label: "Put the old one back too"})}, old = two && {label: two.label, run: back(two.it, one && {...one, label: "Put the new one back too"})};
  toast(old ? `Taken out of the game, and so is ${r.from.what}, which it was changed from. A copy of each is kept.` : r?.gone ? "Its file had already gone from Downloads, so there was nothing to take out." : "Taken out of the game. A copy is kept.", false, old ? 12000 : 10000,
    {one: "made", ...(mine || old ? {action: mine || old} : {}), ...(mine && old ? {other: old} : {})});
}
let putBackBefore = false;   // (1059: only the first says why it's slow)
async function madePutBack(hood, it, also = null) {   // (1035: said while it's made ready, which takes a few seconds the first time)
  // (1644) No Downloads folder any more (its own Undo takes it away): made again on a yes, as Put in the game does, not left to the player
  if (!["music", "lotcatalog"].includes(it.place) && (await api(`/api/studio/made/ready.json?hood=${encodeURIComponent(hood)}`).catch(() => null))?.downloads === false) {
    if (!await ask({title: "Put it back in the game", ok: "Put it back", html: "<p>The game has no Downloads folder, so the tracker makes one for it first.</p>"})) return false;
    try { const got = await api("/api/studio/made/downloads", {hood}); if (got.error) throw Object.assign(new Error(got.error), {body: got}); }
    catch (err) { toast(couldnt("make the Downloads folder", err), true, 0, {one: "made", of: it.file}); return false; }
  }
  const wait = setTimeout(() => toast(putBackBefore ? "Putting it back." : "Putting it back. The first time after the tracker starts takes a few seconds.", false, 0, {keep: true, one: "made"}), 600);
  try {
    const r = await api("/api/studio/made/putback", {hood, file: it.file, ...(it.place ? {place: it.place} : {}), ...(it.station ? {station: it.station} : {}), ...(it.sha ? {sha: it.sha} : {})});
    if (r?.error) throw Object.assign(new Error(r.error), {body: r});
    putBackBefore = true;
    dispatchEvent(new Event("made-put-back"));   // (You've made reads its list again)
    for (const el of [...$("#toast").children]) if (el.dataset.one === "made" && el.dataset.of === it.file) el.remove();   // (1181: that it couldn't be, said before)
    toast(it.place === "lotcatalog" ? `${r.what || "The lot"} is back in the lot bin` : `Put back as “${r.file.replace(/\.(package|mp3|wav)$/i, "")}”`, false, also ? 12000 : 0, {one: "made", ...(also ? {action: also} : {})});
    return true;
  } catch (err) { toast(couldnt("put it back", err).replace(/^Couldn.t put it back/, () => `Couldn't put “${it.file.replace(/\.(package|mp3|wav)$/i, "")}” back`), true, 0, {one: "made", of: it.file}); return false; }   // (1113: each file's own error stays)
  finally { clearTimeout(wait); }
}

/* The result of checking a backup against the neighbourhood as it is now. */
function backupCheckHtml(r, made) {
  const sims = simsByGuid(), nm = g => sims.get(g) ? `<button class="simlink" data-open-sim="${g}">${esc(fullName(sims.get(g)))}</button>` : "a Sim";
  const seen = new Set(), links = [];
  for (const l of r.links) {
    const [a, b, k] = l.kind === "child" ? [l.b, l.a, "parent"] : [l.a, l.b, l.kind];
    const key = k === "spouse" ? [a, b].sort().join("|") + k : a + ">" + b + k;
    if (seen.has(key)) continue;
    seen.add(key);
    links.push(k === "spouse" ? `${nm(a)} and ${nm(b)} are no longer listed as spouses <span class="hint">(a divorce does this too)</span>` : `${nm(b)} is no longer listed as ${nm(a)}'s parent`);
  }
  const noFile = r.no_file || [];   // (2371)
  const bad = r.missing.length + noFile.length + r.lost_households.length + links.length;
  const li = arr => `<ul class="bk-found">${arr.map(x => `<li>${x}</li>`).join("")}</ul>`;
  return `<div class="bk-result"><h4>Backup from ${esc(when(made))} compared with now</h4>`
    + (bad ? `<div class="banner" role="status">⚠ <div><b>Some things in this backup are missing now.</b> If that's not what you expected, this backup still has them: use <b>Restore…</b> to put it back, or <b>New version from this…</b> to keep it alongside.</div></div>`
           : `<div class="banner good">✓ <div><b>Nothing missing.</b> Every Sim and household in this backup is still in your neighbourhood, and their family links match.</div></div>`)
    + `<p class="hint">In the backup: ${r.then.households} households, and ${r.then.sims} Sims with the townies. Now: ${r.now.households} households, and ${r.now.sims} Sims with the townies${r.new ? ` (${r.new} new since)` : ""}.</p>`
    + (r.missing.length ? `<h4>Sims missing now</h4>` + li(r.missing.map(x => `<b>${esc(x.name)}</b> <span class="hint">${esc([x.age, x.household && x.household + " household"].filter(Boolean).join(" · "))}</span>`)) : "")
    + (noFile.length ? `<h4>Sims whose character file has gone</h4><p class="hint" style="margin-top:0">The game can't load them without it.</p>` + li(noFile.map(x => `<b>${esc(x.name)}</b> <span class="hint">${esc([x.age, x.household && x.household + " household"].filter(Boolean).join(" · "))}</span>`)) : "")
    + (r.lost_households.length ? `<h4>Households missing now</h4>` + li(r.lost_households.map(esc)) : "")
    + (links.length ? `<h4>Family links that changed</h4>` + li(links.slice(0, 40)) : "")
    + (r.died.length ? `<h4>Died since this backup</h4><p class="hint" style="margin-top:0">${r.died.map(x => nm(x.guid)).join(", ")}</p>` : "")
    + `</div>`;
}
$("#dBody").addEventListener("change", async e => {
  const w = e.target.closest("[data-inst-watch]");
  if (w) {
    try { await api(`/api/locations/${w.dataset.instWatch}`, {enabled: w.checked}); toast(w.checked ? "Watching this folder" : "Stopped watching this folder"); }
    catch (err) { toast(couldnt("save", err), true); }
    await loadHoods().catch(() => {}); renderPanel();
  }
});
$("#dBody").addEventListener("focusout", async e => {
  const n = e.target.closest?.("[data-inst-label]");
  if (!n) return;
  const v = n.value.trim();
  if (v === (instances.find(i => i.id === +n.dataset.instLabel)?.label || "")) { if (!v) renderPanel(); return; }   // not changed
  try { await api(`/api/locations/${n.dataset.instLabel}`, {label: v}); }   // empty: the folder's own name again
  catch (err) { toast(couldnt("rename the folder", err), true); renderPanel(); return; }
  toast(v ? "Renamed" : "Folder name put back"); instances = instances.map(i => i.id === +n.dataset.instLabel ? {...i, label: v || null} : i);
  if (!v) renderPanel();
  renderHoods();
});
$("#dBody").addEventListener("keydown", e => { if (e.target.closest?.("[data-inst-label]") && e.key === "Enter") e.target.blur(); });
$("#dBody").addEventListener("click", async e => {
  const t = e.target.closest("[data-inst-open], [data-inst-hide], [data-inst-unhide], [data-act2]");
  if (!t) return;
  try {
    if (t.dataset.instOpen) await api(`/api/locations/${t.dataset.instOpen}`, {open: true});
    if (t.dataset.instHide) {
      if (!await sure("Hide this game folder?", "Nothing is deleted. The tracker stops watching it, and you can show it again here.", "Hide folder")) return;
      await api(`/api/locations/${t.dataset.instHide}`, {hidden: true, enabled: false}); toast("Folder hidden"); await loadHoods(); renderPanel();
    }
    if (t.dataset.instUnhide) { await api(`/api/locations/${t.dataset.instUnhide}`, {hidden: false, enabled: true}); toast("Folder shown again"); await loadHoods(); renderPanel(); }
    if (t.dataset.act2 === "add-loc") addLocation();
    if (t.dataset.act2 === "rescan") rescan();
    if (t.dataset.act2 === "quit") quitTracker();
    if (t.dataset.act2 === "open-data") await api("/api/versions", {action: "open", what: "data"});
    if (t.dataset.act2 === "shortcuts") { const r = await api("/api/shortcuts", {}); toast(r.count > 1 ? "Shortcuts added to your desktop and Start menu" : "Shortcut added"); }
  } catch (err) { toast(couldnt("do that", err), true); }
});
$("#settingsBtn").onclick = () => openPanel({kind: "settings"});
$("#dBody").addEventListener("click", e => { const j = e.target.closest("[data-set-jump]"); if (j) { setShowPage(setPageOf(j.dataset.setJump)); $("#" + j.dataset.setJump)?.scrollIntoView({block: "start", behavior: smooth()}); } });
$("#dBody").addEventListener("change", e => {
  if (panel?.kind !== "settings" || e.target.id !== "dataCopies") return;
  const t = e.target;
  api("/api/backup-settings", {data_copies: t.value === "auto" ? "auto" : +t.value}).then(() => toast("Saved. Older ones go at the next daily data copy")).catch(err => toast(couldnt("save", err), true));
});
/* The tracker has closed or is restarting: show a message instead of the page. The page is hidden, not removed,
   so a timer, observer or late reply that still runs finds what it looks for (removing it made each one error). */
function replacePage(html) {
  trackerClosed = true;
  for (const el of document.body.children) if (!el.classList.contains("page-gone")) el.style.display = "none";
  document.querySelector(".page-gone")?.remove();
  const d = document.createElement("div");
  d.className = "welcome page-gone"; d.style.marginTop = "80px"; d.setAttribute("role", "status");
  d.innerHTML = html;
  document.body.append(d);
}
let quitAsking = false;
async function quitTracker() {
  if (quitAsking) return;   // (Studio's window is asked first, so a second click could come before the question)
  quitAsking = true;
  try { await quitAsk(); } finally { quitAsking = false; }
}
async function quitAsk() {
  // (audit of 8.47, item 5) Studio's work that isn't saved, here or in Studio's own window, is named before it's lost, and
  // what Studio keeps by itself is kept before the tracker stops: afterwards nothing can be
  const studio = window.StudioLeaving, list = l => `<ul>${l.map(x => `<li>${esc(x)}</li>`).join("")}</ul>`;
  const lost = await studio?.all() || [];
  if (lost.length) {
    if (!await ask({title: "Close with unsaved work in Studio?", html: `<p>Closing the tracker now loses:</p>${list(lost)}`, ok: "Close anyway", no: "Keep working", danger: true})) return studio.show();
  } else if (!await sure("Close Sims 2 Tracker?", "Start it again any time with Sims 2 Tracker.exe (or Start Tracker.bat).", "Close the tracker")) return;
  if (studio) {
    const failed = await studio.keepAll();
    if (failed.length && !await ask({title: "Close without keeping it?", html: `<p>This couldn't be kept, so your latest changes to it are only on the screen:</p>${list(failed)}`, ok: "Close anyway", no: "Keep working", danger: true})) return studio.show();
    await studio.closeAll();
  }
  trackerClosed = true;
  try {   // this run's token: the page can only close the tracker it came from
    const st = await api("/api/status");
    await api("/api/quit", {instance: st.instance});
  } catch {}
  closePanel(true);
  replacePage(`<h2>The tracker is closed</h2><p>Your notes and history are safe. Start it again any time with <b>Sims 2 Tracker.exe</b>. You can close this window.</p>`);
  setTimeout(() => window.close(), 1500);
}

