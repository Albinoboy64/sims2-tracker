/* ================= Live data from the game (tracker bridge 2, needs TS2 Extender; see live.py) =================
   While a lot is loaded, the bridge reads the Sims there every few seconds: needs, mood, skills, personality and the
   rest, plus their relationships and the game clock. They're shown over the save's values (never stored); when
   the game saves, the save takes over again. */
let liveNow = null, livePolling = false, liveShown = "", lastVisits = {};   // lastVisits: hood -> last time on a lot (7.53)
async function pollLive() {
  if (studioWin) return;
  if (!(gameOpen && playingNow?.where === "lot") || document.hidden || trackerClosed) {
    if (liveNow) { liveNow = null; liveChanged(); }
    return;
  }
  if (livePolling) return;
  livePolling = true;
  try { const r = await api("/api/live"); liveNow = r.live || null; lastVisits = r.last || lastVisits; } catch { liveNow = null; } finally { livePolling = false; }
  liveChanged();
}
setInterval(pollLive, 2000);   // (7.53: was 3 s; the Live link now reads every 2 s)
/* The attached area the game is playing in now ({kind, name}), from the Live link's lot; null at home or unknown. */
function liveArea() {
  if (!liveNow || liveNow.hood !== current || !liveNow.area || liveNow.lot_id == null) return null;
  const h = hoods.find(x => x.id === current);
  return (h?.areas || []).find(a => (a.lots || []).includes(liveNow.lot_id)) || {kind: liveNow.area, name: AREA_TAG[liveNow.area]?.[1] || "another area"};
}
let liveAreaShown = "";
/* " at Club Zap, Downtown": the lot, and the area when it isn't the home neighbourhood. */
function liveAt(l) {
  const a = l === liveNow ? liveArea() : null;
  return l?.lot ? ` at ${esc(l.lot)}${a ? `, ${esc(a.name)}` : ""}` : a ? ` at ${esc(a.name)}` : "";
}
const liveFor = guid => liveNow && liveNow.hood === current ? liveNow.sims?.[guid] || null : null;
function withLive(s) {
  const l = s && liveFor(s.guid);
  if (!l) return s;
  const {needs, mood, ...fields} = l;
  return {...s, ...fields};
}
function relNow(a, b) {
  const r = liveNow?.hood === current ? (liveNow.rels || []).find(x => x[0] === a && x[1] === b) : null;
  return r ? [a, b, r[2], r[3], r[4] ?? relOf(a, b)?.[4] ?? 0, relOf(a, b)?.[5] || 0] : relOf(a, b);
}
function playingLotText(withClock = true) {
  const l = liveNow;
  if (!l?.household) return "on a lot";
  return `the ${esc(l.household.name)} household${liveAt(l)}${withClock ? playingClock() : ""}`;
}
const playingClock = () => liveNow?.clock ? ` · ${esc(liveNow.clock.text)}${liveNow.clock.paused ? " (paused)" : ""}` : "";
function liveChanged() {
  const key = JSON.stringify([liveNow?.household, liveNow?.lot, liveNow?.clock?.text, liveNow?.clock?.paused]);
  if (key !== liveShown) { liveShown = key; if (data) setStatus(); }
  if (panel?.kind === "sim" && ["overview", "rels"].includes(panel.tab) && !panelDirty) {
    const k = JSON.stringify([liveFor(panel.guid), liveNow?.rels?.filter(r => r[0] === panel.guid || r[1] === panel.guid)]);
    // Redrawn as Live's panel is, keeping the keyboard's place; not while a box is typed in (done when it's left) or
    // the ⋯ menu is open (tried again at the next reading): needs change at almost every reading (part 9).
    if (k !== panel.live) {
      const had = panel.live !== undefined;
      if (!had && !liveFor(panel.guid)) panel.live = k;
      else if (typingInPanel()) panelStale = true;
      else if (!$("#dActions .sim-more[open], #dBody details.menu[open]")) { panel.live = k; keepFocus(calmPanel); }
    }
  }
  if (panel?.kind === "live") {
    const k = JSON.stringify([gameOpen, playingNow?.where, liveNow?.hood, liveNow?.clock, liveNow?.sims, liveNow?.household, liveNow?.lot]);
    if (k !== panel.live) { panel.live = k; keepFocus(renderPanel); }
  }
  const ak = JSON.stringify([liveNow?.hood, liveNow?.area, liveNow?.lot_id]);
  if (ak !== liveAreaShown) { liveAreaShown = ak; renderHoods(); }
  liveRail();
}
const NEEDS = [["hunger", "Hunger"], ["comfort", "Comfort"], ["bladder", "Bladder"], ["energy", "Energy"], ["fun", "Fun"],
               ["social", "Social"], ["hygiene", "Hygiene"], ["room", "Room"]];
function needBars(l, noMood) {   // mood and the eight needs, on the game's −100 to 100 scale
  const bar = (label, v) => v == null ? "" : `<span class="lbl">${label}</span><span class="bar need${v < -30 ? " low" : v < 20 ? " mid" : ""}" title="${v} on the game's scale from −100 to 100"><i style="width:${Math.round((v + 100) / 2)}%"></i></span><span class="val">${v < -30 ? "Low" : v < 60 ? "OK" : "Full"}</span>`;
  return `<div class="bars">` + (noMood ? "" : bar("Mood", l.mood)) + NEEDS.map(([k, label]) => bar(label, (l.needs || {})[k])).join("") + `</div>`;
}
function liveHtml(s) {
  const l = liveFor(s.guid);
  if (!l?.needs) return "";
  return `<h3 class="sec"><span class="live-dot" aria-hidden="true"></span>Live from the game${l.visitor ? ` <span class="tag">Visiting</span>` : ""}</h3>`
    + (l.visitor && liveNow?.household?.name ? `<p class="hint" style="margin-top:0">Visiting the ${esc(liveNow.household.name)} household.</p>` : "")
    + needBars(l) + `<p class="hint">Right now in your game. Skills, relationships and the rest below are from the last save, so they update when you save. <button class="btn link small" data-open-live>Everyone on the lot</button></p>`;
}
/* Where Live stands: "on" (Sims on a lot are coming through), "wait" (the game is open, but not on a lot, or nothing
   has come through yet), "setup" (TS2 Extender or the Live link is missing or out of date) or "off" (game closed). */
function liveState() {
  if (liveNow?.sims && Object.keys(liveNow.sims).length) return "on";
  const st = fbState[current], br = st?.bridge;
  if (st && st.install && (st.blocked || !st.extender || !br?.installed || br.current === false || br.silent)) return "setup";   // (7.60: or it didn't start last time)
  return gameOpen ? "wait" : "off";
}
/* The top bar's jump button (7.40): opens the household being played, switching neighbourhood first if needed. */
function jumpUpdate() {
  const b = $("#jumpPlay"), f = liveNow?.household, h = f && hoods.find(x => x.id === liveNow.hood);
  b.hidden = !h;
  if (!h) return;
  $("#jumpTxt").textContent = f.name;
  b.title = liveNow.hood === current ? `Open the ${f.name} household, playing now` : `Go to ${hoodLabel(h)} and open the ${f.name} household`;
  b.setAttribute("aria-label", `Jump to the ${f.name} household, playing now`);
}
$("#jumpPlay").onclick = async () => {
  const f = liveNow?.household, hood = liveNow?.hood;
  if (!f || !hood) return;
  if (hood !== current) await select(hood);
  if (current === hood && data?.families?.some(x => x.id === f.id)) openPanel({kind: "family", id: f.id, tab: "members"});
};
function liveRail() {
  jumpUpdate();
  markPlaying();
  const btn = $("#liveBtn");
  if (!btn) return;
  const s = liveState();
  // (E23) no amber dot once Not now was pressed, unless something already set up needs a hand
  btn.toggleAttribute("data-later", s === "setup" && !fbState[current]?.bridge?.installed && !liveAttention(fbState[current]) && (store.get("liveLater", false) || !!fbState[current]?.snoozed));
  if (btn.dataset.live && btn.dataset.live !== s && panel?.kind === "today") queueMicrotask(renderPanel);   // Today's Playing now follows
  btn.dataset.live = s;
  const att = liveAttention(fbState[current]);   // (7.62) something about TS2 Extender or the Live link needs you
  if ($("#liveBadge")) $("#liveBadge").textContent = att ? "1" : "";
  railTip("liveBtn", att ? `Live: ${/^[A-Z][a-z]/.test(att) ? att[0].toLowerCase() + att.slice(1) : att}` : {on: "Live: your Sims on the lot right now", wait: gameOpen && playingNow?.where === "lot" ? "Live: waiting for the game" : "Live: open a lot in the game to see your Sims here",
               setup: "Live: needs setting up. Click to see how", off: "Live: your Sims' mood and needs while you play a lot"}[s]);
}
/* What about TS2 Extender or the Live link needs you, in a few words, or "" (7.62: the Live button's badge). */
function liveAttention(st) {
  const n = st?.note || {}, br = st?.bridge || {};
  if (!st?.install) return "";
  if (st.interrupted) return "A TS2 Extender change to finish";
  if (st.blocked && st.extender) return "TS2 Extender doesn't work with this copy";
  if (st.blocked || !st.extender) return "";
  if (br.silent) return "The Live link didn't start";
  if (br.restart) return "Restart the game to finish updating";
  if (n.file_check === "different" || n.kind === "update") return "A TS2 Extender update";
  if (br.installed && br.current === false) return "A Live link update";
  return "";
}
/* TS2 Extender and the Live link, in the Live panel only (7.62: their home; Part 8, P7: Settings and the Downloads check link here; they were only under Custom
   content → Game mods, after all the custom content findings). Folded while Live is showing the lot, unless
   something needs you. */
function liveGameHtml(st, folded, setupShown) {
  const inner = st?.install ? gmManageHtml(st, setupShown) : "";
  if (!inner) return "";
  const att = liveAttention(st);
  return folded
    ? `<details class="card live-game" id="liveGame"${panel?.gameBox || att ? " open" : ""}><summary><b>TS2 Extender and the Live link</b>${att ? ` <span class="tag warn">${esc(att)}</span>` : ""}</summary>${inner}</details>`
    : `<section class="card live-game" id="liveGame"><h3 class="sec" style="margin-top:0">TS2 Extender and the Live link</h3>${inner}</section>`;
}
document.addEventListener("toggle", e => { if (e.target.id === "liveGame" && panel?.kind === "live") panel.gameBox = e.target.open; }, true);
function liveSetupHtml(st) {   // what's missing for Live on this copy of the game, and the one step to take
  const br = st?.bridge;
  if (!st || !st.install) return `<p>Live needs TS2 Extender and the tracker's Live link in the game. The tracker hasn't found this neighbourhood's game yet.</p>`;
  if (st.blocked) return `<p>Live needs TS2 Extender, which can't be installed on this copy of the game: ${esc(st.blocked)}</p>`;
  if (!st.extender) return `<p><b>To turn it on:</b> install TS2 Extender (a free game fix) with the Live link. The tracker can do it for you, with the game closed, and Undo takes it out again.</p>`
    + `<p><button class="btn small primary" type="button" data-gm="doit"${gmBusy ? " disabled" : ""}>${st.rpc ? "Use TS2 Extender instead…" : "Install it for me…"}</button> <button class="btn small" type="button" data-gm="what">What it fixes</button></p>`;   // (8.37, item 8) the button itself, not "just below"
  if (!br?.installed) return `<p><b>To turn it on:</b> close the game if it's open, add the Live link, then start the game. The game only loads the Live link when it starts.</p><p><button class="btn small primary" data-gm="bridge-on">Add the Live link</button></p>`;
  if (br.current === false) return `<p><b>A newer Live link is ready.</b> Close the game, update it, then start the game again: the game only loads the Live link when it starts.</p><p><button class="btn small primary" data-gm="bridge-on">Update the Live link</button></p>`;
  if (br.silent) return gmSilentHtml(br);
  return "";
}
/* (8.37, item 8) Live is on the phone view too: its address when that's on, or where to turn it on. */
function livePhoneHtml() {
  const r = panel.phone;
  if (r === undefined) { const lp = panel; lp.phone = null; api("/api/phone").then(x => { lp.phone = x; if (panel === lp) renderPanel(); }).catch(() => {}); return ""; }
  if (!r) return "";
  const at = r.on && r.links?.length ? ` open <code>${esc(r.links[0])}</code> on a phone or tablet on the same Wi-Fi.` : " turn on the phone view, then open its address on a phone or tablet on the same Wi-Fi.";
  return `<p class="hint live-phone"><b>See it on your phone too:</b>${r.on && !r.links?.length ? " the phone view is waiting for your home network." : at} <button class="btn link small" type="button" data-live-phone>Settings → Phone view</button></p>`;
}
document.addEventListener("click", e => { if (e.target.closest?.("[data-live-phone]")) openPanel({kind: "settings", section: "setPhone"}); });
/* Live (7.49): the turn so far, each Sim's aspiration meter, and what changed since the last save. */
function liveTurnHtml(l) {
  const f = l.household, rf = f ? rot().fams?.[f.id] : null, since = l.days_since_save;
  let out = "";
  if (rf?.in !== false && rf?.target) {   // Rotation's turn length: this round's saved days plus those since the save
    const got = (rf.round_days || 0) + (since || 0), pct = Math.min(100, Math.round(got / rf.target * 100));
    out += `<div class="fact"><b>This turn</b><span class="turn-prog" title="Sim days played this turn, counting those since the last save">${got >= rf.target ? "✓ " : ""}${got} of ${daysTxt(rf.target)}<span class="turn-bar"><i style="width:${pct}%"></i></span></span></div>`;
  } else if (since != null) out += `<div class="fact"><b>Since the last save</b><span>${daysTxt(since)}</span></div>`;
  else if (l.old_ages) out += `<div class="fact"><b>Since the last save</b><span class="hint">Update the Live link to count Sim days here</span></div>`;
  if (l.lot_since) out += `<div class="fact"><b>Time on the lot</b><span>${esc(dur(Math.max(0, Date.now() / 1000 - l.lot_since)).replace("about ", ""))}</span></div>`;
  return out;
}
/* What needs the player now (7.53): very low needs or mood, growing up tomorrow, job performance falling. Only the
   household's own Sims; at most six lines. */
function liveWarnings(fam) {
  const name = Object.fromEntries(NEEDS), out = [];
  for (const {s, x} of fam) {
    const who = esc(s.first || fullName(s));
    const low = Object.entries(x.needs || {}).filter(([, v]) => v <= -60).map(([k]) => (name[k] || k).toLowerCase());
    if (low.length) out.push(`${who}: ${low.join(" and ")} very low`);
    else if (x.mood != null && x.mood <= -60) out.push(`${who} is in a very bad mood`);
    // the countdown at 0 is the last day: the game changes them at the next 6 pm (below 0: once they're awake)
    if (x.age_days_left != null && x.age_days_left <= 0 && !/elder|young adult/i.test(s.age || ""))
      out.push(x.age_days_left === 0 ? `${who} grows up at 6 pm` : `${who} grows up once awake`);
    if (x.performance != null && x.performance < -30) out.push(`${who} is ${perfWord(x.performance).toLowerCase()}`);
  }
  return out.slice(0, 6);
}
/* A pet's commands (Live link 21, r64): learned at 1,000 on the game's scale, learning above 0. */
function livePetHtml(c) {
  const all = Object.entries(c || {}), done = all.filter(([, v]) => v >= 1000).map(([k]) => k);
  const going = all.filter(([, v]) => v > 0 && v < 1000).map(([k, v]) => `${k} ${Math.round(v / 10)}%`);
  return done.length || going.length ? `<p class="hint live-pet">${[done.length ? "Knows: " + esc(done.join(", ")) : "",
    going.length ? "Learning: " + esc(going.join(", ")) : ""].filter(Boolean).join(" · ")}</p>` : "";
}
/* Money, bills and the lot's value (Live link 13 and 15), or Seasons' weather. */
function liveWorldHtml(l, part) {
  let out = "";
  const f = l.funds;
  if (part === "money" && f && Number.isFinite(f.now)) {
    const d = Number.isFinite(f.saved) ? f.now - f.saved : 0;
    out += `<div class="fact"><b>Money</b><span>${money(f.now)}${d ? ` <span class="hint" title="Since the last save">(${d > 0 ? "+" : "−"}${money(Math.abs(d))})</span>` : ""}</span></div>`;
  }
  const h = l.home || {};
  if (part === "money" && h.bills && h.bills[0] + h.bills[1] > 0)
    out += `<div class="fact"><b>Bills</b><span title="Utility bills so far, as the game counts them">${money(h.bills[0])} power · ${money(h.bills[1])} water</span></div>`;
  if (part === "money" && Number.isFinite(h.lot_value))
    out += `<div class="fact"><b>${l.community ? "This lot's value" : "Lot value"}</b><span${l.community ? ` title="A community lot: its value isn't the household's"` : ""}>${money(h.lot_value)}${Number.isFinite(h.objects_value) ? ` <span class="hint" title="As of when the lot was loaded: the game updates it then">+ ${money(h.objects_value)} of objects</span>` : ""}</span></div>`;
  const b = l.biz;   // (Live link 21, r64) an Open for Business lot's takings
  if (part === "money" && b && Number.isFinite(b.profit)) {
    const now = b.now ? `${money(b.now.income)} in, ${money(b.now.expenses)} out since opening` : "";
    out += `<div class="fact"><b>Business</b><span title="Read from the game while you play">${now ? now + " · " : ""}${money(b.profit)} profit in all`
      + `${Number.isFinite(b.rank) && b.rank > 0 ? ` <span class="hint">· rank ${b.rank}</span>` : ""}</span></div>`;
  }
  const w = l.weather || {};
  if (part === "weather" && w.season) {
    // (17 Dec sitting, r61) snow lying, and the game's overcast flag when nothing falls (it can be off while it snows)
    const sky = [w.precip ? [w.intensity, w.precip].filter(Boolean).join(" ") : w.cloudy ? "overcast" : "",
                 w.ground === 2 ? "deep snow on the ground" : w.ground === 1 ? "snow on the ground" : ""].filter(Boolean);
    out += `<div class="fact"><b>Weather</b><span>${esc([w.season, ...sky].join(" · "))}</span></div>`;
  }
  return out;
}
/* Today, after a session (7.53): the household's last time on a lot, as Live last saw it. */
function lastVisitHtml() {
  const v = lastVisits[current];
  if (!v || !v.household || !data?.families?.some(f => f.id === v.household.id) || Date.now() / 1000 - v.until > 12 * 3600) return "";
  const sims = simsByGuid(), bits = [];
  if (v.since && v.until > v.since) bits.push(esc(dur(v.until - v.since).replace("about ", "")));
  if (v.days) bits.push(daysTxt(v.days));
  const d = v.funds && Number.isFinite(v.funds.saved) ? v.funds.now - v.funds.saved : 0;
  if (d) bits.push(`${d > 0 ? "+" : "−"}${money(Math.abs(d))}`);
  const changes = Object.entries(v.changes || {}).map(([g, c]) => { const s = sims.get(g); const h = s ? liveChangesHtml(c, sims) : ""; return h ? h.replace("Since the last save:", `${esc(s.first || fullName(s))}:`) : ""; }).filter(Boolean);
  return `<section class="card today-card"><h3 class="sec">Last time on the lot</h3><p><b>The ${esc(v.household.name)} household</b>${v.lot ? ` at ${esc(v.lot)}` : ""} · ended ${esc(clock(v.until))}</p>`
    + (bits.length ? `<p>${bits.join(" · ")}</p>` : "") + changes.join("")
    + `<p class="hint">As Live last saw it, counted from the save before. If the game wasn't saved at the end, the game didn't keep it.</p></section>`;
}
function liveTurnDone(l) {
  const f = l.household, rf = f ? rot().fams?.[f.id] : null;
  return rf?.in !== false && rf?.target && (rf.round_days || 0) + (l.days_since_save || 0) >= rf.target;
}
/* The game's aspiration levels ("Aspiration - Get Level", research note G2): platinum from 75, gold from 50, then 25, 0
   and -50; failure at -99 or lower. Decay alone stops at -70. */
const aspWord = v => v >= 75 ? "Platinum" : v >= 50 ? "Gold" : v >= 0 ? "OK" : v >= -50 ? "Low" : v > -99 ? "Near failure" : "Failure";
function liveAspHtml(s, x) {
  if (x.asp_meter == null || /baby|toddler/i.test(s.age || "")) return "";
  const v = x.asp_meter;
  return `<div class="bars live-asp"><span class="lbl">Aspiration</span><span class="bar need${v < -50 ? " low" : v < 0 ? " mid" : ""}" title="${v}: gold from 50, platinum from 75, failure at −99"><i style="width:${Math.round((v + 100) / 2)}%"></i></span><span class="val">${aspWord(v)}</span></div>`
    + ((x.asp_points ?? s.asp_points) ? `<small class="hint live-points">${(x.asp_points ?? s.asp_points).toLocaleString()} Reward points</small>` : "");   // (from the save since Live link 16)
}
function liveDoingHtml(d, sims) {   // what the Sim is busy with (Live link 12)
  if (!d) return "";
  const o = d.with && sims.get(d.with);
  const what = o ? `With ${esc(o.first || fullName(o))}` : d.what ? `Using: ${esc(d.what)}` : "";
  return what ? `<small class="live-doing"${d.full ? ` title="${esc(d.full)}"` : ""}>${what}${d.auto ? ` <span class="hint" title="They chose it themselves">· free will</span>` : ""}</small>` : "";
}
function liveChangesHtml(c, sims) {
  if (!c) return "";
  const sk = Object.fromEntries(SKILLS);
  const parts = (Number.isFinite(c.performance) ? [`job performance ${c.performance > 0 ? "+" : "−"}${Math.abs(c.performance)}`] : [])   // (7.56: what Live link 16 and later still read)
    .concat(Object.entries(c.skills || {}).map(([k, d]) => `${esc(sk[k] || k)} ${d > 0 ? "+" : "−"}${Math.abs(d)}`))
    .concat((c.rels || []).map(([g, d]) => { const o = sims.get(g); return o ? `relationship with ${esc(o.first || fullName(o))} ${d > 0 ? "+" : "−"}${Math.abs(d)}` : ""; }).filter(Boolean));
  return parts.length ? `<p class="live-changes"><b>Since the last save:</b> ${parts.join(" · ")}</p>` : "";
}
function renderLivePanel() {
  const s = liveState(), l = liveNow, st = fbState[current];
  const lp = panel;
  if (!st && !panel.asked) { panel.asked = true; api(`/api/hood/${encodeURIComponent(current)}/firstborn`).then(r => { fbState[current] = r; lp.fbErr = null; if (panel?.kind === "live") renderPanel(); liveRail(); })
    .catch(e => { lp.fbErr = e; if (panel === lp) renderPanel(); }); }
  const sub = {on: l?.household ? `The ${esc(l.household.name)} household${liveAt(l)}` : "On a lot now", wait: "Waiting for a lot", setup: "Not set up yet", off: "The game is closed"}[s];
  morphHtml($("#dHead"), `<span class="face icon" aria-hidden="true">${ic("live")}</span><div class="d-title"><h2 id="dName" tabindex="-1">Live</h2><p>${sub}</p></div>` + closeBtn);
  if ($("#dActions").innerHTML) $("#dActions").innerHTML = "";
  setTabs([]);
  const body = $("#dBody");
  if (s !== "on") {
    const setup = !st && panel.fbErr ? errorCard("Couldn't check this neighbourhood's game", panel.fbErr, () => { if (panel === lp) { lp.asked = false; lp.fbErr = null; renderPanel(); } }, true) : liveSetupHtml(st);
    // (8.37, item 8) set-up first, when there's set-up to do; then what Live shows once it's on, and the phone
    const say = s === "wait" ? (playingNow?.where === "lot" ? `<p>The game is on a lot, but nothing has come through yet. It usually takes a few seconds.</p>` : `<p>The game is open. Load a household's lot and their Sims appear here.</p>`)
        : s === "off" ? `<p${setup ? ` class="hint"` : ""}>${setup ? "Once it's set up, start" : "Start"} the game and load a lot. Every Sim there shows here with their mood and needs, updated every few seconds.</p>` : "";
    body.innerHTML = `<section class="card today-card"><h3 class="sec">${setup && s !== "wait" ? "Set up Live" : s === "wait" ? (playingNow?.where === "lot" ? "Waiting for the game" : "Open a lot in the game") : "Live starts when you play"}</h3>`
      + (setup && s !== "wait" ? setup + say : say + setup) + livePhoneHtml() + `</section>` + liveGameHtml(st, false, !!setup)
      + `<p class="hint">Live reads the game while you play and never changes it. When you save, the save takes over again.</p>`;
    return;
  }
  if (l.hood !== current) {
    const h = hoods.find(x => x.id === l.hood);
    body.innerHTML = `<div class="empty"><h2>You're playing ${esc(h?.name || "another neighbourhood")}</h2>Live shows the Sims of the neighbourhood you're playing.</div>`
      + (h ? `<p><button class="btn small primary" data-live-hood="${esc(h.id)}">Show ${esc(h.name)}</button></p>` : "")
      + liveGameHtml(st, true);   // this neighbourhood's game: TS2 Extender's one home stays here (review of 8617a8e)
    return;
  }
  const sims = simsByGuid(), rows = Object.entries(l.sims).map(([g, x]) => ({s: sims.get(g), x})).filter(r => r.s)
    .sort((a, b) => ((b.s.guid === l.selected) - (a.s.guid === l.selected)) || (!!a.x.visitor - !!b.x.visitor) || (a.x.mood ?? 0) - (b.x.mood ?? 0));
  const unseen = (l.unseen || []).map(g => sims.get(g)).filter(Boolean);   // household Sims not found (7.43)
  const clock = l.clock ? `${esc(l.clock.text)}${l.clock.paused ? " · paused" : l.clock.speed ? ` · speed ${l.clock.speed}` : ""}` : "";
  // 7.53 layout: what needs you first, then the lot at a glance, the household, visitors by their job, and anyone
  // in the household who isn't here
  const fam = rows.filter(r => !r.x.visitor), vis = rows.filter(r => r.x.visitor), warn = liveWarnings(fam);
  const mood = x => x.mood != null ? `<span class="live-mood${x.mood < -30 ? " low" : ""}" title="Mood: ${x.mood} on the game's scale from −100 to 100">Mood ${x.mood < -30 ? "low" : x.mood < 60 ? "OK" : "great"}</span>` : "";
  const who = (r, sub) => `<div class="live-who">${faceHtml(r.s)}<div><button class="simlink" data-open-sim="${r.s.guid}">${esc(fullName(r.s))}</button>`
    + (r.s.guid === l.selected ? ` <span class="tag live-sel" title="The Sim you have selected in the game">Selected</span>` : "")
    + `<small>${esc(sub)}</small>${liveDoingHtml(r.x.doing, sims)}</div>${mood(r.x)}</div>`;
  const notes = [l.home?.ageing === false ? "Ageing is off in this game, so nobody grows up." : "",
                 l.home?.free_will === 0 ? "Free will is off: Sims only do what you tell them." : ""].filter(Boolean);
  morphHtml(body, (l.restart ? `<p class="live-restart" role="status">⚠ <b>Restart the game to finish updating.</b> The game is still using the older Live link. The new one starts the next time you start the game.</p>` : "")
    + (warn.length ? `<section class="live-warn" role="status"><b>⚠ Needs you</b><ul>${warn.map(w => `<li>${w}</li>`).join("")}</ul></section>` : "")
    + `<div class="facts"><div class="fact"><b>Game time</b><span>${clock || "–"}</span></div>` + liveWorldHtml(l, "weather")
    + `<div class="fact"><b>Sims here</b><span>${fam.length}${vis.length ? ` + ${vis.length} visitor${vis.length === 1 ? "" : "s"}` : ""}</span></div>`
    + liveTurnHtml(l) + liveWorldHtml(l, "money")
    + (l.new?.length ? `<div class="fact wide"><b>New since the last save</b><span>${esc(l.new.join(", "))}</span></div>` : "") + `</div>`
    + (notes.length ? `<p class="hint live-notes">${notes.join(" ")}</p>` : "")
    + (liveTurnDone(l) ? `<p class="hint live-turn-done">✓ This household's turn is done. Save when you're ready, and Rotation moves on to the next household.</p>` : "")
    + fam.map(r => `<section class="card live-sim${r.s.guid === l.selected ? " selected" : ""}">${who(r, [r.x.ghost && "Ghost", r.s.age].filter(Boolean).join(" · "))}`
      + `${needBars(r.x, true)}${liveAspHtml(r.s, r.x)}${livePetHtml(r.x.commands)}${liveChangesHtml(l.changes?.[r.s.guid], sims)}</section>`).join("")
    + (vis.length ? `<h3 class="sec live-vis-head">Visitors</h3>` + vis.map(r => `<section class="card live-sim live-visitor${r.s.guid === l.selected ? " selected" : ""}">`
      + who(r, [r.x.ghost ? "Ghost" : r.x.role || "Visitor", r.s.age].filter(Boolean).join(" · ")) + liveChangesHtml(l.changes?.[r.s.guid], sims) + `</section>`).join("") : "")
    + (unseen.length ? `<section class="card live-unseen"><h3 class="sec">Not seen on the lot</h3><div class="live-unseen-list">`
      + unseen.map(x => `<span class="live-who">${faceHtml(x)}<button class="simlink" data-open-sim="${x.guid}">${esc(fullName(x))}</button></span>`).join("")
      + `</div><p class="hint">Away at work or school, or the Live link hasn't found them yet. It keeps looking.</p></section>` : "")
    + `<p class="hint">Needs, mood, aspiration and what they're doing update every few seconds while you play. Click a name for their skills, relationships and the rest, from the last save.</p>`
    + liveGameHtml(st, true));
}
/* Put new HTML in el, replacing only the top-level parts that changed: what has focus, and notices a screen reader
   has already read, stay as they are when their part didn't change (Live redraws every few seconds; Part 8). */
function morphHtml(el, html) {
  const tpl = document.createElement("template"); tpl.innerHTML = html;
  foldMore(tpl.content);   // folded as the page folds it (and opened as the player left it), so unchanged parts match (review of 65f6975)
  const next = [...tpl.content.childNodes], old = [...el.childNodes];
  if (old.length !== next.length) return el.replaceChildren(...next);
  next.forEach((n, i) => { if (!old[i].isEqualNode(n)) old[i].replaceWith(n); });
}
/* (audit of 8.47, item 40) Run a redraw, but where it writes these elements' HTML whole, change only what differs, down
   to a single number: a screen reader's place, selected text and an open tooltip stay put (a Sim's page is drawn again at
   every Live reading, about every 2 s). The redraw itself doesn't change. */
function calmly(sels, run) {
  const els = sels.map(s => $(s)).filter(Boolean), html = Object.getOwnPropertyDescriptor(Element.prototype, "innerHTML");
  for (const el of els) Object.defineProperty(el, "innerHTML", {configurable: true, get: () => html.get.call(el), set(v) {
    const tpl = document.createElement("template"); tpl.innerHTML = v;
    foldMore(tpl.content);
    morphInto(el, tpl.content);
  }});
  try { return run(); } finally { for (const el of els) delete el.innerHTML; }
}
/* The open window drawn again for newer figures: a Sim's page changes only what differs, at a Live reading and (324) when
   the game saves; a page with a goal being written, and every other window, is drawn whole. */
function calmPanel() {
  if (panel?.kind !== "sim" || !["overview", "rels"].includes(panel.tab) || panel.goalForm) return renderPanel();
  return calmly(["#dHead", "#dActions", "#dTabs", "#dBody"], renderPanel);
}
/* el's children made the same as next's, keeping every node that can stay. A form control that differs is replaced whole
   (what's typed or ticked in it isn't in its HTML), and so is anything of another kind, id or data- name. */
function morphInto(el, next) {
  const kind = n => n.nodeType !== 1 ? n.nodeType : [n.tagName, n.id, ...[...n.attributes].filter(a => a.name.startsWith("data-")).map(a => a.name + "=" + a.value)].join("|");
  let at = el.firstChild;
  for (const want of [...next.childNodes]) {
    // the next old one of this kind, when something was added or taken away in between
    let have = at;
    if (have && kind(have) !== kind(want)) {
      const k = kind(want);
      while (have && kind(have) !== k) have = have.nextSibling;
      if (have) while (at !== have) { const gone = at; at = at.nextSibling; gone.remove(); }
    }
    if (!have) { el.insertBefore(want, at); continue; }
    at = have.nextSibling;
    if (have.isEqualNode(want)) continue;
    if (have.nodeType !== 1) { have.data = want.data; continue; }
    if (have.matches("input, select, textarea, canvas, svg") || have._html !== undefined) { have.replaceWith(want); continue; }
    for (const a of [...have.attributes]) if (!want.hasAttribute(a.name) && !(a.name === "open" && have.matches("details"))) have.removeAttribute(a.name);
    for (const a of want.attributes) if (have.getAttribute(a.name) !== a.value) have.setAttribute(a.name, a.value);
    morphInto(have, want);
  }
  while (at) { const gone = at; at = at.nextSibling; gone.remove(); }
}
/* Run a redraw of the open window; if it took away the focused control, focus the same control again. (8.35) Also in
   the bigger view, after a redraw that waits (run may be async), and a button whose words changed (Show / Hide the
   empty sections) by its first data- attribute. */
function keepFocus(run) {
  const a = document.activeElement, d = a?.closest?.("#lightbox") || $("#drawer");
  const fold = a?.matches?.("details[data-more-key] > summary") ? `details[data-more-key="${CSS.escape(a.parentElement.dataset.moreKey)}"] > summary`
    : a?.matches?.("details[id] > summary") ? `#${CSS.escape(a.parentElement.id)} > summary` : null;
  const sel = a && a !== document.body && d.contains(a) ? (a.id ? "#" + CSS.escape(a.id) : fold
    || ["data-open-sim", "data-gm", "data-live-hood", "data-close", "data-open-live"].filter(n => a.hasAttribute(n)).map(n => `[${n}="${CSS.escape(a.getAttribute(n))}"]`)[0]) : null;
  // Anything else (a Sim's page buttons, the ⋯ menu): the control at the same place in the same part, if it's still the
  // same kind of control with the same name (part 9: a Sim's page is redrawn at each Live reading).
  const part = !sel && a && d.contains(a) ? a.closest("#dHead, #dActions, #dTabs, #dBody") : null;
  const FOC = "a[href], button, input, select, textarea, summary, [tabindex]";
  const nameOf = el => el.getAttribute("aria-label") || el.textContent.trim().slice(0, 80);
  const at = part ? [...part.querySelectorAll(FOC)].indexOf(a) : -1, was = at >= 0 ? [a.tagName, nameOf(a)] : null;
  const keys = !sel && a && d.contains(a) ? [...a.attributes].filter(x => x.name.startsWith("data-")).map(x => `[${x.name}="${CSS.escape(x.value)}"]`) : [];
  // (1852: one in a ⋯ menu that the redraw shut can't take the keyboard, so its ⋯ does)
  const to = el => (el?.closest("details.menu:not([open])")?.querySelector("summary") || el)?.focus({preventScroll: true});
  const back = () => {
    if (!a || a.isConnected) return;
    if (!sel && was) {
      const same = [...part.querySelectorAll(FOC)][at];
      if (same && same.tagName === was[0] && nameOf(same) === was[1]) return to(same);
    }
    if (keys.length) {   // (1851: by all of them, since the heart and the thumb share the first; 1972: one that says nothing of whose it is, only where there's one)
      const all = d.querySelectorAll(keys.join("")), one = keys.find(k => !k.endsWith('=""]'));
      return to(all.length && (one || all.length === 1) ? all[0] : one ? d.querySelector(one) : null);
    }
    if (!sel) return;
    const el = d.querySelector(sel);
    // A heading was focused (its new copy has no tabindex, so focus would drop to the page): review of b446a54.
    if (el && !el.matches("a[href], button, input, select, textarea, summary") && !el.hasAttribute("tabindex")) el.tabIndex = -1;
    el?.focus({preventScroll: true});
  };
  const r = run();
  if (r?.then) return r.then(v => (back(), v));
  back();
}
document.addEventListener("click", e => {
  if (e.target.closest("[data-open-live]")) return openPanel({kind: "live"});
  const h = e.target.closest("[data-live-hood]");
  if (h) return select(h.dataset.liveHood);
});
/* Every lot in the neighbourhood (and its attached areas): who lives where, and what each lot is. */
$("#liveBtn").onclick = () => hasData() && openPanel({kind: "live"});
$("#mapLots").onclick = () => hasData() && openPanel({kind: "lots"});
function renderLotsPanel() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("building")}</span><div class="d-title"><h2 id="dName">Lots</h2><p>Every lot in ${esc(data.name)}, and who lives where</p></div>` + closeBtn;
  $("#dActions").innerHTML = `<button class="btn small" id="lotsMap">Open the map</button>`; setTabs([]);
  $("#lotsMap").onclick = () => openMap();
  const lots = data.lots || [];
  const story = data.about ? `<p class="about-text">${esc(data.about)}</p>` : "";
  if (!lots.length) { $("#dBody").innerHTML = story + `<div class="empty"><h2>No lots yet</h2>Save in the game and the tracker reads every lot.</div>`; return; }
  const here = (l, f) => f.lot === l.id && (f.area || "") === (l.area || "") && f.household;
  const who = l => data.families.filter(f => here(l, f));
  const groups = LOT_KINDS.map(([k, , title]) => [title, l => lotCat(l, who(l)) === k]);   // (8.35) the map's kinds and names
  const areaName = a => a ? (AREA_TAG[a]?.[1] || a) : "";
  const used = new Set();
  $("#dBody").innerHTML = story + groups.map(([title, test]) => {
    const list = lots.filter(l => !used.has(l) && test(l)).sort((a, b) => (a.area || "").localeCompare(b.area || "") || a.name.localeCompare(b.name));
    list.forEach(l => used.add(l));
    return list.length ? `<h3 class="sec">${title} <span class="count">${list.length}</span></h3><ul class="lot-list">` + list.map(l => `<li><b>${esc(l.name || "A lot")}</b>`
      + ` <small>${esc([l.kind, areaName(l.area)].filter(Boolean).join(" · "))}</small>`
      + (who(l).length ? `<div>${who(l).map(f => `<button class="simlink" data-act="family" data-id="${f.id}">${esc(f.name)}</button>`).join(", ")}</div>` : "")
      + (l.desc ? `<div class="hint">${esc(l.desc)}</div>` : "") + (l.type !== 9 ? ` <button class="simlink" data-map-lot="${l.id}">Show on map</button>` : "") + `</li>`).join("") + `</ul>` : "";
  }).join("") + `<p class="hint">Lot names, types and descriptions, from your save. Live shows a lot's value while you're playing on it.</p>`;
}
/* ================= Looks: your own pretty / ugly rating ================= */
/* Kept in the tracker only (never in the game). "pretty-like" / "ugly-like" were rated along with a Sim
   whose face shape is like theirs (Similar faces); a rating you give a Sim yourself always wins. */
const LOOK = {pretty: ["rate_pretty", "Pretty"], ugly: ["rate_ugly", "Ugly"]};   // (281) line icons, filled once rated
function looksButtons(s, big) {
  const v = mine(s, "looks"), base = v.replace("-like", ""), like = v.endsWith("-like");
  return Object.entries(LOOK).map(([k, [icon, word]]) => {
    const on = base === k, tip = on ? `Rated ${word.toLowerCase()}${like ? " along with a Sim with a similar face" : ""}. Click to clear.` : `Rate ${s.first || "this Sim"} ${word.toLowerCase()}`;
    // (rated along with a Sim who has a similar face: coloured, but not filled)
    return `<button class="lk${big ? " big" : ""}${on ? " on" : ""}${on && like ? " like" : ""}" type="button" data-look="${s.guid}" data-v="${k}" aria-pressed="${on}" aria-label="${esc(tip)}" title="${esc(tip)}">${ic(icon + (on && !like ? "_filled" : ""))}</button>`;
  }).join("");
}
async function setLooks(guids, value) {
  try {
    if (guids.length === 1 && !value.endsWith("-like")) await api(`/api/notes/${encodeURIComponent(current)}`, {key: guids[0], field: "looks", value});
    else await api(`/api/looks/${encodeURIComponent(current)}`, {keys: guids, value});
    for (const g of guids) {
      const n = data.notes[g] = data.notes[g] || {};
      if (value.endsWith("-like") && ["pretty", "ugly"].includes(n.looks)) continue;   // the server keeps your own ratings too
      n.looks = value;
    }
    render();
    if (panel?.kind === "sim") keepFocus(renderPanel);   // (8.35) the keyboard stays on the rating
    return true;
  } catch (e) { toast(couldnt("save the rating", e), true); return false; }   // the caller's Undo is only for a saved change
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-look]");
  if (!b) return;
  const s = simsByGuid().get(b.dataset.look);
  if (!s) return;
  const now = mine(s, "looks").replace("-like", "");
  const v = now === b.dataset.v && !mine(s, "looks").endsWith("-like") ? "" : b.dataset.v;
  setLooks([s.guid], v).then(ok => ok && toast(v ? `${s.first} rated ${LOOK[v][1].toLowerCase()}` : `Rating cleared for ${s.first}`));
});
/* Similar faces: Sims whose face shape (from the save's own 3D faces) is like this Sim's. */
async function openLookalikes(guid) {
  panel.tab = "overview";
  const st = panel.look = {guid, busy: true, pct: 0, text: "Comparing faces…"};
  renderPanel();
  try {
    for (let i = 0; ; i++) {
      const r = await api(`/api/lookalikes/${encodeURIComponent(current)}/${guid}.json`);
      if (panel?.look !== st) return;
      if (r.state === "working") {
        if (i >= 400) { Object.assign(st, {busy: false, res: {state: "error", error: "Comparing faces is taking much longer than usual (over 8 minutes). Close this and try again later: what's done so far is kept."}}); break; }
        st.pct = r.pct; st.text = r.text;
        // only the bar changes, so Cancel keeps the keyboard and the page isn't redrawn every 1.2 s (part 9)
        const bar = $("#dBody .lookalike .prog");
        if (bar && panel?.kind === "sim" && panel.tab === "overview") bar.outerHTML = progHtml(st.pct || 0, st.text || "Comparing faces"); else renderPanel();
        await new Promise(x => setTimeout(x, 1200)); continue;
      }
      Object.assign(st, {busy: false, res: r});
      break;
    }
  } catch (e) { Object.assign(st, {busy: false, res: {state: "error", error: e.message || "the tracker didn't answer"}}); }
  if (panel?.look === st) renderPanel();
}
function lookalikeHtml(s) {
  const st = panel.look;
  if (!st || st.guid !== s.guid) return "";
  const head = `<section class="lookalike" aria-label="Sims with a similar face"><h3>Sims with a face like ${esc(s.first)}'s</h3>`;
  if (st.busy) return head + progHtml(st.pct || 0, st.text || "Comparing faces") + `<button class="btn small" data-lk-close>Cancel</button></section>`;
  const r = st.res || {};
  const close = `<button class="btn small link" data-lk-close>Close</button>`;
  if (r.state === "error") return head + `<p class="hint" role="alert">${esc(couldnt("compare the faces", r.error || "the tracker didn't answer"))}</p>${close}</section>`;
  if (r.missing) return head + `<p class="hint">The game hasn't saved a grown-up 3D face for ${esc(s.first)} yet, so there's nothing to compare. Toddlers and children get one when they grow up.</p>${close}</section>`;
  const sims = simsByGuid(), L = r.levels;
  const word = d => d < 0.5 ? "same face shape" : d <= L.very ? "very alike" : d <= L.alike ? "alike" : "a bit alike";
  const all = r.similar.filter(([g, d]) => d <= L.bit && sims.get(g) && !sims.get(g).dead && !sims.get(g).gone && (sims.get(g).first || sims.get(g).last));
  const list = all.slice(0, 48), more = all.length - list.length;
  if (!list.length) return head + `<p class="hint">Nobody in this neighbourhood has a face much like ${esc(s.first)}'s.</p>${close}</section>`;
  const mark = x => { const v = mine(x, "looks"); const [icon, word] = LOOK[v.replace("-like", "")] || []; return icon ? ` ${ic(icon + (v.endsWith("-like") ? "" : "_filled"), "lk-mark")}<span class="sr">rated ${word.toLowerCase()}</span>` : ""; };
  return head + `<p class="hint" style="margin:0">Compared by the shape of their face, from the 3D faces in your save (not skin, hair or make-up): many townies share one of the game's ready-made face shapes. Tick who to rate; the closest are ticked already.</p>`
    + `<div class="lk-list">${list.map(([g, d]) => { const x = sims.get(g); return `<label class="lk-item"><input type="checkbox" data-lk-pick="${g}"${d <= L.very ? " checked" : ""}>${faceHtml(x, "", true)}<span><b>${esc(fullName(x))}</b>${mark(x)}<small>${word(d)}${x.playable ? "" : " · townie"}</small></span></label>`; }).join("")}</div>`
    + (more ? `<p class="hint" style="margin:4px 0 0">And ${more} more a bit alike, not listed.</p>` : "")
    + `<div class="lk-actions"><button class="btn small primary" data-lk-rate="pretty-like">${ic("rate_pretty")} Rate the ticked ones pretty</button><button class="btn small" data-lk-rate="ugly-like">${ic("rate_ugly")} Rate the ticked ones ugly</button>`
    + `<button class="btn small link" data-lk-rate="">Clear their ratings</button>${close}</div>`
    + `<p class="hint" style="margin:6px 0 0">A rating you gave a Sim yourself is never changed here.</p></section>`;
}
document.addEventListener("click", e => {
  const h = e.target.closest("[data-heir]");
  if (h) { const s = simsByGuid().get(h.dataset.heir); if (s) setHeir(s.guid, !isHeir(s)); return; }
  const j = e.target.closest("[data-jump]");
  if (j) { e.preventDefault(); const to = document.getElementById(j.dataset.jump); if (to?.tagName === "DETAILS") to.open = true; to?.scrollIntoView({block: "start", behavior: smooth()}); return; }
  if (e.target.closest("[data-goal-jump]") && panel?.kind === "sim") {
    if (panel.tab !== "overview") { panel.tab = "overview"; panel.goalAt = true; renderPanel(); }
    else $("#goalCard")?.scrollIntoView({block: "start", behavior: smooth()});
    return;
  }
  const sv = e.target.closest("[data-story-view]");
  if (sv && panel?.kind === "sim") { panel.storyView = sv.dataset.storyView === "1"; return renderPanel(); }
  const o = e.target.closest("[data-lookalikes]");
  if (o) return openLookalikes(o.dataset.lookalikes);
  if (e.target.closest("[data-lk-close]")) { panel.look = null; return renderPanel(); }
  const r = e.target.closest("[data-lk-rate]");
  if (!r) return;
  const picked = [...document.querySelectorAll("[data-lk-pick]:checked")].map(c => c.dataset.lkPick);
  if (!picked.length) return toast("Tick at least one Sim", false);
  const v = r.dataset.lkRate, sims = simsByGuid(), was = new Map(picked.map(g => [g, data.notes[g]?.looks || ""]));
  setLooks(picked, v).then(ok => ok && undoToast(v ? `${picked.length} Sim${picked.length === 1 ? "" : "s"} rated ${v.startsWith("pretty") ? "pretty" : "ugly"}` : `Cleared ${picked.length} rating${picked.length === 1 ? "" : "s"}`, async () => {
    const by = new Map();
    for (const [g, old] of was) if (sims.get(g)) (by.get(old) || by.set(old, []).get(old)).push(g);
    for (const [old, gs] of by) await setLooks(gs, old);
    toast("Ratings put back");
  }));
});

/* ================= iconic Sims ================= */
/* The fan favourites (the owner's list): each with a short bio (the game's own story in our own words where
   it has one, otherwise what fans make of them) and the fan memes about them. Checked against The Sims Wiki,
   TV Tropes and fan forums; anything fans only suspect is called a theory. */
const ICONIC = [   // [section, title, names (as in the save), bio, "game" (the game's own story) or "fans", memes]
  ["Pleasantview", "Bella Goth", ["Bella Goth"], "Mortimer's wife and the series' great mystery. She vanished just before The Sims 2 begins (the game hints at aliens), leaving Mortimer to raise Cassandra and Alexander. A Bella Goth with no memory of her family turns up in Strangetown.", "game",
    ["“Where's Bella?” is the fandom's oldest question, and every new game starts the theories again.",
     "The Strangetown Bella: a clone, an alien copy, or just a glitch? Fans have argued about it for twenty years (theories).",
     "Some fans blame Don Lothario, or the Caliente sisters, who moved to town the night she vanished (theories).",
     "Bringing her home: plenty of players move the Strangetown Bella into the Goth house."]],
  ["Pleasantview", "Mortimer Goth", ["Mortimer Goth"], "Bella's husband, now an elder, raising Cassandra and Alexander alone since she vanished. Dina Caliente has her eye on him, and on his fortune.", "game",
    ["The classic plan: let Dina marry him and watch the clock (he's an elder; she wants the inheritance).",
     "Many players won't let him remarry: he's still waiting for Bella."]],
  ["Pleasantview", "Cassandra Goth", ["Cassandra Goth"], "The Goths' daughter, engaged to Don Lothario, who is secretly seeing other women. Darren Dreamer is in love with her.", "game",
    ["Go straight to the wedding and Don can leave her at the altar: one of the game's best-known heartbreaks.",
     "The fans' favourite fix: dump Don, marry Darren Dreamer.",
     "“Poor Cassandra” is practically her full name in the fandom."]],
  ["Pleasantview", "Alexander Goth", ["Alexander Goth"], "Bella and Mortimer's young son, growing up without his mother.", "game", []],
  ["Pleasantview", "Don Lothario", ["Don Lothario"], "Pleasantview's ladies' man: engaged to Cassandra Goth while seeing both Caliente sisters and the Pleasants' maid.", "game",
    ["His surname means a womaniser, and he has lived up to it in more than one Sims game.",
     "Leaving Cassandra at the altar made him the fandom's favourite villain.",
     "Bella turned him down not long before she vanished, so some fans suspect him (theory)."]],
  ["Pleasantview", "Dina Caliente", ["Dina Caliente"], "The scheming Caliente twin, after Mortimer Goth's money while also seeing Don Lothario.", "game",
    ["Fan lore makes the Calientes a quarter alien: their father was born after an alien abduction (from fan wikis, not shown in the game).",
     "Marry Mortimer, wait, inherit: the most-played gold-digger story in Pleasantview.",
     "She and Nina arrived the night Bella vanished, and fans have never let that go."]],
  ["Pleasantview", "Nina Caliente", ["Nina Caliente"], "The romantic Caliente twin, in love with Don Lothario, who is also seeing her sister.", "game",
    ["The twin who actually loves Don, so players often rescue her from him.",
     "Shares the quarter-alien family tree fans love to point out."]],
  ["Pleasantview", "Brandi Broke", ["Brandi Broke"], "A widow raising teenage Dustin and baby Beau after her husband Skip died in a “pool ladder incident”, with no life insurance to fall back on.", "game",
    ["Skip's pool ladder death is the most famous death in Sims 2 lore, and fans joke Brandi took the ladder away.",
     "Rags to riches: the Brokes are the family players pick when they want a struggle.",
     "Skip turned up alive in The Sims 4: Adventure Awaits, and fans asked what he had to explain."]],
  ["Pleasantview", "Dustin Broke", ["Dustin Broke"], "Brandi's rebellious teenage son, already in trouble when the game begins.", "game", []],
  ["Pleasantview", "Daniel Pleasant", ["Daniel Pleasant"], "Married to Mary-Sue, father of the twins Angela and Lilith, and secretly in a romance with the family's maid.", "game", []],
  ["Pleasantview", "Angela Pleasant", ["Angela Pleasant"], "Lilith's twin, the daughter her parents seem to favour.", "game", []],
  ["Pleasantview", "Lilith Pleasant", ["Lilith Pleasant"], "Angela's twin and the goth of the family, who feels her parents favour her sister.", "game",
    ["The “un-favourite” twin: players love fixing Lilith's life, often at Angela's expense.",
     "Fan stories often cast Angela as a spoiled Mary Sue.",
     "Her Sims 4 return as a stylish vampire kept her a fan favourite."]],
  ["Pleasantview", "Darren Dreamer", ["Darren Dreamer"], "A widower raising his son Dirk, and in love with Cassandra Goth.", "game", []],
  ["Strangetown", "Olive Specter", ["Olive Specter"], "An old widow living among the graves with her niece Ophelia. Her memories hint at a romance with the Grim Reaper, and their son is Nervous Subject.", "game",
    ["The fandom's black widow: so many husbands and graves on her lot that fans call her a killer (never confirmed).",
     "Even Death couldn't resist her.",
     "The Sims 4 named her late husbands with death puns, like Earl E. DeMise."]],
  ["Strangetown", "Nervous Subject", ["Nervous Subject"], "The test subject of the mad scientists Loki and Circe Beaker. The game hints he is Olive Specter's son by the Grim Reaper.", "game",
    ["Rescuing him from the Beakers is a fandom tradition.",
     "The son of Death, and the most nervous Sim in Strangetown.",
     "Fans report the developers once said his name before the experiments was Nyon."]],
  ["Strangetown", "Pascal Curious", ["Pascal Curious"], "The eldest Curious brother, a scientist who starts the game expecting an alien's baby.", "game",
    ["A pregnant man in 2004: many players' first shock in Strangetown.",
     "His baby, Tycho, became official in the PSP version of The Sims 2."]],
  ["Strangetown", "Vidcund Curious", ["Vidcund Curious"], "The brother who longs to explore space, and gets his wish: aliens take him, and he comes back expecting too.", "game",
    ["A pot-stirrer: fans love his rivalry with Circe Beaker.",
     "The reason every Strangetown player buys a telescope."]],
  ["Strangetown", "Lazlo Curious", ["Lazlo Curious"], "The youngest Curious brother, who has a crush on Crystal Vu.", "game",
    ["The fans' joke: the only Curious brother not (yet) expecting an alien's baby."]],
  ["Strangetown", "Ripp Grunt", ["Ripp Grunt"], "General Buzz Grunt's middle son and the rebel of the family.", "game",
    ["Strangetown's heartthrob, and a star of the famous fan comic Strangetown, Here We Come, with Johnny Smith and Ophelia Nigmos.",
     "Fans read his rebellion as his answer to his father's army rules."]],
  ["Strangetown", "Tank Grunt", ["Tank Grunt"], "The eldest Grunt son, following his father into the army.", "game",
    ["All muscle: lifting heavy things and being bigger than the other guy."]],
  ["Strangetown", "General Buzz Grunt", ["Buzz Grunt"], "A military father raising his sons army-style, who distrusts the Curious brothers and the alien Smiths.", "game", []],
  ["Strangetown", "Loki Beaker", ["Loki Beaker"], "Half of Strangetown's mad-scientist couple, experimenting on Nervous Subject.", "game", []],
  ["Strangetown", "Circe Beaker", ["Circe Beaker"], "Loki's wife and fellow scientist, running the experiments on Nervous Subject.", "game", []],
  ["Strangetown", "Crystal Vu", ["Crystal Vu"], "A Strangetown Sim who comes with the neighbourhood; Lazlo Curious has a crush on her.", "fans",
    ["A magnet for relationship drama: players love putting her between the Curious brothers."]],
  ["Strangetown", "Knut Futa", ["Knut Futa"], "A dead Strangetown Sim whose file is the most broken of any that come with the game: almost everything but his looks is missing, and his grave was taken out before release.", "fans",
    ["Fans read his name as “Not Future”: fitting for a Sim with no data.",
     "“Don't resurrect him” is the advice everywhere."]],
  ["Veronaville", "Tybalt Capp", ["Tybalt Capp"], "A hot-headed Capp, always ready to fight the Montys, and Mercutio most of all.", "game",
    ["Fans' favourite Veronaville pairing: Tybalt and Mercutio, enemies to lovers.",
     "His body skill means he almost always wins the fight.",
     "The family photos hint he's picked on Mercutio since they were children."]],
  ["Veronaville", "Mercutio Monty", ["Mercutio Monty"], "A Monty caught in the feud: Hermia Capp likes him, and Tybalt picks on him.", "game",
    ["The fans' favourite match for him isn't Hermia, it's Tybalt.",
     "Shakespeare's Mercutio dies in the feud; players work hard to keep this one alive."]],
  ["Desiderata Valley", "Natasha Una", ["Natasha Una"], "Loves arts and crafts and grilled cheese, and wants a partner who shares her dreams. The first Sim to come with the Grilled Cheese aspiration.", "game",
    ["Grilled cheese is the fandom's favourite in-joke, and Natasha is its patron saint.",
     "Every want, every fear: cheese."]],
  ["La Fiesta Tech", "Stella Terrano", ["Stella Terrano"], "An alien student with the Knowledge aspiration, waiting in La Fiesta Tech's Family Bin: one of the game's only pureblood aliens, and the university's link to Strangetown.", "game",
    ["A Family Bin favourite: players move her in just to have an alien at college.",
     "Fans wonder whose child she is; some link her to Strangetown's Smiths (theory)."]],
  ["Townies and NPCs", "Goopy GilsCarbo", ["Goopy GilsCarbo", "Goopi GilsCarbo"], "A Pleasantview townie the game copies into every new neighbourhood, so he turns up everywhere. Fans love his name, his plaid shirt and cowboy boots, his eyebrows, and his sky-high self-esteem.", "fans",
    ["The number one meme townie.",
     "Nicknamed “The Goopster”.",
     "The Sims 3 named a dish after him: Goopy Carbonara.",
     "Players marry him into their families just to pass on those eyebrows."]],
  ["Townies and NPCs", "Sandy Bruty", ["Sandy Bruty"], "A Pleasantview townie found in every neighbourhood, known for her strong face and bright blue eyeshadow.", "fans",
    ["Her face is said to win out in any family she marries into.",
     "Blue eyeshadow, every day, with every outfit."]],
  ["Townies and NPCs", "Benjamin Long", ["Benjamin Long"], "A townie known for his large nose and his checked shorts.", "fans",
    ["That nose is the townie gene players fear passing on.",
     "Checked shorts: a fashion statement nobody asked for."]],
  ["Townies and NPCs", "Meadow Thayer", ["Meadow Thayer"], "A teen townie who turns up everywhere and has married into countless players' family lines.", "fans",
    ["Half the fandom's heirs seem to have married Meadow.",
     "Named among the game's most iconic townies."]],
  ["Townies and NPCs", "Marsha Bruenig", ["Marsha Bruenig"], "A townie girl who follows the children home from school, and then just stays.", "fans",
    ["Always there: at the door, in the kitchen, at every birthday.",
     "Fan stories use her name for someone who won't leave."]],
  ["Townies and NPCs", "Kaylynn Langerak", ["Kaylynn Langerak"], "The Pleasants' maid, in a secret romance with Daniel Pleasant, and with Don Lothario too.", "game",
    ["Hire her and drama comes with the cleaning.",
     "Fans' eternal question: why hasn't Mary-Sue fired her yet?"]],
  ["Townies and NPCs", "Mrs. CrumpleBottom", ["Agnes Crumplebottom", "Mrs. CrumpleBottom"], "Downtown's grumpy old lady (Nightlife), who swings her handbag at Sims being romantic in public, or wearing swimwear where they shouldn't.", "game",
    ["Getting whacked by her handbag is a Downtown rite of passage.",
     "Keep your swimsuit for the pool, or else."]],
  ["Townies and NPCs", "The Tricou family", ["Tricou"], "A Downtown family who are all dead (Nightlife). Their old home, the House of Fallen Trees, is haunted by some of them, and the rest lie in the Gothier Green Lawns cemetery.", "game",
    ["Their father, Jon Smith Tricou, left six teenage children around Downtown, each a Downtownie with a different mother.",
     "Befriend all six, move them in, bring back their dad and the family can be brought back: one of Nightlife's best hidden stories.",
     "Bring money: bringing the whole family back costs a fortune."]]];
const iconicKey = s => `${s.first || ""} ${s.last || ""}`.trim().replace(/\s+/g, " ").toLowerCase();
const TRICOU = () => ICONIC.find(L => L[2][0] === "Tricou");
/* Who in the save is one of them: by name; Mrs. CrumpleBottom by her job; the Tricous by surname, and the six
   Downtownie teens by their father's. */
function iconicOf(s) {
  const L = cached("iconic", () => new Map(ICONIC.flatMap(L => L[2].map(n => [n.toLowerCase(), L])))).get(iconicKey(s));
  if (L) return L;
  if (s.group === "Mrs. CrumpleBottom") return ICONIC.find(L => L[2].includes("Mrs. CrumpleBottom"));
  const tri = x => /^tricou$/i.test(x?.last || "");
  if (tri(s) || (s.tree?.parents || []).some(g => tri(simsByGuid().get(g)))) return TRICOU();
  return null;
}
const iconicMemes = L => L[5].length ? `<ul class="memes">${L[5].map(m => `<li>${esc(m)}</li>`).join("")}</ul>` : "";
/* On a Sim's page: the bio, then the memes. */
function iconicFact(s) {
  const L = iconicOf(s);
  if (!L) return "";
  return `<div class="fact wide"><b>Iconic</b><span><strong>${esc(L[1])}</strong> (${esc(L[0])}). ${L[4] === "game" ? "" : "<i>What fans make of them:</i> "}${esc(L[3])}`
    + (L[5].length ? `<br><small class="hint">Fan memes</small>${iconicMemes(L)}` : "") + `</span></div>`;
}
function famousChip(s, extra) {
  const nm = s.first || s.last ? fullName(s) : (s.group || "Unnamed Sim");   // the Grim Reaper has no name of his own
  return `<button class="who-chip" data-open-sim="${esc(s.guid)}">${faceHtml(s, "", true)}<span><b>${esc(nm)}</b>`
    + `<small>${esc([extra, s.dead ? "died" : "", s.gone ? "left the save" : ""].filter(Boolean).join(" · "))}</small></span></button>`;
}
/* The fan favourites, by town; anyone who lives in this neighbourhood can be clicked. */
function renderIconic(body) {
  const here = new Map();
  for (const s of data.sims) { const L = iconicOf(s); if (L) (here.get(L) || here.set(L, []).get(L)).push(s); }
  const towns = [...new Set(ICONIC.map(L => L[0]))];
  body.innerHTML = `<p class="hint" style="margin-top:0">The Sims fans love most: their story, and the jokes about them. ${here.size
      ? `${here.size === 1 ? "One lives" : `${here.size} live`} in ${esc(data.name)}: click them to see their page.`
      : `None of them live in ${esc(data.name)}; they come with the game's own neighbourhoods.`}</p>`
    + towns.map(t => `<h4 class="sec">${esc(t)}</h4>`
      + ICONIC.filter(L => L[0] === t).map(L => `<div class="famous-card"><b>${esc(L[1])}</b>`
        + `<p>${L[4] === "game" ? "" : "<i>What fans make of them:</i> "}${esc(L[3])}</p>` + iconicMemes(L)
        + (here.get(L) ? `<div class="chips">${here.get(L).map(s => famousChip(s, s.household ? s.household + " household" : s.group || s.age)).join("")}</div>`
                       : here.size ? `<small class="hint">Not in this neighbourhood</small>` : "") + `</div>`).join("")).join("")
    + `<p class="hint">From The Sims Wiki, TV Tropes and fan forums, in the tracker's own words. Where the game gives no story, the bio is what fans make of them; what fans only suspect is called a theory.</p>`;
}
/* This neighbourhood's own stars, worked out from the save. */
function renderLocalStars(body, sims) {
  const live = sims.filter(s => !s.dead && !s.gone);
  const by = new Map(sims.map(s => [s.guid, s]));
  const friends = new Map();
  // the game's own friend and best friend flags (set both ways at once), not one Sim's daily score
  for (const [a, b, , , f] of data.rels || []) if (f & (REL.friend | REL.best) && by.has(a) && by.has(b) && !by.get(b).dead) friends.set(a, (friends.get(a) || 0) + 1);
  const desc = new Map();
  const countDesc = (g, seen = new Set()) => {
    const s = by.get(g); if (!s || seen.has(g)) return 0; seen.add(g);
    return (s.tree?.children || []).reduce((n, c) => n + (seen.has(c) ? 0 : 1 + countDesc(c, seen)), 0);
  };
  for (const s of sims) desc.set(s.guid, countDesc(s.guid));
  const top = (list, val, n = 5) => list.map(s => [s, val(s)]).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]).slice(0, n);
  const block = (title, rows, fmt, hint) => rows.length ? `<h3 class="sec">${title}</h3>${hint ? `<p class="hint" style="margin-top:0">${hint}</p>` : ""}<div class="chips">`
    + rows.map(([s, v]) => famousChip(s, fmt(v, s))).join("") + `</div>` : "";
  // households living on a lot (not waiting in the Family Bin), richest first
  const rich = data.families.filter(f => f.household && f.lot && f.funds > 0).sort((a, b) => b.funds - a.funds).slice(0, 3);
  body.innerHTML = block("Most friends", top(live, s => friends.get(s.guid) || 0), v => `${v} friend${v === 1 ? "" : "s"}`, "Sims who count the most others as friends.")
    + (rich.length ? `<h3 class="sec">Richest households</h3><div class="chips">` + rich.map(f => `<button class="who-chip" data-family="${f.id}"><span class="face icon" aria-hidden="true">${ic("home")}</span><span><b>The ${esc(f.name)} household</b><small>§${f.funds.toLocaleString()}</small></span></button>`).join("") + `</div>` : "")
    + block("At the top of their career", live.filter(s => +s.level >= 10 && !/retire/i.test(`${s.career} ${s.job}`)).map(s => [s, 1]).slice(0, 12), (v, s) => s.job || s.career || "Top of their career")
    + block("Biggest families", top(sims, s => desc.get(s.guid) || 0), v => `${v} descendant${v === 1 ? "" : "s"}`, "Founders whose children, grandchildren and beyond are in this neighbourhood.")
    + block("Most Reward points", top(live, s => +s.asp_points || 0), v => `${v.toLocaleString()} points`)
    + `<p class="hint">Worked out from your save each time it's read.</p>`;
}
$("#dBody").addEventListener("click", e => {
  if (panel?.kind !== "guides") return;   // (8.35) Iconic opens as Guides, so "famous" never matched
  const f = e.target.closest("[data-family]"); if (f) openPanel({kind: "family", id: +f.dataset.family, tab: "members"});
});
