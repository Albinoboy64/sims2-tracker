/* ================= saves that have moved (101) ================= */
// movedsaves.py finds a game folder that has moved. Here: the notice when it was followed, the question when it can't be
// sure, and both again under Settings, Game folders.
let MOVED = null, movedBusy = false;
function showMoved(m) {
  if (m) MOVED = m;
  const box = $("#movedNote");
  if (!box || movedBusy) return;
  const ask = MOVED?.ask, done = (MOVED?.joined || []).filter(j => !j.told).at(-1);
  if (!ask && !done) { box.hidden = true; box.innerHTML = ""; box.dataset.now = ""; return; }
  const now = ask ? `ask${ask.old}/${ask.new}` : "done" + done.id;
  if (box.dataset.now === now) return;   // (the lists come every few seconds: a button being pressed stays put)
  box.dataset.now = now;
  box.innerHTML = `<span class="ic-slot" data-ic="info" aria-hidden="true"></span>` + (ask
    ? `<span><b>Have your saves moved?</b> ${esc(ask.label)} was in ${esc(ask.from)}, which isn't there now, and ${ask.here < ask.of ? `${ask.here} of its ${ask.of} neighbourhoods ${ask.here === 1 ? "is" : "are"}` : ask.of === 1 ? "its neighbourhood is" : `all ${ask.of} of its neighbourhoods are`} in ${esc(ask.to)}${
        !ask.sims?.[1] ? "" : ask.sims[0] === ask.sims[1] ? ", with every Sim in the households" : `, with ${ask.sims[0]} of the ${ask.sims[1]} Sims in the households`}. `
      + `Carry on with the notes, history and backups the tracker has for them?${ask.typed ? " Where you've given an answer in both, the new folder's is kept." : ""}</span>`
      + `<button class="btn small primary" type="button" data-moved="yes" data-old="${ask.old}" data-new="${ask.new}">Yes, they're the same</button>`
      + `<button class="btn small" type="button" data-moved="no" data-old="${ask.old}" data-new="${ask.new}">No, keep them apart</button>`
    : `<span><b>Your saves have moved,</b> so the tracker now follows them in ${esc(done.to)}. Your notes, rotation, history and backups came with them.${done.ended ? " " + movedEnded(done.ended) : ""}</span>`
      + `<button class="btn small" type="button" data-moved="undo" data-id="${done.id}">Undo</button>`
      + `<button class="btn small" type="button" data-moved="seen" data-id="${done.id}">OK</button>`);
  drawIcons(box); box.hidden = false;
}
// (707) the household has the new place's challenge, so the old place's is finished
const movedEnded = n => n === 1 ? "The challenge running in the old folder is listed as ended: the new folder's carries on." : `${n} challenges running in the old folder are listed as ended: the new folder's carry on.`;
function movedRowHtml(i) {   // a game folder's row in Settings
  const j = (MOVED?.joined || []).filter(x => x.old === i.id).at(-1), apart = (MOVED?.apart || []).filter(x => x.old === i.id);   // (510) every pair, not only the first
  return (j ? `<p class="hint">Followed from ${esc(j.from)} on ${esc(when(j.at))}. <button class="btn link small" type="button" data-moved="undo" data-id="${j.id}">Undo</button> (until ${esc(when(j.until))})</p>` : "")
    + (j?.backups ? `<p class="hint">Until then every backup from both folders is kept. After that, the next backup clears out the extra ones, into the Recycle Bin.</p>` : "")
    + (j?.ended ? `<p class="hint">${movedEnded(j.ended)}</p>` : "")
    + apart.map(a => `<p class="hint">${a.maybe ? `The saves in ${esc(a.to)} have ${a.sims[0]} of its ${a.sims[1]} household Sims, so the tracker takes them for different ones. <button class="btn link small" type="button" data-moved="no" data-old="${a.old}" data-new="${a.new}">They're different</button> or` : `Kept apart from ${esc(a.to)}.`} <button class="btn link small" type="button" data-moved="yes" data-old="${a.old}" data-new="${a.new}">They're the same saves after all</button></p>`).join("");
}
document.addEventListener("click", async e => {
  const b = e.target.closest?.("[data-moved]");
  if (!b || movedBusy) return;
  const action = b.dataset.moved, num = k => b.dataset[k] ? +b.dataset[k] : undefined;
  // (417) after Undo, the neighbourhood shown is the one in the folder that's still there, not the one that's gone; (608) after
  // a join, the same one under the entry that stays
  const j = action === "undo" && (MOVED?.joined || []).find(x => x.id === num("id")), h = hoods.find(x => x.id === current);
  const there = j && h?.instance === j.old && (() => {
    const i = instances.find(x => x.path === j.to), f = h.id.split("~")[1].toUpperCase();
    return i && hoodsIn(i.id).find(x => x.id.split("~")[1].toUpperCase() === f)?.id;
  });
  const joinedTo = action === "yes" && h && [num("old"), num("new")].includes(h.instance)
    && (() => hoodsIn(num("old")).find(x => x.id.split("~")[1].toUpperCase() === h.id.split("~")[1].toUpperCase())?.id);
  if (action === "yes" && b.classList.contains("link")) {   // (708) from Settings, where nothing else says what joining does
    const a = (MOVED?.apart || []).find(x => x.old === num("old") && x.new === num("new"));
    if (!await ask({title: "Are they the same saves?", ok: "Join them", html: `<p>The notes, history and backups the tracker has for ${esc(a?.from || "the old folder")} go with ${esc(a?.to || "the new one")}. Everything written in either is kept.</p>`
        + `<p>Where you've given an answer in both (an heir, a goal, who's left out), the new folder's is kept. If both have a challenge running for a household, the old folder's is listed as ended.</p><p>You can undo it here for two weeks.</p>`})) return;
    if (movedBusy) return;
  }
  movedBusy = true; b.disabled = true;
  try {
    const got = await api("/api/movedsaves", {action, old: num("old"), new: num("new"), id: num("id")});
    movedBusy = false;
    $("#movedNote").dataset.now = "";
    showMoved(got.moved);
    if (action === "seen") return;
    const joined = action === "yes" && (got.moved.joined || []).filter(x => x.old === num("old")).at(-1);
    if (action !== "undo") toast({yes: "Joined: the tracker follows your saves in their new place" + (joined?.clash ? ". Where the two folders disagreed, the new one's answers were kept" : "") + (joined?.ended ? ". " + movedEnded(joined.ended).replace(/\.$/, "") : ""), no: "Kept apart"}[action]);
    const set = panel?.kind === "settings";
    await loadHoods(there || joinedTo || undefined);
    if (action === "undo") toast("Undone: the two folders are apart again" + (there && current !== h.id ? `. The page now shows ${hoods.find(x => x.id === current)?.name || "the neighbourhood"} in ${j.to}` : ""));   // (609)
    if (set) openPanel({kind: "settings", section: "setGames"});   // (421) loading them closes the panel
  } catch (err) { toast(err.message, true); }
  finally { movedBusy = false; b.disabled = false; }
});
