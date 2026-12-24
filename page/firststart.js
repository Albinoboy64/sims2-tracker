/* A new copy's first minutes (stage 6): the first backups being made, with their number and size, and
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
  put(box, b, b && `<span class="ic-slot" data-ic="shield_checkmark" aria-hidden="true"></span><span>${firstBackupText(b)}</span>`
    + (b.done + b.failed >= b.count ? `<button class="btn small" type="button" data-first="ok">OK</button>` : ""));
  put(sync, FIRST?.synced && !store.get("syncHidden", false), `<span class="ic-slot" data-ic="info" aria-hidden="true"></span>`
    + `<span><b>The tracker's folder is inside ${esc(FIRST?.synced || "")},</b> which copies it online each time it changes and can hold its files while it's working. `
    + `To move it, close the tracker and move the whole Sims 2 Tracker folder somewhere outside ${esc(FIRST?.synced || "")}, such as C:\\Sims 2 Tracker.</span>`
    + `<button class="btn small" type="button" data-first="sync">OK</button>`);
}
const firstBackupText = b => {
  const left = `${b.failed} couldn't be backed up yet, and will be tried again in half an hour.`;
  if (b.wait) return `<b>${b.count - b.done} neighbourhoods have no backup yet.</b> They're backed up once you close the game, and take up to ${gbTxt(b.bytes)} in the tracker's folder.`;
  if (b.more) return `<b>Backing up your neighbourhoods for the first time:</b> ${b.done} done so far, while the rest are read.`;   // (514) "all 4" was said with 7 there
  if (b.done + b.failed < b.count) return `<b>Backing up ${b.count === 2 ? "both" : `all ${b.count}`} neighbourhoods for the first time:</b> ${b.done} done. They take up to ${gbTxt(b.bytes)} in the tracker's folder.`;
  return b.failed ? `<b>${b.done} of ${b.count} neighbourhoods are backed up.</b> ${left}`
    : `<b>${b.count === 2 ? "Both" : `All ${b.count}`} neighbourhoods are backed up.</b> The backups take ${gbTxt(b.bytes)} in the tracker's folder.`;
};
const firstBackupsGoing = () => !!FIRST?.backup && !FIRST.backup.wait && (FIRST.backup.more || FIRST.backup.done + FIRST.backup.failed < FIRST.backup.count);
document.addEventListener("click", async e => {
  const b = e.target.closest?.("[data-first]");
  if (!b) return;
  if (b.dataset.first === "sync") { store.set("syncHidden", true); return showFirst(); }
  b.disabled = true;
  try { await api("/api/backup-settings", {first: "ok"}); FIRST.backup = null; showFirst(); }
  catch (err) { b.disabled = false; toast(couldnt("save", err), true); }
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
