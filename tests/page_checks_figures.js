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
};
