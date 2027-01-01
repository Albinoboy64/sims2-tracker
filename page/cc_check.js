/* ================= custom content checker ================= */
/* Everything in one game's Downloads folder (see ccscan.py): damaged files, mods that clash, missing
   meshes and textures, duplicates, heavy items. It only reads the files. */
const CC_KIND = {
  no_game: ["The game wasn't found", ""],   // (Part 9) the missing-part checks were skipped; detail says why
  broken: ["Damaged files", "The game won't open these files, or can't read some parts of them."],
  unread: ["Files Windows couldn't read", "They weren't checked, and may be fine."],
  damaged_inside: ["Damaged inside", "Found by looking inside every file: a picture, mesh or animation that doesn't add up."],
  wrong_game: ["Made for another Sims game", "Packages for The Sims 3 or 4 don't work in The Sims 2."],
  too_big: ["Too big to check", "Files too big for the tracker to look inside, so they weren't checked."],
  sims2pack: ["Not installed", "A .sims2pack file has to be installed; the game doesn't read it from Downloads."],
  archive: ["Still packed", "Zip and rar files have to be unpacked: the game can't read inside them."],
  program: ["Programs in Downloads", "Game fixes and programs don't work from Downloads."],
  same_job: ["Two mods doing the same job", "Mods the tracker knows that do the same thing: keep one."],
  conflict: ["Mods that clash", "Two mods change the same part of the game in different ways, so only one of them works."],
  replace_conflict: ["Replacements that clash", "Two files replace the same game item, so only one shows."],
  guid: ["Objects that share an ID", "Two objects with the same ID can disappear from the catalogue or swap with each other."],
  missing_mesh: ["Missing meshes", "Recolours and parts whose mesh (3D shape) you don't have: they're invisible, or don't show at all."],
  missing_texture: ["Possibly missing textures", "Materials whose texture wasn't found. The game itself has a few of these, so check in game first."],
  same_file: ["The same file twice", "Exact copies: one is enough."],
  same_change: ["The same change twice", "Files that make exactly the same change: one is enough."],
  same_item: ["The same item in two files", "Loaded more than once; often one file is an older copy."],
  two_versions: ["Two versions of one item", "Only one is used."],
  big_texture: ["Very large textures", "Large textures use a lot of graphics memory."],
  big_mesh: ["Very detailed meshes", "Meshes this detailed slow the game down."],
  long_path: ["Very long file paths", "Old Windows programs can skip files with very long paths."],
  twice_inside: ["Parts listed twice in one file", "The game uses only one copy of each."],
  unsorted_drive: ["Load order on this drive", "Windows doesn't list this kind of drive in name order."],
  known_part: ["Part of a mod on its own", "A file that belongs with a mod the tracker knows, without the rest of it."],
  known_choice: ["Two versions of one fix", "Choices from one download where only one can work: keep the one you want."],
  other_edition: ["Made for another edition", "Fixes made for the Ultimate Collection or the Legacy Collection, in the other one."],
  many: ["A big Downloads folder", ""],
  known_mod: ["Mods the tracker knows", "Mods recognised from what's inside them, and what the tracker does about each."],
  global_mod: ["Mods that change the game", "Global mods and hacks: they're made for particular packs and patches."],
  replaces_game: ["Default replacements", "Files that replace something the game comes with."],
  off: ["Turned-off files", "Files the game skips because of their name."]};
const CC_LEVEL = {problem: "Problem", note: "Worth a look", info: "For your information"};
let ccStabView = false, ccReturn = null, ccInst = null, ccTimer = null, ccFilter = "all", ccQuery = "", ccLast = null, ccJumpTo = null;
/* After the Downloads check is drawn: go to the section asked for, once. */
function ccAfterDraw() {
  const t = ccJumpTo && $("#" + ccJumpTo);
  if (!t) return;
  ccJumpTo = null;
  t.scrollIntoView({block: "start"});
  (t.querySelector("button") || t).focus({preventScroll: true});
}
/* (Part 8, P15) Sims' missing custom content, moved here from the Save check: Sims in the neighbourhood shown whose
   hair, clothes or accessories aren't in Downloads (/api/cc, cc.py). Only for that neighbourhood's own game. */
let ccSims = null;   // {hood, r}
const ccSimsShown = () => !!data && hoods.find(h => h.id === current)?.instance === ccInst;
function ccSimsHtml() {
  if (!ccSimsShown()) return "";
  const r = ccSims?.hood === current ? ccSims.r : null, busy = ccSimsBusy.get(current);
  return `<section class="cc-group" id="ccSims"><h3>Sims' missing custom content</h3><div id="ccSimBox">`
    + (busy ? busy : r ? ccHtml(r) : `<p class="hint">Finds hair, clothes or accessories Sims in ${esc(data.name)} use that are missing from your Downloads folder. It only reads files.</p>`
      + `<button class="btn small" type="button" data-sims-cc>Check the Sims in ${esc(data.name)}</button>`) + `</div></section>`;
}
/* A check running, per neighbourhood: its latest bar, drawn again if the Downloads check redraws meanwhile (review of
   65f6975: a redraw lost the bar and offered the button again). */
const ccSimsBusy = new Map();
async function ccSimsRun() {
  const box = $("#ccSimBox"), hood = current;
  if (!box || ccSimsBusy.has(hood)) return;
  box.tabIndex = -1; box.focus({preventScroll: true});   // the button goes while it checks: the keyboard stays here
  const here = () => hood === current ? $("#ccSimBox") : null;
  try {
    const r = await withProgress("cc:" + hood, here, "Starting the check", api(`/api/cc/${encodeURIComponent(hood)}`), html => ccSimsBusy.set(hood, html));
    ccSimsBusy.delete(hood); ccSims = {hood, r};
    if (here()) here().innerHTML = ccHtml(r);
  } catch (err) {
    ccSimsBusy.delete(hood);
    const b = here(); if (b) b.innerHTML = `<p class="hint" role="alert">${esc(couldnt("check for missing custom content", err).replace(/ Try again\.$/, ""))}</p><button class="btn small" type="button" data-sims-cc>Try again</button>`;
  }
  $("#ccSimBox [data-sims-cc]")?.focus({preventScroll: true});
}
const ccOpen = () => !!$("#ccview")?.classList.contains("show");
async function openCc(inst, jumpTo) {   // jumpTo: a section's id, scrolled to once it's drawn (Find anything, a Sim's page)
  ccJumpTo = jumpTo || null;
  ccStabView = /^ccStab/.test(jumpTo || "");   // (8.35) opened for Game stability: its title says so, not "Downloads check"
  $("#ccview").setAttribute("aria-label", ccStabView ? "Game stability" : "Downloads check");   // (8.35) and its name
  if (!ccOpen()) navRemember("cc");
  closeTree(); closePanel(true); closeStats(); closeMap();
  if (!ccOpen()) ccReturn = document.activeElement;
  $("#ccview").classList.add("show"); $("#ccClose").focus();
  syncRail();   // (audit of 8.47, item 9) already open, for the other of the two: the side bar's highlight moves
  ccInst = inst ?? hoods.find(h => h.id === current)?.instance ?? instances[0]?.id;
  const games = instances.filter(i => !i.hidden);
  $("#ccGame").hidden = games.length < 2;
  $("#ccGame").innerHTML = games.map(i => `<option value="${i.id}"${i.id === ccInst ? " selected" : ""}>${esc(i.label || i.path)}</option>`).join("");
  $("#ccBody").innerHTML = loadingHtml();
  await ccRefresh(true);
}
$("#ccBtn").onclick = () => openCc();
$("#ccGame").addEventListener("change", e => { ccInst = +e.target.value; ccRefresh(true); });
let ccGen = 0;
/* "1 min 20 s so far · about 40 seconds left" while a check runs. The guess uses the last check's time when
   there is one (the same folder takes about as long each time), otherwise how far along it is once past the
   first part (listing the game's own files, which doesn't scale with your mods). */
const ccSpan = sec => sec < 60 ? `${Math.round(sec)} s` : `${Math.floor(sec / 60)} min ${String(Math.round(sec % 60)).padStart(2, "0")} s`;
function ccTimeText(st) {
  const gone = Math.max(0, st.elapsed || 0), p = st.progress || 0;
  let left = null;
  if (st.last_took) left = st.last_took - gone;
  else if (p >= 0.2 && gone >= 5) left = gone * (1 - p) / p;
  const words = left == null ? (gone < 8 ? "" : "working out how long it'll take")
    : left <= 0 ? "taking a little longer than last time"
    : left < 15 ? "almost done"
    : left < 60 ? `about ${Math.ceil(left / 10) * 10} seconds left`
    : left < 90 ? "about a minute left"
    : `about ${Math.round(left / 60)} minutes left`;
  return `${ccSpan(gone)} so far${words ? " · " + words : ""}`;
}
async function ccRefresh(autoStart) {
  clearTimeout(ccTimer);
  if (!ccOpen()) return;
  // only the latest call draws (and keeps the 0.9 s timer going): one for another game, still waiting, is dropped
  const inst = ccInst, gen = ++ccGen, stale = () => gen !== ccGen || inst !== ccInst || !ccOpen();
  let st;
  try { st = await api(`/api/ccscan?instance=${inst}`); } catch (e) { if (!stale()) $("#ccBody").innerHTML = errorCard("Couldn't check your Downloads folder", e, () => ccOpen() && ccRefresh(autoStart)); return; }
  if (stale()) return;
  ccShrinkOn = !!st.shrink;
  $("#ccTitle").textContent = `${ccStabView ? "Game stability" : "Downloads check"}: ${st.game}`;
  if (ccStabView) return ccStabOnly(inst, stale);   // (8.37, item 18) its own window: no Downloads check first
  if (st.state === "idle" && autoStart) {
    if (!st.exists) {   // no Downloads folder: game stability still shows
      try { ccStab = await stabLoad(inst); } catch { ccStab = null; }
      if (stale()) return;
      $("#ccBody").innerHTML = ccStabHtml() + ccEmpty(st); ccAfterDraw(); return;
    }
    try { await api("/api/ccscan", {instance: inst}); } catch (e) { if (!stale()) $("#ccBody").innerHTML = errorCard("Couldn't start the check", e, () => ccOpen() && ccRefresh(autoStart)); return; }
    if (stale()) return;
    return ccRefresh(false);
  }
  if (st.state === "running" && ccQuiet && ccLast?.report && $("#ccFind")) {   // (8.37, item 20) after a change: the report stays
    const pct = Math.round((st.progress || 0) * 100);
    let line = $("#ccRechecking");
    if (!line) { $("#ccBody").insertAdjacentHTML("afterbegin", `<p class="hint cc-rechecking" id="ccRechecking" role="status"></p>`); line = $("#ccRechecking"); }
    line.textContent = `Checking again… ${pct}%`;
    ccTimer = setTimeout(() => ccRefresh(false), 900);
    return;
  }
  if (st.state === "running") {
    const pct = Math.round((st.progress || 0) * 100);
    // morphed, not redrawn: the parts that didn't change stay, so the keyboard's place on Stop isn't lost (part 9)
    morphHtml($("#ccBody"), `<h3 style="margin-top:0">Checking your Downloads folder…</h3>`
      + `<p class="hint">${st.started && !ccLast && !st.last_took ? "The first check takes a minute or two. After that this page opens on the last result, and checks again only when you ask." : "It only reads your files."}</p>`
      + progHtml(pct, st.phase === "deep" ? "Looking inside every texture, mesh and animation" : pct < 15 && !st.deep ? "Listing the game's own files, so it can tell what's yours" : "Reading every file in your Downloads folder")
      + `<p class="hint cc-time" aria-live="off">${ccTimeText(st)}</p>`
      + `<button class="btn small" data-cc="stop">Stop</button>`);
    ccTimer = setTimeout(() => ccRefresh(false), 900);
    return;
  }
  if (st.state === "error") {   // (8.35) nothing kept from before to show instead
    const why = errWhy(st.error, "finish the check");
    $("#ccBody").innerHTML = errorCard("Couldn't finish the check", why.charAt(0).toUpperCase() + why.slice(1), async () => {
      try { await api("/api/ccscan", {instance: inst}); } catch (e) { toast(couldnt("start the check", e), true); }
      ccRefresh(false);
    });
    return;
  }
  if (st.state !== "running") ccQuiet = false;
  if (st.state === "stopped") { $("#ccBody").innerHTML = `<p class="hint">The check was stopped.</p><button class="btn small" data-cc="start">Check again</button>`; return; }
  let mods = null, src = {sources: {}, update: {state: "idle"}}, arch = null, halves = null;
  try { mods = await api(`/api/mods?instance=${inst}`); } catch {}
  try { halves = (await api("/api/halves", {instance: inst, action: "status"})).halves; } catch {}
  try { src = await api(`/api/ccsources?instance=${inst}`); } catch {}
  try { arch = await api(`/api/ccarchive?instance=${inst}`); } catch {}
  let stab = null;
  try { stab = await stabLoad(inst); } catch {}   // (the report still shows without it)
  if (stale()) return;
  ccLast = st; ccMods = mods; ccSrc = src; ccArch = arch; ccStab = stab; ccHalves = halves;
  const a = document.activeElement;   // not while another box in the report is being typed in
  if (a && $("#ccBody").contains(a) && a.matches("input:not(#ccQ), textarea, select")) return;
  renderCc();
  if (arch?.job?.state === "running") ccBackupPoll(inst);
}
/* While a mod-list backup is being made, only its section is redrawn (every 1.5 s) until it ends. */
let ccBkTimer = null;
function ccBackupPoll(inst) {
  clearTimeout(ccBkTimer);
  ccBkTimer = setTimeout(async () => {
    if (!ccOpen() || inst !== ccInst) return;
    let arch;
    try { arch = await api(`/api/ccarchive?instance=${inst}`); } catch { return; }
    if (!ccOpen() || inst !== ccInst) return;
    ccArch = arch;
    const old = $("#ccArchive");
    if (old) {
      const tmp = document.createElement("div");
      tmp.innerHTML = ccArchiveHtml();
      old.nextElementSibling?.id === "ccBackups" && old.nextElementSibling.replaceWith(tmp.querySelector("#ccBackups"));
      old.replaceWith(tmp.querySelector("#ccArchive"));
    }
    if (arch.job?.state === "running") ccBackupPoll(inst);
  }, 1500);
}
/* A finding's files, each with a button to see it in File Explorer. Files that clash are listed in the
   order the game reads them, the last one marked as the one that wins. */
function ccFilesHtml(f) {
  const files = f.order || f.files;
  if (!files.length) return "";
  const nth = n => n + (["th", "st", "nd", "rd"][n % 100 > 10 && n % 100 < 14 ? 0 : n % 10] || "th");
  return `<div class="files">` + files.map((x, k) => `<div class="cc-file"><span class="cc-name">${esc(x)}</span>`
      + (f.order ? ` <small class="hint">${k === files.length - 1 ? "read last · wins" : `read ${nth(k + 1)}`}</small>` : "")
      + ccUsedChip(x) + ccMadeChip(x) + (ccSrc.sources[x] ? ccSourceChip(x) : "")
      + `<span class="cc-acts"><button class="btn small" data-cc-what="${esc(x)}" aria-expanded="false" title="A picture from the file, and what kind of item it is">What is it?</button>`
      + ccFixOrderHtml(f, files, x, k)
      + (f.kind === "unread" ? "" : `<button class="btn small" data-cc-aside="${esc(x)}" title="Move it out of Downloads into the tracker's folder, with Undo">Set aside</button>`)   // (714) it may be a good file
      + `<details class="menu cc-more"><summary class="btn small" aria-label="More for ${esc(x)}" title="More">⋯</summary><div class="menu-panel">`
      + `<button type="button" class="menu-item" data-cc-show="${esc(x)}">Show in File Explorer</button>`
      + (ccSrc.sources[x] ? "" : `<button type="button" class="menu-item" data-cc-src="${esc(x)}" aria-expanded="false">Where's it from?<small>Link it to its page, to check for updates</small></button>`)
      + (f.order && files.length > 1 ? `<button type="button" class="menu-item" data-cc-keep="${esc(x)}">Keep only this one<small>Set aside the other files here</small></button>` : "")
      + `</div></details></span>`
      + `<div class="cc-what" hidden></div><div class="cc-src" hidden></div></div>`).join("") + `</div>` + ccAffectsHtml(files) + ccFixHtml(f);
}
/* The fixes for a file, gentlest first: make it load last (when files clash, the one read last wins), then update it
   (a newer version often fixes a clash), and only then Set aside, which comes after these. */
function ccFixOrderHtml(f, files, x, k) {
  let out = "";
  if (f.order && files.length > 1 && k < files.length - 1)
    out += `<button class="btn small" data-cc-last="${esc(x)}" title="Renames it with z_ in front, so the game reads it last">Load last</button>`;
  const page = ccSrc.sources[x]?.page, up = page && ccCheck?.updates.find(u => u.page === page);
  if (up) out += `<button class="btn small" data-cc-update="${page}" title="A newer version is on its page">Update</button>`;
  else if (page && !ccCheck && f.level !== "info") out += `<button class="btn small" data-cc-check title="Look for a newer version on its Mod The Sims page">Check for updates</button>`;
  return out;
}
/* Load last: rename one file of a clash so the game reads it after the others, with the game closed; Undo undoes it. */
async function ccLoadLast(file, others) {
  if (!await ask({title: "Load this one last?", ok: "Load last",
      html: `<ul class="ask-list"><li>${esc(file)}</li></ul><p>It gets <b>z_</b> in front of its name, so the game reads it after the other files here and this one is the one you get. Nothing is deleted, and <b>Undo</b> puts its name back. The game must be closed.</p>`})) return;
  let j;
  try { j = await ccBusy("Renaming…", api("/api/mods", {instance: ccInst, action: "load_last", file, others}), false); }
  catch (e) { return toast(couldnt("rename the file", e), true); }
  if (!j) return;
  toast(`Renamed to ${j.to.split(/[\\/]/).pop()}: it now loads last`, false, 9000, {action: {label: "Undo", run: ccStepUndo(j, 1)}});
  await ccRecheck(ccInst);
}
/* Load order (7.40): pick the file you want from each clash, and the tracker works out the fewest renames that give
   you all of them (loadorder.py). Picks are kept per game folder, so reopening it shows them again. */
const ccClashes = () => (ccLast?.report?.findings || []).filter(f => f.order?.length > 1).slice(0, 300);
const ccPickKey = f => `${ccInst}|${f.kind}|${f.order.map(x => x.toLowerCase()).sort().join("|")}`;
const ccPicked = f => { const p = store.get("ccPicks", {})[ccPickKey(f)]; return f.order.includes(p) ? p : null; };
const ccOrderBody = list => list.map(f => ({files: f.order, win: ccPicked(f), chosen: !!ccPicked(f)}));
const ccBase = p => p.split(/[\\/]/).pop();
async function ccLoadOrder() {
  const list = ccClashes();
  if (!list.length) return toast("Nothing in Downloads clashes, so the order they load in doesn't matter.");
  const rows = list.map((f, i) => `<fieldset class="lo-clash" data-lo="${i}"><legend>${esc(f.detail)}</legend>`
    + f.order.map(x => `<label><input type="radio" name="lo${i}" value="${esc(x)}"${(ccPicked(f) || f.order.at(-1)) === x ? " checked" : ""}> <span class="cc-name">${esc(x)}</span>${x === f.order.at(-1) ? ` <small class="hint">wins now</small>` : ""}</label>`).join("")
    + `<p class="lo-state"></p></fieldset>`).join("");
  const asked = ask({title: "Load order", ok: "Rename files", html: `<p>Pick the file you want from each clash. The tracker works out the fewest files to rename (with <b>z_</b> in front) so that each one you pick loads after the others. Clashes you leave alone keep the file that wins now.</p>`
    + `<div class="lo-sum" id="loSum" role="status">${loadingHtml("Working it out")}</div><div class="lo-list">${rows}</div>`});
  const d = $("#ask"), okb = $("#askOk");
  let plan = null, gen = 0;
  const show = async () => {
    const mine = ++gen;
    okb.disabled = true;
    try { plan = await api("/api/mods/order", {instance: ccInst, clashes: ccOrderBody(list)}); }
    catch (e) { if (mine === gen && d.open) $("#loSum").innerHTML = `<p class="hint" role="alert">${esc(couldnt("work out the order", e))}</p>`; return; }
    if (mine !== gen || !d.open) return;
    const n = plan.renames.length, stuck = plan.clashes.filter(c => c.state === "stuck").length;
    $("#loSum").innerHTML = plan.gone?.length ? `<p><b>Some of these files aren't in Downloads any more.</b> Close this and press Check again first.</p>`
      : plan.error ? `<p>${esc(plan.error)}</p>`
      : (n ? `<p><b>${n} file${n === 1 ? "" : "s"} to rename</b>, with the game closed. <b>Undo</b> puts every name back.</p><ul class="ask-list">${plan.renames.map(([a, b]) => `<li>${esc(a)} → <b>${esc(ccBase(b))}</b></li>`).join("")}</ul>`
          : `<p><b>Nothing to rename:</b> every clash already goes the way you picked.</p>`)
        + (stuck ? `<p class="lo-warn">⚠ ${stuck === 1 ? "One pick can't" : `${stuck} picks can't`} work with your others, marked below. No order can fix that: the files clash both ways, so an update, a merged file or putting one aside is the way out.</p>` : "");
    plan.clashes.forEach((c, i) => {
      const box = d.querySelector(`[data-lo="${i}"]`);
      if (!box) return;
      box.dataset.state = c.state;
      box.querySelector(".lo-state").innerHTML = {stuck: "⚠ Can't have this one as well as your other picks.",
        changed: `Now goes to ${esc(c.win_after)}, because of your other picks.`, fixed: "✓ The renames make this one win."}[c.state] || "";
    });
    okb.textContent = n ? `Rename ${n} file${n === 1 ? "" : "s"}` : "Rename files";
    okb.disabled = !n || !!plan.gone?.length || !!plan.error;
  };
  d.querySelector(".lo-list").addEventListener("change", e => {
    const box = e.target.closest("[data-lo]");
    if (!box) return;
    const picks = store.get("ccPicks", {}), here = new Set(list.map(ccPickKey));
    for (const k of Object.keys(picks)) if (k.startsWith(ccInst + "|") && !here.has(k)) delete picks[k];   // clashes gone since
    picks[ccPickKey(list[+box.dataset.lo])] = e.target.value;
    store.set("ccPicks", picks);
    show();
  });
  show();
  if (!await asked || !plan?.renames.length) return;
  let j;
  try { j = await ccBusy("Renaming…", api("/api/mods", {instance: ccInst, action: "load_order", clashes: ccOrderBody(list)}), false); }
  catch (e) { toast(couldnt("rename the files", e), true); ccRefresh(false); return; }
  if (!j) return;
  toast(`Renamed ${j.renamed.length} file${j.renamed.length === 1 ? "" : "s"}: your picks now load last`, false, 9000, {action: {label: "Undo", run: ccStepUndo(j, j.renamed.length)}});
  await ccRecheck(ccInst);
}
/* Where each file came from (ccsources.py): a page linked by the player, or remembered when the tracker installed it. */
let ccSrc = {sources: {}, update: {state: "idle"}}, ccCheck = null;
function ccSourceChip(x) {
  const e = ccSrc.sources[x];
  return ` <button class="btn link small" data-cc-src="${esc(x)}" aria-expanded="false" title="${e ? esc("From " + e.title) : "Link it to the page you got it from, to check for updates"}">${e ? (e.page ? "Mod The Sims" : "Linked") : "Where's it from?"}</button>`;
}
function ccSourcePanel(x) {
  const e = ccSrc.sources[x], stem = x.split(/[\\/]/).pop().replace(/\.package$/i, "").replace(/[_-]+/g, " ");
  const find = `https://duckduckgo.com/?q=${encodeURIComponent("site:modthesims.info " + stem)}`;
  return e ? `<p>From <a href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">${esc(e.title)}</a>${e.page ? ` · linked ${esc(when(e.linked))}` : " (updates are only checked on Mod The Sims)"}</p>`
      + `<p class="cc-src-btns">${e.page ? `<button class="btn small" data-cc-pics="${e.page}">Pictures from the page</button>` : ""}`
      + `<button class="btn small" data-cc-manual="${esc(x)}" title="Pick an update you downloaded; this file is set aside, with Undo">Install an update I downloaded…</button>`
      + `<button class="btn link small" data-cc-unlink="${esc(x)}">Unlink</button></p><div class="cc-pics"></div>`
    : `<label class="cc-link">The page you got it from <input type="url" placeholder="https://modthesims.info/d/…" data-cc-url="${esc(x)}"></label>`
      + `<p class="cc-src-btns"><button class="btn small primary" data-cc-dolink="${esc(x)}">Link</button>`
      + `<a class="btn small" href="${esc(find)}" target="_blank" rel="noopener noreferrer" title="Searches Mod The Sims for this file's name in your browser">Find it on Mod The Sims</a>`
      + `<button class="btn small" data-cc-manual="${esc(x)}">Install an update I downloaded…</button></p>`
      + `<p class="hint">Mod The Sims pages can be checked for updates. Files from other sites keep their link, so you can find them again.</p>`;
}
/* Updates: checked only when you press the button; got ready (downloaded, unpacked and checked) before anything changes. */
function ccUpdatesHtml() {
  const links = Object.values(ccSrc.sources).filter(e => e.page);
  const u = ccSrc.update;
  // (8.37, item 21) always a line: how many files are linked, and how to link more
  const pages = new Set(links.map(e => e.page)).size, more = `Link more with <b>⋯ → Where's it from?</b> beside a file.`;
  let out = links.length || ccCheck ? `<button class="btn small" data-cc-check>Check for updates</button> <small class="hint">${links.length ? `${links.length} file${links.length === 1 ? "" : "s"} linked to ${pages} Mod The Sims page${pages === 1 ? "" : "s"}. Only checked when you press this. ${more}` : ""}</small>`
    : ccLast?.report?.packages ? `<p class="hint cc-upd-none"><b>Updates:</b> no files are linked to their Mod The Sims pages yet, so there's nothing to check. Link one with <b>⋯ → Where's it from?</b> beside a file.</p>` : "";
  if (u.state === "running") out += `<div class="cc-busy">${progOfHtml(u.progress, u.text || "Getting the update ready", true)}<button class="btn small" data-cc-upd-stop>Stop</button></div>`;
  if (u.state === "error") out += `<p class="cc-bad">⚠ ${esc(u.error)}</p>`;
  if (ccCheck) {
    out += ccCheck.updates.length ? `<ul class="cc-up-list">` + ccCheck.updates.map(x => `<li><b><a href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">${esc(x.title)}</a></b>: ${esc(x.new.map(f => f.name).join(", "))} <button class="btn small" data-cc-update="${x.page}">Update</button></li>`).join("") + `</ul>`
        + (ccCheck.updates.length > 1 ? `<button class="btn small primary" data-cc-update-all>Update all ${ccCheck.updates.length}</button>` : "")
      : `<p>No updates: ${ccCheck.checked} page${ccCheck.checked === 1 ? "" : "s"} checked.</p>`;
    if (ccCheck.failed?.length) out += `<p class="hint">Couldn't read these pages: ${esc(ccCheck.failed.map(f => f.title).join(", "))}. Try again later.</p>`;
  }
  // (8.35) always there, hidden when empty, so an update getting ready redraws only this part
  return `<div class="cc-updates" id="ccUpd"${out ? "" : " hidden"}>${out}</div>`;
}
function ccUpdRedraw() {
  const box = $("#ccUpd");
  if (!box) return renderCc();
  const t = document.createElement("template");
  t.innerHTML = ccUpdatesHtml();
  box.hidden = t.content.firstElementChild.hidden;
  morphHtml(box, t.content.firstElementChild.innerHTML);
}
/* (Phase 3.2, 4c) The last play session came within 10% of the game's memory limit: the gauge's line and the advice,
   shown before anything adds custom content whose size isn't known yet (a put-back from a copy, TS2 Extender).
   Nothing when no session was recorded or it wasn't close. */
async function memWarnHtml(query) {
  try {
    const r = await api(`/api/memorypeak?${query}`);
    return r?.peak?.near ? `<div class="cc-affects mem-warn">⚠ ${esc(r.gauge?.line || r.peak.warn)} ${esc((r.peak.warn || "").replace(/^.*?crash\. /, ""))}</div>` : "";
  } catch { return ""; }
}
/* (phase 4c) The one gate's report, shown the same way on every route into the game: what it refuses, the
   breaking-point line (the last session's measured peak plus what this adds), and notes. */
function gateHtml(g) {
  if (!g) return "";
  let h = "";
  if (g.problems?.length) h += `<div class="cc-affects">⚠ <b>The game would refuse part of ${g.problems.length === 1 ? "this" : "these"}:</b><ul>${g.problems.slice(0, 8).map(p => `<li>${esc(p)}</li>`).join("")}</ul></div>`;
  if (g.gauge?.line) h += `<div class="cc-affects${g.gauge.near ? " mem-warn" : ""}">${g.gauge.near ? "⚠ " : ""}${esc(g.gauge.line)}</div>`;
  for (const n of g.notes || []) h += `<p class="hint">${esc(n)}</p>`;
  return h;
}
async function ccUpdateRun(body) {
  try {
    const r = await api("/api/ccupdate", {instance: ccInst, action: "prepare", ...body});
    if (r.cancelled) return;
  } catch (e) { return toast(couldnt("get the update ready", e), true); }
  for (;;) {   // downloading, unpacking and checking: nothing in Downloads changes yet
    await new Promise(res => setTimeout(res, 900));
    if (!ccOpen()) return;   // (8.35) it carries on, and shows again when the check is opened
    try { ccSrc = await api(`/api/ccsources?instance=${ccInst}`); } catch { return; }
    ccUpdRedraw();
    if (ccSrc.update.state !== "running") break;
  }
  const u = ccSrc.update;
  if (u.state !== "ready") { if (u.state === "idle") toast("Stopped. Nothing in Downloads changed."); return; }
  const files = u.items.flatMap(it => it.replace.map(([rel]) => `<li>${esc(rel)} <small>(${esc(it.title)})</small></li>`).concat(it.add.map(([rel]) => `<li>${esc(rel)} <small>(new, ${esc(it.title)})</small></li>`)));
  if (!files.length) {
    await api("/api/ccupdate", {instance: ccInst, action: "cancel"}).catch(() => {});
    return toast(u.skipped.length ? `Nothing to install: ${u.skipped.join(" · ")}` : "Nothing to install: the update has no files the game uses.", true, 9000);
  }
  const probs = u.problems.length ? `<div class="cc-affects">⚠ <b>The check found ${u.problems.length} new problem${u.problems.length === 1 ? "" : "s"} with the update in:</b><ul>${u.problems.map(f => `<li>${esc(f.detail)}</li>`).join("")}</ul></div>` : `<p>✓ The full check found no new problems with the update in.</p>`;
  const mem = u.gate ? gateHtml(u.gate) : await memWarnHtml(`instance=${ccInst}`);
  const ok = await ask({title: `Install ${files.length} file${files.length === 1 ? "" : "s"}?`, ok: "Install", danger: !!u.problems.length || !!u.gate?.problems?.length,
    html: `<ul class="ask-list">${files.join("")}</ul>${probs}${mem}`
      + (u.skipped.length ? `<p class="hint">Not installed: ${esc(u.skipped.join(" · "))}</p>` : "")
      + `<p>The files they replace are set aside first (nothing is deleted), so <b>Undo</b> puts everything back. The game must be closed. When you next close the game, the tracker asks whether everything worked.</p>`});
  if (!ok) { await api("/api/ccupdate", {instance: ccInst, action: "cancel"}).catch(() => {}); ccRefresh(false); return; }
  let r;
  try { r = await ccBusy("Installing the update…", api("/api/ccupdate", {instance: ccInst, action: "install"}), false); } catch (e) { return toast(couldnt("install the update", e), true); }
  toast(`Installed ${r.installed.length} file${r.installed.length === 1 ? "" : "s"}${r.errors.length ? `; ${r.errors.length} couldn't be: ${r.errors.join(" · ")}` : ""}`, !!r.errors.length, 8000, {action: {label: "Undo", run: ccUndo}});
  ccCheck = null;
  await ccRecheck(ccInst);
}
/* Mods kept for good (they can't be downloaded again) and copies of the mod list (modarchive.py). Part 8 (P13):
   "backup" means only a neighbourhood's zip, so these are "Saved mod lists". */
let ccArch = null;
const mb = n => n >= 1e9 ? (n / 1e9).toFixed(1) + " GB" : Math.max(1, Math.round(n / 1e6)) + " MB";
/* Asked once, in the page: keep a copy of your mod list (and the mods)? */
function ccAskBackupHtml() {
  if (!ccArch || ccArch.choice != null || !ccLast?.report?.packages) return "";
  // (8.35) how big a copy of the mods would be, and a warning when it wouldn't leave 3 GB free
  const size = ccLast.report.size || 0, tight = ccArch.free != null && size > ccArch.free - 3e9;
  return `<div class="banner cc-ask" role="region" aria-label="Keep a saved mod list?"><div><b>Keep a saved mod list?</b> If something goes wrong with your Downloads folder, a copy of your mods and their list brings it back. It stays in the tracker's data folder until you delete it (under Saved mod lists on this page).`
    + (tight ? `<p class="cc-bad">⚠ A copy of your mods needs about ${mb(size)}, and the drive has ${mb(Math.max(0, ccArch.free))} free. Just the list is safer.</p>` : "")
    + `<div class="cc-change-btns"><button class="btn small primary" data-cc-bkchoice="files">Yes, my mod files and the list${size ? ` (about ${mb(size)})` : ""}</button><button class="btn small" data-cc-bkchoice="list">Just the list</button><button class="btn small" data-cc-bkchoice="no">No thanks</button></div></div></div>`;
}
async function ccBackupChoice(v) {
  try { await api("/api/ccarchive", {instance: ccInst, action: "choice", value: v}); } catch (e) { return toast(couldnt("save your choice", e), true); }
  toast(v === "files" ? "Copying your mods and their list" : v === "list" ? "Saving the list of your mods" : "No copy. You can make one under Saved mod lists at any time");
  setTimeout(() => ccRefresh(false), v === "no" ? 0 : 1500);
}
function ccArchiveHtml() {
  if (!ccArch) return "";
  const a = ccArch.archive, b = ccArch.backups, job = ccArch.job;
  let out = `<section class="cc-group cc-keep" id="ccArchive"><h3>Mod archive <span class="count">${a.length}</span></h3>`
    + `<p>Mods you set aside that can't be downloaded again (from another site, of unknown origin, or from a page that's gone) are kept here for good instead of being thrown away${a.length ? ` (${mb(a.reduce((n, e) => n + e.size, 0))})` : ""}.</p>`
    + (a.length ? `<ul class="cc-keep-list">` + a.map(e => `<li><b>${esc(e.name)}</b> <small class="hint">${esc(e.source ? e.source.title : "where it came from isn't known")} · kept ${esc(when(e.at))}${e.reason ? ` · ${esc(e.reason)}` : ""}</small>`
        + ` <button class="btn link small" data-arch-restore="${esc(e.id)}" title="Copy it back into Downloads; the kept copy stays, with Undo">Put back in Downloads</button>`
        + ` <button class="btn link small" data-arch-delete="${esc(e.id)}" data-arch-name="${esc(e.name)}">Delete</button></li>`).join("") + `</ul>` : `<p class="hint">Nothing here yet.</p>`)
    + `</section><section class="cc-group cc-keep" id="ccBackups"><h3>Saved mod lists <span class="count">${b.length}</span></h3>`
    + (job?.state === "running" ? `<div class="cc-busy">${progHtml(job.pct ?? null, job.files ? "Copying your mods and their list" : "Saving the list of your mods")}<button class="btn small" data-bk-stop>Stop</button></div>`
       : job?.state === "error" ? `<p class="cc-bad">⚠ ${esc(job.error)}</p>` : job?.state === "stopped" ? `<p class="hint">The copy was stopped. Nothing was kept from it.</p>` : "")
    + (b.length ? `<ul class="cc-keep-list">` + b.map(x => `<li><b>${esc(when(x.made))}</b> <small class="hint">${x.count} files · ${x.with_files ? `mods and list, ${mb(x.size)}` : "the list only"}</small>`
        + ` <button class="btn link small" data-bk-restore="${esc(x.name)}" data-bk-files="${x.with_files ? 1 : ""}">${x.with_files ? "Put back what's missing" : "What's missing now?"}</button>`
        + ` <button class="btn link small" data-bk-delete="${esc(x.name)}">Delete</button></li>`).join("") + `</ul>` : `<p class="hint">No saved lists yet.</p>`)
    + `<p class="cc-src-btns"><button class="btn small" data-bk-new="files">Copy my mods and the list now</button><button class="btn small" data-bk-new="list">Copy the list only</button>`
    + `<small class="hint">${ccArch.choice === "no" ? "You chose no automatic copy. " : ""}Saved lists stay until you delete them.</small></p></section>`;
  return out;
}
async function ccArchiveClick(e) {
  const t = e.target;
  const restore = t.closest("[data-arch-restore]");
  if (restore) {
    if (restore.disabled) return true;
    restore.disabled = true;   // (8.35) once, asked first every time, with Undo in the message
    const gate = await api("/api/gate", {instance: ccInst, route: "archive", id: restore.dataset.archRestore}).catch(() => null);
    const mem = gate ? ((gate.gauge?.near || gate.problems?.length) ? gateHtml(gate) : "") : await memWarnHtml(`instance=${ccInst}`);
    const name = restore.closest("li")?.querySelector("b")?.textContent || "it";
    if (!await ask({title: `Put ${name} back in Downloads?`, ok: "Put back", html: `<ul class="ask-list"><li>${esc(name)}</li></ul><p>The game must be closed. Undo takes it out again.</p>${mem}`})) { restore.disabled = false; return true; }
    try { const r = await ccBusy("Putting it back…", api("/api/ccarchive", {instance: ccInst, action: "archive_restore", id: restore.dataset.archRestore}), false); toast(`Put back ${r.installed.join(", ")}`, false, 9000, {action: {label: "Undo", run: ccUndo}}); }
    catch (err) { restore.disabled = false; return toast(couldnt("put it back", err), true); }
    await ccRecheck(ccInst); return true;
  }
  const del = t.closest("[data-arch-delete]");
  if (del) {
    if (!await ask({title: `Delete ${del.dataset.archName}?`, danger: true, ok: "Delete", html: "<p>It can't be downloaded again, so this is the tracker's last copy. It goes to the Recycle Bin (you can still get it back from there until it's emptied).</p>"})) return true;
    try { await api("/api/ccarchive", {instance: ccInst, action: "archive_delete", id: del.dataset.archDelete}); } catch (err) { return toast(couldnt("delete it", err), true); }
    ccRefresh(false); return true;
  }
  const bkNew = t.closest("[data-bk-new]");
  if (bkNew) {
    try { await api("/api/ccarchive", {instance: ccInst, action: "backup", files: bkNew.dataset.bkNew === "files"}); } catch (err) { return toast(couldnt("start the copy", err), true); }
    toast("Making a copy…"); setTimeout(() => ccRefresh(false), 1500); return true;
  }
  if (t.closest("[data-bk-stop]")) {
    t.closest("[data-bk-stop]").disabled = true;
    try { await api("/api/ccarchive", {instance: ccInst, action: "backup_stop"}); } catch (err) { toast(couldnt("stop the copy", err), true); }
    return true;
  }
  const bkDel = t.closest("[data-bk-delete]");
  if (bkDel) {
    if (!await ask({title: "Delete this saved mod list?", danger: true, ok: "Delete", html: "<p>It goes to the Recycle Bin.</p>"})) return true;
    try { await api("/api/ccarchive", {instance: ccInst, action: "delete_backup", name: bkDel.dataset.bkDelete}); } catch (err) { return toast(couldnt("delete it", err), true); }
    ccRefresh(false); return true;
  }
  const bkRes = t.closest("[data-bk-restore]");
  if (bkRes) {
    let miss;
    try { miss = (await api(`/api/ccarchive?instance=${ccInst}&missing=${encodeURIComponent(bkRes.dataset.bkRestore)}`)).missing; } catch (err) { return toast(couldnt("read the copy", err), true); }
    const list = miss.slice(0, 20).map(r => `<li>${esc(r[0])}</li>`).join("") + (miss.length > 20 ? `<li>…and ${miss.length - 20} more</li>` : "");
    if (!miss.length) { toast("Nothing's missing: everything in that copy is in Downloads."); return true; }
    if (!bkRes.dataset.bkFiles) {
      await ask({title: `${miss.length} file${miss.length === 1 ? " is" : "s are"} missing or different now`, info: true, html: `<ul class="ask-list">${list}</ul><p>This copy only has the list, so the tracker can't put them back, but it tells you what to look for.</p>`});
      return true;
    }
    if (!await ask({title: `Put back ${miss.length} file${miss.length === 1 ? "" : "s"}?`, ok: "Put back",
        html: `<ul class="ask-list">${list}</ul><p>From the copy of ${esc(bkRes.dataset.bkRestore)}. A file there now with the same name is set aside first, so <b>Undo</b> reverses this too. The game must be closed.</p>${await memWarnHtml(`instance=${ccInst}`)}`})) return true;
    try { const r = await api("/api/ccarchive", {instance: ccInst, action: "restore_backup", name: bkRes.dataset.bkRestore}); toast(`Put back ${r.installed.length} file${r.installed.length === 1 ? "" : "s"}.${r.not_put_back?.length ? ` ${r.not_put_back.length} other file${r.not_put_back.length === 1 ? " was" : "s were"} left out.` : ""}`, false, 9000, {action: {label: "Undo", run: ccUndo}}); }
    catch (err) { return toast(couldnt("put the files back", err), true); }
    await ccRecheck(ccInst); return true;
  }
  return false;
}
/* A one-click fix for the findings that have an obvious one (it only ever sets files aside, or with Make smaller puts
   in a copy with smaller textures; Undo puts them back). Make smaller shows only once it's switched on (phase 4c). */
let ccShrinkOn = false;
function ccFixHtml(f) {
  if (f.kind === "big_texture" && ccShrinkOn && f.files.length === 1)
    return `<p class="cc-fix"><button class="btn small" data-cc-shrink="${esc(f.files[0])}" title="A copy with smaller textures; Undo brings the original back">Make smaller</button></p>`;
  if (f.extra?.length) return `<p class="cc-fix"><button class="btn small" data-cc-fix="${esc(JSON.stringify(f.extra))}" data-cc-why="extra copies">Set aside the ${f.extra.length} extra cop${f.extra.length === 1 ? "y" : "ies"}</button></p>`;
  if (["broken", "wrong_game", "sims2pack", "archive", "program", "missing_mesh"].includes(f.kind) && f.files.length)
    return `<p class="cc-fix"><button class="btn small" data-cc-fix="${esc(JSON.stringify(f.files))}" data-cc-why="${esc(CC_KIND[f.kind]?.[0] || f.kind)}">Set aside${f.files.length === 1 ? "" : ` all ${f.files.length}`}</button></p>`;
  return "";
}
/* While set aside or Undo runs (the first change records every file in Downloads, which takes a while in a big
   folder): a bar at the top of the report, and for set aside a Stop that works until the first file moves. */
async function ccBusy(first, promise, stoppable, inst = ccInst, host = $("#ccBody")) {   // host: (8.35) Tracker's changes or the notice
  const box = document.createElement("div"), bar = document.createElement("div");
  box.className = "cc-busy";
  box.append(bar);
  if (stoppable) {
    const b = document.createElement("button");
    b.className = "btn small"; b.textContent = "Stop";
    b.addEventListener("click", () => { b.disabled = true; api("/api/mods", {instance: inst, action: "stop"}).catch(() => {}); });
    box.append(b);
  }
  host?.prepend(box);
  try { return await withProgress(`mods:${inst}`, bar, first, promise); } finally { box.remove(); }
}
/* Set files aside: only on a click, only with the game closed; a file a neighbourhood uses needs a second, clear yes. */
async function ccAside(files, why, then) {   // then: (8.35) run once they're set aside, before the report is drawn again
  // (Phase 5, P8) photo Sims wearing one of these: named on the file, as they'll show the closest game item instead
  let wearing = {};
  if (window.Studio && ccLast?.folder) {
    try { wearing = (await api("/api/studio/photosims/wearing", {folder: ccLast.folder, files: files.slice(0, 500)})).wearing || {}; } catch { /* not said */ }
  }
  const worn = f => (wearing[f] || []).map(w => `${esc(w.name)} (a photo Sim) wears this ${w.what === "hair" ? "hair" : "outfit"}; they'll show the closest game ${w.what === "hair" ? "hair" : "clothes"} instead.`).join(" ");
  const list = files.slice(0, 12).map(x => `<li>${esc(x)}${worn(x) ? `<br><small>${worn(x)}</small>` : ""}</li>`).join("") + (files.length > 12 ? `<li>…and ${files.length - 12} more</li>` : "");
  if (!await ask({title: `Set aside ${files.length === 1 ? "this file" : `${files.length} files`}?`,
      html: `<ul class="ask-list">${list}</ul><p>${files.length === 1 ? "It moves" : "They move"} out of your Downloads folder into the tracker's set-aside folder: nothing is deleted. Before the first change the tracker records every file in Downloads, so <b>Undo</b> puts everything back exactly. The game must be closed.</p>`,
      ok: "Set aside"})) return;
  const aside = more => ccBusy("Setting files aside…", api("/api/mods", {instance: ccInst, action: "aside", files, reason: why || "", ...more}), true)
    .catch(e => { if (e.status === 409 && e.body?.used) return {used: e.body.used}; toast(couldnt("set the files aside", e), true); return null; });
  let j = await aside({});
  if (!j) return;
  if (j.used) {
    const who = Object.entries(j.used).map(([file, u]) => `<li><b>${esc(file)}</b>: ${esc(u.sims.slice(0, 10).map(([h, n]) => `${n} (${h})`).concat(u.lots.slice(0, 10).map(([h, l, o]) => `${o} on ${l}, or was (${h})`)).join(", "))}</li>`).join("");
    if (!await ask({title: "Your neighbourhoods use these files", danger: true, ok: "Set aside anyway",
        html: `<ul class="ask-list">${who}</ul><p>Without them, those Sims lose that hair or clothing in game (the game picks something else) and the objects vanish from their lots. <b>Undo</b> brings the files back, but if you play and save in between, the game may already have changed those Sims and lots.</p>`})) return;
    j = await aside({confirm_used: true});
    if (!j || j.used) return;
  }
  if (j.stopped) return toast("Stopped. Nothing was moved.");
  toast(`Set aside ${j.moved} file${j.moved === 1 ? "" : "s"}`, false, 9000, {action: {label: "Undo", run: ccStepUndo(j, j.moved)}});
  await then?.();
  await ccRecheck();
}
/* (phase 4c) Make smaller: what would change first (read only), then on a yes a copy with smaller textures goes in
   through the change set, the original kept; Undo brings it back. The game must be closed. */
const SHRINK_WHY = {big: "very large", odd: "sides the game can't shrink", "no mips": "no smaller sizes"};
async function ccShrink(file) {
  let p;
  try { p = (await api("/api/shrink", {instance: ccInst, file})).plan; }
  catch (e) { return toast(couldnt("look at this file's textures", e), true); }
  if (!p.textures.length) return toast("Nothing in this file needs smaller textures.");
  const mb = n => (n / 1048576).toFixed(1);
  const list = p.textures.slice(0, 12).map(t => `<li>${esc(t.name || "texture")}: ${t.width}×${t.height} to ${t.new_width}×${t.new_height}${t.new_format ? `, saved as ${esc(t.new_format)}` : ""} (${esc(SHRINK_WHY[t.why] || t.why)})</li>`).join("")
    + (p.textures.length > 12 ? `<li>…and ${p.textures.length - 12} more</li>` : "");
  if (!await ask({title: "Make this file's textures smaller?",
      html: `<p><b>${esc(file)}</b></p><ul class="ask-list">${list}</ul><p>Its textures go from ${mb(p.bytes_before)} MB to ${mb(p.bytes_after)} MB. The original moves to the tracker's set-aside folder and <b>Undo</b> brings it back. The game must be closed.${p.textures.some(t => t.remade) ? " Some textures have to be made again, which can take a minute or two." : ""}</p>`,
      ok: "Make smaller"})) return;
  let j;
  try { j = await ccBusy("Making the textures smaller…", api("/api/shrink", {instance: ccInst, file, go: true}), false); }
  catch (e) { return toast(couldnt("make the textures smaller", e), true); }
  if (!j.done) return toast("Nothing in this file needed smaller textures.");
  toast("Made smaller", false, 9000, {action: {label: "Undo", run: ccStepUndo(j, j.steps || 0)}});
  await ccRecheck(ccInst);
}
/* The open change set, at the top of the report: what was set aside, Undo, and "It works". */
let ccMods = null;
/* (242) What a set with nothing set aside keeps, by its kinds of change. */
const ccKept = (added, ren) => added && ren ? "the changes" : added ? `the new file${added === 1 ? "" : "s"}` : `the new name${ren === 1 ? "" : "s"}`;
function ccModsHtml() {
  const o = ccMods?.open;
  if (!o || !o.actions.length || ccMods.searching) return "";   // (241) every step taken back: nothing to say   // (a round of finding the troublemaker has its own box)
  const n = o.actions.filter(a => a.kind === "aside").length, added = o.actions.filter(a => a.kind === "install").length,
    ren = o.actions.filter(a => a.kind === "rename").length;
  const did = [ren ? `set ${ren} file${ren === 1 ? "" : "s"} to load last` : "", added ? `installed ${added} file${added === 1 ? "" : "s"}` : "",
    n ? `set aside ${n} file${n === 1 ? "" : "s"}` : ""].filter(Boolean);
  return `<div class="banner cc-changes" role="status">${ic("info")} <div><b>You ${did.length > 1 ? did.slice(0, -1).join(", ") + " and " + did.at(-1) : did[0]} on ${esc(when(o.made))}.</b> `
    + (n ? `${n === 1 ? "The file set aside is" : "Files set aside are"} kept in <code>${esc(o.folder)}</code>, so nothing is lost.`
      : added ? `Undo takes ${added === 1 ? "the new file" : "the new files"} out again${ren ? " and puts every name back" : ""}.` : "Undo puts every name back.")
    + ` ${ccMods.played ? `You've played since: if everything looked right, ${n ? "empty the set-aside folder" : `keep ${ccKept(added, ren)}`}.` : "Play a little to check everything looks right, then come back here (the tracker asks when the game closes)."}`
    + `<div class="cc-change-btns"><button class="btn small" data-cc-undo>Undo: put everything back</button><button class="btn small primary" data-cc-works>Everything works: ${n ? "empty the set-aside folder" : `keep ${ccKept(added, ren)}`}</button></div></div></div>`;
}
/* (phase 4c) Find the troublemaker by halves: half the suspects set aside each round through the change set, the
   player plays and says whether the problem still happens; everything goes back at the end or on Stop. */
let ccHalves = null;
function ccHalvesHtml() {
  const h = ccHalves;
  if (!h) return `<p class="hint cc-halves-start">Something wrong in the game that the check doesn't explain? <button class="btn small" data-halves="start">Find the problem file</button></p>`;
  const left = h.left_out ? ` ${h.left_out} file${h.left_out === 1 ? "" : "s"} your neighbourhoods use ${h.left_out === 1 ? "wasn't" : "weren't"} searched.` : "";
  const unsaved = h.used && !h.result ? " Files your neighbourhoods use are in this search, so don't save until it ends." : "";
  if (h.result === "found") return `<div class="banner cc-changes" role="status">${ic("info")} <div><b>Found it: ${esc(h.file)}.</b> The problem went away when this file was set aside. Everything is back in Downloads.${left}`
    + `<div class="cc-change-btns"><button class="btn small primary" data-cc-fix="${esc(JSON.stringify([h.file]))}" data-cc-why="the problem file">Set aside</button><button class="btn small" data-halves="stop">Done</button></div></div></div>`;
  if (h.result === "not_here") return `<div class="banner cc-changes" role="status">${ic("info")} <div><b>It isn't one of these files.</b> The problem still happened with each of them set aside, so it's probably something else, such as a game mod, a save or the game itself. Everything is back in Downloads.${left}`
    + `<div class="cc-change-btns"><button class="btn small" data-halves="stop">Done</button></div></div></div>`;
  return `<div class="banner cc-changes" role="status">${ic("info")} <div><b>Finding the problem file: round ${h.round + 1}.</b> ${h.aside.toLocaleString()} of ${h.suspects.toLocaleString()} suspect files ${h.aside === 1 ? "is" : "are"} set aside, kept safe in the tracker's folder. Play until you'd expect the problem, close the game, then say what happened. About ${h.rounds_left} round${h.rounds_left === 1 ? "" : "s"} left.${left}${unsaved}`
    + `<div class="cc-change-btns"><button class="btn small" data-halves="still">It still happens</button><button class="btn small" data-halves="gone">It's gone</button><button class="btn small" data-halves="stop">Stop: put everything back</button></div></div></div>`;
}
async function ccHalvesDo(what) {
  let body = {instance: ccInst, action: what === "still" || what === "gone" ? "answer" : what};
  if (what === "still" || what === "gone") body.still = what === "still";
  if (what === "start") {
    if (!await ask({title: "Find the problem file?",
        html: `<p>The tracker sets half of your Downloads files aside. You play, close the game and say whether the problem still happens; then it halves again. About ten rounds find one file in a thousand.</p><p>Files your neighbourhoods use stay in. Nothing is deleted, and Stop puts everything back. The game must be closed.</p><p><label><input type="checkbox" id="halvesNew"> Only files added since your last game without a crash</label></p>`
          + `<p><label><input type="checkbox" id="halvesUsed"> Also search files your neighbourhoods use</label><br><span class="hint">While those are set aside, don't save: Sims and lots would lose what they use.</span></p>`,
        ok: "Start"})) return;
    body.scope = $("#halvesNew")?.checked ? "new" : "all";
    if ($("#halvesUsed")?.checked) body.include_used = true;
  }
  if (what === "stop" && ccHalves && !ccHalves.result && !await ask({title: "Stop and put everything back?", ok: "Stop", html: "<p>Every file set aside for the search goes back into Downloads. The game must be closed.</p>"})) return;
  let r;
  try { r = await ccBusy(what === "stop" ? "Putting everything back…" : "Setting the next half aside…", api("/api/halves", body), false); }
  catch (e) { ccHalves = e.body && "halves" in e.body ? e.body.halves : ccHalves; return toast(couldnt(what === "stop" ? "put everything back" : "set the next half aside", e), true); }
  ccHalves = r.halves;
  if (r.halves?.result === "found") toast(`Found it: ${r.halves.file}`, false, 9000);
  await ccRecheck(ccInst);
}
/* (8.37, item 20) A message's Undo takes back only its own steps (the newest `added` of the open set), while they're
   still the newest; otherwise the server says so and Undo at the top puts everything back. */
function ccStepUndo(j, added) {
  const upto = j?.open?.actions?.length || 0, since = upto - added, inst = ccInst;
  if (!added || since < 0) return () => ccUndo(inst);
  return async () => {
    let r;
    try { r = await ccBusy("Undoing…", api("/api/mods", {instance: inst, action: "take_back", since, upto}), false, inst); }
    catch (e) { toast(couldnt("take it back", e), true); await ccRecheck(inst); return; }
    toast(r.taken === 1 ? "Undone" : `Undone: ${r.taken} files`);
    await ccRecheck(inst);
  };
}
/* After a change: the check runs again, and the report stays on screen with a slim "Checking again…" line. */
let ccQuiet = false;
async function ccRecheck(inst = ccInst) {
  ccQuiet = true;
  try { await api("/api/ccscan", {instance: inst}); } catch {}
  return ccRefresh(false);
}
/* What Undo puts back, file by file. An Undo in a message undoes the whole open change set, which can hold more than
   the change the message was about, so every Undo names what goes first (owner, 20 Dec). A file set aside and one put
   in at the same place (an update, Make smaller) are one line. */
function ccUndoLines(actions) {
  const name = p => esc(String(p || "").split(/[\\/]/).pop()), by = new Map();
  for (const a of actions) {
    const k = (a.kind === "rename" ? a.new : a.rel || "").toLowerCase();
    by.set(k, [...(by.get(k) || []), a]);
  }
  return [...by.values()].map(g => {
    const kinds = new Set(g.map(a => a.kind)), a = g[0];
    if (kinds.has("aside") && kinds.has("install")) return `${name(a.rel)}: back as it was before`;
    if (a.kind === "rename") return `${name(a.new)}: back to its old name, ${name(a.rel)}`;
    return a.kind === "install" ? `${name(a.rel)}: taken out of Downloads` : `${name(a.rel)}: back into Downloads`;
  });
}
/* Undo of one game folder's open change set, from the Downloads check, Tracker's changes or the notice after play
   (8.35: one confirm, one progress bar and one message for all three). later: "Ask me after next time" instead of
   Cancel; open: the set when it's known already. Returns true once it's undone. */
async function ccUndo(inst = ccInst, {host, later, open} = {}) {
  let o = open || null;
  if (!o) try { o = (await api(`/api/mods?instance=${inst}`)).open; } catch (e) { return toast(couldnt("put everything back", e), true); }
  if (!o?.actions?.length) { toast("There's nothing left to undo."); return ccRefresh(false); }
  const lines = ccUndoLines(o.actions), shown = lines.slice(0, 10);
  const more = lines.length > shown.length ? `<li>and ${lines.length - shown.length} more</li>` : "";
  if (!await ask({title: lines.length === 1 ? "Undo this change?" : `Undo all ${lines.length} changes?`, ...(later ? {ok: "Put everything back", no: "Ask me after next time"} : {ok: "Undo"}),
    html: `<p>${lines.length === 1 ? "This goes back" : `Everything changed since ${esc(when(o.made))} goes back together`}, exactly as it was. The game must be closed.</p><ul>${shown.map(x => `<li>${x}</li>`).join("")}${more}</ul>`})) {
    if (later) api("/api/mods", {instance: inst, action: "later"}).catch(e => toast(couldnt("save your answer", e), true));
    return;
  }
  let r;
  try { r = await ccBusy("Putting everything back…", api("/api/mods", {instance: inst, action: "undo"}), false, inst, host); } catch (e) { return toast(couldnt("put everything back", e), true); }
  toast(`Put back ${r.restored} file${r.restored === 1 ? "" : "s"}` + (r.differences?.length ? `. ${r.differences.join(" · ")}` : ". Downloads is exactly as it was."), !!r.differences?.some(x => /missing|changed/.test(x)), 9000);
  await ccRecheck(inst);
  return true;
}
/* "Everything works": the open set closes (the set-aside folder emptied), asked first wherever it's pressed (8.35:
   the notice after play and Tracker's changes asked nothing). Returns true once it's done. */
async function ccWorks(inst = ccInst, open = null) {
  let o = open || (inst === ccInst && ccOpen() ? ccMods?.open : null);
  if (!o) try { o = (await api(`/api/mods?instance=${inst}`)).open; } catch (e) { return toast(couldnt("clear them", e), true); }
  const kinds = k => (o?.actions || []).filter(a => a.kind === k).length, kept = ccKept(kinds("install"), kinds("rename"));
  if (!kinds("aside")) {   // nothing was moved out, so there's nothing to clear: the set just closes, keeping the new names
    if (!await ask({title: `Keep ${kept}?`, ok: "Keep", html: `<p>Everything stays as it is now, and this can no longer be undone here. You can still ${kinds("install") ? "set files aside" : "rename files yourself"} at any time.</p>`})) return;
    try { await api("/api/mods", {instance: inst, action: "confirm"}); } catch (e) { return toast(couldnt(`keep ${kept}`, e), true); }
    toast(`Kept ${kept}`, false, 6000);
    ccRefresh(false);
    return true;
  }
  if (!await ask({title: "Empty the set-aside folder?", ok: "Empty it", html: "<p>Files you can download again from their Mod The Sims page go to the Recycle Bin. Anything that can't be downloaded again (from another site, of unknown origin, or from a page that's gone) is kept for good in the Mod archive instead. This change can no longer be undone.</p>"})) return;
  let r;
  try { r = await api("/api/mods", {instance: inst, action: "confirm"}); } catch (e) { return toast(couldnt("clear them", e), true); }
  toast(r.kept ? `Done. ${r.kept} file${r.kept === 1 ? " that can't" : "s that can't"} be downloaded again ${r.kept === 1 ? "is" : "are"} kept in the Mod archive${ccOpen() ? "" : " (in the Downloads check)"}.` : "Set-aside folder emptied (to the Recycle Bin)", false, 7000);
  ccRefresh(false);
  return true;
}
/* Something may pop up by itself only when it's calm: not in the first two minutes, not while the window is hidden,
   you're typing, the game is open, or another dialog, the finder or a tour is up. Otherwise it waits as a notice. */
const PAGE_LOADED = Date.now();
function calm() {
  const a = document.activeElement;
  const typing = !!a && a.matches("input:not([type=checkbox]):not([type=radio]):not([type=button]), textarea, select, [contenteditable]");
  return Date.now() - PAGE_LOADED > 120e3 && !document.hidden && !typing && !gameOpen && !tour && !$("#ask").open && !$("#finder").open;
}
/* Something other than the player is changing this neighbourhood (a birth or a growing-up in a household nobody
   played, which only a mod such as story progression can do): said once per neighbourhood, as a notice. */
const offSeen = () => !!data?.offscreen_seen && data?.prefs?.offscreen_changes !== "off";
function renderOffNote() {
  const box = $("#offNote");
  if (!box) return;
  if (!data?.offscreen_seen || store.get("offTold:" + current, false)) { box.hidden = true; box.innerHTML = ""; return; }
  box.innerHTML = `<span><b>Some households in ${esc(data.name)} changed while nobody was playing them</b>, so a mod such as story progression may be doing this. `
    + `The tracker labels these changes in the Timeline and leaves births like that out of challenge scores.</span>`
    + `<button class="btn small primary" type="button" data-off="ok">Got it</button><button class="btn small" type="button" data-off="more">More about this</button>`;
  box.hidden = false;
}
$("#offNote").addEventListener("click", e => {
  const b = e.target.closest("[data-off]");
  if (!b) return;
  store.set("offTold:" + current, true);
  renderOffNote();
  if (b.dataset.off === "more") openPanel({kind: "health"});
});
function offscreenHtml() {
  if (!data?.offscreen_seen) return "";
  const on = data.prefs?.offscreen_changes !== "off";
  return `<h3 class="sec">Changes while nobody was playing</h3><p style="margin-top:0">On ${esc(when(data.offscreen_seen))} the tracker first saw a household in ${esc(data.name)} have a baby or grow up while nobody was playing it. The game doesn't do that by itself, so a mod (such as story progression) is probably changing your neighbourhood.${data.time_mods?.names?.length ? ` This game has ${esc(data.time_mods.names.join(" and "))}, which can do it too.` : ""}</p>`
    + `<label class="switch"><input type="checkbox" data-offscreen-switch ${on ? "checked" : ""}> Leave births in households nobody was playing out of challenge scores</label>`
    + `<p class="hint">Either way, the Timeline labels changes that happened while a household wasn't being played.</p>`;
}
document.addEventListener("change", async e => {
  const el = e.target.closest?.("[data-offscreen-switch]");
  if (!el) return;
  try { await setPref("offscreen_changes", el.checked ? null : "off"); loadChallenges(); toast(el.checked ? "Those births are left out of challenge scores" : "Those births count in challenge scores again"); }
  catch (err) { el.checked = !el.checked; toast(couldnt("save", err), true); }
});
/* When the game closes after a change, ask once whether everything worked (any game folder). It's a notice with
   the two answers, so it never jumps up by itself. */
let modsAsking = false, modsPending = null;
async function askAfterPlay() {
  if (modsAsking || trackerClosed) return;
  let res;
  try { res = await api("/api/mods/pending"); } catch { return; }
  modsPending = (!gameOpen && res.pending?.[0]) || null;
  const box = $("#modsAsk");
  if (!modsPending) { box.hidden = true; box.innerHTML = ""; box._asked = ""; return; }
  const n = modsPending.open.actions.length, of = k => modsPending.open.actions.filter(a => a.kind === k).length;
  const html = modsPending.undoing ? `<span class="ic-slot" data-ic="question_circle" aria-hidden="true"></span><span><b>Putting your custom content back didn't finish.</b> `
    + `The tracker stopped partway${instances.length > 1 ? ` in ${esc(modsPending.game)}` : ""}, so some files may still be set aside.</span>`
    + `<button class="btn small primary" type="button" data-mods-ask="finish">Finish putting them back</button>`
    : `<span class="ic-slot" data-ic="question_circle" aria-hidden="true"></span><span><b>Did everything work in the game?</b> `
    + `You changed ${n} custom content file${n === 1 ? "" : "s"} on ${esc(when(modsPending.open.made))}${instances.length > 1 ? ` in ${esc(modsPending.game)}` : ""}, and you've played since.</span>`
    + `<button class="btn small primary" type="button" data-mods-ask="yes">${of("aside") ? "Yes, empty the set-aside folder" : `Yes, keep ${ccKept(of("install"), of("rename"))}`}</button><button class="btn small" type="button" data-mods-ask="no">No, or not sure…</button>`;
  if (box._asked !== html) { box.innerHTML = html; box._asked = html; drawIcons(box); }   // drawIcons changes innerHTML (PG6)
  box.hidden = false;
}
$("#modsAsk").addEventListener("click", e => { const b = e.target.closest("[data-mods-ask]"); if (b) modsAnswer(b.dataset.modsAsk === "yes", b.dataset.modsAsk === "finish"); });
async function modsAnswer(works, finish) {
  const p = modsPending;
  if (!p || modsAsking) return;
  modsAsking = true;
  try {
    if (finish) {
      const r = await api("/api/mods", {instance: p.instance, action: "undo"});
      toast(`Finished: put back ${r.restored} more file${r.restored === 1 ? "" : "s"}.`, false, 6000);
      return;
    }
    // (8.35) the same confirm, list of files and message as in the Downloads check
    if (works) await ccWorks(p.instance, p.open);
    else await ccUndo(p.instance, {later: true, host: $("#modsAsk"), open: p.open});
  } catch (e) { toast(couldnt("finish putting them back", e), true); } finally { modsAsking = false; askAfterPlay(); }
}
if (!studioWin) { setTimeout(askAfterPlay, 4000); setInterval(askAfterPlay, 60e3); }
/* Who'd notice if a file went: Sims wearing its hair or clothes, lots with its objects (see ccdeps.py). */
const ccUsed = x => ccLast?.report?.used_by?.[x];
/* Made in Studio (Make for the game), from its record of what it made; "changed" when the file isn't the one it wrote. */
function ccMadeChip(x) {
  const m = ccLast?.report?.made?.[x];
  if (!m) return "";
  return ` <small class="cc-used" title="${esc(m.what || "")}">${m.changed ? "made in Studio, changed since" : "made in Studio"}</small>`;
}
function ccUsedChip(x) {
  const u = ccUsed(x);
  if (!u) return "";
  const bits = [u.sims.length ? `worn by ${u.sims.length} Sim${u.sims.length === 1 ? "" : "s"}` : "", u.lots.length ? `on ${u.lots.length} lot${u.lots.length === 1 ? "" : "s"} (or was)` : ""].filter(Boolean);
  const tip = u.sims.map(([h, n]) => `${n} (${h})`).concat(u.lots.map(([h, l, o]) => `${o} on ${l}, or was (${h})`)).slice(0, 30).join(", ");
  return ` <small class="cc-used" title="${esc(tip)}">${bits.join(" · ")}</small>`;
}
function ccAffectsHtml(files) {
  const used = files.filter(ccUsed);
  if (!used.length) return "";
  const lines = used.map(x => { const u = ccUsed(x);
    return `<li><b>${esc(x)}</b>: ${esc(u.sims.slice(0, 8).map(([h, n]) => `${n} (${h})`).concat(u.lots.slice(0, 8).map(([h, l, o]) => `${o} on ${l} (${h})`)).join(", "))}`
      + (u.sims.length + u.lots.length > 16 ? " and more" : "") + `</li>`; }).join("");
  return `<div class="cc-affects" role="note">⚠ <b>Your neighbourhoods use ${used.length === 1 ? "this file" : "some of these files"}.</b> Taking ${used.length === 1 ? "it" : "them"} out changes them in game: Sims lose that hair or clothing (the game picks something else), and its objects vanish from any lot they're still on (the tracker can see a lot has had one, not always whether it still does). Keep ${used.length === 1 ? "it" : "them"} unless you're sure.<ul>${lines}</ul></div>`;
}
function ccEmpty(st) {
  return `<div class="banner good">✓ <div><b>No custom content in this game.</b> There's no Downloads folder in ${esc(st.game)}, so nothing to check.</div></div>`
    + `<p class="hint">Custom content (.package files, often downloaded as .zip or .rar) goes in a folder called <b title="${esc(st.folder)}">Downloads</b>, next to this game's <i>Neighborhoods</i> folder. Once there's some, this page checks it all, says what each file is, and lets you tidy and update it, with Undo.</p>`
    + `<p><button class="btn small" type="button" data-cc-tour>Take the Downloads check tour</button></p>`
    + ccSimsHtml() + gmStatusHtml(st.game_mods) + ccGameModsHtml(st.game_mods);   // mods next to the game's program are there with or without a Downloads folder
}
document.addEventListener("click", e => { if (e.target.closest("[data-cc-tour]")) { $("#ccClose")?.click(); startTour("cc"); } });
/* Game stability (stability.py, /api/stability): the memory limit, pink soup and graphics memory, and the last crash
   explained from the game's own crash report. It only reads. While the game runs it shows what was read before. */
let ccStab = null;
const stabCache = {};   // game folder (instance) -> the last answer, for Today and the Save check
const STAB_SURE = {sure: "certain", likely: "likely", possible: "possible"};
const STAB_LVL = {problem: "Problem", note: "Worth a look", info: "For your information", ok: "Fine"};
const stabGb = n => n < 2 ** 30 ? Math.max(1, Math.round(n / 2 ** 20)).toLocaleString() + " MB" : (n / 2 ** 30).toFixed(1) + " GB";
const stabSize = n => n >= 1e9 ? (n / 1e9).toFixed(1) + " GB" : Math.max(1, Math.round(n / 1e6)) + " MB";
/* ", on Goth Residence (Pleasantview)" for a report; ", 5 minutes after it started" for a dump, which doesn't say where. */
// (Phase 5, P15) a crash dump doesn't say where; the Live link's visit that the crash ended does
const stabVisit = v => `${v.lot ? `, on ${esc(v.lot)}` : ""} while the ${esc(v.household)} household was played${v.hood ? ` (${esc(v.hood)})` : ""}`;
const stabWhere = c => c.where ? `, ${esc(c.where)}` : c.visit ? stabVisit(c.visit) : c.ran >= 60 ? `, ${Math.round(c.ran / 60)} minute${Math.round(c.ran / 60) === 1 ? "" : "s"} after it started`
  : c.ran != null ? ", less than a minute after it started" : "";
const stabDay = t => { const d = dayName(t); return d === "Today" || d === "Yesterday" ? d.toLowerCase() : "on " + d; };
async function stabLoad(inst) {
  const s = await api(`/api/stability?instance=${inst}`);
  stabCache[inst] = s;
  return s;
}
/* The newest crash still worth mentioning (in the last 30 days), or null. */
const stabRecent = s => s?.last?.recent ? s.last : null;
function stabSeen(inst, file) {
  if (stabCache[inst]) stabCache[inst].seen = file;
  return api("/api/stability", {instance: inst, seen: file}).catch(() => {});
}
/* The running game's memory in use, read from Windows (at most every 30 seconds): a row like the others. */
function stabMemHtml(m) {
  if (!m) return "";
  const near = m.near;
  return stabRowHtml({id: "memory_now", level: near ? "problem" : "ok", sure: near ? "likely" : "sure",
    title: `Memory in use now: ${stabGb(m.mb * 2 ** 20)} of ${m.limit_mb / 1024} GB`,
    detail: near ? "The game is close to the most memory it can use, so it may crash soon."
      : "Read from Windows just now. The game crashes if this reaches its limit.",
    advice: near ? "Save now, then quit and start the game again: it frees the memory. Fewer custom content files use less." : ""})
    .replace("</div><small", `<p><button class="btn small" type="button" data-stab-mem>Read again</button></p></div><small`);
}
/* (Phase 3.2) The last play session's highest memory, kept for each game: the figure the warnings go by. (phase 4c)
   With the breaking-point line for what's arrived in Downloads since that session (the one gate's estimate). */
function stabPeakHtml(p, since) {
  if (!p) return "";
  const long = p.start && p.seen > p.start ? Math.round((p.seen - p.start) / 60) : 0;
  const span = long ? `${stabDay(p.start)}, ${long >= 60 ? `${Math.floor(long / 60)} h ${long % 60} min` : `${long} min`}` : p.start ? stabDay(p.start) : "";
  const g = since?.count ? since.gate?.gauge : null, near = p.near || !!g?.near;
  return stabRowHtml({id: "memory_peak", level: near ? "problem" : "ok", sure: "sure",
    title: `Last session: the most was ${stabGb(p.mb * 2 ** 20)} of ${p.limit_mb / 1024} GB`,
    detail: (span ? `Played ${span}. ` : "")
      + (g ? `Since then, ${since.count} file${since.count === 1 ? " was" : "s were"} added to Downloads. ${g.line}` : "Make for the game and mod installs add what they'd bring to this figure, to show how close the game would come to its limit."),
    advice: near ? (p.warn || "").replace(/^.*?crash\. /, "") || "Take out large custom textures, or set Material Detail to Medium in the game's Options." : ""});
}
/* Object error logs (written only with testingcheats on), explained by the server (objecterrors.py): the same error
   told once, what it means, which of the player's files change what it was running, and the game's own words behind
   Details. An answer kept by an older version has no "logs", so it isn't drawn. */
function stabObjHtml(list) {
  list = (list || []).filter(o => o.logs);
  if (!list.length) return "";
  const n = list.reduce((sum, o) => sum + o.count, 0), files = list.some(o => o.files.length);
  const and = names => names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names.at(-1);
  const who = o => and(o.people > o.who.length ? [...o.who, `${o.people - o.who.length} more`] : o.who);
  const items = list.map(o => `<li><b>${esc(o.why || o.error || "An error the tracker can't read")}</b>`
    + `<small class="hint">${[who(o) && esc(who(o)), o.hood && esc(o.hood), o.count > 1 ? `${o.count} times, last seen ${esc(stabDay(o.t))} at ${esc(clock(o.t))}` : `${esc(stabDay(o.t))} at ${esc(clock(o.t))}`].filter(Boolean).join(" · ")}</small>`
    + `<p>${esc(o.verdict)}</p>`
    + `<details><summary>Details</summary><dl class="stab-dl">`
    + (o.error ? `<dt>The game's words</dt><dd>${esc([o.error, ...(o.more || [])].join(" "))}</dd>` : "")
    + (o.files.length ? `<dt>Files</dt><dd>${o.files.map(f => `${esc(f.file)}${f.mod ? `, part of ${esc(f.mod)}` : ""}: ${STAB_HOW[f.how]}${f.newer ? ", added or changed since" : ""}`).join("<br>")}</dd>` : "")
    + (o.frames.length ? `<dt>Steps, newest first</dt><dd>${o.frames.map(f => esc(f.name || "?") + (f.from ? ` <span class="hint">from ${esc(f.from)}</span>` : "") + (f.files.length ? " (changed by a file above)" : f.own === false ? " (not the game's own)" : "")).join("<br>")}${o.steps > o.frames.length ? `<br>and ${o.steps - o.frames.length} more` : ""}</dd>` : "")
    + `<dt>${o.logs.length === 1 ? "Log" : "Logs"}</dt><dd>${o.logs.map(l => `<code>${esc(l.file)}</code>`).join(", ")}</dd></dl>`
    + (!o.frames.length && o.lines.length ? `<pre class="stab-log">${esc(o.lines.join("\n"))}</pre>` : "") + `</details></li>`), more = items.length > 6 ? items.splice(5) : [];   // (2221: fifty different ones were all laid out)
  return `<div class="stab-row" data-stab-row="object_errors"><span class="lvl info">${STAB_LVL.info}</span><div>`
    + `<b>${n === 1 ? "An object error" : `${n >= 50 ? "50 or more" : n} object errors`} in the last 30 days</b>`
    + `<p>An object or a Sim ran into an error and the game wrote it down (it only does this with cheats on). The game usually carries on.</p>`
    + `<ul class="stab-errs">${items.join("")}</ul>` + (more.length ? `<details class="stab-more"><summary>${more.length} more kinds of error</summary><ul class="stab-errs">${more.join("")}</ul></details>` : "")
    + `<details><summary>What to do</summary><p>One that came up once needs nothing. If the same one keeps coming back${files ? ", look for a newer version of the file named, or set it aside with the game closed and see whether it stops" : ", think back to what you added to Downloads just before it started"}.</p>`
    + `<p>If the game shows an error box, don't choose Delete for a Sim: it takes them off the lot.</p></details>`
    + `</div><small class="stab-sure" title="How sure the tracker is">${files ? STAB_SURE.likely : STAB_SURE.sure}</small></div>`;
}
const STAB_HOW = {stopped: "changes the step it stopped at", before: "changes a step on the way there", object: "has an object of this name"};
function stabRowHtml(r) {
  const src = (r.sources || []).map(s => `<a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.name)}</a>`).join(", ");
  return `<div class="stab-row" data-stab-row="${esc(r.id)}"><span class="lvl ${r.level}">${STAB_LVL[r.level] || ""}</span><div>`
    + `<b>${esc(r.title)}</b><p>${esc(r.detail)}</p>`
    + (r.advice || src ? `<details><summary>What to do</summary>${r.advice ? `<p>${esc(r.advice)}</p>` : ""}${src ? `<p class="hint">Sources: ${src}.</p>` : ""}</details>` : "")
    + `</div><small class="stab-sure" title="How sure the tracker is">${esc(STAB_SURE[r.sure] || r.sure)}</small></div>`;
}
/* Why it stopped, in a sentence, never blaming more than the report shows. */
function stabWhy(c) {
  if (c.near_limit) return "It most likely ran out of memory.";
  if (c.maybe_near) return "It may have run out of memory: the game's program has changed since, so the tracker can't tell whether it could use 4 GB then.";
  const at = esc(c.inside || "");
  if (c.inside_kind === "mod") return `It stopped inside ${at}, a mod in the game's program folder.`;
  if (c.inside_kind === "other") return `It stopped inside ${at}, a program that isn't part of the game.`;
  if (c.inside_kind === "driver") return `It stopped inside the graphics driver (${at}). That alone doesn't say what caused it.`;
  if (c.inside_kind === "windows") return `It stopped inside a part of Windows (${at}). That alone doesn't say what caused it.`;
  return "It stopped inside the game itself, and the report doesn't say why.";
}
/* The neighbourhood a crash happened in: from the game's report, or (a crash dump) from the Live link's visit (P15). */
const stabHoodOf = c => c.prefix ? hoods.find(h => h.instance === ccInst && h.folder === c.prefix)
  : c.visit?.home ? hoods.find(h => h.id === c.visit.home) : null;
/* (Phase 5, P2) the Save check's problems in one neighbourhood (its own, not the game folder's), hidden ones left out */
function hoodProblemCount(id) {
  const h = healthSummary?.hoods?.[id] || {};
  return (h.warn_titles || Array(h.warn || 0).fill("")).filter(t => !isHidden("hood:" + id, t)).length;
}
/* (Phase 5, P1) the newest backup made before the crash, from Versions & backups (looked up once per crash): Restore
   there, with its usual confirm. */
const stabBk = {};
function stabBkHtml(hood, t) {
  const k = hood.id + "|" + t, got = stabBk[k];
  if (got === undefined) {
    stabBk[k] = null;
    api(`/api/versions?inst=${hood.instance}`).then(r => {
      const live = r.hoods.find(x => x.home === hood.id)?.live;
      const b = (live?.backups || []).filter(x => x.made && x.made < t).sort((x, y) => y.made - x.made)[0];
      stabBk[k] = b ? {key: live.key, name: b.name, made: b.made} : false;
    }).catch(() => { stabBk[k] = false; }).finally(() => { const p = $("#stabBk"); if (p) p.innerHTML = stabBkHtml(hood, t); });
  }
  const b = stabBk[k];
  return b ? `<button class="btn small" type="button" data-stab-bk="${esc(hood.id)}" data-key="${esc(b.key)}" data-backup="${esc(b.name)}" title="Opens it in Versions &amp; backups; nothing changes until you confirm">Restore the backup from before the crash</button> <small class="hint">Made ${esc(when(b.made))}.</small>` : "";
}
function stabCrashHtml(s, running) {
  const c = s.last;
  if (!c) return `<div class="stab-row"><span class="lvl ok">Fine</span><div><b>No crash reports</b><p>The game hasn't left a crash report${s.edition === "legacy" ? "" : " in its Logs folder"}.</p></div></div>`;
  const mem = c.memory ? (c.maybe_near ? ` It was using ${stabGb(c.memory)}.` : ` It was using ${stabGb(c.memory)} of the ${c.limit_gb} GB it could use then.`) : "";
  let html = `<div class="stab-crash${c.recent ? " recent" : ""}" id="ccStabCrash"><h4>The last crash</h4>`
    + `<p>The game stopped ${esc(stabDay(c.t))} at ${esc(clock(c.t))}${stabWhere(c)}.${mem} ${stabWhy(c)}</p>`;
  if (c.near_limit) html += `<p class="hint">Fewer large custom content items, a lower texture memory setting${c.limit_gb === 2 ? ", or a fix that lets the game use 4 GB" : ""} can help.</p>`;
  if (c.recent && !running) html += `<p class="cc-fix"><button class="btn small" type="button" data-report-crash="${esc(c.file)}" title="${reportsOn ? "Shows the whole report first; nothing is sent without Send" : "Shows the whole report, ready to copy"}">${reportsOn ? "Send" : "Report"} this crash</button></p>`;
  if (c.suspect) html += `<p><b>${esc(c.suspect.file.split(/[\\/]/).pop())}</b> arrived in your Downloads folder ${c.suspect.minutes} minute${c.suspect.minutes === 1 ? "" : "s"} before, and the game hadn't stopped at this place before, so that file is the first to check.</p>`;
  if (c.same_count > 1) html += `<p class="hint">It has stopped at this same place ${c.same_count} times, so the same thing keeps causing it.</p>`;
  else if (c.same_before) html += `<p class="hint">The crash before it stopped in the same place.</p>`;
  if (!c.complete) html += `<p class="hint">The report is incomplete, so some details may be missing.</p>`;
  const a = c.added;
  if (a?.count) {
    html += `<p>${a.count.toLocaleString()} file${a.count === 1 ? "" : "s"} (${stabSize(a.bytes)}) arrived in your Downloads folder in the day before${a.folder ? `, most in <code>${esc(a.folder)}</code>` : ""}. New files are the first thing to check.${a.made?.length ? ` ${a.made.length === a.count ? (a.count === 1 ? "It was" : "All of them were") : `${a.made.length.toLocaleString()} of them ${a.made.length === 1 ? "was" : "were"}`} made in Studio, and Undo in Tracker's changes takes ${a.made.length === 1 ? "it" : "them"} out again.` : ""}</p>`
      + `<details class="stab-files"><summary>Which files</summary><ul class="ask-list">${a.files.slice(0, 50).map(f => `<li>${esc(f)}${(a.made || []).includes(f) ? ` <small class="hint">made in Studio</small>` : ""}</li>`).join("")}</ul>`
      + (a.count > 50 ? `<p class="hint">…and ${(a.count - 50).toLocaleString()} more.</p>` : "") + (a.partial ? `<p class="hint">Your Downloads folder is very big, so only part of it was looked at.</p>` : "") + `</details>`
      // (8.35) only the newest 500 are listed: said so, with what covers the rest
      + (running ? "" : `<p><button class="btn small" type="button" data-stab-aside>Set aside ${a.count > a.files.length ? `the newest ${a.files.length.toLocaleString()} of ${a.count.toLocaleString()} files` : a.files.length === 1 ? "this file" : `these ${a.files.length.toLocaleString()} files`}</button> ${a.count > 1 ? ` <button class="btn small" type="button" data-halves="start" title="Sets half aside at a time until a few games find it">Find which one…</button>` : ""} <small class="hint">Undo puts them back.${a.count > a.files.length ? " Find which one covers the rest." : ""}</small></p>`);
  } else if (a) html += `<p class="hint">No files arrived in your Downloads folder in the day before.</p>`;
  if (c.changes?.length)   // (phase 4c) everything the tracker put in or changed, by any route, in the day before
    html += `<p>The tracker changed your game ${c.changes.length === 1 ? "once" : `${c.changes.length} times`} in the day before:</p><ul class="ask-list">`
      + c.changes.map(x => `<li>${esc(x.what)} <small class="hint">${esc(clock(x.at))}${x.undone ? " · undone since" : ""}</small></li>`).join("")
      + `</ul><p class="hint">Tracker's changes, under Look after, has Undo for each.</p>`;
  const hood = stabHoodOf(c);
  if (hood) {   // (Phase 5, P2) what the Save check found there; (P1) the backup from before the crash, once looked up
    const n = hoodProblemCount(hood.id);
    html += `<p>${n ? `The Save check found ${n === 1 ? "1 thing" : `${n} things`} worth a look in ${esc(hood.name)}. ` : ""}<button class="btn small" type="button" data-stab-hood="${esc(hood.id)}">Open the Save check for ${esc(hood.name)}</button></p>`;
    const lot = c.lot || c.visit?.lot;   // (Phase 7, awareness map) the lot it crashed on, in the Lot maker's Lot check
    if (lot && window.Studio?.lots) html += `<p><button class="btn small" type="button" data-stab-lot="${esc(hood.id)}" data-lot="${esc(lot)}" title="Missing content, busy lots and crashes on each lot">Check ${esc(lot)} in Lot check</button></p>`;
    if (!running && c.t) html += `<p id="stabBk">${stabBkHtml(hood, c.t)}</p>`;
  }
  html += `<details class="stab-more"><summary>Details from the report</summary><dl class="stab-dl">`
    + `<dt>${c.kind === "dump" ? "Crash dump" : "Report"}</dt><dd><code>${esc(c.file)}</code></dd><dt>Error</dt><dd>${esc(c.code)}${c.code_name ? ` (${esc(c.code_name)})` : ""}</dd>`
    + (c.module ? `<dt>Stopped in</dt><dd>${esc(c.module)}${c.offset ? ` at ${esc(c.offset)}` : ""}</dd>` : "")
    + (c.alongside?.length ? `<dt>Loaded alongside</dt><dd>${c.alongside.map(esc).join(", ")}</dd>` : "") + `</dl></details>`;
  const before = (s.crashes || []).filter(x => x.file !== c.file);
  if (before.length) html += `<details class="stab-more"><summary>Other crashes in the last 30 days (${before.length})</summary><ul>`
    + before.map(x => `<li>${esc(when(x.t))}${stabWhere(x)}. ${stabWhy(x)}</li>`).join("") + `</ul></details>`;
  return html + `</div>`;
}
function ccStabHtml() {
  const s = ccStab;
  if (!s) return "";
  const rows = s.graphics || [];
  return `<section class="cc-stab" id="ccStab" aria-labelledby="ccStabH"><h3 id="ccStabH">Game stability</h3>`
    + `<p class="hint">From the game's own logs and program, and the game fixes you have. Nothing is changed.`
    + (s.running ? " The game is open, so this is what the tracker read before it started." : "") + `</p>`
    + (!s.installed ? `<p class="hint">The tracker couldn't find the game's program for this game folder, so it only read the crash reports.</p>` : "")
    + stabCrashHtml(s, s.running) + stabMemHtml(s.running && s.memory_now) + stabPeakHtml(s.memory_peak, s.memory_since) + rows.map(stabRowHtml).join("") + stabObjHtml(s.object_errors) + `</section>`;   // (8.37) the last crash first
}
/* (8.37, item 18) Game stability on its own: shown at once from the game's logs, the last crash first, with Check
   Downloads to go on to the Downloads check (which reads every file, so it takes longer). */
async function ccStabOnly(inst, stale) {
  if (!ccStab || stabCache[inst] !== ccStab) $("#ccBody").innerHTML = loadingHtml("Reading the game's logs");
  let s;
  try { s = await stabLoad(inst); } catch (e) { if (!stale()) $("#ccBody").innerHTML = errorCard("Couldn't read the game's logs", e, () => ccOpen() && ccRefresh(false)); return; }
  try { ccHalves = (await api("/api/halves", {instance: inst, action: "status"})).halves; } catch {}
  if (stale()) return;
  ccStab = s;
  $("#ccBody").innerHTML = (ccHalves ? ccHalvesHtml() : "") + `<div class="cc-sub" role="toolbar" aria-label="Game stability"><button class="btn small" type="button" data-cc-downloads>Check Downloads</button>`
    + `<small class="hint">Reads every file in your Downloads folder for damage and clashes.</small></div>` + ccStabHtml();
  ccAfterDraw();
}
document.addEventListener("click", e => { if (e.target.closest("[data-cc-downloads]")) openCc(ccInst); });
function renderCc() {
  const st = ccLast, r = st?.report;
  if (!r) return;
  if (!r.exists) { $("#ccBody").innerHTML = ccStabHtml() + ccEmpty(st); ccAfterDraw(); return; }
  const size = n => !n ? "0 MB" : n >= 1e9 ? (n / 1e9).toFixed(1) + " GB" : Math.max(1, Math.round(n / 1e6)) + " MB";
  const c = r.counts || {}, q = ccQuery.trim().toLowerCase();
  const shown = r.findings.filter(f => (ccFilter === "all" || f.level === ccFilter)
    && (!q || [f.detail, ...f.files, ...(f.items || [])].some(x => String(x).toLowerCase().includes(q))));
  const groups = {};
  shown.forEach(f => (groups[f.kind] ||= []).push(f));
  const took = st.started && st.finished ? Math.round(st.finished - st.started) : 0;
  // (Part 8, P14) Fewer buttons in view: Check again and Load order stay; the places on the page are under Go to ▾ and
  // the rest under ⋯. Undo is in the change banner below, which shows whenever there's something to undo.
  const upd = Object.values(ccSrc.sources).some(e => e.page) || ccCheck;
  const jumps = [ccStab && ["ccStab", "Game stability"], ["ccFind", "Findings"], upd && ["ccUpd", "Updates"], ccSimsShown() && ["ccSims", "Sims' missing custom content"], st.game_mods?.install && ["ccGm", "Game mods"],
    ccArch && ["ccArchive", "Mod archive"], ccArch && ["ccBackups", "Saved mod lists"]].filter(Boolean);
  const more = [st.deep_available && `<button type="button" class="menu-item" data-cc="deep">Look inside every file<small>Reads every texture, mesh and animation; slower the first time</small></button>`,
    `<button type="button" class="menu-item" data-cc-tour>Take the Downloads check tour</button>`].filter(Boolean);
  let html = `<div class="cc-sub" role="toolbar" aria-label="Downloads check">`
    + `<button class="btn small" data-cc="start">Check again</button>`
    + (r.findings.some(f => f.order?.length > 1) ? `<button class="btn small" data-cc-order title="Pick a winner for each clash; the tracker renames the fewest files">Load order</button>` : "")
    + `<details class="menu cc-go"><summary class="btn small" title="Jump to a part of this page">Go to ▾</summary><div class="menu-panel">`
    + jumps.map(([id, t]) => `<button type="button" class="menu-item" data-cc-jump="${id}">${t}</button>`).join("") + `</div></details>`
    + `<details class="menu cc-more"><summary class="btn small" aria-label="More for the Downloads check" title="More">⋯</summary><div class="menu-panel">${more.join("")}</div></details>`
    + `<small class="hint">${st.finished ? `Last checked ${esc(when(st.finished))}${took > 1 ? ` (took ${took < 90 ? took + " seconds" : Math.round(took / 60) + " minutes"})` : ""}${r.deep ? ", looking inside every file" : ""}` : ""}</small></div>`;
  // (8.35) a check again that was stopped or failed: the last result stays, said as such
  if (st.stopped || st.failed)
    html += `<div class="banner" role="status" id="ccNotLatest"><div>${st.failed ? esc(couldnt("finish the check", st.failed).replace(/ Try again\.$/, "")) : "The check was stopped."} This is the result from ${esc(when(st.finished))}.</div></div>`;
  // (Phase 5, P7) the folder changed after this check: say so, with Check again (nothing is read until it's pressed)
  if (st.finished && st.changed_at && st.changed_at > (st.started || st.finished))   // (2234: a check lists the folder as it starts)
    html += `<div class="banner" role="status" id="ccChangedSince"><div><b>Downloads has changed since this check</b> (${esc(when(st.changed_at))}), so this list may be out of date. <button class="btn small" data-cc="start">Check again</button></div></div>`;
  // (8.37, item 20) results first: a change waiting to be checked and a search under way stay at the top; game
  // stability, the keep-a-copy question and Find the problem file come after the findings
  html += ccModsHtml() + (ccHalves ? ccHalvesHtml() : "") + ccUpdatesHtml() + `<div class="tiles" id="ccFind" role="group" aria-label="Show">`
    + `<button type="button" class="tile" data-ccf="all" aria-pressed="${ccFilter === "all"}"><b>Files in Downloads</b><span>${r.packages.toLocaleString()}</span><small>custom content · ${size(r.size)}${r.files > r.packages ? ` · ${r.files - r.packages} other files` : ""}</small></button>`
    + `<button type="button" class="tile" data-ccf="problem" aria-pressed="${ccFilter === "problem"}"><b>Problems</b><span>${c.problem || 0}</span><small>stop things working</small></button>`
    + `<button type="button" class="tile" data-ccf="note" aria-pressed="${ccFilter === "note"}"><b>Worth a look</b><span>${c.note || 0}</span><small>may slow the game or look odd</small></button>`
    + `<button type="button" class="tile" data-ccf="info" aria-pressed="${ccFilter === "info"}"><b>For your information</b><span>${c.info || 0}</span><small>mods that change the game</small></button></div>`;
  html += !c.problem ? `<div class="banner good">✓ <div><b>No problems found.</b> Nothing in your Downloads folder looks broken${r.findings.some(f => f.kind === "no_game") ? " or clashing (missing parts weren't checked: the game wasn't found)" : ", clashing or incomplete"}.</div></div>`
    : `<div class="banner" role="status">⚠ <div><b>${c.problem} problem${c.problem === 1 ? "" : "s"} found.</b> Close the game before moving or removing files, and keep a copy of anything you take out.</div></div>`;
  html += `<div class="cc-filters">${ccFilter !== "all" ? `<small class="hint">Showing ${esc({problem: "problems", note: "things worth a look", info: "things for your information"}[ccFilter])} only.</small> <button class="btn link small" data-ccf="all">Show everything</button>` : ""}`
    + `<input type="search" id="ccQ" placeholder="Find a file or mod…" value="${esc(ccQuery)}" aria-label="Find a file or mod"></div>`;
  const order = Object.keys(CC_KIND);
  let asideSaid = false;
  html += Object.keys(groups).sort((a, b) => order.indexOf(a) - order.indexOf(b)).map(k => {
    const [title, about] = CC_KIND[k] || [k, ""];
    const list = groups[k];
    return `<section class="cc-group"><h3>${title} <span class="count">${list.length}</span> <span class="lvl ${list[0].level}">${CC_LEVEL[list[0].level]}</span></h3>${about ? `<p>${about}</p>` : ""}`
      + list.slice(0, 50).map(f => `<div class="cc-item ${f.level}">`
        + ccFilesHtml(f) + (f.files.length && f.kind !== "unread" && !asideSaid && (asideSaid = true) ? `<p class="hint cc-aside-what">Set aside moves a file out of Downloads into the tracker's folder: nothing is deleted, and Undo puts it back.</p>` : "")
        + `<p>${esc(f.detail)}</p>`
        + (f.why ? `<details class="cc-why"><summary>Why that one wins</summary><p>${esc(f.why)}</p><p>${esc(f.how)}</p><p><button class="btn small" data-cc-order>Pick winners for every clash</button></p></details>` : "")
        + `<p class="what">${esc(f.what)}</p>`
        + (f.items?.length ? `<details><summary>What exactly (${f.items.length})</summary><ul>${f.items.map(x => `<li>${esc(x)}</li>`).join("")}</ul></details>` : "")
        + `</div>`).join("")
      + (list.length > 50 ? `<p class="hint">…and ${list.length - 50} more. Use the search box to find one.</p>` : "") + `</section>`;
  }).join("") || (r.findings.length ? `<p class="hint">Nothing matches.</p>` : "");
  html += (ccHalves ? "" : ccHalvesHtml()) + ccAskBackupHtml() + ccStabHtml() + gmStatusHtml(st.game_mods);
  html += ccSimsHtml() + ccGameModsHtml(st.game_mods) + `<p class="hint" style="margin-top:18px">Read from <code>${esc(r.folder)}</code>. Checking only reads these files. A file is only moved or renamed when you click Set aside, Load last, Load order, Update or Put back, and never deleted: you can undo each change.
    Files load in name order, as Windows lists them, and when two mods change the same thing the one loading last wins.</p>` + ccArchiveHtml();
  const hadFocus = document.activeElement?.id === "ccQ";
  $("#ccBody").innerHTML = html;
  if (hadFocus) { const i = $("#ccQ"); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }
  ccAfterDraw();
}
$("#ccBody").addEventListener("click", async e => {
  const inMenu = e.target.closest("details.menu");   // a choice in Go to ▾ or ⋯ closes its menu
  if (inMenu && e.target.closest(".menu-item")) inMenu.open = false;
  if (e.target.closest("[data-sims-cc]")) return ccSimsRun();
  if (e.target.closest("[data-stab-mem]") && ccInst != null) {
    try { ccStab = await stabLoad(ccInst); } catch (err) { return toast(couldnt("read the game's memory", err), true); }
    const sec = $("#ccStab");
    if (sec) { sec.outerHTML = ccStabHtml(); $("#ccStab [data-stab-mem]")?.focus(); }
    return;
  }
  if (e.target.closest("[data-stab-aside]") && ccStab?.last?.added) return ccAside(ccStab.last.added.files, `Arrived the day before the crash ${stabDay(ccStab.last.t)}`);
  const stabHood = e.target.closest("[data-stab-hood]");
  if (stabHood) { closeCc(); await select(stabHood.dataset.stabHood); if (data) openPanel({kind: "health"}); return; }
  const stabLot = e.target.closest("[data-stab-lot]");   // (Phase 7) the crash's lot in the Lot maker's Lot check
  if (stabLot) { closeCc(); await select(stabLot.dataset.stabLot); if (data) window.Studio?.lots({lot: {name: stabLot.dataset.lot}, check: true}); return; }
  const stabBkBtn = e.target.closest("[data-stab-bk]");
  if (stabBkBtn) { const d = stabBkBtn.dataset; closeCc(); return openPanel({kind: "versions", home: d.stabBk, openBk: d.key, focus: d.key, focusBk: d.backup,
                                                                            then: {verAct: "restore", key: d.key, backup: d.backup}}); }
  const os = e.target.closest("[data-open-sim]"); if (os) return openPanel({kind: "sim", guid: os.dataset.openSim, tab: "overview"});
  const f = e.target.closest("[data-ccf]"); if (f) { ccFilter = ccFilter === f.dataset.ccf ? "all" : f.dataset.ccf; return renderCc(); }
  const jump = e.target.closest("[data-cc-jump]"); if (jump) { $("#" + jump.dataset.ccJump)?.scrollIntoView({block: "start", behavior: smooth()}); return; }
  const bc = e.target.closest("[data-cc-bkchoice]"); if (bc) return ccBackupChoice(bc.dataset.ccBkchoice);
  if (e.target.closest("[data-arch-restore], [data-arch-delete], [data-bk-new], [data-bk-delete], [data-bk-restore], [data-bk-stop]")) return ccArchiveClick(e);
  const srcBtn = e.target.closest("[data-cc-src]");
  if (srcBtn) {
    srcBtn.closest("details")?.removeAttribute("open");
    const box = srcBtn.closest(".cc-file").querySelector(".cc-src"), open = box.hidden;
    box.hidden = !open; srcBtn.setAttribute("aria-expanded", String(open));
    if (open) box.innerHTML = ccSourcePanel(srcBtn.dataset.ccSrc);
    return;
  }
  const dolink = e.target.closest("[data-cc-dolink]");
  if (dolink) {
    const rel = dolink.dataset.ccDolink, url = dolink.closest(".cc-src").querySelector("[data-cc-url]").value.trim();
    if (!url) return toast("Paste the page's address first.", true);
    dolink.disabled = true;
    try { const r = await api("/api/ccsources", {instance: ccInst, action: "link", files: [rel], url}); if (r.error) throw new Error(r.error); toast(`Linked to ${r.source.title}`); }
    catch (err) { toast(couldnt("link it", err), true); }
    try { ccSrc = await api(`/api/ccsources?instance=${ccInst}`); } catch {}
    return renderCc();
  }
  const unlink = e.target.closest("[data-cc-unlink]");
  if (unlink && !await sure("Unlink this file?", "The tracker forgets which download it came from, so it can't check it for updates.", "Unlink")) return;
  if (unlink) { try { await api("/api/ccsources", {instance: ccInst, action: "unlink", files: [unlink.dataset.ccUnlink]}); } catch (err) { toast(couldnt("unlink it", err), true); } try { ccSrc = await api(`/api/ccsources?instance=${ccInst}`); } catch {} return renderCc(); }
  const pics = e.target.closest("[data-cc-pics]");
  if (pics) {
    const box = pics.closest(".cc-src").querySelector(".cc-pics");
    box.innerHTML = progHtml(null, "Fetching the pictures from Mod The Sims");
    try { const r = await api(`/api/ccsources/pictures?page=${pics.dataset.ccPics}`); box.innerHTML = r.pictures.length ? r.pictures.map(u => `<img src="${esc(u)}" alt="A picture from the mod's page">`).join("") : `<p class="hint">${esc(r.error || "The page has no pictures.")}</p>`; }
    catch (err) { box.innerHTML = errorCard("Couldn't fetch the pictures", err, () => pics.isConnected && pics.click(), true); }
    return;
  }
  const manual = e.target.closest("[data-cc-manual]");
  if (manual) return ccUpdateRun({file: manual.dataset.ccManual});
  if (e.target.closest("[data-cc-check]")) {
    const b = e.target.closest("[data-cc-check]"); b.disabled = true; b.textContent = "Checking Mod The Sims…";
    const bar = document.createElement("div"); b.after(bar);
    try { ccCheck = await withProgress(`mts:${ccInst}`, bar, "Reading your Mod The Sims pages", api("/api/ccsources", {instance: ccInst, action: "check"})); if (ccCheck.error) toast(couldnt("check Mod The Sims", ccCheck.error), true); } catch (err) { toast(couldnt("check Mod The Sims", err), true); }
    return renderCc();
  }
  const upd = e.target.closest("[data-cc-update]");
  if (upd) return ccUpdateRun({pages: [+upd.dataset.ccUpdate]});
  if (e.target.closest("[data-cc-update-all]")) return ccUpdateRun({pages: ccCheck.updates.map(x => x.page)});
  const updStop = e.target.closest("[data-cc-upd-stop]");   // (8.35) Stop while an update is got ready
  if (updStop) { updStop.disabled = true; try { await api("/api/ccupdate", {instance: ccInst, action: "cancel"}); } catch (err) { updStop.disabled = false; toast(couldnt("stop it", err), true); } return; }
  const aside = e.target.closest("[data-cc-aside]");
  if (aside) return ccAside([aside.dataset.ccAside], "");
  if (e.target.closest("[data-cc-order]")) return ccLoadOrder();
  const last = e.target.closest("[data-cc-last]");
  if (last) {
    const item = last.closest(".cc-item"), all = [...item.querySelectorAll(".cc-file .cc-name")].map(n => n.textContent);
    return ccLoadLast(last.dataset.ccLast, all.filter(x => x !== last.dataset.ccLast));
  }
  const keep = e.target.closest("[data-cc-keep]");
  if (keep) {
    const item = keep.closest(".cc-item"), others = [...item.querySelectorAll("[data-cc-keep]")].map(b => b.dataset.ccKeep).filter(x => x !== keep.dataset.ccKeep);
    return ccAside(others, "kept " + keep.dataset.ccKeep);
  }
  const hv = e.target.closest("[data-halves]");
  if (hv) return ccHalvesDo(hv.dataset.halves);
  const shrink = e.target.closest("[data-cc-shrink]");
  if (shrink) return ccShrink(shrink.dataset.ccShrink);
  const fix = e.target.closest("[data-cc-fix]");
  // (8.35) the troublemaker set aside ends the search, so its "Found it" box doesn't stay beside the change set's
  const found = fix?.closest(".cc-changes") && ccHalves?.result === "found" ? async () => { await api("/api/halves", {instance: ccInst, action: "stop"}).catch(() => {}); ccHalves = null; } : null;
  if (fix) return ccAside(JSON.parse(fix.dataset.ccFix), fix.dataset.ccWhy, found);
  if (e.target.closest("[data-cc-undo]")) return ccUndo();
  if (e.target.closest("[data-cc-works]")) return ccWorks();
  const what = e.target.closest("[data-cc-what]");
  if (what) {
    const box = what.closest(".cc-file").querySelector(".cc-what");
    const open = box.hidden;
    box.hidden = !open; what.setAttribute("aria-expanded", String(open));
    if (open && !box.dataset.loaded) {
      box.innerHTML = loadingHtml("Reading the file");
      try {
        const d = await api(`/api/ccscan/item?instance=${ccInst}&file=${encodeURIComponent(what.dataset.ccWhat)}`);
        box.dataset.loaded = "1";
        box.innerHTML = (d.picture ? `<img src="${esc(d.picture)}" alt="The file's own texture" width="96" height="96">` : `<div class="cc-nopic" aria-hidden="true">${ic("puzzle_piece")}</div>`)
          + `<div><b>${esc(d.kind)}</b>${d.details.map(x => `<br><span>${esc(x)}</span>`).join("")}`
          + (d.names.length ? `<br><small class="hint">${d.kind === "Mod" ? "Changes: " : ""}${esc(d.names.join(", "))}</small>` : "") + `</div>`;
      } catch (err) { box.innerHTML = errorCard("Couldn't look inside it", err, () => { if (what.isConnected) { box.hidden = true; what.click(); } }, true); }
    }
    return;
  }
  const sh = e.target.closest("[data-cc-show]");
  if (sh) { sh.closest("details")?.removeAttribute("open"); try { await api("/api/ccscan", {instance: ccInst, action: "show", file: sh.dataset.ccShow}); } catch (err) { toast(couldnt("show it in File Explorer", err), true); } return; }
  const b = e.target.closest("[data-cc]"); if (!b) return;
  try { await api("/api/ccscan", {instance: ccInst, action: b.dataset.cc}); } catch (err) { return toast(couldnt("start the check", err), true); }
  ccRefresh(false);
});
$("#ccBody").addEventListener("keydown", e => {   // (8.35) Enter in "The page you got it from" links it, as Link does
  if (e.key !== "Enter" || !e.target.matches?.("[data-cc-url]")) return;
  e.preventDefault();
  e.target.closest(".cc-src")?.querySelector("[data-cc-dolink]")?.click();
});
let ccQTimer = 0;   // the report is drawn again 150 ms after the last key, not on every key
$("#ccBody").addEventListener("input", e => { if (e.target.id === "ccQ") { ccQuery = e.target.value; clearTimeout(ccQTimer); ccQTimer = setTimeout(renderCc, 150); } });
function closeCc() {
  if (!ccOpen()) return;
  clearTimeout(ccTimer);
  $("#ccview").classList.remove("show"); navTidy();
  ccQuery = "";   // (245) a search isn't kept from one opening to the next
  if (ccReturn?.isConnected) ccReturn.focus();
  ccReturn = null;
}
$("#ccClose").onclick = closeCc;
