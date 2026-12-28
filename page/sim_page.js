/* ================= family tree ================= */
let treeFocus = null, treeHistory = [];
const uniq = a => [...new Set(a)];
function openTree(guid, push = true) {
  if (!data || !simsByGuid().get(guid)) return;
  if (push && treeFocus && treeFocus !== guid) treeHistory.push(treeFocus);
  if (!$("#treeview").classList.contains("show")) navRemember("tree");
  treeFocus = guid;
  closeMap(); closeCc();
  const opening = !$("#treeview").classList.contains("show");
  if (opening) treeReturn = document.activeElement;
  $("#treeview").classList.add("show");
  renderTree();
  if (!panel && (opening || document.activeElement === document.body)) $("#treeClose").focus();   // (1672: and the card pressed is gone when it's their tree now)
}
let treeReturn = null;
function closeTree() {
  const was = $("#treeview").classList.contains("show");
  $("#treeview").classList.remove("show"); hideHover(); treeFocus = null; treeHistory = []; navTidy();
  if (was && treeReturn?.isConnected && !panel) treeReturn.focus();
  treeReturn = null;
}
function relatives(s, sims) {
  const t = {parents: [], spouses: [], siblings: [], children: [], ...s.tree};   // a Sim may have only some of the lists
  const get = g => sims.get(g);
  const parents = t.parents.map(get).filter(Boolean);
  const sibs = uniq(t.siblings.concat(...parents.map(p => p.tree?.children || [])).filter(g => g !== s.guid)).map(get).filter(Boolean);
  return {parents, children: t.children.map(get).filter(Boolean), siblings: sibs, spouses: t.spouses.map(get).filter(Boolean)};
}
const gw = (s, m, f, n) => s.gender === "Female" ? f : s.gender === "Male" ? m : n;
function nodeHtml(s, rel, focus) {
  const faces = $("#treeFaces").checked;
  const sub = [s.age, s.dead ? "died" : s.gone ? "left the save" : s.household].filter(Boolean).join(" · ");
  return `<div class="node ${esc(s.gender || "")}${faces ? "" : " nofaces"}${focus ? " focus" : ""}${s.dead ? " dead" : ""}${s.gone ? " gone" : ""}" data-node="${s.guid}" role="group" aria-label="${esc(fullName(s))}${rel ? ", " + esc(rel) : ""}">`
    + (faces ? faceHtml(s) : "") + `<span class="txt">${rel ? `<span class="rel">${esc(rel)}</span>` : ""}`
    // (8.37, interface item 38) the name is the button and the card a group: a card that was a button with buttons
    // inside left screen readers unable to reach them
    + `<button type="button" class="nm" data-node-open="${s.guid}" title="Open ${esc(fullName(s))}'s page">${esc(fullName(s))}</button><span class="sub">${esc(sub)}</span></span>`
    + (focus ? "" : `<button type="button" class="center" title="Show ${esc(s.first)}'s family tree" aria-label="Show ${esc(fullName(s))}'s family tree" data-center="${s.guid}">⤢</button>`)
    + `<button type="button" class="node-more" data-node-more="${s.guid}" title="More" aria-label="More for ${esc(fullName(s))}" aria-haspopup="menu">⋯</button>`
    + (isHeir(s) ? `<span class="crown" title="Heir">👑</span>` : "")
    + `</div>`;
}
function renderTree() {
  const sims = simsByGuid(), s = sims.get(treeFocus);
  if (!s) return closeTree();
  const r = relatives(s, sims);
  $("#treeTitle").textContent = `${fullName(s)}'s family`;
  $("#treeBack").hidden = !treeHistory.length;
  const before = sims.get(treeHistory.at(-1));   // (8.35) named by whose tree, so it isn't a second "Back" beside ← Back
  if (before) $("#treeBack").textContent = `‹ ${before.first || fullName(before)}'s tree`;
  const gen = (label, inner) => `<div class="gen"><p class="gen-label">${label}</p><div class="gen-row">${inner}</div></div>`;
  const none = t => `<span class="none-yet">${t}</span>`;
  const gp = r.parents.map(p => { const pp = relatives(p, sims).parents;
    return pp.length ? `<div class="cluster"><span class="of">${esc(p.first)}'s parents</span>${pp.map(x => nodeHtml(x, gw(x, "Grandfather", "Grandmother", "Grandparent"))).join("")}</div>` : ""; }).join("");
  const gc = r.children.map(c => { const cc = relatives(c, sims).children;
    return cc.length ? `<div class="cluster"><span class="of">${esc(c.first)}'s children</span>${cc.map(x => nodeHtml(x, gw(x, "Grandson", "Granddaughter", "Grandchild"))).join("")}</div>` : ""; }).join("");
  let html = gp ? gen("Grandparents", gp) : "";
  html += gen("Parents", r.parents.length ? r.parents.map(p => nodeHtml(p, gw(p, "Father", "Mother", "Parent"))).join("") : none("No parents recorded in the game"));
  const midLabel = [r.spouses.length ? "Spouse" : "", r.siblings.length ? "Siblings" : ""].filter(Boolean).join(" & ");
  html += gen(midLabel, nodeHtml(s, "", true) + r.spouses.map(x => nodeHtml(x, gw(x, "Husband", "Wife", "Spouse"))).join("")
    + r.siblings.map(x => nodeHtml(x, gw(x, "Brother", "Sister", "Sibling"))).join(""));
  html += gen("Children", r.children.length ? r.children.map(c => nodeHtml(c, gw(c, "Son", "Daughter", "Child"))).join("") : none("No children yet"));
  if (gc) html += gen("Grandchildren", gc);
  $("#tree").innerHTML = html;
  const all = data.sims.filter(x => x.first || x.last);
  $("#treePick").innerHTML = simChoices(all, s.guid);
  simFinder($("#treePick"));
}
function hoverHtml(s) {
  const n = notesFor(s.guid).length;
  const rows = [["Life stage", s.age], ["Birthday", bday(s) ? `${an(bday(s).next)} ${bdayIn(bday(s))}` : ""], ["Household", s.household], ["Aspiration", s.aspiration], ["Secondary aspiration", s.asp2], ["Lifetime Want", s.ltw],
    ["Job", s.job ? `${s.job}${s.career ? ` (${s.career}${s.level !== "" ? " " + s.level : ""})` : ""}` : ""], ["Hobby", s.hobby],
    ["Partner", s.partner], ["Role", autoValue(s.guid, "role")], ["Generation", autoValue(s.guid, "generation")], ["Notes", n ? `${n} note${n > 1 ? "s" : ""}` : ""],
    ["Status", s.dead ? (s.death ? "Died " + s.death : "Died") : s.gone ? "Left the save" : ""]].filter(([, v]) => v);
  return faceHtml(s) + `<h4>${esc(fullName(s))}</h4><dl>${rows.map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("")}</dl>`
    + `<div class="tip">Click for details · click the face for life stages · ⤢ for their tree</div>`;
}
function showHover(el, guid, keys) {
  const s = simsByGuid().get(guid);
  if (!s) return;
  const hc = $("#hovercard");
  hc.innerHTML = hoverHtml(s); hc.classList.add("show");
  if (keys) hc.querySelector(".tip")?.replaceChildren("Enter for details · ⋯ for more");
  const b = el.getBoundingClientRect(), w = hc.offsetWidth, h = hc.offsetHeight;
  let x = b.right + 10, y = b.top;
  if (x + w > innerWidth - 8) x = b.left - w - 10;
  if (x < 8) { x = Math.min(innerWidth - w - 8, Math.max(8, b.left)); y = b.bottom + 8; }
  if (y + h > innerHeight - 8) y = Math.max(8, innerHeight - h - 8);
  hc.style.left = x + "px"; hc.style.top = y + "px";
}
function hideHover() { $("#hovercard").classList.remove("show"); }
const treeEl = $("#tree");
treeEl.addEventListener("mouseover", e => { const n = e.target.closest("[data-node]"); if (n) showHover(n, n.dataset.node); });
treeEl.addEventListener("mouseout", e => { const n = e.target.closest("[data-node]"); if (n && !n.contains(e.relatedTarget)) hideHover(); });
treeEl.addEventListener("focusin", e => { const n = e.target.closest("[data-node]"); if (n && e.target.matches(".nm")) showHover(n, n.dataset.node, true); });
treeEl.addEventListener("focusout", hideHover);
// the card under the pointer moves away on scroll, zoom (Ctrl + wheel) or resize: its hover card goes too
treeEl.addEventListener("scroll", () => { hideHover(); nodeMenuClose(); }, {passive: true});
treeEl.addEventListener("wheel", hideHover, {passive: true});
addEventListener("resize", () => { hideHover(); nodeMenuClose(); });
/* A card's ⋯: Open · Centre on them · Life stages · Heir. */
function nodeMenuClose() { $("#nodeMenu")?.remove(); }
function nodeMenuOpen(btn, guid) {
  nodeMenuClose(); hideHover();
  const s = simsByGuid().get(guid);
  if (!s) return;
  const m = document.createElement("div");
  m.id = "nodeMenu"; m.className = "menu-panel node-menu"; m.setAttribute("role", "menu"); m.dataset.for = guid;
  m.innerHTML = `<button type="button" class="menu-item" role="menuitem" data-node-open="${s.guid}">Open<small>${esc(fullName(s))}'s page</small></button>`
    + (s.guid === treeFocus ? "" : `<button type="button" class="menu-item" role="menuitem" data-center="${s.guid}">Centre on ${esc(s.first)}<small>Their own family tree</small></button>`)
    + ((data.face_stages?.[s.guid] || []).length ? `<button type="button" class="menu-item" role="menuitem" data-faces="${s.guid}">Life stages<small>${esc(s.first)} at every life stage</small></button>` : "")
    + (!heirOffered(s) ? "" : `<button type="button" class="menu-item" role="menuitem" data-heir="${s.guid}">${isHeir(s) ? "No longer the heir" : "Mark as heir"}<small>${isHeir(s) ? "Unmark them as their generation's heir" : esc(inPlaceOf(s))}</small></button>`);
  treeEl.appendChild(m);
  const b = btn.getBoundingClientRect(), w = m.offsetWidth, h = m.offsetHeight;
  m.style.left = Math.max(8, Math.min(innerWidth - w - 8, b.right - w)) + "px";
  m.style.top = (b.bottom + h + 8 > innerHeight ? Math.max(8, b.top - h - 4) : b.bottom + 4) + "px";
  m.querySelector(".menu-item")?.focus();
  m.from = btn;
  m.addEventListener("keydown", e => {   // (8.35) up and down go through the menu (Escape is frame.js's: nodeMenuEscape)
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    const items = [...m.querySelectorAll(".menu-item")], i = items.indexOf(document.activeElement);
    e.preventDefault(); items[(i + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]?.focus();
  });
}
/* (8.35) Escape in a card's ⋯ menu closes the menu only, and the keyboard goes back to its ⋯ (not the whole tree). */
function nodeMenuEscape() {
  const m = $("#nodeMenu");
  if (!m) return false;
  const b = m.from?.isConnected ? m.from : treeEl.querySelector(`[data-node-more="${m.dataset.for}"]`);
  nodeMenuClose(); b?.focus();
  return true;
}
document.addEventListener("click", e => { if ($("#nodeMenu") && !e.target.closest("#nodeMenu, [data-node-more]")) nodeMenuClose(); });
function treeActivate(e) {
  const nm = e.target.closest("[data-node-more]");
  if (nm) { e.stopPropagation(); const was = $("#nodeMenu")?.dataset.for === nm.dataset.nodeMore; nodeMenuClose(); if (!was) nodeMenuOpen(nm, nm.dataset.nodeMore); return; }
  const fc = e.target.closest("#nodeMenu [data-faces]");   // from the keyboard (a click is caught by the faces handler)
  if (fc) { nodeMenuClose(); return openStages(fc.dataset.faces); }
  const no = e.target.closest("[data-node-open]");
  if (no) { nodeMenuClose(); return openPanel({kind: "sim", guid: no.dataset.nodeOpen, tab: "overview"}); }
  if (e.target.closest("#nodeMenu")) nodeMenuClose();
  const h = e.target.closest("[data-heir]");
  if (h) {
    e.stopPropagation(); hideHover();
    const from = h.closest("#nodeMenu") && h.dataset.heir;   // (1554: the keyboard goes back to the card's ⋯, as the tree's drawn again)
    return setHeir(h.dataset.heir, !isHeir(simsByGuid().get(h.dataset.heir))).then(() => {
      if (from && [null, document.body].includes(document.activeElement)) treeEl.querySelector(`[data-node-more="${from}"]`)?.focus();
    });
  }
  const c = e.target.closest("[data-center]");
  if (c) { e.stopPropagation(); hideHover(); return openTree(c.dataset.center); }
  const n = e.target.closest("[data-node]");
  if (n) { hideHover(); openPanel({kind: "sim", guid: n.dataset.node, tab: "overview"}); }
}
treeEl.addEventListener("click", treeActivate);
treeEl.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); treeActivate(e); } });
$("#treePick").onchange = e => openTree(e.target.value);
$("#treeBack").onclick = () => { if (treeHistory.length) openTree(treeHistory.pop(), false); };
$("#treeClose").onclick = closeTree;
$("#treeFaces").checked = store.get("treeFaces", true);
$("#treeFaces").onchange = e => { store.set("treeFaces", e.target.checked); renderTree(); };
$("#treeBtn").onclick = async () => {
  if (!hasData()) return;
  const near = lookSim(() => true);   // (8.38: read before what's open closes)
  if (panel && panelDirty && !await leaveTyping()) return;   // (8.35) a half-typed note isn't lost without asking
  if (panel) { if (!$("#treeview").classList.contains("show")) navRemember("tree"); closePanel(true); }   // (8.35) from the side bar, as the map
  // and Stats do: an open window would cover the tree. Back still returns to it.
  if (near) return openTree(near);
  if (lastSimGuid && simsByGuid().get(lastSimGuid)) return openTree(lastSimGuid);   // the last Sim you looked at
  const first = famById(rot().up_next) || data.families.find(f => f.household && f.members.length);
  const start = first?.members.find(g => !simsByGuid().get(g)?.dead) || data.sims[0]?.guid;
  if (start) openTree(start);
  else toast("No Sims yet. Save in the game and their families appear here.");   // (8.35) not a button that does nothing
};

/* ================= skills, personality, promotions, wants ================= */
function ago(t) {
  const d = Math.floor((Date.now() / 1000 - t) / 86400);
  return d <= 0 ? "today" : d === 1 ? "yesterday" : d < 60 ? `${d} days ago` : `on ${new Date(t * 1000).toLocaleDateString()}`;
}
const careerInfo = s => (s.career_id && OPTS?.career_reqs?.[s.career_id]) || null;
function nextReq(s) {
  const c = careerInfo(s);
  if (!c || s.job === "Retired" || s.dead) return null;
  const lvl = +s.level || 0;
  if (lvl >= c.levels) return {top: true, c};
  const next = lvl + 1, req = {};
  for (const [k, list] of Object.entries(c.req)) if (list[next]) req[k] = k === "friends" ? list[next] : list[next] / 100;
  return {top: false, c, next, title: c.titles[next - 1] || "", req};
}
function famFriends(f) {
  if (!f) return 0;
  const members = new Set(f.members), friends = new Set(), sims = simsByGuid();
  for (const [a, b, , , flags] of data.rels || [])
    if (members.has(a) && !members.has(b) && flags & (REL.friend | REL.best) && !sims.get(b)?.dead) friends.add(b);
  return friends.size;
}
function promoHtml(s) {
  const n = nextReq(s);
  if (!n) return "";
  if (n.top) return `<h3 class="sec">Top of their career</h3><div class="promo"><b>Top of the ${esc(s.career)} career.</b> Nothing more to reach here.</div>`;
  const fam = s.family_id != null ? famById(s.family_id) : null;
  const rows = Object.entries(n.req).map(([k, need]) => {
    const have = k === "friends" ? famFriends(fam) : skillPts(s.skills?.[k]);
    const label = k === "friends" ? "Family friends" : SKILLS.find(x => x[0] === k)?.[1] + " skill";
    return {ok: have >= need, html: `${esc(label)}: <b>${have}</b> of ${need}`};
  });
  const missing = rows.filter(r => !r.ok);
  const said = n.c.texts?.[n.next - 2];   // pets: the game's text for this level names the command the next one needs
  if (n.c.texts) return `<h3 class="sec">Next promotion</h3><div class="promo">`
    + `<div>To become <b>${esc(n.title || "level " + n.next)}</b> (level ${n.next}):</div>`
    + (said ? `<p class="hint">The game says: ${esc(said)}</p>` : "")
    + `<div class="hint" style="margin-top:6px">Pets are promoted for the commands they're taught, along with job performance.</div></div>`;
  return `<h3 class="sec">Next promotion</h3><div class="promo">`
    + `<div>To become <b>${esc(n.title || "level " + n.next)}</b> (level ${n.next}):</div>`
    + (rows.length ? `<ul>${rows.map(r => `<li>${r.ok ? '<span class="ok">✓</span> ' : ""}${r.html}</li>`).join("")}</ul>` : "")
    + `<div class="hint" style="margin-top:6px">${missing.length ? `Still needs ${missing.length} thing${missing.length > 1 ? "s" : ""} above.` : `<span class="ok">✓ Has everything needed.</span>`} A promotion is possible once job performance is above 15 and certain from 45.</div></div>`;
}
/* Everything worth knowing before you play the household that's up next. */
function planItems(f) {
  const sims = simsByGuid(), out = [];
  for (const s of f.members.map(g => sims.get(g)).filter(s => s && !s.dead && !s.gone)) {
    const bits = [];
    const b = bday(s), e = elderLeft(s);
    if (s.expecting) bits.push(`expecting ${s.expecting}`);
    if (b && b.days <= 3) bits.push(b.days ? `grows up in ${b.days} day${b.days === 1 ? "" : "s"}` : "grows up once awake");
    if (e != null && e <= 3) bits.push(e ? `about ${daysTxt(e)} left as an elder` : "no Sim days left as an elder");
    const n = nextReq(s);
    if (n && !n.top) {
      const miss = Object.entries(n.req).filter(([k, need]) => (k === "friends" ? famFriends(f) : skillPts(s.skills?.[k])) < need)
        .map(([k, need]) => k === "friends" ? `${need} family friends` : `${SKILLS.find(x => x[0] === k)?.[1]} ${need}`);
      bits.push(miss.length ? `promotion needs ${miss.join(", ")}` : "ready for a promotion");
    }
    const g = simGoals(s.guid).find(x => !x.achieved_at);
    if (g) bits.push(`goal: ${g.title}`);
    if (s.grade && /[DF]/.test(s.grade)) bits.push(`school grade ${s.grade}`);
    if (s.wants?.length) bits.push(`wants: ${countedList(s.wants, 2)}`);
    if (bits.length) out.push([fullName(s), bits]);
  }
  return out;
}
function sessionPlanHtml(f) {
  const items = planItems(f);
  return `<div class="promo plan" style="margin-bottom:14px"><b>Their next turn</b>`
    + (items.length ? `<ul>${items.map(([n, b]) => `<li><b>${esc(n)}</b>: ${esc(b.join(" · "))}</li>`).join("")}</ul>`
      : `<p class="hint" style="margin:4px 0">Nothing urgent for the ${esc(f.name)} household: no birthdays due, promotions or goals close.</p>`)
    + `<button class="btn small" data-plan-save="${f.id}" type="button">Save as picture</button></div>`;
}
function planSave(f) {
  const items = planItems(f), W = 860, pad = 24, lines = [];
  const c0 = document.createElement("canvas").getContext("2d");
  c0.font = "15px Segoe UI, system-ui, sans-serif";
  const wrap = text => { const words = text.split(" "), out = []; let l = "";
    for (const w of words) { if (c0.measureText(l + " " + w).width > W - pad * 3 && l) { out.push(l); l = w; } else l = l ? l + " " + w : w; }
    if (l) out.push(l); return out; };
  items.forEach(([n, b]) => { lines.push(["b", n]); b.forEach(x => wrap(x).forEach((l, i) => lines.push(["", (i ? "    " : "• ") + l]))); });
  const cv = document.createElement("canvas"), c = cv.getContext("2d");
  cv.width = W; cv.height = 90 + Math.max(1, lines.length) * 24 + pad;
  c.fillStyle = "#ffffff"; c.fillRect(0, 0, cv.width, cv.height);
  c.fillStyle = "#1c2620"; c.font = "700 24px Segoe UI, system-ui, sans-serif"; c.fillText(`Next turn: the ${f.name} household`, pad, 42);
  c.font = "14px Segoe UI, system-ui, sans-serif"; c.fillStyle = "#56645b"; c.fillText(`${data.name} · ${new Date().toLocaleDateString()}`, pad, 66);
  let y = 100;
  if (!lines.length) { c.fillStyle = "#1c2620"; c.fillText("Nothing urgent: no birthdays due, promotions or goals close.", pad, y); }
  for (const [kind, text] of lines) { c.fillStyle = "#1c2620"; c.font = (kind ? "600 " : "") + "15px Segoe UI, system-ui, sans-serif"; c.fillText(text, pad + (kind ? 0 : 12), y); y += 24; }
  cv.toBlob(blob => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `Next turn ${f.name}.png`.replace(/[^\p{L}\p{N} .'-]/gu, "");
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    toast("Saved to Windows' Downloads folder");
  });
}
function familyPromoHtml(f) {
  const sims = simsByGuid();
  const items = f.members.map(g => sims.get(g)).filter(s => s && !s.dead && nextReq(s) && !nextReq(s).top).map(s => {
    const n = nextReq(s);
    const miss = Object.entries(n.req).filter(([k, need]) => (k === "friends" ? famFriends(f) : skillPts(s.skills?.[k])) < need)
      .map(([k, need]) => k === "friends" ? `${need} family friends` : `${SKILLS.find(x => x[0] === k)?.[1]} ${need}`);
    return `<li><b>${esc(s.first)}</b> → ${esc(n.title || "level " + n.next)}: ${miss.length ? "needs " + esc(miss.join(", ")) : '<span class="ok">ready ✓</span>'}</li>`;
  });
  return items.length ? `<div class="promo" style="margin-bottom:14px"><b>Next promotions</b><ul>${items.join("")}</ul></div>` : "";
}
function skillsHtml(s) {
  if (!s.skills) return "";
  const n = nextReq(s);
  const rows = SKILLS.map(([k, label]) => {
    const v = s.skills[k] || 0, need = n && !n.top ? n.req[k] : null;
    return `<span class="lbl">${label}</span><span class="bar" title="${esc(v)} of 10${need ? ` · next promotion needs ${need}` : ""}"><i style="width:${Math.min(100, v * 10)}%"></i>`
      + (need ? `<b style="left:calc(${need * 10}% - 1px)"></b>` : "") + `</span><span class="val">${skillPts(v)}${v >= 10 ? " ★" : ""}</span>`;
  }).join("");
  const total = SKILLS.reduce((a, [k]) => a + skillPts(s.skills[k]), 0);
  return `<h3 class="sec">Skills <span style="text-transform:none;letter-spacing:0;font-weight:400">· ${total} points in total</span></h3><div class="bars">${rows}</div>`
    + (n && !n.top && Object.keys(n.req).some(k => k !== "friends") ? `<p class="hint">Orange marks show what the next promotion needs.</p>` : "");
}
function personalityHtml(s) {
  const p = s.personality;
  if (!p || !Object.values(p).some(Boolean)) return "";
  return `<h3 class="sec">Personality</h3><div class="pers">` + TRAITS.map(([k, hi, lo]) => {
    const v = p[k] ?? 0;
    return `<span class="l${v <= 4 ? " on" : ""}">${lo}</span><span class="dots" title="${hi}: ${v} of 10">${[...Array(10)].map((_, i) => `<span class="${i < v ? "f" : ""}"></span>`).join("")}</span><span class="r${v >= 6 ? " on" : ""}">${hi} <b>${v}</b></span>`;
  }).join("") + `</div>` + bornPersonalityHtml(s);
}
/* The "genetic" personality the game stores for each Sim (it doesn't pass it on: babies roll their own). Shown only
   when it differs from today's. The Baby planner uses the parents' for its personality suggestion. */
function bornPersonalityHtml(s) {
  const b = s.born_personality, p = s.personality;
  if (!b || !p || TRAITS.every(([k]) => (b[k] ?? 0) === (p[k] ?? 0))) return "";
  return `<p class="hint">Born with: ${TRAITS.map(([k, hi]) => `${hi} ${b[k] ?? 0}`).join(" · ")} (it has changed since, in Create-a-Sim or with a Re-Nu-You potion).</p>`;
}
/* Illness from the Sim's inventory (a disease token), and immunity after getting better. */
function statusText(s) {
  const st = s.status || {};
  return st.ill ? "Has an illness"
    : st.immune ? "Got over an illness recently, and can't catch it again for now" : "";
}
/* Interests (what a Sim likes to talk about), as the game's 10-step bars: strongest first. */
const INTERESTS = ["Politics", "Money", "Environment", "Crime", "Entertainment", "Culture", "Food", "Health", "Fashion",
  "Sports", "Paranormal", "Travel", "Work", "Weather", "Animals", "School", "Toys", "Sci-Fi"];
function interestsHtml(s) {
  if (!s.interests?.some(v => v > 0)) return "";
  const list = INTERESTS.map((k, i) => [k, s.interests[i] || 0]).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const bar = v => `<span class="hobby-bar" aria-hidden="true">${Array.from({length: 10}, (_, i) => `<i class="${i < Math.round(v) ? "on" : ""}"></i>`).join("")}</span>`;
  return `<h3 class="sec">Interests</h3><p class="hint" style="margin-top:0">What ${esc(s.first || "this Sim")} likes to talk about. Chatting about a topic both Sims like goes down better.</p>`
    + `<div class="interest-grid">` + list.map(([k, v]) => `<span title="${k}: ${Math.round(v)} of 10">${k}</span>${bar(v)}`).join("") + `</div>`;
}
/* Topics two Sims both like (7 or more out of 10). */
function sharedInterests(a, b) {
  if (!a.interests || !b.interests) return [];
  return INTERESTS.filter((k, i) => a.interests[i] >= 7 && b.interests[i] >= 7);
}
function attractText(s) {
  if (!["Teen", "Young Adult", "Adult", "Elder"].includes(s.age) || s.attracted_to == null) return "";
  if (!s.attracted_to && (s.dead || s.gone)) return "";   // (218) it never will be now
  return s.attracted_to || "Not settled yet (the game decides as they flirt and date)";
}
/* Does a likes b by the game's attraction scores? null when it isn't settled. */
function likesGender(a, b) {
  if (!a.attracted_to) return null;
  return a.attracted_to === "Men and women" || a.attracted_to === (b.gender === "Female" ? "Women" : "Men");
}
const GRADE_WORD = {"A+": "top of the class", A: "excellent", B: "good", C: "average", D: "struggling", F: "failing"};
const YEARS = ["Freshman", "Sophomore", "Junior", "Senior"];
/* The game's own rules (JobDataGlobals "Get Paid"): promoted when performance > 15 + rand(30), so possible above 15 and
   certain from 45 once the skills and family friends are there; demoted below -30 - rand(30); fired at -60 or lower. */
const perfWord = v => v >= 45 ? "Doing great" : v > 15 ? "Doing well" : v >= -30 ? "About average" : v > -60 ? "At risk of demotion" : "At risk of being fired";
function perfHtml(s) {
  if (s.performance == null || !s.career) return "";
  const v = s.performance, pct = Math.round((v + 100) / 2);
  const word = perfWord(v).toLowerCase() + (v >= 45 ? ", due a promotion" : v > 15 ? ", may be promoted" : "");
  return `<div class="fact"><b>Job performance</b><span title="${String(v).replace("-", "−")}, from −100 to 100; half their mood is added each shift"><span class="perf-bar"><i style="width:${pct}%"></i></span> ${word}</span></div>`;
}
/* Lifetime happiness (Free Time): the game's Lifetime Aspiration Meter, 0 to 30,000, and the Aspiration Benefit Points
   it has unlocked. benefit_next is [happiness needed, benefit points then], from sims2data.next_benefit. */
const aspPts = n => (n < 0 ? "−" : "") + Math.abs(n).toLocaleString();
function happinessHtml(s) {
  if (!s.happiness) return "";
  const h = s.happiness, pct = Math.round(h / 300), bp = s.benefit_points || 0, nx = s.benefit_next;
  const more = nx ? nx[1] - bp : 0;
  const next = nx ? `${more === 1 ? "the next" : more + " more"} at ${nx[0].toLocaleString()} (${(nx[0] - h).toLocaleString()} to go)` : "all 16 unlocked";
  return `<div class="fact"><b>Lifetime happiness</b><span title="The game's Lifetime Aspiration Meter, from 0 to 30,000"><span class="perf-bar happy-bar"><i style="width:${pct}%"></i></span> ${h.toLocaleString()} of 30,000</span></div>`
    + fact("Aspiration Benefit Points", `${bp}${s.benefits_spent ? ` (${s.benefits_spent} spent)` : ""} · ${next}`);
}
/* (18 Dec 2026, research r81-r87) Readings from the game's own scripts, each sent by the reader only once its switch
   in sims2data.SAVE_READINGS is on: paid days off (hundredths of a day), pension, pets' commands, best friends for
   life, business perks. */
// Vacation days as the game's career panel shows them: whole days, rounded down (18 Dec sitting: 15 hundredths showed
// "Vacation Days: 0").
const daysOffText = v => v ? String(Math.floor(v / 100)) : "";
const PET_COMMANDS = ["Come Here", "Play Dead", "Roll Over", "Shake", "Speak", "Stand Up", "Stay", "Use Toilet"];
function commandsText(c) {   // (as Live says it: learned at 1,000 on the game's scale, learning above 0)
  const all = PET_COMMANDS.filter(k => c && k in c), done = all.filter(k => c[k] >= 1000);
  const going = all.filter(k => c[k] > 0 && c[k] < 1000).map(k => `${k} ${Math.round(c[k] / 10)}%`);
  return [done.length ? "Knows: " + done.join(", ") : "", going.length ? "Learning: " + going.join(", ") : ""].filter(Boolean).join(" · ");
}
// (pet habits, r92: each a good and a bad habit on one scale; learned at 1,000 either way, as the game shows it)
const PET_HABITS = {"Housebroken": "Yardbroken", "Calm": "Disruptive", "Stays Off Furniture": "Goes On",
  "Eat Pet Food": "Eat Sim Food", "Stays Off Beds": "Goes On Beds", "Clean": "Filthy", "Playful": "Hostile",
  "Respectful": "Destructive"};
function habitsText(h) {
  const all = Object.keys(PET_HABITS).filter(k => h && k in h), name = k => h[k] > 0 ? k : PET_HABITS[k];
  const done = all.filter(k => Math.abs(h[k]) >= 1000).map(name);
  const going = all.filter(k => h[k] && Math.abs(h[k]) < 1000).map(k => `${name(k)} ${Math.round(Math.abs(h[k]) / 10)}%`);
  return [done.length ? "Has learned: " + done.join(", ") : "", going.length ? "Leaning to: " + going.join(", ") : ""].filter(Boolean).join(" · ");
}
const simNames = gs => (gs || []).map(simOf).filter(Boolean).map(fullName).join(", ");
const bffSoonText = (s, adding) => (s.bff_soon || []).filter(x => !!x[2] === adding && simOf(x[0]))
  .map(([g, h]) => `${fullName(simOf(g))}, after about ${h} more Sim hour${h === 1 ? "" : "s"} on a lot together`).join(" · ");
function wantsHtml(s) {
  if (!s.wants?.length && !s.fears?.length) return "";
  const chip = (w, i, fear) => {
    const p = (fear ? s.fear_points : s.want_points)?.[i];
    return `<span class="chip2${fear ? " fear" : ""}">${esc(w)}${p ? ` <span class="pts" title="Reward points ${fear ? "lost" : "gained"} if it comes true">${p > 0 ? "+" : ""}${aspPts(p)}</span>` : ""}</span>`;
  };
  return `<h3 class="sec">Wants &amp; fears</h3>`
    + (s.wants?.length ? `<div class="chips"><span class="chips-lbl">Wants</span>${s.wants.map((w, i) => chip(w, i, false)).join("")}</div>` : "")
    + (s.fears?.length ? `<div class="chips" style="margin-top:6px"><span class="chips-lbl">Fears</span>${s.fears.map((w, i) => chip(w, i, true)).join("")}</div>` : "")
    + `<p class="hint">As saved when this household was last played, with the points each one pays; the game may swap a few when the lot loads.</p>`;
}
/* (1472) who else is marked as heir of this Sim's generation, in the legacy that's followed. (1511) In any other family, their
   brothers and sisters: an heir is one of the last heir's children, so those are the ones they'd take over from. */
function heirsNow(guid) {
  const sims = simsByGuid(), founder = sims.get(data.prefs?.legacy_founder);
  const gen = founder && legacyGens(founder, sims).slice(1).find(g => g.some(x => x.guid === guid)), me = sims.get(guid);
  return (gen || (me && me !== founder ? relatives(me, sims).siblings : [])).filter(x => x.guid !== guid && isHeir(x));
}
const inPlaceOf = s => (h => h.length ? `In place of ${andList(h.map(x => x.first || fullName(x)))}` : "Their generation's heir")(heirsNow(s.guid));
async function setHeir(guid, on) {   // (1344) one heir a generation: whoever it was until now stops being it
  const old = on ? heirsNow(guid) : [];
  try {
    await api(`/api/notes/${encodeURIComponent(current)}`, {key: guid, field: "heir", value: on ? "Yes" : "", ...(old.length ? {off: old.map(x => x.guid)} : {})});   // (1436: one save, so a failed one leaves the heir there was)
    for (const {guid: was} of old) (data.notes[was] = data.notes[was] || {}).heir = "";
    (data.notes[guid] = data.notes[guid] || {}).heir = on ? "Yes" : ""; toast(on ? `👑 Marked as heir${old.length ? `, in place of ${andList(old.map(x => x.first || fullName(x)))}` : ""}` : "No longer the heir"); render(); if (panel && ["sim", "challenge"].includes(panel.kind)) keepFocus(renderPanel); if (treeFocus) renderTree(); }
  catch (e) { toast(couldnt(on ? "mark the heir" : "unmark the heir", e), true); }   // (8.35) not just "save"
}

/* ================= relationships ================= */
const REL = {crush: 1, love: 2, engaged: 4, married: 8, friend: 16, best: 32, steady: 64, enemy: 128};
let relCache = {stamp: null, map: null};
function relMap() {
  if (relCache.stamp !== data.stamp || !relCache.map) relCache = {stamp: data.stamp, map: new Map((data.rels || []).map(r => [r[0] + ">" + r[1], r]))};
  return relCache.map;
}
const relOf = (a, b) => relMap().get(a + ">" + b);
const isRomance = f => f & (REL.married | REL.engaged | REL.steady);
/* Chemistry the game has worked out for a pair (stored in each direction's relationship record).
   Checked in game: a figure above 0 shows bolts, -29 showed a crossed-out bolt, no figure shows none. */
function chemOf(a, b) {
  const x = relOf(a, b)?.[5] || 0, y = relOf(b, a)?.[5] || 0;
  if (Math.min(x, y) <= -25 && Math.max(x, y) <= 0) return {kind: "neg", x, y};
  if (Math.max(x, y) > 0 && Math.min(x, y) > -25) return {kind: "pos", x, y};
  return null;
}
function chemTag(a, b, s, o) {
  const c = chemOf(a, b);
  if (!c) return "";
  const nums = `The game's figures: ${s.first} → ${o.first} ${c.x}, ${o.first} → ${s.first} ${c.y}.`;
  return c.kind === "pos"
    ? `<span class="tag chem-pos" title="Chemistry: lightning bolts in the game's Relationships panel. ${esc(nums)}">Chemistry in your game</span>`
    : `<span class="tag chem-neg" title="Negative chemistry: a crossed-out bolt in the game's Relationships panel. ${esc(nums)}">✗ Negative chemistry</span>`;
}
/* The game's own attraction rules (Nightlife): which zodiac signs attract or repel, and which
   aspirations suit or clash. Each Sim's view counts, so both directions are checked. */
const ZODIAC_LIKES = {Aries: ["Gemini", "Taurus"], Taurus: ["Aries", "Libra"], Gemini: ["Pisces", "Virgo"], Cancer: ["Taurus", "Scorpio"],
  Leo: ["Sagittarius", "Cancer"], Virgo: ["Aquarius", "Sagittarius"], Libra: ["Virgo", "Cancer"], Scorpio: ["Pisces", "Leo"],
  Sagittarius: ["Pisces", "Capricorn"], Capricorn: ["Aquarius", "Taurus"], Aquarius: ["Capricorn", "Sagittarius"], Pisces: ["Scorpio", "Gemini"]};
const ZODIAC_DISLIKES = {Aries: ["Cancer", "Libra"], Taurus: ["Virgo", "Cancer"], Gemini: ["Capricorn", "Aries"], Cancer: ["Gemini", "Aries"],
  Leo: ["Capricorn", "Gemini"], Virgo: ["Leo", "Taurus"], Libra: ["Pisces", "Scorpio"], Scorpio: ["Libra", "Aquarius"],
  Sagittarius: ["Libra", "Scorpio"], Capricorn: ["Leo", "Gemini"], Aquarius: ["Scorpio", "Virgo"], Pisces: ["Leo", "Aries"]};
const ASP_SUITS = {Romance: ["Romance", "Popularity"], Fortune: ["Fortune", "Family", "Grilled Cheese"], Popularity: ["Popularity"],
  Family: ["Family", "Knowledge"], Knowledge: ["Knowledge"], Pleasure: ["Romance", "Fortune", "Pleasure"], "Grilled Cheese": ["Grilled Cheese"]};
const ASP_CLASHES = {Romance: ["Family", "Knowledge"], Fortune: ["Popularity"], Popularity: ["Fortune", "Knowledge", "Pleasure"],
  Family: ["Romance", "Popularity", "Pleasure"], Knowledge: ["Romance", "Fortune"], Pleasure: ["Family"]};
function attractFactors(s, o) {
  const out = [];
  const zod = (a, b) => ZODIAC_LIKES[a.zodiac]?.includes(b.zodiac) ? 1 : ZODIAC_DISLIKES[a.zodiac]?.includes(b.zodiac) ? -1 : 0;
  const asp = (a, b) => ASP_SUITS[a.aspiration]?.includes(b.aspiration) ? 1 : ASP_CLASHES[a.aspiration]?.includes(b.aspiration) ? -1 : 0;
  // one line per factor: both ways, or whichever Sim it applies to
  const both = (f, together, one) => {
    const x = f(s, o), y = f(o, s);
    if (x && x === y) return out.push({v: 2 * x, text: together(x > 0)});
    if (x) out.push({v: x, text: one(s, o, x > 0)});
    if (y) out.push({v: y, text: one(o, s, y > 0)});
  };
  const nm = x => esc(x.first || fullName(x));
  if (s.zodiac && o.zodiac) both(zod, g => g ? "Signs attract both ways" : "Signs repel both ways",
    (a, b, g) => `${nm(a)} is ${g ? "drawn to" : "put off by"} ${nm(b)}'s sign`);
  if (s.aspiration && o.aspiration) both(asp, g => g ? "Aspirations suit each other" : "Aspirations clash",
    (a, b, g) => `${nm(a)}'s aspiration ${g ? "suits" : "clashes with"} ${nm(b)}'s`);
  const p1 = s.personality, p2 = o.personality;
  if (p1 && p2) {
    const d = ["neat", "outgoing", "active", "playful", "nice"].reduce((n, k) => n + Math.abs((p1[k] || 0) - (p2[k] || 0)), 0);
    if (d <= 8) out.push({v: 1, text: "Very similar personalities"});
    else if (d >= 24) out.push({v: -1, text: "Very different personalities"});
  }
  return out;
}
function factorsHtml(s, o) {
  const f = attractFactors(s, o);
  return f.length ? `<small class="factors" title="From the game's attraction rules: signs, aspirations and personalities">`
    + f.map(x => `<span class="${x.v > 0 ? "ok" : "no"}">${x.v > 0 ? "✓" : "✗"} ${x.text}</span>`).join(" · ") + `</small>` : "";
}
function relTags(r, back, s, o) {
  const f = r ? r[4] : 0, g = back ? back[4] : 0, t = [];
  if (f & REL.married || g & REL.married) t.push("Married");
  else if (f & REL.engaged || g & REL.engaged) t.push("Engaged");
  else if (f & REL.steady || g & REL.steady) t.push("Going steady");
  if (f & REL.love && g & REL.love) t.push("In love with each other");
  else if (f & REL.love) t.push(`${esc(s.first)} is in love`);
  else if (g & REL.love) t.push(`${esc(o.first)} is in love`);
  if (!(f & REL.love) && f & REL.crush) t.push(`${esc(s.first)} has a crush`);
  if (!(g & REL.love) && g & REL.crush) t.push(`${esc(o.first)} has a crush`);
  // The game sets friend, best friend and enemy on both Sims at once (research note G6). The odd pair a save holds one
  // way is shown as the first Sim's own panel in the game shows it; with no first Sim, either side counts.
  const own = r ? f : g;
  if (own & REL.best) t.push("Best friends");
  else if (own & REL.friend) t.push("Friends");
  if (own & REL.enemy) t.push("Enemies");
  const c = s && o ? chemTag(s.guid, o.guid, s, o) : "";
  if (c) t.push(c);
  return t;
}
function meterHtml(label, v) {
  v = Math.max(-100, Math.min(100, v || 0));
  const w = Math.abs(v) / 2;
  return `<div class="meter" title="${label}: ${v}"><span>${label}</span><span class="track"><i class="${v < 0 ? "neg" : ""}" style="${v < 0 ? `right:50%;width:${w}%` : `left:50%;width:${w}%`}"></i></span><span class="meter-n">${v < 0 ? "−" : ""}${Math.abs(Math.round(v))}</span></div>`;   // (219)
}
const upFirst = t => t ? t.charAt(0).toUpperCase() + t.slice(1) : "";
function simRelsHtml(s) {
  const sims = simsByGuid();
  const mineRels = (data.rels || []).filter(r => r[0] === s.guid || r[1] === s.guid);
  const others = [...new Set(mineRels.map(r => r[0] === s.guid ? r[1] : r[0]))].map(g => sims.get(g)).filter(Boolean);
  const rows = others.map(o => {
    const r = relNow(s.guid, o.guid), back = relNow(o.guid, s.guid);
    // romance from either side; friends, best friends and enemies from this Sim's own flags, as the game's panel shows them
    const f = ((r?.[4] || 0) | (back?.[4] || 0)) & ~(REL.friend | REL.best | REL.enemy) | ((r ? r[4] : back?.[4]) || 0) & (REL.friend | REL.best | REL.enemy);
    const score = (isRomance(f) ? 5000 : 0) + (f & (REL.love | REL.crush) ? 3000 : 0) + (f & REL.best ? 2000 : 0) + (f & REL.enemy ? 1500 : 0) + (f & REL.friend ? 1000 : 0) + Math.abs(r?.[3] || 0);
    return {o, r, back, f, score};
  }).sort((a, b) => b.score - a.score);
  const group = (title, list) => list.length ? `<h3 class="sec">${title}</h3>` + list.map(({o, r, back}) => `<div class="rel-row">${faceHtml(o)}<div class="who2">`
      + `<button class="simlink" data-open-sim="${o.guid}">${esc(fullName(o))}</button>${o.dead ? ' <span class="tag grey">died</span>' : ""}`
      + `<small>${[upFirst(kinship(s, o)), ...relTags(r, back, s, o).filter(t => t !== "Married" || !/^(wife|husband)$/i.test(kinship(s, o)))].filter(Boolean).join(" · ") || esc([o.age, o.household || (o.playable ? "" : "Townie")].filter(Boolean).join(" · "))}</small></div>`
      + `<div class="meters">${meterHtml("Daily", r?.[2])}${meterHtml("Lifetime", r?.[3])}</div></div>`).join("") : "";
  const used = new Set();
  const take = test => rows.filter(x => !used.has(x.o.guid) && test(x)).map(x => (used.add(x.o.guid), x));
  const html = group("Love", take(x => isRomance(x.f) || x.f & (REL.love | REL.crush)))
    + group("Best friends", take(x => x.f & REL.best))
    + group("Enemies", take(x => x.f & REL.enemy))
    + group("Friends", take(x => x.f & REL.friend))
    + group("Other Sims they know", take(x => Math.abs(x.r?.[3] || 0) >= 25 || Math.abs(x.r?.[2] || 0) >= 25).slice(0, 15));
  return (html || `<div class="empty"><h2>No close relationships yet</h2>Friendships, crushes and rivalries show up here as they happen in your game.</div>`)
    + `<p class="hint">Bars show how ${esc(s.first || "this Sim")} feels about each Sim: <b>Daily</b> (short-term) and <b>Lifetime</b> (long-term), as in the game's Relationships panel, from −100 to 100. From your latest save${liveFor(s.guid) ? ", and live from the game for the Sims on the lot with them now" : ""}.</p>`;
}
const REL_TABS = [["rels", "Who knows whom"], ["match", "Find a partner"]];   // (E34)
function renderRelsPanel() {
  const sims = simsByGuid();
  const alive = g => { const x = sims.get(g); return x && !x.dead && !x.gone; };
  const inHH = g => { const x = sims.get(g); return x && x.playable && !x.dead && !x.gone; };
  const rels = (data.rels || []).filter(r => alive(r[0]) && alive(r[1]));
  const pairKey = (a, b) => a < b ? a + "|" + b : b + "|" + a;
  const seen = new Set(), couples = [], best = [], enemies = [], secret = [], triangles = [];
  const partnerOf = new Map();
  for (const [a, b, , , f] of rels) if (isRomance(f)) { if (!partnerOf.has(a)) partnerOf.set(a, new Set()); partnerOf.get(a).add(b); }
  for (const [a, b, d, l, f] of rels) {
    if (!inHH(a) && !inHH(b)) continue;
    const k = pairKey(a, b), back = relOf(b, a), g = back?.[4] || 0;
    if (isRomance(f | g) && !seen.has("c" + k)) { seen.add("c" + k); couples.push([a, b, f | g]); }
    if ((f | g) & REL.best && !seen.has("b" + k)) { seen.add("b" + k); best.push([a, b]); }
    if ((f | g) & REL.enemy && !seen.has("e" + k)) { seen.add("e" + k); enemies.push([a, b]); }
    if (inHH(a) && f & (REL.crush | REL.love) && !isRomance(f | g)) {
      const mutual = g & (REL.crush | REL.love);
      if (partnerOf.has(a) && ![...partnerOf.get(a)].includes(b)) triangles.push([a, b, [...partnerOf.get(a)][0]]);
      else if (!mutual) secret.push([a, b]);
      else if (!seen.has("m" + k)) { seen.add("m" + k); secret.push([a, b, true]); }
    }
  }
  const lonely = data.sims.filter(s => s.playable && !s.dead && !s.gone && ["Child", "Teen", "Young Adult", "Adult", "Elder"].includes(s.age)
    && !rels.some(r => r[0] === s.guid && r[4] & (REL.friend | REL.best)));
  const nm = g => { const x = sims.get(g); return x ? `<button class="simlink" data-open-sim="${g}">${esc(fullName(x))}</button>${simWhich(x) ? ` <span class="hint">(${esc(simWhich(x))})</span>` : ""}` : "?"; };
  const face = g => sims.get(g) ? faceHtml(sims.get(g)) : "";
  // one household's Sims only, if one is picked
  const fid = panel.relFam ?? "", fam = fid !== "" && famById(+fid), mem = fam ? new Set(fam.members) : null;
  const keep = (...gs) => !mem || gs.some(g => mem.has(g));
  const pairRow = (a, b, sym, note, extra = "") => `<div class="pair">${face(a)}${nm(a)}<span class="sym">${sym}</span>${face(b)}${nm(b)}${note ? `<small>${note}</small>` : ""}${extra}</div>`;
  const sections = [
    ["couples", "Couples", "No couples yet.", couples.filter(([a, b]) => keep(a, b)).map(([a, b, f]) => pairRow(a, b, "&amp;",
      (f & REL.married ? "Married" : f & REL.engaged ? "Engaged" : "Going steady")
      + (sims.get(a) && sims.get(b) && babyLine(sims.get(a), sims.get(b)) ? ` · children: ${esc(babyLine(sims.get(a), sims.get(b)))}` : ""),
      `<button class="btn link small" data-baby-open="${a},${b}">Their children</button>`))],
    ["crushes", "Crushes", "No crushes outside couples right now.", secret.filter(([a, b]) => keep(a, b)).map(([a, b, mutual]) => pairRow(a, b, mutual ? "&amp;" : "→", mutual ? "They both feel it, but they're not a couple yet." : `${esc(sims.get(a)?.first)} ${relOf(a, b)?.[4] & REL.love ? "is in love" : "has a crush"}; ${esc(sims.get(b)?.first)} doesn't feel the same way (yet).`))],
    ["triangles", "Love triangles", "Nobody with a partner has eyes for someone else.", triangles.filter(([a, b, p]) => keep(a, b, p)).map(([a, b, p]) => pairRow(a, b, "→", `${esc(sims.get(a)?.first)} is with ${esc(fullName(sims.get(p) || {}))}, but ${relOf(a, b)?.[4] & REL.love ? "is in love with" : "has a crush on"} ${esc(sims.get(b)?.first)}.`))],
    ["best", "Best friends", "No best friends yet.", best.filter(([a, b]) => keep(a, b)).map(([a, b]) => pairRow(a, b, "&amp;"))],
    ["enemies", "Enemies", "No enemies.", enemies.filter(([a, b]) => keep(a, b)).map(([a, b]) => pairRow(a, b, "&amp;"))],
    ["lonely", "No friends yet", "Everyone in a household has at least one friend.", lonely.filter(x => keep(x.guid)).map(x => `<div class="pair">${faceHtml(x)}${nm(x.guid)}<small>${esc(x.age)} · ${esc(x.household)} household</small>`
      + (canDate(x) && !isTaken(x) ? `<button class="btn link small" data-match="${x.guid}">Find a partner</button>` : "") + `</div>`)]];
  const empty = sections.filter(([, , , l]) => !l.length).length, showEmpty = !!panel.relEmpty;
  // (8.35) nobody has met anybody yet: one line saying so, not every Sim listed under No friends yet
  const none = !fam && !rels.some(r => inHH(r[0]) || inHH(r[1]));
  const homes = data.families.filter(f => f.household && f.lot && f.members.length).sort((a, b) => a.name.localeCompare(b.name));
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("people")}</span><div class="d-title"><h2 id="dName">Relationships</h2><p>Who loves, likes and can't stand whom in ${esc(data.name)}</p></div>` + closeBtn;
  panel.tab = "rels"; setTabs(REL_TABS);
  $("#dActions").innerHTML = "";
  $("#dBody").innerHTML = `<div class="feed-bar"><nav class="chips" aria-label="Jump to">`
      + sections.filter(([, , , l]) => l.length && !none).map(([id, t, , l]) => `<button type="button" class="chip-btn" data-jump="rel-${id}">${esc(t.replace(/^\P{L}+/u, ""))} <b>${l.length}</b></button>`).join("") + `</nav>`
      + `<label class="feed-fam">Household <select id="relFam"><option value="">Everyone</option>${homes.map(f => opt(f.id, famLabel(f), String(f.id) === String(fid))).join("")}</select></label></div>`
    + (none ? `<div class="empty"><h2>No relationships yet</h2>Couples, friends and crushes appear here once your Sims meet in the game.</div>` : "")   // (8.35)
    + sections.filter(([, , , l]) => !none && (l.length || showEmpty)).map(([id, title, hint, list]) => `<h3 class="sec" id="rel-${id}">${title} <span class="count">${list.length}</span></h3>`
      + (list.length ? list.join("") : `<p class="hint" style="margin-top:0">${hint}</p>`)).join("")
    + (empty && !none ? `<p><button class="btn link small" data-rel-empty>${showEmpty ? "Hide the empty sections" : `Show the empty sections (${empty})`}</button></p>` : "")
    + `<p class="hint">From your latest save. Only Sims in households (and the Sims they know) are shown. Changes appear in the Timeline.</p>`;
}
$("#dBody").addEventListener("click", e => { if (panel?.kind === "rels" && e.target.closest("[data-rel-empty]")) { panel.relEmpty = !panel.relEmpty; keepFocus(renderPanel); } });
$("#dBody").addEventListener("change", e => { if (panel?.kind === "rels" && e.target.id === "relFam") { panel.relFam = e.target.value; keepFocus(renderPanel); } });
$("#relBtn").onclick = () => hasData() && openPanel({kind: "rels", relFam: lookFam(f => f.household && f.lot && f.members.length)});

