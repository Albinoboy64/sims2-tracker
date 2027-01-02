/* ================= the table ================= */
/* The usual order (v6.43): who they are first (name, legacy place, your Looks rating), then where they are
   in life (stage, next birthday, partner), what they want (aspiration, Lifetime Want, your goal), work, and
   the rest. Drag a heading to move a column; "Columns" puts them back. */
const COLS = [
  ["household", "Household", "", "The household this Sim lives in."],
  ["first", "Name", "", "Select a name to see everything about this Sim."],
  ["last", "Last name", "", "The family name on its own (the Name column shows it too)."],
  ["role", "Role", "", "Founder, Heir, Spouse or Spare in your legacy family."],
  ["generation", "Generation", "", "Generation in your legacy family. The founder is 1."],
  ["looks", "Rate looks", "", "Heart for pretty, thumb down for ugly. Click again to clear it."],
  ["age", "Life stage", "", "From your saved game."],
  ["bday", "Grows up in", "", "Sim days until their next birthday, from their age bar."],
  ["sim_days", "Age in days", "num", "Sim days old, from the save. Blank where it can't be trusted."],
  ["partner", "Partner", "", "Spouse, fiancé(e) or steady partner, from your saved game."],
  ["aspiration", "Aspiration", "", "From your saved game."],
  ["asp2", "2nd aspiration", "", "Secondary aspiration (FreeTime), from your saved game."],
  ["ltw", "Lifetime Want", "", "From your saved game."],
  ["career", "Career", "", "From your saved game."],
  ["level", "Level", "", "Career level."],
  ["job", "Job", "", "Job title, or Retired."],
  ["hobby", "Hobby", "", "The hobby this Sim was born to love (FreeTime)."],
  ["zodiac", "Zodiac", "", "Star sign, from your saved game."],
  ["funds", "Family Funds", "", "From your saved game."],
  ["notes", "Notes", "", "Your notes about this Sim. Select to read or add one."],
];
const SKILLS = [["cooking", "Cooking"], ["mechanical", "Mechanical"], ["charisma", "Charisma"], ["body", "Body"], ["logic", "Logic"], ["creativity", "Creativity"], ["cleaning", "Cleaning"]];
const TRAITS = [["neat", "Neat", "Sloppy"], ["outgoing", "Outgoing", "Shy"], ["active", "Active", "Lazy"], ["playful", "Playful", "Serious"], ["nice", "Nice", "Grouchy"]];
/* Columns only appear when they have something to show:
   Household only for the Townies / Left-the-save lists (households have their own header rows),
   Role and Generation once you pick a legacy founder, Secondary Asp. when a Sim has one. */
/* Every column the table can show, by group (whether or not the group is switched on). */
function colGroups() {
  const has = f => !!data?.sims?.some(f);
  const hide = new Set();
  // (217) only when someone it's for has one: townies often have no household, and the column was empty
  if (!has(x => x.household && (x.gone ? $("#showGone").checked : !x.playable && $("#showTownies").checked))) hide.add("household");
  if (!legacyAuto().size) { hide.add("role"); hide.add("generation"); }
  if (!has(x => x.asp2)) hide.add("asp2");
  return [
    ["base", null, COLS.filter(c => !hide.has(c[0]))],
    ["asp", "showAsp", [["asp_points", "Reward points", "num", "Reward points: what the Sim can spend in the Aspiration Rewards catalog. From your save."]]
      .concat(has(x => x.happiness) ? [["happiness", "Lifetime happiness", "num", "Lifetime happiness, 0 to 30,000 (FreeTime). From your save."]] : [])],
    ["sk", "showSkills", SKILLS.map(([k, n]) => ["sk_" + k, n, "sk", `${n} skill (0–10), from your save.`])],
    ["pe", "showPers", TRAITS.map(([k, n, o]) => ["pe_" + k, n, "sk", `${n} personality points (0 = ${o}, 10 = ${n}).`])],
    ["more", "showMore", MORE_COLS.filter(([k]) => has(x => moreValue(x, k)))],
    ["in", "showInterests", INTERESTS.map((n, i) => ["in_" + i, n, "sk", `Interest in ${n} (0–10), from your save.`])],
    ["ho", "showHobbies", has(x => Object.keys(x.hobbies || {}).length) ? HOBBY_NAMES.map(n => ["ho_" + n, "♥ " + n, "sk", `♥ = hobby enthusiasm. How keen they are on ${n} (0–10), from your save (FreeTime).`]) : []],
    ["ta", "showTalents", TALENT_COLS.filter(([k]) => has(x => moreValue(x, k)))],
    ["hs", "showHidden", HIDDEN_COLS.filter(([k]) => has(x => moreValue(x, k) !== ""))]];
}
/* The columns shown, in order: the base ones, with the switched-on groups after (Asp. Points after Aspiration),
   Notes last, then your own order. */
function cols() {
  const groups = colGroups(), hidden = colHidden();
  const base = groups[0][2], notes = base.find(c => c[0] === "notes");
  const out = base.filter(c => c !== notes);
  for (const [g, sw, list] of groups.slice(1)) {
    if (!$("#" + sw).checked) continue;
    if (g === "asp") out.splice(out.findIndex(c => c[0] === "aspiration") + 1, 0, ...list);
    else out.push(...list);
  }
  if (notes) out.push(notes);
  return orderCols(out.filter(c => !hidden.has(c[0])));
}
/* The Columns menu: a tick for each column of each group. */
function colMenuDraw() {
  const hidden = colHidden();
  for (const [g, sw, list] of colGroups()) {
    const box = $(`#colMenu .col-list[data-group="${g}"]`);
    if (!box) continue;
    const off = sw && !$("#" + sw).checked;
    box.innerHTML = list.map(([k, name, , tip]) => `<label title="${esc(tip || "")}"><input type="checkbox" data-col-tick="${k}"${hidden.has(k) ? "" : " checked"}${k === "first" || off ? " disabled" : ""}><span>${esc(name)}</span></label>`).join("")
      || `<p class="menu-note">None in this neighbourhood yet.</p>`;
  }
}
$("#colMenu").addEventListener("toggle", () => { if ($("#colMenu").open) { closeMenus("colMenu"); colMenuDraw(); } });
$("#colMenu").addEventListener("change", e => {
  const t = e.target.closest("[data-col-tick]");
  if (t) {
    const h = colHidden();
    t.checked ? h.delete(t.dataset.colTick) : h.add(t.dataset.colTick);
    store.set("colHide", [...h]); showDot(); render();
  } else if (e.target.id?.startsWith("show")) colMenuDraw();
});
function colSuggest() {
  // (plan 207) every extra group of columns goes off, not only Reward points; who's listed and the order stay
  const was = store.get("colHide", []), on = colGroups().map(g => g[1]).filter(sw => sw && $("#" + sw).checked);
  const put = (hide, tick) => {
    store.set("colHide", hide);
    for (const sw of on) { $("#" + sw).checked = tick; store.set(sw, tick); }
    showDot(); render(); if ($("#colMenu").open) colMenuDraw();
  };
  put(COL_SUGGEST_HIDE, false);
  undoToast("Using the suggested columns", () => put(was, true));
}
$("#colSuggest").onclick = colSuggest;
/* (8.37, item 13) Copies from before 6.85 kept every column, so on a small screen the table needs a sideways scroll.
   Offered the suggested columns once, when that happens. */
function colsOfferCheck() {
  if (store.get("colsOffered", false) || colsUsual() || !$("#colsOffer")) return;
  const box = $("#main");   // (208: it's this that scrolls; the table's box never did, so this was never offered)
  if (typeof fitCols === "function") fitCols();
  if (!box || box.scrollWidth <= box.clientWidth + 4) return;
  store.set("colsOffered", true);
  $("#colsOffer").innerHTML = `<span><b>The table is wider than your screen.</b> The suggested columns fit a laptop screen; you can switch any back on under Columns.</span>`
    + `<button class="btn small primary" type="button" data-cols-offer="yes">Use the suggested columns</button><button class="btn small" type="button" data-cols-offer="no">Keep mine</button>`;
  $("#colsOffer").hidden = false;
}
document.addEventListener("click", e => {
  const b = e.target.closest?.("[data-cols-offer]");
  if (!b) return;
  $("#colsOffer").hidden = true; $("#colsOffer").innerHTML = "";
  if (b.dataset.colsOffer === "yes") colSuggest();
});
document.addEventListener("click", e => { if (e.target.closest("[data-try-cols]")) colSuggest(); });
/* Your own column order (dragged headings), kept in this browser. Columns it doesn't mention (switched
   on later) stay next to the column they usually follow. */
function orderCols(list) {
  const saved = store.get("colOrder", null);
  if (!Array.isArray(saved) || !saved.length) return list;
  const pos = new Map(saved.map((k, i) => [k, i]));
  let last = -1;
  return list.map((c, i) => [pos.has(c[0]) ? (last = pos.get(c[0])) : last + 0.001 * (i + 1), i, c])
    .sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]);
}
function moveCol(key, index) {   // index: where it goes among the other columns shown now
  const keys = cols().map(c => c[0]).filter(k => k !== key);
  keys.splice(Math.max(0, Math.min(index, keys.length)), 0, key);
  const old = store.get("colOrder", null) || [];
  store.set("colOrder", keys.concat(old.filter(k => !keys.includes(k))));
  showDot(); render();
}
let dragCol = null;
const colTh = e => e.target.closest?.("#grid thead th[data-col]");
const clearDrop = () => document.querySelectorAll("#grid thead th").forEach(x => x.classList.remove("drop-l", "drop-r", "dragging"));
document.addEventListener("dragstart", e => {
  const th = colTh(e); if (!th) return;
  dragCol = th.dataset.col; th.classList.add("dragging");
  e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", dragCol);
});
document.addEventListener("dragover", e => {
  const th = colTh(e); if (!th || !dragCol) return;
  e.preventDefault();
  const r = th.getBoundingClientRect(), after = e.clientX > r.left + r.width / 2;
  document.querySelectorAll("#grid thead th").forEach(x => x !== th && x.classList.remove("drop-l", "drop-r"));
  th.classList.toggle("drop-r", after); th.classList.toggle("drop-l", !after);
});
document.addEventListener("drop", e => {
  const th = colTh(e); if (!th || !dragCol) return;
  e.preventDefault();
  const others = cols().map(c => c[0]).filter(k => k !== dragCol);
  const at = others.indexOf(th.dataset.col);
  const key = dragCol; dragCol = null; clearDrop();
  if (th.dataset.col !== key && at >= 0) moveCol(key, at + (th.classList.contains("drop-r") || e.clientX > th.getBoundingClientRect().left + th.getBoundingClientRect().width / 2 ? 1 : 0));
});
document.addEventListener("dragend", () => { dragCol = null; clearDrop(); });
document.addEventListener("keydown", e => {   // Alt + arrow keys move the focused heading's column
  const th = e.target.closest?.("#grid thead th[data-col]");
  // (8.37, item 51: Alt+↑ / Alt+↓ too, earlier and later, as everywhere else that reorders)
  if (!th || !e.altKey || !["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
  e.preventDefault();
  const keys = cols().map(c => c[0]), i = keys.indexOf(th.dataset.col);
  moveCol(th.dataset.col, i + (e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 1));
  document.querySelector(`#grid thead th[data-col="${th.dataset.col}"] .th-sort`)?.focus();
});
const skillPts = v => Math.floor((v || 0) + 1e-6);
/* The "School, work & love" columns (each only when a Sim in this neighbourhood has one). */
const MORE_COLS = [["x_grade", "Grade", "", "School grade, from your save (children and teens)."],
  ["x_major", "College major", "", "Major at university, from your save (young adults only)."],
  ["x_perf", "Job performance", "", "How close they are to a promotion or demotion, from your save."],
  ["x_attract", "Attracted to", "", "Who they're attracted to, from the scores in your save."],
  ["x_topics", "Favourite topics", "", "Interests of 7 or more out of 10, their strongest first."]];
const HOBBY_NAMES = ["Cuisine", "Arts & Crafts", "Film & Literature", "Sports", "Games", "Nature", "Tinkering", "Fitness", "Science", "Music & Dance"];
const TALENT_COLS = [["x_badges", "Badges", "", "Talent badges, from your save."],
  ["x_turnons", "Turn-ons", "", "Turn-ons, from your save (Nightlife)."], ["x_turnoff", "Turn-off", "", "Turn-off, from your save (Nightlife)."]];
/* Hidden skills: [key, column, panel label, tip]. See sims2data.py for where each comes from. */
const HIDDEN = [["fitness", "Fitness", "Fitness", "The game's body-shape meter: 100 is as fit as can be."],
  ["dance", "Dance", "Dance skill", "How good they are at dancing, 0–10. Hidden in the game."],
  ["influence", "Influence", "Influence", "University influence points, from your save. Not checked in the game."],
  ["reputation", "Reputation", "Reputation", "Apartment Life reputation, −100 to 100. Not checked in the game."],
  ["painting", "Painting", "Painting practice", "Hidden practice: more makes paintings sell higher. Not checked in the game."],
  ["writing", "Writing", "Writing practice", "Hidden practice from finished novels. Not checked in the game."],
  ["meditation", "Meditation", "Meditation", "Hidden: enough lets a Sim teleport. Not checked in the game."],
  ["study", "Homework", "Homework practice", "Hidden homework practice. Not checked in the game."],
  ["pool", "Pool", "Pool skill", "Hidden pool (billiards) skill. Not checked in the game."],
  ["abductions", "Abducted", "Alien abductions", "Times aliens have abducted them. Not checked in the game."],
  ["grilled_cheese", "Grilled cheese", "Grilled cheese eaten", "Grilled cheese sandwiches they've eaten (FreeTime). Not checked in the game."],
  ["tai_chi", "Tai Chi", "Tai Chi", "Tai Chi (Bon Voyage). Not checked in the game."],
  ["breakdance", "Breakdance", "Breakdancing", "Breakdancing (Apartment Life). Not checked in the game."],
  ["fire_dance", "Fire dance", "Fire dance", "Fire dancing (Bon Voyage). Not checked in the game."],
  ["witch", "Witch magic", "Witch magic", "Good or evil magic, from your save. Not checked in the game."],
  ["learned", "Has learned", "Has learned", "From their memories: walking, talking, teleporting and so on."]];
const HIDDEN_COLS = HIDDEN.map(([k, col, , tip]) => ["hs_" + k, col, k === "learned" ? "" : "sk", tip]);
function hiddenValue(s, k) {
  if (k === "fitness") return s.fitness ?? "";
  if (k === "influence") return s.influence ? s.influence.toLocaleString() : "";
  if (k === "reputation") return s.reputation == null ? "" : (s.reputation > 0 ? "+" : "") + s.reputation;
  if (k === "witch") return s.witch_alignment == null ? "" : witchWord(s.witch_alignment);
  if (k === "learned") return (s.learned || []).filter(x => !BASIC_LEARNED.has(x)).join(", ");
  const v = s.hidden?.[k];
  return v == null ? "" : ["tai_chi", "breakdance", "fire_dance"].includes(k) ? "Learned" : v;
}
const BASIC_LEARNED = new Set(["Walking", "Talking", "Potty trained"]);
const witchWord = v => v >= 300 ? "Good" : v <= -300 ? "Evil" : "Neutral";
function moreValue(s, k) {
  if (k.startsWith("hs_")) return hiddenValue(s, k.slice(3));
  if (k === "x_badges") return Object.entries(s.badges || {}).map(([b, l]) => `${b} (${String(l).toLowerCase()})`).join(", ");
  if (k === "x_turnons") return (s.turn_ons || []).join(", ");
  if (k === "x_turnoff") return (s.turn_offs || []).join(", ");
  if (k === "x_grade") return s.grade || "";
  if (k === "x_major") return s.college?.major || "";
  if (k === "x_perf") return s.performance != null && s.career ? perfWord(s.performance) : "";
  if (k === "x_attract") return s.attracted_to || "";
  if (k === "x_topics") return (s.interests || []).map((v, i) => [v, INTERESTS[i]]).filter(([v]) => v >= 7).sort((a, b) => b[0] - a[0]).slice(0, 3).map(x => x[1]).join(", ");
  return "";
}
const isHeir = s => mine(s, "heir") === "Yes";
/* (8.37, item 14) Mark as heir is offered once there's a legacy: a founder chosen, a Legacy Challenge running, or an heir
   already marked. */
const hasLegacy = () => !!data?.prefs?.legacy_founder || data?.sims?.some(isHeir)
  || chalList().some(c => c.ended == null && ["core", "advanced"].includes(c.data?.preset));
const heirOffered = s => isHeir(s) || hasLegacy();   // (1343: those who've died or left the save too: most of a legacy's heirs have)
/* The owner's choices of 12 Dec 2026, from the save: the aspiration meter named as Live names it (aspWord), and the
   whole age in Sim days (sims2data.sim_days: left out where the save's numbers can't be trusted). */
const aspSaveText = s => s.asp_save == null || s.dead || s.gone ? "" : `${aspWord(s.asp_save)} (at the last save)`;
const simDays = s => s.sim_days == null || s.dead || s.gone ? null : s.sim_days;
const simDaysText = s => simDays(s) == null ? "" : simDays(s) ? `${simDays(s).toLocaleString()} Sim day${simDays(s) === 1 ? "" : "s"} old` : "Under a Sim day old";
const NEXT_STAGE = {Baby: "Toddler", Toddler: "Child", Child: "Teen", Teen: "Adult", Adult: "Elder"};
/* When a Sim grows up, from the game's age countdown (age_days_left). The game takes 1 off at 6 pm each Sim day the
   household is played and changes the Sim once it drops below 0, so N left is N + 1 more Sim days. days 0: due now
   (once they're awake, or the next time the household is played). cake: a birthday cake works now (0 or below). */
function bday(s) {
  if (s.age_days_left == null || !NEXT_STAGE[s.age] || s.dead || s.gone) return null;
  return {days: Math.max(0, s.age_days_left + 1), next: NEXT_STAGE[s.age], cake: s.age_days_left <= 0};
}
const bdayIn = b => b.days ? `in ${b.days} day${b.days === 1 ? "" : "s"}` : "now";
/* An elder's Sim days left: their countdown runs out the same way, and then their life ends. */
const elderLeft = s => s.age === "Elder" && s.age_days_left != null && !s.dead && !s.gone ? Math.max(0, s.age_days_left + 1) : null;
const an = w => (/^[AEIOU]/.test(w) ? "an " : "a ") + w;
const SEARCH_FIELDS = ["first", "last", "household", "age", "zodiac", "aspiration", "asp2", "ltw", "career", "job", "hobby", "partner", "group", "grade", "life"];
function searchText(s) {
  const m = memoFor("search");
  let t = m.get(s.guid);
  if (t === undefined) m.set(s.guid, t = searchTextOf(s));
  return t;
}
function searchTextOf(s) {
  const n = data.notes?.[s.guid] || {}, gl = simGoals(s.guid);
  const all = SEARCH_FIELDS.map(f => s[f] ?? "").concat(Object.values(n), gl.map(g => g.title), notesFor(s.guid).map(x => x.text),
    s.turn_ons || [], s.turn_offs || [], Object.keys(s.badges || {}), Object.keys(s.hobbies || {}), s.learned || [],
    s.expecting && !s.dead ? `expecting ${s.expecting} pregnant pregnancy` : [],   // (E18)
    s.witch_alignment == null ? [] : [witchWord(s.witch_alignment) + " witch"], s.witch_title || [], s.benefits || []);
  return foldText(all.join(" "));
}
function groupsToShow() {
  const on = id => $("#" + id).checked;
  const sims = simsByGuid();
  const keep = s => s && !s.gone && (on("showDead") || !s.dead);
  const groups = [];
  // Households in rotation order (the order you play them); left-out and family-bin ones after.
  const order = rot().order || [], at = f => { const i = order.indexOf(f.id); return i >= 0 ? i : f.lot ? 1e8 : 1e9; };
  const fams = data.families.map((f, i) => [f, i]).sort((a, b) => at(a[0]) - at(b[0]) || a[1] - b[1]).map(x => x[0]);
  for (const fam of fams) {
    if (!fam.household || (!fam.lot && !on("showBin"))) continue;
    const where = $("#whereBox").hidden ? "all" : ($("#whereShow").value || "all");   // a stale saved choice shows everyone
    const area = areaOf(fam, fam.members.map(g => sims.get(g)).filter(Boolean)) || "home";
    if (where !== "all" && (where === "hidden" ? !["secret", "magic", "other"].includes(area) : area !== where)) continue;
    groups.push({fam, members: fam.members.map(g => sims.get(g)).filter(keep)});
  }
  if (on("showTownies")) {   // the ones you rated pretty first, ugly last (or not at all)
    const rank = s => ({pretty: 0, "pretty-like": 1, "ugly-like": 3, ugly: 4})[mine(s, "looks")] ?? 2;
    groups.push({fam: {id: -1, name: "Townies & other Sims"}, members: data.sims.filter(s => !s.playable && keep(s) && (s.first || s.last) && !(on("hideUgly") && rank(s) > 2))
      .sort((a, b) => rank(a) - rank(b) || (a.last + a.first).localeCompare(b.last + b.first))});
  }
  if (on("showGone"))
    groups.push({fam: {id: -2, name: "Left the save"}, members: data.sims.filter(s => s.gone && (s.first || s.last)).sort((a, b) => b.last_seen - a.last_seen)});
  return groups;
}
/* (Part 8, P4) When a search finds nobody in the table: the Sims it would find who aren't listed (townies, Sims who
   have died or left the save, Family Bin households, other areas, townies rated ugly) and which Who's listed ▾ choices list
   them, so "Show them" turns on just those. Sims the "Only …" chip leaves out aren't counted: Show them can't list them. */
const HID_WORDS = {showTownies: "townies", showDead: "Sims who have died", showGone: "Sims who left the save", showBin: "Family Bin households",
  where: "households in other areas", hideUgly: "townies you rated ugly"};
const andList = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
function hiddenMatches(q) {
  const on = id => $("#" + id).checked, only = viewOnly() && ONLY[viewOnly()][1], sims = simsByGuid();
  const where = $("#whereBox").hidden ? "all" : ($("#whereShow").value || "all");
  const home = new Map();
  for (const f of data.families) if (f.household) for (const g of f.members) home.set(g, f);
  const rank = s => ({pretty: 0, "pretty-like": 1, "ugly-like": 3, ugly: 4})[mine(s, "looks")] ?? 2;
  const need = new Set(), words = searchWords(q);
  let n = 0;
  for (const s of data.sims) {
    if (!(s.first || s.last)) continue;
    const fam = home.get(s.guid);
    if (!hitsAll(searchText(s) + (fam ? " " + foldText(fam.name) : ""), words)) continue;
    if (only && !only(s)) continue;
    const why = [];
    if (s.gone) why.push("showGone");
    else {
      if (s.dead && !on("showDead")) why.push("showDead");
      if (fam) {
        if (!fam.lot && !on("showBin")) why.push("showBin");
        const area = areaOf(fam, fam.members.map(g => sims.get(g)).filter(Boolean)) || "home";
        if (where !== "all" && (where === "hidden" ? !["secret", "magic", "other"].includes(area) : area !== where)) why.push("where");
      } else if (!s.playable) {
        if (!on("showTownies")) why.push("showTownies");
        if (on("hideUgly") && rank(s) > 2) why.push("hideUgly");
      } else continue;   // in no household and not a townie: no Show choice lists them
    }
    if (!why.length) continue;
    n++; why.forEach(k => need.add(k));
  }
  return {n, need: Object.keys(HID_WORDS).filter(k => need.has(k))};
}
/* Show them changes Who's listed ▾ for this search only: the earlier choices come back when the search is cleared (review of
   65f6975), unless the player changes one of them in Who's listed ▾ meanwhile. */
let searchShow = null, searchShowBusy = false;
const showEl = k => k === "where" ? $("#whereShow") : $("#" + k);
function showHidden(keys) {
  searchShow ||= {};
  searchShowBusy = true;
  for (const k of keys) {
    const el = showEl(k);
    if (!el) continue;
    if (!(k in searchShow)) searchShow[k] = k === "where" ? el.value : el.checked;
    if (k === "where") el.value = "all"; else el.checked = k !== "hideUgly";
    el.dispatchEvent(new Event("change"));
  }
  searchShowBusy = false;
  requestAnimationFrame(() => ($("#grid .simlink") || $("#q")).focus());
}
/* (Part 8, P5) A menu on each Sim's row: right-click it, or press Shift+F10 or the menu key with the keyboard on the
   row. Open, Rate, Heir, Add note and their household; a household's row has its own (221). Elsewhere the browser's
   own menu is left alone. Arrow keys move, Enter picks, Esc or Tab closes and goes back to the row. */
let rowMenuFor = null, rowMenuAt = 0;
function restoreShown() {
  if (!searchShow) return;
  const was = searchShow; searchShow = null; searchShowBusy = true;
  for (const [k, v] of Object.entries(was)) {
    const el = showEl(k);
    if (!el) continue;
    if (k === "where") el.value = v; else el.checked = v;
    el.dispatchEvent(new Event("change"));
  }
  searchShowBusy = false;
}
for (const k of Object.keys(HID_WORDS)) showEl(k)?.addEventListener("change", () => { if (!searchShowBusy && searchShow) delete searchShow[k]; });
function closeRowMenu(back) {
  const m = $("#rowMenu");
  if (m.hidden) return;
  m.hidden = true;
  const g = rowMenuFor; rowMenuFor = null;
  if (back) $(g?.startsWith("family:") ? `#grid tr.hh[data-fam="${CSS.escape(g.slice(7))}"] .hh-name` : `#grid .simlink[data-sim="${CSS.escape(g || "")}"]`)?.focus({preventScroll: true});
}
function openRowMenu(guid, x, y) {
  const s = simsByGuid().get(guid);
  if (!s) return;
  closeHoodMenu(); closeMenus();
  const m = $("#rowMenu"), fam = s.family_id != null ? famById(s.family_id) : null, v = mine(s, "looks");   // "pretty-like" (Similar faces) isn't yours: Rate pretty
  const item = (attrs, icon, label, small) => `<button type="button" role="menuitem" ${attrs}><span aria-hidden="true">${icon}</span><span>${label}${small ? `<small>${small}</small>` : ""}</span></button>`;
  m.setAttribute("aria-label", `For ${fullName(s)}`);
  m.innerHTML = `<div class="ctx-head">${faceHtml(s, "", true)}<div><b>${esc(fullName(s))}</b><small>${esc([s.age, fam?.household ? fam.name + " household" : s.playable ? "" : "townie"].filter(Boolean).join(" · "))}</small></div></div>`
    + item(`data-rm="open"`, "", `Open ${esc(s.first || "their")}'s page`)
    + Object.entries(LOOK).map(([k, [icon, word]]) => item(`data-look="${s.guid}" data-v="${k}"`, ic(icon + (v === k ? "_filled" : "")), v === k ? `Clear the ${word.toLowerCase()} rating` : `Rate ${word.toLowerCase()}`)).join("")
    + (!heirOffered(s) ? "" : item(`data-heir="${s.guid}"`, ic("crown"), isHeir(s) ? "No longer the heir" : "Mark as heir", isHeir(s) ? "" : esc(inPlaceOf(s))))
    + item(`data-rm="note"`, "＋", "Add note")
    + (fam?.household ? item(`data-rm="family" data-id="${fam.id}"`, "", `${esc(fam.name)} household`) : "");
  showRowMenu(m, guid, x, y);
}
function showRowMenu(m, key, x, y) {
  m.hidden = false;
  const w = m.offsetWidth, h = m.offsetHeight;
  m.style.left = Math.max(8, Math.min(x, innerWidth - w - 8)) + "px";
  m.style.top = Math.max(8, Math.min(y, innerHeight - h - 8)) + "px";
  rowMenuFor = key; rowMenuAt = Date.now();
  m.querySelector("button")?.focus();
}
const rowOf = el => el?.closest?.("#grid tbody tr")?.querySelector(".simlink[data-sim], button.hh-name[data-family]");
const openMenuOf = (link, x, y) => link.dataset.sim ? openRowMenu(link.dataset.sim, x, y) : openFamMenu(+link.dataset.family, x, y);   // (221) a household's row has one too
document.addEventListener("contextmenu", e => { if (e.target.closest?.("#rowMenu, #hoodMenu, #colCtx")) e.preventDefault(); }, true);
$("#main").addEventListener("contextmenu", e => {
  if (!$("#rowMenu").hidden && Date.now() - rowMenuAt < 500) return e.preventDefault();   // the key already opened it
  const link = rowOf(e.target);
  if (!link || e.target.closest("input, textarea, a[href]")) return;   // not a Sim's row: the browser's own menu
  const sel = getSelection();
  if ((e.clientX || e.clientY) && !sel.isCollapsed && sel.toString().trim() && sel.containsNode(e.target, true)) return;   // (442) on words you've selected: its Copy
  e.preventDefault();
  const r = (e.clientX || e.clientY) ? null : link.getBoundingClientRect();   // from the keyboard: under the name
  openMenuOf(link, r ? r.left : e.clientX, r ? r.bottom + 4 : e.clientY);
});
$("#main").addEventListener("keydown", e => {
  if (!(e.key === "ContextMenu" || (e.key === "F10" && e.shiftKey))) return;
  const link = rowOf(document.activeElement);
  if (!link) return;
  e.preventDefault();
  const r = link.getBoundingClientRect();
  openMenuOf(link, r.left, r.bottom + 4);
});
$("#rowMenu").addEventListener("click", e => {
  const b = e.target.closest("button[role=menuitem]");
  if (!b) return;
  const guid = rowMenuFor;
  closeRowMenu(true);   // first, so the table keeps the keyboard's place when it redraws (Rate and Heir are done by their usual handlers)
  const kind = b.dataset.rm;
  if (kind === "open") openPanel({kind: "sim", guid, tab: "overview"});
  if (kind === "note") openPanel({kind: "sim", guid, tab: "notes", focusNote: true});
  if (kind === "family") openPanel({kind: "family", id: +b.dataset.id, tab: "members"});
  if (kind === "famnote") openPanel({kind: "family", id: +b.dataset.id, tab: "notes", focusNote: true});
  if (kind === "rot") rotOpenAt(+b.dataset.id);
  if (kind === "stats") openStats(+b.dataset.id);
});
$("#rowMenu").addEventListener("keydown", e => {
  const items = [...$("#rowMenu").querySelectorAll("button")], i = items.indexOf(document.activeElement);
  const j = {ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: items.length - 1}[e.key];
  if (j !== undefined) { e.preventDefault(); items[(j + items.length) % items.length]?.focus(); }
  else if (e.key === "Tab") { e.preventDefault(); closeRowMenu(true); }
});
document.addEventListener("mousedown", e => { if (!e.target.closest("#rowMenu")) closeRowMenu(); });
addEventListener("resize", () => closeRowMenu());
addEventListener("blur", () => closeRowMenu());
$("#tablebox").addEventListener("scroll", () => closeRowMenu(), true);
/* Generation and Role, worked out from the legacy founder and the heirs you mark. */
function autoValue(key, field) {
  if (field === "generation" || field === "role") {
    const a = legacyAuto().get(key);
    return a ? String(field === "generation" ? a.gen : a.role) : "";
  }
  return "";
}
let legacyCache = {sig: null, map: new Map()};
function legacyAuto() {
  const fg = data?.prefs?.legacy_founder;
  const sig = `${data?.stamp}|${fg}|${JSON.stringify(Object.entries(data?.notes || {}).filter(([, v]) => v.heir).map(([k]) => k))}`;
  if (legacyCache.sig === sig) return legacyCache.map;
  const map = new Map(), sims = simsByGuid(), founder = sims.get(fg);
  if (founder) {
    const gens = legacyGens(founder, sims), blood = new Set(gens.flat().map(x => x.guid));
    gens.forEach((g, i) => g.forEach(x => {
      map.set(x.guid, {gen: i + 1, role: i === 0 ? "Founder" : isHeir(x) ? "Heir" : "Spare"});
      for (const sp of relatives(x, sims).spouses) if (!blood.has(sp.guid) && !map.has(sp.guid)) map.set(sp.guid, {gen: i + 1, role: "Spouse"});
    }));
  }
  legacyCache = {sig, map};
  return map;
}
/* A save that arrives while a dropdown or text box in the table is in use waits ("New save · show"), and
   whatever had focus in the table gets it back after the table is drawn again. */
let lastHead = "", pendingSave = false, changedIds = new Set(), changedNow = null;
const tableBusy = () => { const a = document.activeElement; return !!(a && $("#main").contains(a) && a.matches("select, input, textarea")); };
function focusKey() {
  const a = document.activeElement;
  if (!a || a === document.body || !$("#main").contains(a)) return null;
  const attrs = [...a.attributes].filter(x => x.name.startsWith("data-") || x.name === "name").map(x => `[${x.name}="${CSS.escape(x.value)}"]`).join("");
  return attrs ? a.tagName.toLowerCase() + attrs : (a.id ? "#" + CSS.escape(a.id) : null);
}
function showPendingSave() {
  if (!pendingSave || tableBusy()) return;
  pendingSave = false; $("#saveWait").hidden = true;
  render(true);
}
$("#saveWait").onclick = () => { document.activeElement?.blur(); showPendingSave(); };
$("#main").addEventListener("focusout", () => setTimeout(showPendingSave, 0));
function render(flashChanges) {
  if (studioWin) return void ($("#studioWait") || ($("#main").innerHTML = `<div class="welcome" id="studioWait"><p>Opening Studio…</p></div>`));
  if (flashChanges && tableBusy()) { pendingSave = true; $("#saveWait").hidden = false; return; }
  if (flashChanges) { pendingSave = false; $("#saveWait").hidden = true; }
  const keep = focusKey();
  try {
    renderInner(flashChanges);
    queueMicrotask(colsOfferCheck);
    if (keep && !$("#main").contains(document.activeElement)) $("#main").querySelector(keep)?.focus({preventScroll: true});
  }
  catch (e) {   // a drawing problem in the table: say so calmly, and keep the rest working
    console.error(e); clientLog(e, "table");
    $("#main").innerHTML = `<div class="empty"><h2>The table couldn't be shown</h2>Something in this save didn't look the way the tracker expected. The panels still work. Try another neighbourhood; the details are in the tracker's log.</div>`;
  }
}
/* (8.37, interface item 3) a search that matches no Sim offers up to three tools or Help pages that match it */
function searchToolsHtml(q) {
  let hits = [];
  try { hits = finderItems(q).filter(x => ["tool", "tab", "setting", "help"].includes(x.kind)).slice(0, 3); } catch { return ""; }
  if (!hits.length) return "";
  searchToolsHtml.last = hits;
  return `<p class="search-tools">Looking for one of these? ${hits.map((x, i) => `<button class="btn small" type="button" data-search-tool="${i}">${esc(x.label)}${x.where && x.where !== "Tool" ? ` <span class="hint">· ${esc(x.where)}</span>` : ""}</button>`).join(" ")}</p>`;
}
document.addEventListener("click", e => {
  const b = e.target.closest?.("[data-search-tool]");
  const x = b && searchToolsHtml.last?.[+b.dataset.searchTool];
  if (x) x.run();
});
/* The safety net: any error nobody caught is written to tracker.log (through /api/clientlog) and shown as one
   calm message, at most once a minute. */
let clientLogged = 0, clientNoticeAt = 0;
function clientLog(e, where) {
  if (clientLogged++ > 50) return;
  const err = e?.reason ?? e?.error ?? e;
  api("/api/clientlog", {where: String(where || "").slice(0, 80), message: String(err?.message ?? err).slice(0, 500),
                         stack: String(err?.stack || "").slice(0, 2000)}).catch(() => {});
}
function clientTrouble(e) {
  clientLog(e, e?.type === "unhandledrejection" ? "promise" : "page");
  if (trackerClosed || Date.now() - clientNoticeAt < 60e3) return;
  clientNoticeAt = Date.now();
  toast("Part of this page didn't work. The rest still works. If it keeps happening, close the window and open it again.", true, 6000);
}
window.s2tBoot?.ready();   // from here errors are this file's to note, not page/boot.js's
window.addEventListener("error", clientTrouble);
window.addEventListener("unhandledrejection", clientTrouble);
function renderInner(flashChanges) {
  if (!data) return;
  viewShow();
  changedNow = flashChanges ? new Set() : null;
  { // "Where they live" only appears once a household lives in an attached area
    const sims = simsByGuid();
    $("#whereBox").hidden = !data.families.some(f => f.household && f.lot && areaOf(f, f.members.map(g => sims.get(g)).filter(Boolean)));
    showDot();
  }
  if (!$("#grid")) $("#main").innerHTML = `<table id="grid"><caption class="sr" id="gridCap"></caption><thead></thead><tbody></tbody></table>`;
  const words = searchWords($("#q").value), q = words.length ? $("#q").value.trim() : "", kept = [];   // (447) a lone quotation mark isn't a search
  tableKept = null;
  const faces = $("#showFaces").checked;
  const C = cols(), fundsAt = C.findIndex(c => c[0] === "funds");
  const sb = sortNow(), flat = oneList(), hhShown = C.some(c => c[0] === "household");
  const headHtml = "<tr>" + C.map(c => {
    const dir = sb?.col === c[0] ? sb.dir : null;
    return `<th class="${c[2]}${c[0] === "first" ? " stick" : ""}${c[0] === "notes" ? " grow" : ""}${dir ? " sorted" : ""}" data-col="${c[0]}" draggable="true" scope="col" aria-sort="${dir === "up" ? "ascending" : dir === "down" ? "descending" : "none"}">`
      + `<span class="th-in"><span class="grip" aria-hidden="true" title="Drag to move this column (or Alt + arrow keys)">⠿</span>`
      + `<button class="th-sort" type="button" data-sort="${c[0]}" title="Sort by ${esc(c[1])}${dir === "down" ? `. Click again for ${oneList() ? "name" : "rotation"} order` : dir === "up" ? ". Click again to reverse" : ""}">${esc(c[1])}<span class="sort-ic" aria-hidden="true">${dir === "up" ? "▲" : dir === "down" ? "▼" : ""}</span></button>`
      + `<button class="th-more" type="button" data-col-more="${c[0]}" aria-label="About ${esc(c[1])}, and its options" title="About this column, and its options">⋯</button></span></th>`;
  }).join("") + "</tr>";
  setHtml($("#gridCap"), esc(`The Sims of ${(h => h ? hoodLabel(h) : "this neighbourhood")(hoods.find(h => h.id === current))}, ${flat ? `in one list sorted by ${sb ? cols().find(c => c[0] === sb.col)?.[1] || sb.col : "name"}` : `by household in rotation order${sb ? `, each household sorted by ${cols().find(c => c[0] === sb.col)?.[1] || sb.col}` : ""}`}`));
  if (headHtml !== lastHead || !$("#grid thead").firstChild) { $("#grid thead").innerHTML = headHtml; lastHead = headHtml; }
  const next = new Map();
  let html = "";
  const everyone = [], home = new Map();   // (one list: who's shown, and each one's household)
  for (const {fam, members} of groupsToShow()) {
    const only = viewOnly() && ONLY[viewOnly()][1];
    const famWords = " " + foldText(fam.name), textOf = s => () => searchText(s) + famWords;
    const shown = (words.length ? members.filter(s => hitsAll(searchText(s) + famWords, words)) : members).filter(s => !only || only(s));
    if (!shown.length) continue;
    const real = fam.id >= 0, fkey = "family:" + fam.id;
    const fnotes = real ? notesFor(fkey).length : 0;
    next.set(fkey, String(fam.funds));
    const fundsFlash = isChanged(fkey, String(fam.funds)) ? " changed" : "";
    if (flat) { for (const s of shown) { everyone.push(s); home.set(s.guid, {fam, fundsFlash, fnotes, text: textOf(s)}); } continue; }
    kept.push({head: true});
    const pos = real ? (rot().order || []).indexOf(fam.id) + 1 : 0;
    html += `<tr class="hh"${real ? ` data-fam="${fam.id}"` : ""}><th scope="rowgroup" colspan="${fundsAt >= 1 ? fundsAt : C.length}"><span class="hh-lead">`
      + (pos ? `<button class="hh-pos${rot().up_next === fam.id ? " next" : ""}${rot().fams[fam.id]?.turn_done ? " turn" : ""}" data-rot-open="${fam.id}" title="Number ${pos} in the rotation${rot().up_next === fam.id ? ", up next" : ""}${rot().fams[fam.id]?.turn_done ? ", turn done" : ""}. Opens Rotation">${pos}</button>` : "")
      + (real ? `<button class="hh-name" data-family="${fam.id}" title="Open the ${esc(fam.name)} household">${esc(fam.name)}</button>`
                                     : `<span class="hh-name">${esc(fam.name)}</span>`) + `</span>`
      + (real ? challengeBadge(fam.id) || (fam.household ? goalsBadge(fam) + `<button class="hh-add" data-chal-start="${fam.id}" title="Start a challenge for the ${esc(fam.name)} household">＋ Challenge</button>` : "") : "")
      + (real && !fam.lot ? `<span class="tag">Family Bin</span>` : "")
      + (real && AREA_TAG[areaOf(fam, members)] ? (([icon, label, tip]) => `<span class="tag" title="${tip}. Tracked like any other household.">${label}</span>`)(AREA_TAG[areaOf(fam, members)]) : "")
      + (real && rot().passed?.includes(fam.id) ? `<button class="tag warn" data-rot-open="${fam.id}" title="You played another household while this one was up next">Passed over · choose…</button>` : "")
      + (real && rot().skipped?.includes(fam.id) ? `<button class="tag grey" data-rot-open="${fam.id}" title="Sitting out this round. Click to undo it in Rotation.">Sitting out this round</button>` : "")
      + (real && fam.lot && rot().fams?.[fam.id] && !rot().fams[fam.id].in ? `<button class="tag grey" data-rot-open="${fam.id}" title="Left out of the rotation until you add them back">Left out of the rotation</button>` : "")
      + `<span class="hh-meta"><span class="hh-n">${simsCount(shown.length)}</span>${real && fam.household && lastPlayed(fam) ? ` · played ${ago(lastPlayed(fam).at)}${lastPlayed(fam).secs ? ` for ${dur(lastPlayed(fam).secs).replace("about ", "")}` : ""}` : ""}${real && rot().up_next === fam.id ? ` · <b>▶ up next</b>` : ""}</span>`
      + (fnotes ? ` <button class="note-btn" data-family="${fam.id}" data-tab="notes" title="Household notes">${ic("note")} <span class="count">${fnotes}</span></button>`
                : real ? ` <button class="note-btn add" data-family="${fam.id}" data-tab="notes" title="Add a note for this household" aria-label="Add a note for the ${esc(fam.name)} household">＋ Household note</button>` : "")
      + (fundsAt >= 1 ? `</th><td class="num${fundsFlash}">${real ? money(fam.funds) : ""}</td>` + (C.length - fundsAt - 1 > 0 ? `<td colspan="${C.length - fundsAt - 1}"></td>` : "")
                      : `${real ? ` <span class="hh-meta">${money(fam.funds)}</span>` : ""}</th>`) + `</tr>`;
    for (const s of sortSims(shown)) { html += simRow(s, fam, ""); kept.push({text: textOf(s)}); }
  }
  for (const s of sortSims(everyone)) { const h = home.get(s.guid); html += simRow(s, h.fam, h.fundsFlash, h.fnotes); kept.push({text: h.text}); }
  function simRow(s, fam, fundsFlash, fnotes = 0) {
      const real = fam.id >= 0;
      // (315) in one list there's no household row: its number in the rotation and its notes are on its Sims' rows
      const pos = flat && real ? (rot().order || []).indexOf(fam.id) + 1 : 0;
      return `<tr class="${s.dead || s.gone ? "dim" : ""}"${real ? ` data-fam="${fam.id}"` : ""}>` + C.map(([key, , kind]) => {
        if (key.startsWith("sk_")) { const v = s.skills?.[key.slice(3)]; if (v == null) return `<td class="sk"></td>`;
          const p = skillPts(v); return `<td class="sk${p >= 10 ? " max" : p ? " some" : ""}" title="${esc(v)}">${p}</td>`; }
        if (key === "asp_points") return `<td class="num">${s.asp_points ? s.asp_points.toLocaleString() : ""}</td>`;
        if (key === "happiness") return `<td class="num">${s.happiness ? s.happiness.toLocaleString() : ""}</td>`;
        if (key === "sim_days") return `<td class="num">${simDays(s) ?? ""}</td>`;
        if (key === "looks") return `<td class="looks">${looksButtons(s, false)}</td>`;
        if (key.startsWith("x_")) return cell(s, key, moreValue(s, key), flashChanges, next);
        if (key.startsWith("in_")) { const v = s.interests?.[+key.slice(3)]; return `<td class="sk${v ? " some" : ""}">${v == null ? "" : Math.round(v)}</td>`; }
        if (key.startsWith("ho_")) { const v = s.hobbies?.[key.slice(3)]; return `<td class="sk${v ? " some" : ""}">${v == null ? "" : Math.round(v)}</td>`; }
        if (key.startsWith("hs_")) return `<td class="${key === "hs_learned" ? "wrapcell" : "sk"}">${esc(hiddenValue(s, key.slice(3)))}</td>`;
        if (key.startsWith("pe_")) { const v = s.personality?.[key.slice(3)]; return `<td class="sk${v ? " some" : ""}">${esc(v ?? "")}</td>`; }
        if (key === "funds") return flat && real ? `<td class="num${fundsFlash}">${money(fam.funds)}</td>` : "<td></td>";
        if (key === "household") return `<td>${fam.id < 0 ? esc(s.household) : flat ? esc(fam.name) : ""}</td>`;
        if (key === "first") return `<td class="stick"><span class="sim">${faces ? faceHtml(s) : ""}<button class="simlink" data-sim="${s.guid}" title="See everything about ${esc(fullName(s))}. Right-click for more" aria-haspopup="menu" aria-keyshortcuts="Shift+F10">${esc(s.first || "—")}${s.last ? `<span class="ln"> ${esc(s.last)}</span>` : ""}</button>${isHeir(s) ? `<span class="heir" title="Heir">${srIcon("crown", "heir")}</span>` : ""}${s.life ? ` <span class="tag grey life-tag">${esc(lifeText(s.life))}</span>` : ""}${s.expecting && !s.dead ? ` <span class="tag life-tag" title="Expecting ${esc(s.expecting)}, from your last save">Expecting</span>` : ""}`
          + (flat && real && !hhShown && fam.name !== s.last ? `<button class="hh-in" type="button" data-family="${fam.id}" title="Open the ${esc(fam.name)} household">${esc(fam.name)}</button>` : "")
          + (pos ? `<button class="hh-pos in-row${rot().up_next === fam.id ? " next" : ""}" type="button" data-rot-open="${fam.id}" title="The ${esc(fam.name)} household is number ${pos} in the rotation${rot().up_next === fam.id ? ", up next" : ""}">${pos}</button>` : "")
          + `${s.dead ? '<span class="tag grey">died</span>' : ""}${s.gone ? '<span class="tag grey">left</span>' : ""}</span></td>`;
        if (key === "notes") {
          const ns = notesFor(s.guid);
          const famBtn = fnotes ? ` <button class="note-btn" data-family="${fam.id}" data-tab="notes" title="The ${esc(fam.name)} household's notes" aria-label="The ${esc(fam.name)} household's notes: ${fnotes}">${ic("home")} <span class="count">${fnotes}</span></button>` : "";
          return `<td class="grow">${ns.length
            ? `<button class="note-btn" data-sim="${s.guid}" data-tab="notes" title="${esc(ns[0].text)}">${ic("note")} <span class="note-snip">${esc(ns[0].text.split("\n")[0])}</span>${ns.length > 1 ? `<span class="count">${ns.length}</span>` : ""}</button>`
            : `<button class="note-btn add" data-sim="${s.guid}" data-tab="notes" aria-label="Add a note for ${esc(fullName(s))}">＋ ${famBtn ? '<span class="note-snip">Note</span>' : "Add note"}</button>`}${famBtn}</td>`;
        }
        if (key === "bday") {
          const b = bday(s);
          return `<td>${b ? `<span class="bday${b.days <= 2 ? " soon" : ""}" title="${b.days ? `Becomes ${an(b.next)} in about ${b.days} Sim day${b.days === 1 ? "" : "s"}` : `Becomes ${an(b.next)} once awake, or when next played`}">${b.days ? `${b.days} day${b.days === 1 ? "" : "s"}` : "now"}</span>` : ""}</td>`;
        }
        if (key === "role" || key === "generation") return cell(s, key, autoValue(s.guid, key), flashChanges, next);
        return cell(s, key, s[key] ?? "", flashChanges, next);
      }).join("") + "</tr>";
  }
  prevVals = next;
  if (changedNow) { changedIds = changedNow; changedNow = null; }
  requestAnimationFrame(() => typeof updateEdges === "function" && (fitCols(), updateEdges()));
  const hid = !html && q ? hiddenMatches(q) : null;
  $("#grid tbody").innerHTML = html || `<tr><td colspan="${C.length}"><div class="empty">`
    + (hid?.n ? `<h2>No Sims listed match “${esc(q)}”</h2><p class="hid-match">${hid.n} more among ${esc(andList(hid.need.map(k => HID_WORDS[k])))}: <button class="btn small primary" type="button" data-show-hidden="${esc(hid.need.join(" "))}">Show them</button></p>`
        + `<button class="btn small" type="button" data-clear-search>Clear search</button>`
      : q ? `<h2>No Sims match “${esc(q)}”</h2>Try another word${$("#elsewhere") && !$("#elsewhere").hidden ? ", or see the matches in your other neighbourhoods above" : ""}. <button class="btn small" type="button" data-clear-search>Clear search</button>` + searchToolsHtml(q) : emptyTableHtml()) + `</div></td></tr>`;
  if (html && !words.length) keepRows(kept);
  markPlaying();
}
/* The household being played in the game (Live link), highlighted in the table with a Playing now tag. Changed on
   the rows already there, so the table isn't drawn again while you're using it. */
const playingFam = () => liveNow?.household && liveNow.hood === current ? liveNow.household.id : null;
function markPlaying() {
  const body = $("#grid tbody"), id = playingFam();
  if (!body) return;
  for (const tr of body.querySelectorAll("tr.playing")) if (+tr.dataset.fam !== id) tr.classList.remove("playing");
  for (const t of body.querySelectorAll(".play-tag")) if (+t.closest("tr").dataset.fam !== id) t.remove();
  if (id == null) return;
  for (const tr of body.querySelectorAll(`tr[data-fam="${id}"]`)) tr.classList.add("playing");
  const lead = body.querySelector(`tr.hh[data-fam="${id}"] .hh-lead`);
  if (lead && !lead.querySelector(".play-tag"))
    lead.insertAdjacentHTML("beforeend", `<button class="tag play-tag" type="button" data-open-live title="You're playing this household now. Click for Live."><span class="live-dot" aria-hidden="true"></span>Playing now</button>`);
}
function cell(s, key, v, flashChanges, next) {
  const id = s.guid + ":" + key;
  next.set(id, String(v));
  const changed = isChanged(id, String(v));
  const cls = [key === "ltw" ? "wrapcell" : key === "partner" ? "wrap-sm" : key === "career" ? "wrap-sm job" : "", key === "level" ? "num" : "", changed ? "changed" : ""].filter(Boolean).join(" ");
  const dot = changed ? `<button class="chg" data-sim="${s.guid}" data-tab="history" title="Changed in the last save (was ${esc(changedWas(id))}). Select to see their Timeline."><span class="sr">Changed in the last save, was ${esc(changedWas(id))}. Open their Timeline</span></button>` : "";
  return `<td class="${cls}">${dot}${["ltw", "partner", "career"].includes(key) && v ? `<span class="clip" title="${esc(v)}">${esc(v)}</span>` : esc(v)}</td>`;
}
const changedFrom = new Map();
/* Changed in the last save: worked out when a save arrives, and kept (as a dot) until the next one. */
function isChanged(id, v) {
  if (!changedNow) return changedIds.has(id);
  if (prevVals.has(id) && prevVals.get(id) !== v) { changedNow.add(id); changedFrom.set(id, prevVals.get(id)); return true; }
  return false;
}
const changedWas = id => changedFrom.get(id) || "empty";
/* Rotation, scrolled to one household and lit up for a moment. */
function rotOpenAt(famId) {
  openPanel({kind: "rotation", tab: "now"});
  if (famId == null) return;
  const until = Date.now() + 3000;
  const find = () => {
    const el = panel?.kind === "rotation" && document.querySelector(`#dBody [data-rot-fam="${famId}"]`);
    if (!el) return Date.now() < until && setTimeout(find, 50);
    el.scrollIntoView({block: "center", behavior: "auto"});
    el.classList.remove("hi"); void el.offsetWidth; el.classList.add("hi");
  };
  requestAnimationFrame(find);
}
$("#main").addEventListener("click", e => {
  const ro = e.target.closest("[data-rot-open]");
  if (ro) return rotOpenAt(ro.dataset.rotOpen === "" ? null : +ro.dataset.rotOpen);
  const cs = e.target.closest("[data-chal-start]");
  if (cs) return openPanel({kind: "challenge", start: +cs.dataset.chalStart});
  const ch = e.target.closest("[data-chal]");
  if (ch) return openPanel({kind: "challenge", id: ch.dataset.chal, tab: "score"});
  const s = e.target.closest("[data-sim]");
  if (s) return openPanel({kind: "sim", guid: s.dataset.sim, tab: s.dataset.tab || "overview", focusNote: s.matches(".note-btn.add")});
  const f = e.target.closest("[data-family]");
  if (f) return openPanel({kind: "family", id: +f.dataset.family, tab: f.dataset.tab || "members", focusNote: f.matches(".note-btn.add")});
});

/* ================= side panel ================= */
let lastFocus = null;
/* The panels that need no neighbourhood: they open with no game found, and while the first one is still being read. */
const NO_HOOD = new Set(["help", "settings", "versions", "changes"]);
function openPanel(p) {
  if (p.kind === "birthdays") p = {kind: "rotation", tab: "bdays"};   // Birthdays is a Rotation tab now
  if (p.kind === "rotation" && p.tab === "log") p = {kind: "recent", tab: "log"};   // the Play log is the Timeline's Play sessions (8.50)
  if (p.kind === "guides" && p.tab === "graves") p = {kind: "graves"};   // and the Graveyard has its own button
  if (p.kind === "famous") p = {...p, kind: "guides", tab: p.tab === "stars" ? "stars" : "legends"};   // and Iconic is in Careers & Iconic Sims
  if (p.kind === "faces" && p.mode === "kids" && p.a && p.b) p = {kind: "baby", a: p.a, b: p.b};   // (Part 7) Faces' old Their children mode is Babies
  if (!data && !NO_HOOD.has(p.kind)) return void hasData();   // (audit of 8.47, item 4) says why it can't open yet, rather than a blank window
  if (panel && panelDirty) { leaveTyping().then(yes => { if (yes) { panelDirty = false; openPanel(p); } }); return; }
  closeMenus(); hideHover();
  if (!panel) lastFocus = document.activeElement;
  if (panel !== p) navRemember();   // what was open before (a window or a full view), for Back
  if (panel?.f3d && panel !== p) f3dCloseViews();   // leaving Faces or Babies: their 3D faces let go
  if (p.kind === "sim") store.set("startLooked", true);   // (8.35) Start here's "Open a Sim's page" is done
  if (p.kind === "rotation") store.set("startRotation", true);   // (8.37) and "See who's next"
  if (p.kind === "faces" || p.kind === "baby") store.set("startStudio", true);   // and "Try Studio"
  if (panel !== p) $("#dBody").scrollTop = 0;   // (8.35) a new panel starts at its top, not where the last one was (Back puts it back)
  panel = p; panelDirty = false; panelStale = false; MAP.newer = false;
  document.body.classList.add("panel-open");
  document.body.classList.toggle("set-open", p.kind === "settings");
  document.body.classList.toggle("today-page", p.kind === "today");   // (Phase 5) Today fills the main area, beside the side bar
  $("#drawer").setAttribute("aria-modal", String(p.kind !== "today" && !panelWide()));
  if (p.kind === "help") while (navStack.at(-1)?.panel?.kind === "help" && navStack.at(-1).panel.page === p.page) navStack.pop();   // (1388: "Back to Help" stood over Help after a tour)
  while (navSame(navStack.at(-1), {panel: p})) navStack.pop();   // (1646: and "Back to Tracker's changes" over Tracker's changes, opened from Make for the game)
  navShow();
  renderPanel();
  if (p.kind === "challenge") chalBridgeCheck();
  const was = document.activeElement;
  setTimeout(() => {   // the panel's heading takes focus, so a screen reader starts at its name
    if (panel !== p) return;
    const a = document.activeElement;   // unless the panel already put the keyboard in a box (Find a partner's search)
    if (a && a !== document.body && $("#drawer").contains(a) && a.matches("input:not([type=checkbox]):not([type=radio]), textarea")) return;
    if (a && a !== was && a !== document.body && $("#dBody").contains(a)) return;   // or the player already moved it in the panel (a goal added at once)
    if (p.focusNote && $("#noteText")) return $("#noteText").focus();   // ＋ Add note: straight into the box
    const h = $("#dName");
    if (h) { h.tabIndex = -1; h.focus({preventScroll: true}); } else $("#drawer .x")?.focus();
  }, 60);
}
function closePanel(force) {
  if (!force && panelDirty) { leaveTyping().then(yes => { if (yes) closePanel(true); }); return; }
  if (!panel) return;
  if ($("#drawer").contains(document.activeElement)) document.activeElement.blur();   // (8.35) a typed change is saved while its window is still open
  if (panel.f3d) f3dCloseViews();
  panel = null; panelDirty = false; navShow(); navTidy();
  graveQ = pickQ = "";   // (245) a search isn't kept from one opening to the next
  document.body.classList.remove("panel-open", "set-open", "today-page");
  syncRail();
  if (lastFocus?.dataset?.sim && !lastFocus.isConnected) lastFocus = document.querySelector(`#grid .${CSS.escape(lastFocus.classList[0])}[data-sim="${CSS.escape(lastFocus.dataset.sim)}"]`);   // (1886: the list was drawn again meanwhile)
  if (lastFocus?.isConnected && lastFocus.getClientRects().length) lastFocus.focus();   // what opened it, if it's still there (1672: and to be seen: the tree's own button isn't)
  else $("#main").focus({preventScroll: true});
}
$("#shade").onclick = () => closePanel();
function closeMenus(except) { for (const id of ["showMenu", "colMenu", "viewMenu"]) if (id !== except) $("#" + id).open = false; }
function setTabs(tabs) {
  queueMicrotask(syncRail);
  // a tab this panel doesn't have (an old link, or one carried over from another panel) opens its first tab
  if (tabs.length && !tabs.some(([id]) => id === panel.tab)) panel.tab = tabs[0][0];
  const had = $("#dTabs").contains(document.activeElement);
  $("#dTabs").innerHTML = tabs.map(([id, label, count]) => `<button class="tab" role="tab" data-tab="${id}" aria-selected="${panel.tab === id}" aria-controls="dBody" tabindex="${panel.tab === id ? 0 : -1}">${label}${count ? ` <span class="count">${count}</span>` : ""}</button>`).join("");
  // (a tab clicked was drawn again without the keyboard, so the arrow keys did nothing)
  if (had && !$("#dTabs").contains(document.activeElement)) $("#dTabs .tab[aria-selected=true]")?.focus({preventScroll: true});
}
$("#dTabs").addEventListener("keydown", e => {   // arrow keys, Home and End move between tabs
  const tabs = [...$("#dTabs").querySelectorAll(".tab")], i = tabs.indexOf(document.activeElement);
  if (i < 0) return;
  const j = {ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1}[e.key];
  if (j === undefined) return;
  e.preventDefault();
  const t = tabs[(j + tabs.length) % tabs.length];
  t.click(); $(`#dTabs .tab[data-tab="${t.dataset.tab}"]`)?.focus();
});
$("#dTabs").onclick = e => {
  const t = e.target.closest(".tab");
  if (!t || t.dataset.tab === panel.tab) return;
  if (["rels", "match"].includes(panel.kind)) return openPanel({kind: t.dataset.tab, ...(t.dataset.tab === "match" ? lookSingle() : {})});
  if (panelDirty) { leaveTyping().then(yes => { if (yes) { panelDirty = false; panel.tab = t.dataset.tab; renderPanel(); } }); return; }
  panelDirty = false; panel.tab = t.dataset.tab; $("#dBody").scrollTop = 0; renderPanel();
};
const closeBtn = `<button class="x" data-close aria-label="Close" title="Close (Esc)">×</button>`;
$("#spaceBanner").addEventListener("click", e => {
  if (e.target.closest("[data-open-versions]")) openPanel({kind: "versions", home: current, tab: "storage"});
  if (e.target.closest("[data-space-hide]")) { store.set("spaceHidden", new Date().toDateString()); showSpace(); }
});
$("#drawer").addEventListener("click", e => {
  if (e.target.closest("[data-close]")) return closePanel();
  const s = e.target.closest("[data-open-sim]");
  if (s) return openPanel({kind: "sim", guid: s.dataset.openSim, tab: "overview"});
  if (e.target.closest("[data-rot-open]")) return openPanel({kind: "rotation", tab: "now"});
  const ch = e.target.closest("[data-chal]");
  if (ch) return openPanel({kind: "challenge", id: ch.dataset.chal, tab: "score"});
  const cs = e.target.closest("[data-chal-start]");
  if (cs) return openPanel({kind: "challenge", start: +cs.dataset.chalStart, fromList: panel?.kind === "challenge" && !panel.id && panel.start == null});   // (8.35) for its ‹ Back
  if (e.target.closest("[data-open-settings]")) return openPanel({kind: "settings"});
  if (e.target.closest("[data-set-data]")) return openPanel({kind: "settings", section: "setData"});
  if (e.target.closest("[data-set-games]")) return openPanel({kind: "settings", section: "setGames"});   // (8.35) Faces and Babies: no game found
  if (e.target.closest("[data-fam-plan]")) {   // (8.35) from any tab: the plan is on Members
    if (panel.tab !== "members") { panel.tab = "members"; renderPanel(); }
    const d = $("#famPlan"); if (d) { d.open = true; d.scrollIntoView({block: "start", behavior: smooth()}); d.querySelector("summary").focus({preventScroll: true}); }
    return;
  }
  if (e.target.closest("[data-open-versions]")) return openPanel({kind: "versions", home: current, tab: "backups"});
  const mt = e.target.closest("[data-match]");
  if (mt) return openPanel({kind: "match", guid: mt.dataset.match});
  if (e.target.closest("[data-match-pick]")) return openPanel({kind: "match"});
  const fo = e.target.closest("[data-faces3d]");
  if (fo) { const [a, b] = fo.dataset.faces3d.split(","); return openPanel({kind: "faces", a, b: b || ""}); }
  const bo = e.target.closest("[data-baby-open]");
  if (bo) { const [a, b] = bo.dataset.babyOpen.split(","); return openPanel({kind: "baby", a, b}); }
  const a = e.target.closest("[data-act]");
  if (!a) return;
  if (a.dataset.act === "tree") openTree(a.dataset.guid || panel.guid);
  if (a.dataset.act === "family") openPanel({kind: "family", id: +a.dataset.id, tab: "members"});
  if (a.dataset.act === "notes") { panel.tab = "notes"; renderPanel(); }
});
function renderPanel() {
  if (!panel || (!data && !NO_HOOD.has(panel.kind))) return;
  const shown = panel;
  $("#dKind").textContent = {sim: "Sim", match: panel.guid ? "Find a partner" : ""}[panel.kind] || "";   // (280) the slim bar over a Sim's portrait
  const failed = e => {
    console.error(e); clientLog(e, "panel " + shown.kind);
    if (panel === shown) $("#dBody").innerHTML = `<div class="empty"><h2>This part couldn't be shown</h2>Something in your save didn't look the way the tracker expected. Everything else still works. The details are in the tracker's log: <button class="btn link small" data-set-data style="padding:0">Settings → Your data</button>.</div>`;
  };
  try { renderPanelInner()?.catch?.(failed); }   // the slow panels draw after a wait: their errors are caught too
  catch (e) { failed(e); }
}
/* (8.35) a panel's subtitle cut to one line: pointing at it shows the whole of it */
$("#dHead").addEventListener("mouseover", e => {
  const p = e.target.closest(".d-title p");
  if (p) p.title = p.scrollHeight > p.clientHeight + 1 || p.scrollWidth > p.clientWidth ? p.textContent : "";
});
function renderPanelInner() {
  return ({sim: renderSimPanel, family: renderFamilyPanel, recent: renderRecentPanel, help: renderHelpPanel, settings: renderSettingsPanel,
    health: renderHealthPanel, rels: renderRelsPanel, rotation: renderRotationPanel,
    pictures: renderPicturesPanel, match: renderMatchPanel, guides: renderGuidesPanel, graves: renderGravesPanel, baby: renderBabyPanel, faces: renderFacesPanel,
    versions: renderVersionsPanel, changes: renderChangesPanel, lots: renderLotsPanel, challenge: renderChallengePanel, today: renderTodayPanel, legacy: () => { panel.kind = "challenge"; panel.tab = "legacy"; renderChallengePanel(); }, live: renderLivePanel,
    photos: () => window.Studio?.photosPanel ? Studio.photosPanel() : closePanel(),
    studio: () => window.Studio?.homePanel ? Studio.homePanel() : closePanel()})[panel.kind]();
}
/* Hidden skills and abilities: what the game keeps but doesn't show (and the Personality panel's fitness). */
function hiddenHtml(s) {
  const rows = HIDDEN.filter(([k]) => hiddenValue(s, k) !== "" && k !== "learned").map(([k, , label, tip]) => {
    const v = hiddenValue(s, k);
    const bar = (k === "fitness" || k === "dance") ? `<span class="perf-bar"><i style="width:${k === "fitness" ? v : v * 10}%"></i></span> ` : "";
    return `<div class="fact" title="${esc(tip)}"><b>${label}</b><span>${bar}${esc(String(v))}${k === "fitness" ? " of 100" : k === "dance" ? " of 10" : ""}</span></div>`;
  });
  const learned = s.learned || [];
  if (!rows.length && !learned.length) return "";
  return `<h3 class="sec">Hidden skills &amp; abilities</h3><div class="facts">${rows.join("")}`
    + (learned.length ? `<div class="fact wide" title="From their memories"><b>Has learned</b><span>${esc(learned.join(", "))}</span></div>` : "")
    + `</div><p class="hint" style="margin-top:4px">The game keeps these out of sight. Fitness and the learned list match the game; the rest are read from where the game's own scripts keep them but couldn't be compared with anything on screen. Chess and yoga aren't stored separately: the game uses Logic and Body for them.</p>`;
}
/* Hobby enthusiasm (FreeTime), as the game's 10-step bars. */
function hobbyHtml(s) {
  const h = Object.entries(s.hobbies || {}).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  if (!h.length) return "";
  const bar = v => `<span class="hobby-bar" aria-hidden="true">${Array.from({length: 10}, (_, i) => `<i class="${i < Math.round(v) ? "on" : ""}"></i>`).join("")}</span>`;
  return `<div class="fact wide"><b>Hobby enthusiasm</b><span class="hobby-list">`
    + h.map(([k, v]) => `<span>${esc(k)}${k === s.hobby ? ` <small class="hint">(their hobby)</small>` : ""}</span><span title="${esc(k)}: ${v} of 10">${bar(v)} ${Math.round(v)}/10</span>`).join("")
    + `</span></div>`;
}
const fact = (label, value, wide) => value ? `<div class="fact${wide ? " wide" : ""}"><b>${label}</b><span>${esc(value)}</span></div>` : "";
/* One Sim's or household's Timeline says so, and leads to everyone's. */
const wholeTimeline = whose => `<p class="hint">Only ${esc(whose)}'s news. <button class="btn link small" type="button" data-timeline="feed">See the whole neighbourhood's</button></p>`;
async function loadHistory(subject, check, el = $("#dBody"), noOldLink = false, had = [], from = null) {
  if (!from) el.innerHTML = loadingHtml("Loading the Timeline");
  try {
    const fam = subject.startsWith("family:");
    const r = await api(`/api/hood/${encodeURIComponent(current)}/history?subject=${encodeURIComponent(subject)}&limit=600${fam ? "&pics=1" : "&past=1"}${from ? `&before=${from.join(",")}` : ""}`);
    const changes = had.concat(r.changes), n = el.querySelector(":scope > ul.feed")?.children.length || 0;
    if (check()) el.innerHTML = (fam ? wholeTimeline("this household") : "") + feedHtml(changes.filter(c => !ownLine(c)), false, Infinity, !!r.older) + ownLinesHtml(changes) + grewBeforeHtml(subject)
      + (noOldLink ? "" : `<p class="hint">Played before the tracker? <button class="btn link small" data-old-copies type="button">Add history from old saves you kept</button></p>`);
    const more = check() && el.querySelector("[data-feed-more]");
    if (more) more.onclick = () => { more.disabled = true; loadHistory(subject, check, el, noOldLink, changes, r.older); };
    const li = from && check() && el.querySelector(":scope > ul.feed")?.children[n];
    if (li) { li.tabIndex = -1; li.focus(); }
  } catch (e) { if (check() && from) { toast(couldnt("load the older changes", e), true); el.querySelector("[data-feed-more]")?.removeAttribute("disabled"); } else if (check()) el.innerHTML = errorCard("Couldn't load the Timeline", e, () => check() && loadHistory(subject, check, el, noOldLink), true); }
}

let lastSimGuid = null;   // the Family tree opens on them
function renderSimPanel() {
  const s = withLive(simsByGuid().get(panel.guid));
  if (!s) return closePanel(true);
  lastSimGuid = s.guid;
  if (panel.tab === "goal") { panel.tab = "overview"; panel.goalAt = true; }      // old links: the goal card is on Overview now
  if (panel.tab === "story") { panel.tab = "history"; panel.storyView = true; }   // and the story is a view of their Timeline
  const fam = s.family_id != null ? famById(s.family_id) : null;
  const sub = [s.zodiac, whereText(s), liveFor(s.guid) ? "● live from the game" : ""].filter(Boolean).join(" · ");
  const b = !s.dead && bday(s), goal = simGoals(s.guid).find(g => !g.achieved_at);
  const chips = [s.age ? `<span class="chip">${esc(s.age)}</span>` : "",
    b ? `<span class="chip" title="${b.cake ? "From their age bar. A birthday cake works now" : "From their age bar"}">${esc(b.next)} ${bdayIn(b)}</span>` : "",
    isHeir(s) ? `<span class="chip">${ic("crown")} Heir</span>` : "",
    goal ? `<button class="chip chip-btn" type="button" data-goal-jump title="Their goal: see it on their Overview">${esc(goal.title)}</button>` : ""].join("");
  $("#dHead").innerHTML = faceHtml(s) + `<div class="d-title"><h2 id="dName">${esc(fullName(s))}${s.dead ? ' <span class="tag grey">died</span>' : ""}${s.gone ? ' <span class="tag grey">left the save</span>' : ""}${expectingTag(s)}${s.no_genes ? ' <span class="tag grey" title="A baby of theirs gets all its looks from the other parent">passes on no genes</span>' : ""}</h2>`
    + (sub ? `<p>${esc(sub)}</p>` : "") + (chips ? `<div class="d-chips">${chips}</div>` : "") + `</div>`
    + `<span class="lk-bar" role="group" aria-label="Your rating of their looks">${looksButtons(s, true)}</span>` + closeBtn;
  // (279) one main button, Studio's Pose in Scene, put first by studio/web/shell.js; two quieter ones; the rest under ⋯
  const more = (attrs, label, small) => `<button type="button" class="menu-item" ${attrs}>${label}<small>${small}</small></button>`;
  $("#dActions").innerHTML = `<button class="btn small" type="button" data-act="tree" title="${esc(s.first || "Them")} in the family tree">Family tree</button>`   // (Phase 5, J17: out of the ⋯ menu)
    + (canDate(s) && !isTaken(s) ? `<button class="btn small" data-match="${s.guid}">Find a partner</button>` : "")
    + `<details class="menu sim-more"><summary class="btn small" aria-label="More for ${esc(s.first || "this Sim")}" title="More">${ic("more_horizontal")}</summary><div class="menu-panel">`
    + (fam && fam.household ? more(`data-act="family" data-id="${fam.id}"`, `${esc(fam.name)} household`, "Everyone who lives with them") : "")
    + (f3dAble(s) ? more(`data-faces3d="${s.guid}"`, "See in 3D", `${esc(s.first)}'s face, as the game saved it`) : "")
    + (!heirOffered(s) ? "" : more(`data-heir="${s.guid}" aria-pressed="${isHeir(s)}"`, isHeir(s) ? "No longer the heir" : "Mark as heir", isHeir(s) ? "They're their generation's heir now" : esc(inPlaceOf(s))))
    + `<button type="button" class="menu-item" data-lookalikes="${s.guid}">Similar faces<small>Sims with a face like ${esc(s.first)}'s, to rate them all at once</small></button>`
    + (window.Studio?.copySim && Studio.copySim(s) ? more(`data-sim-copy="${s.guid}"`, "Copy this Sim", "A new Sim in Sim maker, for you to change") : "")   // (N2)
    + `<button type="button" class="menu-item" data-sim-cc>Missing custom content<small>Hair or clothes that aren't in Downloads</small></button></div></details>`;
  setTabs([["overview", "Overview"], ["rels", "Relationships"], ["notes", "Notes", notesFor(s.guid).length], ["history", "Timeline"]]);
  const body = $("#dBody");
  if (panel.tab === "overview") {
    const career = s.career ? `${s.career}${s.level !== "" ? " · level " + s.level : ""}` : "";
    const partner = !s.dead ? partnerOf(s) : null;
    const group = (id, title, inner) => inner ? `<h3 class="sec" id="sec-${id}">${title}</h3><div class="facts">${inner}</div>` : "";
    const fold = (title, inner) => inner ? `<details class="fold"><summary>${title}</summary>${inner}</details>` : "";
    const life = group("life", "Life &amp; aims", fact("Aspiration", s.aspiration) + fact("Aspiration level", aspSaveText(s)) + fact("Secondary aspiration", s.asp2)
          + fact("Aspiration Reward Points", s.asp_points ? s.asp_points.toLocaleString() + " to spend in the Rewards catalog" : "")
          + happinessHtml(s) + fact("Benefits bought", (s.benefits || []).join(" · "), true)
          + fact("Commands", commandsText(s.commands), true) + fact("Habits", habitsText(s.habits), true)
          + fact("Traits", (s.pet_traits || []).join(", "))
          + fact("Zodiac", s.zodiac) + fact("Hobby they were born to love", s.hobby) + fact("Hobby club", s.status?.club ? `Member of the ${s.status.club} club` : "")
          + fact("Lifetime Want", s.ltw ? s.ltw + (s.ltw_points ? ` (${aspPts(s.ltw_points)} points)` : "") + (s.perm_platinum ? " · Permanent platinum" : "") : s.perm_platinum ? "Permanent platinum" : "", true)
          + hobbyHtml(s));
    const work = group("work", "Work &amp; money", fact("Career", career) + fact("Job", s.job) + perfHtml(s) + fact("Vacation days", s.dead ? "" : daysOffText(s.days_off))
          + fact("Pension", s.pension ? `${money(s.pension)} a day, paid at 2 pm` : "")
          + fact("Business perks", (s.shop?.perks || []).join(" · "), true)
          + fact("Business reward points", s.shop?.points ? `${s.shop.points} to spend on perks` : "") + fact("Family Funds", money(s.funds))
          + fact("Family friends", s.family_friends != null && s.playable && !s.dead && (s.family_friends || !["Baby", "Toddler"].includes(s.age)) ? `${s.family_friends} (careers need these for some promotions)` : "")
          + fact("Talent badges", Object.entries(s.badges || {}).sort((a, b) => BADGE_RANK[b[1]] - BADGE_RANK[a[1]] || a[0].localeCompare(b[0]))
            .map(([k, v]) => `${k} (${v.toLowerCase()})`).join(" · "), true)) + promoHtml(s);
    const love = group("love", "Love &amp; family", fact("Partner", s.partner) + fact("Attracted to", attractText(s))
          + fact("Legacy", autoValue(s.guid, "role") ? `${autoValue(s.guid, "role")} · generation ${autoValue(s.guid, "generation")}` : "")
          + fact("Life state", lifeText(s.life)) + fact("Witch title", s.witch_title ? `${fullName(s)} ${s.witch_title}` : "")
          + fact("Ran away", s.ran_away ? "Has run away from home" : "")
          + fact("Best friends for life", simNames(s.bff), true)
          + fact("Becoming best friends for life", bffSoonText(s, true), true)
          + fact("No longer best friends for life soon", bffSoonText(s, false), true)
          + fact("Sunshine", s.sunshine != null ? `${s.sunshine} (a PlantSim's sunshine meter)` : "")
          + fact("Turn-ons", (s.turn_ons || []).join(", ")) + fact("Turn-off", (s.turn_offs || []).join(", "))
          + (partner && babyLine(s, partner) ? fact(`Children with ${esc(partner.first)} (chances)`, babyLine(s, partner), true) : "")
          + fact("Genes", genesText(s), true));
    const skills = skillsHtml(s) + personalityHtml(s), wants = wantsHtml(s), hidden = hiddenHtml(s);
    const about = group("about", "Background", fact("About", s.bio, true) + iconicFact(s));
    // what's played with first; their story and what fans make of them last (owner, 28 Dec 2026)
    const jumps = [["work", "Work & money", work], ["skills", "Skills & personality", skills], ["wants", "Wants & fears", wants], ["love", "Love & family", love],
      ["life", "Life & aims", life], ["hidden", "Hidden skills", hidden], ["about", "Background", about]].filter(x => x[2]);
    const school = fact("School", s.school ? `${s.school} school` : "") + fact("School grade", s.grade ? `${s.grade}${GRADE_WORD[s.grade] ? " · " + GRADE_WORD[s.grade] : ""}` : "")
          + (s.college ? fact("College", [s.college.major ? s.college.major + " major" : "", s.college.semester ? `${YEARS[Math.ceil(s.college.semester / 2) - 1] || "College"} year, semester ${s.college.semester} of 8` : ""].filter(Boolean).join(" · "), true) : "");
    body.innerHTML = lookalikeHtml(s) + simCcHtml(s) + goalCardHtml(s) + liveHtml(s) + `<div class="facts">`
      + diedHtml(s)
      + fact("Health", statusText(s), true)
      + fact("In their inventory", (s.status?.carrying || []).join(", "), true)
      + fact("Age", simDaysText(s))
      + (elderLeft(s) != null ? fact("Age bar", `${elderLeft(s) ? `About ${daysTxt(elderLeft(s))}` : "No Sim days"} left on their elder age bar${s.age_bar ? ` of ${s.age_bar} days` : ""}`, true) : "")
      + (fam && fam.household ? fact("Last played", lastPlayedText(fam, true).replace(/^Last played /, ""), true) : "")
      + `</div>`
      + (jumps.length > 2 ? `<nav class="jump" aria-label="Sections">${jumps.map(([id, t]) => `<a href="#sec-${id}" data-jump="sec-${id}">${esc(t)}</a>`).join("")}</nav>` : "")
      + work + (skills ? `<div id="sec-skills"></div>${skills}` : "") + (wants ? `<div id="sec-wants"></div>${wants}` : "") + love + life + (hidden ? `<div id="sec-hidden"></div>${hidden}` : "")
      + fold("School &amp; college", school ? `<div class="facts">${school}</div>` : "")
      + fold("Interests", interestsHtml(s))
      + about
      + fold("Tracker info", `<div class="facts">${fact("First seen", when(s.first_seen))}${fact(s.gone ? "Last seen" : "Status", s.gone ? when(s.last_seen) : "In your latest save")}</div>`);
    wireGoal(s);
    if (s.dead) diedWhen(s);
    if (panel.goalAt) { panel.goalAt = false; requestAnimationFrame(() => $("#goalCard")?.scrollIntoView({block: "start"})); }
  } else if (panel.tab === "rels") {
    body.innerHTML = simRelsHtml(s);
  } else if (panel.tab === "notes") {
    body.innerHTML = notesHtml(s.guid, s.first || "this Sim", s.family_id);
    wireNotes(s.guid, s.family_id);
  } else {
    const story = !!panel.storyView;
    body.innerHTML = `<div class="hist-bar"><div class="seg" role="group" aria-label="How to show their Timeline">`
      + `<button type="button" class="seg-b" data-story-view="0" aria-pressed="${!story}">Everything that happened</button>`
      + `<button type="button" class="seg-b" data-story-view="1" aria-pressed="${story}">Story view</button></div></div>`
      + wholeTimeline(s.first || "this Sim") + `<div id="histBody"></div>`
      // (Part 8, P6) a plain link under the list, instead of a ⋯ menu that held only this
      + `<p class="hint hist-old">Played before the tracker? <button class="btn link small" data-old-copies type="button" title="Kept copies of your neighbourhood fill in what happened before">Add history from old saves you kept</button></p>`;
    const el = $("#histBody");
    if (story) loadStory(s, el);
    else loadHistory(s.guid, () => panel?.guid === s.guid && panel.tab === "history" && !panel.storyView, el, true);
  }
}
/* A Sim's goals at the top of Overview: progress worked out from the save, and "＋ Goal for <name>". */
function goalProgress(s, r) {
  if (!r) return null;
  if (r.kind === "career_level") {
    if (s.career !== r.career) return {text: s.career ? `Now in ${s.career}` : "Not in that career yet"};
    const lv = +s.level || 0;
    return {pct: Math.min(100, Math.round(100 * lv / r.level)), text: `Level ${lv} of ${r.level}`};
  }
  if (r.kind === "funds") {
    const f = +s.funds || 0;
    return {pct: Math.min(100, Math.round(100 * f / Math.max(1, r.amount))), text: `${money(f)} of ${money(r.amount)}`};
  }
  if (r.kind === "age") {
    const a = AGE_ORDER_JS.indexOf(s.age), b = AGE_ORDER_JS.indexOf(r.age);
    return a < 0 || b <= 0 ? null : {pct: Math.min(100, Math.round(100 * a / b)), text: `Now ${an(s.age)}`};
  }
  if (r.kind === "married") return {text: /\(/.test(s.partner || "") || !s.partner ? (s.partner ? `With ${s.partner}` : "Not with anyone yet") : `With ${s.partner}`};
  if (r.kind === "aspiration") return {text: s.aspiration ? `Now ${s.aspiration}` : ""};
  return null;
}
function goalCardHtml(s) {
  const fam = famById(s.family_id), home = !!(fam && fam.household && !s.gone && !s.dead);
  const gl = simGoals(s.guid);
  if (!home && !gl.length) return "";
  const editing = gl.find(g => g.item === panel.goalItem), open = panel.goalForm || editing;
  const row = g => {
    const p = g.achieved_at ? null : goalProgress(s, g.rule);
    return `<div class="goal-row${g.achieved_at ? " done" : ""}"><div class="goal-top"><span class="goal-t">${g.achieved_at ? "✓ " : ""}<b>${esc(g.title)}</b>`
      + `<small>${ruleSaid(g) ? "" : ` · ${esc(ruleText(g.rule))}`}${g.achieved_at ? ` · came true ${esc(when(g.achieved_at))}` : ""}</small></span>`
      + `<span class="goal-acts">${g.rule?.kind === "manual" ? `<label class="goal-tick"><input type="checkbox" data-goal-tick="${g.item}" aria-label="${esc(g.title)}: done"${g.achieved_at ? " checked" : ""}> Done</label>` : ""}<button class="btn small subtle" data-goal-edit="${g.item}">Change</button><button class="btn small subtle" data-goal-del="${g.item}">Remove</button></span></div>`
      + (p?.pct != null ? `<div class="goal-bar"><span class="bar"><i style="width:${p.pct}%"></i></span><small>${esc(p.text)}</small></div>` : p?.text ? `<small class="hint">${esc(p.text)}</small>` : "")
      + `</div>`;
  };
  const c = fam && challengeFor(fam.id);
  return `<section class="goal-card" id="goalCard" aria-labelledby="goalHead"><div class="goal-head"><h3 id="goalHead">Goals</h3>`
    + (c ? `<button class="btn link small" data-chal="${c.id}">Open the challenge</button>` : "") + `</div>`
    + (gl.length ? gl.map(row).join("") : `<p class="hint" style="margin:0">None yet. Goals are ticked off when they come true in your game.</p>`)
    + (!home ? `<p class="hint">${esc(s.first || "This Sim")} doesn't live in a household now, so no new goals: write a note instead.</p>`
      : open ? `<div class="goal-form">${goalFormHtml(s, editing)}</div>`
      : `<p style="margin:8px 0 0"><button class="btn link small" type="button" data-goal-new>＋ Goal for ${esc(s.first || "them")}</button></p>`)
    + `</section>`;
}
