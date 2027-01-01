/* ---------- notes ---------- */
function notesHtml(subject, who, famId) {
  const list = notesFor(subject);
  const anyPics = (data.pictures || []).length;
  return `<div class="note-new"><label class="sr" for="noteText">New note</label>`
    + `<textarea id="noteText" maxlength="20000" placeholder="Write a note about ${esc(who)}… stories, birthdays, plans, anything you like"></textarea>`
    + `<div class="row"><span class="hint" style="margin:0">Tip: press Ctrl+Enter to add it.</span><span class="spacer"></span>`
    + (anyPics ? `<button class="btn" id="notePicsBtn" title="Add photos from Storytelling mode and family albums">Add photos</button>` : "")
    + `<button class="btn primary" id="noteAdd">Add note</button></div><div id="notePicker"></div><div class="pics" id="notePicked" style="margin-top:8px"></div></div>`
    + (list.length ? `<ul class="notes">${list.map(noteItem).join("")}</ul>`
                   : `<div class="empty" style="padding:30px 10px">No notes yet.<br>Notes are kept in the tracker, never in your game.</div>`);
}
function noteItem(n) {
  return `<li class="note" data-note="${n.id}">${n.text ? `<p>${esc(n.text)}</p>` : ""}`
    + (n.pics?.length ? `<div class="pics">${n.pics.map(name => picHtml(picByName(name) || {name})).join("")}</div>` : "")
    + `<div class="meta"><span>${when(n.created)}${n.updated - n.created > 2 ? " · edited " + when(n.updated) : ""}</span>`
    + `<span class="spacer"></span><button class="btn link small" data-note-act="edit">Edit</button><button class="btn link small danger" data-note-act="delete">Delete</button></div></li>`;
}
/* Notes can be long, but not endless (20,000 characters): a count shows once one gets near that. */
function noteCounter(ta) {
  const c = document.createElement("small");
  c.className = "hint note-count"; c.setAttribute("aria-live", "polite");
  ta.after(c);
  const show = () => { const n = ta.value.length; c.textContent = n > 18000 ? `${n.toLocaleString()} of 20,000 characters` : ""; };
  ta.addEventListener("input", show); show();
}
const noteEdits = new Map();   // (2385) notes being changed, by number: {hood, text, since: when the note was last changed as the change began}
let notesKeep = null;   // (keeps what's typed in the panel shown now, for a redraw that's asked for later: Undo)
let noteDraft = null;   // (a new note being written, kept while another note's Save or Delete redraws the panel)
function wireNotes(subject, famId) {
  const ta = $("#noteText");
  let picked = [];
  const keepDraft = () => { noteDraft = ta.value.trim() || picked.length ? {subject, hood: current, text: ta.value, picked} : null; };
  const showPicked = () => { $("#notePicked").innerHTML = picked.map(n => picHtml(picByName(n) || {name: n})).join("");
    $("#notePicker").querySelectorAll("[data-pic]").forEach(b => { const on = picked.includes(b.dataset.pic); b.classList.toggle("sel", on); b.setAttribute("aria-pressed", String(on)); });
    if ($("#picCount")) $("#picCount").textContent = picked.length ? `${picked.length} picked` : "";
    if ($("#picDone")) $("#picDone").textContent = picked.length ? `Done (${picked.length})` : "Done"; };
  const editBox = id => $("#dBody").querySelector(`#edit-${id}`);
  const keepEdits = () => { for (const [id, x] of noteEdits) { const el = editBox(id); if (el) x.text = el.value; } };
  const dirty = () => { panelDirty = !!ta.value.trim() || picked.length > 0 || [...noteEdits.keys()].some(editBox); };
  const editNote = (li, id, text) => {
    li.innerHTML = `<label class="sr" for="edit-${id}">Edit note</label><textarea id="edit-${id}" maxlength="20000">${esc(text)}</textarea>`
      + `<div class="meta"><span class="spacer"></span><button class="btn small" data-note-act="cancel">Cancel</button><button class="btn primary small" data-note-act="save">Save</button></div>`;
    dirty();
  };
  ta.addEventListener("input", dirty);
  if (noteDraft && noteDraft.subject === subject && noteDraft.hood === current) {   // (audit 20 Dec: it was wiped)
    ta.value = noteDraft.text; picked = noteDraft.picked;
    showPicked(); dirty();
  }
  noteDraft = null;
  // (2385) one being changed is open again as it was typed, when another's Save, Delete or Add drew the panel again
  for (const [id, x] of [...noteEdits]) {
    const li = $("#dBody").querySelector(`[data-note="${id}"]`);
    if (li && x.hood === current && x.again) { x.again = false; editNote(li, id, x.text); } else noteEdits.delete(id);
  }
  notesKeep = () => { keepDraft(); keepEdits(); };
  const redraw = async () => { keepEdits(); for (const x of noteEdits.values()) x.again = true; panelDirty = false; await refresh(true); renderPanel(); };
  const reload = async msg => { toast(msg); await redraw(); };
  const add = oneAtATime(async () => {
    const text = ta.value.trim();
    if (!text && !picked.length) { ta.focus(); return toast("Write the note first", false); }
    try { await api(`/api/journal/${encodeURIComponent(current)}`, {subject, text, pics: picked}); await reload("Note added"); $("#noteText")?.focus(); }   // (8.35) ready for the next one
    catch (e) { toast(couldnt("save the note", e), true); }
  }, () => $("#noteAdd"));
  noteCounter(ta);
  const drawPicker = all => {
    const pics = (data.pictures || []).filter(p => all || famId == null || p.family === famId);
    $("#notePicker").innerHTML = `<div class="picker"><div style="display:flex;gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap">`
      + `<b style="flex:1">Select photos to add them to your note <small class="hint" id="picCount" role="status"></small></b>`
      + (famId != null ? `<label class="switch"><input type="checkbox" id="picAll" ${all ? "checked" : ""}> All photos</label>` : "")
      + `<button class="btn small" id="picDone">Done</button></div>`
      + (pics.length ? `<div class="pics">${pics.map(p => picHtml(p)).join("")}</div>`
        : (data.pictures || []).length ? `<p class="hint">This household has no photos yet. Tick <b>All photos</b> to choose from the whole neighbourhood.</p>`
        : `<p class="hint">There are no photos in ${esc(data.name)} yet. Take snapshots in the game (the camera in Live mode, or Storytelling mode) and save; they can be added here then.</p>`) + `</div>`;
    showPicked();
    $("#picAll")?.addEventListener("change", e => drawPicker(e.target.checked));
    $("#picDone").onclick = () => { $("#notePicker").innerHTML = ""; };
  };
  $("#notePicsBtn")?.addEventListener("click", () => drawPicker(false));
  $("#notePicker").addEventListener("click", e => {
    const b = e.target.closest("[data-pic]"); if (!b) return;
    e.stopPropagation();
    const n = b.dataset.pic;
    picked = picked.includes(n) ? picked.filter(x => x !== n) : picked.concat(n);
    dirty(); showPicked();
  }, true);
  $("#notePicked").addEventListener("click", e => {
    const b = e.target.closest("[data-pic]"); if (!b) return;
    e.stopPropagation(); picked = picked.filter(x => x !== b.dataset.pic); dirty(); showPicked();
  }, true);
  $("#noteAdd").onclick = add;
  ta.addEventListener("keydown", e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); add(); } });
  let noteBusy = false;   // one save or delete at a time
  $("#dBody").querySelector(".notes")?.addEventListener("click", async e => {
    const b = e.target.closest("[data-note-act]");
    if (!b || noteBusy) return;
    noteBusy = true;
    try {
    const li = b.closest("[data-note]"), id = +li.dataset.note;
    const note = notesFor(subject).find(n => n.id === id);
    const act = b.dataset.noteAct;
    if (act === "edit") {
      noteEdits.set(id, {hood: current, text: note.text, since: note.updated});
      editNote(li, id, note.text);
      li.querySelector("textarea").focus();
    } else if (act === "cancel" || act === "no") {
      if (act === "cancel") noteEdits.delete(id);
      li.outerHTML = noteItem(note); dirty();
      $("#dBody").querySelector(`[data-note="${id}"] [data-note-act="${act === "no" ? "delete" : "edit"}"]`)?.focus();   // keep the keyboard's place (PG7)
    } else if (act === "save") {
      const text = li.querySelector("textarea").value.trim();
      if (!text && !note.pics?.length) return toast("A note needs some text or a photo. Delete removes it.", false);
      try { await api(`/api/journal/${encodeURIComponent(current)}`, {subject, id, text, pics: note.pics || [], since: noteEdits.get(id)?.since ?? note.updated}); noteEdits.delete(id); keepDraft(); document.querySelector(`#toast [data-one="noteSave"][data-of="${id}"]`)?.remove(); await reload("Saved"); $("#dBody").querySelector(`[data-note="${id}"] [data-note-act="edit"]`)?.focus(); }
      catch (e) {
        if (e?.status !== 409) return toast(couldnt("save", e), true);
        keepDraft(); await redraw();   // (theirs stays in its box; Cancel shows the newer one)
        const now = notesFor(subject).find(n => n.id === id), mine = noteEdits.get(id);
        if (now && mine) mine.since = now.updated;
        toast("Not saved: this note was changed somewhere else while you were editing it. Press Save again to keep yours, or Cancel to see the newer one.", true, 0, {one: "noteSave", of: String(id)});
      }
    } else if (act === "delete") {
      const meta = b.parentElement;
      meta.querySelectorAll("[data-note-act]").forEach(x => x.hidden = true);
      meta.insertAdjacentHTML("beforeend", `<span class="confirm" role="group" aria-label="Delete this note?">Delete this note? <button class="btn small danger" data-note-act="yes">Delete</button><button class="btn small" data-note-act="no">Keep it</button></span>`);
      meta.querySelector('[data-note-act="no"]').focus();
    } else if (act === "yes") {
      try { await api(`/api/journal/${encodeURIComponent(current)}`, {subject, id, delete: true}); }
      catch (e) { return toast(couldnt("delete the note", e), true); }
      const near = (li.nextElementSibling || li.previousElementSibling)?.dataset.note;
      noteEdits.delete(id); keepDraft(); await redraw();
      // (plan 212) the keyboard goes to the next note, not into the box, where Ctrl+Z would undo typing. With none
      // left it's in the box, and Ctrl+Z still brings the note back until something is typed (start.js)
      const next = near && $("#dBody").querySelector(`[data-note="${near}"] [data-note-act="edit"]`);
      if (next) next.focus();
      else if ($("#noteText")) {
        const box = $("#noteText");
        box.focus();
        if (!box.value) { box.dataset.untouched = "1"; box.addEventListener("input", () => { delete box.dataset.untouched; }, {once: true}); }
      }
      const hood = current;   // put back where it was, even after switching neighbourhood
      undoToast("Note deleted", async () => {
        await api(`/api/journal/${encodeURIComponent(hood)}`, {subject, text: note.text, pics: note.pics || [], created: note.created});
        if (current === hood) { if ($("#noteText")) notesKeep?.(); await redraw(); }
        toast("Note put back");
      });
    }
    } finally { noteBusy = false; }
  });
}

/* ---------- custom LTW ---------- */
/* Ready-made goals for a Sim, offered on the goal card on their Overview. Each one is checked against the save like any other. */
function goalPresets(s) {
  const out = [], c = careerInfo(s), lvl = +s.level || 0;
  if (c && s.job !== "Retired") {
    if (lvl < c.levels) out.push([`Reach the top of the ${s.career} career`, {kind: "career_level", career: s.career, level: c.levels}]);
    if (lvl + 1 < c.levels) out.push([`Get promoted to level ${lvl + 1} (${c.titles[lvl] || s.career})`, {kind: "career_level", career: s.career, level: lvl + 1}]);
  }
  if (!s.partner || s.partner.includes("(")) out.push(["Get married", {kind: "married"}]);
  const ages = ["Teen", "Young Adult", "Adult", "Elder"].filter(a => AGE_ORDER_JS.indexOf(a) > AGE_ORDER_JS.indexOf(s.age));
  for (const a of ages.slice(0, 2)) out.push([`Grow up to ${a === "Elder" ? "an elder" : a === "Adult" ? "an adult" : a === "Young Adult" ? "a young adult" : "a teen"}`, {kind: "age", age: a}]);
  for (const amt of [100000, 500000, 1000000]) if (!(s.funds >= amt)) out.push([`Family Funds of ${money(amt)}`, {kind: "funds", amount: amt}]);
  return out;
}
/* A Sim's goals: goal items in their household's running challenge (db.goals). */
const simGoals = guid => (data.goals?.[guid] || []).filter(g => g.ended == null);
const AGE_ORDER_JS = ["Baby", "Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"];
const ruleText = r => !r ? "" : r.kind === "career_level" ? `${r.career} level ${r.level}` : r.kind === "funds" ? `Family Funds of ${money(r.amount)}`
  : r.kind === "married" ? "Married" : r.kind === "age" ? `Grown up to ${r.age === "Elder" ? "an elder" : r.age.toLowerCase()}` : r.kind === "aspiration" ? `${r.aspiration} aspiration` : "You tick it";
/* A ready-made goal's name is what counts as done, so it isn't said again beside it (214). */
const ruleSaid = g => { const bare = t => t.toLowerCase().replace(/^get /, "").replace(/^grown? /, "grow "); return bare(g.title) === bare(ruleText(g.rule)); };
const GOAL_MOST = 1e9;   // challenges.py's limit
function goalFormHtml(s, editing) {
  if (!OPTS) return loadingHtml("Loading the goals");
  const rule = editing?.rule || {kind: "career_level"};
  return `<h4 class="goal-sub">${editing ? "Change this goal" : `A new goal for ${esc(s.first || "this Sim")}`}</h4>`
    + `<p class="hint" style="margin:0 0 8px">Ready-made: ${goalPresets(s).slice(0, 4).map(([t], i) => `<button class="btn link small" data-goal-preset="${i}">${esc(t)}</button>`).join(" · ") || "none for now"}</p>`
    + `<div class="form">`
    + `<label for="gTitle">Goal</label><input id="gTitle" maxlength="80" placeholder="e.g. Become a science legend" value="${esc(editing?.title || "")}">`
    + `<label for="gKind">Done when</label><select id="gKind">${Object.entries(OPTS.rules).map(([k, v]) => opt(k, v, k === rule.kind)).join("")}</select>`
    + `<label class="gp gp-career_level" for="gCareer">Career</label><div class="row2 gp gp-career_level"><select id="gCareer">${OPTS.careers.map(n => opt(n, n, n === (rule.career || s.career))).join("")}</select>`
    + `<select id="gLevel" aria-label="Level" style="max-width:110px">${[...Array(10)].map((_, i) => opt(i + 1, "Level " + (i + 1), i + 1 === (rule.level || 10))).join("")}</select></div>`
    + `<label class="gp gp-funds" for="gAmount">At least §</label><input class="gp gp-funds" id="gAmount" type="number" min="1" max="${GOAL_MOST}" step="any" value="${Number.isFinite(Number(rule.amount ?? NaN)) ? Number(rule.amount) : 100000}">`
    + `<label class="gp gp-age" for="gAge">Life stage</label><select class="gp gp-age" id="gAge">${OPTS.ages.map(a => opt(a, a, a === (rule.age || NEXT_STAGE[s.age] || s.age))).join("")}</select>`
    + `<label class="gp gp-aspiration" for="gAsp">Aspiration</label><select class="gp gp-aspiration" id="gAsp">${OPTS.aspirations.map(a => opt(a, a, a === rule.aspiration)).join("")}</select>`
    + `<label class="gp gp-manual" for="gDone">Done?</label><label class="gp gp-manual" style="color:inherit"><input id="gDone" type="checkbox" ${rule.done ? "checked" : ""} style="width:auto"> Tick when it happens</label>`
    + `</div><div class="d-actions" style="padding:12px 0 0"><button class="btn primary small" id="gSave">${editing ? "Save changes" : "Add goal"}</button>`
    + `<button class="btn small" id="gCancel">Cancel</button></div>`
    + `<p class="hint">Goals are kept in the tracker only. In the game, ${esc(s.first || "the Sim")} keeps their usual Lifetime Want.</p>`;
}
function wireGoal(s) {
  const send = oneAtATime(async (title, rule, item, msg, tick = null) => {
    try { await api(`/api/goal/${encodeURIComponent(current)}`, {guid: s.guid, title, rule, item}); panelDirty = false; panel.goalItem = null; panel.goalForm = false; toast(msg); await refresh(true); renderPanel(); loadChallenges();
      $(tick ? `#dBody [data-goal-tick="${CSS.escape(item)}"]` : item ? `#dBody [data-goal-edit="${CSS.escape(item)}"]` : "#dBody [data-goal-new]")?.focus(); }   // (8.35) the keyboard keeps its place (1347: on the tick, after ticking)
    catch (e) { if (tick) tick.checked = !tick.checked; toast(couldnt("save", e), true); }   // (1385)
  }, () => $("#gSave"));
  goalSim = s; goalSend = send;
  wireGoalForm(s, send);
}
/* The goal card's buttons (one listener: Overview is drawn again after every change). */
let goalSim = null, goalSend = null;
$("#dBody").addEventListener("click", async e => {
    const s = goalSim, send = goalSend;
    if (!s || panel?.kind !== "sim" || panel.tab !== "overview" || panel.guid !== s.guid) return;
    if (e.target.closest("[data-goal-new]")) { panel.goalForm = true; panel.goalItem = null; renderPanel(); return $("#gTitle")?.focus(); }
    const tick = e.target.closest("[data-goal-tick]"), done = tick && simGoals(s.guid).find(x => x.item === tick.dataset.goalTick);
    if (done) return send(done.title, {kind: "manual", done: tick.checked}, done.item, tick.checked ? `Goal reached: ${done.title}` : `${done.title} isn't done yet`, tick);   // (E19)
    const ed = e.target.closest("[data-goal-edit]"), del = e.target.closest("[data-goal-del]"), pre = e.target.closest("[data-goal-preset]");
    if (ed) { panel.goalItem = ed.dataset.goalEdit; renderPanel(); $("#gTitle")?.focus(); }
    if (del) {
      const g = simGoals(s.guid).find(x => x.item === del.dataset.goalDel);
      if (!g) return;
      try {
        await api(`/api/goal/${encodeURIComponent(current)}`, {guid: s.guid, title: "", rule: g.rule, item: g.item});
        await refresh(true); renderPanel(); loadChallenges(); $("#dBody [data-goal-new]")?.focus();
        undoToast(`Goal removed for ${s.first}`, async () => { await api(`/api/goal/${encodeURIComponent(current)}`, {guid: s.guid, title: g.title, rule: g.rule}); await refresh(true); renderPanel(); loadChallenges(); toast("Goal put back"); });
      } catch (err) { toast(couldnt("remove the goal", err), true); }
    }
    if (pre) { const [title, rule] = goalPresets(s)[+pre.dataset.goalPreset] || []; if (title) send(title, rule, null, `Goal set for ${s.first}: ${title}`); }
    if (e.target.closest("#gCancel")) { panel.goalItem = null; panel.goalForm = false; panelDirty = false; renderPanel(); $("#dBody [data-goal-new]")?.focus(); }
});
function wireGoalForm(s, send) {
  const kind = $("#gKind");
  if (!kind) return;
  const show = () => document.querySelectorAll("#dBody .gp").forEach(el => { el.style.display = el.classList.contains("gp-" + kind.value) ? "" : "none"; });
  kind.onchange = show; show();
  $("#dBody").querySelectorAll("input, select").forEach(el => el.addEventListener("input", () => { panelDirty = true; }));
  ["#gTitle", "#gAmount"].forEach(x => $(x).addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); $("#gSave").click(); } }));   // (8.35, 214)
  $("#gSave").onclick = () => {
    const title = $("#gTitle").value.trim();
    if (!title) { $("#gTitle").focus(); return toast("Give the goal a name", false); }
    const k = kind.value, rule = {kind: k};
    if (k === "career_level") { rule.career = $("#gCareer").value; rule.level = +$("#gLevel").value; }
    if (k === "funds") {
      const n = Number($("#gAmount").value.trim() || NaN);
      if (!Number.isFinite(n)) { $("#gAmount").focus(); return toast("Type an amount, such as 100000", false); }
      rule.amount = Math.round(n);
      if (rule.amount < 1 || rule.amount > GOAL_MOST) { $("#gAmount").focus(); return toast(`Type an amount from ${money(1)} to ${money(GOAL_MOST)}`, false); }
    }
    if (k === "age") rule.age = $("#gAge").value;
    if (k === "aspiration") rule.aspiration = $("#gAsp").value;
    if (k === "manual") rule.done = $("#gDone").checked;
    send(title, rule, panel.goalItem || null, panel.goalItem ? "Goal saved" : `🎯 Goal added for ${s.first}`);
  };
}

/* ---------- history / what's new ---------- */
function subjectName(subject) {
  if (subject === "hood") return "Neighbourhood";
  if (subject.startsWith("family:")) { const f = famById(+subject.slice(7)); return f ? f.name + " household" : "A household"; }
  const s = simsByGuid().get(subject);
  return s ? fullName(s) : "A Sim";
}
/* ---------- life before the tracker: each Sim's memories from the save, in order (no dates) ---------- */
/* What each memory means, in plain words ({o} = the other Sim). Memories not listed are named from the game's own name. */
const PAST = {
  "Born": "Born to {o}", "Died": "Died",
  "Love - Very First Kiss": "First kiss{ with o}", "Love - In Love": "Fell in love{ with o}",
  "Love - WooHoo": "WooHoo{ with o}", "EP1 - Very First WooHoo": "First WooHoo{ with o}",
  "Love - Go Steady": "Started going steady{ with o}", "Love - Make Out with Sim": "Made out{ with o}",
  "Love - Break up with Steady": "Broke up{ with o}", "Love - Affair": "Had an affair{ with o}",
  "Love - Affair - Get Caught": "Got caught having an affair", "Love - Affair - Catch Lover": "Caught {o} cheating",
  "Reputation - First Best Friend": "First best friend{: o}", "Reputation - 2 Best Friends": "Had 2 best friends",
  "Reputation - 3 Best Friends": "Had 3 best friends", "Reputation - 5 Best Friends": "Had 5 best friends",
  "Reputation - Lost Best Friend": "Lost a best friend{: o}", "Reputation - Enemy": "Made an enemy{: o}",
  "Reputation - Move In": "Moved in{ with o}", "Reputation - Move Out": "Moved out",
  "EP7 - BFF - With": "Became BFFs{ with o}",
  "Family - Birth": "Had a baby{: o}", "Family - New Family Member": "{O} joined the family",
  "Family - Adopt Child": "Adopted {o}", "Family - Grandchild": "Became a grandparent{: o}",
  "Family - Engagement - Success": "Got engaged{ to o}", "Family - Marriage - Success": "Got married{ to o}",
  "Family - Family Engagement": "{O} got engaged", "Family - Family Married": "{O} got married",
  "Family - Break Up Spouse (Fear)": "Split up with their spouse{ o}", "Family - Break Up Spouse (Want)": "Left their spouse{ o}",
  "Family - Break Up - Relative": "{O} split up", "Family - Sneak Out - First": "Sneaked out for the first time",
  "Family - Sneak Out - Busted": "Got caught sneaking out",
  "Knowledge - Death - General": "Lost {o}", "Knowledge - Death - Strong": "Lost {o}, who meant a lot to them",
  "Knowledge - Be Taught to Talk": "Learned to talk", "Grow Up - Be Taught to Walk": "Learned to walk",
  "Grow Up - Potty Trained": "Potty trained", "Knowledge - Be Taught to Study": "Learned to study",
  "Knowledge - Teach to Talk": "Taught {o} to talk", "Grow Up - First Teach to Walk": "Taught {o} to walk",
  "Knowledge - Potty Trainer": "Potty trained {o}", "Knowledge - Teach to Study": "Taught {o} to study",
  "Grow Up - Good": "Grew up well", "Grow Up - Bad": "Grew up badly", "Grow Up - Overachiever": "Grew up an overachiever",
  "Grow Up - Good - Other Sim": "Saw {o} grow up well", "Grow Up - Bad - Other Sim": "Saw {o} grow up badly",
  "Knowledge - First A+ Report Card": "First A+ report card", "Knowledge - D Report Card": "Got a D report card",
  "Knowledge - First A+ - Family": "{O} got an A+", "Knowledge - Over Achiever - Family": "{O} became an overachiever",
  "Knowledge - Private School (child) - Win": "Got into private school",
  "Knowledge - Private School (parent) - Win": "Got their child into private school", "Knowledge - Sim Met Alien": "Met an alien",
  "Wealth - Career - Promotion": "Promoted", "Wealth - Career - Enter Track": "Started a career",
  "Wealth - Career - Quit Job": "Quit their job", "Wealth - Retirement": "Retired",
  "Wealth - Earn 5000": "Earned §5,000", "Wealth - Earn 10000": "Earned §10,000", "Wealth - Burglar": "Was burgled",
  "Weather - See First Snow": "Saw their first snow", "EP4 - Met Pet": "Met a pet{: o}",
  "EP4 - Pet - New Pack Member": "{O} joined the pack", "EP5 - Became Plantman": "Became a PlantSim",
  "Plantman - Produce Spore": "Made a PlantSim baby"};
/* (17 Dec sitting, r62) "Died of old age" when the Sim's urn on a lot says how; "Died" when there's none. */
const diedWords = s => s?.death ? `Died ${esc(s.death)}` : "Died";
function pastText(c) {
  const ea = c.old.startsWith("*"), key = ea ? c.old.slice(1) : c.old;
  const sims = simsByGuid();
  if (key === "Died") return diedWords(sims.get(c.subject));
  const others = (c.new || "").split(",").filter(g => g && g !== c.subject).map(g => sims.get(g)).filter(Boolean);   // the game sometimes names the Sim themselves
  const o = others.map(x => `<button class="simlink" data-open-sim="${x.guid}">${esc(fullName(x))}</button>`).join(" and ");
  let text = PAST[key] || null;
  if (!text) {   // a memory without its own words: the game's name for it, tidied
    const m = key.match(/^EP\d+ - (?:Hobby Enthusiasm - Maximum - (.+)|Secret Lot - Membership - (.+))$/);
    text = m ? (m[1] ? `Became a ${m[1]} fanatic` : `Joined the ${m[2]} hobby club`) : key.replace(/^(EP\d+|Love|Family|Knowledge|Wealth|Reputation|Grow Up|Weather) - /, "").replace(/ - /g, " · ") + "{ with o}";
  }
  // "{O} …": the other Sim leads the sentence; "{ with o}": only when there is one; "{o}": their name
  text = esc(text).replace(/\{O\} ?/, o ? o + " " : "").replace(/\{([^}]*)\bo\}/g, (all, pre) => o ? esc(pre) + o : "").trim();
  return `${text.charAt(0).toUpperCase() + text.slice(1)}${ea ? ' <span class="hint">(the game\'s own story)</span>' : ""}`;
}
/* Old copies of this neighbourhood (folders or zips you kept), read as dated snapshots for History, Stats and the map. */
async function oldCopies() {
  const d = $("#ask");
  if (d.open) d.close();
  let st = {copies: []};
  try { st = await api("/api/oldcopies", {hood: current, action: "status"}); } catch { /* shown empty */ }
  const fmt = vDate;
  d.innerHTML = `<form method="dialog"><button class="x" type="submit" aria-label="Close" title="Close (Esc)" style="float:right">×</button><h2 id="askTitle">History from old saves you kept</h2><div class="ask-body">`
    + `<p style="margin-top:0">Played ${esc(data.name)} before the tracker? If you kept copies of it (a copied neighbourhood or Neighborhoods folder, or a zip), the tracker can read them to fill in what happened before it started: the Timeline with real dates, earlier points on the Stats charts, and earlier steps on the map's time slider.</p>`
    + `<p class="hint">Choose the folder they're in (the tracker looks inside, for folders and zips) or a single zip. Copies are only read, never changed. Each copy is dated by when it was made${st.start ? `, and only copies from before ${esc(fmt(st.start))} (when the tracker started) are used` : ""}. Reading copies again replaces what was read before.</p>`
    + (st.copies.length ? `<p><b>Read now: ${st.copies.length} cop${st.copies.length === 1 ? "y" : "ies"}</b>, from ${esc(fmt(st.copies[0].date))} to ${esc(fmt(st.copies[st.copies.length - 1].date))}. Copies you add are read with these.</p>` : "")
    + (st.backups?.length ? `<fieldset class="copies-bk"><legend>The game's own backups of ${esc(data.name)}</legend>`
       + st.backups.map(b => `<label class="pref-check"><input type="checkbox" data-bk-id="${b.id}" checked> ${esc(fmt(b.date))} <small class="hint">${esc(b.label)}</small></label>`).join("")
       + `<button class="btn small" type="button" id="copiesBk">Read the ticked backups</button></fieldset>` : "")
    + `<div id="copiesProg"></div></div><div class="ask-btns">`
    + (st.copies.length ? `<button class="btn link" type="button" id="copiesForget">Take this history out</button>` : "")
    + `<button class="btn" type="submit">Close</button><button class="btn" type="button" id="copiesZip">Choose a zip…</button>`
    + `<button class="btn primary" type="button" id="copiesFolder">Choose a folder…</button></div></form>`;
  d.oncancel = null; d.onclick = null;
  // (8.37) closed while it reads: the dialog may hold another question by then, so it's left alone, and not reopened
  let stopped = false;
  d.addEventListener("close", () => { stopped = true; }, {once: true});
  const own = $("#copiesFolder"), still = () => !stopped && d.open && own.isConnected;
  // (plan 148) a whole drive can take minutes: Stop, beside the bar for as long as it looks and reads
  const hood = current, prog = $("#copiesProg");
  prog.innerHTML = `<div class="copies-bar"></div><button class="btn small" type="button" hidden>Stop</button>`;
  const [bar, halt] = prog.children;
  halt.onclick = async () => {
    halt.disabled = true; halt.textContent = "Stopping…";
    try { await api("/api/oldcopies", {hood, action: "stop"}); } catch (e) { halt.disabled = false; halt.textContent = "Stop"; toast(couldnt("stop it", e), true); }
  };
  const busy = () => { d.querySelectorAll(".ask-btns button[type=button], #copiesBk").forEach(b => b.disabled = true); halt.hidden = false; };
  const run = async (action, ids) => {
    busy();
    try {
      const r = await withProgress("copies:" + hood, bar, ids ? "Reading the backups" : "Waiting for you to choose",
                                   api("/api/oldcopies", {hood, action, ...(ids ? {ids} : {})}));
      if (r.stopped) toast("Stopped. Nothing was changed.");
      if (r.cancelled || r.stopped) return still() ? oldCopies() : undefined;
      if (still()) d.close();
      if (r.message) return toast(couldnt("read the old saves", r.message), true);
      toast(`${r.copies} old save${r.copies === 1 ? "" : "s"} read (${fmt(r.from)} to ${fmt(r.to)}): ${r.added.toLocaleString()} changes added to the Timeline`);
      if (panel) renderPanel();
      if ($("#statsview").classList.contains("show")) openStats();
    } catch (e) { if (still()) d.close(); toast(couldnt("read the old saves", e), true); }
  };
  $("#copiesFolder").onclick = () => run("folder");
  $("#copiesZip").onclick = () => run("zip");
  $("#copiesBk") && ($("#copiesBk").onclick = () => {
    const ids = [...d.querySelectorAll("[data-bk-id]:checked")].map(x => +x.dataset.bkId);
    if (!ids.length) return toast("Tick at least one backup", false);
    run("backups", ids);
  });
  $("#copiesForget") && ($("#copiesForget").onclick = async () => {
    d.close();
    const n = st.copies.length;
    if (!await sure(`Take out the history from ${n} old save${n === 1 ? "" : "s"}?`, "What the tracker read from the old saves you kept goes. The old saves themselves aren't touched, and you can read them again.", "Take it out", true)) return;
    try { const r = await api("/api/oldcopies", {hood: current, action: "forget"}); d.close(); toast(`History from ${r.removed} old save${r.removed === 1 ? "" : "s"} taken out`); if (panel) renderPanel(); if ($("#statsview").classList.contains("show")) openStats(); }
    catch (e) { toast(couldnt("take the history out", e), true); }
  });
  d.showModal();
  if (st.running) {   // (this window was closed while it looked, and opened again)
    busy();
    withProgress("copies:" + hood, bar, "Looking for copies of this neighbourhood", (async () => {
      while (still() && (await api("/api/oldcopies", {hood, action: "status"})).running) await new Promise(r => setTimeout(r, 800));
    })()).catch(() => {}).finally(() => { if (still()) oldCopies(); });
  } else $("#copiesFolder").focus();
}
document.addEventListener("click", e => { if (e.target.closest("[data-old-copies]")) oldCopies(); });

function describe(c) {
  const v = x => x === "" ? "—" : esc(x);
  if (c.field === "career" || c.field === "ltw") c = {...c, old: customName(c.old), new: customName(c.new)};
  switch (c.field) {
    case "past": case "memory": return pastText(c);
    case "picture": return `${esc(photoCaption(c) || "A photo")}<br><img class="feed-pic" src="/api/pic/${encodeURIComponent(current)}/${encodeURIComponent(c.old)}?thumb=1" alt="${esc(photoCaption(c) || "A photo from the Album")}" loading="lazy" data-pic="${esc(c.old)}" role="button" tabindex="0">`;
    case "new": return c.baby ? "New baby" : "Appeared in your save";
    case "gone": return c.new ? "Left the save (moved away, deleted or merged)" : "Came back to the save";
    case "dead": return c.new === "Yes" ? diedWords(simsByGuid().get(c.subject)) : "Came back to life";
    case "event":   // seen in the game through the Live link (bridge 3)
      if (c.old === "reload") {   // (8.35) kept as "<n> min": 802 min reads as 13 h 22 min
        const m = /^(\d+) min$/.exec(c.new || ""), after = m ? shortDur(+m[1] * 60) : c.new;
        return `Left the lot without saving${after ? ` after ${esc(after)}` : ""} <span class="hint">(seen in the game)</span>`;
      }
      if (c.old === "shrink") return `Sim Shrink visit${c.new ? ` at ${esc(c.new)}` : ""} <span class="hint">(seen in the game)</span>`;
      if (c.old === "aspiration") return `Aspiration changed: ${esc(c.new)} <span class="hint">(perhaps with Re-Nu-You)</span>`;
      if (c.old === "aspiration_free") return `Aspiration changed: ${esc(c.new)} <span class="hint">(University's free sophomore change)</span>`;
      return `${esc(c.old)}${c.new ? ": " + esc(c.new) : ""} <span class="hint">(seen in the game)</span>`;
    case "sophomore": return "Sophomore year: University's free aspiration change";
    case "goal": return `🎯 Reached their goal: <b>${esc(c.new)}</b>`;
    case "custom_ltw": return c.new ? `🎯 Custom goal ${c.old ? "changed" : "set"}: ${esc(c.new)}${c.old && c.old !== c.new ? ` (was ${esc(c.old)})` : ""}` : `Custom goal removed (was ${esc(c.old)})`;
    case "best": return c.new ? `Became best friends with ${esc(c.new)}` : `No longer best friends with ${esc(c.old)}`;
    case "crush": return c.new ? `Has a crush on ${esc(c.new)}` : `Got over their crush on ${esc(c.old)}`;
    case "love": return c.new ? `Fell in love with ${esc(c.new)}` : `No longer in love with ${esc(c.old)}`;
    case "enemy": return c.new ? `Became enemies with ${esc(c.new)}` : `Made peace with ${esc(c.old)}`;
    case "heir": return c.new ? "👑 Marked as heir" : "No longer the heir";
    case "rotation_order": return c.new === "automatic order" ? "Rotation back to the automatic order" : "Rotation order changed";
    case "note_added": return `Note added: “${esc(c.new)}”`;
    case "note_edited": return `Note edited: “${esc(c.new)}”`;
    case "note_deleted": return `Note deleted: “${esc(c.old)}”`;
    case "level": return c.new && c.old && Number(c.new) > Number(c.old) ? `Promoted to level ${v(c.new)}` : `Career level ${v(c.old)}<span class="arrow">→</span>${v(c.new)}`;
    case "age": return `Grew up: ${v(c.old)}<span class="arrow">→</span>${v(c.new)}`;
    case "partner": return c.new ? `Partner: ${v(c.new)}` : `No longer with ${v(c.old)}`;
    case "expecting": return c.new ? `Expecting ${esc(c.new)}` : `No longer expecting (${c.old === "a baby" ? "the baby was born" : "born"}, or the pregnancy ended)`;
    case "home":   // (8.44) a household's move; "" is the Family Bin
      return !c.new ? `Moved into the Family Bin from ${esc(c.old)}` : c.old ? `Moved house: ${esc(c.old)}<span class="arrow">→</span>${esc(c.new)}` : `Moved into ${esc(c.new)} from the Family Bin`;
    case "funds": { const d = Number(c.new) - Number(c.old);
      return `Family Funds ${money(c.old)}<span class="arrow">→</span>${money(c.new)} <span class="hint">(${d >= 0 ? "+" : "−"}${money(Math.abs(d))})</span>`; }
  }
  if (!c.old) return `${esc(c.label)}: ${v(c.new)}`;
  if (!c.new) return `${esc(c.label)} cleared <span class="hint">(was ${v(c.old)})</span>`;
  return `${esc(c.label)}: ${v(c.old)}<span class="arrow">→</span>${v(c.new)}`;
}
/* The timeline: changes grouped by the save they came from, game events by the play session they happened in,
   a pair's relationship changes as one line, and memories from before the tracker folded at the end. */
const REL_WORDS = {love: ["fell in love", "no longer in love"], crush: ["crush", "got over a crush"], best: ["best friends", "no longer best friends"], enemy: ["enemies", "made peace"]};
function feedGroups(changes) {
  const log = rot().log || [], groups = new Map();
  for (const c of changes) {
    let key, head;
    if (c.source === "save") { key = "s" + c.stamp; head = `Saved ${midDay(c.stamp)} ${clock(c.stamp)}`; }
    else if (c.source === "game") {
      const ses = log.find(x => c.stamp >= (x.start ?? x.end - 6 * 3600) - 60 && c.stamp <= x.end + 90);
      key = ses ? "p" + ses.end : "g" + dayName(c.stamp);
      head = ses ? `Played ${midDay(ses.end)} ${ses.start ? clock(ses.start) + "–" : ""}${clock(ses.end)} · seen in the game` : `Seen in the game · ${dayName(c.stamp)}`;
    }
    else if (c.source === "copy") { key = "c" + c.stamp; head = `From an old save you kept · ${dayName(c.stamp)}`; }
    else if (c.source === "album") { key = "a" + dayName(c.stamp); head = `Album · ${dayName(c.stamp)}`; }
    else { key = "y" + dayName(c.stamp); head = `Your changes · ${dayName(c.stamp)}`; }
    if (!groups.has(key)) groups.set(key, {head, save: c.source === "save" || c.source === "copy", unit: c.source === "album" ? "picture" : "change", rows: []});
    groups.get(key).rows.push(c);
  }
  return [...groups.values()];
}
/* One save's relationship changes between the same two Sims (both sides are logged) become one line. */
function pairRows(rows, sims) {
  const byName = new Map([...sims.values()].map(s => [fullName(s), s]));
  const pairs = new Map(), out = [];
  for (const c of rows) {
    const w = REL_WORDS[c.field], other = w && byName.get(c.new || c.old), me = sims.get(c.subject);
    if (!w || !other || !me) { out.push(c); continue; }
    const key = [me.guid, other.guid].sort().join("|") + (c.new ? "+" : "-");
    let p = pairs.get(key);
    if (!p) { p = {pair: [me, other], words: [], fields: new Set(), stamp: c.stamp, source: c.source}; pairs.set(key, p); out.push(p); }
    if (!p.fields.has(c.field)) { p.fields.add(c.field); p.words.push(w[c.new ? 0 : 1]); }
  }
  return out;
}
/* Only in a game with a known time mod (audit TM6): a hint at what may have done a change nobody played. */
function timeModNote(c) {
  const tm = data?.time_mods || {};
  if (tm.timesync && ["career", "job"].includes(c.field) && c.old && !c.new) return " (TimeSync can fire Sims who miss work)";
  if (tm.timesync && c.field === "funds") return " (may be a TimeSync payout)";
  return tm.names?.length ? " (a time mod can do this)" : "";
}
function feedRow(c, withNames, sims, inSave) {
  if (c.pair) {
    const [a, b] = c.pair;
    return `<li class="pair"><span class="faces2">${faceHtml(a)}${faceHtml(b)}</span><div class="what"><button class="who" data-open-sim="${a.guid}">${esc(a.first)}</button> &amp; `
      + `<button class="who" data-open-sim="${b.guid}">${esc(a.last && a.last === b.last ? b.first : fullName(b))}</button>${a.last && a.last === b.last ? ` ${esc(a.last)}` : ""}: ${esc(c.words.join(" · "))}</div></li>`;
  }
  const s = sims.get(c.subject);
  const who = !withNames ? "" : s ? `<button class="who" data-open-sim="${s.guid}">${esc(fullName(s))}</button> · ` : `<b>${esc(subjectName(c.subject))}</b> · `;
  const pic = !withNames ? "" : s ? faceHtml(s) : `<span class="face" aria-hidden="true">${ic(c.subject.startsWith("family:") ? "home" : "map")}</span>`;
  const when = c.source === "past" ? (c.day ? `Day ${c.day}` : "") : c.source === "template" || inSave ? "" : clock(c.stamp);
  return `<li${c.source === "past" ? ' class="past"' : ""}>${pic}<div class="what">${who}${describe(c)}${c.offscreen ? ` <span class="hint offscreen">· while their household wasn't being played${timeModNote(c)}</span>` : ""}${c.source === "you" ? '<span class="you">you</span>' : ""}${when ? `<div class="when">${when}</div>` : ""}</div></li>`;
}
/* (Part 8, P8) An album day in one row: small pictures side by side, scrolled sideways when there are many, each
   opening the big picture (← and → go through the rest). Before, each picture took a whole row. */
const photoCaption = c => /^0x[0-9a-f]+$/i.test(c.new || "") ? "" : c.new || "";   // (928) a caption the game keeps as a bare number isn't one
function albumStrip(g) {
  return `<li class="album-row"><div class="album-strip" role="group" aria-label="${esc(g.head)}">` + g.rows.map(c => {
    const who = subjectName(c.subject), cap = photoCaption(c) || "A photo";
    return `<button class="pic" type="button" data-pic="${esc(c.old)}" title="${esc(who ? `${who} · ${cap}` : cap)}"><img src="/api/pic/${encodeURIComponent(current)}/${encodeURIComponent(c.old)}?thumb=1" alt="${esc(who ? `${cap}, ${who}` : cap)}" loading="lazy"></button>`;
  }).join("") + `</div></li>`;
}
function feedHtml(changes, withNames, limit = Infinity, older = false) {   // older: the server has more after these (106)
  if (!changes.length && older) return `<p class="hint">Nothing else in the newest changes.</p><p><button class="btn small" type="button" data-feed-more>Look further back</button></p>`;   // (445) only your own notes and goals so far
  if (!changes.length) return `<div class="empty"><h2>Nothing yet</h2>Changes appear here each time you save in the game.${historyStartHtml()}</div>`;
  const sims = simsByGuid(), past = changes.filter(c => c.source === "past");
  let html = "", shown = 0, left = 0;
  for (const g of feedGroups(changes.filter(c => c.source !== "past"))) {
    if (shown >= limit) { left += g.rows.length; continue; }
    const rows = withNames ? pairRows(g.rows, sims) : g.rows;
    const n = g.rows.length;
    html += `<li class="day grp">${esc(g.head)}${n > 1 ? ` · ${n} ${g.unit === "picture" ? "photo" : g.unit}s` : ""}</li>`;   // (924) as the Album has it
    if (g.unit === "picture") { html += albumStrip(g); shown += n; continue; }
    const first = rows.slice(0, 12), more = rows.slice(12);
    html += first.map(c => feedRow(c, withNames, sims, g.save)).join("");
    if (more.length) html += `<li class="feed-more"><details><summary>And ${more.length} more from this ${g.save ? "save" : "group"}</summary><ul class="feed">${more.map(c => feedRow(c, withNames, sims, g.save)).join("")}</ul></details></li>`;
    shown += n;
  }
  html = html ? `<ul class="feed">${html}</ul>` : "";
  if (left || older) html += `<p><button class="btn small" type="button" data-feed-more>Show more${left && !older ? ` <span class="hint">(${left} older)</span>` : ""}</button></p>`;
  if (past.length) html += `<details class="fold feed-past"><summary>${past.some(c => !c.stamp) ? "Already true when the tracker started" : "Already true when the tracker first saw them"} · ${past.length}</summary>`
    + `<p class="hint">From the memories the game keeps for each Sim, in the order they happened.${past.some(c => c.day) ? " A Day is the game day it happened on, counted from the neighbourhood's first day; ones without came with the game's own families." : " The game doesn't keep their dates."}</p>`
    + `<ul class="feed">${past.map(c => feedRow(c, withNames, sims, false)).join("")}</ul></details>`;
  return html;
}
/* The Timeline's filters: what kind of change, and which household. */
const FEED_KINDS = [["all", "All"], ["fam", "Whole households"], ["life", "Life events"], ["love", "Love"], ["money", "Money"], ["game", "Seen in the game"], ["you", "Your changes"]];
function feedKind(c) {
  if (c.source === "game") return "game";
  if (c.source === "past") return pastKind(c);
  if (c.source === "you") return "you";
  if (c.field === "funds") return "money";
  if (REL_WORDS[c.field] || c.field === "partner") return "love";
  if (c.subject.startsWith("family:") || ["household", "gone", "new", "rotation_order"].includes(c.field)) return "fam";
  return "life";
}
const feedFamSet = () => { const fam = (panel.feedFam ?? "") !== "" && famById(+panel.feedFam); return fam ? new Set(fam.members.concat("family:" + fam.id)) : null; };
const feedKeep = () => { const k = panel.feedKind || "all", inFam = feedFamSet(), words = searchWords(panel.feedQ || "");
  return c => (k === "all" || feedKind(c) === k) && (!inFam || inFam.has(c.subject)) && feedHit(c, words); };
const feedList = () => (panel.feed || []).filter(feedKeep());
/* The next older changes, added to the ones already here, until there's more to show than fits (or none are left). */
async function feedOlder() {
  const shown = panel, hood = current, had = feedList().length, end = Date.now() + 4000;
  while (panel === shown && current === hood && shown.feedOlder && feedList().length < Math.max(had + 1, shown.feedLimit || 120) && Date.now() < end) {
    const r = await api(`/api/hood/${encodeURIComponent(hood)}/history?limit=1500&pics=1&before=${shown.feedOlder.join(",")}`);
    shown.feed = shown.feed.concat(r.changes); shown.feedOlder = r.older;
  }
}
function recentBody() {
  const k = panel.feedKind || "all", fid = panel.feedFam ?? "";
  const homes = data.families.filter(f => f.household && f.members.length).sort((a, b) => a.name.localeCompare(b.name));
  $("#dBody").innerHTML = `<div class="feed-bar"><div class="chips" role="group" aria-label="Show">`
    + FEED_KINDS.map(([id, label]) => `<button type="button" class="chip-btn" data-feed-kind="${id}" aria-pressed="${id === k}">${label}</button>`).join("") + `</div>`
    + `<label class="feed-fam">Household <select id="feedFam"><option value="">Everyone</option>${homes.map(f => opt(f.id, famLabel(f), String(f.id) === String(fid))).join("")}</select></label>`
    + `<label class="feed-fam">Find <input type="search" id="feedQ" placeholder="A name or a word" value="${esc(panel.feedQ || "")}"></label>`
    + `<details class="menu sim-more feed-more"><summary class="btn small" aria-label="More for the Timeline" title="More">⋯</summary><div class="menu-panel">`
    + `<button type="button" class="menu-item" data-old-copies>Add history from old saves you kept<small>Played ${esc(data.name)} before the tracker? Read the old saves you kept</small></button></div></details></div><div id="feedList">${feedListHtml()}</div>`;
}
/* The list under the filters: drawn on its own while a search is typed, so the box keeps the keyboard. */
function feedListHtml() {
  const k = panel.feedKind || "all", fid = panel.feedFam ?? "", q = (panel.feedQ || "").trim();
  const fam = fid !== "" && famById(+fid), list = feedList();
  const before = (panel.pastFeed || []).filter(feedKeep());   // (234) the same choices hold for what's from before the tracker
  return (list.length ? feedHtml(list, true, panel.feedLimit || 120, !!panel.feedOlder)
      : panel.feedOlder ? `<div class="empty"><h2>Nothing in the newest changes</h2>There are older ones to look through.<p><button class="btn small" type="button" data-feed-more>Look further back</button></p></div>`
      : before.length ? `<div class="empty"><h2>Nothing since the tracker started</h2>What your Sims remember from before is below.</div>`
      : `<div class="empty"><h2>Nothing to show</h2>${q ? `Nothing in the Timeline matches “${esc(q)}”.` : k === "all" && !fam ? "Nothing has changed yet." : "Nothing like that has changed yet."}${k !== "all" ? " Choose All to see every kind of change." : ""}${fam ? " Choose Everyone under Household to see every household." : ""}${historyStartHtml()}</div>`)
    + beforeTrackerHtml(before);
}
/* The Timeline's "Before the tracker" (H3): births, deaths, marriages and moves the game remembers from before the
   tracker started, by household, parents before their children, each Sim's in the game's own order. */
function beforeTrackerHtml(rows) {
  const fromTpl = rows.filter(c => c.source === "template");
  rows = rows.filter(c => c.source !== "template");
  return beforeLivesHtml(rows) + (fromTpl.length ? `<details class="fold feed-past feed-tpl"><summary>Since ${esc(data.name)} was new · ${fromTpl.length}</summary>`
    + `<p class="hint">What changed between the game's own original copy of ${esc(data.name)} and the tracker's first reading: babies born to its own Sims, deaths, marriages and moves. Sims who moved in aren't listed: they can't be told apart from the families the expansion packs add when a neighbourhood is first opened. The order and dates in between aren't known.</p>`
    + `<ul class="feed">${fromTpl.map(c => feedRow(c, true, simsByGuid(), false)).join("")}</ul></details>` : "");
}
function beforeLivesHtml(rows) {
  if (!rows.length) return "";
  const sims = simsByGuid(), depth = new Map();
  const gen = (g, seen = new Set()) => {
    if (depth.has(g)) return depth.get(g);
    if (seen.has(g)) return 0;
    seen.add(g);
    const ps = (sims.get(g)?.tree?.parents || []).filter(p => sims.has(p));
    const d = ps.length ? 1 + Math.max(...ps.map(p => gen(p, seen))) : 0;
    depth.set(g, d);
    return d;
  };
  const home = g => { const s = sims.get(g); return s?.household || s?.last || "Others"; };
  const bySim = new Map();
  for (const c of rows) { if (!bySim.has(c.subject)) bySim.set(c.subject, []); bySim.get(c.subject).push(c); }
  const order = [...bySim.keys()].sort((a, b) => home(a).localeCompare(home(b)) || gen(a) - gen(b)
    || (sims.get(a)?.first || "").localeCompare(sims.get(b)?.first || "") || a.localeCompare(b));
  // within a household, by game day (H7): the undated first, each Sim's in the game's order. Not across households:
  // whether they all share one day count isn't known.
  const homes = new Map();
  order.forEach((g, i) => bySim.get(g).forEach((c, j) => { if (!homes.has(home(g))) homes.set(home(g), []); homes.get(home(g)).push([c.day || 0, i, j, c]); }));
  let html = "";
  for (const [name, list] of homes) {
    html += `<li class="day grp">${esc(name)}</li>` + list.sort((x, y) => x[0] - y[0] || x[1] - y[1] || x[2] - y[2]).map(x => feedRow(x[3], true, sims, false)).join("");
  }
  const dated = rows.some(c => c.day);
  return `<details class="fold feed-past feed-before"><summary>Before the tracker · ${rows.length}</summary>`
    + `<p class="hint">Births, deaths, marriages and moves from before the tracker started, by household, from the memories the game keeps. `
    + (dated ? `In each household they're in game-day order (a Day counts from the neighbourhood's first day); those without a day came with the game's own families.</p>`
             : `The game doesn't keep their dates, so each Sim's are in the order they happened.</p>`)
    + `<ul class="feed">${html}</ul></details>`;
}
/* The Timeline's Play sessions tab (Rotation's Play log until 8.50): each session, newest first. */
function playSessionsBody() {
  const r = rot(), body = $("#dBody");
  const log = r.log || [];
  let day = "";
  body.innerHTML = log.length ? `<ul class="feed">` + log.map(x => {
    const f = famById(x.fam), d = dayName(x.end), head = d !== day ? `<li class="day">${d}</li>` : "";
    day = d;
    return head + `<li><span class="face icon" aria-hidden="true" style="font-size:18px">${ic("home")}</span><div class="what"><button class="who" data-act="family" data-id="${x.fam}">${esc(f?.name || "A household")}</button>`
      + ` · ${[x.days != null ? daysTxt(x.days) : "", x.secs ? shortDur(x.secs) : ""].filter(Boolean).join(" · ") || "played"}`
      + `<div class="when">${x.start ? `${clock(x.start)} – ` : "saved "}${clock(x.end)}${x.round ? ` · round ${x.round}` : ""}</div></div></li>`;
  }).join("") + `</ul>` : `<div class="empty"><h2>No play sessions yet</h2>Each time you play a household and save, it's listed here: when, for how long, and how many Sim days.${historyStartHtml()}</div>`;
}
const PLAY_SESSIONS = `<p class="hint">When you played, and for how long: <button class="btn link small" type="button" data-timeline="log">Play sessions</button>, in the Timeline.</p>`;
document.addEventListener("click", e => { const b = e.target.closest("[data-timeline]"); if (b) openPanel({kind: "recent", tab: b.dataset.timeline}); });
async function renderRecentPanel() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("history")}</span><div class="d-title"><h2 id="dName">Timeline</h2><p>${panel.tab === "log" ? "When you played" : "Everything that changed in"} ${esc(data.name)}, newest first</p></div>` + closeBtn;
  $("#dActions").innerHTML = "";
  setTabs([["feed", "Your Sims"], ["log", "Play sessions", (rot().log || []).length]]);
  if (panel.tab === "log") return playSessionsBody();
  if (panel.feed && panel.feedAt === data.stamp) return recentBody();
  $("#dBody").innerHTML = loadingHtml();
  const shown = panel, hood = current, at = data.stamp, gone = () => panel !== shown || current !== hood;   // switched meanwhile (PG4)
  try {
    const [{changes, older}, past] = await Promise.all([api(`/api/hood/${encodeURIComponent(hood)}/history?limit=1500&pics=1`),
      api(`/api/hood/${encodeURIComponent(hood)}/history?past=events`).catch(() => null)]);   // a bonus: the Timeline shows without it
    if (gone()) return;
    panel.feed = changes; panel.feedOlder = older; panel.pastFeed = past?.changes || []; panel.feedAt = at; if (panel.tab === "feed") recentBody();   // a new save loads it afresh
  } catch (e) { if (!gone() && panel.tab === "feed") $("#dBody").innerHTML = errorCard("Couldn't load the Timeline", e, () => !gone() && renderRecentPanel()); }
}
$("#dBody").addEventListener("click", e => {
  if (panel?.kind !== "recent") return;
  const k = e.target.closest("[data-feed-kind]");
  if (k) { panel.feedKind = k.dataset.feedKind; panel.feedLimit = 120; const want = `[data-feed-kind="${k.dataset.feedKind}"]`; return Promise.resolve(renderRecentPanel()).then(() => refocus(want)); }
  if (e.target.closest("[data-feed-more]")) {   // (8.35) the keyboard goes on to the first row that wasn't there before
    const n = $("#dBody ul.feed")?.children.length || 0;
    panel.feedLimit = (panel.feedLimit || 120) * 2;
    const b = e.target.closest("[data-feed-more]");
    b.disabled = true;
    feedOlder().catch(err => toast(couldnt("load the older changes", err), true)).then(() => panel?.kind === "recent" && renderRecentPanel()).then(() => { const li = $("#dBody ul.feed")?.children[n]; if (li) { li.tabIndex = -1; li.focus(); } });
  }
});
$("#dBody").addEventListener("change", e => { if (e.target.id === "feedFam" && panel?.kind === "recent") { panel.feedFam = e.target.value; panel.feedLimit = 120; Promise.resolve(renderRecentPanel()).then(() => refocus("#feedFam")); } });
let feedTimer = 0;
$("#dBody").addEventListener("input", e => {
  if (e.target.id !== "feedQ" || panel?.kind !== "recent") return;
  panel.feedQ = e.target.value; panel.feedLimit = 120;
  clearTimeout(feedTimer);
  feedTimer = setTimeout(() => { if (panel?.kind === "recent" && $("#feedList")) $("#feedList").innerHTML = feedListHtml(); }, 150);
});
$("#recentBtn").onclick = () => hasData() && openPanel({kind: "recent", feedFam: lookFam()});

/* ---------- birthdays ---------- */
function upcomingBirthdays() {
  const sims = simsByGuid(), out = [];
  for (const f of data.families) {
    if (!f.household) continue;
    for (const g of f.members) {
      const s = sims.get(g), b = s && bday(s);
      if (b) out.push({s, b, fam: f});
    }
  }
  return out.sort((x, y) => x.b.days - y.b.days || x.s.first.localeCompare(y.s.first));
}
/* Rotation's Birthdays tab: who grows up next. */
function birthdaysBody() {
  const list = upcomingBirthdays();
  const groups = [["Very soon", x => x.b.days <= 2], ["This week", x => x.b.days > 2 && x.b.days <= 7], ["Later", x => x.b.days > 7]];
  $("#dBody").innerHTML = (list.length ? groups.map(([label, test]) => {
      const items = list.filter(test);
      return items.length ? `<h3 class="sec">${label}</h3>` + items.map(({s, b, fam}) => `<div class="bd-row">${faceHtml(s)}<div><button class="simlink" data-open-sim="${s.guid}">${esc(fullName(s))}</button>`
        + `<small>${esc(s.age)} → ${esc(b.next)} · ${esc(fam.name)} household${fam.lot ? "" : " (Family Bin)"}</small></div>`
        + `<span class="bd-days">${b.days ? `${b.days}<small> day${b.days === 1 ? "" : "s"}</small>` : "now"}</span></div>`).join("") : "";
    }).join("") : `<div class="empty"><h2>No birthdays to show</h2>The game hasn't recorded an age bar for anyone in a household here. Play a household and save, and birthdays appear.</div>`)
    + `<p class="hint">Days are Sim days from each Sim's age bar. ${offSeen() ? "A mod seems to age some households here while nobody plays them, so these can change between your turns." : "Sims only age while their household is being played, so Family Bin households stay as they are."}</p>`;
}

/* ---------- health check ---------- */
let healthSummary = {hoods: {}, locations: {}, waiting: []}, healthFailed = false;
async function loadHealth() {
  try { healthSummary = await api("/api/health"); healthFailed = false; }
  catch { healthFailed = true; updateBadges(); return; }
  renderHoods();
  updateBadges();
}
/* Problems for the badge: warnings you haven't hidden. "Worth knowing" and "came with the game" never count. */
function healthProblems() {
  const h = healthSummary.hoods[current] || {};
  const titles = h.warn_titles || Array(h.warn || 0).fill("");
  return titles.filter(t => !isHidden("hood:" + current, t)).length
    + (healthSummary.locations[curLoc] || []).filter(f => f.level === "warn" && !isHidden("loc:" + curLoc, f.title)).length;
}
/* A side bar button's tooltip: what the tool is (and its status), then its key as Settings has it: "(R)", "(Alt+R)" or none.
   The key is read from the button's own <kbd>, so this works before the shortcut list is set up. */
function railTip(id, text) {
  const b = document.getElementById(id); if (!b) return;
  const k = b.querySelector("kbd")?.textContent, mode = store.get("keysOn", "on");
  b.title = text + (k && mode !== "off" ? ` (${mode === "alt" ? "Alt+" : ""}${k})` : "");
}
function railTips() {
  for (const b of document.querySelectorAll(".rail-item[id]")) {
    if (!b.dataset.tip) b.dataset.tip = b.title.replace(/\s*\([A-Z]\)$/, "");
    if (!["healthBtn", "rotBtn", "liveBtn"].includes(b.id)) railTip(b.id, b.dataset.tip);
  }
  const key = {on: "  (/)", alt: "  (Alt+/)"}[store.get("keysOn", "on")] || "";   // (927) not offered where it's off
  $("#q").placeholder = "Search or find anything…" + key;
  updateBadges(); if (data) liveRail();
}
function updateBadges() {
  if (!data) return;
  const n = healthProblems();
  $("#healthBadge").textContent = healthFailed ? "?" : n || "";
  railTip("healthBtn", "Looks for damage in this neighbourhood's save" + (healthFailed ? ": couldn't read it, open to try again"
    : n ? `: ${n} problem${n > 1 ? "s" : ""} worth a look` : ": no problems found"));
  const nx = famById(rot().up_next);
  $("#rotNext").textContent = nx ? "▶ " + nx.name : "";
  railTip("rotBtn", nx ? `Which household to play next: the ${nx.name} household` : "Which household to play next, and how long to play them");
  // (8.37, item 12) the count stays on Rotation's Birthdays tab: on the Rotation button it read as households waiting
  $("#rotBadge").textContent = ""; $("#rotBadge").title = "";
}
/* Findings you've said you know about ("I know, hide this"): kept on this computer, per neighbourhood or game folder. */
const healthHidden = () => store.get("healthHidden", {});
const isHidden = (where, title) => (healthHidden()[where] || []).includes(title);
function setHidden(where, title, hide) {
  const h = healthHidden(), list = new Set(h[where] || []);
  hide ? list.add(title) : list.delete(title);
  h[where] = [...list];
  store.set("healthHidden", h);
}
function findingHtml(f, where, hidden) {
  const btn = f.level === "warn" && where
    ? `<button class="btn small" type="button" data-h-hide="${esc(where)}" data-title="${esc(f.title)}">${hidden ? "Show again" : "I know, hide this"}</button>` : "";
  return `<div class="finding ${hidden ? "info" : f.level}"><h4>${esc(f.title)}${f.shipped ? '<span class="tag grey">came with the game</span>' : ""}</h4>`
    + `<div class="f-detail">${esc(f.detail)}${moreHtml(f.more)}</div>${f.advice || f.live ? `<p class="advice">${esc(f.advice || "")}${f.live ? `${f.advice ? " " : ""}${gmLiveLink()}` : ""}</p>` : ""}`
    + (f.names && f.names.length ? `<p class="who">Sims: ${f.names.map(esc).join(", ")}</p>` : "") + btn + `</div>`;
}
async function renderHealthPanel() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("shield_checkmark")}</span><div class="d-title"><h2 id="dName">Save check</h2><p>Looks for damage in ${esc(data.name)}'s save. It only reads your files.</p></div>` + closeBtn;
  $("#dActions").innerHTML = `<button class="btn small" type="button" data-h-backup>Back up now</button> <button class="btn small" type="button" id="ccAll">Open the Downloads check</button>`;
  setTabs([]);
  const again = panel.healthOf === current && $("#dBody .h-result");   // after a save: the last answer stays, scrolled where it was
  // each fold by its own key (a More about this by its text), so opening one doesn't reopen them all (review of 65f6975)
  const foldKey = d => d.dataset.moreKey ? "more:" + d.dataset.moreKey : d.className;
  const keep = again ? {top: $("#dBody").scrollTop, open: [...$("#dBody").querySelectorAll("details[class]")].filter(d => d.open).map(foldKey)} : null;
  if (again) $("#dBody").insertAdjacentHTML("afterbegin", `<p class="hint h-again" role="status">Checking again…</p>`);
  else $("#dBody").innerHTML = loadingHtml("Checking");
  let res, bk = null, fb = null, stab = null;
  const shown = panel, hood = current, gone = () => panel !== shown || current !== hood;   // switched meanwhile (PG4)
  const hInst = hoods.find(h => h.id === hood)?.instance;
  try { [res, , bk, fb] = await Promise.all([api(`/api/hood/${encodeURIComponent(hood)}/health`), loadHealth(),
                                          api(`/api/hood/${encodeURIComponent(hood)}/backups`).catch(() => null),
                                          api(`/api/hood/${encodeURIComponent(hood)}/firstborn`).catch(() => null)]);
        stab = hInst == null ? null : stabCache[hInst] || await stabLoad(hInst).catch(() => null); }
  catch (e) { if (!gone()) { panel.healthOf = null; $("#dBody").innerHTML = errorCard("Couldn't run the Save check", e, () => !gone() && renderHealthPanel()); } return; }
  if (gone()) return;
  if (fb) fbState[current] = fb;
  const hk = "hood:" + current, lk = "loc:" + curLoc;
  const all = (res.findings || []).map(f => [f, hk]).concat((healthSummary.locations[curLoc] || []).concat(fb?.install ? [fbFinding(fb)] : [], sameDnaFinding()).map(f => [f, lk]));
  const problems = all.filter(([f, w]) => f.level === "warn" && !isHidden(w, f.title));
  const hidden = all.filter(([f, w]) => f.level === "warn" && isHidden(w, f.title));
  const knowing = all.filter(([f]) => f.level !== "warn");
  const waiting = (healthSummary.waiting || []).includes(current);
  let html = `<div class="h-result" hidden></div>`
    + (waiting ? `<div class="banner" role="status">${ic("info")} <div>You saved while the game was open. The check runs again by itself when you close the game.</div></div>` : "");
  html += res.findings === null
    ? `<div class="banner">${ic("info")} <div>${esc(data.name)} hasn't been checked yet. It's checked each time you save it in the game.</div></div>`
    : problems.length
      ? `<div class="banner" role="status">⚠ <div><b>${problems.length} problem${problems.length > 1 ? "s" : ""} worth a look.</b> Nothing here stops you playing, but back up before changing anything.</div></div>`
      : `<div class="banner good">✓ <div><b>No problems found</b> in ${esc(data.name)}.</div></div>`;
  const facts = [];
  if (bk) facts.push(bk.backups.length ? `Last backup: ${when(bk.backups[0].made)}.` : `No backup of ${esc(data.name)} yet.`);
  if (data.saved_by) facts.push(`Last saved by ${esc(data.saved_by.game)}${data.saved_by.version ? ` (version ${esc(data.saved_by.version)})` : ""}.`);
  if (res.checked) facts.push(`Checked ${when(res.checked)}.`);
  if (facts.length) html += `<p class="hint">${facts.join(" ")}</p>`;
  const crash = stabRecent(stab);
  if (crash && (crash.prefix ? hood.split("~")[1] === crash.prefix : crash.visit?.home === hood))   // (P2: a crash dump by its Live link visit, P15)
    html += `<p class="hint h-crash">The game crashed in ${esc(data.name)} ${esc(stabDay(crash.t))}. <button class="btn link small" type="button" data-h-stab="${hInst}">Why it crashed</button></p>`;
  html += `<h3 class="sec">Problems <span class="count">${problems.length}</span></h3>`
    + (problems.length ? problems.map(([f, w]) => findingHtml(f, w, false)).join("") : `<p class="hint">None.</p>`);
  if (knowing.length) html += `<h3 class="sec">Worth knowing <span class="count">${knowing.length}</span></h3>` + knowing.map(([f, w]) => findingHtml(f, w, false)).join("");
  if (hidden.length) html += `<details class="h-hidden"><summary><h3 class="sec">Hidden by you <span class="count">${hidden.length}</span></h3></summary>`
    + hidden.map(([f, w]) => findingHtml(f, w, true)).join("") + `</details>`;
  html += offscreenHtml();
  html += `<p class="hint">Sims' hair, clothes or accessories missing from Downloads are checked in the Downloads check. <button class="btn link small" type="button" data-sims-cc-open>Sims' missing custom content</button></p>`;
  html += `<details class="h-about"><summary>About the Save check</summary>
    <p class="hint">It looks for the usual signs of a damaged neighbourhood: missing or duplicate Sims, broken family trees and
    leftovers from Sims removed with outside tools. It only reads your files. EA's own neighbourhoods come with a few leftovers,
    so they're compared with the game's original copy and marked <i>came with the game</i>.</p>
    <p class="hint">Before fixing anything yourself, close the game and back up. If a save goes wrong, you can go back to a backup in Versions &amp; backups.</p></details>`;
  $("#dBody").innerHTML = html;
  panel.healthOf = hood;
  if (bk?.busy) {   // a backup still running after a redraw: its bar again, and no second Back up now (review of 8617a8e)
    $("#dActions [data-h-backup]")?.setAttribute("disabled", "");
    if (!$("#dActions [data-backup-prog]")) $("#dActions").insertAdjacentHTML("beforeend", backupProgHtml(hood, bk.progress));
  }
  if (keep) {
    $("#dBody").querySelectorAll("details[class]").forEach(d => { if (keep.open.includes(foldKey(d))) d.open = true; });
    $("#dBody").scrollTop = keep.top;
  }
}
$("#drawer").addEventListener("click", async e => {
  if (panel?.kind !== "health") return;
  const h = e.target.closest("[data-h-hide]");
  if (h) {
    const hide = h.textContent !== "Show again", same = () => [...$("#dBody").querySelectorAll("[data-h-hide]")].filter(b => b.textContent === h.textContent && b.checkVisibility());
    const at = same().indexOf(h);
    setHidden(h.dataset.hHide, h.dataset.title, hide); updateBadges();
    toast(hide ? "Hidden. It's under Hidden by you" : "Shown again");
    await renderHealthPanel();
    const a = document.activeElement;
    if (panel?.kind !== "health" || (a !== $("#dBody") && $("#dBody").contains(a))) return;
    // (8.35) the redraw took the button away: the keyboard goes to the next finding's, or the Problems heading
    const next = same()[at], head = [...$("#dBody").querySelectorAll("h3.sec")].find(x => x.textContent.startsWith("Problems"));
    if (next) next.focus(); else if (head) { head.tabIndex = -1; head.focus(); }
    return;
  }
  if (e.target.closest("[data-h-backup]")) {
    backupKey = !!document.activeElement?.matches(BACKUP_BTN);
    try {
      let r = await api(`/api/backup/${encodeURIComponent(current)}`, {});
      if (r.game && await sure("Back up while the game is open?", "A backup is safest with the game closed, or at least not while it's saving.", "Back up anyway"))
        r = await api(`/api/backup/${encodeURIComponent(current)}`, {anyway: true});
      if (r.started) {
        const b = e.target.closest("[data-h-backup]");   // the bar below says it (no message over it)
        b.disabled = true;
        if (!$("#dActions [data-backup-prog]")) $("#dActions").insertAdjacentHTML("beforeend", backupProgHtml(current, 0));
        watchBackup(current); backupKeys();
      }
      if (r.busy) toast("A backup is already being made");
    } catch (err) { toast(couldnt("back up", err), true); }
  }
});
$("#healthBtn").onclick = () => hasData() && openPanel({kind: "health"});
/* Brothers and sisters with identical genes, both born since the tracker started watching: the sign that the
   First-Born fix isn't working (without it, the first baby after loading copies the couple's first child). Nothing
   is shown when there are none. Identical twins aren't a thing in The Sims 2: twins roll their genes separately. */
function sameDnaFinding() {
  const sims = data.sims.filter(s => !s.species && s.genes && Object.keys(s.genes).length);
  const start = Math.min(...data.sims.map(s => s.first_seen || Infinity));
  const born = sims.filter(s => s.first_seen > start + 60 && s.tree?.parents?.length === 2);
  const key = s => JSON.stringify(Object.keys(s.genes).sort().map(k => [k, s.genes[k]]));
  const byParents = new Map();
  for (const s of born) {
    const p = [...s.tree.parents].sort().join("+");
    byParents.set(p, [...(byParents.get(p) || []), s]);
  }
  const pairs = [];
  for (const kids of byParents.values())
    for (let i = 0; i < kids.length; i++) for (let j = i + 1; j < kids.length; j++)
      if (key(kids[i]) === key(kids[j])) pairs.push([kids[i], kids[j]]);
  if (!pairs.length) return [];
  return [{level: "warn", title: "Your First-Born fix may not be active", names: pairs.map(([a, b]) => `${fullName(a)} and ${fullName(b)}`),
    detail: "These brothers and sisters, born since the tracker started watching, have exactly the same genes. That's what First-Born Syndrome does when no fix is working.",
    advice: "Check that TS2 Extender (or Sims2RPC) is installed for this game and that you start the game the way it needs. Babies has the links."}];
}
/* One Health check row: is a First-Born Syndrome fix installed in the game that plays this neighbourhood? */
function fbFinding(fb) {
  if (fb.blocked && fb.fix === "extender") return {level: "info", title: "TS2 Extender is installed", names: [],
    detail: fb.blocked, advice: "Undo in the Live panel takes the install out.", live: true};
  if (fb.blocked && !fb.fix) return {level: "info", title: "First-Born fix: not found", names: [],
    detail: "Without a fix, the first baby born each time you load the game copies the couple's first child (same colours and face). " + fb.blocked,
    advice: "Sims2RPC (Babies has the link) fixes it when you start the game with Sims2RPC.exe."};
  if (fb.fix === "extender" && fb.warn) return {level: "info", title: gmRiskTitle(fb.warn), names: [],
    detail: "TS2 Extender is installed, so every baby's genes are chosen afresh. " + sentences(fb.warn)[0], more: sentences(fb.warn).slice(1).join(" "),
    advice: "Undo in the Live panel takes it out.", live: true};
  if (fb.fix === "extender") return {level: "info", title: `TS2 Extender ${fb.note?.installed || "(version unknown)"}`, names: [],
    detail: "TS2 Extender is installed, so every baby's genes are chosen afresh." + (fb.note?.kind === "update" ? ` Version ${fb.note.latest} is out: Live updates it.` : ""),
    advice: fb.note?.installed ? "" : "The Live panel can check for the latest version, or reinstall it.", live: true};
  const found = fb.fix ? (fb.fix === "official" ? "fixed in your game's version" : fb.fix === "manual" ? "you've said it's fixed another way" : (FB_NAME[fb.fix] || "A fix") + " found") : "";
  return {level: "info", title: `First-Born fix: ${found ? "found" : "not found"}`, names: [],
    detail: found ? `${found[0].toUpperCase() + found.slice(1)}, so every baby's genes are chosen afresh.`
      : "Without a fix, the first baby born each time you load the game copies the couple's first child (same colours and face).",
    advice: found ? (fb.fix === "rpc" ? "Its author now recommends TS2 Extender, which works without a launcher: Live can switch you over." : "")
      : "Install TS2 Extender, a free game fix: Live can do it for you.", live: !found || fb.fix === "rpc"};
}
/* The custom content panel's "Game mods" list: mod files in the game's own program folder (not Downloads). */
function ccGameModsHtml(gm) {
  if (!gm?.install) return "";
  const fix = gm.fix ? `First-Born fix: ${gm.fix === "official" ? "fixed in your game's version" : gm.fix === "manual" ? "you've said it's fixed another way" : FB_NAME[gm.fix] + " found"}`
    : "First-Born fix: not found (see Babies)";
  return `<section class="cc-group" id="ccGm"><h3>Game mods (in the game's program folder) <span class="count">${gm.mod_files.length}</span></h3>`
    + `<p>Mods that go next to the game's program instead of in Downloads. ${esc(fix)}.</p>`
    + (gm.mod_files.length ? `<ul>${gm.mod_files.map(f => `<li><code>${esc(f.name)}</code>${gmPluginHtml(gm, f.name, "TSBin")} <small class="hint">${esc(when(f.modified))}</small></li>`).join("")}</ul>` : `<p class="hint">None found.</p>`)
    + gmModsFolderHtml(gm)
    + gmRecommendedHtml(gm) + gmFixerHtml(gm)
    + `<p class="hint">Listed from <code>${esc(gm.tsbin || "")}</code>: the tracker only reads the files there to know them, except when you ask it to install, update or undo TS2 Extender.</p></section>`;
}
/* (I-GF2, I-CC9) A mod program file the tracker knows (gamemods.PLUGINS): its name, and a warning when it's made for
   another edition or TS2 Extender already does its job. */
function gmPluginHtml(gm, file, where) {
  const p = (gm.plugins || []).find(x => x.file === file && x.where === where);
  if (!p) return "";
  return `: ${esc(p.name)} by ${esc(p.author)}${p.version ? ` (${esc(p.version)})` : " (another version)"}`
    + (p.status === "other_edition" ? ` <span class="tag warn">made for another edition</span> <small class="hint">⚠ It's ${esc(p.why)} Move it out of the game's program folder with the game closed.</small>`
      : p.status === "extender_has" ? ` <small class="hint">${esc(p.why)}</small>` : "");
}
/* Known mod program files in TSBin\mods (where Sims2RPC loads them), which the list above doesn't include. */
function gmModsFolderHtml(gm) {
  const ps = (gm.plugins || []).filter(p => p.where !== "TSBin");
  return ps.length ? `<p>In the <code title="TSBin\\mods">mods</code> folder next to the game:</p><ul>${ps.map(p => `<li><code>${esc(p.file)}</code>${gmPluginHtml(gm, p.file, p.where)}</li>`).join("")}</ul>` : "";
}
/* TS2 Extender's installed version, as surely as the tracker knows it (7.60: a self-installed older build's file
   also says 1.0, so the number alone misled; checking the file against the latest release's settles it). */
function gmVersionHtml(n) {
  if (n.file_check === "latest") return `Installed: version <b>${esc(n.installed)}</b>, the latest release.`;
  if (n.file_check === "different") return `<b>Installed, but not the latest release.</b> ${n.installed ? `Its file says ${esc(n.installed)}, but it` : "It"} isn't the latest release's file.`;
  if (!n.installed) return "Installed (version unknown).";
  if (n.version_from === "tracker") return `Installed: version <b>${esc(n.installed)}</b> (installed by the tracker).`;
  return `Installed: its file says version <b>${esc(n.installed)}</b>. Check for the latest version to be sure it's that release.`;
}
/* The Live link didn't start the last time the game ran (7.60). */
function gmSilentHtml(br) {
  return br?.installed && br.silent ? `<div class="banner" role="alert">⚠ <div><b>The Live link didn't start the last time you played</b> (${esc(when(br.silent))}). This usually means TS2 Extender is an older version, or isn't loading. Check for the latest version and update it, then restart the game.</div></div>` : "";
}
/* (Part 8, P7) TS2 Extender's install, update and Undo are in the Live panel only: elsewhere, a link there. */
const gmLiveLink = (t = "Open in Live") => `<button class="btn link small" type="button" data-gm="manage">${t}</button>`;
/* One line at the top of the Downloads check and in Settings: TS2 Extender and the Live link, with a way to Live. */
function gmStatusHtml(gm) {
  if (!gm?.install) return "";
  // (review of 8617a8e) what needs the player is said here too, not only in Live
  const stop = gm.interrupted ? `<div class="banner gm-status" role="alert">⚠ <div>A TS2 Extender change was interrupted: finish putting it back in Live. ${gmLiveLink()}</div></div>` : "";
  if (gm.blocked && gm.extender) return stop + `<div class="banner gm-status" role="alert">⚠ <div>TS2 Extender is installed but doesn't work with this copy: undo it in Live. ${gmLiveLink()}</div></div>`;
  if (gm.blocked) return stop + `<div class="banner gm-status" role="status">⚠ <div>TS2 Extender can't be installed by the tracker on this copy. Live says why. ${gmLiveLink()}</div></div>`;
  if (stop) return stop;
  const n = gm.note || {}, br = gm.bridge || {};
  const ext = !gm.extender ? "TS2 Extender: not installed"
    : n.file_check === "latest" ? `TS2 Extender ${esc(n.installed)} (latest)`
    : n.file_check === "different" ? "TS2 Extender: not the latest release"
    : n.installed ? `TS2 Extender: its file says ${esc(n.installed)}` : "TS2 Extender: version unknown";
  const live = !gm.extender ? "" : !br.installed ? " · Live link off"
    : br.silent ? " · Live link didn't start last time"
    : br.live?.seen ? ` · Live link on, last heard ${esc(when(br.live.seen))}` : " · Live link on, not heard from the game yet";
  const warn = gm.extender && (n.file_check === "different" || n.kind === "update" || br.silent);
  return `<div class="banner${warn ? "" : " good"} gm-status" role="${warn ? "alert" : "status"}">${warn ? "⚠" : "✓"} <div>${ext}${live}. Install, update and Undo are in Live. ${gmLiveLink()}</div></div>`;
}
/* A copy TS2 Extender stopped starting once (gamemods.TRIED) or one it hasn't been tried with (gamemods.UNTESTED). */
const gmTried = w => /\bwas tried on\b/.test(w || "");
/* (Part 8, P1) A long note in plain text: its first two sentences, the rest behind More about this. */
const sentences = t => String(t || "").split(/(?<=[.!?])\s+(?=[A-Z])/).filter(Boolean);
const moreHtml = rest => { if (!rest) return ""; const k = String(rest).slice(0, 80);
  return ` <details class="more" data-more-key="${esc(k)}"${moreOpen.has(k) ? " open" : ""}><summary>More about this</summary><span>${esc(rest)}</span></details>`; };
const shortMoreHtml = (text, n = 2) => { const s = sentences(text); return esc(s.slice(0, n).join(" ")) + moreHtml(s.slice(n).join(" ")); };
const gmRiskTitle = w => gmTried(w) ? "TS2 Extender stopped this copy starting once" : "TS2 Extender hasn't been tried with this copy";
/* TS2 Extender: what the tracker can do for this game (install, update, undo, the bridge). */
function gmManageHtml(gm, setupShown) {   // setupShown: Live's set-up card above already has the Live link's step
  if (!gm?.install || !gm.location) return "";
  const n = gm.note || {}, br = gm.bridge || {}, b = (act, t, extra = "") => `<button class="btn small" type="button" data-gm="${act}"${extra}${act === "doit" && gmBusy ? " disabled" : ""}>${t}</button>`;
  let h = `<div class="gm-prog" role="status">${gmBusy ? gmProgNow : ""}</div><h4>TS2 Extender</h4>`;
  if (gm.interrupted) h += `<div class="banner" role="alert">⚠ <div>A TS2 Extender change was interrupted. ${b("finish", "Finish putting it back")}</div></div>`;
  if (gm.blocked) {   // the tracker can't install it on this copy: nothing to install, only Undo if it's there
    h += `<div class="banner" role="${gm.extender ? "alert" : "status"}">⚠ <div>${esc(gm.blocked)}${gm.extender ? " <b>It's installed here now: undo it below.</b>" : ""}
      Without it there's no Live link (no live needs or game events) for this game. For the First-Born fix, Sims2RPC works with other copies.</div></div>`;
  } else if (gm.extender) {
    if (gm.warn) h += `<div class="banner" role="status">⚠ <div>${shortMoreHtml(gm.warn)}</div></div>`;
    h += `<p>${gmVersionHtml(n)}`
      + (gm.latest ? ` Latest: ${esc(gm.latest.version)} <small class="hint">(checked ${esc(when(gm.latest.checked))})</small>.` : "") + `</p>`
      + `<p>${b("latest", "Check for the latest version")} ${n.kind === "update" ? b("doit", `Update to ${esc(n.latest)}…`) : ""}
         <details style="display:inline-block"><summary class="btn small">More</summary> ${b("doit", "Reinstall the latest…")}</details></p>`;
    h += (setupShown ? "" : gmSilentHtml(br)) + `<p><b>Live link:</b> ${br.installed ? `on${br.live?.seen ? `, last heard from the game ${esc(when(br.live.seen))}` : ", not heard from the game yet"}. ${br.restart ? `<b>Restart the game to finish updating.</b> The game is still using the older Live link. The new one starts the next time you start the game. ` : ""}${br.current === false && !setupShown ? `<b>A newer Live link comes with this tracker.</b> Close the game, then ${b("bridge-on", "Update the Live link")} and start the game again: it only loads the Live link when it starts. ` : ""}${b("bridge-off", "Turn off")}`
      : setupShown ? "off." : `off. ${b("bridge-on", "Add the Live link")}`}
      <br><small class="hint"><span title="TS2Tracker.lua">A small read-only script</span> for TS2 Extender: the tracker shows where you're playing right now and, for the Sims on that lot, their needs and mood as you play, with their skills and relationships as they were last saved; you can also type <code>trackernote</code> and a note in the cheat console (Ctrl+Shift+C) to add it to that household's notes.</small></p>`;
  } else if (setupShown) {   // (8.37, item 8) Live's set-up card above has the Install button
    h += `<p>${gm.rpc ? "You're using Sims2RPC, which the Live link can't use." : "Not installed."}</p>`;
  } else {
    h += `<p>${gm.rpc ? "You're using Sims2RPC. Its author now recommends TS2 Extender, which works without a launcher." : "Not installed."}${gm.warn ? ` ${gmTried(gm.warn) ? "It stopped this copy of the game starting once" : "It hasn't been tried with this copy of the game"}: the tracker tells you more before it changes anything.` : ""} ${b("doit", gm.rpc ? "Use TS2 Extender instead…" : "Install it for me…")} ${b("what", "What it fixes")}</p>`;
  }
  const undo = (gm.backups || []).filter(x => !x.undone);
  if (undo.length) h += `<p>${undo.map(x => b("undo", `Undo the install of ${esc(x.version || "TS2 Extender")} (${esc(when(gmTime(x.name)))})…`, ` data-backup="${esc(x.name)}"`)).join(" ")}</p>`;
  // (8.37, item 8) the Legacy Collection Fixer's advice is in the Downloads check's Game mods; only putting TS2
  // Extender right after it stays here, with the rest of TS2 Extender's changes
  if (gm.fixer && n.kind === "fixer") h += `<p>The Legacy Collection Fixer put in its own, older TS2 Extender${(n.loaders || []).length > 1 ? `, and your game now has two files that start mods (${n.loaders.map(esc).join(" and ")}), so TS2 Extender may start twice` : ""}. ${b("doit", "Fix TS2 Extender…")}</p>`;
  return h;
}
/* Recommended fixes for this copy's edition: links only (the tracker installs none of them but TS2 Extender). */
function gmRecommendedHtml(gm) {
  const all = gm?.recommended || [];
  if (!all.length) return "";
  const link = r => `<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${esc(r.name)}</a>`;
  const mine = all.filter(r => r.status !== "not_for"), other = all.filter(r => r.status === "not_for");
  const tag = r => r.status === "found" ? ` <span class="tag" title="${esc(r.why || "")}">found</span>` : r.status === "not_needed" ? ` <span class="tag grey">not needed here</span>`
    : r.status === "found_not_for" ? ` <span class="tag warn">found, but not for this copy</span>` : "";
  const cap = t => esc(t[0].toUpperCase() + t.slice(1));
  return `<h4>Recommended fixes</h4><p class="hint">Fixes most players use, for ${esc(gm.edition || "this copy")}, from the Mod The Sims essential mods list. `
    + `These are links: you download and install them yourself. A fix next to the game shows as found straight away; one in Downloads after a Downloads check.</p>`
    + (mine.length ? `<ul class="gm-rec">${mine.map(r => `<li data-rec="${esc(r.id)}">${link(r)} by ${esc(r.author)}${tag(r)}: ${esc(r.what)}`
      + `${["not_needed", "found_not_for"].includes(r.status) ? ` <small class="hint">${r.status === "found_not_for" ? "⚠ " : ""}${cap(r.why)}.</small>` : r.note ? ` <small class="hint">${esc(r.note)}</small>` : ""}</li>`).join("")}</ul>` : "")
    + (other.length ? `<p class="hint">Not for this copy: ${other.map(r => `${esc(r.name)} (${esc(r.why)})`).join("; ")}.</p>` : "");
}
/* The Legacy Collection Fixer: a link only (it can't be undone), then putting TS2 Extender right after it. */
function gmFixerHtml(gm) {
  if (!gm.legacy) return "";
  const n = gm.note || {}, link = `<a href="${esc(gm.links?.fixer || "")}" target="_blank" rel="noopener noreferrer">The Sims 2 Legacy Collection Fixer</a>`;
  if (gm.fixer) return `<h4>Legacy Collection Fixer</h4><p>Found in this game (its extra store items are in the base game's catalogue).`
    + (n.kind === "fixer" ? ` It put in its own, older TS2 Extender${(n.loaders || []).length > 1 ? " and a second loader" : ""}: ${gmLiveLink("put it right in Live")}.` : "") + `</p>`;
  return `<h4>Legacy Collection Fixer</h4><p>${gm.ikea === false ? "IKEA Home Stuff isn't in this copy: EA leaves it out of the Legacy Collection. " : ""}${link}, a free community tool, puts back IKEA Home Stuff and the radio songs EA cut.
    The tracker doesn't run it for you: you download it and run it yourself.</p>
    <p class="hint">Before you run it: it can't be undone, because it keeps no copies of the files it replaces. Steam's file check or the EA app's repair takes it back out.
    Its graphics files (DXVK) don't work with AMD graphics cards. It also puts in an older TS2 Extender and a second loader; afterwards, Live offers to put TS2 Extender right, with Undo.</p>`;
}
const gmTime = name => { const m = /^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)$/.exec(name || ""); return m ? new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]).getTime() / 1000 : 0; };
function ccHtml(r) {
  const d = r.downloads, size = n => n >= 1e9 ? (n / 1e9).toFixed(1) + " GB" : Math.max(1, Math.round(n / 1e6)) + " MB";
  const lines = [!d.exists ? "There's no Downloads folder, so no custom content is installed in this game."
      : `Downloads folder: ${d.files} file${d.files === 1 ? "" : "s"} (${size(d.size)}) with ${d.parts} hair, clothing and accessory parts.`];
  if (d.unreadable) lines.push(`${d.unreadable} file${d.unreadable === 1 ? "" : "s"} in Downloads couldn't be read (damaged, or not for The Sims 2).`);
  if (d.duplicates) lines.push(`${d.duplicates} part${d.duplicates === 1 ? " is" : "s are"} in more than one file, so only one copy shows in game: ${d.duplicate_files.join(", ")}`);
  if (!r.no_game) lines.push(`${r.checked} Sims checked, townies and service Sims too · ${r.sims_using_cc} use custom content.`);
  const miss = r.missing || [];
  return (r.no_game ? `<div class="banner" role="status">⚠ <div><b>The game wasn't found.</b> ${esc(r.note || "")}</div></div>` : miss.length ? `<div class="banner" role="status">⚠ <div><b>${miss.length} Sim${miss.length === 1 ? " uses" : "s use"} custom content that isn't in your Downloads folder.</b>
      In game they show something else (or nothing) in its place. Put the missing files back in Downloads to fix it.</div></div>`
      + `<ul>${miss.map(m => `<li>${m.guid && simsByGuid().get(m.guid) ? `<button class="simlink" data-open-sim="${esc(m.guid)}">${esc(m.name)}</button>` : esc(m.name)}`
      + ` <small class="hint">${m.parts.length} missing part${m.parts.length === 1 ? "" : "s"}</small></li>`).join("")}</ul>`
    : `<div class="banner good">✓ <div><b>No missing custom content.</b> Every part your Sims use is in the game or your Downloads folder.</div></div>`)
    + `<p class="hint">${lines.map(esc).join("<br>")}</p><button class="btn small" type="button" data-sims-cc>Check again</button>`;
}
$("#drawer").addEventListener("click", e => { if (e.target.closest("#ccAll") && panel?.kind === "health") openCc(); });
document.addEventListener("click", e => { if (e.target.closest("[data-sims-cc-open]") && data) openCc(undefined, "ccSims"); });
$("#guidesBtn").onclick = () => hasData() && openPanel({kind: "guides", tab: "careers"});
$("#gravesBtn").onclick = () => hasData() && openPanel({kind: "graves"});
document.addEventListener("click", e => { if (e.target.closest?.("[data-stats-partner]") && data) openPanel({kind: "match"}); });
$("#babyBtn").onclick = () => hasData() && openPanel({kind: "baby", ...lookPair()});
$("#facesBtn").onclick = () => hasData() && openPanel({kind: "faces", a: lookSim(x => x.species || f3dAble(x))});

