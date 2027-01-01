/* ================= finding Sims (master plan, stage 7) ================= */
/* (209) Text as it's searched: small letters, accents off, one space between words. "café" and "Cafe" are the same, and
   (1624) so are "what's" and "whats", "&" and "and". */
function foldText(t) { return String(t ?? "").normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/['’‘]/g, "").replace(/&/g, "and").replace(/\s+/g, " ").trim(); }
/* A search is its words, in any order; "words in quotes" stay together. */
function searchWords(q) {
  // (9.13) one typed with an apostrophe is the start of a word: "O'M" is O'Mackey, and listed everything with "om" in it
  const marked = new Set([...String(q ?? "").replace(/[’‘]/g, "'").matchAll(/"([^"]+)"|[^\s"]+/g)].map(m => (m[1] || m[0]).trim()).filter(w => /\p{L}'/u.test(w)).map(foldText));
  return [...foldText(q).matchAll(/"([^"]+)"|[^\s"]+/g)].map(m => (m[1] || m[0]).trim()).filter(Boolean)
    .map(w => marked.has(w) ? Object.assign(new String(w), {starts: new RegExp("(^|[^\\p{L}\\p{N}])" + w.replace(/[^\p{L}\p{N}\s]/gu, "\\$&"), "u")}) : w);
}
function hitsAll(folded, words) { return words.every(w => w.starts ? w.starts.test(folded) : folded.includes(w)); }
function searchHit(text, q) { return hitsAll(foldText(text), searchWords(q)); }
/* (210, 415) Why Find anything lists a Sim whose name doesn't match: what about them has the words, those of their name
   aside. One thing with all of them if there is one, else the few that have them between them ("goth scientist"). */
function simFinds(s, words) {
  const rows = [["Job", s.job], ["Career", s.career], ["Lifetime Want", s.ltw], ...notesFor(s.guid).map(n => ["Note", n.text]), ...simGoals(s.guid).map(g => ["Goal", g.title]),
    ["Aspiration", s.aspiration], ["Hobby", s.hobby], ["Expecting", s.dead ? "" : s.expecting, "expecting pregnant pregnancy "], ["Badges", Object.keys(s.badges || {}).join(", ")], ["Turn-ons", (s.turn_ons || []).join(", ")]];
  const said = ([what, v]) => what === "Note" ? snipAt(v, words) : String(v), has = rows.filter(([, v]) => v).map(r => [r, foldText((r[2] || "") + r[1])]);
  const hit = has.find(([, t]) => hitsAll(t, words));
  if (hit) return {what: hit[0][0], text: said(hit[0])};
  const name = foldText(`${fullName(s)} ${s.household || ""}`);
  let left = words.filter(w => !name.includes(w));
  const got = [];
  for (const [r, t] of has) { const now = left.filter(w => !t.includes(w)); if (now.length < left.length) { got.push(r); left = now; } }
  return got.length && !left.length ? {what: got[0][0], text: said(got[0]) + got.slice(1).map(r => ` · ${r[0]}: ${said(r)}`).join("")} : null;
}
/* A long note cut to the part that matched. */
function snipAt(text, words) {
  const t = String(text).replace(/\s+/g, " ").trim();
  if (t.length <= 60) return t;
  const spot = w => t.toLowerCase().search(new RegExp([...w].map(c => c.replace(/[^\p{L}\p{N}\s]/u, "\\$&")).join("['’‘]?"), "u"));   // (as foldText has it: "dont" for don't)
  const at = Math.max(0, Math.max(...words.map(spot)) - 20), end = at + 60;
  return (at ? "…" : "") + t.slice(at, end).trim() + (end < t.length ? "…" : "");
}
/* (237) Two households, or two Sims, with the same name are told apart: by the lot, and by household and life stage. */
function twiceNamed(kind, list, name) {
  const m = memoFor("twice:" + kind);
  if (!m.has("set")) {
    const n = new Map();
    for (const x of list()) n.set(name(x), (n.get(name(x)) || 0) + 1);
    m.set("set", new Set([...n].filter(([, c]) => c > 1).map(([k]) => k)));
  }
  return m.get("set");
}
const famTwice = f => !!f && twiceNamed("fam", () => data.families.filter(x => x.household), x => x.name).has(f.name);
function famWhere(f) {
  const lot = f.lot ? (data.lots || []).find(l => l.id === f.lot)?.name : "Family Bin";
  const first = simsByGuid().get(f.members[0])?.first;
  // two of them in the same place (or on a lot with no name): someone who lives there says which
  return lot && !data.families.some(x => x !== f && x.household && x.name === f.name && (x.lot ? (data.lots || []).find(l => l.id === x.lot)?.name : "Family Bin") === lot) ? lot : first ? `${first}'s` : lot || "";
}
function famLabel(f) { const w = famTwice(f) && famWhere(f); return w ? `${f.name} (${w})` : f?.name || ""; }
function simWhich(s) {
  if (!twiceNamed("sim", () => data.sims.filter(x => x.first || x.last), fullName).has(fullName(s))) return "";
  return [s.household ? s.household + " household" : s.playable ? "" : "townie", s.age, s.dead ? "died" : s.gone ? "left the save" : ""].filter(Boolean).join(", ");
}
/* (233) A long list of Sims to choose from, by household, then those who've died, then townies. */
function simChoices(list, sel) {
  const homes = new Map(), dead = [], town = [], gone = [];
  for (const s of list) {
    if (s.dead) dead.push(s);
    else if (s.gone) gone.push(s);
    else if (!s.playable) town.push(s);
    else { const f = famById(s.family_id), k = f?.household ? famLabel(f) : s.household || "Others"; if (!homes.has(k)) homes.set(k, []); homes.get(k).push(s); }
  }
  const by = (a, b) => (a.last + a.first).localeCompare(b.last + b.first);
  const line = s => opt(s.guid, fullName(s) + (simWhich(s) && (s.dead || !s.playable) ? ` (${s.age})` : ""), s.guid === sel);
  const group = (t, l) => l.length ? `<optgroup label="${esc(t)}">${l.map(line).join("")}</optgroup>` : "";
  return [...homes.keys()].sort((a, b) => a.localeCompare(b)).map(k => group(k + " household", homes.get(k))).join("")
    + group("Sims who have died", dead.sort(by)) + group("Townies & other Sims", town.sort(by)) + group("Left the save", gone.sort(by));
}

/* ================= typing in the search box ================= */
/* (43) The rows of the last full table are kept, so each letter only shows the ones that match instead of building them
   all again: rows[i] is {tr, text} for a Sim, or {tr, fam: its words} for a household's heading with its Sims after it. */
let tableKept = null;
function keepRows(rows) {
  const trs = $("#grid tbody").children;
  tableKept = rows && rows.length === trs.length ? {data, rows: rows.map((r, i) => ({...r, tr: trs[i]}))} : null;
}
function renderSearch() {
  viewShow();   // (446) a search is a change to the view picked
  const kept = tableKept, words = searchWords($("#q").value), body = $("#grid tbody");
  if (!kept || kept.data !== data || !body || studioWin || pendingSave) return render();
  const out = [];
  let head = null, n = 0;
  const done = () => { if (head && n) { const el = head.tr.querySelector(".hh-n"); if (el) el.textContent = simsCount(n); } else if (head) out.splice(out.indexOf(head.tr), 1); };
  for (const r of kept.rows) {
    if (r.head) { done(); head = r; n = 0; out.push(r.tr); continue; }
    if (words.length && !hitsAll(r.text(), words)) continue;
    n++; out.push(r.tr);
  }
  done();
  if (!out.length) { render(); tableKept = kept; return; }   // nobody: the full drawing has the words for that
  body.replaceChildren(...out);
  markPlaying();
  requestAnimationFrame(() => updateEdges());
}
/* (E17) One search box. What it finds is listed under it: Sims too where a page covers the table (typing used to do
   nothing there), and only tools, settings, households and lots while the table itself shows the Sims that match. */
let qFound = [], qAt = -1;
const LITTLE = new Set("a an and at by for in is of on or the to with you your".split(" "));
const tableHasSims = () => !!$("#grid tbody .simlink[data-sim]");
function tableInView() {
  const r = $("#tablebox").getBoundingClientRect(), el = document.elementsFromPoint(r.left + 60, r.top + r.height / 2).find(x => !x.closest("#qList"));   // (1721: the list itself can lie there)
  return !!el && $("#tablebox").contains(el);
}
function qListDraw() {
  const box = $("#q"), list = $("#qList"), on = document.activeElement === box && searchWords(box.value).length > 0, seen = on && tableInView();
  const found = on ? finderItems(box.value) : [], wide = foldText(box.value).length > 2;
  // (1382: over the table, from three letters, by a tool's or setting's other words too, as Ctrl+K does; and Help's pages when nothing else has it.
  // 1431: a tool or setting only where a word starts with it: "tin", for Tina, listed Settings and all in it)
  // (1556: and never for "and", "the" or their like alone, which are in many names)
  const place = x => ["family", "lot"].includes(x.kind), little = searchWords(box.value).every(w => LITTLE.has(w));
  qFound = !seen ? found.slice(0, 10) : found.filter(x => !["sim", "about", "help"].includes(x.kind) && (place(x) ? x.rank < 3 || wide : !little && (x.rank < 2 || x.rank === 3 && wide))).slice(0, 4);
  if (seen && wide && !qFound.length && !tableHasSims()) qFound = found.filter(x => x.kind === "help").slice(0, 4);
  qAt = Math.min(qAt, qFound.length - 1);
  if (!seen && qAt < 0 && qFound.length) qAt = 0;   // (Enter opens the first; with the table there it's for the table)
  list.hidden = !on || seen && !qFound.length;
  box.setAttribute("aria-expanded", String(!list.hidden));
  if (qAt >= 0) box.setAttribute("aria-activedescendant", "qo" + qAt); else box.removeAttribute("aria-activedescendant");
  setHtml(list, list.hidden ? "" : qFound.map((x, i) => `<li role="option" id="qo${i}" class="finder-item" data-i="${i}" aria-selected="${i === qAt}"><span class="fi-label">${esc(x.label)}</span><span class="fi-where">${esc(x.where || "")}</span></li>`).join("")
    || `<li class="finder-none" role="presentation">Nothing found. Try part of a name.</li>`);
  qListPlace(seen && !list.hidden);
}
/* (1621) Over the table, it lay on Views, Who's listed and Columns, and a click on one of those opened what was found. So it goes
   beside the last of them, or under them where there isn't the width: and under the column headings too (1671: it lay on those instead).
   (1721) Beside them it hung down over the headings, and what's found in other neighbourhoods moves the headings down once it's
   there: so it's under both, wherever it doesn't fit above them, and is put there again whenever the table moves. */
let qOver = false;   // (whether it's over the table now)
function qListPlace(clear) {
  qOver = clear;
  const list = $("#qList"), wrap = $("#q").getBoundingClientRect();
  Object.assign(list.style, {left: "", top: "", width: ""});
  const btns = clear ? [...document.querySelectorAll(".tablebar .btn, .tablebar .chip-btn")].filter(b => !b.closest(".menu-panel") && b.offsetWidth).map(b => b.getBoundingClientRect()) : [];
  if (!btns.length) return;
  const r = list.getBoundingClientRect(), right = Math.max(...btns.map(b => b.right)) + 12, low = Math.max(...btns.map(b => b.bottom)) + 6;
  if (low <= r.top) return;   // (scrolled away)
  const room = Math.min(innerWidth - 16, $("#tablebox").getBoundingClientRect().right) - Math.max(right, r.left);   // (not over a side panel)
  let top = r.top;
  if (room >= 300) Object.assign(list.style, {left: Math.round(Math.max(right, r.left) - r.left) + "px", width: Math.round(Math.min(room, Math.max(wrap.width, 460))) + "px"});
  else top = low;
  const high = list.getBoundingClientRect().height;   // (narrower, its lines may wrap)
  for (const b of [$("#elsewhere"), $("#tablebox thead")].map(x => x?.getBoundingClientRect())) if (b?.height && b.top < top + high && b.bottom > top) top = b.bottom + 2;
  if (top !== r.top) list.style.top = Math.round(top - r.top + list.offsetTop) + "px";
}
{ const again = new ResizeObserver(() => { if (qOver && !$("#qList").hidden) qListPlace(true); });
  for (const x of ["#tablebox", "#elsewhere", ".tablebar"]) again.observe($(x)); }
/* (1432) The table has just been searched: what's listed over it goes by whether a Sim matches. Esc's closing it stands. */
const qListAgain = () => { if (document.activeElement === $("#q") && tableInView() && (!$("#qList").hidden || !qFound.length)) qListDraw(); };
function qGo(i) {
  const x = qFound[i], box = $("#q");
  if (!x) return;
  box.value = ""; qAt = -1; box.blur(); qListDraw(); restoreShown(); renderSearch(); searchElsewhere();
  x.run();
}
$("#q").addEventListener("input", () => { qAt = -1; qListDraw(); });
$("#q").addEventListener("focus", qListDraw);
$("#q").addEventListener("blur", qListDraw);
$("#q").addEventListener("keydown", e => {
  if (e.key === "Escape" && !$("#qList").hidden) { e.preventDefault(); e.stopPropagation(); $("#qList").hidden = true; $("#q").setAttribute("aria-expanded", "false"); return; }
  if ((e.key === "ArrowDown" || e.key === "ArrowUp") && qFound.length) {
    e.preventDefault();
    qAt = (qAt + (e.key === "ArrowDown" ? 1 : -1) + qFound.length) % qFound.length;
    qListDraw();
    const list = $("#qList"), li = $("#qo" + qAt), l = list.getBoundingClientRect(), r = li?.getBoundingClientRect();   // (1781: in a short window the mark went out of sight)
    if (r) list.scrollTop += qAt === 0 ? -list.scrollTop : r.bottom > l.bottom - 6 ? r.bottom - l.bottom + 6 : r.top < l.top + 6 ? r.top - l.top - 6 : 0;
  } else if (e.key === "Enter" && !e.isComposing) {
    if (searchTimer) searchNow();   // (1432: typed fast, the table still had everyone in it, and Enter only closed the list)
    if (qAt >= 0 && qFound[qAt]) { e.preventDefault(); qGo(qAt); }
    else if (qFound.length && !$("#qList").hidden && !tableHasSims()) { e.preventDefault(); qGo(0); }   // (1383: no Sim in the table has it, so the first thing listed)
    else if (!$("#qList").hidden) { $("#qList").hidden = true; $("#q").setAttribute("aria-expanded", "false"); }   // (the table has the Sims)
  }
});
$("#qList").addEventListener("pointerdown", e => e.preventDefault());   // (the box keeps the keyboard, so the list stays till the click)
$("#qList").addEventListener("click", e => { const li = e.target.closest("[data-i]"); if (li) qGo(+li.dataset.i); });
const simsCount = n => `${n} Sim${n === 1 ? "" : "s"}`;

/* ================= one Sim's missing custom content ================= */
/* (220) On the Sim's own page. It used to open the whole Downloads check, which didn't mention them. */
async function simCcRun(guid, again) {
  const hood = current, p = panel;
  const here = () => panel === p && current === hood ? $("#simCc .sim-cc-say") : null;
  if (!again && ccSims?.hood === hood) return;
  ccSims = null;
  try {
    const r = await withProgress("cc:" + hood, here, "Checking their hair, clothes and accessories", api(`/api/cc/${encodeURIComponent(hood)}`));
    ccSims = {hood, r};
    if (here()) keepFocus(renderPanel);
  } catch (e) { const b = here(); if (b) b.innerHTML = `<span role="alert">${esc(couldnt("check for missing custom content", e))}</span>`; }
}
function simCcHtml(s) {
  if (panel.cc !== s.guid) return "";
  const r = ccSims?.hood === current ? ccSims.r : null, m = r?.missing?.find(x => x.guid === s.guid), who = esc(s.first || "This Sim");
  const n = m?.parts?.length || 0;
  return `<section class="goal-card" id="simCc" aria-labelledby="simCcHead"><div class="goal-head"><h3 id="simCcHead">Missing custom content</h3><button class="btn link small" type="button" data-sim-cc-close>Close</button></div>`
    + `<div class="sim-cc-say" role="status">${!r ? "" : r.no_game ? `<b>The game wasn't found</b>, so the tracker can't tell what's missing.`
      : m ? `<b>${n} of ${who}'s hair, clothing or accessory parts ${n === 1 ? "isn't" : "aren't"} in your Downloads folder.</b> In game they show something else, or nothing, there. Put the missing files back in Downloads to fix it.`
      : `✓ Nothing is missing. Everything ${who} wears is in the game or your Downloads folder.`}</div>`
    + (r ? `<p style="margin:8px 0 0"><button class="btn small" type="button" data-sim-cc-again>Check again</button> <button class="btn link small" type="button" data-sims-cc-open>Everyone in ${esc(data.name)}</button></p>` : "") + `</section>`;
}
document.addEventListener("click", e => {
  const b = e.target.closest?.("[data-sim-cc], [data-sim-cc-close], [data-sim-cc-again]");
  if (!b || panel?.kind !== "sim") return;
  if ("simCcClose" in b.dataset) { panel.cc = null; renderPanel(); return $("#dName")?.focus(); }
  if ("simCc" in b.dataset) { panel.cc = panel.guid; panel.tab = "overview"; renderPanel(); $("#dBody").scrollTop = 0; }
  simCcRun(panel.guid, "simCcAgain" in b.dataset);
});

/* ================= a Sim who has died ================= */
/* (218) How they died (when their grave says so) and when the tracker saw it, or the game day they remember. */
function diedHtml(s) {
  if (!s.dead) return "";
  const how = upFirst([s.death, s.age ? "as " + aAge(s.age) : ""].filter(Boolean).join(", ")) || "Yes";
  return `<div class="fact wide" id="diedFact"><b>Died</b><span>${esc(how)}<i id="diedWhen"></i></span></div>`;
}
async function diedWhen(s) {
  const hood = current, p = panel;
  let text = "";
  try {
    const {changes} = await api(`/api/hood/${encodeURIComponent(hood)}/history?subject=${encodeURIComponent(s.guid)}&limit=600&past=1`);
    const seen = changes.find(c => c.field === "dead" && c.new === "Yes"), past = changes.find(c => c.source === "past" && /^\*?Died$/.test(c.old || ""));
    text = seen ? ` · ${seen.source === "copy" ? "by" : "seen"} ${when(seen.stamp)}` : past?.day ? ` · on day ${past.day} of the neighbourhood, before the tracker` : " · before the tracker started";
  } catch { /* how they died still shows */ }
  if (panel === p && current === hood && $("#diedWhen")) $("#diedWhen").textContent = text;
}

/* ================= a Timeline's own lines ================= */
/* (213) Your own notes, goals and ratings aren't things that happened to a Sim: they're folded under their Timeline. */
const OWN_LINES = new Set(["note_added", "note_edited", "note_deleted", "custom_ltw", "looks"]);
const ownLine = c => c.source === "you" && OWN_LINES.has(c.field);
function ownLinesHtml(changes) {
  const own = changes.filter(ownLine);
  return own.length ? `<details class="fold feed-own"><summary>Your notes, goals and ratings · ${own.length}</summary><ul class="feed">${own.map(c => feedRow(c, false, simsByGuid(), false)).join("")}</ul></details>` : "";
}
/* (234) What a line of the Timeline says, for its search box. */
const feedWords = new WeakMap();
function feedHit(c, words) {
  if (!words.length) return true;
  let t = feedWords.get(c);
  if (t === undefined) feedWords.set(c, t = foldText(`${subjectName(c.subject)} ${describe(c).replace(/<[^>]*>/g, " ")}`));
  return hitsAll(t, words);
}
/* What a memory from before the tracker is about, as the Timeline's filters have it. */
function pastKind(c) {
  return /Marriage|Break Up|Engage/.test(c.old || "") ? "love" : /Move (In|Out)/.test(c.old || "") ? "fam" : "life";
}

/* ================= a household row's menu ================= */
/* (221) Right-click a household's row, as a Sim's. */
function openFamMenu(id, x, y) {
  const f = famById(id);
  if (!f) return;
  closeHoodMenu(); closeMenus();
  const m = $("#rowMenu"), item = (attrs, icon, label) => `<button type="button" role="menuitem" ${attrs}><span aria-hidden="true">${icon}</span><span>${label}</span></button>`;
  m.setAttribute("aria-label", `For the ${f.name} household`);
  m.innerHTML = `<div class="ctx-head"><div><b>${esc(famLabel(f))}</b><small>${esc([simsCount(f.members.filter(g => { const s = simsByGuid().get(g); return s && !s.dead && !s.gone; }).length), money(f.funds)].join(" · "))}</small></div></div>`
    + item(`data-rm="family" data-id="${id}"`, "", "Open the household") + item(`data-rm="famnote" data-id="${id}"`, "＋", "Add note")
    + (f.household && f.lot ? item(`data-rm="rot" data-id="${id}"`, "", "Show in Rotation") : "")
    + (f.household ? item(`data-rm="stats" data-id="${id}"`, "", "Their Stats") : "");
  showRowMenu(m, "family:" + id, x, y);
}
