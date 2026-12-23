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
      ok(/Can they have a baby\? No: they're close relatives/.test(q("#bf-facts").textContent), "Good to know says " + q("#bf-facts").textContent.slice(0, 160));
      await babies(C, A);
      eq(verdict(), "Close relatives", "the two the other way round");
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
      } finally { ["p1", "p2", "gp", "g1"].forEach(g => m.delete(g)); }
    });
  });

  await check("224: Babies offers no alien pregnancy with a child, and says they're too young", async () => {
    const A = simOf("Arthur"), C = simOf("Clara"), T = simOf("Tina");
    await changed([[C, {gender: "Male"}], [T, {gender: "Male"}]], async () => {
      await babies(A, C);
      eq(verdict(), "Too young for a baby", "a man and a boy");
      ok(!q("#babyCarrier"), "an alien pregnancy is offered with a child");
      await babies(A, T);
      eq(verdict(), "Can adopt, not try for a baby", "two men");
      ok(q("#babyCarrier"), "two men have no alien pregnancy choice");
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
};
