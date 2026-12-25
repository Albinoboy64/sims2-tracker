/* Page checks for wrong figures and wrong answers (master plan, stage 4). Run by page_checks.js, in the same window and
   with the same made-up neighbourhood; the app never loads it. */
"use strict";
window.figureChecks = async ({check, ok, eq, until, sleep, settle, q, qa, closeAll, key}) => {
  const simOf = first => data.sims.find(s => s.first === first);
  /* Change some fields of Sims for one check, and put them back after it. */
  async function changed(list, fn) {
    const old = list.map(([o, fields]) => [o, Object.keys(fields).map(k => [k, k in o, o[k]])]);
    list.forEach(([o, fields]) => Object.assign(o, fields));
    try { await fn(); } finally {
      old.forEach(([o, was]) => was.forEach(([k, had, v]) => { if (had) o[k] = v; else delete o[k]; }));
      await closeAll();
    }
  }
  const babies = async (a, b) => { openPanel({kind: "baby", a: a.guid, b: b.guid}); await until(() => q(".baby-status"), "Babies"); };
  const verdict = () => q(".baby-status .bchip").textContent.replace(/^[✓✗]\s*/, "");

  await check("223: Babies says close relatives can't have a baby, and still says yes to a couple", async () => {
    const A = simOf("Arthur"), B = simOf("Beatrice"), C = simOf("Clara"), T = simOf("Tina");
    await changed([[C, {age: "Adult"}]], async () => {
      await babies(A, C);
      eq(verdict(), "Close relatives", "a father and his grown daughter");
      ok(/are close family/.test(q(".baby-warn").textContent) && !/Not close/.test(q(".baby-status").textContent), "(617) and nothing that says otherwise");
      ok(/Can they have a baby\? No: they're close relatives/.test(q("#bf-facts").textContent), "Good to know says " + q("#bf-facts").textContent.slice(0, 160));
      await babies(C, A);
      eq(verdict(), "Close relatives", "the two the other way round");
      eq(babyCan(A, C).short, "Close relatives", "517: a father and his child, too young as well: growing up won't change it");
      await babies(A, B);
      eq(verdict(), "Can try for a baby", "a married couple");
      await babies(A, T);
      eq(verdict(), "Can try for a baby", "two who aren't related");
    });
    // first cousins are family to the game, a great-aunt isn't (checked in real saves)
    const tree = (parents, siblings = []) => ({parents, siblings, spouses: [], children: []});
    await changed([[A, {tree: tree(["p1"])}], [T, {tree: tree(["p2"])}]], async () => {
      const m = simsByGuid(), add = (g, parents) => m.set(g, {guid: g, tree: tree(parents)});
      try {
        add("p1", ["gp"]); add("p2", ["gp"]); add("gp", []);
        eq(babyCan(A, T).short, "Close relatives", "first cousins");
        add("p1", ["g1"]); add("g1", ["gp"]);
        eq(babyCan(A, T).short, "Can try for a baby", "a first cousin once removed");
        for (const [g, kids] of [["gp", ["g1", "p2"]], ["g1", ["p1"]], ["p1", [A.guid]]]) m.get(g).tree.children = kids;
        await babies(A, T);
        const said = q(".baby-warn")?.textContent || "";
        ok(!/close family/.test(said) && /first cousin once removed\. The game doesn't count that as family\./.test(said), "(617) the note above agrees with the answer: " + said);
      } finally { ["p1", "p2", "gp", "g1"].forEach(g => m.delete(g)); }
    });
  });

  await check("424: Babies doesn't say two Sims haven't met when they live together or one of them knows the other", async () => {
    const A = simOf("Arthur"), T = simOf("Tina"), chips = () => qa(".baby-status .bchip").map(x => x.textContent);
    const keep = data.rels;
    try {
      data.rels = (data.rels || []).filter(r => !(r[0] === A.guid && r[1] === T.guid || r[1] === A.guid && r[0] === T.guid)); relCache = {stamp: null, map: null};
      await babies(A, T); eq(chips()[1], "Not close", "nothing between them in the save's list");
      await closeAll();
      data.rels = [...data.rels, [T.guid, A.guid, 30, 5, 0, 0]]; relCache = {stamp: null, map: null};
      await babies(A, T); eq(chips()[1], "Know each other", "only one of them has a tie");
    } finally { data.rels = keep; relCache = {stamp: null, map: null}; await closeAll(); }
  });

  await check("426, 427: a second marriage to someone with the same first name counts, and an edited goal is changed, not set again", () => {
    const A = simOf("Arthur"), T = simOf("Tina"), t = data.stamp - 50, nt = fullName(T);
    const ev = (who, old, now) => ({subject: who.guid, stamp: t, field: "partner", old, new: now});
    eq(weddingsOf([ev(A, "Tina Other", nt), ev(T, "", fullName(A))]).length, 1, "a new Tina");
    eq(weddingsOf([ev(A, "Tina Other", nt)]).length, 0, "the same Tina with another surname");
    const said = (old, now) => { const d = document.createElement("div"); d.innerHTML = describe({field: "custom_ltw", old, new: now}); return d.textContent.trim(); };
    eq([said("", "Rich"), said("Rich", "Richer"), said("Rich", "Rich")], ["🎯 Custom goal set: Rich", "🎯 Custom goal changed: Richer (was Rich)", "🎯 Custom goal changed: Rich"], "the Timeline's words");
  });

  await check("224: Babies offers no alien pregnancy with a child, and says they're too young", async () => {
    const A = simOf("Arthur"), C = simOf("Clara"), T = simOf("Tina");
    const none = {parents: [], siblings: [], spouses: [], children: []};
    await changed([[A, {tree: none}], [C, {gender: "Male", tree: none}], [T, {gender: "Male"}]], async () => {   // (not father and child here: 517)
      await babies(A, C);
      eq(verdict(), "Too young for a baby", "a man and a boy");
      ok(!q("#babyCarrier"), "an alien pregnancy is offered with a child");
      await babies(A, T);
      eq(verdict(), "Can adopt, not try for a baby", "two men");
      ok(q("#babyCarrier"), "two men have no alien pregnancy choice");
    });
    const one = {parents: ["p1"], siblings: [], spouses: [], children: []};
    await changed([[A, {tree: one}], [T, {gender: "Male", tree: one}]], async () => {
      simsByGuid().set("p1", {guid: "p1", tree: {parents: [], siblings: [], spouses: [], children: []}});
      try {
        await babies(A, T);
        eq(verdict(), "Close relatives", "409: two grown brothers");
        ok(!q("#babyCarrier"), "409: an alien pregnancy is offered for two brothers");
      } finally { simsByGuid().delete("p1"); }
    });
  });

  await check("109: Babies' room chip counts pets, as the line below it does", async () => {
    const A = simOf("Arthur"), B = simOf("Beatrice"), f = famById(1), extra = [1, 2, 3].map(n => "0000f00" + n);
    await changed([[f, {members: f.members.concat(extra)}]], async () => {
      const m = simsByGuid();
      extra.forEach(g => m.set(g, {guid: g, first: "Extra", last: "Sim", age: "Adult", gender: "Male"}));
      try {
        await babies(A, B);   // four Sims, three more and a dog: eight
        const chip = q('.baby-status [data-fam="1"]').textContent, line = q('[data-fam-room="1"]').textContent;
        ok(/8 of 8/.test(line), "the line says " + line);
        eq(chip, "Roseland: full", "the chip");
      } finally { extra.forEach(g => m.delete(g)); }
    });
  });

  /* Answer some of the page's requests from here for one check: answer(path) gives the reply, or undefined to ask the server. */
  async function answering(answer, fn) {
    const real = window.api;
    window.api = async (path, body) => { const a = body === undefined ? answer(path) : undefined; return a === undefined ? real(path, body) : a; };
    try { await fn(); } finally { window.api = real; await closeAll(); }
  }

  await check("103, 104: Statistics counts a wedding once, and no first job or new career as a promotion", async () => {
    const A = simOf("Arthur"), B = simOf("Beatrice"), T = simOf("Tina"), t = data.stamp - 100;
    const ev = (who, field, old, now, stamp = t) => ({subject: who.guid, stamp, field, old, new: now});
    const events = [ev(A, "partner", "Beatrice Smith (Engaged)", "Beatrice Roseland"), ev(B, "partner", "Arthur Roseland (Engaged)", "Arthur Roseland"),
      ev(T, "partner", "Goopy Old", "Goopy GilsCarbo", t + 1),                        // only his surname changed
      ev(A, "level", "3", "4"), ev(B, "level", "", "7"), ev(B, "career", "", "Business"),   // one promotion, one first job
      ev(T, "level", "5", "10"), ev(T, "career", "Unknown (0ddb6357)", "Medical")];       // seen in the owner's own history
    const real = window.api;
    await answering(p => /\/stats$/.test(p) ? real(p).then(st => ({...st, events})) : undefined, async () => {
      await openStats();
      const shown = name => { const el = qa("#statsBody *").filter(x => x.textContent.includes(name) && /\d/.test(x.textContent)).sort((a, b) => a.textContent.length - b.textContent.length)[0]; return el?.textContent.match(/\d+/)?.[0]; };
      eq([shown("Weddings"), shown("Promotions")], ["1", "1"], "the tiles");
      const chart = qa("#statsBody [data-tip]").map(x => x.dataset.tip.split(": ")[1]).filter(x => /wedding|promotion/.test(x));
      eq(chart.sort(), ["1 promotions", "1 weddings"], "the weekly chart");
    });
  });

  await check("105: a household's last turn is asked for by household and time, not from the neighbourhood's newest changes", async () => {
    const f = famById(1), A = simOf("Arthur"), end = data.stamp - 5_000_000, r = rot();
    const mine = {subject: A.guid, stamp: end, field: "level", old: "3", new: "4", source: "save", label: "Level"};
    const noise = Array.from({length: 800}, (_, i) => ({id: i, subject: "0000e001", stamp: data.stamp - i, field: "funds", old: "1", new: "2", source: "save", label: "Money"}));
    const asked = [];
    const info = {...(r.fams[1] || {}), last: end, turn: {start: end - 600, end, secs: 600, days: 2, after: end - 90_000}};
    await changed([[r, {fams: {...r.fams, 1: info}, log: []}]], () => answering(p => {
      if (!p.includes("/history?")) return undefined;
      asked.push(p);
      return {changes: /[?&]fam=1(&|$)/.test(p) ? [mine] : noise, older: null};
    }, async () => {
      memoFor("played").clear();
      openPanel({kind: "family", id: 1});
      await until(() => q("#awayFold") && !q("#awayFold").hidden, "While you were away");
      ok(!q("#turnFold").hidden, "Last turn doesn't show");
      ok(!/No big life events/.test(q("#turnBox").textContent) && q("#turnBox .feed"), "Last turn says " + q("#turnBox").textContent);
      ok(asked.some(p => +p.match(/since=([\d.]+)/)?.[1] === end - 90_000), "asked for " + asked.join(" "));
    }));
  });

  await check("106: the Timeline goes on past its first 1,500 changes, and a filter looks further back too", async () => {
    const A = simOf("Arthur"), row = (i, field) => ({id: 9000 - i, subject: A.guid, stamp: data.stamp - 60 * i, field, old: "", new: "x" + i, source: "save", label: "Job"});
    const all = Array.from({length: 1700}, (_, i) => row(i, i === 1650 ? "funds" : "job"));
    await answering(p => {
      if (!p.includes("/history?") || p.includes("past=events")) return undefined;
      const b = p.match(/before=([\d.]+),(\d+)/), rest = b ? all.filter(c => c.stamp < +b[1] || (c.stamp === +b[1] && c.id < +b[2])) : all;
      const got = rest.slice(0, 1500), last = got[got.length - 1];
      return {changes: got, older: rest.length > 1500 ? [last.stamp, last.id] : null};
    }, async () => {
      openPanel({kind: "recent"});
      await until(() => q("#dBody ul.feed"), "the Timeline");
      for (let i = 0; i < 8 && q("[data-feed-more]"); i++) { q("[data-feed-more]").click(); await sleep(150); await until(() => !q("[data-feed-more]:disabled"), "more"); }
      ok(q("#dBody ul.feed").textContent.includes("x1699"), "the oldest change can't be reached");
      ok(!q("[data-feed-more]"), "Show more stays at the end");
      openPanel({kind: "recent", feedKind: "money"});
      await until(() => q("#dBody [data-feed-more]"), "Look further back");
      ok(!/Nothing like that has changed yet/.test(q("#dBody").textContent), "says nothing like that has changed, with older changes unread");
      q("#dBody [data-feed-more]").click();
      await until(() => q("#dBody ul.feed"), "the older money change");
    });
  });

  await check("108, 214: a goal's form and row: Enter saves, sums in plain words, the next life stage, the name said once, and raised it's to go again", async () => {
    const A = simOf("Arthur"), rows = () => qa("#goalCard .goal-row");
    const form = async kind => { q("[data-goal-new]").click(); const k = await until(() => q("#gKind"), "the goal form"); k.value = kind; k.dispatchEvent(new Event("change")); };
    const enter = () => key("Enter", q("#gAmount"));
    openPanel({kind: "sim", guid: A.guid, tab: "overview"});
    try {
      await until(() => q("[data-goal-new]"), "Goals");
      await form("age");
      eq(q("#gAge").value, "Elder", "an adult's next life stage");
      q("#gCancel").click();
      await form("funds");
      q("#gTitle").value = "Rich"; q("#gAmount").value = "0"; enter(); await sleep(200);
      ok(q("#gAmount") && !simGoals(A.guid).length, "a goal of nothing was added");
      q("#gAmount").value = "5000000000"; enter(); await sleep(200);
      ok(q("#gAmount") && !/e\+/.test(q("#toast").textContent) && q("#toast").textContent.includes(money(1e9)), "too much says " + q("#toast").textContent);
      q("#gTitle").value = `Family Funds of ${money(900000)}`; q("#gAmount").value = "900000"; enter();
      await until(() => rows().length === 1 && !q("#gAmount"), "Enter in the amount to save it");
      eq(rows()[0].querySelector(".goal-t").textContent.split("Family Funds").length - 1, 1, "times the name is said in: " + rows()[0].textContent);
      await form("career_level");
      q("#gTitle").value = "Climb"; q("#gLevel").value = "2"; q("#gSave").click();
      const climb = () => rows().find(r => /Climb/.test(r.textContent));
      await until(() => climb() && !q("#gLevel"), "the career goal");
      ok(climb().classList.contains("done"), "level 2 is already there");
      climb().querySelector("[data-goal-edit]").click(); await until(() => q("#gLevel"), "its form");
      q("#gLevel").value = "10"; q("#gSave").click();
      await until(() => climb() && !q("#gLevel"), "the raised goal");
      ok(!climb().classList.contains("done"), "still reached after it was raised to level 10");
    } finally {
      panelDirty = false;
      for (const g of simGoals(A.guid)) await api(`/api/goal/${encodeURIComponent(current)}`, {guid: A.guid, title: "", rule: g.rule, item: g.item});
      await refresh(true); await closeAll();
    }
  });

  await check("110, 111, 227, 228: a real challenge: its founder and packs in Edit items, wording, finish, carry on, and Back after Delete", async () => {
    const back = () => q("#dNav").hidden ? "" : q("#dBackTo").textContent;
    const mine = () => chalList().find(c => c.fam_id === 1);
    const pref = data.prefs?.legacy_founder;
    try {
      openPanel({kind: "challenge"});
      (await until(() => q('[data-chal-start="1"]'), "Start one")).click();
      await until(() => q("#chalFounder"), "the start page");
      q("#chalPreset").value = "advanced"; q("#chalFounder").value = "0000a002"; q("[data-chal-go]").click();
      await until(() => panel?.id && q(".chal-total"), "the new challenge");
      eq(back(), "Back to Challenges", "Back from a new challenge");
      q("#dBackTo").closest("button, #dNav").click(); await sleep(150);
      ok(panel?.kind === "challenge" && panel.start == null, "Back reopens the start page of a challenge already started");
      q('#dBody [data-chal]').click(); await until(() => q(".chal-total"), "the challenge again");
      const ticks = qa("#dBody .chal-item").filter(x => x.querySelector("[data-chal-tick]"));
      ok(ticks.length && ticks.every(x => /You tick/.test(x.textContent) && /worth [\d.]+/.test(x.querySelector(".chal-pts").textContent)), "a tick box item reads " + ticks[0]?.textContent);
      ok(/Counted once generation 10 is born/.test(chalItemHtml({kind: "twins_final_gen", awards: [], auto: true, id: "0000000a", label: "Twins", score: 0}, {mode: "points"}, mine().data)), "nothing says when the last generation's twins count");
      qa("#dTabs .tab").find(t => t.dataset.tab === "edit").click();
      const pick = await until(() => q("#chalFounderSet"), "the founder in Edit items");
      eq(pick.value, "0000a002", "who it's counted from");
      pick.value = "0000a001"; pick.dispatchEvent(new Event("change", {bubbles: true}));
      await until(() => mine().data.founder === "0000a001", "the founder changed");
      await until(() => q("#chalPacks"), "Expansion packs");
      ok(/The tracker found \d+ in your game/.test(q("#dBody .chal-set").textContent), "the pack count isn't said");
      q("#chalPacks").value = "3"; q("#chalPacks").dispatchEvent(new Event("change", {bubbles: true}));
      await until(() => mine().data.packs === 3, "the pack count set");
      const yes = async re => { await until(() => q("#ask").open && re.test(q("#ask").textContent), "the question " + re); q("#askOk").click(); };
      q("[data-chal-end]").click(); await yes(/carry on with this one later/); await until(() => mine().ended != null, "finished");
      await until(() => q("#dBody [data-chal-resume]"), "Carry on in Edit items");
      ok(!q("#dBody [data-item]"), "a finished challenge can still be edited");
      panel.tab = "score"; renderPanel();
      {   // (979) what carrying on does is said; with another one running, that it can't be, and no button that would only refuse
        const c9 = mine(); ok(/scored from your saves again/.test(chalCarryOn(c9)) && /data-chal-resume/.test(chalCarryOn(c9)), "carrying on scores it again");
        const all = chal.challenges; all.push({...c9, id: "0000beef", ended: null});
        try { ok(/only have one challenge running/.test(chalCarryOn(c9)) && !/data-chal-resume/.test(chalCarryOn(c9)), "another is running"); } finally { all.pop(); }
      }
      ok(/its score is locked/.test(q("#dBody").textContent) && !q("#dBody [data-chal-count], #miniName") && !q("#dBody input:not([disabled])"), "(410) a finished challenge's score can still be changed");
      panel.tab = "edit"; renderPanel();
      q("#dBody [data-chal-resume]").click(); await until(() => mine().ended == null && q("#dBody [data-item]"), "carried on");
      q("[data-chal-delete]").click(); await yes(/Delete/); await until(() => !mine() && panel?.id == null, "deleted");
      await sleep(100);
      ok(!/Challenges|Roseland/.test(back()), `after Delete there's "${back()}" on Challenges itself`);
    } finally {
      const c = mine(); if (c) await api(chalUrl(), {action: "delete", id: c.id});
      if ((data.prefs?.legacy_founder ?? null) !== (pref ?? null)) await setPref("legacy_founder", pref ?? null).catch(() => {});
      await closeAll();
    }
  });

  await check("241, 242: the Downloads check says what kind of change it was, and nothing once every step is taken back", () => {
    const was = ccMods, said = (...kinds) => {
      ccMods = {played: true, open: {made: 1700000000, folder: "C:\\kept", actions: kinds.map((kind, i) => ({kind, rel: `f${i}.package`, new: `z${i}.package`}))}};
      const d = document.createElement("div"); d.innerHTML = ccModsHtml(); return d.textContent;
    };
    try {
      eq(said(), "", "an empty set");
      const put = said("install");
      ok(/Undo takes the new file out again/.test(put) && /Everything works: keep the new file/.test(put) && !/name|set-aside/.test(put), "a file put in: " + put);
      ok(/keep the new names/.test(said("rename", "rename")), "renames: " + said("rename", "rename"));
      ok(/empty the set-aside folder/.test(said("aside", "install")), "set aside: " + said("aside", "install"));
    } finally { ccMods = was; }
  });

  await check("112: times in whole minutes, a household's name, and a second household moving in to a shared lot", () => {
    eq([dur(3590), dur(7190), dur(3700), dur(600)], ["about 1 h 0 min", "about 2 h 0 min", "about 1 h 2 min", "about 10 min"], "times");
    const f = famById(1);
    ok(!/Roselands/.test(sessionPlanHtml(f)), "a plural made by adding s: " + sessionPlanHtml(f));
    const was = [MAP.states, MAP.idx], g = {lots: [{id: 5, type: 0, name: "Here"}]}, lots = {5: ["Here", 0]}, home = [1, "Jones", ["a"]];
    try {
      MAP.states = [{stamp: 1, lots, homes: {5: home}}, {stamp: 2, lots, homes: {5: home}, homes_more: {5: [[2, "Burb", ["b"]]]}}, {stamp: 3, lots, homes: {5: [2, "Burb", ["b"]]}}];
      MAP.idx = 1; const one = changesHtml(g); MAP.idx = 2; const two = changesHtml(g);
      ok(/The Burb household moved into Here/.test(one) && !/Jones/.test(one), "one moved in beside them: " + one);
      ok(/The Jones household left Here/.test(two) && !/Burb/.test(two), "the first one left: " + two);
    } finally { [MAP.states, MAP.idx] = was; }
  });

  await check("102: Rotation says a household that moved in after the round joins the next one", () => {
    const f = famById(1), r = {...rot(), joining: [1], skipped: [], passed: []}, d = document.createElement("div");
    d.innerHTML = rotRow(f, {...r, round: {...r.round, played: []}}, 0, 1);
    ok(/Joins next round/.test(d.textContent) && !/Waiting/.test(d.textContent), "its row: " + d.textContent);
  });
};
