/* Page checks for the table, search and a Sim's page (master plan, stage 7). Run by page_checks.js, in the same window
   and with the same made-up neighbourhood; the app never loads it. */
"use strict";
window.findingChecks = async ({check, ok, eq, until, sleep, q, qa, closeAll}) => {
  const A = "0000a001", B = "0000a002", C = "0000a003", OLD = "0000a009";
  const sim = g => data.sims.find(s => s.guid === g);
  // the search box as it's typed in; gives the Sims left in the table
  const type = async text => {
    q("#q").value = text;
    q("#q").dispatchEvent(new Event("input", {bubbles: true}));
    await sleep(180);
    return qa("#grid tbody .simlink[data-sim]").map(b => b.dataset.sim);
  };
  const redraw = () => { data = {...data}; render(); };   // a new reading of the same neighbourhood: nothing worked out before is kept
  // some of a Sim's facts changed for a moment
  const having = async (changes, run) => {
    const was = changes.map(([o, more]) => [o, {...o}]);
    changes.forEach(([o, more]) => Object.assign(o, more));
    redraw();
    try { await run(); } finally {
      was.forEach(([o, w]) => { for (const k of Object.keys(o)) if (!(k in w)) delete o[k]; Object.assign(o, w); });
      q("#q").value = ""; redraw(); await closeAll();
    }
  };

  await check("209: a search finds its words in any order, across fields, with or without accents", async () => {
    await having([[sim(A), {job: "Café Manager", aspiration: "Fortune"}]], async () => {
      ok((await type("roseland arthur")).includes(A), "the last name first");
      ok((await type("arthur  roseland")).includes(A), "two spaces");
      eq(await type("cafe arthur fortune"), [A], "words from three fields");
      eq(await type("CAFÉ manager"), [A], "capitals and accents");
      eq(await type('"manager café"'), [], "words in quotes stay together");
      eq(await type('"café manager"'), [A], "the exact words");
      openPanel({kind: "graves"});
      await until(() => q("#gravesQ, #dBody input[type=search]"), "the Graveyard's search");
      const box = q("#gravesQ, #dBody input[type=search]");
      box.value = "roseland old"; box.dispatchEvent(new Event("input", {bubbles: true}));
      await sleep(250);
      ok(q("#dBody").textContent.includes("Old Roseland"), "the Graveyard");
    });
  });

  await check("43: typing keeps the rows already drawn, with the same Sims and counts as a full drawing", async () => {
    await type("");
    render();
    const row = q(`#grid .simlink[data-sim="${A}"]`).closest("tr"), look = () => qa("#grid tbody tr").map(t => t.textContent.replace(/\s+/g, " ")).join("|");
    for (const t of ["arthur", "roseland", "a", "ro b", ""]) {
      await type(t);
      const typed = look();
      if (t === "arthur") ok(q(`#grid .simlink[data-sim="${A}"]`).closest("tr") === row, "the row was built again");
      render();
      eq(typed, look(), `searching “${t}”`);
    }
    await type("arthur");
    eq(q("#grid tr.hh .hh-n").textContent, simsCount(qa("#grid tbody .simlink[data-sim]").length), "the household's count");
    await type("zzzz");
    ok(q("#grid tbody .empty"), "nobody found says so");
    ok((await type("")).length > 3, "everyone's back");
  });

  await check("210: Find anything finds a job, a Lifetime Want and a note, and says which", async () => {
    await having([[sim(A), {job: "Mad Scientist", career: "Science"}], [sim(B), {ltw: "Become a Prestidigitator"}]], async () => {
      const find = t => finderItems(t).filter(i => i.kind === "about").map(i => `${i.label} · ${i.where}`);
      eq(find("mad scientist"), ["Arthur Roseland · Job: Mad Scientist"]);
      eq(find("prestidigi"), ["Beatrice Roseland · Lifetime Want: Become a Prestidigitator"]);
      eq(find("roseland scientist"), ["Arthur Roseland · Job: Mad Scientist"], "415: a name and a job");
      eq(find("science mad"), ["Arthur Roseland · Job: Mad Scientist · Career: Science"], "415: words from two things");
      ok(!find("roseland zebra").length, "a word nobody has");
      const note = find("lab garden");
      ok(note.length === 1 && /^Arthur Roseland · Note: /.test(note[0]), "a note: " + note);
      finderItems("lab garden").find(i => i.kind === "about").run();
      await until(() => panel?.kind === "sim" && panel.guid === A && panel.tab === "notes", "their Notes tab");
      ok(!find("arthur").some(l => l.startsWith("Arthur")), "a Sim found by name is listed twice");
      ok(finderItems("roseland arthur").some(i => i.kind === "sim" && i.label === "Arthur Roseland"), "a name in the other order");
    });
  });

  await check("208: on a laptop's screen the usual columns can wrap, and there's a way out when they don't fit", () => {
    const css = [...document.styleSheets].flatMap(s => [...s.cssRules]).filter(r => r.media && /1500px/.test(r.media.mediaText)).flatMap(r => [...r.cssRules]);
    ok(css.some(r => /wrap-sm/.test(r.selectorText) && r.style.whiteSpace === "normal"), "long words don't wrap");
    ok(q("#grid td.wrap-sm"), "no column wraps");
  });

  await check("442, 443, 446, 447: the browser's Copy, room for wide cells, the view's name and a lone quotation mark", async () => {
    await closeAll();
    const g = q("#grid"), name = q("#grid tbody tr:not(.hh) .simlink"), r = name.getBoundingClientRect(), sel = getSelection();
    const click = () => { const e = new MouseEvent("contextmenu", {bubbles: true, cancelable: true, clientX: r.left + 2, clientY: r.top + 2}); name.dispatchEvent(e); $("#rowMenu").hidden = true; return e.defaultPrevented; };
    await sleep(520);
    ok(click(), "the tracker's own menu with nothing selected");
    sel.selectAllChildren(name); await sleep(520);
    ok(!click(), "the browser's menu on selected words");
    sel.removeAllRanges();
    fitCols(true);
    const m = q("#main"), narrow = matchMedia("(max-width: 1500px)").matches, was = g.classList.contains("tight"), wide = g.dataset.wide === "1";
    if (wide) ok(!was, "(616) too wide whatever is done: nothing is cut short for it");
    g.classList.remove("tight", "tighter");
    eq(was || wide && narrow, narrow && m.scrollWidth > m.clientWidth + 1, "short cells only when the table doesn't fit"); fitCols(true);
    const before = g.className; g.classList.add("tight"); fitCols(); ok(g.classList.contains("tight"), "(616) nothing is laid out again while nothing has changed"); g.className = before;
    const box = q("#q"), rows = () => qa("#grid tbody tr:not(.hh)").length, all = rows();
    try {
      viewApply(VIEW_STARTERS.find(v => v.id === "s-mine"));
      const mine = rows();
      eq(q("#viewName").textContent, "My households", "the view picked");
      box.value = '"'; render(); eq(rows(), mine, "a quotation mark on its own is no search");
      ok(finderItems('"').length === finderItems("").length, "nor in Find anything");
      box.value = "a"; renderSearch(); eq(q("#viewName").textContent, "Views", "the name while searching");
    } finally { box.value = ""; store.set("viewAt", ""); render(); viewShow(); }
  });

  await check("445: a Timeline of only your own notes can still look further back", () => {
    ok(/Look further back/.test(feedHtml([], false, Infinity, true)) && !/Nothing yet/.test(feedHtml([], false, Infinity, true)), "no way to the older ones");
    ok(/Nothing yet/.test(feedHtml([], false)), "nothing at all");
  });

  await check("221: a column's menu button is 24 px, and its menu headings say what they are", () => {
    const b = q("#grid .th-more").getBoundingClientRect();
    ok(b.width >= 24 && b.height >= 24, `${b.width} by ${b.height}`);
    // (702) in the tightest fit it's over the heading's end: shown when the heading is pointed at or reached by keyboard, and no click lands on it unseen
    if (matchMedia("(max-width: 1500px) and (hover: hover)").matches) {
      const g = q("#grid"), had = g.className, more = q('#grid th[data-col="age"] .th-more'), at = document.activeElement, look = () => { const s = getComputedStyle(more); return [s.opacity, s.pointerEvents]; };
      g.classList.add("tight", "tighter");
      try { at?.blur?.(); eq(look(), ["0", "none"], "unseen, a click goes to the heading"); more.focus(); eq(look(), ["1", "auto"], "seen on the heading"); }
      finally { g.className = had; at?.focus?.({preventScroll: true}); }
    }
    const label = k => HIDDEN.find(h => h[0] === k)?.[1];
    eq([label("witch"), label("learned"), label("study")], ["Witch magic", "Has learned", "Homework"]);
  });

  await check("315: one list shows the rotation number and the household's notes, and the tour says where households went", async () => {
    const was = oneList(), key = "family:1", notes = data.journal?.[key];
    data.journal = {...data.journal, [key]: [{id: 9001, text: "Paint the fence", created: 1, stamp: 1}]};
    try {
      setOneListForCheck(true);
      const row = q(`#grid .simlink[data-sim="${A}"]`).closest("tr");
      eq(row.querySelector("[data-rot-open]")?.textContent, String(rot().order.indexOf(1) + 1), "the number");
      ok(row.querySelector('[data-family="1"][data-tab="notes"]'), "the household's notes");
      const step = Object.values(TOURS).flatMap(t => t.steps).find(s => s.title === "Households");
      ok(tourTarget(step) && /one list/.test(step.text()), "the tour's step");
      setOneListForCheck(false);
      ok(tourTarget(step).matches("tr.hh") && /starts with its name/.test(step.text()), "the tour's step by household");
    } finally { if (notes) data.journal[key] = notes; else delete data.journal[key]; setOneListForCheck(was); }
  });
  function setOneListForCheck(on) {
    const box = q("#showFlat");
    if (box.checked !== on) { box.checked = on; box.dispatchEvent(new Event("change", {bubbles: true})); }
    if (oneList() !== on) throw new Error("couldn't switch the one list " + on);
    render();
  }

  await check("217: ticking Townies adds no empty Household column", async () => {
    const t = q("#showTownies"), was = t.checked;
    const town = data.sims.filter(s => !s.playable && !s.gone);
    await having(town.map(s => [s, {household: ""}]), async () => {
      try {
        t.checked = true; render();
        ok(!q('#grid th[data-col="household"]'), "an empty column");
        town.find(s => !s.dead).household = "Goss"; redraw();
        ok(q('#grid th[data-col="household"]'), "a townie with a household needs it");
      } finally { t.checked = was; }
    });
  });

  await check("218: a Sim who has died says how and when, and nothing that can't happen now", async () => {
    await having([[sim(OLD), {death: "of old age", attracted_to: null}]], async () => {
      openPanel({kind: "sim", guid: OLD, tab: "overview"});
      await until(() => q("#diedFact") && q("#diedWhen").textContent, "how they died");
      ok(/Of old age, as an elder/.test(q("#diedFact").textContent), q("#diedFact").textContent);
      ok(!/Not settled yet|Family friends|Vacation days/.test(q("#dBody").textContent), "things for the living");
    });
  });

  await check("219: relationship scores are written out, and family is named", async () => {
    openPanel({kind: "sim", guid: A, tab: "rels"});
    await until(() => q("#dBody .rel-row, #dBody .meter"), "the Relationships tab");
    eq(qa("#dBody .meter-n").slice(0, 2).map(x => x.textContent).join(), "90,95");
    ok(/daughter|child/i.test(simRelsHtml(sim(A))) || !data.rels.some(r => r[0] === A && r[1] === C), "a child of theirs isn't named as one");
    ok(kinship(sim(A), sim(C)), "kinship");
    await closeAll();
  });

  await check("220: a Sim's Missing custom content answers on their own page", async () => {
    const real = window.api;
    window.api = async (p, b) => String(p).startsWith("/api/cc/") ? {checked: 3, missing: [{guid: A, file: "a", parts: [1, 2]}], sims_using_cc: []} : real(p, b);
    const was = ccSims;
    try {
      ccSims = null;
      openPanel({kind: "sim", guid: A, tab: "overview"});
      await until(() => q("#dActions [data-sim-cc]"), "the menu item");
      q("#dActions [data-sim-cc]").click();
      await until(() => /2 of Arthur's/.test(q("#simCc")?.textContent), "the answer: " + q("#simCc")?.textContent);
      ok(!ccOpen(), "the whole Downloads check opened");
      openPanel({kind: "sim", guid: B, tab: "overview"});
      await until(() => panel.guid === B && q("#dBody .facts"), "Beatrice");
      ok(!q("#simCc"), "it followed to the next Sim");
      q("#dActions [data-sim-cc]").click();
      await until(() => /Nothing is missing/.test(q("#simCc")?.textContent), "nothing missing");
      q("#simCc [data-sim-cc-close]").click();
      ok(!q("#simCc"), "Close");
    } finally { window.api = real; ccSims = was; await closeAll(); }
  });

  await check("213: a Sim's own notes and goals are folded under their Timeline", () => {
    const c = (field, source, neu) => ({id: 1, subject: A, stamp: 1, field, old: "", new: neu, source});
    const d = document.createElement("div");
    d.innerHTML = ownLinesHtml([c("note_added", "you", "x"), c("note_deleted", "you", "x"), c("job", "save", "Doctor")]);
    ok(/Your notes, goals and ratings · 2/.test(d.textContent) && d.querySelectorAll("li").length === 2, d.textContent);
    ok(!d.querySelector("details").open, "it starts open");
    eq(ownLinesHtml([c("job", "save", "Doctor")]), "", "nothing of yours, nothing shown");
  });

  await check("221: right-click a household, and Esc leaves a note's edit but not the page", async () => {
    const name = q("#grid tr.hh .hh-name");
    name.dispatchEvent(new MouseEvent("contextmenu", {bubbles: true, cancelable: true, clientX: 300, clientY: 300}));
    ok(!q("#rowMenu").hidden && /Add note/.test(q("#rowMenu").textContent) && /Show in Rotation/.test(q("#rowMenu").textContent), "the household's menu");
    closeRowMenu(true);
    openPanel({kind: "sim", guid: A, tab: "notes"});
    await until(() => q('#dBody [data-note-act="edit"]'), "a note");
    ok(q("#notePicked").previousElementSibling?.id === "notePicker", "photos picked still push the buttons down");
    q('#dBody [data-note-act="edit"]').click();
    q("#dBody [data-note] textarea").dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true, cancelable: true}));
    await until(() => !q("#dBody [data-note] textarea"), "the edit closed");
    ok(panel?.kind === "sim", "the page closed too");
    panelDirty = false;
    await closeAll();
  });

  await check("231: Find a partner starts afresh for each Sim, and an empty list has a way out", async () => {
    const was = {...matchPrefs};
    try {
      openPanel({kind: "match", guid: A});
      await until(() => q("#mGender"), "Find a partner");
      Object.assign(matchPrefs, {gender: "Male", where: "hh", turnOns: true, sort: "name"}); renderPanel();
      eq(q("#mGender").value, "Male", "your choice is kept while you're on this Sim");
      if (q("#dBody [data-match-all]")) { q("#dBody [data-match-all]").click(); eq(q("#mGender").value, "any", "Show everyone"); Object.assign(matchPrefs, {gender: "Male"}); }
      openPanel({kind: "match", guid: B});
      await until(() => panel.guid === B && q("#mGender"), "the next Sim");
      eq([q("#mGender").value, q("#mWhere").value, q("#mTurnOns").checked], ["any", "all", false], "the last Sim's choices");
      eq(q("#mSort").value, "name", "(448) the order is kept");
    } finally { Object.assign(matchPrefs, was); store.set("matchPrefs", matchPrefs); await closeAll(); }
  });

  await check("233: the family tree's list is by household, with those who've died and townies apart", async () => {
    openTree(A);
    const groups = qa("#treePick optgroup").map(g => g.label), died = q('#treePick optgroup[label="Sims who have died"]');
    ok(groups.includes("Roseland household"), "households: " + groups);
    ok(died?.querySelector(`option[value="${OLD}"]`) && !/townie/.test(died.textContent), "a dead relative is called a townie");
    eq(q("#treePick").value, A, "the Sim it's showing");
    closeTree();
  });

  await check("234: the Timeline has a search, and its filters hold for what's from before the tracker", async () => {
    openPanel({kind: "recent"});
    await until(() => q("#feedQ") && panel.feed, "the Timeline");
    const past = {id: 7, subject: A, stamp: 0, field: "past", old: "Family - Marriage - Success", new: "", source: "past", day: 3};
    eq([past, {...past, old: "Born"}, {...past, old: "Reputation - Move In"}].map(feedKind), ["love", "life", "fam"]);
    const box = q("#feedQ"), all = q("#feedList").textContent;
    box.focus(); box.value = "nobody at all"; box.dispatchEvent(new Event("input", {bubbles: true}));
    await until(() => /Nothing in the Timeline matches “nobody at all”/.test(q("#feedList").textContent), "nothing found");
    ok(document.activeElement === box, "the box lost the keyboard");
    box.value = "ARTHUR"; box.dispatchEvent(new Event("input", {bubbles: true}));
    await until(() => !/Nothing in the Timeline/.test(q("#feedList").textContent), "Arthur's lines");
    ok(feedList().length && feedList().every(c => c.subject === A || /Arthur/.test(describe(c))), "someone else's lines");
    box.value = ""; box.dispatchEvent(new Event("input", {bubbles: true}));
    await until(() => q("#feedList").textContent === all, "everything again");
    await closeAll();
  });

  await check("237: two households or Sims with one name are told apart", async () => {
    const [f, g] = data.families.filter(x => x.household && x.lot);
    await having([[g, {name: f.name}], [sim(B), {first: "Arthur"}]], async () => {
      const labels = [famLabel(f), famLabel(g)];
      ok(labels[0] !== labels[1] && labels.every(l => l.startsWith(f.name + " (")), "households: " + labels);
      openPanel({kind: "rotation"});
      await until(() => q("#dBody .rot"), "Rotation");
      ok(labels.every(l => q("#dBody").textContent.includes(l)), "Rotation");
      ok(simWhich(sim(A)).includes("Roseland household"), "Sims: " + simWhich(sim(A)));
      eq(finderItems("arthur roseland").filter(i => i.kind === "sim").every(i => /Roseland household/.test(i.where)), true, "Find anything");
    });
    eq(famLabel(f), f.name, "a name only one household has stays as it is");
  });
};
