/* A new copy's first minutes (stage 6): the neighbourhoods waiting for a first backup, offered with their size, and
   the tracker's folder being inside OneDrive. The server says both with the list of neighbourhoods. */
let FIRST = null;
function showFirst(f) {
  if (f) FIRST = f;
  if (studioWin) return;
  const b = FIRST?.backup, box = $("#firstBackup"), sync = $("#firstSync");
  const put = (el, on, html) => {   // (the lists come every few seconds: a button being pressed stays put)
    if (!on) { el.hidden = true; el.innerHTML = ""; el.dataset.now = ""; return; }
    if (el.dataset.now === html) return;
    el.dataset.now = html; el.innerHTML = html; drawIcons(el); el.hidden = false;
  };
  put(box, b && !b.later, b && `<span class="ic-slot" data-ic="shield_checkmark" aria-hidden="true"></span><span>${firstBackupText(b)}</span>`
    + `<button class="btn small" type="button" data-first="all">Back ${b.count === 1 ? "it" : "them"} up now</button>`
    + `<button class="btn small" type="button" data-first="later">Not now</button>`);
  put(sync, FIRST?.synced && !store.get("syncHidden", false), `<span class="ic-slot" data-ic="info" aria-hidden="true"></span>`
    + `<span><b>The tracker's folder is inside ${esc(FIRST?.synced || "")},</b> which copies it online each time it changes and can hold its files while it's working. `
    + `To move it, close the tracker and move the whole Sims 2 Tracker folder somewhere outside ${esc(FIRST?.synced || "")}, such as C:\\Sims 2 Tracker.</span>`
    + `<button class="btn small" type="button" data-first="sync">OK</button>`);
}
const firstBackupText = b => `<b>${b.count} neighbourhood${b.count === 1 ? " hasn't" : "s haven't"} been backed up yet</b> (about ${gbTxt(b.bytes)}). The tracker backs each one up after you play it.`;
/* The same offer on the Automatic backups tab, where it stays after Not now. */
const firstBackupRow = () => FIRST?.backup ? `<p class="hint" id="bkFirst">${firstBackupText(FIRST.backup)} <button class="btn small" type="button" data-first="all">Back ${FIRST.backup.count === 1 ? "it" : "them"} up now</button></p>` : "";
document.addEventListener("click", async e => {
  const b = e.target.closest?.("[data-first]");
  if (!b) return;
  const what = b.dataset.first;
  if (what === "sync") { store.set("syncHidden", true); return showFirst(); }
  b.disabled = true;
  try {
    const r = await api("/api/backup-settings", {first: what});
    if (what === "all") { FIRST.backup = null; $("#bkFirst")?.remove(); toast(r.game ? "They'll be backed up once you close the game" : "Backing up in the background"); }
    else { FIRST.backup.later = true; toast("You can back them up from Versions & backups, Automatic backups"); }
    showFirst();
  } catch (err) { b.disabled = false; toast(couldnt(what === "all" ? "start the backups" : "save", err), true); }
});

/* (236) What was open when the page was refreshed opens again: the window or full view, in this tab only. */
function keepOpen() {
  try {
    const here = trackerClosed || !data ? null : navHere(), plain = o => Object.fromEntries(Object.entries(o).filter(([k, v]) =>
      ["kind", "guid", "id", "tab", "home", "a", "b", "inst"].includes(k) && ["string", "number"].includes(typeof v)));
    if (!here) return sessionStorage.removeItem("s2t.open");
    sessionStorage.setItem("s2t.open", JSON.stringify({hood: current, panel: here.panel && plain(here.panel), view: here.panel ? here.under : here, scroll: here.scroll || 0}));
  } catch {}
}
addEventListener("pagehide", keepOpen);
function openKept() {
  let k = null;
  try { k = JSON.parse(sessionStorage.getItem("s2t.open") || "null"); sessionStorage.removeItem("s2t.open"); } catch {}
  if (!k || !data || panel || k.hood !== current) return false;
  if (k.panel?.kind === "sim" && !simsByGuid().get(k.panel.guid) || k.panel?.kind === "family" && !famById(k.panel.id)) return false;
  if (k.view) openViewAgain(k.view);
  if (k.panel) { openPanel(k.panel); if (k.scroll) setTimeout(() => { if (panel === k.panel) $("#dBody").scrollTop = k.scroll; }, 80); }
  navStack = []; navShow();
  return true;
}
