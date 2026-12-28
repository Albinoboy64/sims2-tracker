const vNum = v => String(v || "0").split(".").map(Number);
const vCmp = (a, b) => { const x = vNum(a), y = vNum(b); for (let i = 0; i < Math.max(x.length, y.length); i++) { const d = (x[i] || 0) - (y[i] || 0); if (d) return d; } return 0; };

let tour = null;
function startTour(name, steps) {
  endTour(false);
  const t = TOURS[name];
  if (t?.need && !t.need()) return;   // (Phase 7) a tour for a tool that isn't here
  const view = ccOpen() ? "cc" : mapOpen() ? "map" : $("#statsview").classList.contains("show") ? "stats" : null;
  const use = (steps || t.steps).filter(s => !s.need || s.need());   // (Phase 7) a step for something that isn't here is left out
  if (!use.length) return;
  tour = {name, steps: use, i: 0, title: t ? t.title : "What's new", before: {panel: panel ? {...panel} : null, view, lots: !!window.StudioLots?.state?.open},
          back: document.activeElement};
  document.body.insertAdjacentHTML("beforeend", `<div class="tour-hole" id="tourHole" aria-hidden="true"></div><div class="tour-block" id="tourBlock"></div>`
    + `<div class="tour-card" id="tourCard" role="dialog" aria-modal="true" aria-labelledby="tourTitle"></div>`);
  document.addEventListener("keydown", tourKeys, true);
  window.addEventListener("resize", tourPlace);
  // (plan 211) a tour that starts on the page itself has nothing over it; what was open comes back at the end
  if (!use[0].go && (panel || openView())) { closePanel(); closeAllViews(); }
  tourShow();
}
async function tourShow() {
  if (!tour) return;
  const st = tour.steps[tour.i], n = tour.steps.length, last = tour.i === n - 1;
  tour.left = undefined;   // (8.35) while a step is still opening, ending the tour tidies as before
  try {   // open what the step shows first (waiting for it, up to a few seconds)
    if (st.go) await Promise.race([Promise.resolve(st.go()), new Promise(r => setTimeout(r, 4000))]);
  } catch { /* the step still shows, in the middle */ }
  await new Promise(r => setTimeout(r, st.go ? 250 : 30));
  if (!tour) return;
  tour.left = tourHere();   // (8.35) what this step left open, so ending the tour only tidies away what it opened itself
  const card = $("#tourCard");
  card.innerHTML = `<div class="tour-count">${esc(tour.title)} · ${tour.i + 1} of ${n}</div><h2 id="tourTitle">${esc(st.title)}</h2><p>${typeof st.text === "function" ? st.text() : st.text}</p>`
    + `<div class="tour-btns"><button class="btn link small" id="tourEnd" type="button">${last ? "Close" : "End the tour"}</button><span class="spacer"></span>`
    + (tour.i ? `<button class="btn small" id="tourBack" type="button">‹ Back</button>` : "")
    + (last ? `<button class="btn small" id="tourMore" type="button">More tours</button><button class="btn small primary" id="tourNext" type="button">Finish</button>`
            : `<button class="btn small primary" id="tourNext" type="button">Next ›</button>`) + `</div>`;
  $("#tourNext").onclick = () => tourGo(1);
  $("#tourBack") && ($("#tourBack").onclick = () => tourGo(-1));
  $("#tourEnd").onclick = () => endTour(true);
  $("#tourMore") && ($("#tourMore").onclick = () => { endTour(true); tourMenu(); });
  const root = document.documentElement, under = st.at && st.at.split(",").map(x => document.querySelector(x.trim())).find(x => x?.closest("#rail [data-more]"));
  if (under && root.hasAttribute("data-rail-simple") && !root.hasAttribute("data-more-open")) {   // (Phase 5) a tool under More tools: shown for the tour
    root.setAttribute("data-more-open", ""); tour.openedMore = true; railMoreSync();
  }
  root.toggleAttribute("data-studio-open", store.get("studioOpen", false) || !!(st.at && document.querySelector(st.at.split(",")[0].trim())?.closest(".rail-sub")));   // (E31: a tool folded under Studio is shown for its step)
  const el = tourTarget(st);
  el?.scrollIntoView?.({block: "nearest", inline: "nearest"});
  tourPlace();
  $("#tourNext").focus();
}
function tourTarget(st) {
  if (!st.at) return null;
  for (const sel of st.at.split(",")) {
    const el = document.querySelector(sel.trim());
    if (el && el.getClientRects().length && getComputedStyle(el).visibility !== "hidden" && el.getBoundingClientRect().width > 0) return el;
  }
  return null;
}
function tourPlace() {
  if (!tour) return;
  const hole = $("#tourHole"), card = $("#tourCard"), el = tourTarget(tour.steps[tour.i]);
  const W = innerWidth, H = innerHeight, cw = Math.min(380, W - 24);
  card.style.width = cw + "px";
  if (!el) {   // nothing to point at: a card in the middle of a dimmed window
    Object.assign(hole.style, {left: W / 2 + "px", top: H / 2 + "px", width: "0px", height: "0px"});
    card.style.left = W - cw - 16 + "px"; card.style.top = Math.max(12, H - card.offsetHeight - 16) + "px";
    return;
  }
  const r = el.getBoundingClientRect(), pad = 6;
  const box = {left: Math.max(4, r.left - pad), top: Math.max(4, r.top - pad), right: Math.min(W - 4, r.right + pad), bottom: Math.min(H - 4, r.bottom + pad)};
  Object.assign(hole.style, {left: box.left + "px", top: box.top + "px", width: box.right - box.left + "px", height: box.bottom - box.top + "px"});
  // the card stays in one place (bottom right), moving to bottom left only when it would cover what it points at
  const ch = card.offsetHeight, m = 16, y = Math.max(12, H - ch - m);
  const covers = x => !(x + cw < box.left || x > box.right || y + ch < box.top || y > box.bottom);
  const right = W - cw - m, left = m;
  card.style.left = (covers(right) && !covers(left) ? left : right) + "px";
  card.style.top = y + "px";
}
function tourGo(d) {
  if (!tour) return;
  if (tour.i + d >= tour.steps.length) return endTour(true);
  tour.i = Math.max(0, tour.i + d);
  tourShow();
}
function tourKeys(e) {
  if (!tour) return;
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); endTour(true); }
  else if (e.key === "ArrowRight" && !e.target.closest?.("input,textarea,select")) { e.preventDefault(); e.stopPropagation(); tourGo(1); }
  else if (e.key === "ArrowLeft" && !e.target.closest?.("input,textarea,select")) { e.preventDefault(); e.stopPropagation(); tourGo(-1); }
  else if (e.key === "Tab") {   // keep the keyboard inside the card
    const f = [...$("#tourCard").querySelectorAll("button")], i = f.indexOf(document.activeElement);
    e.preventDefault(); f[(i + (e.shiftKey ? -1 : 1) + f.length) % f.length]?.focus();
  }
}
/* (7.66) The first-run guide's last step: after the welcome tour, a notice offering to set up the Live link, shown
   until answered, once, only when it isn't set up yet and TS2 Extender can be used with this game. "Set it up" opens the Live panel,
   where TS2 Extender and the Live link are installed with the player's own click. */
let firstRunTour = false;   // the welcome tour a new player gets by itself (not one started from Help)
async function offerLive() {
  if (store.get("liveOffered", false) || !current) return;
  let st = fbState[current];
  if (!st) { try { st = fbState[current] = await api(`/api/hood/${encodeURIComponent(current)}/firstborn`); } catch { return; } }
  if (!st?.install || st.blocked || (st.extender && st.bridge?.installed)) { store.set("liveOffered", true); return; }
  if (st.note?.kind && !st.snoozed) { store.set("liveOffered", true); return; }   // (8.37, item 8) one notice: TS2 Extender's own note already leads to Live
  const box = $("#liveOffer");
  if (!box) return;
  box.innerHTML = `<span class="ic-slot" data-ic="live" aria-hidden="true"></span><span><b>See your Sims live while you play?</b> With TS2 Extender (a free fix for the game) and the tracker's Live link, the tracker shows your Sims' needs, mood and what they're doing as you play. It only reads the game.</span>`
    + `<button class="btn small primary" type="button" data-live-offer="yes">Set it up</button><button class="btn small" type="button" data-live-offer="no" title="You can do it any time from Live in the side bar">Not now</button>`;
  box.hidden = false;
  drawIcons(box);
}
document.addEventListener("click", e => {
  const b = e.target.closest?.("[data-live-offer]");
  if (!b) return;
  store.set("liveOffered", true);
  $("#liveOffer").hidden = true; $("#liveOffer").innerHTML = "";
  if (b.dataset.liveOffer === "yes") gmAct("manage");
  else { store.set("liveLater", true); liveRail(); toast("You can set it up any time from Live in the side bar."); ($("#liveBtn")?.getClientRects().length ? $("#liveBtn") : $("#main")).focus({preventScroll: true}); }
});
/* What's open now: the panel (and its tab) and the full view. */
const tourHere = () => JSON.stringify([panel?.kind || "", panel?.tab || "", openView()?.view || ""]);
function endTour(tidy) {
  if (!tour) return;
  const name = tour.name, before = tour.before, back = tour.back;
  // (8.35) the player opened something else while the bubble was up (Find anything, a key, the side bar): leave it open
  if (tidy && tour.left !== undefined && tourHere() !== tour.left) tidy = false;
  if (tour.openedMore) { document.documentElement.removeAttribute("data-more-open"); railMoreSync(); }
  document.documentElement.toggleAttribute("data-studio-open", store.get("studioOpen", false));
  tour = null;
  setTimeout(() => {   // the keyboard goes back where it was (a panel the tour put back takes it itself)
    const a = document.activeElement;
    if (a && a !== document.body && a.isConnected) return;
    (back?.isConnected && back !== document.body && back.getClientRects().length ? back : $("#main")).focus({preventScroll: true});
  }, 120);
  ["#tourHole", "#tourBlock", "#tourCard"].forEach(s => $(s)?.remove());
  document.removeEventListener("keydown", tourKeys, true);
  window.removeEventListener("resize", tourPlace);
  let first = false;
  if (name === "basics") { store.set("toured", true); if (firstRunTour) { first = true; firstRunTour = false; setTimeout(offerLive, 500); } }   // (7.66) then, once, the Live link
  if (name === "studio") store.set("studioToured", true);
  if (tidy) {   // close what the tour opened
    if (!before?.lots && window.StudioLots?.state?.open) window.StudioLots.close();   // (Phase 7) the Lot maker, for its tour
    if (panel) closePanel();
    for (const [view, btn] of [["#ccview", "#ccClose"], ["#mapview", "#mapClose"], ["#statsview", "#statsClose"], ["#treeview", "#treeClose"]])
      if ($(view)?.classList.contains("show")) $(btn)?.click();
    // and put back what was open before the tour
    if (before?.view === "cc") openCc(); else if (before?.view === "map") openMap(); else if (before?.view === "stats") openStats();
    if (before?.panel && data) openPanel(before.panel);
  }
  if (first && data && !panel && !openView()) openPanel({kind: "today"});   // (8.37, item 7) the welcome tour ends on Today, where Start here is
}
/* Tours: every tour, and what's new in recent versions. */
function tourMenu() {
  const d = $("#ask");
  if (d.open) d.close();
  d.innerHTML = `<form method="dialog"><h2 id="askTitle">Tours</h2><div class="ask-body"><p class="hint" style="margin-top:0">Short tours that point at each part of the tracker. Use the arrow keys or the buttons; Esc stops.</p>`
    + `<div class="tour-list">${Object.entries(TOURS).filter(([, t]) => !t.need || t.need()).map(([k, t]) => `<button type="button" class="tour-pick" data-tour="${k}"><span class="ic-slot" aria-hidden="true">${ic(t.icon)}</span><span><b>${esc(t.title)}</b><small>${esc(t.about)}</small></span></button>`).join("")}`
    + `<button type="button" class="tour-pick" data-tour-new><span class="ic-slot" aria-hidden="true">${ic("history")}</span><span><b>What's new in the tracker</b><small>Since you last updated, and every version before</small></span></button></div></div>`
    + `<div class="ask-btns"><button class="btn" id="askNo" type="submit">Close</button></div></form>`;
  d.onclick = e => {
    const b = e.target.closest("[data-tour]");
    if (b) { d.close(); return startTour(b.dataset.tour); }
    if (e.target.closest("[data-tour-new]")) { d.close(); newsOpen(); }
  };
  d.oncancel = null;
  d.showModal();
  d.querySelector(".tour-pick").focus();
}
/* Old entries were written with emoji in their titles and the odd exclamation mark: shown plainly now. */
const wnPlain = t => t == null ? t : String(t).replace(/^[^\p{L}\p{N}<"“]+/u, "").replace(/!\)/g, ")").replace(/!(?=\s|$|<)/g, ".");
/* The list of every version is a file of its own (page/whats_new.js), fetched the first time it's needed. */
let newsLoading = null;
const BIG_JUMP = 6;   // (this many versions at once, and What's new starts with the main changes)
const newsLoad = () => newsLoading ||= new Promise((ok, fail) => document.head.appendChild(Object.assign(document.createElement("script"),
  {src: "/whats_new.js", onload: ok, onerror: () => fail(new Error("the list didn't load"))}))).catch(e => { newsLoading = null; throw e; });
/* What's new from Help, Tours or the finder: since the version you had before the last update, or this version's own. */
async function newsOpen() {
  try { await newsLoad(); } catch (e) { return toast(couldnt("show what's new", e), true); }
  const now = pageVersion || WHATS_NEW[0][0], had = store.get("newsSince", null);
  return whatsNew(had && vCmp(had, now) < 0 ? had : WHATS_NEW.find(([v]) => vCmp(v, now) < 0)?.[0] || "0", now, true);
}
/* After an update: what's new since the version this window last showed (several versions if skipped). since "0": every version. */
async function whatsNew(since, now, asked) {
  await newsLoad();
  const items = WHATS_NEW.filter(([v]) => vCmp(v, since) > 0 && vCmp(v, now) <= 0);
  if (!items.length) return;
  const d = $("#ask");
  if (d.open) { if (!asked) return; d.close(); }
  const steps = items.slice().reverse().flatMap(([, , s]) => s || []).filter(s => !s.need || s.need()).slice(-8)   // at most 8 steps: the newest ones
    .map(s => ({...s, title: wnPlain(s.title), text: wnPlain(s.text)}));
  // (Phase 7) after a big update: the feature tours of the versions it went past, where they apply (newest first)
  const feats = Object.entries(TOURS).filter(([, t]) => t.version && vCmp(t.version, since) > 0 && vCmp(t.version, now) <= 0 && (!t.need || t.need()))
    .sort(([, a], [, b]) => vCmp(b.version, a.version)).slice(0, 2);
  // every version skipped (newest first), in a list that scrolls on its own so the buttons stay in view
  const shown = items.slice(0, 300), more = items.length - shown.length;
  // (1313) someone who's been away a while: the main changes first, and the full list folded under them
  const big = since === "0" || items.length < BIG_JUMP ? [] : WHATS_BIG.filter(([v]) => vCmp(v, since) > 0 && vCmp(v, now) <= 0);
  const list = notes => `<ul class="wn-list">${notes.map(n => `<li>${esc(wnPlain(n))}</li>`).join("")}</ul>`;
  const all = shown.map(([v, notes]) => big.length ? `<details class="wn-fold"><summary class="wn-ver">Version ${esc(v)}</summary>${list(notes)}</details>` : `<h3 class="wn-ver">Version ${esc(v)}</h3>${list(notes)}`).join("")   // (1474: one fold held every version)
    + (more ? `<p class="hint">And ${more} more version${more === 1 ? "" : "s"} before that: see the release notes on GitHub.</p>` : "");
  d.innerHTML = `<form method="dialog"><h2 id="askTitle">${since === "0" ? "Every version of the tracker" : `What's new in the tracker since version ${esc(since)}`}</h2><div class="ask-body wn-body">`
    + (!asked && items.length > 1 ? `<p class="hint" style="margin-top:0">You've updated past ${items.length} versions in one go${big.length ? ". These are the main changes; everything, version by version, is under them" : ": here's everything that's new"}.</p>` : "")
    + (big.length ? `<ul class="wn-list" id="wnBig">${big.map(([, n]) => `<li>${esc(n)}</li>`).join("")}</ul><section id="wnEach"><h3 class="wn-ver">Everything, version by version (${items.length})</h3>${all}</section>` : all)
    + `</div><div class="ask-btns">` + (since === "0" ? "" : `<button class="btn link" type="button" id="wnAll">Every version</button>`) + `<button class="btn" id="askNo" type="submit">Close</button>`
    + (since === "0" ? "" : steps.length ? `<button class="btn${feats.length ? "" : " primary"}" type="button" id="wnTour">Take the tour (${steps.length} step${steps.length === 1 ? "" : "s"})</button>` : "")
    + (since === "0" ? [] : feats).map(([k, t], i) => `<button class="btn${i ? "" : " primary"}" type="button" data-wn-feature="${k}" title="A short tour of what's new">Tour of ${esc(t.title.replace(/^The /, "the "))}</button>`).join("")
    + `</div></form>`;
  d.oncancel = null;
  d.onclick = e => {
    if (e.target.closest("#wnAll")) return whatsNew("0", now, true);
    if (e.target.closest("#wnTour")) { d.close(); startTour("whatsnew", steps); }
    const f = e.target.closest("[data-wn-feature]");
    if (f) { d.close(); startTour(f.dataset.wnFeature); }
  };
  d.showModal();
  (d.querySelector("[data-wn-feature]") || $("#wnTour") || $("#askNo")).focus();
}
async function whatsNewCheck(version) {
  if (!version) return;
  let seen = store.get("seenVersion", null);
  store.set("seenVersion", version);
  if (!seen) {
    if (!store.get("toured", false)) return;   // a new player: the basics tour instead
    seen = "6.43";                              // updated from before this window existed
  }
  if (vCmp(seen, version) >= 0) return;
  store.set("newsSince", seen);
  whatsNew(seen, version, false).catch(() => store.set("seenVersion", seen));   // (it couldn't be fetched: shown at the next start)
}

/* A few seconds after each save: what changed, in one line (the full list is in the Timeline). */
async function saveSummary(d) {
  try {
    const {changes} = await api(`/api/hood/${encodeURIComponent(current)}/history?limit=80`);
    const fresh = changes.filter(c => c.stamp === d.stamp && c.source !== "you");
    if (!fresh.length) return toast(`${d.name} saved. Nothing new to note.`);
    const sims = simsByGuid(), tmp = document.createElement("div");
    const line = c => { const s = sims.get(c.subject); tmp.innerHTML = describe(c); return `${s ? s.first || fullName(s) : subjectName(c.subject)}: ${tmp.textContent.trim()}`; };
    const say = `${d.name} saved · ` + fresh.slice(0, 3).map(line).join(" · ") + (fresh.length > 3 ? ` · and ${fresh.length - 3} more in the Timeline (N)` : "");
    $("#saveSay").textContent = say;
    toast(say, false, 7000);
  } catch { toast(`${d.name} updated from your latest save`); }
}
const opt = (v, label, sel) => `<option value="${esc(v)}"${sel ? " selected" : ""}>${esc(label)}</option>`;

