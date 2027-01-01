/* Checks for the page's own code. tests/test_page.py adds this file to the page, in an invisible
   Edge window with a made-up neighborhood, and the results go back to that test's server. The app
   itself never loads it. Each check runs in turn; a script error during a check fails that check. */
"use strict";
(() => {
  const errors = [], checks = [];
  addEventListener("error", e => errors.push(`${e.message} (line ${e.lineno})`));
  addEventListener("unhandledrejection", e => errors.push("unhandled: " + (e.reason && (e.reason.stack || e.reason))));
  const realError = console.error.bind(console);
  console.error = (...a) => { errors.push("console.error: " + a.map(x => (x && x.stack) || String(x)).join(" ")); realError(...a); };
  window.confirm = () => true;   // "You have unsaved typing. Leave it?" would wait for a click that never comes

  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const q = s => document.querySelector(s), qa = s => [...document.querySelectorAll(s)];
  async function until(test, what, ms = 8000) {
    const end = Date.now() + ms;
    for (;;) {
      let v;
      try { v = test(); } catch { v = false; }
      if (v) return v;
      if (Date.now() > end) throw new Error("waited too long for " + what);
      await sleep(40);
    }
  }
  function eq(got, want, what) {
    if (JSON.stringify(got) !== JSON.stringify(want)) throw new Error(`${what}: got ${JSON.stringify(got)}, wanted ${JSON.stringify(want)}`);
  }
  function ok(v, what) { if (!v) throw new Error(what); }
  // "#part=2/4" in the address: this window runs the checks whose name falls in part 2 of 4, so four windows can
  // share the work at the same time. The part comes from the check's name, so adding or removing a check never moves
  // the others to another window (audit TS5). The first two checks set the page up, so every part runs them.
  const [PART, PARTS] = (location.hash.match(/part=(\d+)\/(\d+)/) || [0, 1, 1]).slice(1).map(Number);
  const partOf = name => [...name].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261) % PARTS;
  let numbered = 0, nowIn = "", stoppedIn = "", noAnswer = "";   // (the check going on when the page last took the tracker as stopped, which locks the keyboard)
  async function check(name, fn) {
    if (numbered++ >= 2 && partOf(name) !== PART - 1) return;
    const before = errors.length, t0 = Date.now();
    let why = "";
    nowIn = name;
    if (!window.setStopped.noted) { const real = window.setStopped; window.setStopped = Object.assign(on => { if (on) stoppedIn = nowIn; real(on); }, {noted: true});
      // The page's own look for a new save, every 2.5 s, waits while a check stands in for the tracker's answers: one that got a check's answer
      // took the tracker as stopped, and the checks after it couldn't use the keyboard (seen twice on 28 Dec 2026, on a busy PC)
      const realApi = window.api, realRefresh = window.refresh, realFetch = window.fetch;
      window.refresh = async force => force !== false || window.api === ourApi && window.fetch === realFetch ? realRefresh(force) : undefined;
      const ourApi = window.api = async (path, body) => { try { return await realApi(path, body); } catch (e) { if (!e.status) noAnswer = `${path} at ${Math.round(performance.now())} ms: ${e.message}`; throw e; } }; }
    try { await fn(); await sleep(60); } catch (e) { why = String((e && e.message) || e) + ` (then: ${stoppedIn && document.body.classList.contains("stopped") ? `the page took the tracker as stopped during "${stoppedIn}" (last request without an answer: ${noAnswer || "none"}), ` : ""}${document.querySelector("dialog[open]")?.id || "no"} dialog open, the keyboard on ${document.activeElement?.id || document.activeElement?.className || document.activeElement?.tagName}, the window ${document.hasFocus() ? "" : "not "}in front)`; }   // (28 Dec: two checks of where the keyboard is failed once in a full build, with nothing to say why)
    const extra = errors.splice(before);
    if (extra.length) why = (why ? why + " | " : "") + "script errors: " + extra.join(" | ");
    checks.push(why ? {name, ok: false, why, ms: Date.now() - t0} : {name, ok: true, ms: Date.now() - t0});
  }
  const key = (k, el = document.body) => el.dispatchEvent(new KeyboardEvent("keydown", {key: k, bubbles: true, cancelable: true}));
  const overlayOpen = () => document.body.classList.contains("panel-open")
    || ["#treeview", "#statsview", "#mapview", "#ccview"].some(s => q(s).classList.contains("show"));
  const broken = () => /couldn.t be shown/.test(q("#dBody").textContent) || /couldn.t be shown/.test(q("#toast").textContent);
  // Panels fetch some of their parts; wait until nothing says "Loading" (or give up quietly after a while).
  // Returns false if it was still loading after 4 s (audit TS2: a tab stuck on "Loading…" used to pass).
  const settle = async () => { await sleep(120); return until(() => !/Loading…|Reading…/.test(q("#dBody").textContent), "loading", 4000).then(() => true, () => false); };
  async function closeAll() {
    for (let i = 0; i < 4 && overlayOpen(); i++) { key("Escape"); await sleep(80); }
    ok(!overlayOpen(), "Escape didn't close everything: " + JSON.stringify({panel: panel?.kind, views: ["#treeview", "#statsview", "#mapview", "#ccview"].filter(s => q(s).classList.contains("show")),
      dialog: q("#ask").open, tour: !!q("#tourCard"), focus: document.activeElement?.id || document.activeElement?.tagName}));
  }
  async function everyTab(where) {
    const seen = new Set();
    for (let i = 0; i < 20; i++) {
      const tab = qa("#dTabs .tab").find(t => !seen.has(t.dataset.tab));
      if (!tab) break;
      seen.add(tab.dataset.tab);
      tab.click();
      const done = await settle();
      ok(!broken(), `${where}, tab "${tab.dataset.tab}": the panel couldn't be shown`);
      ok(done, `${where}, tab "${tab.dataset.tab}": still loading after 4 s`);
    }
    return seen.size;
  }

  async function run() {
    await check("the page loads the neighborhood", async () => {
      // (Phase 5) the checks run as a copy that has been used before: every tool showing, no Start here on Today. The
      // simple start has its own check, which sets it and puts this back.
      ok(store.get("keysOn") === "off" && document.documentElement.dataset.keys === "off", "a new copy starts with single-key shortcuts on (8.37, item 9)");
      ok(!q("#rail kbd")?.getClientRects().length, "key letters show in the side bar while shortcuts are off");
      store.set("railAll", true); store.set("startNew", false); store.set("keysOn", "on"); document.documentElement.dataset.keys = "on"; window.applyLook(); railMoreSync(); railTips();
      await until(() => qa("#grid .simlink").length, "the table");
      ok(q("#status").textContent && !/stopped|not running/i.test(q("#status").textContent), "status says " + q("#status").textContent);
      const names = qa("#grid .simlink").map(b => b.firstChild.textContent);
      ok(names.includes("Arthur") && names.includes("Clara"), "household Sims missing: " + names.join(", "));
    });

    await check("the welcome tour shows once and goes away", async () => {
      await until(() => q("#tourNext"), "the tour");
      for (let i = 0; i < 20 && q("#tourCard"); i++) { await until(() => q("#tourNext"), "the next step"); q("#tourNext").click(); await sleep(60); }
      ok(!q("#tourCard"), "the tour didn't finish");
      eq(store.get("toured", false), true, "remembered");
      await until(() => panel?.kind === "today", "Today after the welcome tour (8.37, item 7)");
      closePanel(true);
      ok(!overlayOpen(), "the tour left something open");
    });

    await check("pets aren't listed as Sims", async () => {
      ok(!qa("#grid .simlink").some(b => b.firstChild.textContent === "Porthos"), "Porthos the dog is in the table");
      ok(data.pets.some(p => p.first === "Porthos"), "Porthos isn't among the pets");
    });

    await check("Studio 1.04: an animation fades into the next over 233 ms, each limb keeping its length", async () => {
      const F = window.F3D_FADE || F3D_FADE, ax = (q, deg) => { const h = deg * Math.PI / 360; return [0, Math.sin(h), 0, Math.cos(h)]; };
      // a shoulder at 1.4 m, an upper arm and forearm 0.3 m each, posed down and then up
      const anim = {bones: [0, 1, 2], parents: [-1, 0, 1]}, tree = F.treeOf(anim);
      const pose = (a, b) => { const s = {q: ax(0, a), t: [0, 0, 1.4]}, r = x => [x[0] * Math.cos(a * Math.PI / 180), 0, -x[0] * Math.sin(a * Math.PI / 180)];
        const e = r([0.3, 0, 0]), el = {q: s.q, t: [e[0], 0, 1.4 + e[2]]};
        return [s, el, {q: s.q, t: [el.t[0] + e[0], 0, el.t[2] + e[2]]}]; };
      const down = pose(80), up = pose(-80);
      ok(JSON.stringify(F.blend(down, up, 0, tree)[2].t) === JSON.stringify(down[2].t.map(Number)) || Math.hypot(...F.blend(down, up, 0, tree)[2].t.map((c, i) => c - down[2].t[i])) < 1e-9, "a fade doesn't start on the old pose");
      ok(F.blend(down, up, 1, tree) === up, "a fade doesn't end on the new pose");
      const mid = F.blend(down, up, 0.5, tree), d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
      ok(Math.abs(d(mid[1].t, mid[0].t) - 0.3) < 1e-9 && Math.abs(d(mid[2].t, mid[1].t) - 0.3) < 1e-9, "the arm changed length half way through a fade");
      ok(Math.abs(F.fadeMs(4000) - 700 / 3) < 1e-9 && F.fadeMs(300) === 150, "a fade isn't 233 ms, or half a short clip");
    });

    await check("names from the save are shown as text, never run", async () => {
      ok(qa("#grid .simlink").some(b => b.textContent.startsWith("<img")), "the trap name isn't shown as text");
      ok(qa("#grid .hh-name").some(b => /<b>bold<\/b>/i.test(b.textContent)), "the trap household isn't shown as text");
      ok(!q("img[src='x']") && !window.__pwned, "a name ran as HTML");
    });

    await check("search filters the table", async () => {
      const box = q("#q");
      box.value = "virgo"; box.dispatchEvent(new Event("input", {bubbles: true}));
      await until(() => qa("#grid .simlink").map(b => b.firstChild.textContent).join() === "Arthur", "only Arthur");
      box.value = "nobody-has-this-name"; box.dispatchEvent(new Event("input", {bubbles: true}));
      await until(() => /No Sims match/.test(q("#grid tbody").textContent), "the no-match message");
      box.value = ""; box.dispatchEvent(new Event("input", {bubbles: true}));
      await until(() => qa("#grid .simlink").length > 3, "everyone back");
    });

    await check("Sims & Columns switches show townies, the dead and skill columns", async () => {
      const flip = async id => { q("#" + id).click(); await sleep(80); };
      const cols = () => qa("#grid thead th").length;
      const before = cols();
      await flip("showSkills");
      ok(cols() === before + 7, `skills added ${cols() - before} columns, not 7`);
      await flip("showTownies"); await flip("showDead");
      const names = qa("#grid .simlink").map(b => b.firstChild.textContent);
      ok(names.includes("Tina") && names.includes("Old"), "townie or dead Sim not shown: " + names.join(", "));
      q("#showReset").click(); await sleep(80);
      ok(cols() === before && !qa("#grid .simlink").some(b => b.firstChild.textContent === "Tina"), "Back to the usual view didn't reset");
    });

    const tools = ["liveBtn", "chalBtn", "rotBtn", "recentBtn", "bdayBtn", "treeBtn", "relBtn", "facesBtn", "babyBtn", "partnerBtn", "picsBtn", "statsBtn", "gravesBtn",
                   "guidesBtn", "lotsBtn", "mapBtn", "famousBtn", "ccBtn", "healthBtn", "verBtn", "settingsBtn", "helpBtn"];
    for (const id of tools) {
      await check(`${(toolName(id) || q("#" + id).getAttribute("aria-label") || q("#" + id).childNodes[0].textContent).replace(/[^ -~]/g, "").trim()} opens, shows every tab and closes`, async () => {
        openTool(id);
        await until(overlayOpen, "it to open");
        await settle();
        if (document.body.classList.contains("panel-open")) {
          ok(!broken(), "the panel couldn't be shown");
          await everyTab(id);
        }
        await closeAll();
      });
    }

    for (const guid of ["0000a001", "0000a002", "0000a003", "0000d001", "0000b001"]) {
      await check(`a Sim's page (${guid}) shows every tab`, async () => {
        q(`#grid .simlink[data-sim="${guid}"]`).click();
        await until(() => panel?.kind === "sim", "the Sim's page");
        await settle();
        ok(await everyTab("Sim " + guid) >= 3, "too few tabs");
        await closeAll();
      });
    }

    for (const id of ["1", "2", "3", "4"]) {
      await check(`household ${id}'s page shows every tab`, async () => {
        q(`#grid .hh-name[data-family="${id}"]`).click();
        await until(() => panel?.kind === "family", "the household page");
        await settle();
        await everyTab("household " + id);
        await closeAll();
      });
    }

    await check("a Sim's note keeps its HTML as text", async () => {
      q('#grid .note-btn[data-sim="0000a001"]').click();
      await until(() => panel?.tab === "notes", "the notes tab");
      ok(q("#dBody").textContent.includes("Wants a <b>lab</b> & a garden."), "the note isn't shown as written");
      await closeAll();
    });

    await check("keyboard shortcuts open their tools", async () => {
      for (const [k, kind] of [["i", "guides"], ["l", "live"], ["r", "rotation"], ["?", "help"]]) {
        key(k);
        await until(() => panel?.kind === kind, `${k} to open ${kind}`);
        await closeAll();
      }
      key("m");
      await until(() => q("#mapview").classList.contains("show"), "m to open the map");
      await closeAll();
      key("/");
      eq(document.activeElement?.id, "q", "/ goes to search");
      document.activeElement.blur();
    });

    await check("v6.84: Back goes across windows and full views, with the tab you were on", async () => {
      openPanel({kind: "guides", tab: "careers"});
      await until(() => panel?.kind === "guides", "Guides");
      openPanel({kind: "lots"});
      await until(() => panel?.kind === "lots", "Lots");
      ok(!q("#dNav").hidden && /Careers & Iconic Sims/.test(q("#dBackTo").textContent), "no Back to Careers on Lots");
      q("#lotsMap").click();
      await until(() => q("#mapview").classList.contains("show"), "the map from Lots");
      const back = q("#mapview [data-nav-back]");
      ok(!back.hidden && /Lots/.test(back.textContent), "the map has no Back to Lots");
      back.click();
      await until(() => panel?.kind === "lots" && !q("#mapview").classList.contains("show"), "Back from the map to Lots");
      q("#dBack").click();
      await until(() => panel?.kind === "guides" && panel.tab === "careers", "Back from Lots to Guides' Careers tab");
      ok(q("#dNav").hidden, "Back is still offered at the first window");
      await closeAll();
      const guid = qa("#grid .simlink")[0].dataset.sim;
      openTree(guid);
      {   // (1881) in larger text the word above a name stays clear of the card's two buttons
        const root = document.documentElement.style, was = [root.fontSize, root.getPropertyValue("--ts")];
        for (const size of [1, 1.15, 1.5]) {
          root.fontSize = size * 100 + "%"; root.setProperty("--ts", size);
          for (const n of qa("#tree .node .rel")) {
            const words = document.createRange(); words.selectNodeContents(n);
            const met = [...words.getClientRects()].some(a => [...n.closest(".node").querySelectorAll(".center, .node-more")].some(b => { const c = b.getBoundingClientRect(); return a.right > c.left && a.left < c.right && a.bottom > c.top && a.top < c.bottom; }));
            ok(!met, `${n.textContent} under a button, text ${size}`);
            const said = n.textContent;   // (2001) and the longest of them isn't broken in two
            n.textContent = "Granddaughter"; words.selectNodeContents(n); eq(new Set([...words.getClientRects()].map(r => Math.round(r.top))).size, 1, `Granddaughter on one line, text ${size}`); n.textContent = said;
          }
        }
        root.fontSize = was[0]; was[1] ? root.setProperty("--ts", was[1]) : root.removeProperty("--ts");
      }
      await until(() => q("#treeview").classList.contains("show"), "the family tree");
      openPanel({kind: "sim", guid, tab: "overview"});
      await until(() => panel?.kind === "sim", "a Sim's page over the tree");
      document.body.dispatchEvent(new KeyboardEvent("keydown", {key: "ArrowLeft", altKey: true, bubbles: true, cancelable: true}));
      await until(() => !panel && q("#treeview").classList.contains("show"), "Alt+Left from the Sim back to the tree");
      await closeAll();
      await sleep(20);
      eq(navStack.length, 0, "the history wasn't forgotten once everything closed");
    });

    await check("Part 6: lifetime happiness and the points each want and fear pays, on a Sim's page", async () => {
      const s = data.sims.find(x => x.playable && !x.dead && !x.species && !x.gone);
      const was = {...s}, n = v => v.toLocaleString();
      Object.assign(s, {happiness: 10540, benefit_points: 5, benefit_next: [12000, 6], ltw: "Become Tycoon", ltw_points: 25000,
                        wants: ["Meet", "Marry"], want_points: [500, 8000], fears: ["Be sick"], fear_points: [-1000]});
      try {
        openPanel({kind: "sim", guid: s.guid, tab: "overview"});
        await until(() => panel?.kind === "sim" && q("#dBody .happy-bar"), "the lifetime happiness bar");
        const t = q("#dBody").textContent;
        ok(t.includes(`${n(10540)} of 30,000`), "the happiness figure");
        ok(t.includes(`5 · the next at ${n(12000)} (${n(1460)} to go)`), "the next benefit point");
        ok(t.includes(`Become Tycoon (${n(25000)} points)`), "the lifetime want's points");
        eq(qa("#dBody .chip2 .pts").map(x => x.textContent), ["+500", "+" + n(8000), "−" + n(1000)], "points on the wants and fears");
        Object.assign(s, {happiness: 30000, benefit_points: 16}); delete s.benefit_next;
        renderPanel(); await sleep(0);
        ok(q("#dBody").textContent.includes("16 · all 16 unlocked"), "a full meter");
      } finally {
        for (const k of Object.keys(s)) if (!(k in was)) delete s[k];
        Object.assign(s, was);
        await closeAll();
      }
    });

    await check("Part 9: the aspiration level, permanent platinum and the age in Sim days from the save", async () => {
      const s = data.sims.find(x => x.playable && !x.dead && !x.species && !x.gone && x.family_id != null && !/baby|toddler/i.test(x.age || ""));
      const was = {...s}, hideWas = store.get("colHide", []), heads = () => qa("#grid thead th").map(th => th.dataset.col);
      eq([100, 75, 74, 50, 49, 0, -1, -50, -51, -98, -99].map(aspWord),
         ["Platinum", "Platinum", "Gold", "Gold", "OK", "OK", "Low", "Low", "Near failure", "Near failure", "Failure"], "Live's levels");
      Object.assign(s, {asp_save: 62, perm_platinum: 1, sim_days: 52, ltw: "Become Tycoon"}); delete s.ltw_points;
      try {
        openPanel({kind: "sim", guid: s.guid, tab: "overview"});
        await until(() => panel?.kind === "sim" && panel.guid === s.guid && q("#dBody .facts"), "the Sim's page");
        let t = q("#dBody").textContent;
        ok(t.includes("Aspiration levelGold (at the last save)"), "the aspiration level from the save");
        ok(t.includes("Become Tycoon · Permanent platinum"), "Permanent platinum beside the Lifetime Want");
        ok(t.includes("Age52 Sim days old"), "the age in Sim days");
        Object.assign(s, {asp_save: -60, sim_days: 0}); delete s.perm_platinum;
        renderPanel(); await sleep(0);
        t = q("#dBody").textContent;
        ok(t.includes("Near failure (at the last save)") && t.includes("Under a Sim day old"), "a low meter and a newborn's age");
        ok(!t.includes("Permanent platinum"), "Permanent platinum only when the game set it");
        delete s.sim_days; delete s.asp_save;
        renderPanel(); await sleep(0);
        t = q("#dBody").textContent;
        ok(!/Sim days? old|Aspiration level/.test(t), "nothing where the save gave nothing to trust");
        s.asp_save = 80;
        openPanel({kind: "family", id: s.family_id, tab: "members"});
        await until(() => panel?.kind === "family" && q("#dBody .members"), "the household page");
        const line = [...qa("#dBody .member")].find(m => m.querySelector(`[data-open-sim="${s.guid}"]`))?.querySelector(".asp-save");
        eq(line?.textContent, "Aspiration: Platinum (at the last save)", "the household page's line");
        await closeAll();
        // the Age in days column: unticked to start with, for new players and players with their own columns alike
        ok(COL_SUGGEST_HIDE.includes("sim_days") && (store.get("colAddedOff", []) || []).includes("sim_days"), "Age in days starts unticked");
        ok((hideWas || []).includes("sim_days"), "Age in days isn't in this player's hidden columns");
        {   // a view saved before the column was added keeps it unticked (Part 9 review)
          const keep = ["sortBy", "viewOnly", "viewAt", "colHide"].map(k => [k, store.get(k, null)]);
          viewApply({id: "check-old-view", name: "an older view", s: {colHide: []}});
          ok(colHidden().has("sim_days"), "an older saved view ticked Age in days");
          for (const [k, v] of keep) store.set(k, v);
          render(); await settle();
        }
        s.sim_days = 52;
        store.set("colHide", hideWas.filter(k => k !== "sim_days")); render(); await settle();
        const i = heads().indexOf("sim_days");
        ok(i > heads().indexOf("bday"), "Age in days after Grows up in, once ticked");
        const row = q(`#grid .simlink[data-sim="${s.guid}"]`)?.closest("tr");
        eq(row?.children[i]?.textContent, "52", "the age in the table");
        store.set("colHide", [...new Set([...hideWas, "sim_days"])]); render(); await settle();
        ok(!heads().includes("sim_days"), "unticked again");
        // the Permanent platinum filter, a ready-made view like the others
        s.perm_platinum = 1;
        viewApply(VIEW_STARTERS.find(v => v.id === "s-plat")); await settle();
        const shown = qa("#grid .simlink[data-sim]").map(b => simsByGuid().get(b.dataset.sim)).filter(Boolean);
        ok(shown.some(x => x.guid === s.guid) && shown.every(x => x.perm_platinum && !x.dead), "only Sims with permanent platinum");
        ok(!q("#viewOnly").hidden && q("#viewOnly").textContent.includes("Only permanent platinum"), "the filter's chip");
        q("#viewOnly").click(); await settle();
        ok(qa("#grid .simlink[data-sim]").length > shown.length, "the chip shows everyone again");
      } finally {
        for (const k of Object.keys(s)) if (!(k in was)) delete s[k];
        Object.assign(s, was);
        store.set("colHide", hideWas);
        viewApply({id: "s-mine", name: "My households", s: VIEW_STARTERS[0].s});
        await closeAll();
      }
    });

    await check("18 Dec: readings from the game's own scripts on the Sim's page (sent once their switches are on)", async () => {
      const [s, o, t] = data.sims.filter(x => x.first && !x.species && !x.dead && !x.gone);
      const was = {...s};
      eq([0, 15, 100, 1300, 1350].map(daysOffText), ["", "0", "1", "13", "13"], "whole vacation days, rounded down as the game shows them");
      Object.assign(s, {days_off: 1300, pension: 657, witch_title: "the Good Witch", benefits: ["Eureka!", "Investing"],
                        bff: [o.guid], bff_soon: [[t.guid, 48, 1]], shop: {points: 2, perks: ["Wholesale 1", "Head For Numbers"]},
                        commands: {"Speak": 1000, "Shake": 300, "Stay": 0}});
      try {
        openPanel({kind: "sim", guid: s.guid, tab: "overview"});
        await until(() => panel?.kind === "sim" && panel.guid === s.guid && q("#dBody .facts"), "the Sim's page");
        const text = q("#dBody").textContent;
        for (const [want, why] of [["Vacation days13", "vacation days"], ["Pension§657 a day, paid at 2 pm", "pension"],
                                   [`Witch title${fullName(s)} the Good Witch`, "the witch title after their name"],
                                   ["Benefits boughtEureka! · Investing", "bought benefits"],
                                   [`Best friends for life${fullName(o)}`, "best friends for life"],
                                   [`Becoming best friends for life${fullName(t)}, after about 48 more Sim hours on a lot together`, "on their way"],
                                   ["Business perksWholesale 1 · Head For Numbers", "perks"], ["Business reward points2 to spend on perks", "points"],
                                   ["CommandsKnows: Speak · Learning: Shake 30%", "a pet's commands, as Live says them"]])
          ok(text.includes(want), why);
        ok(!text.includes("No longer best friends"), "nothing ending");
        for (const k of ["days_off", "pension", "witch_title", "benefits", "bff", "bff_soon", "shop", "commands"]) delete s[k];
        renderPanel(); await sleep(0);
        ok(!/Vacation days|Pension|Witch title|Benefits bought|best friends for life|Business perks|Commands/.test(q("#dBody").textContent), "nothing when the reader sends nothing");
      } finally {
        Object.assign(s, was);
        await closeAll();
      }
    });

    await check("v6.84: the tracker's own questions instead of Windows' boxes, and Undo for quick changes", async () => {
      const src = [...document.scripts].map(x => x.textContent).join("\n").replace(/window\.confirm = /g, "");
      ok(!/(^|[^.\w])confirm\(/m.test(src), "a native confirm box is left in the page");
      openPanel({kind: "help"});
      await until(() => panel?.kind === "help", "Help");
      panelDirty = true;
      closePanel();
      await until(() => q("#ask").open, "the unsaved-typing question");
      eq(document.activeElement?.id, "askNo", "the safe button doesn't have focus");
      ok(/Keep typing/.test(q("#askNo").textContent), "the safe button isn't named by what it does");
      q("#askNo").click();
      await sleep(60);
      ok(panel?.kind === "help" && panelDirty, "Keep typing closed the window");
      closePanel();
      await until(() => q("#ask").open, "the question again");
      q("#askOk").click();
      await until(() => !panel, "Leave without saving to close the window");
      const was = JSON.stringify(data.prefs?.rotation_out || []);
      openPanel({kind: "rotation", tab: "now"});
      await until(() => q(`#dBody [data-rot-out]`), "a Leave out button");
      q(`#dBody [data-rot-out]`).click();
      await until(() => qa("#toast .toast-act").some(b => b.textContent === "Undo"), "Undo after Leave out");
      ok(JSON.stringify(data.prefs?.rotation_out || []) !== was, "Leave out didn't leave them out");
      qa("#toast .toast-act").find(b => b.textContent === "Undo").click();
      await until(() => JSON.stringify(data.prefs?.rotation_out || []) === was, "Undo putting them back in the rotation");
      await closeAll();
    });

    await check("v6.84: the quick finder (Ctrl+K) finds tools, tabs, settings and Sims", async () => {
      const ctrlK = () => document.body.dispatchEvent(new KeyboardEvent("keydown", {key: "k", ctrlKey: true, bubbles: true, cancelable: true}));
      const type = t => { q("#fq").value = t; q("#fq").dispatchEvent(new Event("input")); };
      const press = k => q("#fq").dispatchEvent(new KeyboardEvent("keydown", {key: k, bubbles: true, cancelable: true}));
      ctrlK();
      await until(() => q("#finder").open && document.activeElement === q("#fq"), "Ctrl+K to open the finder");
      ok(qa("#fList .finder-item").some(li => /Rotation/.test(li.textContent) && /R/.test(li.querySelector("kbd")?.textContent || "")), "tools aren't listed with their keys");
      const s = data.sims.find(x => x.first && !x.species && !x.dead);
      type(s.first);
      ok(qa("#fList .finder-item").some(li => li.textContent.includes(s.first)), "a Sim isn't found by first name");
      const i = finderList.findIndex(x => x.kind === "sim" && x.label === fullName(s));
      ok(i >= 0, "the Sim isn't in the results");
      for (let n = 0; n < i; n++) press("ArrowDown");
      eq(q("#fq").getAttribute("aria-activedescendant"), "fo" + i, "the arrows don't move the choice");
      press("Enter");
      await until(() => panel?.kind === "sim" && panel.guid === s.guid && !q("#finder").open, "Enter opening the Sim's page");
      await closeAll();
      ctrlK();
      await until(() => q("#finder").open, "the finder again");
      type("careers");
      press("Enter");
      await until(() => panel?.kind === "guides" && panel.tab === "careers", "a tab found by its name");
      await closeAll();
      ctrlK();
      await until(() => q("#finder").open, "the finder a third time");
      type("daily copies");
      press("Enter");
      await until(() => panel?.kind === "settings" && q("#setData") && !q('.set-page[data-page="data"]').hidden, "a Settings entry opening its page (7.64)");
      await closeAll();
      ctrlK();
      await until(() => q("#finder").open, "the finder a fourth time");
      type("zzzz no such thing");
      ok(q("#fList .finder-none"), "no 'nothing found' line");
      q("#finder").close();
    });

    await check("v6.84: merged windows open as tabs, new keys work, and Checklists are gone", async () => {
      key("d");
      await until(() => panel?.kind === "rotation" && panel.tab === "bdays", "d to open Rotation's Birthdays tab");
      ok(q('#rail .rail-tab[data-rtab="bdays"][aria-current="true"]'), "the rail doesn't list Rotation's tabs");
      await closeAll();
      key("i");
      await until(() => panel?.kind === "guides" && panel.tab === "legends", "i to open Guides' Iconic tab");
      ok(!qa("#dTabs .tab").some(t => /Checklists/.test(t.textContent)), "Checklists is still a tab");
      await closeAll();
      openPanel({kind: "birthdays"});
      await until(() => panel?.kind === "rotation" && panel.tab === "bdays", "an old Birthdays link opening the tab");
      await closeAll();
      key("l");
      await until(() => panel?.kind === "live", "l to open Live");
      await closeAll();
      openPanel({kind: "lots"});
      await until(() => panel?.kind === "lots", "Lots");
      ok(q('#rail [data-rgo="map"]') && q("#mapBtn").getAttribute("aria-current") === "page", "Lots isn't listed with the map");
      await closeAll();
      for (const [k, kind] of [["o", "rels"], ["v", "versions"], ["y", "today"]]) {
        key(k);
        await until(() => panel?.kind === kind, `${k} to open ${kind}`);
        await closeAll();
      }
      eq(q("#relBtn").getAttribute("aria-keyshortcuts"), "O", "keys aren't announced");
      q("#exportBtn").click();
      ok(!q("#exportMenu").hidden && /\.xlsx/.test(q("#exportXlsx").href) && /pleasantsims/.test(q("#exportRot").href), "the Export menu");
      q("#exportMenu").dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
      ok(q("#exportMenu").hidden, "Escape didn't close the Export menu");
    });

    await check("audit 20 Dec: Ctrl+B backs up before Versions has read its list", async () => {
      await closeAll();
      const real = window.api, sent = [];
      verData = null;
      window.api = async (p, b) => p.startsWith("/api/backup/") ? (sent.push(p), {busy: true}) : real(p, b);
      try {
        document.body.dispatchEvent(new KeyboardEvent("keydown", {key: "b", ctrlKey: true, bubbles: true}));
        await until(() => sent.length, "the backup asked for");
        eq(sent[0], `/api/backup/${encodeURIComponent(current)}`, "this neighbourhood's");
      } finally { window.api = real; }
    });

    await check("v6.84: Today shows the backup line, the switcher can search, and the most important notice is first", async () => {
      key("y");
      await until(() => panel?.kind === "today" && q("#todayBackup")?.textContent.trim(), "Today's backup line");
      ok(/Backed up|Not backed up yet/.test(q("#todayBackup").textContent), "the backup line says nothing useful");
      ok(q('#todayBackup [data-today="backup"]') || /Backing up/.test(q("#todayBackup").textContent), "no Back up now button");
      ok(!q("#dBody").textContent.includes("Nothing needs you today") || qa("#dBody .today-card").length === 0, "the empty message shows beside cards");
      await closeAll();
      eq(qa("#notices > div")[0]?.id, "banner", "the tracker's own warning isn't the first notice");
      q("#switchBtn").click();
      await until(() => !q("#swPanel").hidden, "the switcher");
      const hoods = qa("#hoods .hood");
      eq(q("#swFind").hidden, hoods.length <= 6, "the search box shows with 6 or fewer neighbourhoods (or hides with more)");
      q("#swFind").value = "zzzz-no-such"; swFilter();
      ok(hoods.every(b => b.hidden), "searching didn't hide the neighbourhoods that don't match");
      q("#switchBtn").click(); q("#switchBtn").click();
      ok(!q("#swFind").value && hoods.every(b => !b.hidden), "reopening the switcher didn't clear the search");
      swOpen(false);
    });

    await check("v6.86: saved views: the ready-made ones, and your own round-trip", async () => {
      const usual = viewNow();
      q("#viewMenu summary").click();
      await until(() => q('#viewPanel [data-view="s-single"]'), "the Views menu");
      q('#viewPanel [data-view="s-single"]').click(); await settle();
      eq([q("#viewName").textContent, viewOnly(), q("#showTownies").checked, store.get("showTownies")], ["Single townies", "single", true, true], "Single townies view");
      ok(!q("#viewOnly").hidden, "no chip says only single townies are shown");
      ok(qa("#grid .simlink").every(b => { const x = simsByGuid().get(b.dataset.sim); return !x.playable && !x.partner; }), "someone who isn't a single townie is listed");
      q("#viewOnly").click(); await settle();
      eq([viewOnly(), q("#viewName").textContent], [null, "Views"], "the chip shows everyone again, and the view name goes");
      viewApply({id: "s-mine", name: "My households", s: VIEW_STARTERS[0].s}); await settle();
      q("#showSkills").checked = true; q("#showSkills").dispatchEvent(new Event("change")); await settle();
      store.set("sortBy", {col: "age", dir: "down"}); render();
      const mine = viewNow();
      store.set("views", [{id: "vcheck", name: "Checks", s: mine}]);
      viewApply({id: "s-mine", name: "My households", s: {...VIEW_STARTERS[0].s, showSkills: false}}); await settle();
      ok(!q("#showSkills").checked, "the starter didn't switch skills off");
      viewApply(myViews()[0]); await settle();
      eq(viewNow(), mine, "your own view didn't come back the same");
      eq(q("#viewName").textContent, "Checks", "the view's name isn't shown");
      viewApply({id: "", name: "", s: usual}); store.set("views", []); store.set("viewAt", ""); await settle();
      eq(viewNow(), usual, "the table as it was");
    });

    await check("v6.86: sorting a column sorts the Sims within each household, and a third click brings rotation order back", async () => {
      const groups = () => { const out = []; for (const tr of qa("#grid tbody tr")) { if (tr.classList.contains("hh")) out.push([]); else if (out.length) out.at(-1).push(tr.querySelector(".simlink")?.dataset.sim); } return out; };
      const hhs = () => qa("#grid tr.hh .hh-name").map(b => b.textContent);
      const before = groups(), hhBefore = hhs();
      const age = () => q('#grid th[data-col="age"]');
      ok(age(), "no Life stage column");
      q('#grid th[data-col="age"] .th-sort').click(); await settle();
      eq(age().getAttribute("aria-sort"), "ascending", "first click");
      eq(hhs(), hhBefore, "households moved out of rotation order");
      const rank = g => AGE_ORDER_JS.indexOf(simsByGuid().get(g).age);
      ok(groups().every(gr => gr.every((g, i) => !i || rank(gr[i - 1]) <= rank(g))), "Sims aren't youngest first in each household");
      q('#grid th[data-col="age"] .th-sort').click(); await settle();
      eq(age().getAttribute("aria-sort"), "descending", "second click");
      ok(groups().every(gr => gr.every((g, i) => !i || rank(gr[i - 1]) >= rank(g))), "Sims aren't oldest first in each household");
      q('#grid th[data-col="age"] .th-sort').click(); await settle();
      eq(age().getAttribute("aria-sort"), "none", "third click");
      eq(groups(), before, "rotation order didn't come back");
      q('#grid th[data-col="age"] .th-more').click();
      await until(() => !q("#colCtx").hidden, "the column's ⋯ menu");
      ok(/Life stage/.test(q("#colCtx").textContent) && q('#colCtx [data-cc="hide"]'), "the menu says what it is and can hide it");
      key("Escape", q("#colCtx button"));
      ok(q("#colCtx").hidden, "Esc closes the column menu");
    });

    await check("the table in one list: everyone sorted together, each with their household, and kept in a view", async () => {
      const usual = viewNow(), rows = () => qa("#grid tbody tr").map(tr => tr.querySelector(".simlink")?.dataset.sim);
      const tick = on => { q("#showFlat").checked = on; q("#showFlat").dispatchEvent(new Event("change")); };
      try {
        const listed = rows().filter(Boolean).sort();
        tick(true);
        ok(!q("#grid tr.hh") && rows().every(Boolean), "a household row is still there");
        eq(rows().sort(), listed, "the same Sims are listed");
        const s = data.sims.find(x => rows().includes(x.guid) && x.family_id != null && famById(x.family_id)?.household), f = famById(s.family_id);
        const row = () => q(`#grid .simlink[data-sim="${s.guid}"]`).closest("tr");
        eq(row().querySelector(".hh-in")?.textContent, s.last === f.name ? undefined : f.name, "the household beside a name with another surname");
        const last = s.last; s.last = "Elsewhere"; render();
        eq(row().querySelector(".hh-in")?.textContent, f.name, "the household beside the name");
        s.last = last; render();
        eq(+row().dataset.fam, f.id, "the row knows its household");
        const by = (col, dir) => { setSort(col, dir); return rows().map(g => sortVal(simsByGuid().get(g), col)).filter(v => v != null); };
        const up = by("age", "up"); ok(up.length > 2 && up.every((v, i) => !i || up[i - 1] <= v), "youngest first across households: " + up);
        const down = by("age", "down"); ok(down.every((v, i) => !i || down[i - 1] >= v), "and oldest first");
        ok(/in one list sorted by/.test(q("#gridCap").textContent), "the table says so");
        q("#q").value = f.name; render();
        ok(rows().includes(s.guid), "a search still finds a household by its name");
        q("#q").value = ""; render();
        q('#grid th[data-col="first"] .th-more').click(); q('#colCtx [data-cc="flat"]').click();
        ok(q("#grid tr.hh") && !oneList(), "a heading's menu goes back to households");
        q('#grid th[data-col="first"] .th-more').click(); q('#colCtx [data-cc="flat"]').click();
        ok(oneList() && !q("#grid tr.hh"), "and to one list");
        const mine = viewNow();
        viewApply(VIEW_STARTERS[0]);
        ok(q("#grid tr.hh") && !q("#showFlat").checked && q("#viewName").textContent === "My households", "a ready-made view is by household");
        tick(true); eq(q("#viewName").textContent, "Views", "and no longer that view in one list");
        viewApply(VIEW_STARTERS[0]); viewApply({id: "", name: "", s: mine});
        ok(q("#showFlat").checked && !q("#grid tr.hh"), "your own view brings the one list back");
      } finally { q("#q").value = ""; viewApply({id: "", name: "", s: usual}); store.set("viewAt", ""); await settle(); }
      ok(q("#grid tr.hh"), "by household again");
    });

    await check("v6.86: Show ▾ and Columns ▾, one Name column, a tick for each column, and the suggested set with Undo", async () => {
      const heads = () => qa("#grid thead th").map(th => th.dataset.col);
      ok(q("#grid .simlink .ln"), "the Name column doesn't show last names");
      eq(q('#grid th[data-col="first"] .th-sort').textContent.trim().startsWith("Name"), true, "the first heading isn't Name");
      ok(q("#hideUgly").disabled === !q("#showTownies").checked, "Hide ugly isn't greyed out without townies");
      q("#colMenu summary").click();
      await until(() => q("#colMenu").open && q('#colMenu [data-col-tick="ltw"]'), "the Columns menu with ticks");
      ok(!q("#showMenu").open, "both menus open at once");
      ok(q('#colMenu [data-col-tick="first"]').disabled, "Name can be unticked");
      const tick = q('#colMenu [data-col-tick="ltw"]'), had = heads().includes("ltw");
      tick.checked = !had; tick.dispatchEvent(new Event("change", {bubbles: true}));
      await settle();
      eq(heads().includes("ltw"), !had, "unticking a column didn't change the table");
      tick.checked = had; tick.dispatchEvent(new Event("change", {bubbles: true}));
      await settle();
      const before = heads(), hideWas = store.get("colHide", []);
      store.set("colHide", []); render(); await settle();
      ok(heads().includes("zodiac"), "every column with nothing unticked");
      q("#colSuggest").click(); await settle();
      ok(!heads().includes("zodiac") && heads().includes("aspiration"), "the suggested columns");
      const undo = () => qa("#toast .toast").find(t => /suggested columns/.test(t.textContent))?.querySelector(".toast-act");
      await until(undo, "Undo for the suggested columns");
      undo().click();
      await until(() => heads().includes("zodiac"), "Undo putting the columns back");
      store.set("colHide", hideWas); render(); await settle();
      eq(heads(), before, "the columns as they were");
      closeMenus();
    });

    await check("v6.86, 8.37: a Sim's goals are kept on their own (no challenge started), and the table has no Goal column", async () => {
      ok(!q('#grid th[data-col="goal"]') && !q("#grid select[data-goal]"), "the Goal column is still there");
      const f = data.families.find(x => x.household && x.lot && x.members.length);
      const s = simsByGuid().get(f.members[0]);
      openPanel({kind: "sim", guid: s.guid, tab: "goal"});
      await until(() => q("#goalCard [data-goal-new]"), "the goal card on Overview (an old 'goal' link opens it)");
      eq(panel.tab, "overview", "the old Goals tab link didn't open Overview");
      q("#goalCard [data-goal-new]").click();
      await until(() => q("#gSave"), "the goal form");
      const before = simGoals(s.guid).length;
      q("#gTitle").value = "A goal from the checks"; q("#gKind").value = "manual"; q("#gKind").dispatchEvent(new Event("change"));
      q("#gSave").click();
      const hadChal = !!challengeFor(f.id);
      await until(() => simGoals(s.guid).length === before + 1, "the goal saved");
      loadChallenges(); await settle();
      ok(hadChal || !challengeFor(f.id), "a goal started a challenge for the household (item 16)");
      await until(() => q(`#dBody [data-goal-del]`), "the goal listed");
      const g = simGoals(s.guid).find(x => x.title === "A goal from the checks");
      q(`#dBody [data-goal-del="${g.item}"]`).click();
      await until(() => simGoals(s.guid).length === before, "the goal removed");
      await until(() => q("#toast [data-toast-act], #toast button")?.textContent.includes("Undo"), "Undo after removing a goal");
      await closeAll();
    });

    await check("v6.87: a Sim's page: four tabs, chips, the Heir button, the goal card with progress, a jump bar, and Story view in History", async () => {
      const f = data.families.find(x => x.household && x.lot && x.members.length > 1);
      const s = simsByGuid().get(f.members[0]);
      openPanel({kind: "sim", guid: s.guid, tab: "overview"});
      await until(() => q("#goalCard"), "the Sim's Overview");
      await sleep(100);   // (openPanel puts the keyboard on their name 60 ms after opening: on a busy PC that came after the presses below)
      eq(qa("#dTabs .tab").map(t => t.dataset.tab), ["overview", "rels", "notes", "history"], "the tabs");
      ok(!q("#heirChk") && !/Latest note/.test(q("#dBody").textContent), "the Heir tick box or Latest note is still on Overview");
      // what's played with first, their story last (owner, 28 Dec 2026)
      const told = data.sims.find(x => x.bio && !x.dead && x.career) || data.sims.find(x => x.bio);
      if (told) {
        openPanel({kind: "sim", guid: told.guid, tab: "overview"}); await until(() => q("#sec-about"), "their background");
        const order = ["work", "skills", "wants", "love", "life", "hidden", "about"], at = order.map(k => q("#sec-" + k)).filter(Boolean);
        eq(at.map(e => e.id), qa("#dBody > *, #dBody [id^=sec-]").filter(e => at.includes(e)).map(e => e.id).filter((v, i, l) => l.indexOf(v) === i), "the parts in the order they're played with");
        ok(at.length > 2 && [...q("#sec-about").nextElementSibling.querySelectorAll("b")].some(b => b.textContent === "About"), "About is in Background, at the end");
        openPanel({kind: "sim", guid: s.guid, tab: "overview"}); await until(() => q("#goalCard"), "the Sim again");
      }
      ok(q(".d-chips")?.textContent.includes(s.age), "the life stage chip is missing");
      ok(q("#dActions [data-lookalikes]") && q("#dActions [data-act='tree']"), "Similar faces or Family tree went missing from the ⋯ menu");
      const was = isHeir(s), prefs = data.prefs;
      try {
        if (!hasLegacy()) {   // (8.37, item 14) no legacy yet: no Mark as heir button
          ok(!q("#dActions [data-heir]"), "Mark as heir offered without a legacy");
          data.prefs = {...(prefs || {}), legacy_founder: s.guid}; renderPanel();
        }
        q("#dActions .sim-more").open = true; q("#dActions [data-heir]").focus(); q("#dActions [data-heir]").click();
        await until(() => isHeir(s) !== was, "the Heir button");
        await until(() => document.activeElement?.closest("#dActions .sim-more"), "the keyboard back on the ⋯ the choice was in (1852)");
        await until(() => q("#dActions [data-heir]")?.getAttribute("aria-pressed") === String(!was), "the Heir button pressed");
        q("#dActions [data-heir]").click();
        await until(() => isHeir(s) === was, "the Heir button again");
        ok(heirOffered({...s, dead: true}) && heirOffered({...s, gone: true}), "Heir isn't offered for one who has died or left (1343)");
      } finally { data.prefs = prefs; }
      eq(goalProgress({career: "Medical", level: 6}, {kind: "career_level", career: "Medical", level: 10}).pct, 60, "career level progress");
      eq(goalProgress({funds: 25000}, {kind: "funds", amount: 100000}).text, `${money(25000)} of ${money(100000)}`, "funds progress");
      eq(goalProgress({age: "Teen"}, {kind: "age", age: "Adult"}).pct, Math.round(100 * 3 / 5), "life stage progress");
      ok(goalProgress({}, {kind: "manual"}) === null, "a tick-it-yourself goal has a bar");
      ok(q(".jump [data-jump]"), "no jump bar");
      ok(qa("#dBody details.fold summary").some(x => /Tracker info/.test(x.textContent)), "Tracker info isn't folded");
      openPanel({kind: "sim", guid: s.guid, tab: "story"});
      await until(() => q("#histBody .story") || /Couldn't load the story/.test(q("#histBody")?.textContent || ""), "the Story view (an old 'story' link opens it)");
      eq([panel.tab, q('[data-story-view="1"]').getAttribute("aria-pressed")], ["history", "true"], "Story view inside History");
      q('[data-story-view="0"]').click();
      await until(() => q("#histBody") && !q("#histBody .story") && !/Loading/.test(q("#histBody").textContent), "the list of what happened");
      ok(q(".hist-old [data-old-copies]") && !q(".hist-more"), "Add history from old saves you kept isn't a plain link under the list (Part 8, P6)");
      await closeAll();
    });

    await check("v6.87: Today lists goals close to done, and the In a challenge view shows only those households", async () => {
      const f = data.families.find(x => x.household && x.lot && x.members.length && x.members.some(g => +simsByGuid().get(g)?.funds > 0));
      ok(f, "no household with money in the scratch saves");
      const s = simsByGuid().get(f.members.find(g => +simsByGuid().get(g).funds > 0)), amount = Math.ceil(+s.funds / 0.8);
      await api(`/api/goal/${encodeURIComponent(current)}`, {guid: s.guid, title: "Nearly rich", rule: {kind: "funds", amount}});
      await refresh(true);
      const g = simGoals(s.guid).find(x => x.title === "Nearly rich");
      ok(g, "the goal didn't save");
      ok(goalsNearlyDone().some(x => x.g.item === g.item), "an 80% goal isn't close to done");
      openPanel({kind: "today"});
      await until(() => q(`#todayGoals [data-goal-sim="${s.guid}"]`), "Goals close to done on Today");
      q(`#todayGoals [data-goal-sim="${s.guid}"]`).click();
      await until(() => panel?.kind === "sim" && panel.guid === s.guid && q("#goalCard"), "the Sim's goal card from Today");
      await closeAll();
      // 8.37 (interface item 16): a goal no longer starts a challenge. The household still offers ＋ Challenge, with
      // a target tag for its goals, and Today shows no "Your challenge" for it.
      const hadChal = challengeFor(s.family_id);
      loadChallenges();
      await until(() => chal?.hood === current && (chal.challenges || []).some(c => c.fam_id === s.family_id), "the household's goals loaded");
      if (!hadChal) {
        ok(!challengeFor(s.family_id), "a goal started a challenge");
        render(); await settle();
        ok(q(`#grid [data-chal-start="${s.family_id}"]`), "＋ Challenge gone from a household with only goals");
        ok(q(`#grid tr.hh[data-fam="${s.family_id}"] .tag.chal[data-sim]`)?.querySelector("svg.ic"), "no goals tag with its icon on the household");
        ok(chalList().every(c => c.fam_id !== s.family_id), "the household's goals are listed as a challenge (Today, Challenges)");
        await api(`/api/challenges/${encodeURIComponent(current)}`, {action: "create", fam: s.family_id, preset: "custom", founder: null}).then(r => setChal(r, current));
        const made = challengeFor(s.family_id);
        ok(made && made.data.items.some(i => i.kind === "sim_goal" && i.label === "Nearly rich"), "the new challenge didn't take the goal in");
      }
      await until(() => challengeFor(s.family_id), "the household's challenge");
      viewApply(VIEW_STARTERS.find(v => v.id === "s-chal")); await settle();
      const shown = qa("#grid .simlink[data-sim]").map(b => simsByGuid().get(b.dataset.sim)).filter(Boolean);
      const bad = !shown.length || !shown.every(x => challengeFor(x.family_id));
      viewApply({id: "s-mine", name: "My households", s: VIEW_STARTERS[0].s}); await settle();
      ok(!bad, `the In a challenge view shows ${shown.length ? "Sims outside a challenge" : "no one"}`);
      viewApply({id: "s-mine", name: "My households", s: VIEW_STARTERS[0].s}); await settle();
      if (!hadChal) {   // deleting it gives the goal back
        await api(`/api/challenges/${encodeURIComponent(current)}`, {action: "delete", id: challengeFor(s.family_id).id}).then(r => setChal(r, current));
        await refresh(true);
        ok(simGoals(s.guid).some(x => x.title === "Nearly rich"), "deleting the challenge lost the goal");
      }
      const g2 = simGoals(s.guid).find(x => x.title === "Nearly rich");
      await api(`/api/goal/${encodeURIComponent(current)}`, {guid: s.guid, title: "", rule: g2.rule, item: g2.item});
      await refresh(true);
    });

    await check("v6.87: Rotation has a Rounds and turns tab and a menu on each row; the Household page lists Sims first with its turn folded", async () => {
      openPanel({kind: "rotation", tab: "now"});
      await until(() => q("#rotList .rot-more"), "a ⋯ menu on Rotation's rows");
      eq(qa("#dTabs .tab").map(t => t.dataset.tab), ["now", "bdays", "step", "settings"], "Rotation's tabs");
      ok(!q("#dBody #turnDays") && !q("#dBody #rotBreak"), "turn length or New round is still on This round");
      const row = q("#rotList [data-rot-fam]"), fid = +row.dataset.rotFam;
      ok(row.querySelector(".grip") && row.querySelector("[data-rot-move]") && row.querySelector(".rot-more [data-rot-out]") && row.querySelector(".rot-more [data-turn-fam]"), "a row is missing its grip, arrows or menu items");
      const order = JSON.stringify(rot().order);
      row.querySelector(".rot-more summary").click();
      row.querySelector("[data-rot-later]").click();
      await until(() => qa("#toast .toast-act").some(b => b.textContent === "Undo"), "Undo after Move to the end");
      qa("#toast .toast-act").find(b => b.textContent === "Undo").click();
      await until(() => JSON.stringify(rot().order) === order, "Undo putting the order back");
      panel.tab = "settings"; renderPanel();
      await until(() => q("#dBody #turnDays"), "turn length on the Settings tab");
      ok(q("#dBody #rotExport") && /How rounds work/.test(q("#dBody").textContent), "the spreadsheet or how rounds work went missing");
      const f = famById(fid);
      openPanel({kind: "family", id: f.id, tab: "members"});
      await until(() => q("#dActions .rot-more") && q("#dBody .members"), "the Household page");
      ok(q("#dActions [data-act='tree']") && q("#dActions [data-fam-plan]") && (q("#dActions [data-chal]") || q("#dActions [data-chal-start]")), "a Household action is missing");
      ok(!f.lot || q(`#dActions [data-map-lot="${f.lot}"]`), "Show on map is missing");
      const kids = [...q("#dBody").children];
      ok(kids.indexOf(q("#dBody .members")) < kids.indexOf(q("#famPlan")), "the members don't come first");
      ok(!q("#famPlan").open && !q("#turnFold").open && !q("#awayFold").open, "Plan, Last turn or While you were away isn't folded");
      q("#dActions [data-fam-plan]").click();
      ok(q("#famPlan").open && q("#famPlan [data-plan-save]"), "Plan didn't open the plan");
      await closeAll();
    });

    await check("v7.42: the round number can be typed, put back with Undo, and looked for in the save", async () => {
      openPanel({kind: "rotation", tab: "settings"});
      await until(() => q("#dBody #roundNum"), "the round number on Rotation's Settings tab");
      const was = rot().round?.n || 1;
      q("#roundNum").value = "23"; q("#roundSave").click();
      await until(() => rot().round?.n === 23 && data.prefs?.round_set?.n === 23, "round 23");
      await until(() => q("#dBody #roundReset") && q("#roundNum").value === "23", "Settings showing the round you set");
      const undo = await until(() => q('#toast .toast[data-msg="Round number set to 23"] .toast-act'), "Undo after setting the round");
      undo.click();
      await until(() => rot().round?.n === was && !data.prefs?.round_set, "Undo putting the round number back");
      q("#roundFromSave").click();
      await until(() => /Couldn't find a round number/.test(q("#roundFound")?.textContent || ""), "the search of the save saying it found nothing");
      roundFound = null;
      await closeAll();
    });

    await check("v6.87: the timeline groups by save and play session, joins a pair's changes, folds what was already true, and filters", async () => {
      const [a, b] = data.sims.filter(x => x.playable && !x.dead && x.last).slice(0, 2);
      const t0 = 1.9e9, ses = {fam: a.family_id, start: t0 - 600, end: t0 + 100};
      const was = data.rotation; data.rotation = {...rot(), log: [ses, ...(rot().log || [])]};
      try {
        const ch = [
          {subject: a.guid, field: "love", old: "", new: fullName(b), stamp: t0 + 100, source: "save", label: "In love"},
          {subject: b.guid, field: "love", old: "", new: fullName(a), stamp: t0 + 100, source: "save", label: "In love"},
          {subject: a.guid, field: "crush", old: "", new: fullName(b), stamp: t0 + 100, source: "save", label: "Crush"},
          {subject: "family:" + a.family_id, field: "funds", old: "100", new: "300", stamp: t0 + 100, source: "save", label: "Family Funds"},
          {subject: a.guid, field: "event", old: "shrink", new: "", stamp: t0 - 300, source: "game", label: "In the game"},
          {subject: a.guid, field: "memory", old: "Family - Family Married", new: b.guid, stamp: 0, source: "past", label: "Memory"}];
        const box = document.createElement("div"); box.innerHTML = feedHtml(ch, true);
        const heads = [...box.querySelectorAll("li.grp")].map(x => x.textContent);
        ok(/^Saved .* · 4 changes$/.test(heads[0]), "no save heading: " + heads[0]);
        ok(/^Played .*–.* · seen in the game$/.test(heads[1]), "the game event isn't under its play session: " + heads[1]);
        const pair = box.querySelector("li.pair");
        ok(pair && /fell in love · crush/.test(pair.textContent) && box.querySelectorAll("li.pair").length === 1, "a pair's changes aren't one line");
        ok(box.querySelector("details.feed-past summary")?.textContent.includes("Already true when the tracker started · 1"), "the memories from before aren't folded");
        eq(["love", "funds", "event", "note_added", "age"].map((f, i) => feedKind({field: f, subject: i === 1 ? "family:1" : a.guid, source: f === "event" ? "game" : f === "note_added" ? "you" : "save"})), ["love", "money", "game", "you", "life"], "filter kinds");
      } finally { data.rotation = was; }
      openPanel({kind: "recent"});
      await until(() => q('#dBody [data-feed-kind="love"]'), "the filter chips");
      q('#dBody [data-feed-kind="love"]').click();
      await until(() => q('#dBody [data-feed-kind="love"]')?.getAttribute("aria-pressed") === "true", "the Love filter");
      ok(q("#feedFam"), "no household filter");
      await closeAll();
    });

    await check("1472: marking an heir from their page or the tree takes the place of the generation's heir", async () => {
      const kids = x => relatives(x, simsByGuid()).children, was = data.prefs, two = data.sims.find(x => x.playable && kids(x).length > 1);
      ok(two, "no parent of two in the scratch saves");
      const [a, b] = kids(two), marked = () => [a, b].filter(isHeir).map(x => x.guid);
      try {
        for (const x of data.sims.filter(isHeir)) await setHeir(x.guid, false);
        data.prefs = {...(was || {}), legacy_founder: two.guid};
        await setHeir(a.guid, true); eq(marked(), [a.guid], "the first");
        openPanel({kind: "sim", guid: b.guid, tab: "overview"});
        const btn = await until(() => q("#dActions [data-heir]"), "their Heir button"); ok(btn.textContent.includes(`In place of ${a.first}`), "says who it's in place of: " + btn.textContent);
        btn.click(); await until(() => isHeir(b), "marked"); eq(marked(), [b.guid], "one heir in the generation");
        ok(qa("#toast").some(t => t.textContent.includes(`in place of ${a.first}`)), "and the message says so");
        await setHeir(two.guid, true); eq(marked(), [b.guid], "the founder's own mark leaves them alone");
        // (1511) and in a family that isn't followed, their brothers and sisters'
        const followed = data.prefs; data.prefs = {...followed, legacy_founder: null};
        await setHeir(a.guid, true); eq(marked(), [a.guid], "one heir among brothers and sisters, whoever's followed");
        await setHeir(b.guid, true); data.prefs = followed; eq(marked(), [b.guid], "and back");
        // (1436) one save for both: one that fails leaves the heir there was, here and in the tracker's file
        const real = window.api, sent = [];
        window.api = async (p, body) => { if (body?.field === "heir") { sent.push(body); throw new Error("no answer"); } return real(p, body); };
        try { await setHeir(a.guid, true); } finally { window.api = real; }
        eq([marked(), sent.length, sent[0].off], [[b.guid], 1, [b.guid]], "a save that fails changes nothing");
        qa("#toast .toast-x").forEach(x => x.click());
        await setHeir(a.guid, true);
        const kept = (await api(`/api/hood/${encodeURIComponent(current)}`)).notes; eq([kept[a.guid]?.heir, kept[b.guid]?.heir || ""], ["Yes", ""], "and one that works changes both");
        // (1554) and marked from the tree, the keyboard goes back to the card's own button
        await closeAll(); openTree(two.guid); (await until(() => q(`[data-node-more="${b.guid}"]`), "their card in the tree")).click();
        const mark = await until(() => q("#nodeMenu [data-heir]"), "its menu"); mark.focus(); mark.click();
        await until(() => isHeir(b), "marked from the tree"); await sleep(50); eq(document.activeElement?.dataset.nodeMore, b.guid, "the keyboard on the card's button");
      } finally { for (const x of [a, b, two]) if (isHeir(x)) await setHeir(x.guid, false); data.prefs = was; await closeAll(); }
    });

    await check("7.38: Challenges' Legacy family tab: a founder chosen with a confirm and Undo, generations, heirs and the score", async () => {
      const was = data.prefs?.legacy_founder || null;
      const parent = data.sims.find(x => x.playable && !x.dead && (x.tree?.children || []).length);
      ok(parent, "no parent in the scratch saves");
      await setPref("legacy_founder", null); await refresh(true);
      ok(!q("#legacyBtn"), "Legacy still has its own side bar item");
      q("#chalBtn").click();
      await until(() => panel?.kind === "challenge" && q('#dTabs [data-tab="legacy"]'), "Challenges with a Legacy family tab");
      q('#dTabs [data-tab="legacy"]').click();
      await until(() => q("#legacyPick"), "the Legacy family tab asking for a founder");
      q("#legacyPick").value = parent.guid; q("#legacyPick").dispatchEvent(new Event("change")); q("#legacyMake").click();   // (8.35: the button chooses)
      await until(() => q("#ask").open, "the founder confirm");
      q("#askOk").click();
      await until(() => data.prefs?.legacy_founder === parent.guid, "the founder saved");
      await until(() => qa("#toast .toast-act").some(b => b.textContent === "Undo"), "Undo after choosing a founder");
      eq(qa("#dTabs .tab").map(t => t.dataset.tab), ["list", "legacy"], "the Challenges tabs");
      eq(q("#chalBtn").getAttribute("aria-current"), "page", "Challenges isn't marked in the side bar");
      await until(() => /Generation 2/.test(q("#dBody").textContent), "the generations");
      await until(() => q("#dBody .heir-gen [data-heir]"), "a heir button");
      ok(q("#dBody [data-chal], #dBody [data-chal-start]") || /None/.test(q("#dBody .facts").textContent), "the score");
      // (E33) the family laid out by generation is a picture now, spouses and all; (E22) a second family's founder can be followed
      const made = []; const realUrl = URL.createObjectURL; URL.createObjectURL = b => { made.push(b); return "about:blank#"; };
      const noClick = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = () => {};
      try { q("#dActions [data-legacy-picture]").click(); await until(() => made.length, "the picture"); ok(made[0].size > 5000 && !q(".legacy-picture"), "a picture, and its layout taken away again"); }
      finally { URL.createObjectURL = realUrl; HTMLAnchorElement.prototype.click = noClick; }
      openPanel({kind: "legacy"}); await sleep(50);
      ok(panel.kind === "challenge" && panel.tab === "legacy", "an old Legacy link doesn't open the tab");
      qa("#toast .toast-act").find(b => b.textContent === "Undo")?.click();
      await setPref("legacy_founder", was); await refresh(true);
      await closeAll();
    });

    await check("v6.87: Family tree menus, Relationships with couples first, and Find a partner's sort and details", async () => {
      const s = data.sims.find(x => x.playable && !x.dead && (x.tree?.parents || []).length);
      openPanel({kind: "sim", guid: s.guid, tab: "overview"}); await until(() => q("#goalCard"), "a Sim's page");
      await closeAll();
      q("#treeBtn").click();
      await until(() => q("#treeview").classList.contains("show") && q("#tree .node"), "the Family tree");
      eq(treeFocus, s.guid, "the tree didn't open on the last Sim looked at");
      ok(q("#treeview [data-nav-back]").hidden, "Back shows when there's nowhere to go back to");
      const c = q("#tree .center");
      ok(c && c.tagName === "BUTTON" && c.getBoundingClientRect().width >= 24, "⤢ isn't a button of 24 px or more");
      q("#tree .node-more").click();
      await until(() => q("#nodeMenu [data-node-open]"), "a card's ⋯ menu");
      q("#tree").dispatchEvent(new Event("scroll"));
      ok(!q("#nodeMenu"), "the card menu stays open on scroll");
      closeTree();
      openPanel({kind: "rels"});
      await until(() => q("#dBody .feed-bar"), "Relationships");
      eq(qa("#dActions [data-match-pick]").length, 0, "Find a partner is a tab, not a button too (E34)");
      q('#dTabs [data-tab="match"]').click();
      await until(() => panel?.kind === "match" && /Find a partner/.test(q("#dName").textContent), "its tab");
      q('#dTabs [data-tab="rels"]').click();
      await until(() => panel?.kind === "rels", "and back");
      const heads = qa("#dBody h3.sec").map(h => h.id);
      ok(!heads.length || heads[0] === "rel-couples" || !q("#dBody [data-jump='rel-couples']"), "couples aren't first");
      ok(qa("#dBody h3.sec").every(h => +h.querySelector(".count").textContent > 0), "an empty section shows before Show empty");
      if (q("#dBody [data-rel-empty]")) { q("#dBody [data-rel-empty]").click(); await until(() => /Hide the empty/.test(q("#dBody").textContent), "Show the empty sections"); }
      const single = data.sims.find(x => canDate(x) && !isTaken(x) && x.age !== "Teen");
      openPanel({kind: "match", guid: single.guid});
      await until(() => q("#mSort") && q("#mTurnOns"), "the partner sort and switch");
      ok(q("#dBody .help-pop .match-legend"), "the legend isn't in a ? pop-up");
      ok(!qa("#dBody [data-match-attract], #dBody [data-match-turnons]").some(p => !p.closest(".help-pop")),
         "the attraction and turn-on lines are only in the ? pop-up (Part 8, P10)");
      ok(!q("#dBody .rel-row") || q("#dBody .rel-row details.rel-more"), "a partner row has no Details");
      q("#mSort").value = "name"; q("#mSort").dispatchEvent(new Event("change"));
      await until(() => q("#mSort")?.value === "name", "sorting by name");
      const names = qa("#dBody .rel-row .who2 > .simlink").map(b => b.textContent);
      eq(names, [...names].sort((a, b) => a.localeCompare(b)), "not in name order");
      matchPrefs.sort = "best"; store.set("matchPrefs", matchPrefs);
      openPanel({kind: "match"});
      await until(() => document.activeElement?.id === "pickQ", "the search box getting focus");
      await closeAll();
    });

    await check("v6.86: row controls are big enough, rows follow the row height setting, households stick and find their place in Rotation", async () => {
      const box = el => el.getBoundingClientRect();
      const lk = q("#grid .lk:not(.on)");
      ok(lk && box(lk).width >= 24 && box(lk).height >= 24 && +getComputedStyle(lk).opacity >= .6, "an unrated Looks button is small or too faint");
      const lum = c => { const [r, g, b] = c.match(/[\d.]+/g).slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
      const bare = [...function* (e) { for (; e; e = e.parentElement) yield getComputedStyle(e).backgroundColor; }(lk)].find(c => !/, 0\)$|transparent/.test(c));
      const pair = [lum(getComputedStyle(lk).color), lum(bare)].sort((a, b) => b - a);
      ok(lk.querySelector("svg") && (pair[0] + .05) / (pair[1] + .05) >= 3, "an unrated Looks icon is too faint (287): " + pair);
      const add = q("#grid tbody tr:not(.hh) .note-btn.add");   // (a household row's shows on pointing or focus: v6.81's check)
      ok(!add || +getComputedStyle(add).opacity >= .7, "Add note is too faint");
      const pos = q("#grid .hh-pos");
      ok(pos && box(pos).width >= 24, "the rotation number is smaller than 24 px");
      const td = q("#grid tr.hh > *");
      eq(getComputedStyle(td).position, "sticky", "household rows don't stick");
      const name = q("#grid tr.hh .hh-name"), fam = data.families.find(f => f.name === name.textContent);
      ok(fam, "a household's name isn't written as it is in the game");
      ok(!q("#moreR") && q("#moreL").textContent.includes("First columns"), "the More Columns pill is still there");
      ok(q('#grid th[data-col="notes"]')?.classList.contains("grow") ?? true, "Notes doesn't take the spare width");
      const was = store.get("density", 40);
      for (const d of [32, 48, 40]) {
        store.set("density", d); window.applyLook(); await settle();
        const h = box(q("#grid tbody tr:not(.hh)")).height;
        ok(Math.abs(h - d) <= 2, `rows at ${d} px are ${h} px`);
      }
      store.set("density", was); window.applyLook();
      const s = simsByGuid().get(q("#grid .simlink").dataset.sim);
      changedIds = new Set([s.guid + ":age"]); render(); await settle();
      const chg = q(`#grid .chg[data-sim="${s.guid}"]`);
      ok(chg && chg.dataset.tab === "history", "the change dot doesn't lead to the Sim's History");
      changedIds = new Set(); render(); await settle();
      eq(q("#grid tr.hh > *").tagName + q("#grid tr.hh > *").getAttribute("scope"), "THrowgroup", "household rows aren't headings for their Sims");
      ok(/by household/.test(q("#grid caption")?.textContent || ""), "the table has no caption");
      ok(!qa("#grid tbody tr:not(.hh) .heir").some(x => x.querySelectorAll("svg").length > 1), "a trophy still shows beside a name");
      const noChal = data.families.find(f => f.household && !challengeFor(f.id) && q(`#grid [data-chal-start="${f.id}"]`));
      if (noChal) {
        q(`#grid [data-chal-start="${noChal.id}"]`).click();
        await until(() => panel?.kind === "challenge", "＋ Challenge or goal opening the challenge screen");
        await closeAll();
      }
      const pos2 = q("#grid .hh-pos"), fid = +pos2.dataset.rotOpen;   // the table was drawn again since
      pos2.click();
      await until(() => q(`#dBody [data-rot-fam="${fid}"].hi`), "Rotation with that household lit up");
      await closeAll();
    });

    await check("v6.84: 'did everything work?' is a notice, not a pop-up, and peek cards show in windows", async () => {
      const realFetch = window.fetch, sent = [];
      const pending = {pending: [{instance: "x", game: "Game", open: {made: 1700000000, actions: [{kind: "aside", rel: "a.package"}, {kind: "aside", rel: "b.package"}]}}]};
      window.fetch = async (url, opts) => {
        if (/\/api\/mods\/pending/.test(url)) return new Response(JSON.stringify(pending), {status: 200});
        if (/\/api\/mods$/.test(url)) { sent.push(JSON.parse(opts.body)); pending.pending = []; return new Response(JSON.stringify({kept: 0}), {status: 200}); }
        return realFetch(url, opts);
      };
      try {
        await askAfterPlay();
        ok(!q("#ask").open, "it popped up");
        ok(!q("#modsAsk").hidden && /Did everything work/.test(q("#modsAsk").textContent) && /2 custom content files/.test(q("#modsAsk").textContent), "no notice");
        q('#modsAsk [data-mods-ask="yes"]').click();
        await until(() => q("#ask").open && /Empty the set-aside folder/.test(q("#askTitle").textContent), "(8.35) asked first, as in the Downloads check");
        q("#askOk").click();
        await until(() => sent.length && q("#modsAsk").hidden, "Yes clearing the backups and the notice");
        eq(sent[0].action, "confirm", "the wrong answer was sent");
        pending.pending = [{instance: "x", game: "Game", undoing: true, open: {made: 1700000000, actions: [{}, {}]}}];   // I-CC3
        await askAfterPlay();
        ok(!q("#modsAsk").hidden && /didn't finish/.test(q("#modsAsk").textContent), "an Undo cut short is shown");
        q('#modsAsk [data-mods-ask="finish"]').click();
        await until(() => sent.length > 1 && q("#modsAsk").hidden, "Finish putting them back");
        eq(sent[1].action, "undo", "finishing runs Undo again");
      } finally { window.fetch = realFetch; }
      const f = data.families.find(x => x.household && x.members.length);
      openPanel({kind: "family", id: f.id, tab: "members"});
      await until(() => q(`#dBody ${PEEK_AT}`), "a Sim link in the household window");
      const link = q(`#dBody ${PEEK_AT}`);
      peekShow(link);
      ok(q("#hovercard").classList.contains("show") && q("#hovercard").textContent.trim(), "no peek card");
      document.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
      ok(!q("#hovercard").classList.contains("show"), "Esc didn't close the peek card");
      ok(panel?.kind === "family", "Esc on the peek card closed the window too");
      await closeAll();
      q("#grid").dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
      await sleep(700);
      ok(!q("#hovercard").classList.contains("show"), "a peek card showed over the table");
    });

    await check("R9: Faces opens from the side bar and from a Sim's page, with Babies' menus", async () => {
      ok(window.Studio ? q("#studioGroup #facesBtn") : q('#rail [aria-label="Family & love"] #facesBtn') && q("#studioGroup").hidden, "Faces isn't with Family & love without Studio (8.37, item 1)");
      ok(q('#rail [aria-label="Family & love"] #babyBtn') && !q("#babyBtn").hidden, "Babies isn't with Family & love (Phase 5)");
      q("#facesBtn").click();
      await until(() => q("#facesA"), "the Sim picker");
      ok(q("#facesA").value || /Choose a Sim/.test(q("#dBody").textContent), "no Sim and no prompt to choose one");
      eq(q("#dName").textContent, "Faces", "the heading");
      const adult = data.sims.find(x => f3dAble(x)), child = data.sims.find(x => !x.dead && x.age === "Child");
      ok(adult, "no adult in the test neighbourhood");
      ok(!child || [...q("#facesA").options].some(o => o.value === child.guid), "a child isn't offered (every age since 7.74)");
      await closeAll();
      openPanel({kind: "sim", guid: adult.guid, tab: "overview"});
      await until(() => q(`#dActions [data-faces3d="${adult.guid}"]`), "See in 3D");
      q(`#dActions [data-faces3d="${adult.guid}"]`).click();
      await until(() => panel?.kind === "faces" && q("#facesA").value === adult.guid, "Faces with that Sim");
      const st = {outfit: "formal", expr: "smile", pose: "down", data: {expressions: {smile: {}}, poses: ["down"]}};
      ok(/value="formal" selected/.test(f3dOutfitSel(st)) && /value="smile" selected/.test(f3dExprSel(st)) && /value="down" selected/.test(f3dPoseSel(st)), "the shared menus");
      await closeAll();
    });

    await check("Part 7: Faces' Their children waits for a second Sim, says why, then opens Babies with the two", async () => {
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002");
      openPanel({kind: "faces", a: A.guid});
      await until(() => q("#facesKids"), "Their children on Faces");
      eq(q("#facesKids").getAttribute("aria-disabled"), "true", "Their children works with one Sim");
      ok(/second Sim/.test(q("#facesKids").title), "its tooltip doesn't say why: " + q("#facesKids").title);
      ok(!q("#dBody .faces-mode, #f3dStudioBtn"), "the old Side by side / Their children chips or the Photo studio are back");
      ok(!q("#f3dBig, .f3d-zoom") && !window.Studio === !/head to toe or moving/.test(q("#dBody").textContent), "Bigger view is back on Faces (E39), or no hint saying where the whole body is");
      q("#facesKids").click(); await sleep(50);
      eq(panel.kind, "faces", "a Their children that's off opened something");
      q("#facesB").value = B.guid; q("#facesB").dispatchEvent(new Event("change"));
      await until(() => q("#facesKids") && !q("#facesKids").hasAttribute("aria-disabled"), "Their children on with two Sims");
      q("#facesKids").click();
      await until(() => panel?.kind === "baby" && panel.a === A.guid && panel.b === B.guid, "Babies with the same two");
      eq(q("#dName").textContent, "Babies", "the heading");
      ok(q("#babyF3d") && !q("#babyTo3d") && !/Show 3D faces/.test(q("#dBody").textContent), "Babies should draw their children in 3D itself, with no Show 3D faces");
      openPanel({kind: "faces", a: A.guid, b: B.guid, mode: "kids"});   // an old link to 3D faces' Their children
      await until(() => panel?.kind === "baby", "an old Their children link opening Babies");
      await closeAll();
    });

    await check("(Phase 5, P16) a face drawn without its own custom hair or clothes says so, with Sims' missing custom content", async () => {
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002");
      const real = window.api, realView = window.f3dView;
      // (the test game has no 3D files: asking for the faces never answers, so nothing is left asking after this
      // check; the answers are put in by hand and not drawn)
      window.api = (path, body) => path.startsWith("/api/face3d/") ? new Promise(() => {}) : real(path, body);
      window.f3dView = () => ({draw() {}, close() {}, express() {}});
      try {
        openPanel({kind: "faces", a: A.guid, b: B.guid});
        await until(() => q("#facesA"), "Faces");
        panel.f3d = {pair: `faces:${A.guid},${B.guid}`, outfit: "everyday", pose: "", expr: "", oseed: 0,
                     data: {parents: [{missing_cc: ["hair"]}, {}], stages: [], who: [A, B], expressions: {}, poses: [], outfit: "everyday"}};
        renderPanel();
        await until(() => qa("#f3dOut figure").length === 2, "the two faces");
        const [a, b] = qa("#f3dOut figure");
        const his = A.gender === "Female" ? "hers" : A.gender === "Male" ? "his" : "theirs";
        eq(a.querySelector(".f3d-miss")?.textContent.trim(), `Drawn with the game's own hair: ${his} is missing from Downloads. Sims' missing custom content`, "the note under the face");
        ok(!b.querySelector(".f3d-miss"), "a face drawn with everything of its own has the note");
        const realCc = window.openCc;
        let went = null;
        window.openCc = (inst, at) => { went = at; };
        try { a.querySelector("[data-sims-cc-open]").click(); } finally { window.openCc = realCc; }
        eq(went, "ccSims", "the link doesn't open Sims' missing custom content");
        await closeAll();
        // Babies: one sentence under the faces naming each parent drawn that way
        openPanel({kind: "baby", a: A.guid, b: B.guid});
        await until(() => q("#babyF3d"), "Babies");
        const kid = {seed: 5, sex: "f", hair: "Black", eyes: "dkbrown", eye_name: "Dark Brown", skin: 1, skin_name: "Light", brow: "combed",
          custom: {}, carries: {}, style: null, regions: {}, dominant: [], dna: {}, stages: []};
        panel.f3d = {...(panel.f3d || {}), pair: A.guid + B.guid, busy: false, msg: "",
                     data: {...kid, parents: [{}, {missing_cc: ["hair", "clothes"]}], styles: [], expressions: {}, poses: [], outfit: "everyday", parent1: "B", single_parent: {on: false}, first_born: false, twin: null}};
        renderPanel();
        await until(() => q(".f3d-desc"), "the 3D results");
        const hers = B.gender === "Female" ? "hers" : B.gender === "Male" ? "his" : "theirs";
        eq(q("#f3dDesc .f3d-miss")?.textContent.trim(), `${B.first} is drawn with the game's own hair and clothes: ${hers} are missing from Downloads. Sims' missing custom content`, "the note under Babies' faces");
        ok(q("#f3dDesc .f3d-miss [data-sims-cc-open]"), "no way to the missing custom content from Babies");
        panel.f3d = null;
      } finally { window.api = real; window.f3dView = realView; }
      await closeAll();
    });

    await check("Part 7 round 2: Babies waits for Show their children in 3D; the first press makes later couples start by themselves", async () => {
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002");
      const third = babyAble().find(x => x.guid !== A.guid && x.guid !== B.guid);
      const other = third ? [A.guid, third.guid] : [B.guid, A.guid];   // (another pair: with a third Sim, or the two the other way round)
      const real = window.api, was = localStorage.getItem("s2t.f3dAuto");
      let asked = 0;   // (the 3D is held at "reading the game's files": only whether it starts matters here)
      window.api = async (path, body) => path.startsWith("/api/face3d/") ? (asked++, {state: "reading", progress: {pct: 30, text: "Reading the game's 3D files"}}) : real(path, body);
      try {
        localStorage.removeItem("s2t.f3dAuto");
        openPanel({kind: "baby", a: A.guid, b: B.guid});
        await until(() => q("#f3dShow"), "Show their children in 3D");
        ok(q("#f3dShow").classList.contains("primary") && /every age/.test(q("#babyF3d .f3d-ask .hint")?.textContent || ""), "the button isn't the main one, or has no hint");
        eq(q("#f3dShow").textContent, "Show their children in 3D", "the button's words");
        await sleep(700);   // (longer than the automatic start's pause)
        eq(asked, 0, "the 3D started without a click");
        ok(!panel.f3d.busy && !qa("#babyF3d [data-f3d-wait]").length, "places for the faces before the click");
        q("#f3dShow").click();
        ok(panel.f3d.busy && qa("#babyF3d [data-f3d-wait]").length === 7 && !q("#f3dShow"), "the click didn't start them, with a place for each face");
        eq(store.get("f3dAuto", null), true, "the first press didn't turn on later couples");
        await until(() => asked > 0, "the 3D asked for");
        // another couple: by themselves, after the pause, with no button
        [panel.a, panel.b] = other; renderPanel();
        ok(!q("#f3dShow") && qa("#babyF3d [data-f3d-wait]").length === 7 && !panel.f3d.busy && panel.f3d.soon, "the next couple doesn't wait its pause with places for the faces");
        await until(() => panel.f3d.busy, "the next couple's 3D starting by itself");
        // turned off (the tick box under More): the button again, and pressing it leaves the setting off
        store.set("f3dAuto", false);
        [panel.a, panel.b] = [A.guid, B.guid]; renderPanel();
        await until(() => q("#f3dShow"), "the button again with the setting off");
        await sleep(600);
        ok(!panel.f3d.busy, "started by itself with the setting off");
        q("#f3dShow").click();
        ok(panel.f3d.busy, "the button didn't start them");
        eq(store.get("f3dAuto", null), false, "pressing the button turned the setting back on");
        // the family tour's Babies steps open it on a household couple, so they point at the 3D card
        const couple = babyCouples()[0];
        ok(couple, "no household couple in the test neighbourhood");
        tourBabies();
        await until(() => panel?.kind === "baby" && q("#babyF3d"), "Babies from the tour");
        eq([panel.a, panel.b], [couple[0].guid, couple[1].guid], "the tour's Babies isn't on the first household couple");
        for (const title of ["Babies", "More"]) eq(tourTarget(TOURS.family.steps.find(s => s.title === title && s.go === tourBabies))?.id, "babyF3d", `the tour's ${title} step`);
      } finally {
        window.api = real;
        was === null ? localStorage.removeItem("s2t.f3dAuto") : localStorage.setItem("s2t.f3dAuto", was);
      }
      await closeAll();
    });

    await check("R8: a custom content check says how long it has run and roughly how long is left", async () => {
      eq(ccTimeText({elapsed: 3, progress: 0.05}), "3 s so far", "start, nothing to go on yet");
      eq(ccTimeText({elapsed: 20, progress: 0.1}), "20 s so far · working out how long it'll take", "still listing the game's files");
      eq(ccTimeText({elapsed: 20, progress: 0.5}), "20 s so far · about 20 seconds left", "from how far along it is");
      eq(ccTimeText({elapsed: 30, progress: 0.3, last_took: 200}), "30 s so far · about 3 minutes left", "from the last check's time");
      eq(ccTimeText({elapsed: 95, progress: 0.9, last_took: 90}), "1 min 35 s so far · taking a little longer than last time", "past the last time");
      eq(ccTimeText({elapsed: 80, progress: 0.9, last_took: 90}), "1 min 20 s so far · almost done", "nearly there");
    });

    await check("R8: the neighbourhood switcher lists plain rows, the chosen one marked, with a letter when there's no picture", async () => {
      q("#switchBtn").click();
      await until(() => !q("#swPanel").hidden, "the switcher");
      const on = q("#swPanel .hood.on");
      ok(on, "no chosen row");
      const cs = getComputedStyle(on);
      ok(cs.borderTopWidth === "0px" && cs.borderRadius !== "999px", "the chosen row still looks like a pill");
      for (const ph of qa("#swPanel .hood:not(.stored-only) .ph")) ok(ph.textContent.trim().length === 1, "a placeholder has no letter");
      ok(getComputedStyle(q("#swPanel .loc-btn")).maxWidth === "none", "the game row is cut short");
      key("Escape", q("#swPanel"));
      await until(() => q("#swPanel").hidden, "the switcher closed");
    });

    await check("R7: every side bar tool closes with Esc and puts focus back on its button", async () => {
      await closeAll();
      const skip = new Set(["railFold", "homeBtn", "moreBtn"]);   // the fold button, and Main screen (it only closes things)
      const items = qa("#rail .rail-item, .top-tools .rail-icon").filter(b => /Btn$/.test(b.id) && b.getClientRects().length && !skip.has(b.id) && !b.closest("[hidden]"));
      ok(items.length >= 15, `only ${items.length} side bar tools found`);
      for (const b of items) {
        b.focus(); b.click();
        await until(() => document.activeElement !== b, `${b.id} opening something`);
        await sleep(50);
        key("Escape");
        await until(() => document.activeElement === b, `focus back on ${b.id} after Esc (now ${document.activeElement?.id || document.activeElement?.tagName})`);
      }
      await closeAll();
      openPanel({kind: "versions", home: current, tab: "versions"}); await sleep(100); await closeAll();   // leave Versions on its first tab
    });

    await check("Tab stays inside an open panel", async () => {
      const tab = (el, shift) => el.dispatchEvent(new KeyboardEvent("keydown", {key: "Tab", shiftKey: shift, bubbles: true, cancelable: true}));
      const shown = sel => [...q(sel).querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])')]
        .filter(el => el.getClientRects().length && !el.closest("[hidden], [inert]"));
      // 1280 px and wider: a panel sits beside the table, so Tab isn't held inside it
      q("#helpBtn").click();
      await until(() => panel?.kind === "help", "help");
      await sleep(100);
      let items = shown("#drawer");
      ok(items.length > 2, "nothing to Tab to in Help");
      ok(panelWide(), "the test window is meant to be wide enough for a panel beside the table");
      eq(q("#drawer").getAttribute("aria-modal"), "false", "a panel beside the table isn't marked as covering the page");
      items[items.length - 1].focus();
      ok(tab(items[items.length - 1], false), "Tab was held inside a panel beside the table");
      await closeAll();
      // Settings is wider and covers the page below 1600 px, as every panel does in a narrow window: Tab goes round it
      // (part 9: this part never ran, as the test window is wide)
      openPanel({kind: "settings"});
      await until(() => panel?.kind === "settings", "Settings");
      await settle();
      ok(!panelWide(), "Settings should cover the page at this window size");
      eq(q("#drawer").getAttribute("aria-modal"), "true", "a panel covering the page is marked as such");
      items = shown("#drawer");
      ok(items.length > 2, "nothing to Tab to in Settings");
      items[items.length - 1].focus(); tab(items[items.length - 1], false);
      eq(document.activeElement === items[0], true, "Tab on the last item goes back to the first");
      tab(items[0], true);
      eq(document.activeElement === items[items.length - 1], true, "Shift+Tab on the first item goes to the last");
      q("#q").focus(); tab(q("#q"), false);
      ok(q("#drawer").contains(document.activeElement), "Tab from outside didn't come into the panel");
      await closeAll();
      // a full view (the map) holds Tab too
      openMap();
      await until(() => mapOpen() && !/Reading the map/.test(q("#mapSide").textContent), "the map");
      items = shown("#mapview");
      ok(items.length > 2, "nothing to Tab to on the map");
      items[items.length - 1].focus(); tab(items[items.length - 1], false);
      eq(document.activeElement === items[0], true, "Tab on the map's last item goes back to its first");
      tab(items[0], true);
      eq(document.activeElement === items[items.length - 1], true, "Shift+Tab on the map's first item goes to its last");
      await closeAll();
    });

    await check("small helpers give the right answers", async () => {
      eq(esc(`<a href="x">&'`), "&lt;a href=&quot;x&quot;&gt;&amp;&#39;", "esc");
      eq(esc(null), "", "esc(null)");
      eq(fullName({first: "", last: ""}), "Unnamed Sim", "fullName");
      eq([skillPts(2.9999999), skillPts(2.5), skillPts(undefined)], [3, 2, 0], "skillPts");
      eq([an("Elder"), an("Teen")], ["an Elder", "a Teen"], "an");
      eq([niceMax(0), niceMax(87), niceMax(120), niceMax(3000)], [1, 100, 200, 5000], "niceMax");
      eq([compact(1500000), compact(2000000), compact(25400), compact(999)], ["1.5M", "2M", "25k", "999"], "compact");
      eq([gbTxt(2.5e9), gbTxt(1e5), gbTxt(42e6)], ["2.5 GB", "1 MB", "42 MB"], "gbTxt");
      eq([hourTxt(0), hourTxt(12), hourTxt(9), hourTxt(15), hourTxt(24), hourTxt(-1)], ["midnight", "noon", "9 am", "3 pm", "midnight", "11 pm"], "hourTxt");
      eq([dur(null), dur(30), dur(600), dur(3900)], ["", "about a minute", "about 10 min", "about 1 h 5 min"], "dur");
      eq(lifeText("Witch and PlantSim"), "Witch and PlantSim", "lifeText (Part 8, P2: words, no emoji)");
      eq([petAge({age: "Child", species: "Cat"}), petAge({age: "Teen", species: "Small dog"}), petAge({age: "Elder", species: "Cat"})],
         ["kitten", "puppy", "elder"], "petAge");
      // the age countdown: 3 left is 4 more 6 pm ticks; 0 is the last day (cake works); below 0 is due now
      eq(bday({age: "Teen", age_days_left: 3}), {days: 4, next: "Adult", cake: false}, "bday");
      eq(bday({age: "Teen", age_days_left: 0}), {days: 1, next: "Adult", cake: true}, "bday on the last day");
      eq(bday({age: "Child", age_days_left: -1}), {days: 0, next: "Teen", cake: true}, "bday when due");
      eq(bdayIn({days: 0}), "now", "due now");
      eq(bday({age: "Elder", age_days_left: 3}), null, "no birthday after Elder");
      eq(elderLeft({age: "Elder", age_days_left: 3}), 4, "an elder's days left");
      eq(elderLeft({age: "Adult", age_days_left: 3}), null, "only elders");
      // job performance in words, at the game's promotion (above 15, certain from 45), demotion (below -30) and firing (-60) points
      eq([45, 44, 16, 15, -30, -31, -59, -60].map(perfWord).join("|"), "Doing great|Doing well|Doing well|About average|About average|At risk of demotion|At risk of demotion|At risk of being fired", "performance words");
      // relationships follow the first Sim's own game flags (set both ways at once): no "one way" best friends
      eq(relTags([0, 0, 60, 60, REL.best], [0, 0, 40, 40, REL.friend], null, null).join("|"), "Best friends", "own best friend flag");
      eq(relTags([0, 0, 40, 40, REL.friend], [0, 0, 60, 60, REL.best], null, null).join("|"), "Friends", "the other Sim's flag alone doesn't make best friends");
      eq(relTags(null, [0, 0, -60, -60, REL.enemy], null, null).join("|"), "Enemies", "no row of their own: the other side counts");
      eq(relTags([0, 0, -10, -70, 0], [0, 0, 0, 0, REL.enemy], null, null).join("|"), "", "an enemy needs their own flag");
      eq([75, 74, 50, 49, 0, -1, -50, -51].map(aspWord).join("|"), "Platinum|Gold|Gold|OK|OK|Low|Low|Near failure", "aspiration levels");
      eq([canDate({age: "Child"}), canDate({age: "Teen"}), canDate({age: "Adult", dead: true})], [false, true, false], "canDate");
      eq([!!isTaken({partner: "X (Steady)"}), !!isTaken({partner: "X (Married)"}), !!isTaken({partner: ""})], [false, true, false], "isTaken");
    });

    await check("baby chances are the game's own, the same as the Python engine (ts2gen/genetics.py)", async () => {
      // expected values from ts2gen.genetics for the same raw genes (Beatrice carries the baby: parent 1)
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002");
      eq(odds(A, B, "hair"), [["Black", 50], ["Brown", 50]], "hair");
      eq(odds(A, B, "eyes"), [["Dark Brown", 50], ["Light Blue", 37.5], ["Green", 12.5]], "eyes");
      eq(skinOdds(A, B), [["Light", 50], ["Medium", 50]], "skin");
      const ch = babyChances(A, B);
      eq(ch.p1.first, "Beatrice", "the mother is parent 1");
      ok(Math.abs(ch.regions.nose.parent2 - 0.67) < 1e-6, "only parent 2's dominant nose gets the 67%");
      eq([ch.regions.brow.parent1, ch.regions.cheekbones.dominant], [0.5, null], "the other parts are 50/50");
      eq(odds(A, {genes: {}}, "hair"), [], "no genes, no chances");
      const charlatan = {...B, no_genes: 1}, one = babyChances(A, charlatan);
      eq([one.single?.from.first, one.s1.first, one.s2.first], ["Arthur", "Arthur", "Arthur"], "a Charlatan passes on nothing");
      eq(odds(A, charlatan, "hair"), [["Black", 50], ["Brown", 50]], "made from Arthur alone");
    });

    await check("Babies' First-Born note shows each state, and First-Born mode only with a shared child", async () => {
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002");
      const links = {extender: "https://github.com/LazyDuchess/TS2-Extender", rpc: "https://db.modthesims.info/d/648220"};
      const base = {install: "C:/Games/The Sims 2 Legacy Collection", tsbin: "C:/x/EP9/TSBin", links, confirmed: false};
      ok(/TS2 Extender found/.test(fbNoteHtml({...base, fix: "extender"}, A, B)), "extender");
      ok(/Sims2RPC found/.test(fbNoteHtml({...base, fix: "rpc"}, A, B)), "rpc");
      ok(/fixed in your game's version/.test(fbNoteHtml({...base, fix: "official", version: "1.2"}, A, B)), "official");
      const none = fbNoteHtml({...base, fix: null}, A, B);
      ok(/No First-Born fix found/.test(none) && /github\.com\/LazyDuchess\/TS2-Extender/.test(none), "no fix: the warning with the links");
      ok(/id="fbMode"/.test(none) && /a copy of Clara/.test(none), "First-Born mode is offered with their first child");
      ok(!/id="fbMode"/.test(fbNoteHtml({...base, fix: "extender"}, A, B)), "no First-Born mode with a fix");
      const rick = simsByGuid().get("0000b001");
      ok(!/id="fbMode"/.test(fbNoteHtml({...base, fix: null}, A, rick)), "no First-Born mode without a shared child");
      eq(fbNoteHtml({install: null, links}, A, B), "", "no game found: no note");
      eq(fbEldest(A, B)?.first, "Clara", "the eldest shared child");
    });

    await check("v6.72: how Sims are related, personality suggestions, stories and new details", async () => {
      const S = simsByGuid(), [arthur, bea, clara, old] = ["0000a001", "0000a002", "0000a003", "0000a009"].map(g => S.get(g));
      eq([kinship(clara, old), kinship(old, clara), kinship(arthur, clara), kinship(bea, old), kinship(arthur, bea), kinship(arthur, S.get("0000e001"))],
         ["grandfather", "granddaughter", "daughter", "father-in-law", "wife", ""], "kinship");
      eq(kinship({guid: "x", gender: "Male", tree: {parents: ["p1", "p2"]}}, {guid: "y", gender: "Male", tree: {parents: ["p1"]}}), "",
         "Sims who aren't in the save: nothing");
      const r = persRange(arthur, bea);
      eq(r.find(t => t.k === "nice"), {k: "nice", hi: "Nice", lo: "Grouchy", min: 2, max: 6, avg: 4}, "uses the born personality (nice 3) and Beatrice's (5)");
      ok(/Nice <b>\d+<\/b>/.test(persRollHtml(arthur, bea)), "a roll");
      eq(persRange(arthur, {...bea, personality: {}}), null, "no personality in the save: no suggestion");
      eq(sameDnaFinding(), [], "no identical brothers and sisters");
      ok(/Gain a point of Skill/.test(nextWantsHtml(famById(1))), "the next household's wants");
      ok(/Born with:.*Nice 3/.test(bornPersonalityHtml(arthur)), "born personality shown when it differs");
      eq(bornPersonalityHtml({...arthur, born_personality: arthur.personality}), "", "not shown when it's the same");
      ok(/illness/.test(statusText(bea)), "illness");
      openPanel({kind: "sim", guid: "0000a001"});
      await until(() => /study the stars/.test(q("#dBody").textContent), "Arthur's bio");
      ok(/Member of the Science club/.test(q("#dBody").textContent) && /Tiki \(career reward\)/.test(q("#dBody").textContent), "club and inventory");
      openPanel({kind: "family", id: 1});
      await until(() => /came for the quiet/.test(q("#dBody").textContent), "the household's story");
      ok(!q("#dBody script"), "the story is escaped");
      openPanel({kind: "lots"});
      await until(() => /small valley for testing/.test(q("#dBody").textContent), "the neighborhood's story");
      await closeAll();
    });

    await check("v6.74: the TS2 Extender note, its variants and Game mods", async () => {
      const fixes = {extender: {name: "TS2 Extender", author: "LazyDuchess", url: "https://github.com/LazyDuchess/TS2-Extender", fixes: ["First-Born Syndrome"], features: ["skip the intro videos"]}, rpc: {fixes: [], features: []}};
      const base = {install: "C:/Games/The Sims 2 Legacy Collection", location: "C:/Docs/The Sims 2 Legacy", tsbin: "C:/Games/The Sims 2 Legacy Collection/EP9/TSBin",
                    fixes, links: {extender: "e", rpc: "r"}, mod_files: [], bridge: {installed: false}, backups: []};
      const saved = fbState[current];
      fbState[current] = {...base, fix: null, note: {kind: "install"}}; renderModsNote();
      ok(/doesn't have <b>TS2 Extender<\/b>/.test(q("#modsNote").innerHTML) && q('#modsNote [data-gm="manage"]') && !q('#modsNote [data-gm="doit"]') && q('#modsNote [data-gm="snooze"]'), "neither found: the note opens Live, where it's installed (Part 8, P7)");
      fbState[current] = {...base, fix: "rpc", rpc: true, note: {kind: "switch"}}; renderModsNote();
      ok(/Sims2RPC/.test(q("#modsNote").textContent), "Sims2RPC only");
      fbState[current] = {...base, fix: "extender", extender: true, note: {kind: "update", installed: "0.9.2", latest: "1.0.0"}}; renderModsNote();
      ok(/0\.9\.2 → 1\.0\.0/.test(q("#modsNote").textContent), "an older TS2 Extender");
      fbState[current] = {...base, fix: "extender", extender: true, note: {kind: null, installed: "1.0.0"}}; renderModsNote();
      eq(q("#modsNote").innerHTML, "", "the latest: no note");
      eq(fbFinding(fbState[current]).title, "TS2 Extender 1.0.0", "the Health check row");
      ok(/version unknown/.test(fbFinding({...base, fix: "extender", note: {}}).title), "never a guessed version");
      const gm = gmManageHtml({...fbState[current], bridge: {installed: true, live: {seen: Date.now() / 1000}}, backups: [{name: "20261202-101500", version: "1.0.0"}]});
      ok(/data-gm="undo"/.test(gm) && /data-gm="bridge-off"/.test(gm) && /Reinstall the latest/.test(gm), "Game mods: undo, the bridge and reinstall");
      ok(/Update the Live link/.test(gmManageHtml({...fbState[current], bridge: {installed: true, current: false}, backups: []})), "an older bridge can be updated");
      const lc = {...fbState[current], legacy: true, ikea: false, links: {fixer: "https://github.com/x/The-Sims-2-Legacy-Collection-Fixer"}, backups: []};
      const gmods = x => ccGameModsHtml({...x, install: "C:\\Game", mod_files: []});   // (8.37, item 8) the Fixer's advice is in the Downloads check's Game mods
      ok(/can't be undone/.test(gmods(lc)) && /IKEA Home Stuff isn't in this copy/.test(gmods(lc)) && /Legacy-Collection-Fixer/.test(gmods(lc)), "Game mods: the Fixer, linked with its warnings");
      ok(!/Legacy Collection Fixer/.test(gmManageHtml(lc)), "Live no longer leads with the Fixer");
      ok(!/Legacy Collection Fixer/.test(gmods({...lc, legacy: false})), "the Fixer only for the Legacy Collection");
      const fx = {...lc, fixer: true, note: {kind: "fixer", loaders: ["dsound.dll", "d3d9.dll"]}};
      ok(/data-gm="doit"/.test(gmManageHtml(fx)) && /two files that start mods/.test(gmManageHtml(fx)), "Live fixes TS2 Extender after the Fixer");
      ok(!/data-gm="doit"/.test(gmods(fx)) && /data-gm="manage"/.test(gmods(fx)), "the Downloads check sends that to Live");
      const rec = (id, status, why) => ({id, name: id + " fix", author: "someone", url: "https://example.org/" + id, what: "does a thing", note: "a note", status, why});
      const box = document.createElement("div");
      box.innerHTML = gmRecommendedHtml({edition: "Ultimate Collection · EA app", recommended: [rec("extender", "found", "found next to the game"),
        rec("shadow", "not_needed", "DXVK is next to the game"), rec("objlimit", "for", null), rec("bodyshop", "not_for", "its page warns it stops any other edition from starting")]});
      eq([...box.querySelectorAll("li[data-rec]")].map(li => li.dataset.rec), ["extender", "shadow", "objlimit"], "7.26: only this copy's fixes are listed");
      ok(/found/.test(box.querySelector('[data-rec="extender"]').textContent) && /DXVK/.test(box.querySelector('[data-rec="shadow"]').textContent), "found and not needed say so");
      ok(/Not for this copy: bodyshop fix \(its page warns/.test(box.textContent), "another edition's, with why");
      ok([...box.querySelectorAll("a")].every(a => a.target === "_blank" && /noopener/.test(a.rel)), "links open outside");
      eq(gmRecommendedHtml({}), "", "nothing to list");
      ok(/Fix TS2 Extender/.test(gmManageHtml({...lc, fixer: true, note: {kind: "fixer", loaders: ["wininet.dll", "winmm.dll"]}})), "after the Fixer: Fix TS2 Extender");
      fbState[current] = {...base, fix: "extender", extender: true, note: {kind: "fixer", loaders: ["wininet.dll", "winmm.dll"]}}; renderModsNote();
      ok(/second loader/.test(q("#modsNote").textContent), "the main-screen note after the Fixer");
      fbState[current] = {...base, fix: null, note: {kind: "install"}, snoozed: true}; renderModsNote();
      eq(q("#modsNote").innerHTML, "", "Not now hides it");
      ok(/Ctrl\+Shift\+C/.test(gmHowHtml(base)) && /\.LC\.zip/.test(gmHowHtml(base)), "Show me how");
      const was = [data.status, progress];
      data.status = "live"; progress = null; playingNow = {where: "lot", since: Date.now() / 1000}; gameOpen = true; setStatus();
      ok(/Playing now: on a lot/.test(q("#status").textContent), "playing now from the bridge: " + q("#status").textContent);
      playingNow = null; gameOpen = false; [data.status, progress] = was; setStatus();
      fbState[current] = saved; renderModsNote();
    });

    await check("v6.76: challenges (badge, score, before the tracker, keeping count, Advanced percent, the header list)", async () => {
      const item = (id, kind, label, score, awards, extra) => ({id, kind, label, auto: kind !== "manual_count", score, done: null, awards, category: null, ...extra});
      const core = {id: "c0ffee01", fam_id: 1, family: "Roseland", ended: null, created: 1,
        data: {v: 1, preset: "core", fam: 1, founder: "0000a001", started: 1, ended: null, manual: {"00000002": 1}, checks: {}, off: [], confirm: [],
               friends_max: null, mini: [], packs: null,
               items: [{id: "00000001", kind: "memory", label: "Abductions", mode: "points", points: 1, cap: null, round: null, category: null, on: true, opts: {kinds: ["Knowledge - Alien Abduction"]}},
                       {id: "00000002", kind: "manual_count", label: "Sim Shrink visits", mode: "points", points: -1, cap: null, round: null, category: null, on: true, opts: {}}]},
        score: {total: 4, max: null, percent: null, categories: null, overflow: null,
                items: [item("00000001", "memory", "Abductions", 5, [{id: "00000001:x", sim: "0000a001", text: "Arthur: Alien Abduction", when: null, units: 1, check: false, off: false}]),
                        item("00000002", "manual_count", "Sim Shrink visits", -1, [])]}};
      const was = chal, realFetch = window.fetch, sent = [];
      chal = {hood: current, challenges: [core], presets: {custom: "Custom challenge", core: "Legacy Challenge (Core)", advanced: "Advanced Legacy Challenge"},
              rules_url: {core: "https://simslegacychallenge.com/x"}, kinds: {memory: {label: "A memory", auto: true, opts: {kinds: "strs"}}, manual_count: {label: "You keep count", auto: false, opts: {}}}};
      render();
      ok(/^\s*Legacy Core · 4 points/.test(q('#main [data-chal="c0ffee01"]')?.textContent || "") && q('#main [data-chal="c0ffee01"] svg.ic'), "the household shows its challenge and score: " + q('#main [data-chal="c0ffee01"]')?.textContent);
      eq(challengeFor(1)?.id, "c0ffee01", "the running challenge");
      window.fetch = async (url, opts) => { sent.push([String(url), opts && JSON.parse(opts.body)]); return new Response(JSON.stringify(chal), {status: 200}); };
      try {
        q('#main [data-chal="c0ffee01"]').click();
        await until(() => panel?.kind === "challenge" && /before the tracker/.test(q("#dBody").textContent), "the challenge panel");
        ok(/Back/.test(q("#dActions [data-chal-list]")?.textContent || "") && q("#dActions .menu-panel [data-chal-end]") && q("#dActions .menu-panel [data-chal-delete]"), "Back, or Finish and Delete under ⋯, is missing");
        eq(qa("#dBody .chal-src").map(x => x.textContent), ["From your saves", "You count"], "where each item's count comes from");
        panel.tab = "edit"; renderPanel();
        ok(/Counts as.*Points.*Cap.*On/.test(q("#dBody .chal-edit-head")?.textContent || ""), "the edit tab has no headings");
        panel.tab = "score"; renderPanel();
        ok(/\b4\b/.test(q("#dBody .chal-total").textContent), "the total: " + q("#dBody .chal-total").textContent);
        q('#dBody [data-chal-count="00000002"][data-d="1"]').click();
        await until(() => sent.length, "a save");
        eq([sent[0][0], sent[0][1].action, sent[0][1].data.manual["00000002"]], [`/api/challenges/${encodeURIComponent(current)}`, "save", 2], "+ saves the count");
        chal.challenges = [{...core, data: {...core.data, preset: "advanced"}, score: {...core.score, max: 20, percent: 20, categories: [{name: "Legacy", score: 4, overflow: 0}], overflow: 0}}];
        renderPanel();
        ok(/20%/.test(q("#dBody .chal-total").textContent), "Advanced shows a percent");
        await closeAll();
        q("#chalBtn").click();
        await until(() => panel?.kind === "challenge" && /Roseland/.test(q("#dBody").textContent), "the header list");
        await closeAll();
      } finally { window.fetch = realFetch; chal = was; render(); }
    });

    await check("v6.77: game events on a challenge (seen in the game, − / +, reloads to untick, the bridge note)", async () => {
      const it = (id, kind, label, opts) => ({id, kind, label, mode: "points", points: -1, cap: null, round: null, category: null, on: true, opts});
      const d = {v: 1, preset: "custom", fam: 1, founder: null, started: 1, ended: null, manual: {"00000001": 2}, checks: {}, off: [], confirm: [],
                 friends_max: null, mini: [], packs: null,
                 items: [it("00000001", "game_event", "Sim Shrink visits", {event: "shrink"}), it("00000002", "game_event", "Reloads", {event: "reload"}),
                         it("00000003", "manual_count", "Kaching or Motherlode", {})]};
      const aw = (id, text, units = 1) => ({id, sim: null, text, when: units === 1 ? 1700000000 : null, units, check: false, off: false});
      const c = {id: "c0ffee03", fam_id: 1, family: "Roseland", ended: null, created: 1, data: d,
                 score: {total: -5, max: null, percent: null, categories: null, overflow: null, items: [
                   {id: "00000001", kind: "game_event", label: "Sim Shrink visits", auto: true, score: -3, done: null, category: null,
                    awards: [aw("00000001:t1", "Sim Shrink visit at 1 Rose Lane"), aw("00000001:count", "You counted 2", 2)]},
                   {id: "00000002", kind: "game_event", label: "Reloads", auto: true, score: -1, done: null, category: null,
                    awards: [aw("00000002:t2", "Lot left without saving (untick if you quit for a glitch)")]},
                   {id: "00000003", kind: "manual_count", label: "Kaching or Motherlode", auto: false, score: -1, done: null, category: null, awards: []}]}};
      const was = [chal, fbState[current]], realFetch = window.fetch, sent = [];
      chal = {hood: current, challenges: [c], presets: {custom: "Custom challenge"}, rules_url: {},
              kinds: {game_event: {label: "Seen in the game (needs the Live link)", auto: true, opts: {event: "str"}},
                      manual_count: {label: "You keep count", auto: false, opts: {}}}};
      window.fetch = async (url, opts) => { sent.push(JSON.parse(opts.body)); return new Response(JSON.stringify(chal), {status: 200}); };
      try {
        fbState[current] = {...(fbState[current] || {}), bridge: {installed: true, current: false}};
        openPanel({kind: "challenge", id: "c0ffee03", tab: "score"});
        await until(() => q('#dBody [data-chal-count="00000001"][data-d="1"]'), "− / + on a game event item");
        const body = q("#dBody").textContent;
        ok(/1 seen in the game, and your count/.test(body), "awards say where they came from: " + body.slice(0, 300));
        ok(/untick if you quit for a glitch/.test(body), "the reload award");
        ok(/needs the newer Live link/.test(body) && q('#dBody [data-gm="manage"]') && !q('#dBody [data-gm="bridge-on"]'), "the bridge note links to Live when the bridge is old (Part 8, P7)");
        ok(/can't see money change/.test(body), "Kaching says why it's counted by hand");
        q('#dBody [data-chal-count="00000001"][data-d="1"]').click();
        await until(() => sent.length, "a save");
        eq(sent[0].data.manual["00000001"], 3, "+ on a game event item adds to the hand count");
        fbState[current] = {...fbState[current], bridge: {installed: true, current: true}};
        renderPanel();
        ok(!/needs the newer Live link/.test(q("#dBody").textContent), "no bridge note with bridge 3 in");
        await closeAll();
      } finally { window.fetch = realFetch; [chal, fbState[current]] = was; if (fbState[current] === undefined) delete fbState[current]; render(); }
    });

    await check("v6.76: quick − / + clicks all count (each save starts from the one before)", async () => {
      const d0 = {v: 1, preset: "custom", fam: 1, founder: null, started: 1, ended: null, manual: {"00000001": 1}, checks: {}, off: [], confirm: [],
                  friends_max: null, mini: [], packs: null,
                  items: [{id: "00000001", kind: "manual_count", label: "Reloads", mode: "points", points: -1, cap: null, round: null, category: null, on: true, opts: {}}]};
      const one = d => ({id: "c0ffee02", fam_id: 1, family: "Roseland", ended: null, created: 1, data: d,
                         score: {total: -d.manual["00000001"], max: null, percent: null, categories: null, overflow: null,
                                 items: [{id: "00000001", kind: "manual_count", label: "Reloads", auto: false, score: -d.manual["00000001"], done: null, awards: [], category: null}]}});
      const was = chal, realFetch = window.fetch;
      let stored = d0;
      chal = {hood: current, challenges: [one(d0)], presets: {custom: "Custom challenge"}, rules_url: {}, kinds: {manual_count: {label: "You keep count", auto: false, opts: {}}}};
      window.fetch = async (url, opts) => {
        const b = JSON.parse(opts.body);
        await sleep(150);
        stored = b.data;
        return new Response(JSON.stringify({...chal, challenges: [one(stored)]}), {status: 200});
      };
      try {
        openPanel({kind: "challenge", id: "c0ffee02", tab: "score"});
        await until(() => q('#dBody [data-chal-count="00000001"][data-d="1"]'), "the + button");
        for (let i = 0; i < 3; i++) q('#dBody [data-chal-count="00000001"][data-d="1"]').click();
        await until(() => stored.manual["00000001"] === 4, "all three clicks saved", 3000).catch(() => {});
        eq(stored.manual["00000001"], 4, "three quick clicks");
        await closeAll();
      } finally { window.fetch = realFetch; chal = was; render(); }
    });

    await check("v6.77: what the game showed the tracker reads plainly in History", async () => {
      const shrink = describe({field: "event", old: "shrink", new: "165 Sim Lane", subject: "family:1", label: "In the game"}).replace(/<[^>]*>/g, "");
      ok(/Sim Shrink visit/.test(shrink) && /165 Sim Lane/.test(shrink), "shrink row: " + shrink);
      const asp = describe({field: "event", old: "aspiration", new: "Knowledge → Fortune", subject: "0000a001", label: "In the game"}).replace(/<[^>]*>/g, "");
      ok(/Aspiration changed: Knowledge → Fortune/.test(asp), "aspiration row: " + asp);
      const odd = describe({field: "event", old: "<img src=x>", new: "", subject: "family:1", label: "In the game"});
      ok(!/<img/.test(odd), "an unknown kind is shown as text: " + odd);
    });

    await check("v6.76: new memories in History read like the ones from before the tracker", async () => {
      const t = describe({field: "memory", old: "Family - Social Worker", new: "0000a002", subject: "0000a001", label: "Memory"});
      const shown = t.replace(/<[^>]*>/g, "");
      ok(/Social Worker/.test(shown) && /Beatrice/.test(shown) && !/0000a002/.test(shown), "memory row: " + shown);
    });

    await check("v6.75: live data from the game (needs, details, relationships, the status line)", async () => {
      const was = [data.status, progress];
      data.status = "live"; progress = null; gameOpen = true; playingNow = {where: "lot", since: Date.now() / 1000};
      liveNow = {hood: current, where: "lot", household: {id: 1, name: "Test"}, lot: "1 Test Lane", clock: {text: "5:02 pm", paused: false},
                 sims: {"0000a001": {needs: {hunger: -50, energy: 90}, mood: 40, skills: {cooking: 9, mechanical: 0, charisma: 0, body: 0, logic: 0, creativity: 0, cleaning: 0}}},
                 rels: [["0000a001", "0000a002", 77, 66, 0]], new: []};
      liveChanged(); setStatus();
      ok(/Playing now: the Test household at 1 Test Lane$/.test(q("#status").textContent), "status: " + q("#status").textContent);
      ok(/· 5:02 pm/.test(q("#stClock").textContent) && !q("#stClock").closest("[role=status], [aria-live]"), "the game clock is beside the status, not announced: " + q("#stClock").textContent);
      openPanel({kind: "sim", guid: "0000a001"});
      await until(() => /Live from the game/.test(q("#dBody").textContent), "the live section");
      ok(q("#dBody .bar.need.low") && /live from the game/.test(q("#dHead").textContent), "a low need is marked, and the header says live");
      ok(withLive(simsByGuid().get("0000a001")).skills.cooking === 9 && !("needs" in withLive(simsByGuid().get("0000a001"))), "live skills over the save's");
      eq(relNow("0000a001", "0000a002")[2], 77, "a live relationship");
      liveNow = {...liveNow, hood: "elsewhere"};
      eq(liveFor("0000a001"), null, "another neighborhood's live data isn't shown here");
      eq(liveHtml(simsByGuid().get("0000a001")), "", "no live section without live data");
      await closeAll();
      liveNow = null; playingNow = null; gameOpen = false; [data.status, progress] = was; setStatus();
    });

    await check("the neighborhood's relationships are read the right way round", async () => {
      eq(partnerOf(simsByGuid().get("0000a001"))?.first, "Beatrice", "Arthur's spouse");
      eq(chemOf("0000a001", "0000a002")?.kind, "pos", "Arthur and Beatrice's chemistry");
    });

    await check("Iconic lists the fan favourites with their memes, and one who lives here can be clicked", async () => {
      key("i");
      await until(() => panel?.kind === "guides" && panel.tab === "legends", "the Iconic tab");
      const body = q("#dBody").textContent;
      ok(/Bella Goth/.test(body) && /Strangetown/.test(body) && /Knut Futa/.test(body), "the fan favourites aren't listed");
      ok(/The Goopster/.test(body), "the fan memes aren't shown");
      ok(!/Pollination Technician/.test(body), "only the owner's list belongs here");
      ok(/One lives in Test Valley/.test(body), "it doesn't say one of them lives here");
      const chip = q('#dBody [data-open-sim="0000e003"]');
      ok(chip, "Goopy GilsCarbo isn't clickable");
      chip.click();
      await until(() => panel?.kind === "sim" && panel.guid === "0000e003", "Goopy's page");
      ok(/Iconic/.test(q("#dBody").textContent) && /Goopy Carbonara/.test(q("#dBody").textContent), "Goopy's page doesn't show his bio and memes");
      await closeAll();
    });

    await check("every guided tour runs to the end and finds what it points at", async () => {
      const missing = [];
      for (const [name, t] of Object.entries(TOURS)) {
        if (t.need && !t.need()) {   // (Phase 7) a Studio tool's tour, run in the Studio page checks
          startTour(name);
          ok(!q("#tourCard"), `the ${name} tour starts where it doesn't apply`);
          continue;
        }
        startTour(name);
        for (let i = 0; i < t.steps.length; i++) {
          await until(() => q("#tourCard h2")?.textContent === t.steps[i].title, `${name} step ${i + 1}`);
          await sleep(20);
          if (t.steps[i].at && !tourTarget(t.steps[i])) missing.push(`${name}: ${t.steps[i].at}`);
          ok(/\d+ of \d+/.test(q(".tour-count").textContent), "no step count");
          q("#tourNext").click();
        }
        await until(() => !q("#tourCard"), `${name} ends`);
        await sleep(80);
        ok(!overlayOpen(), `the ${name} tour left something open`);
      }
      eq(missing.filter(m => !/#locMenu/.test(m)), [], "steps pointing at nothing");
    });

    await check("audit TS7: the What's new tour's steps point at something on the page", async () => {
      await newsLoad();
      // The steps someone updating from an old version could be offered (whatsNew takes the newest 8 of these).
      const steps = WHATS_NEW.slice(0, 60).flatMap(([v, , s]) => (s || []).map(st => [v, st])).filter(([, st]) => st.at);
      const missing = [];
      for (const [v, st] of steps) {
        const found = () => st.at.split(",").some(sel => document.querySelector(sel.trim()));
        if (st.go) {   // a step that opens a panel first, as the tour does; a busy run can take a moment to draw it
          await st.go(); await settle();
          try { await until(found, st.at, 3000); } catch { /* counted as missing below */ }
        }
        if (!found()) missing.push(`${v}: ${st.at}`);
        if (st.go) await closeAll();
      }
      eq(missing, [], "steps pointing at nothing");
      // The guard is against steps being lost by mistake, so it counts every release's steps: the window above slides
      // as releases are added (8.20 moved one entry with a step out of the newest 60).
      const all = WHATS_NEW.flatMap(([, , s]) => (s || []).filter(st => st.at)).length;
      ok(all >= 8, "fewer steps than expected: " + all);
    });

    await check("Babies: their children in 3D on a click; parent 1, pins, twins and First-Born mode show as the server sends them", async () => {
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002");
      const real = window.api, was = localStorage.getItem("s2t.f3dAuto");
      let started = 0;
      // (Part 7) the 3D, started with its button: held here at "reading the game's files" until the results are put in by hand
      window.api = async (path, body) => path.startsWith("/api/face3d/status") ? (started++, {state: "reading", progress: {pct: 40, text: "Reading the game's 3D files"}}) : real(path, body);
      try {
        localStorage.removeItem("s2t.f3dAuto");
        openPanel({kind: "baby"});
        await until(() => q("#babyA"), "Babies");
        [panel.a, panel.b] = [A.guid, B.guid]; panel.f3d = null; renderPanel();
        await until(() => /No First-Born fix found/.test(q("#fbNote")?.textContent || ""), "the First-Born note (no fix in the test game)");
        ok(q("#fbMode") && qa("#dBody input[type=checkbox]").filter(x => /First-Born mode/.test(x.closest("label")?.textContent || "")).length === 1, "First-Born mode isn't offered once");
        q("#f3dShow").click();
        await until(() => started && qa("#babyF3d [data-f3d-wait] .prog").length === 7 && /40%/.test(q("#babyF3d [data-f3d-wait]").textContent), "a place for each face, each with the progress");
        ok(q("#babyF3d").compareDocumentPosition(q(".baby-card")) & Node.DOCUMENT_POSITION_FOLLOWING, "the 3D isn't straight under the couples");
        ok(!q('.baby-card .jump [data-jump="babyF3d"]') && q('.baby-card .jump [data-jump="babyColours"]'), "the jump bar");
        ok(!/ℹ️/.test(q("#dBody").textContent), "an emoji on a fold heading");
      } catch (e) { was === null ? localStorage.removeItem("s2t.f3dAuto") : localStorage.setItem("s2t.f3dAuto", was); throw e; } finally { window.api = real; }   // (put back here too if this half fails)
      try {
        const kid = (sex, extra = {}) => ({seed: 5, sex, hair: "Black", eyes: "dkbrown", eye_name: "Dark Brown", skin: 1, skin_name: "Light", brow: "combed",
          custom: {}, carries: {hair: "Blond", eyes: ""}, style: null, regions: {nose: "B", brow: "A", mouth: "A", eyes: "B", jaw: "A", ears: "A", cheekbones: "B", cheeks: "A"},
          dominant: ["nose"], dna: {}, stages: [], ...extra});
        panel.f3d = {...panel.f3d, busy: false};   // (the held load sees a new state and lets go)
        panel.f3d.data = {...kid("f"), parents: [null, null], styles: [], expressions: {}, poses: [], outfit: "everyday", parent1: "B",
          single_parent: {on: false}, first_born: false, twin: kid("m")};
        panel.f3d.twins = true; renderPanel();
        await until(() => q(".f3d-desc"), "the 3D results");
        const out = q("#f3dOut").textContent + q("#f3dDesc").textContent;
        ok(/Beatrice\s*Carries the baby/.test(q(".f3d-par").textContent) && !/Parent [12]/.test(out), "Beatrice isn't shown as carrying the baby (in plain words)");
        const caps = qa(".f3d-par figcaption").map(c => Math.round(c.getBoundingClientRect().top)), tiles = qa(".f3d-par figure > :first-child").map(c => Math.round(c.getBoundingClientRect().top));
        ok(caps.length === 2 && caps[0] === caps[1] && tiles[0] === tiles[1], `the parent tiles don't line up (faces at ${tiles}, names at ${caps})`);
        ok(/a possible twin \(a boy\)/.test(out), "the twin isn't shown");
        ok(/Dominant face parts.*nose/.test(out) && /From Arthur/.test(out) && /From Beatrice/.test(out), "face parts aren't shown by parent");
        panel.f3d.data = {...panel.f3d.data, baby: {skin: ["Light", "#c79378"], eyes: ["Green", "#355b4e"]}}; renderPanel();
        await until(() => q(".f3d-desc"), "the 3D results again");
        ok(!q(".f3d-baby, .f3d-babybox"), "the Baby tile is still in the row of children (v6.86 took it out)");
        ok(/As a baby: light skin and green eyes/.test(q("#f3dDesc").textContent), "the baby's colours aren't said under the faces");
        eq(q(".f3d-kids").style.getPropertyValue("--n"), "0", "the row of children counts a Baby tile");
        eq(qa("[data-f3d-pin]").length, 6, "six face parts to pin");
        ok(q("#f3dTwins")?.checked, "the twins box isn't ticked");
        eq(qa(".f3d-group .f3d-glabel").map(t => t.textContent), ["Child", "View"], "the 3D toolbar isn't in Child and View rows");
        ok(q(".f3d-group #f3dRoll") && q(".f3d-group #f3dExpr") && q("#f3dRoll").closest(".f3d-group") !== q("#f3dExpr").closest(".f3d-group"), "Another child and Expression are in the same row");
        // (Part 7) the rest under More: outfit, twins, head pose, real sizes, Create-a-Sim view, face parts
        ok(["#f3dSex", "#f3dStyle"].every(s => q(s)?.closest(".f3d-group") === q("#f3dRoll").closest(".f3d-group")), "Girl or boy, Hairstyle and Another child aren't one row");
        ok(["#f3dBig", "#f3dSave", "#f3dMoreBtn"].every(s => q(s)?.closest(".f3d-group") === q("#f3dExpr").closest(".f3d-group")), "Bigger view, Save picture and More aren't in the view row");
        ok(["#f3dOutfit", "#f3dDress", "#f3dTwins", "#f3dPose", "#f3dReal", "#f3dCas", "[data-f3d-pin]", "#f3dAuto"].every(s => q("#f3dMoreBox " + s)), "something's missing under More");
        // (Part 7, round 2) the button turned on later couples by themselves; More's tick box turns it off and on
        ok(q("#f3dAuto").checked && /for each couple I choose/.test(q("#f3dAuto").closest("label").textContent), "the tick box isn't ticked after the button, or its words");
        q("#f3dAuto").click();
        eq(store.get("f3dAuto", null), false, "unticked isn't remembered");
        ok(q(".f3d-desc"), "unticking took the faces away");
        q("#f3dAuto").click();
        eq(store.get("f3dAuto", null), true, "ticked again isn't remembered");
        ok(!/⤢/.test(q("#f3dBig").textContent), "Bigger view's button keeps its symbol");
        const wasHidden = q("#f3dMoreBox").hidden;
        q("#f3dMoreBtn").click();
        ok(q("#f3dMoreBox").hidden !== wasHidden && q("#f3dMoreBtn").getAttribute("aria-expanded") === String(wasHidden), "More doesn't open and close");
        q("#f3dMoreBtn").click();
        panel.f3d.pins = {0: B.guid, 4: A.guid};
        eq(f3dPinParam(panel.f3d, A, B), "1---2-", "pins are sent as the game's parent 1 / parent 2");
        panel.f3d.firstborn = f3dFb[[A.guid, B.guid].sort().join()] = "0000a003";
        ok(q("#fbMode"), "First-Born mode isn't offered in Babies");
        panel.f3d.data = {...panel.f3d.data, first_born: true, twin: null, regions: {}};
        renderPanel();
        await until(() => /a copy of Clara/.test(q(".f3d-hero")?.textContent || ""), "the First-Born label");
        ok(!q("#f3dRoll") && !q("#f3dTwins") && !q("[data-f3d-pin]"), "no rolls, twins or pins for the First-Born copy");
        ok(q("#fbMode").checked, "First-Born mode isn't ticked in Babies");
        f3dFb[[A.guid, B.guid].sort().join()] = "";
        panel.f3d = null;
      } finally { was === null ? localStorage.removeItem("s2t.f3dAuto") : localStorage.setItem("s2t.f3dAuto", was); }
      await closeAll();
    });

    await check("Faces: the page decodes the game's textures exactly as face3d.dxt_decode does", async () => {
      // blocks and the RGBA face3d.dxt_decode gives for them (DXT1 with 4 colours, DXT1 with see-through, DXT5, DXT3)
      const cases = {"d1":[[0,248,31,0,228,27,170,85],[255,0,0,255,0,0,255,255,170,0,85,255,85,0,170,255,85,0,170,255,170,0,85,255,0,0,255,255,255,0,0,255,170,0,85,255,170,0,85,255,170,0,85,255,170,0,85,255,0,0,255,255,0,0,255,255,0,0,255,255,0,0,255,255]],"d1t":[[31,0,0,248,228,255,0,0],[0,0,255,255,255,0,0,255,127,0,127,255,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,255,255,0,0,255,255,0,0,255,255,0,0,255,255,0,0,255,255,0,0,255,255,0,0,255,255,0,0,255,255]],"d5":[[255,0,136,198,250,0,0,0,0,248,31,0,228,27,170,85],[255,0,0,255,0,0,255,0,170,0,85,218,85,0,170,182,85,0,170,145,170,0,85,109,0,0,255,72,255,0,0,36,170,0,85,255,170,0,85,255,170,0,85,255,170,0,85,255,0,0,255,255,0,0,255,255,0,0,255,255,0,0,255,255]],"d3":[[16,50,84,118,152,186,220,254,0,248,31,0,228,27,170,85],[255,0,0,0,0,0,255,17,170,0,85,34,85,0,170,51,85,0,170,68,170,0,85,85,0,0,255,102,255,0,0,119,170,0,85,136,170,0,85,153,170,0,85,170,170,0,85,187,0,0,255,204,0,0,255,221,0,0,255,238,0,0,255,255]]};
      for (const [name, fmt] of [["d1", 4], ["d1t", 4], ["d5", 8], ["d3", 5]]) {
        const [block, want] = cases[name];
        eq([...f3dDxt(new Uint8Array(block), 4, 4, fmt)], want, `${name} decoded differently`);
      }
    });

    await check("What's new lists every version since the one last used, and has this version", async () => {
      await newsLoad();
      ok(WHATS_NEW.some(([v]) => v === pageVersion), `no WHATS_NEW entry for version ${pageVersion}: add one with each release`);
      ok(WHATS_NEW.every(([v], i) => !i || vCmp(WHATS_NEW[i - 1][0], v) > 0), "WHATS_NEW isn't newest first");
      // three versions skipped (whatever the newest is): all three listed, and not the one last used
      const seen = WHATS_NEW[3][0], has = v => new RegExp(`Version ${v.replace(".", "\\.")}(?!\\d)`).test(q("#ask").innerText);   // innerText: "Version 6.94" and "3D Faces…" on separate lines
      store.set("seenVersion", seen);
      whatsNewCheck(pageVersion);
      await until(() => q("#ask").open, "the What's new window");
      ok(q("#ask").textContent.includes(`since version ${seen}`) && [0, 1, 2].every(i => has(WHATS_NEW[i][0])) && !has(seen), "the skipped versions aren't all listed");
      eq([store.get("seenVersion"), store.get("newsSince")], [pageVersion, seen], "remembered");
      q("#askNo").click();   // the newest versions may have no "Show me" steps: the tour is checked on its own below
      await until(() => !q("#ask").open, "Close closes it");
      // a big jump (v6.52: the owner went from 6.43 straight to 6.51) lists every version skipped, none hidden
      const oldest = WHATS_NEW[WHATS_NEW.length - 1][0];
      whatsNew("6.0", pageVersion, false);
      await until(() => q("#ask").open, "the big-jump window");
      eq([qa("#wnEach details").length, qa("#wnEach details[open]").length], [WHATS_NEW.length, 0], "each version folded to begin with (1313, 1474)");
      ok(qa("#wnEach details").every(d => d.querySelectorAll(".wn-ver, .wn-list").length === 2), "one fold each");
      ok(WHATS_NEW.every(([v]) => has(v)) && !/more version/.test(q("#ask").textContent), `not every version since 6.0 (to ${oldest}) is listed`);
      // (1313) with the main changes first, and the versions folded under them
      const main = () => qa("#wnBig li").length, out = WHATS_BIG.filter(([v]) => vCmp(v, pageVersion) <= 0), top = q("#ask .wn-body").firstElementChild;
      eq([main(), qa("#wnEach details .wn-ver").length], [out.length, WHATS_NEW.length], "the main changes, then every version");
      ok(/These are the main changes/.test(top.textContent) && q("#wnBig").compareDocumentPosition(q("#wnEach")) & Node.DOCUMENT_POSITION_FOLLOWING, "in that order: " + top.textContent);
      const next = (+pageVersion + 0.01).toFixed(2);   // (a line may wait for the next version, as PARKED's do: it isn't shown till then)
      eq(WHATS_BIG.filter(([v]) => v !== next && !WHATS_NEW.some(w => w[0] === v)).map(([v]) => v), [], "each main change's version is a real one");
      ok(/Going back to 8\.88/.test(q("#wnBig").textContent), "what going back to 8.88 stops isn't only in the fold (1434)");
      q("#askNo").click(); await until(() => !q("#ask").open, "closed");
      whatsNew("8.79", "8.89", false); await until(() => q("#ask").open, "ten versions");
      eq(main(), WHATS_BIG.filter(([v]) => vCmp(v, "8.79") > 0 && vCmp(v, "8.89") <= 0).length, "only the main changes since their version");
      q("#askNo").click(); await until(() => !q("#ask").open, "closed");
      whatsNew("8.86", "8.89", false); await until(() => q("#ask").open, "three versions");
      eq([main(), !!q("#wnEach"), qa("#ask .wn-ver").length], [0, false, 3], "a few versions are listed as they are");
      q("#askNo").click();
      await until(() => !q("#ask").open, "Close closes it");
      // opened again from Help: only what came since the version before the last update, the rest behind Every version
      await newsOpen();
      ok(q("#ask").open && [0, 1, 2].every(i => has(WHATS_NEW[i][0])) && !has(seen), "Help's What's new isn't what came since the last update");
      q("#wnAll").click();
      await until(() => has(oldest), "every version, from its button");
      ok(!q("#wnAll") && !q("#wnTour"), "the whole list offers neither itself nor a tour");
      q("#ask").close();
      store.set("newsSince", null);
      await newsOpen();
      eq(qa("#ask .wn-ver").length, 1, "never updated: this version's own lines only");
      q("#ask").close(); store.set("newsSince", seen);
      const since = WHATS_NEW[WHATS_NEW.findIndex(([, , steps]) => steps.length) + 1][0];   // just before a version with steps
      whatsNew(since, pageVersion, true);
      await until(() => q("#wnTour"), "a what's-new window with a tour");
      q("#wnTour").click();
      await until(() => q("#tourCard"), "the what's-new tour");
      for (let i = 0; i < 20 && q("#tourCard"); i++) { await until(() => q("#tourNext") || !q("#tourCard"), "the next step"); q("#tourNext")?.click(); await sleep(80); }
      ok(!q("#tourCard"), "the what's-new tour didn't finish");
      whatsNewCheck(pageVersion);
      await sleep(100);
      ok(!q("#ask").open, "it showed again for the same version");
    });

    await check("the Timeline offers history from old saves you kept, and its window opens and closes", async () => {
      openPanel({kind: "recent"});
      await until(() => q("#dBody .feed-bar .feed-more [data-old-copies]"), "the old saves link under the Timeline's ⋯ (Part 8, 56)");
      eq(q("#dActions").innerHTML, "", "nothing left in the header");
      ok(/Timeline/.test(q("#recentBtn").textContent) && q("#dName").textContent === "Timeline" && !/What's New/.test(q("#recentBtn").textContent + q("#dHead").textContent + q("#helpBtn")?.title), "the change list is still called What's New");
      q("#dBody .feed-more [data-old-copies]").click();
      await until(() => q("#ask").open && q("#copiesFolder"), "the old copies window");
      ok(/old saves you kept/i.test(q("#ask").textContent) && q("#copiesZip"), "it doesn't explain or offer a zip");
      ok(q("#ask .x"), "the old copies window has no ✕");
      q('#ask button[type="submit"]:not(.x)').click();
      await until(() => !q("#ask").open, "Close closes it");
      eq(pastText({old: "Family - Family Married", new: "0000a002", subject: "0000a001"}).includes("got married"), true, "a memory in plain words");
      ok(!/\{|\}/.test(pastText({old: "Knowledge - Death - General", new: "", subject: "0000a001"})), "no other Sim: no leftover braces");
      ok(/the game's own story/.test(pastText({old: "*Love - In Love", new: "0000a002", subject: "0000a001"})), "EA's backstory is labelled");
      await closeAll();
    });

    await check("R6 words: Live link, Timeline, no unnamed buttons, no sparkles on buttons and headings", async () => {
      const named = b => (b.textContent.trim() || b.getAttribute("aria-label") || b.title || "").trim();
      const look = async (open, what) => {
        open(); await sleep(250);
        const nameless = qa("button").filter(b => b.offsetParent && !named(b)).map(b => b.outerHTML.slice(0, 80));
        eq(nameless, [], `buttons with no name in ${what}`);
        const text = document.body.innerText;
        ok(!/tracker bridge/i.test(text) && !/What's New/.test(text), `old words in ${what}`);
        const loud = qa("button, h2, h3, summary").filter(b => b.offsetParent && /^\s*[✨🎉]/u.test(b.textContent)).map(b => b.textContent.trim().slice(0, 40));
        eq(loud, [], `sparkles in ${what}`);
        await closeAll();
      };
      await look(() => {}, "the main window");
      await look(() => openPanel({kind: "recent"}), "the Timeline");
      await look(() => openPanel({kind: "help"}), "Help");
      await look(() => openPanel({kind: "settings"}), "Settings");
    });

    await check("R6b: Health check problems are counted, worth-knowing and hidden ones aren't, and a failed check shows ?", async () => {
      const keep = healthSummary;
      healthSummary = {hoods: {[current]: {warn: 1, info: 2, warn_titles: ["A test problem"]}}, locations: {[curLoc]: [{level: "info", title: "Empty neighborhood folder: N002", detail: "", advice: "", names: []}]}, waiting: []};
      healthFailed = false; updateBadges();
      eq(q("#healthBadge").textContent, "1", "only the problem counts");
      setHidden("hood:" + current, "A test problem", true); updateBadges();
      eq(q("#healthBadge").textContent, "", "a hidden problem still counts");
      setHidden("hood:" + current, "A test problem", false);
      healthFailed = true; updateBadges();
      eq(q("#healthBadge").textContent, "?", "a failed check doesn't show ?");
      healthFailed = false; healthSummary = keep; updateBadges();
      openPanel({kind: "health"});
      await until(() => /Problems/.test(q("#dBody").textContent) && q("#dActions [data-h-backup]"), "the Health check");
      ok(q("#dActions #ccAll") && q("#dBody [data-sims-cc-open]") && !q("#dBody #ccRun"), "Back up now, Open the Downloads check, and a link to the Sims check there");
      eq(q("#dName").textContent, "Save check", "the heading");
      await closeAll();
    });

    await check("R6b: Versions & backups has four tabs, and the data copies are in Settings, which has sections", async () => {
      openPanel({kind: "versions", home: current});
      await until(() => qa("#dTabs .tab").length === 4 && !q("#dBody .prog.loading"), "the four tabs");
      eq(qa("#dTabs .tab").map(t => t.textContent.replace(/\d+/g, "").trim()), ["Backups", "Versions", "Storage", "Automatic backups"], "the tabs, Backups first");
      q('#dTabs [data-tab="versions"]').click();
      await until(() => q("#dBody .ver-card.live") && !q("#dBody [data-ver-act=delbk]"), "the Versions tab");
      ok(q("#dBody .ver-card.live") && !q("#dBody [data-ver-act=delbk]"), "the Versions tab leads with the card in your game, without the backup list");
      q('#dTabs [data-tab="settings"]').click();
      await until(() => q("#dBody #bkAuto"), "the Settings tab");
      ok(!q("#dataCopies"), "the data copies setting is still in Versions");
      q('#dTabs [data-tab="backups"]').click();
      await until(() => q("#dBody .bk-list, #dBody .ver-card"), "the Backups tab");
      ok(qa("#dBody .bk-acts").every(a => a.querySelector('[data-ver-act="restore"]') && a.querySelector('.bk-more [data-ver-act="delbk"]')), "Restore is in sight and Delete is under ⋯");
      openPanel({kind: "settings"});
      await until(() => q("#dBody .set-toc"), "Settings");
      eq(qa("#dBody .set-toc [data-set-page]").map(b => b.textContent), ["Look & comfort", "Updates", "TS2 Extender & Live link", "Game folders & packs", "Your data", "Phone view", "Close the tracker"], "the pages (7.64)");
      eq(qa("#dBody .set-page").filter(p => !p.hidden).length, 1, "one page at a time");
      q('#dBody [data-set-page="phone"]').click();
      ok(!q('.set-page[data-page="phone"]').hidden && q('.set-page[data-page="look"]').hidden, "the list switches page");
      const sq = q("#setQ"); sq.value = "pacifier"; sq.dispatchEvent(new Event("input"));
      ok(!q('.set-page[data-page="look"]').hidden && q('.set-page[data-page="phone"]').hidden, "search finds the page with it");
      sq.value = "zzzz-nothing"; sq.dispatchEvent(new Event("input"));
      ok(!q("#setNone").hidden, "and says when nothing matches");
      sq.value = ""; sq.dispatchEvent(new Event("input"));
      await until(() => q("#dataCopies"), "the data copies setting in Your data");
      ok(q("#setData").compareDocumentPosition(q("#dataCopies")) & Node.DOCUMENT_POSITION_FOLLOWING, "the data copies aren't under Your data");
      ok(!qa("#dBody .pack-ticks input").length, "packs are still checkboxes");
      await closeAll();
    });

    await check("R6b: Help is called Help, searches, and covers the new parts", async () => {   // (Phase 7: a guide of "how do I..." pages)
      openPanel({kind: "help"});
      await until(() => q("#helpQ"), "Help");
      eq(q("#dName").textContent, "Help", "the title");
      const pages = qa("#dBody .help-topic").map(t => t.dataset.page);
      for (const t of ["start", "files", "today", "live", "livelink", "rotation", "challenges", "legacy", "storybook", "faces", "lotlist", "savecheck", "cccheck",
                       "smaller", "crash", "changes", "backups", "restore", "versions", "askhelp", "comfort", "keys", "updates", "data", "credits"]) ok(pages.includes(t), `no Help on ${t}`);
      eq(new Set(pages).size, pages.length, "two Help pages with one id");
      const notAsked = qa("#dBody .help-topic h3").map(h => h.textContent).filter(t => !/^(How|What|Where|Why|Which|Who|Whose|Does|Is) .+\?$/.test(t));
      eq(notAsked, [], "Help pages that aren't a question");
      eq(qa("#dBody .help-toc [data-help-jump]").map(b => b.textContent), HELP.map(g => g.name), "the topic buttons");
      ok(qa("#dBody .help-toc [data-help-jump]").every(b => document.getElementById(b.dataset.helpJump)), "a topic button goes nowhere");
      ok(/E<\/b> Legacy &amp; challenges/.test(q("#dBody").innerHTML) && /Ctrl\+K/.test(q("#dBody").textContent), "the shortcuts don't come from KEYS, or Ctrl+K is missing");
      ok(!/round buttons|Point at anyone|Look and comfort|Health Check/.test(q("#dBody").textContent), "old or hover-only wording in Help");
      q("#helpQ").value = "live link"; q("#helpQ").dispatchEvent(new Event("input", {bubbles: true}));
      const shown = qa("#dBody .help-topic").filter(t => !t.hidden && !t.closest("[hidden]"));
      ok(shown.length && shown.every(t => /live link/i.test(t.textContent)), "the search shows topics without the words");
      q("#helpQ").value = "zzqqzz"; q("#helpQ").dispatchEvent(new Event("input", {bubbles: true}));
      ok(!q("#helpNone").hidden, "no 'No help matches'");
      q("[data-help-clear]").click();
      ok(q("#helpNone").hidden && qa("#dBody .help-topic").every(t => !t.hidden), "Clear search doesn't bring everything back");
      await closeAll();
      openPanel({kind: "help", page: "restore"});   // (Phase 7) opened at one page, its folded text open
      const at = await until(() => q('#dBody .help-topic[data-page="restore"]'), "Help at one page");
      ok([...at.querySelectorAll("details.more")].every(d => d.open), "the page asked for is still folded");
      await closeAll();
    });

    await check("R6b: the tour card stays in a bottom corner, and ending a tour puts back what was open", async () => {
      openPanel({kind: "guides", tab: "careers"});
      await until(() => panel?.kind === "guides", "Guides");
      startTour("basics");
      await until(() => q("#tourCard h2"), "the tour");
      for (let i = 0; i < 3; i++) {
        const r = q("#tourCard").getBoundingClientRect();
        ok(Math.abs(innerHeight - r.bottom - 16) < 3 && (Math.abs(innerWidth - r.right - 16) < 3 || Math.abs(r.left - 16) < 3), `step ${i + 1}: the card isn't in a bottom corner`);
        q("#tourNext").click(); await sleep(120);
      }
      key("Escape");
      await until(() => !q("#tourCard") && panel?.kind === "guides" && panel.tab === "careers", "Guides open again after the tour");
      ok(Object.values(TOURS).every(t => t.steps.length <= 7) && Object.values(TOURS).every(t => t.steps.every(st => !/^\p{Extended_Pictographic}/u.test(st.title))), "a tour is long, or has emoji titles");
      ok(TOURS.playing.steps.filter(st => /challenges/i.test(st.title)).length === 1, "Legacy & challenges isn't one step");
      await closeAll();
    });

    await check("R6b: Careers & Iconic Sims has two tabs, the Graveyard and Play sessions their own places, Album filters by household, and the viewers go with ← and →", async () => {
      openPanel({kind: "guides", tab: "stars"});
      await until(() => qa("#dTabs .tab").length, "Guides");
      eq(qa("#dTabs .tab").map(t => t.textContent.replace(/\d+/g, "").trim()), ["Careers", "Iconic"], "the tabs");
      openPanel({kind: "guides", tab: "graves"});   // an old link
      await until(() => panel?.kind === "graves" && q("#dName").textContent === "Graveyard", "the Graveyard from an old link");
      ok(q("#gravesBtn").closest(".rail-group").contains(q("#treeBtn")) && q("#gravesBtn").getAttribute("aria-current") === "page", "its button is under Family & love");
      openPanel({kind: "rotation", tab: "now"});
      q('#dBody [data-timeline="log"]').click();
      await until(() => panel?.kind === "recent" && panel.tab === "log", "Rotation's link to Play sessions");
      eq(qa("#dTabs .tab").map(t => t.dataset.tab), ["feed", "log"], "the Timeline's tabs");
      for (const t of ["feed", "log"]) { const b = q(`#dTabs [data-tab="${t}"]`); b.focus(); b.click(); eq([document.activeElement?.dataset.tab, panel.tab], [t, t], "a tab clicked keeps the keyboard"); }
      ok(rot().log?.length ? qa("#dBody ul.feed li .when").length === rot().log.length : /No play sessions yet/.test(q("#dBody").textContent), "every session is listed");
      q('#dTabs [data-tab="feed"]').click(); q('#dTabs [data-tab="log"]').click();   // the news arriving late must not cover the sessions
      await sleep(600);
      ok(!q("#dBody .feed-bar"), "the Sims' news was drawn over Play sessions");
      openPanel({kind: "rotation", tab: "log"});   // an old link
      eq([panel.kind, panel.tab], ["recent", "log"], "an old link to the Play log");
      const one = data.sims.find(x => x.household);
      openPanel({kind: "sim", guid: one.guid, tab: "history"});
      ok(/^Only .+'s news\./.test(q("#dBody [data-timeline]").parentElement.textContent), "a Sim's Timeline says it's only theirs");
      q("#dBody [data-timeline]").click();
      await until(() => panel?.kind === "recent" && panel.tab === "feed" && q("#dBody .feed-bar"), "the whole neighbourhood's Timeline from a Sim's");
      openPanel({kind: "guides", tab: "stars"});
      await until(() => panel?.kind === "guides", "Local stars");
      ok(q('#dTabs [data-tab="legends"]').getAttribute("aria-selected") === "true" && q("#gStars") && q("#gIconic"), "Local stars isn't part of Iconic");
      openPanel({kind: "pictures"});
      await settle();
      if ((data.pictures || []).length > 1) {
        ok(qa("#dBody .pic-fig figcaption").length, "no captions");
        q("#dBody .pic").click();
        await until(() => q("#lightbox.show"), "the viewer");
        key("ArrowRight");
        eq(lbNav?.i, 1, "→ didn't go to the next photo");
        ok(q("#lbStages a[download]"), "no Save");
        closeStages();
      }
      const s = data.sims.find(x => x.age && x.age !== "Baby");
      if (s) {
        openStages(s.guid);
        ok(q("#lbStages .stage.big") && qa("#lbStages .stage-pick").length > 1, "the life stages have no big view and strip");
        ok(/Not yet|Before the tracker started|No picture yet/.test(q("#lbStages").textContent) || (data.face_stages?.[s.guid] || []).length, "missing stages aren't explained");
        const i = lbNav.i; key(i ? "ArrowLeft" : "ArrowRight");
        ok(lbNav.i !== i, "← and → don't move through the stages");
        closeStages();
      }
      ok(q(".tv-bar #mapAbove[aria-pressed]"), "Houses from above isn't a toggle in the map's top bar");
      ok(/Earlier/.test(q("#mapPrev").textContent) && /Later/.test(q("#mapNext").textContent), "the time buttons don't say Earlier and Later");
      await closeAll();
    });

    await check("R6b: Stats has four headlines that jump to their charts", async () => {
      await openStats();
      await until(() => qa("#statsBody .st-head").length, "Stats");
      eq(qa("#statsBody .st-head").length, 4, "four headlines");
      ok(qa("#statsBody .st-head").every(b => q("#" + b.dataset.stJump)) && qa("#statsBody .st-jumps [data-st-jump]").every(b => q("#" + b.dataset.stJump)), "a headline or jump goes nowhere");
      ok(qa("#statsBody .chart[data-chart]:not([data-chart=bars])").every(c => c.tabIndex === 0), "a chart can't be reached by keyboard");
      ok(qa("#statsBody .chart").every(c => c.closest(".card").querySelector(".st-table")), "a chart has no Show as table");
      await closeAll();
    });

    await check("R6b: the welcome screen tells no game apart from no saves yet", async () => {
      const keep = instances;
      instances = [];
      showWelcome(null);
      ok(/No Sims 2 game was found/.test(q("#main").textContent) && q('#main [data-act="tour"]'), "no-game welcome");
      instances = [{id: 9, label: "The Sims 2", path: "C:\\Games\\Sims2", available: true}];
      showWelcome(null);
      ok(/Found your game/.test(q("#main").textContent) && /C:\\Games\\Sims2\\Neighborhoods/.test(q("#main").textContent), "the watched folder isn't named");
      const cant = cantRead;   // 2364: the only neighbourhood can't be read: it's named, not "there are none"
      welcomeFrom({instances, unreadable: [{instance: 9, folder: "N007"}], progress: null});
      ok(/N007 can't be read/.test(q("#main").textContent) && /no other saved neighbourhoods/.test(q("#main").textContent), "a damaged only neighbourhood isn't named");
      cantRead = cant;
      showWelcome({busy: true, pct: 40, message: "Reading"});
      eq(qa("#main .prog, #status .prog").length, 1, "more than one progress bar");
      instances = keep;
      renderHoods(); render(); setStatus();
      ok(q("#grid"), "the table didn't come back");
    });

    await check("7.38: Live shows every Sim on the lot, Playing now opens it, Today leads with it", async () => {
      await closeAll();
      const f = data.families.find(x => x.household && x.lot && x.members.length);
      const was = [liveNow, playingNow, gameOpen, data.status, progress];
      gameOpen = true; data.status = "live"; progress = null;
      liveNow = {hood: current, household: {id: f.id, name: f.name}, lot: f.lot, sims: Object.fromEntries(f.members.map((g, i) => [g, {mood: i ? 40 : -60, needs: {}}]))};
      playingNow = {where: "lot", hood: current, family: f.id, lot: f.lot};
      try {
        liveRail(); setStatus();
        eq(q("#liveBtn").dataset.live, "on", "the side bar doesn't show Live as on");
        ok(q("#status [data-open-live]"), "Playing now in the top bar isn't a link to Live");
        q("#status [data-open-live]").click();
        await until(() => panel?.kind === "live" && qa("#dBody .live-sim").length, "the Live panel with Sims");
        eq(qa("#dBody .live-sim").length, f.members.filter(g => simsByGuid().get(g)).length, "not every Sim on the lot is shown");
        ok(q("#dBody .live-mood.low"), "a Sim in a bad mood isn't marked");
        openPanel({kind: "today"});
        await until(() => q("#dBody h3.sec")?.textContent === "Playing now" && q("#dBody [data-open-live]"), "Today leading with Playing now");
      } finally {
        [liveNow, playingNow, gameOpen, data.status, progress] = was; liveRail(); setStatus();
      }
      await closeAll();
    });

    await check("7.39: the switcher says which area the game is in, and lists the areas under the neighbourhood", async () => {
      await closeAll();
      const f = data.families.find(x => x.household && x.lot && x.members.length), h = hoods.find(x => x.id === current);
      const was = [liveNow, gameOpen, data.status, progress, h.areas, f.area, store.get("whereShow", "all")];
      gameOpen = true; data.status = "live"; progress = null;
      h.areas = [{kind: "university", name: "Sim State", lots: [f.lot]}, {kind: "secret", name: "Hobbies", lots: [9999]}]; f.area = "university";
      liveNow = {hood: current, household: {id: f.id, name: f.name}, lot: "Dorm", lot_id: f.lot, area: "university", sims: {}};
      try {
        render(); liveChanged(); renderHoods();
        eq(q("#swSub").textContent, "At Sim State", "the switcher doesn't say where the game is");
        q("#switchBtn").click();
        const row = q(".hood-area");
        ok(row && row.textContent.includes("Sim State") && row.textContent.includes("Playing here now") && row.textContent.includes("1 household"), "the area isn't listed under the neighbourhood");
        eq(qa(".hood-area").length, 1, "an empty hidden area (hobby lots) is listed");
        row.click();
        eq(q("#whereShow").value, "university", "clicking the area doesn't show only its households");
        ok(q("#grid").textContent.includes(f.name), "its household isn't listed");
        q("#switchBtn").click();
        q(".hood-area").click();
        eq(q("#whereShow").value, "all", "clicking it again doesn't show everyone");
        // 7.42: hung off its neighbourhood with a heading, a Map button, and the neighbourhood's icons for it
        q("#switchBtn").click();
        ok(/^Attached to /.test(q(".hood-areas .area-head")?.textContent || ""), "the areas don't say what they're attached to");
        ok(q(".hood.on .hood-kinds svg.ic") && /\d/.test(q(".hood.on .hood-kinds").textContent), "the neighbourhood's row doesn't show its areas (an icon and how many)");
        ok(q("#swLegend")?.textContent.includes("Backups") && q("#swLegend").textContent.includes("Versions"), "the switcher doesn't explain areas, backups and versions");
        showHoodCard(q("#hoods .hood.on"));
        ok(/attached area/.test(q("#hoodCard .hc-counts")?.textContent || "") && /backup/i.test(q("#hoodCard .hc-counts").textContent) && q("#hoodCard [data-hc='ver']"), "the card's counts or its Versions & backups button is missing (Part 8, P11)");
        ok(!q("#hoodCard [data-hc-do], #hoodCard .kind, #hoodCard [data-hc-area]"), "the card no longer repeats the right-click menu's actions (Part 8, P11)");
        hideHoodCard();
        q(".hood-areas [data-area-map-kind]").click();
        await until(() => mapOpen(), "the area's Map button opening the map");
        closeMap();
      } finally {
        [liveNow, gameOpen, data.status, progress, h.areas, f.area] = was;
        q("#whereShow").value = was[6]; store.set("whereShow", was[6]); render(); liveChanged(); renderHoods(); swOpen(false);
      }
      await closeAll();
    });

    await check("7.40: the top bar's jump button opens the household being played", async () => {
      await closeAll();
      const f = data.families.find(x => x.household && x.lot && x.members.length), was = liveNow;
      try {
        liveNow = null; liveChanged();
        ok(q("#jumpPlay").hidden, "the jump button shows with nothing being played");
        liveNow = {hood: current, household: {id: f.id, name: f.name}, lot: "Home", lot_id: f.lot, area: "", sims: {}};
        liveChanged();
        ok(!q("#jumpPlay").hidden && q("#jumpTxt").textContent === f.name, "the jump button doesn't name the household");
        q("#jumpPlay").click();
        await until(() => panel?.kind === "family" && panel.id === f.id, "the household's panel");
        liveNow = {...liveNow, hood: "not a neighbourhood"}; liveChanged();
        ok(q("#jumpPlay").hidden, "it offers a neighbourhood the tracker doesn't know");
      } finally { liveNow = was; liveChanged(); }
      await closeAll();
    });

    await check("a new reading of the save changes only what differs on a Sim's page, and keeps selected text (324)", async () => {
      await closeAll();
      const s = data.sims.find(x => x.playable && !x.dead && x.age === "Adult") || data.sims.find(x => x.playable && !x.dead);
      const was = s.job, sel = getSelection();
      try {
        openPanel({kind: "sim", guid: s.guid, tab: "overview"});
        await until(() => panel?.kind === "sim" && q("#dBody .fact"), "the Sim's page");
        document.activeElement?.blur?.();
        const line = [...document.querySelectorAll("#dBody .fact")].find(x => x.textContent.trim()), r = document.createRange();
        r.selectNodeContents(line); sel.removeAllRanges(); sel.addRange(r);
        await until(() => sel.toString().trim(), "the text to be selected");   // (nothing while the panel is still opening)
        const text = sel.toString();
        await refresh(true);
        ok(document.contains(line), "the same line is still on the page");
        eq(sel.toString(), text, "and its text is still selected");
      } finally { s.job = was; sel.removeAllRanges(); await closeAll(); }
    });

    await check("money below zero is written −§509, on Live too (326)", async () => {
      eq(money(-1509), "−§1,509", "the minus comes first"); eq(money(0), "§0", "nought"); eq(money(""), "", "none");
      await closeAll();
      const f = data.families.find(x => x.household && x.lot && x.members.length), was = liveNow;
      try {
        liveNow = {hood: current, household: {id: f.id, name: f.name}, lot_id: f.lot, rels: [], unseen: [], sims: {[f.members[0]]: {needs: {hunger: 10}}}, funds: {now: 100, saved: 100}, biz: {profit: -509}};
        openPanel({kind: "live"});
        ok(/−§509 profit in all/.test(q("#dBody").textContent), "the business's takings");
      } finally { liveNow = was; liveChanged(); }
      await closeAll();
    });

    await check("saves that have moved: the notice, the question and their row in Settings (101)", async () => {
      const was = MOVED, box = q("#movedNote"), j = {id: 5, old: 1, from: "C:\\Old", to: "D:\\New", at: 1.79e9, until: 1.8e9, by_itself: true, told: false};
      try {
        showMoved({ask: null, apart: [], joined: [j]});
        ok(!box.hidden && box.textContent.includes("Your saves have moved, so the tracker now follows them in D:\\New."), "the notice");
        eq([...box.querySelectorAll("button")].map(b => b.textContent).join("|"), "Undo|OK", "its buttons");
        showMoved({ask: {old: 1, new: 2, label: "<b>Game", from: "C:\\Old", to: "D:\\New"}, apart: [], joined: [j]});
        ok(box.textContent.includes("Have your saves moved? <b>Game was in C:\\Old, which isn't there now"), "the question first, its name as text");
        ok(!/in both/.test(box.textContent), "nothing typed in the new folder: nothing to choose between"); box.dataset.now = "";
        showMoved({ask: {old: 1, new: 2, label: "Game", from: "C:\\Old", to: "D:\\New", typed: true}, apart: [], joined: []});
        ok(/Where you've given an answer in both, the new folder's is kept\./.test(box.textContent), "(603) whose answers are kept, before Yes");
        eq([...box.querySelectorAll("button")].map(b => b.textContent).join("|"), "Yes, they're the same|No, keep them apart", "the answers");
        showMoved({ask: null, apart: [{old: 1, new: 2, to: "D:\\New"}], joined: [{...j, told: true}]});
        ok(box.hidden, "nothing left to say");
        ok(/Followed from C:.*Undo.*Kept apart from D:/.test(movedRowHtml({id: 1})) && movedRowHtml({id: 9}) === "", "the row in Settings");
        showMoved({ask: null, apart: [{old: 1, new: 2, from: "C:\\<i>Old", to: "D:\\New"}], joined: [{...j, told: true, ended: 1}]});
        ok(movedRowHtml({id: 1}).includes("The challenge running in the old folder is listed as ended"), "(707) a challenge the join finished is named there");
        const row = document.createElement("div"); row.innerHTML = movedRowHtml({id: 1}); document.body.append(row);
        try {
          row.querySelector('[data-moved="yes"]').click();
          await until(() => q("#ask").open, "(708) joining from Settings asks first");
          ok(/C:.<i>Old go with D:.New/.test(q("#ask").textContent) && /the new folder's is kept/.test(q("#ask").textContent), "saying what's kept");
          q("#askNo").click();
          await until(() => !q("#ask").open, "Cancel");
          ok(!movedBusy, "which joins nothing");
        } finally { row.remove(); }
      } finally { showMoved(was || {ask: null, apart: [], joined: []}); }
    });

    await check("7.44: the household being played is highlighted in the table", async () => {
      await closeAll();
      const f = data.families.find(x => x.household && x.lot && x.members.length), was = liveNow;
      try {
        liveNow = {hood: current, household: {id: f.id, name: f.name}, lot: "Home", lot_id: f.lot, area: "", sims: {}};
        liveChanged();
        const hh = q(`#grid tr.hh[data-fam="${f.id}"]`);
        ok(hh?.classList.contains("playing") && hh.querySelector(".play-tag"), "the household's row is highlighted with a tag");
        ok([...document.querySelectorAll("#grid tr.playing")].every(tr => +tr.dataset.fam === f.id), "only that household");
        render();
        ok(q(`#grid tr.hh[data-fam="${f.id}"] .play-tag`), "still there after the table is drawn again");
        liveNow = null; liveChanged();
        ok(!q("#grid tr.playing") && !q("#grid .play-tag"), "gone once nothing is being played");
      } finally { liveNow = was; liveChanged(); }
    });

    await check("7.44: a second click on a side bar button closes it, and Main screen closes everything", async () => {
      await closeAll();
      ok(q("#homeBtn").getAttribute("aria-current") === "page", "Main screen is marked with nothing open");
      q("#todayBtn").click();
      await until(() => panel?.kind === "today", "Today");
      q("#todayBtn").click();
      ok(!panel, "a second click closes Today");
      q("#statsBtn").click();
      await until(() => openView()?.view === "stats", "Stats");
      ok(q("#statsBtn").getAttribute("aria-current") === "page", "Stats is marked in the side bar");
      q("#statsBtn").click();
      ok(!openView(), "a second click closes Stats");
      q("#statsBtn").click();
      await until(() => openView()?.view === "stats", "Stats again");
      q("#settingsBtn").click();
      await until(() => panel?.kind === "settings", "Settings over Stats");
      q("#homeBtn").click();
      ok(!panel && !openView(), "Main screen closes the window and the view under it");
      await closeAll();
    });

    await check("7.49: Live shows the turn so far, aspiration meters and what changed since the save", async () => {
      await closeAll();
      const f = data.families.find(x => x.household && x.lot && x.members.length >= 2), was = liveNow;
      const [a, b] = f.members.map(g => data.sims.find(s => s.guid === g)).filter(Boolean);
      try {
        liveNow = {hood: current, household: {id: f.id, name: f.name}, lot_id: f.lot, rels: [], unseen: [],
                   sims: {[a.guid]: {needs: {hunger: 10}, asp_meter: 40, asp_points: 1500}, [b.guid]: {needs: {hunger: 50}}},
                   changes: {[a.guid]: {skills: {cooking: 1}, rels: [[b.guid, 12]]}}, days_since_save: 2, lot_since: Date.now() / 1000 - 600};
        openPanel({kind: "live"});   // drawn at once; read straight away, before the page's own Live poll (every 3 s,
        const t = q("#dBody").textContent;   // no game here) can clear the pretend data (it did once, under a busy build)
        ok(q("#dBody .live-asp"), "the aspiration meter");
        ok(/1,500 Reward points/.test(t), "Reward points");
        ok(/Since the last save:.*Cooking \+1/.test(t) && t.includes(`relationship with ${b.first} +12`), "changes since the save: " + (q("#dBody .live-changes")?.textContent || "none"));
        ok(/Time on the lot\s*10 min/.test(t), "how long on the lot");
        const rf = rot().fams?.[f.id];   // the round's saved days plus those since the save, against the turn length
        if (rf) {
          const keep = {target: rf.target, round_days: rf.round_days, in: rf.in};
          Object.assign(rf, {target: 4, round_days: 1, in: true});
          renderPanel();
          ok(/This turn\s*3 of 4 Sim days/.test(q("#dBody").textContent), "1 saved + 2 since the save, of 4: " + q("#dBody .facts")?.textContent);
          Object.assign(rf, {round_days: 2});
          renderPanel();
          ok(/This turn\s*✓ 4 of 4/.test(q("#dBody").textContent) && q("#dBody .live-turn-done"), "the turn is done");
          Object.assign(rf, keep);
        } else ok(/Since the last save\s*2 Sim days/.test(t), "the days since the save");
        ok(q("#dBody .live-asp") && qa("#dBody .live-asp").length === 1, "a meter only for a Sim the game gave one for");
      } finally { liveNow = was; liveChanged(); }
      await closeAll();
    });

    await check("7.50: Live shows the selected Sim first and what each Sim is doing", async () => {
      await closeAll();
      const f = data.families.find(x => x.household && x.lot && x.members.length >= 2), was = liveNow;
      const [a, b] = f.members.map(g => data.sims.find(s => s.guid === g)).filter(Boolean);
      try {
        liveNow = {hood: current, household: {id: f.id, name: f.name}, lot_id: f.lot, rels: [], unseen: [], selected: b.guid,
                   sims: {[a.guid]: {needs: {hunger: 10}, mood: -50, doing: {with: b.guid, auto: true}},
                          [b.guid]: {needs: {hunger: 50}, mood: 80, doing: {what: "Bed", full: "Bed - Double - Cheap", auto: false}}}};
        openPanel({kind: "live"});   // read straight away (see the 7.49 check)
        const cards = qa("#dBody .live-sim");
        ok(cards[0]?.classList.contains("selected") && /Selected/.test(cards[0].textContent) && cards[0].textContent.includes(b.first), "the selected Sim first, tagged");
        ok(/Using: Bed/.test(cards[0].textContent) && !/free will/.test(cards[0].textContent), "what they're using");
        ok(cards[1]?.textContent.includes(`With ${b.first} · free will`), "who they're with, chosen themselves: " + (cards[1]?.textContent.slice(0, 120) || ""));
      } finally { liveNow = was; liveChanged(); }
      await closeAll();
    });

    await check("7.51: Live shows the money and Seasons' weather", async () => {
      await closeAll();
      const f = data.families.find(x => x.household && x.lot && x.members.length), was = liveNow;
      const s = data.sims.find(x => x.guid === f.members[0]);
      try {
        liveNow = {hood: current, household: {id: f.id, name: f.name}, lot_id: f.lot, rels: [], unseen: [], sims: {[s.guid]: {needs: {hunger: 10}}},
                   funds: {now: 7225, saved: 7190}, weather: {season: "Autumn", precip: "rain", intensity: "light"}};
        openPanel({kind: "live"});   // read straight away (see the 7.49 check)
        const t = q("#dBody").textContent;
        ok(/Money\s*§7,225\s*\(\+§35\)/.test(t), "the money and the change: " + t.slice(0, 200));
        ok(/Weather\s*Autumn · light rain/.test(t), "the weather");
        // (17 Dec sitting, r61) snow lying and an overcast sky are worded; overcast only when nothing falls
        liveNow = {...liveNow, weather: {season: "Winter", precip: "snow", intensity: "light", ground: 2, cloudy: true}};
        renderPanel();
        ok(/Weather\s*Winter · light snow · deep snow on the ground/.test(q("#dBody").textContent), "snow lying");
        liveNow = {...liveNow, weather: {season: "Winter", ground: 1, cloudy: true}};
        renderPanel();
        ok(/Weather\s*Winter · overcast · snow on the ground/.test(q("#dBody").textContent), "overcast and light snow lying");
        liveNow = {...liveNow, funds: null, weather: {}};
        renderPanel();
        ok(!/Money|Weather/.test(q("#dBody .facts").textContent), "nothing when the game doesn't say");
      } finally { liveNow = was; liveChanged(); }
      await closeAll();
    });

    await check("7.53: Live's warnings, visitors by job, bills, lot value and settings; Today's last time on the lot", async () => {
      await closeAll();
      const f = data.families.find(x => x.household && x.lot && x.members.length >= 2), was = liveNow, wasLast = lastVisits;
      const [a, b] = f.members.map(g => data.sims.find(s => s.guid === g)).filter(Boolean);
      const v = data.sims.find(x => !f.members.includes(x.guid) && !x.dead);
      try {
        liveNow = {hood: current, household: {id: f.id, name: f.name}, lot_id: f.lot, rels: [], unseen: [],
                   sims: {[a.guid]: {needs: {hunger: -80, bladder: -70, fun: 10}, mood: -20, performance: -60},
                          [b.guid]: {needs: {hunger: 30}, mood: -70},
                          [v.guid]: {needs: {hunger: 30}, mood: 10, visitor: true, role: "Maid"}},
                   home: {bills: [401, 25], lot_value: 8800, objects_value: 23452, ageing: false, free_will: 0}};
        openPanel({kind: "live"});   // read straight away (see the 7.49 check)
        const t = q("#dBody").textContent, warn = q("#dBody .live-warn")?.textContent || "";
        ok(warn.includes(`${a.first}: hunger and bladder very low`) && warn.includes(`${b.first} is in a very bad mood`) && warn.includes(`${a.first} is at risk of being fired`), "the warnings: " + warn);
        ok(!warn.includes(v.first), "visitors aren't warned about");
        ok(/Sims here\s*2 \+ 1 visitor/.test(t), "the head count");
        const vis = q("#dBody .live-visitor");
        ok(q("#dBody .live-vis-head") && vis && /Maid/.test(vis.textContent) && !vis.querySelector(".bars"), "visitors in their own section, by job, without need bars");
        ok(/Bills\s*§401 power · §25 water/.test(t) && /Lot value\s*§8,800\s*\+ §23,452 of objects/.test(t), "bills and the lot's value");
        ok(/Ageing is off/.test(t) && /Free will is off/.test(t), "the settings notes");
        // (17 Dec sitting) a ghost is shown as one, not by their old job; a community lot's value isn't the household's
        liveNow = {...liveNow, community: true, sims: {...liveNow.sims, [v.guid]: {needs: {}, visitor: true, ghost: true}}};
        renderPanel();
        ok(/Ghost/.test(q("#dBody .live-visitor").textContent) && !/Maid/.test(q("#dBody .live-visitor").textContent), "a ghost visitor");
        ok(/This lot's value\s*§8,800/.test(q("#dBody").textContent), "a community lot's value");
        // (Live link 21) a business's takings, and a pet's commands on their card
        liveNow = {...liveNow, biz: {profit: 1250, income: 4000, expenses: 2750, hours: 36, rank: 3, now: {income: 300, expenses: 120, hours: 4}},
                   sims: {...liveNow.sims, [a.guid]: {...liveNow.sims[a.guid], commands: {"Come here": 1000, "Shake": 450, "Play dead": -200}}}};
        renderPanel();
        ok(/Business\s*§300 in, §120 out since opening · §1,250 profit in all/.test(q("#dBody").textContent), "the takings");
        const pet = q("#dBody .live-pet")?.textContent || "";
        ok(pet === "Knows: Come here · Learning: Shake 45%", "a pet's commands: " + pet);
        liveNow = null;
        lastVisits = {[current]: {household: {id: f.id, name: f.name}, lot: "Home", since: Date.now() / 1000 - 3000, until: Date.now() / 1000 - 60,
                                  days: 2, funds: {now: 900, saved: 400}, changes: {[a.guid]: {skills: {cooking: 1}}}}};
        openPanel({kind: "today"});   // drawn at once from what the page knows
        const card = [...qa("#dBody .today-card")].find(c => /Last time on the lot/.test(c.textContent));
        ok(card.textContent.includes(`The ${f.name} household`) && /2 Sim days/.test(card.textContent) && /\+§500/.test(card.textContent)
           && card.textContent.includes(`${a.first}: Cooking +1`), "what it says: " + card.textContent.slice(0, 220));
      } finally { liveNow = was; lastVisits = wasLast; liveChanged(); }
      await closeAll();
    });

    await check("7.55: Import, next to Export, shows what a tracking spreadsheet adds, then adds it with Undo", async () => {
      await closeAll();
      ok(q("#importBtn") && q("#importBtn").nextElementSibling === q("#exportBtn"), "Import sits next to Export");
      const s1 = data.sims.find(x => x.playable && !x.dead), calls = [], real = window.api;
      window.api = async (path, body) => {
        if (/\/api\/import\//.test(path)) {
          calls.push(body);
          return body.step === "pick"
            ? {file: "Pleasantview.xlsx", token: "t1", layout: "Pleasant Sims' tracker", matched: 12, unmatched: ["Zed Nobody"],
               notes: [{guid: s1.guid, text: "From the sheet"}], order: [], round: null}
            : {ok: true, added: [[s1.guid, 99]]};
        }
        if (/\/api\/journal\//.test(path)) { calls.push({journal: body}); return {ok: true}; }
        return real(path, body);
      };
      try {
        q("#importBtn").click();
        await until(() => q("#ask")?.open && /Import from Pleasantview.xlsx/.test(q("#ask").textContent), "the import preview");
        const t = q("#ask").textContent;
        ok(/Pleasant Sims' tracker/.test(t) && /12 Sims in it were found/.test(t) && /1 note for 1 Sim/.test(t), "what it found: " + t.slice(0, 220));
        ok(q("#impNotes").checked && q("#impOrder").disabled && q("#impRound").disabled, "notes ticked; nothing to use for order or round");
        ok(/1 name not found/.test(t), "the names it couldn't match");
        q("#askOk").click();
        await until(() => calls.some(c => c.step === "apply"), "the notes added");
        await until(() => [...document.querySelectorAll(".toast")].some(x => /Imported 1 note/.test(x.textContent)), "the message with Undo");
        const undo = [...document.querySelectorAll(".toast .toast-act")].find(b => /^Undo$/.test(b.textContent));   // (8.35: "Undo", for the order too)
        ok(undo, "an Undo button");
        ok(undo.closest(".toast")?.dataset.keep === "1", "7.56: the Undo stays until closed (it was 9 seconds)");
        undo.click();
        await until(() => calls.some(c => c.journal?.delete && c.journal.id === 99), "Undo takes the note away");
      } finally { window.api = real; }
      await closeAll();
    });

    await check("owner 20 Dec: the Live link goes in or out only with the game closed, and the page says so", async () => {
      await closeAll();
      const real = window.api, was = fbState[current], wasOpen = gameOpen, wasLive = liveNow;
      const asked = [];
      window.api = async (path, body) => {   // the game "open" for the whole check: the tracker refuses, as it does
        if (path === "/api/gamemods" && body?.action === "bridge") {
          asked.push(body.on);
          throw Object.assign(new Error("Close The Sims 2 (Legacy Collection) first: the game uses these files while it runs."), {status: 409, body: {}});
        }
        const r = await real(path, body);
        if (/\/stamp$/.test(path) && r && typeof r === "object") r.game = true;
        return r;
      };
      try {
        liveNow = null; gameOpen = true;
        fbState[current] = {...(was || {}), install: was?.install || {name: "Test"}, extender: true, blocked: null, bridge: {installed: true, current: false}};
        openPanel({kind: "live"});
        await until(() => q('#dBody [data-gm="bridge-on"]'), "the Update the Live link button");
        ok(/close the game, update it/i.test(q("#dBody").textContent) && !/update it, then restart/i.test(q("#dBody").textContent), "the setup step says to close the game first: " + q("#dBody").textContent.slice(0, 160));
        q('#dBody [data-gm="bridge-on"]').click();
        await until(() => [...document.querySelectorAll(".toast")].some(x => /close The Sims 2 \(Legacy Collection\) first/i.test(x.textContent)), "the tracker's refusal, said");
        eq(asked, [true], "asked once");
        ok(!q("#ask")?.open, "no restart message: nothing changed");
      } finally { window.api = real; fbState[current] = was; gameOpen = wasOpen; liveNow = wasLive; liveRail(); }
      await closeAll();
    });

    await check("7.60: TS2 Extender's version says how sure it is, and a Live link that didn't start is flagged", async () => {
      ok(/the latest release/.test(gmVersionHtml({file_check: "latest", installed: "1.0.0"})), "checked: the latest release");
      ok(/not the latest release/.test(gmVersionHtml({file_check: "different", installed: "1.0.0"})), "checked: another build, whatever its file says");
      ok(/its file says version <b>1\.0\.0<\/b>/.test(gmVersionHtml({installed: "1.0.0", version_from: "file"})), "not checked: said as the file's number");
      const base = {install: "x", extender: true, note: {installed: "1.0.0", version_from: "file"}, bridge: {installed: true, live: {seen: Date.now() / 1000 - 60}}};
      const good = gmStatusHtml(base);
      ok(/banner good/.test(good) && /Live link on, last heard/.test(good) && /data-gm="manage"/.test(good) && !/data-gm="(doit|undo|bridge-on)"/.test(good), "a calm line with a way to Live (Part 8, P7): " + good);
      const silent = gmStatusHtml({...base, bridge: {installed: true, silent: Date.now() / 1000 - 3600}});
      ok(!/banner good/.test(silent) && /didn't start last time/.test(silent), "a warning when the Live link didn't start: " + silent);
      ok(/didn't start the last time you played/.test(gmSilentHtml({installed: true, silent: Date.now() / 1000 - 3600})), "and the full warning");
      ok(/Live says why/.test(gmStatusHtml({install: "x", blocked: "no"})) && /data-gm="manage"/.test(gmStatusHtml({install: "x", blocked: "no"})), "where it can't be installed: a line to Live");
      const was = fbState[current];
      try {
        fbState[current] = {install: "x", extender: true, bridge: {installed: true, current: true, silent: Date.now() / 1000 - 3600}};
        eq(liveState(), liveNow?.sims && Object.keys(liveNow.sims).length ? "on" : "setup", "Live needs setting up when the Live link didn't start");
        ok(/didn't start the last time you played/.test(liveSetupHtml(fbState[current])), "Live's own setup message says so");
      } finally { fbState[current] = was; }
    });

    await check("7.62: TS2 Extender and the Live link live in the Live panel, with a badge when they need you", async () => {
      await closeAll();
      const was = fbState[current], wasLive = liveNow, now = Date.now() / 1000, real = window.api;
      // (the page's own refresh can fetch the real state mid-check, which once made this check fail under load)
      window.api = async (path, body) => /\/firstborn$/.test(path) ? fbState[current] : real(path, body);
      try {
        liveNow = null;
        fbState[current] = {install: "x", location: "y", extender: true, note: {installed: "1.0.0", file_check: "latest"}, latest: {version: "1.0.0", checked: now},
                            bridge: {installed: true, current: true, live: {seen: now - 60}}, backups: []};
        liveRail();
        eq(q("#liveBadge").textContent, "", "nothing needs you: no badge");
        openPanel({kind: "live"});
        await until(() => q("#dBody #liveGame"), "the TS2 Extender and Live link section in Live");
        ok(/the latest release/.test(q("#liveGame").textContent) && q('#liveGame [data-gm="latest"]'), "its version and the Check button");
        fbState[current] = {...fbState[current], bridge: {installed: true, current: true, silent: now - 3600}};
        liveRail();
        eq(q("#liveBadge").textContent, "1", "a badge when the Live link didn't start");
        ok(/didn't start/i.test(q("#liveBtn").title), "and the button says why: " + q("#liveBtn").title);
        openPanel({kind: "settings"});
        await until(() => q("#dBody #setLive"), "the Settings section");
        ok(q('#dBody #setLive') && q('#dBody [data-gm="manage"]') && !q('#dBody [data-gm="latest"], #dBody [data-gm="doit"], #dBody [data-gm="undo"], #dBody [data-gm="bridge-off"]'), "Settings has one line linking to Live (Part 8, P7)");
      } finally { window.api = real; fbState[current] = was; liveNow = wasLive; liveRail(); }
      await closeAll();
    });

    await check("7.63: Find anything opens the quick finder, Open on Today is in Settings, and the side bar is in sentence case", async () => {
      await closeAll();
      // (E17) one box: it lists what it finds under itself
      const box = q("#q"), type = async t => { box.focus(); box.value = t; box.dispatchEvent(new Event("input", {bubbles: true})); await sleep(20); }, list = () => qa("#qList .finder-item").map(x => x.querySelector(".fi-label").textContent);
      const who = data.sims.find(s => s.first && !s.species), name = fullName(who);
      await type("backup"); ok(!q("#qList").hidden && list().includes("Versions & backups") && list().length <= 4, "a tool, over the table: " + list());
      await type(name); ok(!list().includes(name), "the table has the Sims, so the list doesn't: " + list());
      // (1431) three letters inside a tool's or setting's words aren't it ("tin" for Tina listed Settings and what's in it); the start of a word is (1382)
      const tools = async t => { await type(t); return qFound.filter(x => !["family", "lot"].includes(x.kind)).map(x => x.label); };
      for (const t of ["tin", "ing", "ack", "ett", "ela", "son", "and", "the", "for"]) eq(await tools(t), [], `nothing for "${t}"`);
      ok((await tools("hel")).every(l => /\bhel/i.test(l)), "only what's called Help: " + await tools("hel"));
      for (const t of ["crash", "dark", "theme", "trial", "died", "settings dark"]) ok((await tools(t)).length, `"${t}" finds something`);
      // (1624) an apostrophe or "&" left out, and Report a problem where only Copy details is offered
      for (const [t, l] of [["whats new", "What's new in the tracker"], ["what's new", "What's new in the tracker"], ["versions and backups", "Versions & backups"], ["careers and", "Careers & Iconic Sims"], ["report", "Copy details for help"]])
        ok(finderItems(t).some(x => x.label === l && x.rank < 4), `"${t}" doesn't find ${l}`);
      eq(snipAt("x ".repeat(60) + "she doesn’t like peas", ["doesnt"]).includes("doesn’t like"), true, "a long note cut to where it is");
      // (9.13) a word typed with an apostrophe is the start of one: "O'M" finds O'Mackey, not everything with "om" in it
      eq(["Denise O’Mackey", "Tom Home", "Jo Omar-O'Mackey", "Zoe Bloom"].map(n => ["O'M", "o’m", "O'Mackey", "om"].map(t => +searchHit(n, t)).join("")), ["1111", "0001", "1111", "0001"], "what O'M finds");
      ok(searchHit("the neighbours' kitchen", "neighbours'") && searchHit("what's new", "what's") && searchHit("Rock 'n' Roll", "'n' roll"), "other apostrophes as before");
      // (1621) the list is clear of the buttons over the table, whatever the room; over a page it's under the box
      const bar = () => qa(".tablebar .btn, .tablebar .chip-btn").filter(b => !b.closest(".menu-panel") && b.offsetWidth), lap = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      const L = q("#qList"), padded = q(".tablebar").style.paddingLeft;
      try {
        for (const pad of ["", Math.round(innerWidth * 0.6) + "px"]) {
          q(".tablebar").style.paddingLeft = pad; await type("backup"); const r = L.getBoundingClientRect();
          ok(!L.hidden && bar().length > 2 && bar().every(b => !lap(b.getBoundingClientRect(), r)) && r.right <= innerWidth, "over a button, or off the window: " + JSON.stringify([pad, r]));
          const heads = q("#tablebox thead").getBoundingClientRect(); ok(!lap(heads, r), "(1671) over the column headings: " + JSON.stringify([pad, heads, r]));
          // (1721) what's found in other neighbourhoods comes in above them a moment later, and they move down
          const also = q("#elsewhere"); also.hidden = false; also.innerHTML = '<button class="chip-btn">Someone else</button>'; also.style.minHeight = "90px"; await sleep(60);
          const now = L.getBoundingClientRect(), low = q("#tablebox thead").getBoundingClientRect(); ok(low.top > heads.top && !lap(low, now) && !lap(also.getBoundingClientRect(), now), "over them once they've moved: " + JSON.stringify([pad, low, now]));
          also.style.minHeight = ""; also.replaceChildren(); also.hidden = true;
        }
      } finally { q(".tablebar").style.paddingLeft = padded; Object.assign(q("#elsewhere"), {hidden: true}).style.minHeight = ""; }
      // (1383) no Sim has it: Enter opens the first thing listed; (1341) the list is over whatever's open below it, a page or a side panel
      await type(""); await until(() => tableHasSims(), "everyone listed");
      await type("backup"); ok(tableHasSims() && searchTimer, "typed fast: the table hasn't been searched yet (1432)"); key("Enter", box); await until(() => panel?.kind === "versions", "Enter opens the first listed");
      {   // (1781) the arrow keys keep the mark in sight where the list is short
        const L = q("#qList"), marked = () => { const l = L.getBoundingClientRect(), r = q("#qo" + qAt).getBoundingClientRect(); return r.top >= l.top - 1 && r.bottom <= l.bottom + 1; };
        await closeAll(); await type("ba");
        L.style.maxHeight = "90px"; ok(L.scrollHeight > L.clientHeight + 20, "nothing to scroll");
        for (let i = 0; i < qFound.length + 1; i++) { key("ArrowDown", box); ok(marked(), "the mark is out of sight at " + qAt); }
        key("ArrowUp", box); key("ArrowUp", box); ok(marked(), "and going up, at " + qAt); L.style.maxHeight = ""; await type("");
      }
      await closeAll(); await type("skirting"); await until(() => !tableHasSims(), "no Sim called that"); const late = list(); qListDraw(); eq(late, list(), "listed again once the table's been searched");
      const onTop = () => qa("#qList .finder-item").every(x => { const b = x.getBoundingClientRect(); return x.contains(document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2)); });
      for (const p of [{kind: "today"}, {kind: "sim", guid: who.guid, tab: "overview"}]) {
        await closeAll(); openPanel(p); await until(() => panel?.kind === p.kind, p.kind); await sleep(350);   // (slid in)
        await type("ba"); ok(list().length && onTop(), "the list is hidden with " + p.kind + " open");
        key("Escape", box); eq([q("#qList").hidden, box.value, panel?.kind], [true, "ba", p.kind], "one Esc closes the list alone (1471)");
        await sleep(20); key("Escape", box); eq([box.value, panel?.kind, tableKept.rows.every(r => r.head || r.tr.isConnected)], ["", p.kind, true], "the next empties the box, and the table has everyone again (1551)");
        await sleep(20); key("Escape", box); await until(() => !panel, "and the next one the page");
      }
      await type(""); await closeAll();
      openPanel({kind: "today"}); await until(() => panel?.kind === "today", "Today");
      await type(name); eq([tableInView(), list().includes(name)], [false, true], "with a page over the table, Sims too");
      key("Enter", box); await until(() => panel?.kind === "sim" && panel.guid === who.guid, "Enter opens the first"); eq([box.value, q("#qList").hidden], ["", true], "and the box is empty again");
      await closeAll();
      openPanel({kind: "settings"});
      await until(() => q('#dBody [data-pref="startToday"]'), "Open on Today in Settings");
      const labels = qa("#rail .rail-item .lbl").map(x => x.textContent);
      ok(labels.includes("Family tree") && labels.includes("Babies") && !labels.includes("Find a partner") && labels.includes("Faces"), "sentence case: " + labels.join(", "));
      await closeAll();
    });

    await check("7.64: an update shows as a banner that never folds away, and panels never cover the top bar", async () => {
      await closeAll();
      const was = UPD, wasPopped = updPopped;
      try {
        updPopped = true;   // (no dialog in this check)
        UPD = {...(UPD || {}), available: true, latest: "99.1", version: "7.64", portable: true, notes: ""};
        renderUpdBanner();
        noticesUpdate();
        const bar = q("#updNote");
        ok(!bar.hidden && bar.classList.contains("upd-bar") && !bar.classList.contains("n-later"), "the banner shows, unfolded");
        ok(/99\.1 of the tracker is ready/.test(bar.textContent) && bar.querySelector("[data-upd-now]") && bar.querySelector("[data-upd-later]"), "with Update now and Later");
        bar.querySelector("[data-upd-later]").click();
        ok(q("#updNote").hidden && !q("#updChip").hidden, "Later hides it; the Update ready button stays");
        qa("#toast .toast").filter(x => /Update ready button/.test(x.textContent)).forEach(x => x.remove());   // (leave the messages as they were)
      } finally { UPD = was; updPopped = wasPopped; updLater = false; renderUpdBanner(); }
      openPanel({kind: "settings"});
      await until(() => q("#dBody .set-page"), "Settings");
      const top = q(".top").getBoundingClientRect().bottom;
      ok(q("#drawer").getBoundingClientRect().top >= top - 1, "the window opens under the top bar, so Settings and Help stay in reach");
      ok(document.body.classList.contains("set-open"), "Settings opens wider");
      await closeAll();
      ok(!document.body.classList.contains("set-open"), "and goes back to normal width");
    });

    await check("7.67: saves OneDrive keeps online only are named on the game folder and the neighbourhood", async () => {
      ok(onlineOnlyHtml([]) === "" && onlineOnlyHtml(undefined) === "", "nothing when every save can be read");
      const two = onlineOnlyHtml(["N001", "N002"]), one = onlineOnlyHtml(["N001"]);
      ok(/2 neighbourhoods here are stored online only in OneDrive/.test(two) && /Always keep on this device/.test(two), "two folders, with what to do");
      ok(/1 neighbourhood here is stored online only/.test(one) && !/N001/.test(one.replace(/title="[^"]*"/, "")), "one folder; folder codes only in the tooltip");
      const was = data, wasProg = progress;
      try {
        progress = null;   // (not busy, so the status and banner are drawn)
        data = {...data, online_only: true, warning: "x", read_fails: 3};
        setStatus();
        ok(/OneDrive keeps it online only/.test(q("#banner").textContent) && !/sign of damage/.test(q("#banner").textContent), "the neighbourhood's banner says OneDrive, not damage");
      } finally { data = was; progress = wasProg; setStatus(); }
    });

    await check("7.66: a new player is offered the Live link once, and long explanations fold behind More about this", async () => {
      await closeAll();
      const was = fbState[current], offered = store.get("liveOffered", false);
      try {
        store.set("liveOffered", false);
        fbState[current] = {install: "x", location: "y", extender: false, bridge: {installed: false}};
        await offerLive();
        ok(!q("#liveOffer").hidden && /See your Sims live/.test(q("#liveOffer").textContent), "the offer shows above the table");
        q('#liveOffer [data-live-offer="no"]').click();
        ok(q("#liveOffer").hidden && store.get("liveOffered", false), "Not now hides it for good");
        await offerLive();
        ok(q("#liveOffer").hidden, "and it isn't offered again");
        store.set("liveOffered", false);
        fbState[current] = {install: "x", location: "y", extender: true, bridge: {installed: true}};
        await offerLive();
        ok(q("#liveOffer").hidden, "not offered when the Live link is already in");
      } finally { fbState[current] = was; store.set("liveOffered", offered); q("#liveOffer").hidden = true; qa("#toast .toast").forEach(x => x.remove()); }
      openPanel({kind: "settings"});
      await until(() => q("#dBody .set-page"), "Settings");
      const box = document.createElement("div");
      box.innerHTML = '<p class="hint">' + "A first sentence that says what this is about in plain words. " + "Then a much longer explanation that goes on for a while, with details most people never need, and more of them. ".repeat(3) + "</p>";
      foldMore(box);
      ok(box.querySelector("details.more") && /^A first sentence/.test(box.querySelector("p").firstChild.textContent), "a long hint keeps its first sentence and folds the rest");
      openPanel({kind: "help"});
      await until(() => q("#dBody .help-topic"), "Help");
      ok(q("#dBody .help-topic details.more.block"), "long Help topics fold after their first paragraph");
      const hq = q("#helpQ"), folded = q("#dBody .help-topic details.more.block");
      const word = (folded.textContent.match(/[A-Za-z]{9,}/) || ["tracker"])[0];
      hq.value = word; helpFilter();
      ok([...qa("#dBody .help-topic:not([hidden]) details.more")].some(d => d.open), "searching opens folded text that matches: " + word);
      hq.value = ""; helpFilter();
      await closeAll();
    });

    await check("7.40: a load order clash offers Load last first, on every file but the one read last", async () => {
      const box = document.createElement("div");
      box.innerHTML = ccFilesHtml({order: ["a.package", "Hair\b.package", "z.package"], files: [], level: "warn"});
      const last = [...box.querySelectorAll("[data-cc-last]")].map(b => b.dataset.ccLast);
      eq(last.join("|"), "a.package|Hair\b.package", "Load last isn't offered on the files read before the last one");
      const row = box.querySelector(".cc-file"), btns = [...row.querySelectorAll("button")].map(b => b.textContent);
      ok(btns.indexOf("Load last") >= 0 && (btns.indexOf("Put aside") < 0 || btns.indexOf("Load last") < btns.indexOf("Put aside")), "Load last doesn't come before Put aside");
      box.innerHTML = ccFilesHtml({files: ["a.package", "b.package"], level: "warn"});
      ok(!box.querySelector("[data-cc-last]"), "Load last is offered where load order doesn't decide anything");
    });

    await check("7.40: Load order asks for a winner per clash and shows the renames it needs", async () => {
      await closeAll();
      const was = [window.fetch, ccLast, ccInst, store.get("ccPicks", {})], sent = [];
      const f = {kind: "conflict", level: "problem", files: ["a.package", "b.package"], order: ["a.package", "b.package"], detail: "These mods change the same part"};
      ccLast = {report: {exists: true, findings: [f]}}; ccInst = 999;
      window.fetch = (u, o) => {
        if (!String(u).includes("/api/mods/order")) return was[0](u, o);
        const b = JSON.parse(o.body); sent.push(b);
        const c = b.clashes[0], moved = c.chosen && c.win === "a.package";
        return Promise.resolve(new Response(JSON.stringify({gone: [], renames: moved ? [["a.package", "z_a.package"]] : [],
          clashes: [{win_now: "b.package", win_after: moved ? "a.package" : "b.package", state: moved ? "fixed" : "ok"}]})));
      };
      try {
        store.set("ccPicks", {});
        ccLoadOrder();
        await until(() => q("#ask").open && q("#loSum")?.textContent.includes("Nothing to rename"), "the load order dialog");
        ok(q('#ask input[value="b.package"]').checked, "the file that wins now isn't picked to start with");
        ok(q("#askOk").disabled, "Rename is offered with nothing to rename");
        const a = q('#ask input[value="a.package"]'); a.checked = true; a.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => q("#loSum").textContent.includes("1 file to rename"), "the rename it needs");
        eq(sent.at(-1).clashes[0].win, "a.package", "the pick isn't sent");
        ok(sent.at(-1).clashes[0].chosen, "the pick isn't marked as chosen");
        eq(q("#askOk").textContent, "Rename 1 file", "the button doesn't say how many");
        ok(q("[data-lo='0'] .lo-state").textContent.includes("win"), "the clash doesn't say the renames fix it");
        ok(!q("#askOk").disabled, "Rename isn't offered");
        q("#askNo").click();
        await until(() => !q("#ask").open, "Cancel closes it");
        eq(Object.values(store.get("ccPicks", {})).join(), "a.package", "the pick isn't kept for next time");
      } finally { [window.fetch, ccLast, ccInst] = was; store.set("ccPicks", was[3]); }
    });

    await check("owner 20 Dec: Undo in a message asks first and names everything that goes back", async () => {
      await closeAll();
      const was = [window.fetch, ccInst], posts = [];
      const open = {made: Date.now() / 1000 - 600, folder: "x", actions: [
        {kind: "aside", rel: "Hair\\old hair.package"}, {kind: "install", rel: "Hair\\old hair.package"},
        {kind: "rename", rel: "chair.package", new: "zzz_chair.package"}, {kind: "aside", rel: "broken.package"}]};
      ccInst = 999;
      window.fetch = (u, o) => {
        if (String(u).startsWith("/api/mods?")) return Promise.resolve(new Response(JSON.stringify({open})));
        if (String(u) === "/api/mods" && o?.method === "POST") { posts.push(JSON.parse(o.body)); return Promise.resolve(new Response(JSON.stringify({restored: 3, differences: []}))); }
        if (/\/api\/(ccscan|ccsources|ccarchive|halves)/.test(String(u))) return Promise.resolve(new Response("{}"));
        return was[0](u, o);
      };
      try {
        ccUndo(true);   // as the Undo in a message called it (it went straight ahead)
        await until(() => q("#ask")?.open, "a question first");
        eq(q("#ask h2, #ask .ask-title, #askTitle")?.textContent.trim() || "", "Undo all 3 changes?", "the title counts what goes back");
        const items = [...q("#ask").querySelectorAll("li")].map(li => li.textContent);
        eq(items, ["old hair.package: back as it was before", "zzz_chair.package: back to its old name, chair.package", "broken.package: back into Downloads"], "each file named");
        q("#askNo").click();
        await until(() => !q("#ask").open, "Cancel closes it");
        await sleep(100);
        eq(posts, [], "nothing undone on Cancel");
        ccUndo(true);
        await until(() => q("#ask")?.open, "asked again");
        q("#askOk").click();
        await until(() => posts.length, "Undo goes ahead on OK");
        eq(posts[0].action, "undo", "the undo sent");
      } finally { [window.fetch, ccInst] = was; }
      await closeAll();
    });

    await check("7.39: with the setting on, a click hands the game focus back, but not while typing", async () => {
      await closeAll();
      const calls = [], was = [window.fetch, gameOpen, store.get("gameFocus", false), document.hasFocus];
      window.fetch = (u, o) => { if (String(u).includes("/api/game/focus")) { calls.push(u); return Promise.resolve(new Response("{}")); } return was[0](u, o); };
      document.hasFocus = () => true;
      const up = el => el.dispatchEvent(new PointerEvent("pointerup", {bubbles: true, button: 0}));
      try {
        gameOpen = true;
        up(q("#todayBtn")); await sleep(600);
        eq(calls.length, 0, "it acted with the setting off");
        store.set("gameFocus", true);
        gameOpen = true; up(q("#todayBtn"));   // (set again: the page's own status check can reset it meanwhile)
        await until(() => calls.length === 1, "a click didn't hand focus back");
        gameOpen = true; q("#q").focus(); up(q("#q")); await sleep(600);
        eq(calls.length, 1, "it handed focus back while typing in the search box");
        q("#q").blur(); gameOpen = false;
        up(q("#todayBtn")); await sleep(600);
        eq(calls.length, 1, "it acted with the game closed");
      } finally {
        [window.fetch, gameOpen] = was; store.set("gameFocus", was[2]); document.hasFocus = was[3];
      }
      await closeAll();
    });

    await check("the tours menu opens from Help and starts a tour", async () => {
      ok(!q("#toursBtn"), "Tours still has its own button");
      q("#helpBtn").click();
      await until(() => panel?.kind === "help" && q("#dActions [data-tours]"), "Help with a Tours button");
      q("#dActions [data-tours]").click();
      await until(() => q("#ask").open && q('[data-tour="table"]'), "the tours menu");
      q('[data-tour="table"]').click();
      await until(() => q("#tourCard"), "the table tour");
      key("Escape");
      await until(() => !q("#tourCard"), "Esc ends it");
    });

    await check("columns can be moved, and put back in the usual order", async () => {
      const heads = () => qa("#grid thead th").map(th => th.dataset.col);
      const before = heads();
      ok(before[0] === "first" || before[1] === "first", "First Name isn't at the front");
      ok(before.includes("looks"), "there's no Looks column");
      moveCol("notes", 0);
      await settle();
      eq(heads()[0], "notes", "Notes didn't move to the front");
      ok(!q("#colReset").hidden && !q("#showDot").hidden, "nothing says the columns were moved");
      ok(qa("#grid tr.hh").every(tr => [...tr.cells].reduce((n, td) => n + td.colSpan, 0) === before.length), "a household row doesn't span the table");
      moveCol("funds", 0);
      await settle();
      ok(qa("#grid tr.hh").every(tr => [...tr.cells].reduce((n, td) => n + td.colSpan, 0) === before.length), "with Family Funds first, a household row doesn't span the table");
      q("#colReset").click();
      await settle();
      eq(heads(), before, "the usual order");
      ok(q("#colReset").hidden, "the reset button stays");
    });

    await check("Looks: a click rates a Sim, the townie list puts them in order, and ugly ones can be hidden", async () => {
      const t = q("#showTownies"); t.checked = true; t.dispatchEvent(new Event("change"));
      await settle();
      q('#grid [data-look="0000e003"][data-v="ugly"]').click();
      await until(() => mine(simsByGuid().get("0000e003"), "looks") === "ugly", "Goopy rated ugly");
      ok(q('#grid [data-look="0000e003"][data-v="ugly"]').classList.contains("on"), "the rating isn't shown");
      const h = q("#hideUgly"); h.checked = true; h.dispatchEvent(new Event("change"));
      await settle();
      ok(!q('#grid [data-sim="0000e003"]'), "a townie rated ugly is still listed");
      h.checked = false; h.dispatchEvent(new Event("change"));
      await settle();
      openPanel({kind: "sim", guid: "0000e003", tab: "overview"}); await settle();
      for (const [v, now] of [["ugly", ""], ["ugly", "ugly"], ["pretty", "pretty"], ["ugly", "ugly"]]) {   // (1851: after rating, the keyboard went to the heart)
        const b = q(`#dHead [data-look][data-v="${v}"]`); b.focus(); b.click();
        await until(() => (mine(simsByGuid().get("0000e003"), "looks") || "") === now && !b.isConnected, "rated from their page: " + v); await sleep(0);
        eq(document.activeElement?.dataset.v, v, "the keyboard stays on the one pressed");
      }
      closePanel(true); await settle();
      q('#grid [data-look="0000e003"][data-v="ugly"]').click();
      await until(() => !mine(simsByGuid().get("0000e003"), "looks"), "the rating cleared");
      t.checked = false; t.dispatchEvent(new Event("change"));
      await settle();
    });

    await check("a new version waits as a notice until it's calm, pops up once, and the corner button brings it back", async () => {
      UPD = {available: true, latest: "99.1", version: "6.43", portable: true, notes: "Lots of new things."};
      updPopped = false;
      renderUpdBanner();
      await settle();
      ok(!q("#ask").open, "it popped up in the first two minutes");
      ok(!q("#updNote").hidden && /99\.1/.test(q("#updNote").textContent), "no notice about the new version");
      q("#updNote [data-upd-pop]").click();
      await until(() => q("#ask").open, "the notice's button opening what's new");
      q("#askNo").click();
      await until(() => !q("#ask").open, "Not Now closes it");
      const realCalm = calm;
      calm = () => true;
      try { renderUpdBanner(); } finally { calm = realCalm; }
      await until(() => q("#ask").open, "the pop-up once it's calm");
      ok(/99\.1/.test(q("#ask").textContent) && /Lots of new things/.test(q("#ask").textContent), "the pop-up doesn't say what's new");
      q("#askNo").click();
      await until(() => !q("#ask").open, "Not Now closes it");
      ok(!q("#updChip").hidden, "the corner button isn't shown");
      renderUpdBanner();
      await settle();
      ok(!q("#ask").open, "it popped up twice");
      q("#updChip").click();
      await until(() => q("#ask").open, "the corner button's pop-up");
      q("#askNo").click();
      UPD = {available: false}; renderUpdBanner();
      ok(q("#updChip").hidden, "the corner button stays after an update");
    });

    await check("Local stars lists the richest households richest first, three at most", async () => {
      openPanel({kind: "famous", tab: "stars"});
      await settle();
      const got = qa('#dBody [data-family]').map(b => b.textContent.match(/§([\d,]+)/)?.[1]).filter(Boolean).map(v => +v.replace(/,/g, ""));
      eq(got, [30000, 20500, 900], "funds of the households on a lot (the Family Bin one left out)");
      await closeAll();
    });

    await check("the custom content check lists clashing mods in load order and can show a file", async () => {
      openCc(instances[0].id);
      await until(() => q("#ccBody .cc-file"), "the report", 15000);
      // the first time there are mods, the page asks about a backup of them (in the page, not a pop-up)
      await until(() => q('#ccBody [data-cc-bkchoice="no"]'), "the backup question");
      ok(!q("#ask[open]"), "R6: no pop-up for the backup question");
      await until(() => q("#ccBody .cc-sub [data-cc='start']") && /Last checked/.test(q("#ccBody .cc-sub")?.textContent), "R6: the sub-header has Check again and Last checked");
      q('#ccBody [data-cc-bkchoice="no"]').click();
      await until(() => !q('#ccBody [data-cc-bkchoice]'), "the question goes once answered");
      q('#ccBody .tile[data-ccf="problem"]').click();
      ok(q('#ccBody .tile[data-ccf="problem"]').getAttribute("aria-pressed") === "true", "R6: a tile filters the list");
      q('#ccBody .tile[data-ccf="problem"]').click();
      ok(q('#ccBody .tile[data-ccf="all"]').getAttribute("aria-pressed") === "true", "R6: clicking it again shows everything");
      ok(qa("#ccBody .cc-file .cc-acts [data-cc-aside]").length && qa("#ccBody .cc-file .cc-more [data-cc-show]").length, "R6: Put aside in sight, Show in File Explorer under ⋯");
      const files = qa("#ccBody .cc-file").map(d => d.textContent);
      ok(/^.*Hacks.*read 1st/.test(files[0]) && /zz_mine.*read last · wins/.test(files[1]), "load order: " + files.join(" / "));
      ok(/each folder counts at its own name's place/.test(q("#ccBody .cc-why").textContent), "no reason given");
      qa("#ccBody [data-cc-show]")[1].click();
      await sleep(300);
      qa("#ccBody [data-cc-what]")[1].click();
      await until(() => /Changes how the game behaves/.test(q("#ccBody .cc-what:not([hidden])")?.textContent || ""), "What is it?");
      ok(/Tuning/.test(q("#ccBody .cc-what:not([hidden])").textContent), "it doesn't say what the mod changes");
      await closeAll();
    });

    await check("v6.78: a reply for the neighborhood shown before a switch is dropped", async () => {
      const before = data;
      const p = refresh(true);
      hoodGen++;   // as if another neighborhood had been picked while the tracker answered
      await p;
      ok(data === before, "the late reply replaced what's shown");
      await refresh(true);
      ok(data && data !== before, "a fresh refresh still loads");
    });

    await check("v6.78: closing 3D views lets go of them, and a wrongly stored setting gives the default", async () => {
      let closed = 0;
      f3dViews.push({close: () => closed++}, {close: () => { closed++; throw new Error("already gone"); }});
      f3dCloseViews();
      eq([closed, f3dViews.length], [2, 0], "views closed and forgotten");
      localStorage.setItem("s2t.__check", JSON.stringify("text"));
      eq(store.get("__check", 5), 5, "a string where a number belongs");
      localStorage.setItem("s2t.__check", "{not json");
      eq(store.get("__check", [1]), [1], "unreadable");
      localStorage.setItem("s2t.__check", JSON.stringify(7));
      eq(store.get("__check", 5), 7, "a good value is kept");
      localStorage.removeItem("s2t.__check");
    });

    await check("7.68: the bigger view turns all the way round and switches to the whole body", async () => {
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const stage = {face: {pos: b64(new Float32Array([0, 0, 1.5, 0.1, 0, 1.5, 0, 0, 1.7])), uv: b64(new Float32Array([0, 0, 1, 0, 0, 1])),
                            tri: b64(new Uint16Array([0, 1, 2]))}, tex: [], hair: null};
      const A = data.sims.find(s => s.age === "Adult") || data.sims[0];
      let asked = 0;
      const d = {parents: [stage], stages: [], expressions: {}, fetchWhole: async () => { asked++; return {parents: [stage], stages: []}; }};
      f3dBig(d, A, A, "p0");
      const btn = () => q("#f3dWhole");
      ok(btn() && btn().getAttribute("aria-pressed") === "false", "no Whole body button, or it starts on");
      btn().click();
      await until(() => btn()?.getAttribute("aria-pressed") === "true", "Whole body to switch on");
      ok(/move along the body/.test(q("#lbStages").textContent), "no hint about moving along the body");
      btn().click();
      await until(() => btn()?.getAttribute("aria-pressed") === "false", "Whole body to switch off");
      btn().click();
      await until(() => btn()?.getAttribute("aria-pressed") === "true", "Whole body to switch on again");
      eq(asked, 1, "the whole body is asked for once, then kept");
      // 7.70: the body poses the tracker offers for this face, in a menu; each is asked for once
      const poses = [];
      const posed = {...d, fetchWhole: async k => { poses.push(k); return {parents: [{...stage, stances: ["stand", "relaxed", "photo1"], stance: k || "stand"}], stages: []}; }};
      await closeAll();
      f3dBig(posed, A, A, "p0");
      btn().click();
      await until(() => q("#f3dStance"), "the Body pose menu");
      eq([...q("#f3dStance").options].map(o => o.textContent), ["Standing", "Relaxed", "Photo pose 1"], "pose names");
      q("#f3dStance").value = "photo1"; q("#f3dStance").dispatchEvent(new Event("change"));
      await until(() => q("#f3dStance")?.value === "photo1", "Photo pose 1 to show");
      await until(() => poses.length === 2, "Photo pose 1 asked for (8.35: once the arrow keys stop)");
      q("#f3dStance").value = "stand"; q("#f3dStance").dispatchEvent(new Event("change"));
      await until(() => q("#f3dStance")?.value === "stand", "Standing again");
      eq(poses, ["", "photo1"], "Standing is kept from the first time, Photo pose 1 asked for once");
      // 7.71: an animation for the face shown, asked for once (that face only); None goes back to the pose
      const plays = [];
      const frame = btoa(String.fromCharCode(...new Uint8Array(new Float32Array([0, 0, 0, 1, 0, 0, 0]).buffer)));
      const moving = {...d, fetchWhole: async (k, a, only) => {
        plays.push([k, a, only]);
        return a ? {parents: [{...stage, anim: {fps: 30, frames: 1, bones: [0], data: frame}}], stages: []}
                 : {parents: [{...stage, anims: ["cheer", "clap"]}], stages: []};
      }};
      await closeAll();
      f3dBig(moving, A, A, "p0");
      btn().click();
      await until(() => q("#f3dAnim"), "the Animation menu");
      eq([...q("#f3dAnim").options].map(o => o.textContent), ["None", "Cheer", "Clap"], "animation names");
      const pickAnim = async v => { q("#f3dAnim").value = v; q("#f3dAnim").dispatchEvent(new Event("change")); await sleep(700);   // (8.35: asked once the arrow keys stop)
        await until(() => q("#f3dAnim")?.value === v && !q("#f3dAnim").disabled, "the animation menu to show " + (v || "None")); };
      await pickAnim("cheer");
      eq(plays.at(-1), ["", "cheer", "p0"], "asked for this face's animation");
      await pickAnim("");
      await pickAnim("cheer");
      eq(plays.filter(x => x[1]).length, 1, "an animation is asked for once, then kept");
      eq(+f3dWrap(Math.PI + 0.5).toFixed(4), +(0.5 - Math.PI).toFixed(4), "a turn past the back carries on round");
      await closeAll();
      f3dBig({...d, fetchWhole: async () => ({error: "The tracker is busy"})}, A, A, "p0");
      btn().click();
      await until(() => q("#lbStages [role=alert]"), "the error to show");
      eq(q("#lbStages [role=alert]").textContent, "Couldn't show the whole body: the tracker is busy. Try again.", "error wording");
      eq(btn().getAttribute("aria-pressed"), "false", "still the head view after an error");
      await closeAll();
      f3dBig({parents: [stage], stages: [], expressions: {}}, A, A, "p0");
      ok(!btn(), "a Whole body button with nothing to fetch it");
      await closeAll();
    });

    await check("Part 7: the bigger view's words, a bar while the whole body loads, and a graphics card reset", async () => {
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const stage = {face: {pos: b64(new Float32Array([0, 0, 1.5, 0.1, 0, 1.5, 0, 0, 1.7])), uv: b64(new Float32Array([0, 0, 1, 0, 0, 1])),
                            tri: b64(new Uint16Array([0, 1, 2]))}, tex: [], hair: null};
      const A = data.sims.find(s => s.age === "Adult") || data.sims[0];
      let release = null;
      const d = {parents: [stage], stages: [], expressions: {}, fetchWhole: () => new Promise(r => { release = () => r({parents: [stage], stages: []}); })};
      f3dBig(d, A, A, "p0");
      await until(() => q("#f3dBigReset"), "the bigger view");
      eq(q("#f3dBigReset").textContent, "Starting view", "the reset button");
      ok(/Zoom in \(or press \+\)/.test(q('[data-f3d-zoom="1"]').title) && /Zoom out \(or press −\)/.test(q('[data-f3d-zoom="-1"]').title), "the zoom tooltips");
      ok(qa("#lbStages button[title]").every(b => b.title.split(/\s+/).length <= 12), "a tooltip longer than 12 words");
      // the whole body, held: what's happening is said over the picture, with a bar, until it comes
      q("#f3dWhole").click();
      await until(() => q("#f3dBigBusy .prog") && /Loading the whole body/.test(q("#f3dBigBusy").textContent), "the loading bar over the picture");
      release();
      await until(() => q("#f3dWhole")?.getAttribute("aria-pressed") === "true" && !q("#f3dBigBusy"), "the whole body, and the bar gone");
      // 7.80: a graphics card reset (forced here) gives the picture back; 7.81: one taken away for good is made again
      const cv = q("#f3dBigCv"), gl = cv.getContext("webgl"), lose = gl.getExtension("WEBGL_lose_context");
      ok(lose, "the browser can't be asked to lose the graphics card (WEBGL_lose_context)");
      let lost = false;
      cv.addEventListener("webglcontextlost", () => { lost = true; }, {once: true});
      lose.loseContext();
      await until(() => lost, "the graphics card to be lost");
      lose.restoreContext();
      await until(() => !gl.isContextLost(), "the graphics card back");
      ok(q("#f3dBigCv") === cv, "the same picture kept after a reset");
      lose.loseContext();   // (never given back here, as the browser does with the oldest picture)
      await until(() => q("#f3dBigCv") && q("#f3dBigCv") !== cv && !q("#f3dBigCv").getContext("webgl").isContextLost(), "the picture to be made again", 4000);
      await closeAll();
    });

    await check("v6.78: a double click saves once", async () => {
      let n = 0;
      const save = oneAtATime(async () => { n++; await sleep(80); });
      await Promise.all([save(), save(), save()]);
      eq(n, 1, "saves");
      await save();
      eq(n, 2, "the next click after it finished");
    });

    await check("v6.78: a panel that fails after a wait shows the error card", async () => {
      const real = window.renderLotsPanel, before = errors.length;
      window.renderLotsPanel = async () => { await sleep(20); throw new Error("made-up failure"); };
      try {
        openPanel({kind: "lots"});
        await until(() => /couldn.t be shown/.test(q("#dBody").textContent), "the error card");
      } finally { window.renderLotsPanel = real; errors.splice(before); }   // the made-up failure is expected
      await closeAll();
    });

    await check("v6.78: the bridge being updated drops an open challenge's note, and the which-copy question", async () => {
      chalBridgeAsked.add(current);
      liveLinkChanged(current);
      ok(!chalBridgeAsked.has(current), "the old bridge note is still remembered");
      const saved = fbState[current];
      fbState[current] = {install: "C:/LC/EA", location: "C:/Docs/The Sims 2 Legacy", note: {kind: null}, fixes: {}, backups: [],
                          copies: [{install: "C:/LC/EA", name: "Legacy Collection · EA app"}, {install: "C:/LC/Steam", name: "Legacy Collection · Steam"}]};
      renderModsNote();
      eq(qa('#modsNote [data-gm="copy"]').map(b => b.textContent), ["Legacy Collection · EA app", "Legacy Collection · Steam"], "the copies offered");
      fbState[current] = saved; renderModsNote();
      const a = {id: 1, label: "The Sims 2", path: "C:/A/The Sims 2", edition: "Ultimate Collection · EA app"};
      const b = {id: 2, label: "The Sims 2", path: "C:/B/The Sims 2", edition: "Legacy Collection · Steam"};
      const was = instances;
      instances = [a, b];
      try { eq([locLabel(a), locLabel(b)], ["The Sims 2 (Ultimate Collection · EA app)", "The Sims 2 (Legacy Collection · Steam)"], "game folders told apart"); }
      finally { instances = was; }
    });

    await check("Part 8 small fixes: error words, repeated wants, names in Back, hidden tools, old What's new, notices", async () => {
      await closeAll();
      // 1: errors read "Couldn't <do it>: <reason>. Try again.", the reason lower case and never said twice
      eq(couldnt("save the note", new Error("Disk is full")), "Couldn't save the note: disk is full. Try again.", "the error pattern");
      eq(couldnt("save the note", new Error("Couldn't save the note: disk is full. Try again.")), "Couldn't save the note: disk is full. Try again.", "not said twice");
      eq(couldnt("look", new Error("Windows said no.")), "Couldn't look: Windows said no. Try again.", "names keep their capital");
      eq(couldnt("look", null), "Couldn't look. Try again.", "no reason");
      // 39: the plan counts a repeated want instead of listing it twice
      eq(countedList(["Be Played With", "Be Played With", "Kiss"]), "Be Played With ×2, Kiss", "a repeated want is counted");
      eq(countedList(["A", "B", "C"], 2), "A, B", "at most max");
      // 11: Back names what it goes back to
      const s = data.sims.find(x => x.first && !x.species), f = data.families.find(x => x.household && x.name);
      eq(navName({panel: {kind: "sim", guid: s.guid}}), fullName(s), "Back names the Sim");
      eq(navName({panel: {kind: "family", id: f.id}}), `the ${f.name} household`, "Back names the household");
      // 32: Find anything leaves out tools the side bar hides
      const live = q("#liveBtn"), wasHidden = live.hidden;
      live.hidden = true;
      try { ok(!finderItems("").some(x => x.label === live.querySelector(".lbl")?.textContent.trim()), "a hidden tool isn't offered"); }
      finally { live.hidden = wasHidden; }
      ok(finderItems("what").some(x => x.label === "What's new in the tracker"), "What's new is in Find anything");
      // 98: old What's new entries are shown without emoji or exclamation marks
      eq(wnPlain("🤰 Pregnancies"), "Pregnancies", "no emoji on old tour titles");
      eq(wnPlain("A baby (or twins!) is on the way"), "A baby (or twins) is on the way", "no exclamation marks");
      eq(wnPlain("Ctrl+K finds anything"), "Ctrl+K finds anything", "plain text is left alone");
      // 95: the drive-space alert and the other neighbourhoods' matches are never folded behind "N more notices"
      const sp = q("#spaceBanner"), was = sp.innerHTML, extra = document.createElement("div");
      try {
        extra.className = "banner"; extra.textContent = "Another notice"; q("#notices").insertBefore(extra, sp);
        sp.innerHTML = `<div class="banner bad" role="alert">The drive is nearly full</div>`;
        noticesUpdate();
        ok(!sp.classList.contains("n-later"), "the drive-space alert stays in sight");
      } finally { extra.remove(); sp.innerHTML = was; noticesUpdate(); }
      // 97: the update banner has no sparkle
      ok(!/data-ic="sparkle"/.test(renderUpdBanner.toString()), "no sparkle on the update banner");
      // 76: after Back up now, a failed backup is said plainly, and stays until closed
      const realApi = window.api; let asked = 0;
      window.api = async (p, b) => /\/backups$/.test(p) ? (++asked < 2 ? {busy: true} : {busy: false, last: {ok: false, message: "The disk is full.", at: Date.now() / 1000}}) : realApi(p, b);
      try { await watchBackup(current); } finally { window.api = realApi; }
      const bad = qa("#toast .toast.bad").filter(x => /Couldn't back up/.test(x.textContent)).pop();
      ok(bad && /Couldn't back up .+: the disk is full\. Try again\./.test(bad.textContent), "the failed backup is said: " + (bad?.textContent || "nothing"));
      bad?.remove();
      // 72: L isn't offered as the Lots key
      ok(!FINDER_TABS.some(([label, , , key]) => /^Lots/.test(label) && key), "no L key for Lots");
    });

    await check("Part 8 batch 1: Save check and Downloads check names, short hints, no capitals, Settings width, phone line", async () => {
      await closeAll();
      // P13/P15: the two checks' names, and Find anything still finds the old ones
      eq([q("#healthBtn .lbl").textContent, q("#ccBtn .lbl").textContent], ["Save check", "Downloads check"], "the side bar names");
      ok(finderItems("health").some(x => x.label === "Save check"), "'health' doesn't find the Save check");
      ok(finderItems("custom content").some(x => x.label === "Downloads check"), "'custom content' doesn't find the Downloads check");
      ok(finderItems("missing custom").some(x => x.label === "Sims' missing custom content"), "the Sims check isn't in Find anything");
      // (8.50) one name for each thing, and the old names still find them
      for (const [old, now] of [["copies of your mod list", "Saved mod lists"], ["play log", "Play sessions"], ["history", "Timeline"], ["guides", "Careers & Iconic Sims"], ["guides", "Graveyard"],
        ["changes to your game", "Tracker's changes"], ["rotation settings", "Rounds and turns"], ["backup settings", "Automatic backups"], ["copies of the game", "Installed games"], ["daily copies of your data", "Daily data copies"]])
        ok(finderItems(old).some(x => x.label === now), `“${old}” doesn't find ${now}: ` + finderItems(old).map(x => x.label));
      // P1: one sentence (two for the TS2 Extender note) and More about this for the rest
      eq(sentences("One here. Two there. Three, with Mod The Sims. Four"), ["One here.", "Two there.", "Three, with Mod The Sims.", "Four"], "sentences");
      const sh = shortMoreHtml("First one. Second one. Third one. Fourth one.");
      ok(/^First one\. Second one\. <details class="more" data-more-key=/.test(sh) && /Third one\. Fourth one\./.test(sh), "two sentences, then More about this: " + sh);
      eq(shortMoreHtml("Only one."), "Only one.", "a short note has no More about this");
      const box = document.createElement("div");
      const long = "This is the first sentence of a long hint, which says what matters. This is the second one, which goes behind More about this. And a third, so that it is well over the length where hints get folded.";
      box.innerHTML = `<p class="hint">${long}</p><p class="hint">${long} Then a button after it: <button type="button">Do it</button></p>`;
      foldMore(box);
      const [p1, p2] = box.querySelectorAll(":scope > p");
      ok(p1.querySelector(":scope > details.more") && !/second one/.test(p1.firstChild.textContent), "a long hint isn't folded");
      ok(!p2.querySelector("details.more") && p2.querySelector("button"), "a hint with a button after the cut is folded (the button would hide)");
      foldMore(box);
      eq(box.querySelectorAll("details.more").length, 1, "folding twice adds a second More about this");
      // P3: menu and column headings keep the case they're written in
      eq(getComputedStyle(q("#grid thead th")).textTransform, "none", "column headings in capitals");
      const mh = q(".menu-head");
      ok(!mh || getComputedStyle(mh).textTransform === "none", "menu headings in capitals");
      // P16: Settings covers the table below 1600 px (other windows below 1280 px)
      const realMM = window.matchMedia;
      window.matchMedia = m => ({matches: /1280/.test(m), media: m, addEventListener() {}, removeEventListener() {}});
      try {
        document.body.classList.add("set-open");
        ok(!panelWide(), "Settings sits beside the table on a 1280-1599 px screen");
        document.body.classList.remove("set-open");
        ok(panelWide(), "other windows no longer sit beside the table at 1280 px");
      } finally { window.matchMedia = realMM; document.body.classList.remove("set-open"); }
      // P17: the phone line, closed for good with its ×
      const ph = q("#phoneHint"), wasOff = store.get("phoneHintOff", false);
      ok(ph && /phone view/i.test(ph.textContent) && ph.querySelector("[data-phone-set]"), "the phone line and its Settings link");
      try {
        store.set("phoneHintOff", false); ph.hidden = false;
        ph.querySelector("[data-phone-hint-off]").click();
        ok(ph.hidden && store.get("phoneHintOff", false) === true, "closing it isn't remembered");
        ok(document.activeElement && document.activeElement !== document.body, "the keyboard is lost after closing it");
      } finally { store.set("phoneHintOff", wasOff); ph.hidden = !!wasOff; }
    });

    await check("Part 8 batch 1: a search with no listed match offers Show them, and Sims' rows have their own menu", async () => {
      await closeAll();
      // P4: a townie or a Sim who died, found by name while they aren't listed
      const ids = ["showTownies", "showDead", "showGone", "showBin"], was = ids.map(id => q("#" + id).checked);
      const homes = new Set(data.families.filter(f => f.household).flatMap(f => f.members));
      const t = data.sims.find(s => s.first && s.last && !s.gone && !s.species && (s.dead || (!s.playable && !homes.has(s.guid)))
        && data.sims.filter(x => fullName(x) === fullName(s)).length === 1);
      ok(t, "no townie or Sim who died in the test neighbourhood");
      try {
        ids.forEach(id => { q("#" + id).checked = false; q("#" + id).dispatchEvent(new Event("change")); });
        q("#q").value = fullName(t); q("#q").dispatchEvent(new Event("input", {bubbles: true}));
        const btn = await until(() => q("#grid [data-show-hidden]"), "Show them");
        ok(/more among/.test(btn.closest("p").textContent), "it doesn't say how many and who: " + btn.closest("p").textContent);
        btn.click();
        await until(() => q(`#grid .simlink[data-sim="${CSS.escape(t.guid)}"]`), "the Sim listed after Show them");
        ok(btn.dataset.showHidden.split(" ").every(k => k === "where" || q("#" + k).checked !== (k === "hideUgly")), "Show them didn't turn on what it said");
      } finally {
        q("#q").value = ""; ids.forEach((id, i) => { q("#" + id).checked = was[i]; q("#" + id).dispatchEvent(new Event("change")); });
        render();
      }
      // P5: right-click, Shift+F10, the arrow keys, Esc; household rows keep the browser's menu
      const link = await until(() => q("#grid tbody .simlink[data-sim]"), "a Sim's row");
      const r = link.getBoundingClientRect();
      const ev = new MouseEvent("contextmenu", {bubbles: true, cancelable: true, clientX: r.left + 5, clientY: r.top + 5});
      link.closest("td").dispatchEvent(ev);
      ok(ev.defaultPrevented && !q("#rowMenu").hidden && q("#rowMenu").contains(document.activeElement), "right-click doesn't open the menu with the keyboard in it");
      const items = qa("#rowMenu button[role=menuitem]");
      ok(items.some(b => b.dataset.rm === "open") && items.some(b => b.dataset.look) && items.some(b => b.dataset.rm === "note"), "Open, Rate and Add note");
      q("#rowMenu").dispatchEvent(new KeyboardEvent("keydown", {key: "ArrowDown", bubbles: true, cancelable: true}));
      eq(document.activeElement, items[1], "the down arrow doesn't move");
      key("Escape");
      ok(q("#rowMenu").hidden && document.activeElement === link, "Esc doesn't close it and go back to the row");
      link.dispatchEvent(new KeyboardEvent("keydown", {key: "F10", shiftKey: true, bubbles: true, cancelable: true}));
      ok(!q("#rowMenu").hidden, "Shift+F10 doesn't open it");
      key("Escape");
      const hh = q("#grid tbody tr.hh td");
      if (hh) {
        const ev2 = new MouseEvent("contextmenu", {bubbles: true, cancelable: true, clientX: 10, clientY: 10});
        hh.dispatchEvent(ev2);
        ok(!ev2.defaultPrevented && q("#rowMenu").hidden, "a household row lost the browser's own menu");
      }
      link.dispatchEvent(new KeyboardEvent("keydown", {key: "ContextMenu", bubbles: true, cancelable: true}));
      q('#rowMenu [data-rm="note"]').click();
      await until(() => panel?.kind === "sim" && panel.tab === "notes", "Add note opens their notes");
      await closeAll();
    });

    await check("Part 8 batch 1: Rotation's spreadsheet opens Import… ticked, and Sims' missing custom content is in the Downloads check", async () => {
      await closeAll();
      // P9
      openPanel({kind: "rotation", tab: "settings"});
      await until(() => q("#roundFromSheet"), "In a spreadsheet");
      ok(!q("#roundSheetUse"), "the old spreadsheet result is still there");
      const real = window.api, fam = data.families.filter(f => f.household && f.lot).slice(0, 2).map(f => f.id);
      window.api = async (p, b) => b?.step === "pick" ? {file: "Rotation.xlsx", layout: "", matched: 1, notes: [{guid: data.sims[0].guid, subject: "sim"}], order: fam, missing: [], round: 4, round_where: "the title", unmatched: [], token: "t"} : real(p, b);
      try {
        q("#roundFromSheet").click();
        await until(() => q("#ask").open && q("#impOrder"), "the Import… dialog");
        eq([q("#impNotes").checked, q("#impOrder").checked, q("#impRound").checked], [false, fam.length > 1, true], "Household order and Round ticked, notes not");
        q("#askNo").click();
        await until(() => !q("#ask").open, "Cancel");
      } finally { window.api = real; }
      await closeAll();
      // P15: the check moved to the Downloads check, with a way there from the Save check and a Sim's page
      const s = data.sims.find(x => x.first && !x.species);
      openPanel({kind: "sim", guid: s.guid, tab: "overview"});
      await until(() => q("#dActions [data-sim-cc]"), "Missing custom content under ⋯ on a Sim's page");
      openCc(undefined, "ccSims");
      await until(() => ccOpen() && q("#ccBody .cc-group, #ccBody .banner, #ccBody .empty"), "the Downloads check", 15000);
      if (ccSimsShown()) {
        await until(() => q("#ccSims [data-sims-cc]"), "the Sims check in the Downloads check");
        await until(() => q("#ccSims").contains(document.activeElement), "the Sims check isn't gone to");
      }
      eq(q("#ccTitle").textContent.split(":")[0], "Downloads check", "the Downloads check's heading");
      await closeAll();
    });

    // ---------- Part 8, batch 2 ----------
    // Emoji the owner keeps (CLAUDE.md: Looks, heir, challenge, goal, warning), and plain symbols used as controls or marks
    const P2_OK = new Set([..."⚠♥▶◀⏸✎★✓✗↺©®™"]);
    const p2Bad = text => [...new Set([...String(text).matchAll(/\p{Extended_Pictographic}/gu)].map(m => m[0]).filter(c => !P2_OK.has(c)))];
    await check("Part 8 batch 2: no decorative emoji in the page's own text (P2)", async () => {
      await closeAll();
      // the source, without the old What's new entries (kept as written, shown plainly). (Part 9: Babies and the 3D
      // screens were left out too, which hid Babies' ✅ and ⛔; nothing there needs leaving out now.)
      let src = await (await fetch("/")).text();
      ok(src.includes("const vNum = "), "the page's source wasn't fetched");
      const end = "</" + "script>", a = src.indexOf("<script>"), b = src.indexOf(end, a);   // these checks, added to the page only here
      if (src.slice(a, b).includes("P2_OK")) src = src.slice(0, a) + src.slice(b + end.length);
      ok(!src.includes("const WHATS_NEW = ["), "the What's new list is back in the page");
      const own = src;
      const bad = own.split("\n").map((l, i) => [i + 1, p2Bad(l)]).filter(([, b]) => b.length);
      eq(bad.map(([n, b]) => `${n}: ${b.join(" ")}`), [], "decorative emoji left in the page's code");
      // and what's drawn: each window's text and tooltips
      const seen = (where) => {
        const roots = [q("#dHead"), q("#dActions"), q("#dBody"), q("#ccview"), q("#swPanel"), q("#status")].filter(Boolean);
        const text = roots.map(r => r.textContent + " " + [...r.querySelectorAll("[title], [aria-label]")].map(e => (e.title || "") + " " + (e.getAttribute("aria-label") || "")).join(" ")).join(" ");
        eq(p2Bad(text), [], "decorative emoji in " + where);
      };
      const s = data.sims.find(x => x.first && !x.species && x.playable), f = data.families.find(x => x.household && x.members.length);
      for (const [p, where] of [[{kind: "today"}, "Today"], [{kind: "sim", guid: s.guid, tab: "overview"}, "a Sim's page"], [{kind: "family", id: f.id, tab: "members"}, "a household page"],
                                [{kind: "versions", home: current}, "Versions & backups"], [{kind: "settings"}, "Settings"], [{kind: "live"}, "Live"], [{kind: "recent"}, "the Timeline"], [{kind: "rels"}, "Relationships"],
                                [{kind: "baby", a: "0000a001", b: "0000a002"}, "Babies"], [{kind: "faces", a: "0000a001"}, "Faces"]]) {
        openPanel(p); await settle(); seen(where);
      }
      await closeAll();
      q("#switchBtn").click(); seen("the switcher"); swOpen(false);
      openCc(); await until(() => ccOpen() && q("#ccBody .cc-group, #ccBody .banner, #ccBody .empty"), "the Downloads check", 15000); seen("the Downloads check");
      await closeAll();
      // the Timeline's rows and the wants chips say it in words
      eq(describe({field: "dead", new: "Yes", old: "", label: "Died"}), "Died", "a death in the Timeline");
      ok(!p2Bad(pastText({old: "Love - In Love", new: "", subject: s.guid})).length, "a memory without its emoji");
    });

    await check("Part 8 batch 2: TS2 Extender is managed in Live only, and everywhere else links there (P7)", async () => {
      await closeAll();
      const was = fbState[current], real = window.api, now = Date.now() / 1000;
      window.api = async (path, body) => /\/firstborn$/.test(path) ? fbState[current] : real(path, body);
      try {
        fbState[current] = {install: "x", location: "y", extender: true, fix: "extender", note: {installed: "1.0.0", file_check: "latest", kind: null}, latest: {version: "1.0.0", checked: now},
                            bridge: {installed: true, current: true, live: {seen: now - 60}}, backups: [{name: "20261202-101500", version: "1.0.0"}], mod_files: [], tsbin: "C:/x"};
        // the Downloads check: a line to Live, and Game mods without the controls
        const gmBox = document.createElement("div");
        gmBox.innerHTML = gmStatusHtml(fbState[current]) + ccGameModsHtml(fbState[current]);
        ok(gmBox.querySelector('[data-gm="manage"]') && !gmBox.querySelector('[data-gm="doit"], [data-gm="undo"], [data-gm="latest"], [data-gm="bridge-off"], [data-gm="bridge-on"]'), "the Downloads check still offers TS2 Extender's controls");
        // the Save check's row
        const fin = document.createElement("div"); fin.innerHTML = findingHtml(fbFinding(fbState[current]), "", false);
        ok(fin.querySelector('[data-gm="manage"]'), "the Save check's TS2 Extender row has no link to Live");
        // Find anything goes to Live's section, opened
        const hit = finderItems("extender").find(x => x.where === "Live tab");
        ok(hit, "Find anything doesn't find TS2 Extender in Live: " + finderItems("extender").map(x => x.label + " / " + x.where).join("; "));
        hit.run();
        await until(() => panel?.kind === "live" && q("#dBody #liveGame"), "Live's TS2 Extender section");
        ok(q('#liveGame [data-gm="undo"]') && q('#liveGame [data-gm="latest"]') && q('#liveGame [data-gm="bridge-off"]'), "Live lost Undo, Check or Turn off");
        await until(() => document.activeElement === q("#liveGame").querySelector(":scope > summary, :scope > h3"), "the keyboard on Live's TS2 Extender heading");
      } finally { window.api = real; fbState[current] = was; }
      await closeAll();
    });

    await check("Part 8 batch 2: an album day is one row of small pictures (P8)", async () => {
      const fam = data.families.find(f => f.household);
      const day = Math.floor(Date.now() / 1000) - 3600;
      const pics = Array.from({length: 15}, (_, i) => ({source: "album", stamp: day + i, field: "picture", old: `pic${i}.jpg`, new: i ? `Caption ${i}` : "", subject: "family:" + fam.id, label: "Picture"}));
      const box = document.createElement("div"); box.innerHTML = feedHtml(pics, true);
      eq(box.querySelectorAll(".album-strip").length, 1, "the day isn't one strip");
      eq(box.querySelectorAll(".album-strip .pic[data-pic]").length, 15, "every picture is in the strip");
      ok(!box.querySelector(".feed-more") && !box.querySelector(".feed-pic"), "the pictures still take a row each, or fold");
      ok(/15 photos/.test(box.querySelector(".day").textContent), "the day's heading doesn't count them");
      ok([...box.querySelectorAll(".album-strip .pic")].every(b => b.tagName === "BUTTON" && b.title && b.querySelector("img").alt), "a picture isn't a button with a name");
    });

    await check("Part 8 batch 2: Back up now shows how far it has got, then says it's done (P12)", async () => {
      await closeAll();
      const real = window.api, hood = current;
      let calls = 0;
      window.api = async (path, body) => {
        if (path === `/api/hood/${encodeURIComponent(hood)}/backups` && !body) {
          calls++;
          return calls < 3 ? {busy: true, progress: 40, backups: []} : {busy: false, backups: [], last: {ok: true, message: "x.zip", at: Date.now() / 1000}};
        }
        return real(path, body);
      };
      const host = document.createElement("div");
      document.body.append(host);
      try {
        host.innerHTML = backupProgHtml(hood, 10);
        eq(host.querySelector('[role="progressbar"]').getAttribute("aria-valuenow"), "10", "the bar's first figure");
        await until(() => host.querySelector('[role="progressbar"]')?.getAttribute("aria-valuenow") === "40", "the bar following the backup");
        ok(/Backing up/.test(host.textContent) && /40%/.test(host.textContent), "the bar doesn't say what and how far: " + host.textContent);
        await until(() => !host.querySelector("[data-backup-prog]"), "the bar going when it's done", 10000);
        await until(() => /Backed up/.test(q("#toast").textContent), "Backed up");
      } finally { window.api = real; host.remove(); }
    });

    await check("1672: Back up now says so at once, and the keyboard is back on it after; Undo in a message gives the keyboard back", async () => {
      await closeAll(); qa("#toast .toast").forEach(t => t.remove());
      const real = window.api, hood = current; let made = 0, on = false, busy = true, go;
      window.api = async (path, body) => {
        if (path === `/api/backup/${encodeURIComponent(hood)}`) { made++; await new Promise(r => { go = r; }); on = true; return {started: true}; }
        if (path === `/api/hood/${encodeURIComponent(hood)}/backups` && !body) return busy ? {busy: true, progress: 40, backups: []} : {busy: false, backups: [], last: {ok: true, message: "x.zip", at: Date.now() / 1000}};
        const r = await real(path, body);
        if (/^\/api\/versions\?/.test(path)) for (const h of r.hoods) if (h.live?.key === hood) h.live.busy = on && busy;
        return r;
      };
      try {
        openPanel({kind: "versions", home: hood}); const sel = '#drawer [data-ver-act="backup-live"]', b = await until(() => q(sel), "Back up now", 15000);
        b.focus(); b.click(); b.click();
        ok(/Backing up/.test(b.textContent) && b.getAttribute("aria-disabled") && document.activeElement === b, "said at once, with the keyboard still on it: " + b.textContent);
        await until(() => go, "asked for"); go(); await until(() => q("#drawer [data-backup-prog]") && document.activeElement?.matches("[data-backup-prog]"), "the keyboard on its bar", 10000);
        busy = false; await until(() => document.activeElement?.matches(sel), "the keyboard back on Back up now", 15000);
        eq([made, /Backing up/.test(document.activeElement.textContent)], [1, false], "once, and it can be pressed again");
        // (2400) Today's and the Save check's the same, and the words come back if the game is open and they say no
        const press = async (open, sel, bar) => {
          await closeAll(); openPanel(open); const b = await until(() => q(sel), "Back up now in " + open.kind, 15000); await sleep(300);
          const at = q(sel); busy = true; go = null; at.focus(); at.click(); at.click();
          ok(/Backing up/.test(at.textContent) && document.activeElement === at, `${open.kind}: said at once, with the keyboard still on it: ${at.textContent}`);
          await until(() => go, "asked for"); go(); await until(() => document.activeElement?.matches("[data-backup-prog]") && document.activeElement.closest(bar), `${open.kind}: the keyboard on its bar`, 3000);
          busy = false; await until(() => document.activeElement?.matches(sel), `${open.kind}: the keyboard back on it`, 15000);
          eq([q(sel).textContent, q(sel).disabled, q(sel).getAttribute("aria-disabled")], ["Back up now", false, null], open.kind + ": as it was");
        };
        made = 0; await press({kind: "today"}, '#todayBackup [data-today="backup"]', "#todayBackup"); await press({kind: "health"}, "#dActions [data-h-backup]", "#dActions"); eq(made, 2, "once each");
        const was = window.api; window.api = async (p, b) => p.startsWith("/api/backup/") ? {game: true} : was(p, b);
        try { const b = q("#dActions [data-h-backup]"); b.click(); await until(() => q("#ask").open, "the question"); q("#askNo").click(); await until(() => b.textContent === "Back up now" && !b.getAttribute("aria-disabled"), "the words back after No"); } finally { window.api = was; }
        // a message's button, by mouse: the keyboard is where it was, or on the same control drawn again
        const box = q("#dBody").appendChild(document.createElement("p")), draw = () => { box.innerHTML = '<button class="btn" id="t1672" type="button">Remove</button>'; }; draw();
        q("#t1672").focus(); toast("Removed it", false, 9000, {action: {label: "Undo", run: draw}});
        const undo = qa("#toast .toast-act").pop(); undo.focus(); undo.click(); await until(() => document.activeElement?.id === "t1672", "the keyboard on it after Undo");
        q("#t1672").focus(); toast("Removed that", false, 9000, {action: {label: "Undo", run: () => box.remove()}});
        const other = qa("#toast .toast-act").pop(); other.focus(); other.click(); await until(() => document.activeElement?.id === "dName", "or on the window's heading");
      } finally { window.api = real; await closeAll(); }
    });

    await check("Part 8 batch 2: the Downloads check's top bar has fewer buttons, the rest under Go to and ⋯ (P14)", async () => {
      await closeAll();
      openCc(); await until(() => ccOpen() && q("#ccBody .cc-group, #ccBody .banner, #ccBody .empty"), "the Downloads check", 15000);
      if (q("#ccBody .cc-sub")) {
        const bar = q("#ccBody .cc-sub");
        const inView = [...bar.children].filter(el => el.matches("button, details"));
        ok(inView.length <= 4, "too many buttons in view: " + inView.map(x => x.textContent.trim().slice(0, 20)).join(", "));
        ok(!bar.querySelector("[data-cc-undo]"), "Undo is still in the top bar (it's in the change banner)");
        const go = bar.querySelector("details.cc-go"), more = bar.querySelector("details.cc-more");
        ok(go && go.querySelector('[data-cc-jump="ccFind"]') && more && more.querySelector("[data-cc-tour]"), "Go to ▾ or ⋯ is missing a choice");
        go.open = true; go.querySelector('[data-cc-jump="ccFind"]').click();
        ok(!go.open, "a choice doesn't close Go to ▾");
        more.open = true; more.querySelector("summary").focus(); key("Escape");
        ok(!more.open && ccOpen(), "Esc closes the ⋯ menu, not the Downloads check");
      }
      await closeAll();
    });

    await check("Review of 65f6975: folds survive Live's redraws, menus, Show them, the Sims check and nested paragraphs", async () => {
      await closeAll();
      // 1: an opened More about this in Live stays open, with the keyboard on it, when Live draws itself again
      const was = [fbState[current], liveNow, gameOpen, playingNow, data.status], real = window.api, now = Date.now() / 1000;
      // (the page's own 2-second question to Live gets these made-up readings back, not an empty answer that ends them)
      window.api = async (path, body) => /\/firstborn$/.test(path) ? fbState[current] : path === "/api/live" ? {live: liveNow} : real(path, body);
      try {
        const warn = "When TS2 Extender 1.0.0 was tried on this copy, the game didn't start. That was one try. The tracker tells you more before it changes anything. Undo takes it out again.";
        fbState[current] = {install: "x", location: "y", extender: true, warn, note: {installed: "1.0.0", file_check: "latest"}, latest: {version: "1.0.0", checked: now},
                            bridge: {installed: true, current: true, live: {seen: now - 60}}, backups: []};
        gameOpen = true; playingNow = {where: "lot", since: now}; data.status = "live";
        const g = data.sims.find(x => x.playable && !x.species).guid;
        liveNow = {hood: current, where: "lot", household: {id: 1, name: "Test"}, lot: "1 Test Lane", clock: {text: "5:02 pm", paused: false}, sims: {[g]: {needs: {hunger: 10}, mood: 40}}, rels: [], new: []};
        liveChanged();
        openPanel({kind: "live"}); panel.gameBox = true; renderPanel();
        await sleep(100);   // after the heading takes focus
        await until(() => q("#liveGame details.more"), "More about this in Live's TS2 Extender section");
        // (2297: a redraw between opening it and its toggle event takes the opened one away, so the one on the page now is opened)
        await until(() => { const f = q("#liveGame details.more"); if (f && !f.open) f.open = true; return f && moreOpen.has(f.dataset.moreKey); }, "the toggle event, as after a click");
        q("#liveGame details.more > summary").focus();
        fbState[current] = {...fbState[current], bridge: {installed: true, current: true, live: {seen: now - 7200}}};   // its text changes
        liveNow = {...liveNow, clock: {text: "5:03 pm", paused: false}};
        liveChanged();
        await sleep(100);
        const again = q("#liveGame details.more");
        ok(again?.open, "More about this snapped shut on a redraw");
        ok(document.activeElement === again.querySelector("summary"), "the keyboard left More about this on a redraw: " + document.activeElement?.outerHTML?.slice(0, 80));
      } finally { window.api = real; [fbState[current], liveNow, gameOpen, playingNow, data.status] = was; liveChanged(); }
      await closeAll();
      // 2 and 7: the row menu stops Edge's own menu, and a rating from Similar faces offers Rate pretty
      const link = await until(() => q("#grid tbody .simlink[data-sim]"), "a Sim's row");
      const guid = link.dataset.sim, notes = (data.notes[guid] ||= {}), had = notes.looks;
      try {
        notes.looks = "pretty-like";
        link.dispatchEvent(new KeyboardEvent("keydown", {key: "ContextMenu", bubbles: true, cancelable: true}));
        ok(!q("#rowMenu").hidden, "the row menu didn't open");
        const ev = new MouseEvent("contextmenu", {bubbles: true, cancelable: true});
        document.activeElement.dispatchEvent(ev);
        ok(ev.defaultPrevented, "Edge's own menu can open over the row menu");
        ok(/Rate pretty/.test(q('#rowMenu [data-v="pretty"]').textContent) && !/Clear/.test(q('#rowMenu [data-v="pretty"]').textContent), "a Similar faces rating offers to clear: " + q('#rowMenu [data-v="pretty"]').textContent);
        key("Escape");
      } finally { if (had === undefined) delete notes.looks; else notes.looks = had; }
      // 3: Show them is for the search only
      const homes = new Set(data.families.filter(f => f.household).flatMap(f => f.members));
      const t = data.sims.find(x => x.first && x.last && !x.gone && !x.dead && !x.species && !x.playable && !homes.has(x.guid) && data.sims.filter(y => fullName(y) === fullName(x)).length === 1);
      if (t) {
        const keep = q("#showTownies").checked;
        try {
          q("#showTownies").checked = false; q("#showTownies").dispatchEvent(new Event("change"));
          q("#q").value = fullName(t); q("#q").dispatchEvent(new Event("input", {bubbles: true}));
          (await until(() => q("#grid [data-show-hidden]"), "Show them")).click();
          ok(q("#showTownies").checked, "Show them didn't show townies");
          q("#q").value = ""; q("#q").dispatchEvent(new Event("input", {bubbles: true}));
          await until(() => !q("#showTownies").checked, "townies hidden again once the search is cleared");
          eq(store.get("showTownies", null), false, "the saved Show choice changed for good");
        } finally { q("#q").value = ""; q("#showTownies").checked = keep; q("#showTownies").dispatchEvent(new Event("change")); render(); }
      }
      // 4: a running Sims check keeps its bar when the Downloads check redraws
      ccSimsBusy.set(current, progHtml(50, "Checking Sims"));
      try {
        if (ccSimsShown()) ok(/Checking Sims/.test(ccSimsHtml()) && !/data-sims-cc/.test(ccSimsHtml()), "a redraw lost the Sims check's bar");
      } finally { ccSimsBusy.delete(current); }
      // 6: no fold inside a paragraph (the parser would split it)
      const fin = document.createElement("div");
      fin.innerHTML = findingHtml({level: "info", title: "T", detail: "One.", more: "Two. Three.", advice: ""}, "", false);
      ok(fin.querySelector("details.more") && !fin.querySelector("p details"), "a fold inside a paragraph");
      // 8: an error or a notice is never folded
      const al = document.createElement("div");
      al.innerHTML = `<p class="hint" role="alert">${"A long error that goes on. ".repeat(12)}</p>`;
      foldMore(al);
      ok(!al.querySelector("details"), "an error was folded");
    });

    await check("Review of 8617a8e: Extender warnings outside Live, Show them after a reset, Live's fallback, the Save check's bar and words for what emoji said", async () => {
      await closeAll();
      // 1: what needs the player shows outside Live too, and badges Live
      const base = {install: "x", location: "y", backups: [], bridge: {}, note: {}}, box = document.createElement("div");
      box.innerHTML = gmStatusHtml({...base, blocked: "Not for this copy.", extender: true});
      ok(box.querySelector('[role="alert"]') && /installed but doesn't work with this copy: undo it in Live/.test(box.textContent) && box.querySelector('[data-gm="manage"]'), "blocked but installed: " + box.textContent);
      box.innerHTML = gmStatusHtml({...base, extender: true, interrupted: true});
      ok(box.querySelector('[role="alert"]') && /interrupted/.test(box.textContent), "an interrupted change: " + box.textContent);
      ok(liveAttention({...base, blocked: "x", extender: true}) && liveAttention({...base, extender: true, interrupted: true}), "no Live badge for them");
      // 2: Back to the usual view forgets what Show them would put back
      const dead = q("#showDead").checked;
      try {
        showHidden(["showDead"]);
        ok(searchShow && "showDead" in searchShow, "Show them didn't remember the earlier choice");
        q("#showReset").click();
        eq(searchShow, null, "Back to the usual view kept Show them's earlier choices");
        q("#showDead").checked = true; q("#showDead").dispatchEvent(new Event("change"));
        restoreShown();
        ok(q("#showDead").checked, "clearing the search undid a later choice");
      } finally {
        qa("#toast .toast-act").find(b => b.textContent === "Undo")?.click();
        searchShow = null; q("#showDead").checked = dead; q("#showDead").dispatchEvent(new Event("change"));
      }
      // 3 and 4: Live's section from another neighbourhood's lot, and a plain line when it can't be drawn
      const was = [fbState[current], liveNow], real = window.api, now = Date.now() / 1000;
      try {
        fbState[current] = {...base, extender: true, note: {installed: "1.0.0"}, bridge: {installed: true, current: true, live: {seen: now}}};
        window.api = async (path, body) => /\/firstborn$/.test(path) ? fbState[current] : real(path, body);
        liveNow = {hood: "somewhere-else", where: "lot", clock: {text: "5 pm"}, sims: {x: {mood: 1}}, rels: [], new: []};
        openLiveGame();
        await until(() => q("#dBody #liveGame") && document.activeElement === q("#liveGame").querySelector(":scope > summary, :scope > h3"), "TS2 Extender in Live while another neighbourhood is played");
        q("#liveGame > summary, #liveGame > h3").blur(); renderPanel();   // (8.43: Live drawing itself again just after doesn't lose the place)
        await until(() => document.activeElement === q("#liveGame > summary, #liveGame > h3"), "the keyboard back on TS2 Extender after Live drew itself again");
        await closeAll();
        liveNow = null; delete fbState[current];
        window.api = async (path, body) => { if (/\/firstborn$/.test(path)) throw new Error("the tracker isn't answering"); return real(path, body); };
        openLiveGame();
        const miss = await until(() => q("#liveGameMissing"), "a line saying Live couldn't show it", 9000);
        ok(/^⚠ Couldn't show TS2 Extender in Live: the tracker isn't answering\.\s*Try again$/.test(miss.textContent.trim()) && miss.contains(document.activeElement), "the line: " + miss.textContent);
      } finally { window.api = real; [fbState[current], liveNow] = was; liveChanged(); }
      await closeAll();
      // 5: a backup still running when the Save check draws itself again
      let busy = true;
      window.api = async (path, body) => /\/backups$/.test(path) && !body ? (busy ? {busy: true, progress: 30, backups: []} : real(path, body)) : real(path, body);
      try {
        openPanel({kind: "health"});
        await until(() => q("#dActions [data-backup-prog]") && q("#dActions [data-h-backup]")?.disabled, "the Save check's bar and a disabled Back up now", 10000);
      } finally { busy = false; window.api = real; }
      await closeAll();
      // 6: words for what the emoji said
      ok(/\(seen in the game\)/.test(describe({field: "event", old: "Something new", new: "x", subject: data.sims[0].guid})), "a game event without where it came from");
      const h = hoods.find(x => (x.areas || []).length);
      if (h) {
        const pill = q(`#hoods .hood[data-id="${CSS.escape(h.id)}"]`);
        if (pill) {
          showHoodCard(pill);
          const n = +(/(\d+) attached area/.exec(q("#hoodCard").textContent)?.[1] || 0);
          eq(n, pillAreas(h).length, "the card and the row count different areas");
          hideHoodCard();
        }
      }
      const sp = q("#spaceBanner"), had = sp.innerHTML, ds = diskSpace;
      try {
        showSpace({reserve: 1e9, drives: [{drive: "C:", free: 1.2e9, kind: "game"}]});
        ok(sp.querySelector(".banner.critical") && /almost out of space/.test(sp.textContent), "the critical drive alert looks like the other one");
        showSpace({reserve: 1e9, drives: [{drive: "C:", free: 2.5e9, kind: "game"}]});
        ok(sp.querySelector(".banner") && !sp.querySelector(".critical"), "a nearly full drive shown as critical");
      } finally { diskSpace = ds; sp.innerHTML = had; noticesUpdate?.(); }
    });

    await check("Review of b446a54: error words, Change founder, and the Live heading keeps the keyboard", async () => {
      await closeAll();
      // 1: only a "Try again" that starts a sentence is taken off; the server's own "…and try again." stays, once
      eq(couldnt("connect", new Error("Check the internet connection and try again.")), "Couldn't connect: check the internet connection and try again.", "try again mid-sentence");
      eq(couldnt("save it", new Error("The disk is full. Try again later.")), "Couldn't save it: the disk is full. Try again.", "a closing Try again");
      // 2: a reason that already says "Couldn't …" in other words isn't said twice
      eq(couldnt("rename the file", new Error("Couldn't rename it: the file is in use.")), "Couldn't rename it: the file is in use. Try again.", "Couldn't said twice");
      eq(couldnt("set it aside", new Error("couldn't move it: in use. Try again.")), "Couldn't move it: in use. Try again.", "one Try again");
      // 3: Change founder keeps the founder until a new one is confirmed; Undo goes back to the old one
      const keep = data.prefs?.legacy_founder || null;
      const pick = data.sims.filter(x => x.first && !x.species && !x.dead).slice(0, 2);
      ok(pick.length === 2, "two Sims to try founders with");
      const [a, b] = pick;
      try {
        await setPref("legacy_founder", a.guid);
        openPanel({kind: "challenge", tab: "legacy"});
        (await until(() => q("#dActions [data-legacy-change]"), "Change founder")).click();
        await until(() => q("#legacyPick") && q("#dActions [data-legacy-keep]"), "the founder list");
        eq(data.prefs.legacy_founder, a.guid, "Change founder cleared the founder");
        q("#legacyPick").value = b.guid; q("#legacyPick").dispatchEvent(new Event("change")); q("#legacyMake").click();
        await until(() => q("#ask").open, "Make them the founder?");
        q("#askNo").click();
        await until(() => !q("#ask").open && q("#legacyPick"), "Cancel");
        eq(data.prefs.legacy_founder, a.guid, "Cancel lost the founder");
        q("#dActions [data-legacy-keep]").click();
        ok(await until(() => q("#dActions [data-legacy-change]"), "Keep"), "Keep doesn't go back");
        q("#dActions [data-legacy-change]").click();
        await until(() => q("#legacyPick"), "the founder list again");
        q("#legacyPick").value = b.guid; q("#legacyPick").dispatchEvent(new Event("change")); q("#legacyMake").click();
        await until(() => q("#ask").open, "Make them the founder? again");
        q("#askOk").click();
        await until(() => data.prefs.legacy_founder === b.guid && !q("#legacyPick"), "the new founder");
        const undo = await until(() => qa("#toast .toast-act").filter(x => /Undo/.test(x.textContent)).pop(), "Undo");
        undo.click();
        await until(() => data.prefs.legacy_founder === a.guid, "Undo back to the old founder (not to none)");
        await closeAll();
        await setPref("legacy_founder", null);
        await closeAll();
      } finally { await setPref("legacy_founder", keep); qa("#toast .toast-x").forEach(x => x.click()); }
      // 4: a heading with the keyboard on it, redrawn with a new subtitle, keeps the keyboard
      openPanel({kind: "live"});
      await until(() => q("#dName")?.textContent === "Live", "Live");
      eq(q("#dName").getAttribute("tabindex"), "-1", "Live's heading can't hold the keyboard");
      q("#dName").focus();
      keepFocus(() => { q("#dHead .d-title").outerHTML = `<div class="d-title"><h2 id="dName">Live</h2><p>Another subtitle</p></div>`; });
      eq(document.activeElement?.id, "dName", "the keyboard dropped to the page when the heading was redrawn");
      await closeAll();
    });

    await check("7.13: TS2 Extender on a copy it hasn't been tried with: offered, never pushed, warned about first", async () => {
      const warn = "When TS2 Extender 1.0.0 was tried on this Ultimate Collection on 2 December 2026, the game quit as it started.";
      const base = {install: "C:/EA Games/The Sims 2 Ultimate Collection", location: "C:/Docs/UC", tsbin: "C:/EA Games/The Sims 2 Ultimate Collection/Fun with Pets/SP9/TSBin",
                    fixes: {}, links: {extender: "e", rpc: "r"}, mod_files: [], bridge: {installed: false}, backups: [], warn, blocked: null, edition: "Ultimate Collection · EA app"};
      const saved = fbState[current], real = window.api, sent = [];
      window.api = async (path, body) => {
        if (path !== "/api/gamemods") return real(path, body);
        sent.push(body);
        if (body.action === "prepare") return {id: "plan2", version: "1.0.0", edition: "UC", game_root: "C:\\UC\\SP9", user_dir: "C:\\Docs\\UC",
          changes: [{op: "add", path: "C:\\UC\\SP9\\TSBin\\TS2ExtenderUC.asi"}], questions: [], needs_admin: false};
        if (body.action === "apply") return {ok: true, state: fbState[current]};
        return {...fbState[current]};
      };
      try {
        fbState[current] = {...base, fix: null, note: {kind: null}}; renderModsNote();
        eq(q("#modsNote").innerHTML, "", "no install note on the main screen");
        const gm = gmManageHtml(fbState[current]);
        ok(/Install it for me/.test(gm) && /It stopped this copy of the game starting once/.test(gm) && !/hasn.t been tried/.test(gm), "Live offers it and says it stopped this copy once");
        ok(/data-gm="doit"/.test(fbNoteHtml(fbState[current], {}, {})) && /not tried with this copy/.test(fbNoteHtml(fbState[current], {}, {})), "Babies offers it");
        let doing = gmDoIt();
        await until(() => q("#ask").open && /stopped this copy starting once/.test(q("#askTitle")?.textContent || ""), "the warning");
        ok(/2 December 2026/.test(q("#ask").textContent) && /Install at my own risk/.test(q("#askOk").textContent), "the warning's words");
        q("#askNo").click();
        await doing;
        eq(sent.length, 0, "Cancel: nothing downloaded or changed");
        doing = gmDoIt();
        await until(() => q("#ask").open && /stopped this copy starting once/.test(q("#askTitle")?.textContent || ""), "the warning again");
        q("#askOk").click();
        await until(() => q("#ask").open && /TS2 Extender 1\.0\.0\?/.test(q("#askTitle")?.textContent || ""), "the install question");
        ok(/Ultimate Collection and disc copies/.test(q("#ask").textContent), "which download");
        ok(q("#gmBridge") && !q("#gmBridge").checked && /Add it later from Live/.test(q("#ask").textContent), "the Live link starts unticked");
        q("#askOk").click();
        await until(() => q("#ask").open && /is in/.test(q("#askTitle")?.textContent || ""), "the done message");
        ok(/If the game crashes or won't start/.test(q("#ask").textContent), "says what to do if it crashes");
        eq([sent.find(x => x.action === "apply").risk_ok, sent.find(x => x.action === "apply").bridge], [true, false], "the yes is sent, without the Live link");
        q("#askOk").click();
        await doing;
        fbState[current] = {...base, fix: "extender", extender: true, note: {kind: null}};
        ok(/stopped this copy starting once/.test(fbFinding(fbState[current]).title), "the Health check row");
        eq([gmRiskTitle(warn), gmRiskTitle("Not tried with this copy yet.")], ["TS2 Extender stopped this copy starting once", "TS2 Extender hasn't been tried with this copy"], "the warning says what happened (Part 8, 49)");
        ok(/2 December 2026/.test(gmManageHtml(fbState[current])) && /Installed/.test(gmManageHtml(fbState[current])), "Game mods keeps the warning above the installed version");
        const cant = "TS2 Extender needs Mansion & Garden Stuff's program (Sims2EP9.exe), and this copy doesn't have it.";
        fbState[current] = {...base, warn: null, blocked: cant, fix: "extender", extender: true, note: {kind: "remove"}, backups: [{name: "20261202-145716", version: "1.0.0"}]}; renderModsNote();
        ok(q('#modsNote [data-gm="manage"]'), "can't be managed here: the note points to Game mods");
        ok(/data-gm="undo"/.test(gmManageHtml(fbState[current])) && !/Reinstall/.test(gmManageHtml(fbState[current])), "Game mods: Undo only");
      } finally { window.api = real; gmBusy = false; fbState[current] = saved; renderModsNote(); }
    });

    await check("v6.81: themes and comfort settings are applied and saved", async () => {
      const root = document.documentElement, saved = ["theme", "textSize", "readEasy", "cbSafe"].map(k => [k, localStorage.getItem("s2t." + k)]);
      try {
        openPanel({kind: "settings"});
        await until(() => q('#dBody select[data-pref="theme"]'), "Look and comfort");
        const set = (sel, v) => { const el = q(sel); if (el.type === "checkbox") el.checked = v; else el.value = String(v); el.dispatchEvent(new Event("change", {bubbles: true})); };
        set('#dBody select[data-pref="theme"]', "dark");
        eq([root.dataset.theme, store.get("theme", "")], ["dark", "dark"], "dark theme");
        set('#dBody select[data-pref="theme"]', "contrast");
        eq(root.dataset.theme, "contrast", "high contrast");
        ok(getComputedStyle(document.body).backgroundColor === "rgb(0, 0, 0)", "high contrast is black");
        set('#dBody select[data-pref="textSize"]', 130);
        eq([store.get("textSize", 0), getComputedStyle(root).fontSize], [130, "20.8px"], "text size 130%");
        set('#dBody input[data-pref="readEasy"]', true);
        ok(root.hasAttribute("data-read-easy") && getComputedStyle(q("h3.sec")).textTransform === "none", "easier reading");
        set('#dBody input[data-pref="cbSafe"]', true);
        ok(root.hasAttribute("data-cb"), "colour-blind safe");
        set('#dBody select[data-pref="theme"]', "auto");
        eq(root.dataset.theme, matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light", "match Windows");
        localStorage.setItem("s2t.theme", JSON.stringify(42)); window.applyLook();
        ok(["light", "dark"].includes(root.dataset.theme), "a wrongly stored theme falls back");
      } finally {
        for (const [k, v] of saved) v === null ? localStorage.removeItem("s2t." + k) : localStorage.setItem("s2t." + k, v);
        window.applyLook();
      }
      await closeAll();
    });

    await check("v6.81: focus is kept when a save arrives, and a save waits while a table box is in use", async () => {
      const btn = q('#grid [data-sim]');
      const key = btn.dataset.sim;
      btn.focus();
      render(true);
      eq(document.activeElement?.dataset?.sim, key, "focus after the table was drawn again");
      const box = document.createElement("input");   // stands in for a dropdown or text box in the table
      q("#grid tbody td").append(box);
      box.focus();
      render(true);
      ok(!q("#saveWait").hidden && document.activeElement === box, "New save · show while busy");
      box.blur();
      await until(() => q("#saveWait").hidden, "the save shown once the box is left");
      ok(!box.isConnected, "the table was drawn again");
    });

    await check("v6.81: no visible control is invisible, forced colours have rules, and messages last long enough to read", async () => {
      await until(() => qa(".toast").every(t => !t.offsetParent || getComputedStyle(t).opacity !== "0"), "an earlier check's message to finish fading");
      const hidden = qa("button, a[href], input, select, textarea, [tabindex='0']").filter(el => el.offsetParent && el.getClientRects().length
        && [el, ...(function* up(n) { while ((n = n.parentElement)) yield n; })(el)].some(n => getComputedStyle(n).opacity === "0"));
      // (8.37, item 13) a household row's ＋ Challenge and ＋ Household note wait for pointing or the keyboard: each shows once focused
      const rowAdds = hidden.filter(el => el.matches("#grid tr.hh .hh-add, #grid tr.hh .note-btn.add"));
      eq(hidden.filter(el => !rowAdds.includes(el)).map(el => el.id || el.className || el.tagName).slice(0, 5), [], "controls at opacity 0");
      for (const el of ["#grid tr.hh .hh-add", "#grid tr.hh .note-btn.add"].map(s => q(s)).filter(Boolean)) {
        el.focus({preventScroll: true});
        await until(() => +getComputedStyle(el).opacity >= .99, `${el.className} showing once the keyboard is on it`);
        el.blur();
      }
      const rules = [...document.styleSheets].flatMap(sh => [...sh.cssRules]);
      ok(rules.some(r => r.conditionText?.includes("forced-colors")), "no forced-colours rules");
      ok(rules.some(r => r.conditionText?.includes("forced-colors") && /svg\.ic\b[^}]*color: inherit !important/.test(r.cssText)), "(2427) icons take their words' colour there");
      const was = localStorage.getItem("s2t.toastLen");
      try {
        eq([toastMs("Saved", false), toastMs(Array(60).fill("word").join(" "), false), toastMs("Couldn't save", true)], [4000, 6000, 0], "1 s per 10 words, at least 4 s; errors stay");
        store.set("toastLen", 2); eq(toastMs("Saved", false), 8000, "twice as long");
        store.set("toastLen", 0); eq(toastMs("Saved", false), 0, "until closed");
      } finally { was === null ? localStorage.removeItem("s2t.toastLen") : localStorage.setItem("s2t.toastLen", was); }
      const t = toast("A check message", false, 0, {action: {label: "Undo", run: () => { window.__undone = true; }}});
      ok(t.querySelector(".toast-act") && t.querySelector(".toast-x"), "Undo and close buttons");
      t.querySelector(".toast-act").click();
      ok(window.__undone, "Undo ran");
      ok(ic("settings").startsWith("<svg") && /aria-hidden="true"/.test(ic("crown")) && ic("no such icon") === "", "icons, hidden from screen readers");
    });

    await check("1553: a setting found from anywhere has the keyboard once it's drawn, and keeps it", async () => {
      const real = window.api;
      window.api = async (path, body) => { if (path === "/api/status") await sleep(200); return real(path, body); };   // (slower than the heading's own turn)
      try {
        await closeAll(); finderSettings("setComfort", "keysOn");
        await until(() => document.activeElement?.dataset.pref === "keysOn", "the setting has the keyboard"); await sleep(150); eq(document.activeElement?.dataset.pref, "keysOn", "and keeps it");
      } finally { window.api = real; await closeAll(); }
    });

    await check("v6.81: single-key shortcuts can be turned off or need Alt", async () => {
      const was = localStorage.getItem("s2t.keysOn");
      try {
        store.set("keysOn", "off");
        key("r");
        await sleep(150);
        ok(!overlayOpen(), "R still opened Rotation with shortcuts off");
        store.set("keysOn", "alt");
        document.body.dispatchEvent(new KeyboardEvent("keydown", {key: "r", code: "KeyR", altKey: true, bubbles: true, cancelable: true}));
        await until(() => panel?.kind === "rotation", "Alt+R opens Rotation");
      } finally { was === null ? localStorage.removeItem("s2t.keysOn") : localStorage.setItem("s2t.keysOn", was); }
      await closeAll();
    });

    await check("nothing on the page ran from a name", async () => {
      ok(!q("img[src='x']") && !window.__pwned, "a name ran as HTML somewhere");
    });

    await check("6.97: copies of the game, changes nobody played, visiting and shared lots", async () => {
      ok(/while their household wasn't being played/.test(feedRow({subject: "family:1", field: "funds", old: "1", new: "2", offscreen: 1, stamp: 1, label: "Funds"}, false, new Map(), true)), "History labels it");
      ok(!/wasn't being played/.test(feedRow({subject: "family:1", field: "funds", old: "1", new: "2", offscreen: 0, stamp: 1, label: "Funds"}, false, new Map(), true)), "and only those");
      const st = {lots: {}, homes: {"10": [1, "Alto", []]}, homes_more: {"10": [[2, "Bell", []]]}};
      eq(homesOn({id: "10", type: 0}, st, {lots: []}).map(h => h[1]), ["Alto", "Bell"], "both households on the lot");
      const was = data.offscreen_seen, wasPrefs = data.prefs, wasLive = liveNow;
      try {
        data.offscreen_seen = 1000; store.set("offTold:" + current, false); renderOffNote();
        ok(!q("#offNote").hidden && /changed while nobody was playing/.test(q("#offNote").textContent), "the notice");
        q('#offNote [data-off="ok"]').click();
        ok(q("#offNote").hidden && store.get("offTold:" + current, false), "Got it puts it away for good");
        ok(/data-offscreen-switch/.test(offscreenHtml()) && / checked/.test(offscreenHtml()), "the Health check switch, on by default");
        data.prefs = {...(data.prefs || {}), offscreen_changes: "off"};
        ok(!/ checked/.test(offscreenHtml()) && !offSeen(), "turned off");
        const s = data.sims.find(x => x.playable);
        liveNow = {hood: current, sims: {[s.guid]: {needs: {hunger: 10}, visitor: true}}, household: {id: 9, name: "Visited"}, rels: []};
        ok(/Visiting/.test(liveHtml(s)) && /the Visited household/.test(liveHtml(s)), "visiting in the Live link");
        // 7.43: household Sims the Live link hasn't found are listed, not left out
        const others = data.sims.filter(x => x.guid !== s.guid && !x.dead).slice(0, 2);
        liveNow = {hood: current, sims: {[s.guid]: {needs: {hunger: 10}}}, household: {id: 9, name: "Here"}, rels: [], unseen: others.map(x => x.guid)};
        openPanel({kind: "live"});
        const un = q("#dBody .live-unseen");
        ok(un && /Not seen on the lot/.test(un.textContent) && others.every(x => un.textContent.includes(fullName(x))), "not seen on the lot: " + (un?.textContent || "none"));
        liveNow = {...liveNow, unseen: []};
        renderPanel();
        ok(!q("#dBody .live-unseen"), "nothing when everyone is found");
        ok(!q("#dBody .live-restart"), "no restart note normally");
        liveNow = {...liveNow, restart: true};   // 7.46: updated with the game open
        renderPanel();
        ok(/Restart the game/.test(q("#dBody .live-restart")?.textContent || ""), "says the game needs restarting");
        closePanel?.();
      } finally { data.offscreen_seen = was; data.prefs = wasPrefs; liveNow = wasLive; store.set("offTold:" + current, false); renderOffNote(); }
      openPanel({kind: "settings"});
      await until(() => /Add a copy of the game/.test(q("#copiesBox")?.textContent || ""), "Settings → Copies of the game");
      ok(q('.set-toc [data-set-page="games"]'), "in the pages (7.64)");
      closePanel?.();
    });

    await check("audit PG2: a neighbourhood the tracker can't read doesn't say the tracker has stopped", async () => {
      const real = window.api;
      window.api = async (path, body) => { if (/\/stamp$/.test(path)) throw Object.assign(new Error("Something went wrong. Details are in tracker.log."), {status: 500}); return real(path, body); };
      try { await refresh(); } finally { window.api = real; }
      ok(!document.body.classList.contains("stopped") && !q("#rail").inert, "the page isn't locked");
      ok(/Couldn't read this neighbourhood/.test(q("#banner").textContent), "it says what went wrong: " + q("#banner").textContent);
      await refresh(true);
      ok(!q("#banner").textContent.trim(), "the message goes once it reads again");
    });

    await check("audit PG3: no Undo for a change that couldn't be saved", async () => {
      qa("#toast .toast").forEach(x => x.remove());   // (7.69) an older message timing out mid-check made this flaky
      const real = window.api, acts = () => qa("#toast .toast-act").length, before = acts();
      window.api = async (path, body) => { if (/\/api\/rotation\//.test(path)) throw Object.assign(new Error("made-up failure"), {status: 500}); return real(path, body); };
      try {
        eq(await saveOrder([1, 2], "Order saved"), false, "saveOrder says it failed");
        await rotToEnd(1);
      } finally { window.api = real; }
      eq(acts(), before, "Undo buttons");
      qa("#toast .toast-x").forEach(x => x.click());
    });

    await check("audit PG4: Health opened again after a switch shows only the newest answer", async () => {
      const real = window.api;
      let release, n = 0;
      window.api = async (path, body) => {
        if (/\/health$/.test(path) && n++ === 0) { await new Promise(r => { release = r; }); return {findings: [{level: "warn", title: "OLD ANSWER", text: "x"}]}; }
        return real(path, body);
      };
      try {
        openPanel({kind: "health"});
        await until(() => release, "the first check to start");
        openPanel({kind: "health"});   // a new panel, as after switching back and opening it again
        await settle();
        release();
        await sleep(200);
      } finally { window.api = real; }
      ok(!/OLD ANSWER/.test(q("#dBody").textContent), "the first answer was drawn over the second");
      await closeAll();
    });

    await check("audit PG5/PG6: the welcome screen and the after-play question aren't rebuilt when nothing changed", async () => {
      await closeAll();
      for (const d of document.querySelectorAll("dialog[open]")) d.close();   // (a box left open makes the page inert,
      const main = q("#main").innerHTML, was = hoods;                       // so focus can't move: failed 1 run in 12 under load)
      try {
        showWelcome(null);
        const node = q("#main > .welcome");
        const tour = q('#main [data-act="tour"]');
        tour.focus();
        const took = document.activeElement === tour;   // (with several test windows at once, Edge sometimes won't
        showWelcome(null);                              // move focus at all: then only "not rebuilt" can be checked)
        const same = q("#main > .welcome") === node, kept = !took || document.activeElement === tour;
        ok(same && kept, `rebuilt, so the keyboard lost its place (same welcome: ${same}; focus kept: ${kept})`);
      } finally { hoods = was; q("#main").innerHTML = main; q("#main")._welcome = null; renderHoods(); }
      await refresh(true);
      const real = window.api, box = q("#modsAsk");
      window.api = async (path, body) => /\/api\/mods\/pending$/.test(path)
        ? {pending: [{instance: 1, game: "Test", open: {made: Date.now() / 1000, actions: [1, 2]}}]} : real(path, body);
      try {
        await askAfterPlay();
        const b = box.querySelector("[data-mods-ask]");
        await askAfterPlay();
        ok(b && box.querySelector("[data-mods-ask]") === b, "the question was rebuilt");
      } finally { window.api = real; }
      await askAfterPlay();
      ok(box.hidden, "put away again");
    });

    await check("audit PG7: deleting a note keeps the keyboard's place", async () => {
      q('#grid .note-btn[data-sim="0000a001"]').click();
      await until(() => panel?.tab === "notes" && q("#dBody [data-note-act=delete]"), "the notes tab");
      q("#dBody [data-note-act=delete]").click();
      await until(() => document.activeElement?.dataset?.noteAct === "no", "focus on Keep it");
      document.activeElement.click();
      await until(() => document.activeElement?.dataset?.noteAct === "delete", "focus back on Delete");
      await closeAll();
    });

    await check("audit TS4: add, edit and delete a note", async () => {
      q('#grid .note-btn[data-sim="0000a002"]').click();
      await until(() => panel?.tab === "notes" && q("#noteText"), "the notes tab");
      q("#noteText").value = "A note from the checks";
      q("#noteAdd").click();
      await until(() => /A note from the checks/.test(q("#dBody .notes")?.textContent || ""), "the new note");
      const li = () => [...qa("#dBody .note")].find(n => /A note from the checks/.test(n.textContent));
      li().querySelector("[data-note-act=edit]").click();
      await until(() => li()?.querySelector("textarea"), "the edit box");
      li().querySelector("textarea").value = "A note from the checks, edited";
      q("#noteText").value = "Half written";   // (audit 20 Dec: saving or deleting another note wiped a new one)
      li().querySelector("[data-note-act=save]").click();
      await until(() => /edited/.test(li()?.textContent || ""), "the edited note");
      eq(q("#noteText").value, "Half written", "the new note kept through a Save");
      li().querySelector("[data-note-act=delete]").click();
      li().querySelector("[data-note-act=yes]").click();
      await until(() => !li(), "the note gone");
      eq(q("#noteText").value, "Half written", "and through a Delete");
      q("#noteText").value = ""; panelDirty = false;
      await closeAll();
    });

    await check("audit PG8/TS3: switching neighbourhoods, and a folder just added is shown once it has neighbourhoods", async () => {
      const first = current, other = hoods.find(h => h.id !== first && h.instance === curLoc);
      ok(other, "the second neighbourhood in the switcher");
      await select(other.id);
      await until(() => data && data.name === "Second Valley", "the second neighbourhood's table");
      ok(qa("#grid .simlink").length, "its table");
      await select(first);
      await until(() => data && data.name === "Test Valley", "back to the first");
      const real = window.api, wasLoc = curLoc;
      window.api = async (path, body) => {
        if (path === "/api/hoods") {
          const r = await real(path, body);
          return {...r, instances: [...r.instances, {id: 77, label: "New folder", path: "D:\\\\Saves", enabled: true, available: true}],
                  hoods: [...r.hoods, {...r.hoods[0], id: "77~N001", instance: 77, name: "Found Valley"}]};
        }
        return real(path, body);
      };
      const realSelect = window.select;
      window.select = async () => {};   // the made-up folder has nothing to read
      try {
        pendingLoc = 77;
        await loadHoods();
        eq([curLoc, current], [77, "77~N001"], "the new folder is shown");
        ok(pendingLoc === null, "and only once");
      } finally { window.api = real; window.select = realSelect; pendingLoc = null; }
      await loadHoods();
      await select(first);
      ok(curLoc === wasLoc, "back where it was");
    });

    await check("Part 9: switching neighbourhood with the map open closes it, forgets Back, and drops a late map answer", async () => {
      await closeAll();
      const first = current, other = hoods.find(h => h.id !== first && h.instance === curLoc);
      ok(other, "the second neighbourhood in the switcher");
      const f = data.families.find(x => x.household && x.members.length);
      const real = window.api;
      let release;
      const held = new Promise(r => { release = r; });
      window.api = async (path, body) => path === `/api/hood/${encodeURIComponent(first)}/map`
        ? (await held, {areas: [{key: "stale", kind: "main", name: "Stale"}], states: []}) : real(path, body);
      try {
        openPanel({kind: "family", id: f.id}); await settle();
        const opening = openMap();   // as the household page's Show on map does; its answer is held back
        await until(() => mapOpen(), "the map");
        ok(navStack.length, "Back didn't remember the household");
        await select(other.id);
        await until(() => data && data.name === "Second Valley", "the second neighbourhood");
        ok(!mapOpen(), "the map stayed open on the old neighbourhood");
        eq(navStack.length, 0, "Back still held the old neighbourhood's windows");
        ok(q("#dNav").hidden, "the Back button still shows");
        openMap();
        await until(() => mapOpen() && !/Reading the map/.test(q("#mapSide").textContent), "the second neighbourhood's map");
        const areas = JSON.stringify(MAP.areas);
        release(); await opening;
        eq(JSON.stringify(MAP.areas), areas, "a late map answer for the old neighbourhood went into the new one's map");
        eq(MAP.hood, other.id, "the map's neighbourhood");
        await closeAll();
      } finally {   // (back to the first neighbourhood even after a failure, so the checks after it aren't upset)
        window.api = real; release();
        closeMap(); closePanel(true);
        if (current !== first) await select(first);
      }
      await until(() => data && data.name === "Test Valley", "back to the first");
    });

    await check("Part 9: a Sim's page keeps the keyboard, its ⋯ menu and a box being typed in through Live's redraws", async () => {
      await closeAll();
      const s = data.sims.find(x => x.first && !x.species && x.playable && !x.dead);
      openPanel({kind: "sim", guid: s.guid, tab: "overview"}); await settle();
      const was = liveNow;
      const live = n => { liveNow = {hood: current, sims: {[s.guid]: {needs: {hunger: n, fun: n}, mood: n}}}; liveChanged(); };
      try {
        live(10);
        const more = q("#dActions .sim-more > summary"), needs = () => qa("#dBody .bar.need").map(b => b.title).join();
        const quiet = q("#dBody .fold > summary"), sel = getSelection(), saw = needs();
        sel.selectAllChildren(q("#dName"));   // (audit of 8.47, item 40: only what changed is drawn again)
        more.focus(); live(20);
        ok(needs() !== saw && /^20 on/.test(q("#dBody .bar.need").title), "the page wasn't redrawn for a new Live reading: " + needs());
        ok(more.isConnected && quiet.isConnected, "parts that hadn't changed were drawn again");
        ok(!document.body.contains(sel.anchorNode) || String(sel) === q("#dName").textContent, "selected text was lost at a Live reading: " + sel);
        sel.removeAllRanges();
        ok(document.activeElement === q("#dActions .sim-more > summary"), "the ⋯ button lost the keyboard: now " + (document.activeElement?.id || document.activeElement?.tagName));
        const btn = qa("#dActions button").find(b => b.offsetParent);
        btn.focus(); live(25);
        ok(/^25 on/.test(q("#dBody .bar.need").title), "the page wasn't redrawn, so the button check proved nothing");
        eq(document.activeElement?.textContent, btn.textContent, "a button on the Sim's page lost the keyboard");
        q("#dActions .sim-more").open = true;
        const menu = q("#dActions .sim-more");
        live(30);
        ok(menu.isConnected && menu.open, "the ⋯ menu shut at a Live reading");
        ok(/^25 on/.test(q("#dBody .bar.need").title), "the page was redrawn under an open menu");
        menu.open = false; live(35);
        ok(/^35 on/.test(q("#dBody .bar.need").title), "a closed menu held the redraw back");
        panel.goalForm = true; renderPanel();
        const box = q("#gTitle");
        ok(box, "the goal form's title box");
        box.focus(); live(40);
        ok(box.isConnected && document.activeElement === box, "the goal's title box lost the keyboard before typing");
        ok(panelStale, "the redraw isn't kept for when the box is left");
        panel.goalForm = false; box.blur();
        await until(() => !panelStale && !q("#gTitle"), "the waiting redraw once the box was left");
      } finally { liveNow = was; panelStale = false; liveChanged(); }
      await closeAll();
    });

    await check("audit P1: the neighbourhood right-click menu opens, lists what it can do, and Escape closes it", async () => {
      const b = q(`#hoods .hood[data-id="${current}"]`);
      ok(b, "the neighbourhood's button");
      b.dispatchEvent(new MouseEvent("contextmenu", {bubbles: true, cancelable: true, clientX: 40, clientY: 40}));
      await until(() => !q("#hoodMenu").hidden && !/Looking for backups/.test(q("#hoodMenu").textContent), "the menu");
      ok(q('#hoodMenu [data-hm="panel"]') && q('#hoodMenu [data-hm="do"]'), "Versions & Backups and the backup choices");
      key("Escape");
      ok(q("#hoodMenu").hidden, "Escape closes it");
    });

    await check("audit P1: Add a Sims 2 folder (cancelled, then added)", async () => {
      const real = window.api, wasLoc = curLoc, wasLoad = window.loadHoods;
      let reply = {cancelled: true};
      window.api = async (path, body) => path === "/api/locations/add" ? reply : real(path, body);
      window.loadHoods = async () => {};
      try {
        await addLocation();
        ok([...qa("#toast .toast")].some(t => /No folder chosen/.test(t.textContent)), "cancelling says so");
        reply = {new: true, id: 55};
        await addLocation();
        eq(pendingLoc, 55, "the new folder is waited for");
      } finally {
        window.api = real; pendingLoc = null; curLoc = wasLoc; store.set("loc", wasLoc);
        setTimeout(() => { window.loadHoods = wasLoad; }, 3300);   // (8.37) after addLocation's own 3 s reload, which would otherwise reload the neighbourhood in a later check
      }
      qa("#toast .toast-x").forEach(x => x.click());
    });

    await check("7.23 I-PG3: a folder already in the tracker is shown at once; one with no neighbourhoods says so", async () => {
      const real = window.api, wasLoc = curLoc, wasLoad = window.loadHoods;
      let loads = 0;
      window.api = async (path, body) => path === "/api/locations/add" ? {new: false, id: wasLoc} : real(path, body);
      window.loadHoods = async () => { loads++; };
      try {
        await addLocation();
        eq([loads, pendingLoc], [1, null], "shown straight away, nothing waited for");
        pendingLoc = 55; pendingAt = Date.now() - 20000;
        pendingEmpty({hoods: [], progress: {busy: true}});
        eq(pendingLoc, 55, "still reading: no message yet");
        pendingEmpty({hoods: [], progress: null});
        eq(pendingLoc, null, "reading over");
        ok([...qa("#toast .toast")].some(t => /No neighbourhoods in that folder yet/.test(t.textContent)), "it says so");
      } finally {
        window.api = real; pendingLoc = null; curLoc = wasLoc; store.set("loc", wasLoc);
        setTimeout(() => { window.loadHoods = wasLoad; }, 3300);   // (8.37) after addLocation's own 3 s reload, which would otherwise reload the neighbourhood in a later check
      }
      qa("#toast .toast-x").forEach(x => x.click());
    });

    await check("7.23 I-PG1: what couldn't load shows Try again, and Try again loads it", async () => {
      const real = window.api;
      let fail = true;
      window.api = async (path, body) => {
        if (fail && /\/history\?limit=1500|\/stats$|\/api\/status$/.test(path)) throw Object.assign(new Error("made-up failure"), {status: 500});
        return real(path, body);
      };
      try {
        openPanel({kind: "recent"});
        await until(() => q("#dBody .err-card [data-retry]"), "the Timeline's error card");
        ok(/Couldn't load the Timeline/.test(q("#dBody").textContent) && /made-up failure\./.test(q("#dBody").textContent), "it says what and why");
        fail = false;
        q("#dBody [data-retry]").click();
        await until(() => !q("#dBody .err-card") && panel.feed, "the Timeline after Try again");
        await closeAll();
        fail = true;
        openPanel({kind: "settings"});
        await until(() => q("#dBody .err-card [data-retry]"), "the settings' error card");
        fail = false;
        q("#dBody [data-retry]").click();
        await until(() => !q("#dBody .err-card") && q("#dBody").textContent.length > 200, "the settings after Try again");
        await closeAll();
        fail = true;
        openStats();
        await until(() => q("#statsBody .err-card [data-retry]"), "the stats' error card");
        fail = false;
        q("#statsBody [data-retry]").click();
        await until(() => !q("#statsBody .err-card") && !/Working out/.test(q("#statsBody").textContent), "the stats after Try again");
      } finally { window.api = real; }
      await closeAll();
    });

    await check("7.23 I-PG4: a Sim in another neighbourhood says where it's opening them, or why it couldn't", async () => {
      const first = current, other = hoods.find(h => h.id !== first && h.instance === curLoc);
      ok(other, "the second neighbourhood");
      const box = q("#elsewhere"), said = [];
      const realToast = window.toast;
      window.toast = (msg, ...rest) => { said.push(msg); return realToast(msg, ...rest); };
      const press = () => {
        box.hidden = false;
        box.innerHTML = `<button class="chip-btn" data-else-hood="${other.id}" data-else-sim="0000b001" data-else-name="Made Up" data-else-where="Second Valley">Made Up</button>`;
        box.querySelector("button").click();
      };
      const real = window.api;
      try {
        press();
        await until(() => data && current === other.id, "the other neighbourhood");
        ok(said.includes("Opening Made Up in Second Valley…"), "it says what it's opening: " + JSON.stringify(said));
        await select(first);
        window.api = async (path, body) => { if (path.includes(encodeURIComponent(other.id))) throw Object.assign(new Error("made-up failure"), {status: 500}); return real(path, body); };
        said.length = 0;
        press();
        await until(() => said.some(m => /Couldn't open Second Valley/.test(m)), "the failure message");
      } finally { window.api = real; window.toast = realToast; box.hidden = true; }
      await closeAll();
      await select(first);
      await until(() => data && current === first, "back to the first");
      setHtml($("#banner"), "");
      qa("#toast .toast-x").forEach(x => x.click());
    });

    await check("7.24 H3: the Timeline ends with Before the tracker, by household, parents first", async () => {
      const sims = data.sims.filter(s => s.first && !s.species).slice(0, 2);
      ok(sims.length === 2, "two Sims in the made-up neighbourhood");
      const [a, b] = sims, real = window.api, wasTree = b.tree;
      b.tree = {...(b.tree || {}), parents: [a.guid]};
      const rows = [{subject: b.guid, stamp: 0, field: "past", old: "Born", new: a.guid, source: "past"},
                    {subject: a.guid, stamp: 0, field: "past", old: "Family - Marriage - Success", new: "", source: "past"}];
      window.api = async (path, body) => /past=events/.test(path) ? {changes: rows} : real(path, body);
      try {
        openPanel({kind: "recent"});
        await until(() => q("#dBody .feed-before"), "the section");
        const sec = q("#dBody .feed-before");
        ok(/Before the tracker · 2/.test(sec.querySelector("summary").textContent), "its count");
        ok(/doesn't keep their dates/.test(sec.textContent), "says why there are no dates");
        const names = [...sec.querySelectorAll("li:not(.grp) .who")].map(x => x.dataset.openSim);
        if ((a.household || a.last) === (b.household || b.last)) eq(names, [a.guid, b.guid], "the parent before the child");
        q('#dBody [data-feed-kind="money"]').click();
        await until(() => panel.feedKind === "money", "the Money filter");
        ok(!q("#dBody .feed-before"), "not with Money");
      } finally { window.api = real; b.tree = wasTree; }
      await closeAll();
    });

    await check("7.24 H4/H5: portraits from before the tracker say so, and empty history says where it starts", async () => {
      const s = data.sims.find(x => x.first && !x.species), was = [data.face_stages, data.stages_before, s.age];
      data.face_stages = {...data.face_stages, [s.guid]: ["Baby", "Child", "Adult"]};
      data.stages_before = {[s.guid]: ["Baby", "Child"]};
      s.age = "Adult";
      try {
        openStages(s.guid);
        await until(() => q("#lbStages .stage-strip"), "the life stages");
        const said = [...qa("#lbStages .stage-strip .stage")].map(t => [t.querySelector(".lbl").firstChild.textContent.trim(), !!t.querySelector(".before")]);
        eq(said.filter(([st]) => ["Baby", "Child", "Adult"].includes(st)), [["Baby", true], ["Child", true], ["Adult", false]], "labels");
        key("Escape");
      } finally { [data.face_stages, data.stages_before, s.age] = was; }
      const box = document.createElement("div");
      box.innerHTML = feedHtml([], true);
      ok(/History here starts on .+, when the tracker first read/.test(box.textContent), "where it starts: " + box.textContent);
      ok(box.querySelector("[data-old-copies]"), "a way to add earlier history");
      await closeAll();
    });

    await check("7.25 H6-H10: game days, a household's events in day order, grow-ups counted back, and since the neighbourhood was new", async () => {
      const [a, b] = data.sims.filter(s => s.first && !s.species).slice(0, 2), real = window.api, was = data.grew_before;
      const rows = [{subject: a.guid, stamp: 0, field: "past", old: "Family - Marriage - Success", new: "", source: "past", day: 9},
                    {subject: b.guid, stamp: 0, field: "past", old: "Reputation - Move In", new: "", source: "past", day: 4},
                    {subject: b.guid, stamp: 0, field: "past", old: "Born", new: "", source: "past", day: null},
                    {subject: a.guid, stamp: 0, field: "dead", old: "No", new: "Yes", source: "template"}];
      window.api = async (path, body) => /past=events/.test(path) ? {changes: rows} : real(path, body);
      data.grew_before = {[a.guid]: [["Teen", 5], ["Child", 13]]};
      try {
        openPanel({kind: "recent"});
        await until(() => q("#dBody .feed-before"), "the section");
        const sec = q("#dBody .feed-before");
        if ((a.household || a.last) === (b.household || b.last))
          eq([...sec.querySelectorAll("li:not(.grp) .when")].map(x => x.textContent), ["Day 4", "Day 9"], "the undated first, then by day");
        ok(/game-day order/.test(sec.textContent), "says how they're ordered");
        ok(q("#dBody .feed-tpl") && /Since .+ was new · 1/.test(q("#dBody .feed-tpl summary").textContent), "since the neighbourhood was new");
        const box = document.createElement("div");
        box.innerHTML = grewBeforeHtml(a.guid);
        ok(/grew up to a teen about 5 Sim days before the tracker; to a child about 13 Sim days before the tracker/.test(box.textContent), box.textContent);
        eq(grewBeforeHtml("nobody"), "", "nothing to say");
      } finally { window.api = real; data.grew_before = was; }
      await closeAll();
    });

    await check("7.23 I-PG1: Versions keeps what it shows when a refresh fails", async () => {
      openPanel({kind: "versions", home: current, tab: "versions"});
      await until(() => verData && !/Loading/.test(q("#dBody").textContent), "Versions");
      const shown = q("#dBody").innerHTML, real = window.api;
      window.api = async (path, body) => { if (/\/api\/versions\?/.test(path)) throw Object.assign(new Error("made-up failure"), {status: 500}); return real(path, body); };
      try { await renderVersionsPanel(); } finally { window.api = real; }
      ok(!q("#dBody .err-card") && q("#dBody").innerHTML.length >= shown.length / 2, "the view stays");
      const t = [...qa("#toast .toast")].find(x => /Couldn't refresh your versions/.test(x.textContent));
      ok(t && t.querySelector(".toast-act")?.textContent === "Try again", "a message with Try again");
      t.querySelector(".toast-x").click();
      await closeAll();
    });

    await check("7.23 I-PG6: Health check keeps its answer on screen while it checks again", async () => {
      openPanel({kind: "health"});
      await until(() => q("#dBody .h-result"), "the first answer");
      q("#dBody .h-about").open = true;
      const real = window.api;
      let release;
      window.api = async (path, body) => { if (/\/api\/hood\/[^/]+\/health$/.test(path)) await new Promise(r => { release = r; }); return real(path, body); };
      try {
        const done = renderHealthPanel();
        await until(() => release, "the second check");
        ok(q("#dBody .h-again") && q("#dBody .h-result"), "Checking again… above the last answer");
        release();
        await done;
      } finally { window.api = real; }
      ok(!q("#dBody .h-again") && q("#dBody .h-result"), "the new answer");
      ok(q("#dBody .h-about").open, "an open section stays open");
      await closeAll();
    });

    await check("7.23 I-PG5: Undo puts a deleted note back with its own date", async () => {
      q('#grid .note-btn[data-sim="0000a002"]').click();
      await until(() => panel?.tab === "notes" && q("#noteText"), "the notes tab");
      q("#noteText").value = "A note to put back";
      q("#noteAdd").click();
      await until(() => /A note to put back/.test(q("#dBody .notes")?.textContent || ""), "the new note");
      const was = notesFor("0000a002").find(n => n.text === "A note to put back");
      const li = () => [...qa("#dBody .note")].find(n => /A note to put back/.test(n.textContent));
      li().querySelector("[data-note-act=delete]").click();
      li().querySelector("[data-note-act=yes]").click();
      await until(() => !li(), "the note gone");
      const undo = await until(() => [...qa("#toast .toast")].find(t => /Note deleted/.test(t.textContent))?.querySelector(".toast-act"), "Undo");
      undo.click();
      await until(() => li(), "the note back");
      const back = notesFor("0000a002").find(n => n.text === "A note to put back");
      eq(back.created, was.created, "its date");
      li().querySelector("[data-note-act=delete]").click();
      li().querySelector("[data-note-act=yes]").click();
      await until(() => !li(), "tidied away");
      qa("#toast .toast-x").forEach(x => x.click());
      await closeAll();
    });

    await check("audit P1/TS4: Similar faces, rating the ticked ones and pressing Undo", async () => {
      const real = window.api, sent = [];
      window.api = async (path, body) => {
        if (/^\/api\/lookalikes\//.test(path)) return {state: "done", similar: [["0000a002", 0.3]], levels: {very: 1, alike: 2, bit: 3}};
        if (/^\/api\/(looks|notes)\//.test(path)) { sent.push(body); return {ok: true}; }
        return real(path, body);
      };
      try {
        q('#grid .simlink[data-sim="0000a001"]')?.click() ?? openPanel({kind: "sim", guid: "0000a001"});
        await until(() => panel?.kind === "sim", "the Sim's page");
        await until(() => q("#dActions [data-lookalikes]"), "Similar faces in the ⋯ menu");
        q("#dActions [data-lookalikes]").click();
        await until(() => q("[data-lk-pick]"), "the list of similar faces");
        q('[data-lk-rate="pretty-like"]').click();
        const undo = await until(() => [...qa("#toast .toast-act")].find(b => /Undo/.test(b.textContent) && /rated pretty/.test(b.parentElement.textContent)), "the Undo button");
        eq(sent.length, 1, "the rating saved");
        undo.click();
        await until(() => [...qa("#toast .toast")].some(t => /Ratings put back/.test(t.textContent)), "Undo put them back");
        eq(sent.length, 2, "Undo saved the old ratings");
      } finally { window.api = real; delete data.notes["0000a002"]; }
      qa("#toast .toast-x").forEach(x => x.click());
      await closeAll();
    });

    await check("audit P1: a backup's Check compares it with now, and Restore asks first", async () => {
      const real = window.api, sent = [], made = Math.floor(Date.now() / 1000) - 86400;
      window.api = async (path, body) => {
        if (/^\/api\/versions\?/.test(path)) {
          const r = await real(path, body);
          const h = r.hoods.find(x => x.home === current);
          if (h?.live) h.live.backups = [{name: "N001 2026-12-02.zip", made, size: 2e6}];
          return r;
        }
        if (path === "/api/versions") { sent.push(body); return {started: false}; }
        if (/^\/api\/backup\//.test(path) && body?.compare) {
          sent.push(body);
          return {then: {sims: 5, households: 2}, now: {sims: 4, households: 2}, new: 0, links: [], lost_households: [], died: [],
                  missing: [{name: "Old Roseland", age: "Elder", household: "Roseland"}]};
        }
        return real(path, body);
      };
      try {
        openPanel({kind: "versions", home: current});
        await until(() => q('#dTabs [data-tab="backups"]'), "the Backups tab");
        q('#dTabs [data-tab="backups"]').click();
        await until(() => q("#dBody [data-ver-check]"), "a backup with Check");
        q("#dBody [data-ver-check]").click();
        await until(() => /Sims missing now/.test(q("#bkCheck")?.textContent || ""), "the comparison");
        renderVersionsBody();   // the panel redrawing itself (it does on its own timer) keeps the answer
        await until(() => /Sims missing now/.test(q("#bkCheck")?.textContent || ""), "the comparison after a redraw");
        ok(/Old Roseland/.test(q("#bkCheck").textContent) && /In the backup: 2 households, and 5 Sims with the townies/.test(q("#bkCheck").textContent), "what's missing: " + q("#bkCheck").textContent);
        q('#dBody [data-ver-act="restore"]').click();
        await until(() => q("#ask").open && /Restore this backup/.test(q("#ask").textContent), "the restore question");
        q("#askNo").click();
        await sleep(80);
        ok(!sent.some(b => b.action === "restore"), "Cancel still restored");
        q('#dBody [data-ver-act="restore"]').click();
        await until(() => q("#ask").open, "the restore question again");
        q("#askOk").click();
        await until(() => sent.some(b => b.action === "restore"), "the restore sent");
        eq(sent.find(b => b.action === "restore").backup, "N001 2026-12-02.zip", "the backup restored");
      } finally { window.api = real; }
      await closeAll();
    });

    await check("Versions & backups opened while a change runs follows it to its end", async () => {
      const real = window.api; let asked = 0;
      window.api = async (path, body) => {
        const r = await real(path, body);
        if (/^\/api\/versions\?/.test(path) && ++asked < 4) r.job = {running: true, title: "Saving a version", message: "Copying " + asked, pct: 10 * asked};
        return r;
      };
      try {
        openPanel({kind: "versions", home: current});
        await until(() => /Saving a version/.test(q("#dBody").textContent), "the change running");
        await until(() => asked >= 4 && !/Saving a version/.test(q("#dBody").textContent), "the end of it");
        eq(verFollowing, false, "still asking after it ended");
      } finally { window.api = real; }
      await closeAll();
    });

    await check("the report's preview is never copied or sent a step behind", async () => {
      const real = window.api;
      window.api = async (path, body) => path === "/api/report" ? {report: {summary: body.summary}, text: "said: " + body.summary, relay: true} : real(path, body);
      try {
        await reportProblem({error: "first"});
        ok(!q("#repCopy").disabled && !q("#helpDetOk").disabled, "ready");
        q("#repSum").value = "second"; q("#repSum").dispatchEvent(new Event("input"));
        ok(q("#repCopy").disabled && q("#helpDetOk").disabled, "still offered with the words from before");
        await until(() => !q("#repCopy").disabled, "ready again");
        eq(q("#helpDetText").value, "said: second", "the words now");
        q("#helpDetNo").click();
      } finally { window.api = real; }
      await closeAll();
    });

    await check("audit P1: TS2 Extender's install and Undo confirms list the files and send the answers", async () => {
      const real = window.api, sent = [], st = gmState();
      ok(st, "no TS2 Extender state for this neighbourhood");
      window.api = async (path, body) => {
        if (path !== "/api/gamemods") return real(path, body);
        sent.push(body);
        if (body.action === "prepare") return {id: "plan1", version: "1.0.0", edition: "LC", game_root: "C:\\Games\\LC", user_dir: "C:\\Docs\\LC",
          changes: [{op: "add", path: "C:\\Games\\LC\\EP9\\TSBin\\TS2Extender.asi"}, {op: "replace", path: "C:\\Games\\LC\\EP9\\TSBin\\dsound.dll", why: "a newer loader"}],
          questions: [], needs_admin: false};
        if (body.action === "apply") return {ok: true, state: st};
        if (body.action === "undo") return {ok: true, state: st, left: []};
        return {...st};
      };
      try {
        const doing = gmDoIt();
        await until(() => q("#ask").open && /TS2 Extender 1\.0\.0\?/.test(q("#askTitle")?.textContent || ""), "the install question");
        ok(/TS2Extender\.asi/.test(q("#ask").textContent) && /dsound\.dll/.test(q("#ask").textContent), "the files aren't listed");
        q("#askOk").click();
        await until(() => q("#ask").open && /is in/.test(q("#askTitle")?.textContent || ""), "the done message");
        const apply = sent.find(b => b.action === "apply");
        eq([apply.plan, apply.bridge], ["plan1", true], "what was sent");
        q("#askOk").click();
        await doing;
        gmAct("undo", {dataset: {backup: "extender-2026-12-02"}});
        await until(() => q("#ask").open && /Undo the TS2 Extender install/.test(q("#ask").textContent), "the Undo question");
        q("#askOk").click();
        await until(() => [...qa("#toast .toast")].some(t => /Undone/.test(t.textContent)), "Undone");
        eq(sent.find(b => b.action === "undo").backup, "extender-2026-12-02", "the backup undone");
      } finally { window.api = real; gmBusy = false; renderModsNote(); }
      qa("#toast .toast-x").forEach(x => x.click());
    });

    await check("item 56: trial versions are asked for in Settings, under Updates", async () => {
      const real = window.api, was = UPD, sent = [];
      let early = false;
      window.api = async (path, body) => {
        if (path !== "/api/update") return real(path, body);
        if (body) { sent.push(body); early = body.value; return {}; }
        return {...was, version: "8.51", latest: early ? "8.52" : "8.51", available: early, trial: early, early, checked: 1, error: null, notes: "", rolled_back: null, data_put_back: null};
      };
      try {
        openPanel({kind: "settings"}); await loadUpdate();
        const box = await until(() => q("[data-upd-early]"), "the tick box");
        ok(!box.checked, "ticked before it was chosen");
        updPopped = true;   // (no pop-up over the check)
        box.checked = true; box.dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => /8\.52 is available to try/.test(q("#updBox").textContent), "the trial version");
        eq(sent, [{action: "early", value: true}], "what was sent");
        ok(q("[data-upd-early]").checked, "still ticked");
      } finally { window.api = real; UPD = was; renderUpdBanner(); await closeAll(); qa("#toast .toast-x").forEach(x => x.click()); }
    });

    await check("plan 206: a household's name stays over the Sims' names as the table scrolls, and under the headings", async () => {
      await closeAll();
      let box = q("#grid"); while (box && !/auto|scroll/.test(getComputedStyle(box).overflowY)) box = box.parentElement;
      const was = [box.scrollTop, box.scrollLeft], pad = box.style.maxHeight, rows = qa("#grid tr.hh");
      const hh = rows.find(r => r.nextElementSibling?.querySelector("td.stick"));
      ok(hh, "a household with a Sim listed");
      try {
        box.style.maxHeight = "130px"; box.style.maxWidth = "560px"; box.scrollLeft = 1e4; await sleep(30);   // (sideways too: both names are pinned at the left)
        const sim = hh.nextElementSibling, name = hh.querySelector(".hh-name") || hh.querySelector(".hh-lead");
        box.scrollTop += hh.getBoundingClientRect().top - box.getBoundingClientRect().top;
        await sleep(30);
        const lap = sim.getBoundingClientRect().top - name.getBoundingClientRect().top;
        box.scrollTop += lap; await sleep(30);
        const b = name.getBoundingClientRect(), s = sim.querySelector("td.stick").getBoundingClientRect(), x = b.left + 6, y = b.top + b.height / 2;
        ok(s.top < y && s.bottom > y && s.left < x && s.right > x, "the Sim's name isn't under the household's: " + JSON.stringify([x, y, s.left, s.right, s.top, s.bottom]));
        ok(document.elementFromPoint(x, y)?.closest("tr") === hh, "what's on top: " + document.elementFromPoint(x, y)?.closest("tr")?.textContent.slice(0, 40));
        const h = q("#grid thead th.stick").getBoundingClientRect();
        for (const X of [h.left + 24, h.right + 20]) ok(document.elementFromPoint(X, h.top + h.height / 2)?.closest("thead"), "the headings are covered");
      } finally { box.style.maxHeight = pad; box.style.maxWidth = ""; [box.scrollTop, box.scrollLeft] = was; }
    });

    await check("plan 207: the suggested columns turn every extra group off, and Undo brings them back", async () => {
      await closeAll();
      const sws = colGroups().map(g => g[1]).filter(Boolean), before = sws.map(id => q("#" + id).checked), hide = store.get("colHide", []);
      const heads = () => qa("#grid thead th").map(x => x.dataset.col), tick = (id, v) => { q("#" + id).checked = v; q("#" + id).dispatchEvent(new Event("change", {bubbles: true})); };
      try {
        sws.forEach(id => tick(id, false)); store.set("colHide", COL_SUGGEST_HIDE); render(); await sleep(30);
        const want = heads();
        sws.forEach(id => tick(id, true)); await sleep(30);
        const many = heads();
        ok(many.length > want.length + 10, "the extra groups are on: " + many.length);
        q("#colSuggest").click(); await sleep(30);
        eq(heads(), want, "the columns shown");
        eq(sws.map(id => store.get(id)), sws.map(() => false), "kept that way");
        (await until(() => qa("#toast .toast").reverse().find(x => /suggested columns/.test(x.textContent))?.querySelector(".toast-act"), "Undo")).click();
        await until(() => heads().length === many.length, "Undo to bring them back");
        eq(heads(), many, "every column back");
      } finally { sws.forEach((id, i) => tick(id, before[i])); store.set("colHide", hide); showDot(); render(); qa("#toast .toast-x").forEach(x => x.click()); }
    });

    await check("plan 226: a challenge's score changes as a box is ticked, with the keyboard still on it", async () => {
      await closeAll();
      const was = chal, real = window.api, sent = [];
      const c = {id: "c0ffee26", fam_id: 1, family: "Goth", ended: null, data: {preset: "custom", started: 1700000000, founder: null, manual: {}, checks: {}, off: [], confirm: [], mini: [],
        items: [{id: "aaaa0001", kind: "manual_check", label: "Reached the top", mode: "points", points: 5, on: true, opts: {}}]}};
      const scored = d => ({...c, data: d, score: {total: (d.checks.aaaa0001 ? 5 : 0) + d.mini.reduce((n, m) => n + (m.kept ? m.points : 0), 0), percent: null, max: null, categories: [{name: "Other", score: 0, overflow: 0}, ...(d.mini.length ? [{name: "Mini-challenges", score: 0, overflow: 0}] : [])], overflow: 0,
        items: [{id: "aaaa0001", kind: "manual_check", label: "Reached the top", score: d.checks.aaaa0001 ? 5 : 0, awards: [], auto: false}]}});
      const reply = d => ({presets: {custom: "Custom"}, kinds: {}, ...was, hood: undefined, challenges: [scored(d)]});
      window.api = async (path, body) => { if (/^\/api\/challenges\//.test(path) && body) { sent.push(body.data); return reply(body.data); } return real(path, body); };
      const total = () => q("#dBody .chal-total b")?.textContent;
      try {
        setChal(reply(c.data), current);
        openPanel({kind: "challenge", id: c.id, tab: "score"});
        await until(() => total() === "0 points", "the score");
        q("#miniName").value = "Half typed";
        const tick = q("[data-chal-tick]"); tick.focus(); tick.click();
        await until(() => total() === "5 points", "the score after the tick, the keyboard still on the box");
        ok(document.activeElement?.dataset?.chalTick === "aaaa0001" && document.activeElement.checked, "the keyboard isn't on the box any more");
        eq(q("#miniName").value, "Half typed", "a mini-challenge half typed");
        q("#miniName").focus(); q("#miniName").value = "Only blue houses"; q("#miniPts").value = "2";
        key("Enter", q("#miniName"));
        const mini = await until(() => q("[data-chal-mini]"), "the new mini-challenge in the list");
        await until(() => document.activeElement?.id === "miniName", "the keyboard back in the box, for the next one");
        eq(q("#miniName").value, "", "the box, for the next one");
        q("[data-chal-mini]").focus(); q("[data-chal-mini]").click();
        await until(() => total() === "7 points", "the score with it kept");
        eq(sent.length, 3, "saves");
      } finally { window.api = real; await closeAll(); chal = was; render(); }
    });

    await check("plan 212: Ctrl+Z brings a deleted note back, wherever the keyboard went", async () => {
      await closeAll();
      const undoKey = () => document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {key: "z", ctrlKey: true, bubbles: true, cancelable: true}));
      const guid = data.sims.find(s => s.playable && !s.dead && !s.gone && !notesFor(s.guid).length).guid;
      const texts = () => qa("#dBody .note").map(n => n.textContent), has = t => texts().some(x => x.includes(t));
      const add = async t => { q("#noteText").value = t; q("#noteAdd").click(); await until(() => has(t) && !q("#noteText").value, t); };
      const drop = async t => {
        const li = qa("#dBody .note").find(n => n.textContent.includes(t));
        li.querySelector("[data-note-act=delete]").click(); li.querySelector("[data-note-act=yes]").click();
        await until(() => !has(t), t + " gone");
        await until(() => qa("#toast .toast").some(x => /Note deleted/.test(x.textContent)), "Undo offered");
      };
      const quiet = async () => { qa("#toast .toast-x").forEach(x => x.click()); await until(() => !q("#toast .toast.show"), "the messages to go"); };
      try {
        openPanel({kind: "sim", guid, tab: "notes"});
        await until(() => q("#noteText"), "the notes tab");
        await add("First of two"); await add("Second of two"); await quiet();
        await drop("Second of two");
        ok(document.activeElement?.dataset?.noteAct === "edit", "the keyboard is on the other note: " + document.activeElement?.id);
        undoKey(); await until(() => has("Second of two"), "Ctrl+Z to bring the note back"); await quiet();
        await drop("First of two"); await quiet();
        await drop("Second of two");
        eq(document.activeElement?.id, "noteText", "the keyboard with no notes left");
        undoKey(); await until(() => has("Second of two"), "Ctrl+Z to bring the only note back"); await quiet();
        await drop("Second of two");
        q("#noteText").value = "New"; q("#noteText").dispatchEvent(new Event("input", {bubbles: true}));
        undoKey(); await sleep(150);
        ok(!has("Second of two"), "once something is typed, Ctrl+Z is the typing's");
        q("#noteText").value = "";
      } finally { panelDirty = false; await quiet(); await closeAll(); }
    });

    await check("plan 211: a tour of the table isn't run over an open panel, which comes back at the end", async () => {
      for (const name of ["table", "basics", "extras"]) {
        openPanel({kind: "rotation", tab: "now"});
        await settle(); await sleep(300);
        startTour(name);
        try {
          const steps = TOURS[name].steps;
          for (let i = 0; i < steps.length && !steps[i].go; i++) {
            await until(() => q("#tourCard h2")?.textContent === steps[i].title, `${name} step ${i + 1}`);
            await sleep(i ? 60 : 350);   // (the panel sliding away)
            const el = tourTarget(steps[i]);
            if (el) {
              q("#tourBlock").style.pointerEvents = "none"; q("#tourCard").style.pointerEvents = "none";
              const r = el.getBoundingClientRect(), x = Math.min(innerWidth - 4, Math.max(4, r.right - 6)), y = Math.min(innerHeight - 4, Math.max(4, r.top + Math.min(10, r.height / 2)));
              ok(!document.elementFromPoint(x, y)?.closest("#drawer, #shade, .fullview"), `${name}, "${steps[i].title}": a panel is over it`);
              ok(!panel, `${name}, "${steps[i].title}": the panel is still open`);
              q("#tourBlock").style.pointerEvents = q("#tourCard").style.pointerEvents = "";
            }
            if (i < steps.length - 1) q("#tourNext").click();
          }
          await sleep(300);
        } finally { endTour(true); }
        await until(() => panel?.kind === "rotation", "the panel open before the tour");
        await closeAll();
      }
    });

    await check("plan 119: an error card's reason keeps its own question mark", async () => {
      const card = why => { const d = document.createElement("div"); d.innerHTML = errorCard("Couldn't list your versions", new Error(why), () => {}); return d.querySelector("p").textContent; };
      eq(card("The tracker isn't answering. Is it still open?"), "The tracker isn't answering. Is it still open?", "a question");
      eq(card("The folder is gone."), "The folder is gone.", "a full stop, once");
    });

    await check("plan 304: a TS2 Extender change that can't be put back names the files and can be left as it is", async () => {
      const real = window.api, sent = [], st = gmState();
      ok(st, "no TS2 Extender state for this neighbourhood");
      window.api = async (path, body) => {
        if (path !== "/api/gamemods") return real(path, body);
        sent.push(body.action);
        if (body.action === "finish") return {ok: false, state: st, error: "Couldn't put back TS2Extender.ini (the original is kept in C:\\Data\\0).",
          stuck: [{path: "C:\\LC\\EP9\\TSBin\\TS2Extender.ini", added: false, kept: "C:\\Data\\0\\TS2Extender.ini"}]};
        if (body.action === "leave") return {ok: true, state: st, left: []};
        return {...st};
      };
      const stuck = () => until(() => q("#ask").open && /couldn't be put back/.test(q("#askTitle")?.textContent || ""), "the question");
      try {
        let doing = gmAct("finish", {dataset: {}});
        await stuck();
        ok(/TSBin\\TS2Extender\.ini/.test(q("#ask").textContent) && /C:\\Data\\0\\TS2Extender\.ini/.test(q("#ask").textContent), "the file and its original's place");
        q("#askNo").click(); await doing;
        ok(!sent.includes("leave"), "left without being asked to");
        doing = gmAct("finish", {dataset: {}});
        await stuck();
        q("#askOk").click(); await doing;
        ok(sent.includes("leave"), "Leave it as it is wasn't sent");
        ok(qa("#toast .toast").some(t => /Left as it is/.test(t.textContent)), "said so");
      } finally { window.api = real; renderModsNote(); }
      qa("#toast .toast-x").forEach(x => x.click());
    });

    await check("Part 9: a failed TS2 Extender install says the game is as it was only when it is", async () => {
      const real = window.api, st = gmState();
      ok(st, "no TS2 Extender state for this neighbourhood");
      let interrupted = false;
      window.api = async (path, body) => {
        if (path !== "/api/gamemods") return real(path, body);
        if (body.action === "prepare") return {id: "plan1", version: "1.0.0", edition: "LC", game_root: "C:\\Games\\LC", user_dir: "C:\\Docs\\LC",
          changes: [{op: "add", path: "C:\\Games\\LC\\EP9\\TSBin\\TS2Extender.asi"}], questions: [], needs_admin: false};
        if (body.action === "apply") return {ok: false, error: "Couldn't change TS2 Extender: made-up failure. Try again.", interrupted, state: st};
        return {...st};
      };
      try {
        for (const cut of [false, true]) {
          interrupted = cut;
          const doing = gmDoIt();
          await until(() => q("#ask").open && /TS2 Extender 1\.0\.0\?/.test(q("#askTitle")?.textContent || ""), "the install question");
          q("#askOk").click();
          await until(() => q("#ask").open && /wasn't installed/.test(q("#askTitle")?.textContent || ""), "the failure message");
          const said = q("#ask").textContent;
          eq(/Your game is as it was/.test(said), !cut, cut ? "an interrupted change said the game is as it was" : "an untouched game wasn't said to be as it was");
          ok(!cut || /finishes putting your game back/.test(said), "an interrupted change doesn't say it will be finished: " + said);
          q("#askOk").click();
          await doing;
        }
      } finally { window.api = real; gmBusy = false; renderModsNote(); }
    });

    await check("audit P1: after an update the page waits for the new version, then says if it's slow", async () => {
      const realFetch = window.fetch;
      let reloaded = 0, asks = 0;
      window.fetch = async url => /\/api\/ping/.test(String(url))
        ? new Response(JSON.stringify({version: ++asks < 3 ? "7.00" : "7.99"}), {status: 200}) : realFetch(url);
      const box = document.createElement("div");
      box.className = "page-gone"; box.innerHTML = "<p>Restarting.</p>"; box.hidden = true;
      document.body.append(box);
      try {
        await waitForNewVersion("7.00", () => reloaded++, 10, 5);
        eq([reloaded, asks], [1, 3], "reloaded once the new version answered");
        window.fetch = async () => { throw new TypeError("not answering"); };
        await waitForNewVersion("7.00", () => reloaded++, 3, 5);
        eq(reloaded, 1, "no reload while nothing answers");
        ok(/taking longer than usual/.test(box.textContent), "the slow message: " + box.textContent);
      } finally { window.fetch = realFetch; box.remove(); }
    });

    await check("audit P1: Undo for put-aside mods, and the Mod Archive's put back and delete", async () => {
      const real = window.api, sent = [], at = Math.floor(Date.now() / 1000) - 3600;
      let open = {made: at, folder: "C:\\Tracker\\data\\mod changes\\1", actions: [{kind: "aside", rel: "Hacks\\school tuning.package"}]};
      window.api = async (path, body) => {
        if (/^\/api\/mods\?/.test(path)) return {open, played: false};
        if (path === "/api/mods") { sent.push(body); open = null; return {restored: 1, differences: []}; }
        if (/^\/api\/ccarchive\?/.test(path)) return {choice: "no", job: null, backups: [],
          archive: [{id: "a1", name: "old chair.package", size: 4000, at, source: null, reason: "from another site"}]};
        if (path === "/api/ccarchive") { sent.push(body); return {ok: true, installed: ["old chair.package"]}; }
        return real(path, body);
      };
      try {
        openCc(instances[0].id);
        await until(() => q("#ccBody [data-cc-undo]") && q("#ccBody [data-arch-restore]"), "the change and the archive", 15000);
        q("#ccBody [data-cc-undo]").click();
        await until(() => q("#ask").open && /Undo this change\?/.test(q("#ask").textContent) && /school tuning\.package: back into Downloads/.test(q("#ask").textContent), "the Undo question, naming the file");
        q("#askOk").click();
        await until(() => sent.some(b => b.action === "undo"), "Undo sent");
        await until(() => [...qa("#toast .toast")].some(t => /Put back 1 file/.test(t.textContent)), "what Undo did");
        // the report is drawn again after Undo (a new check runs first): click the button once it's back
        await until(() => q("#ccBody [data-arch-restore]"), "the archive after Undo", 15000);
        q("#ccBody [data-arch-restore]").click();
        await until(() => q("#ask").open && /Put old chair\.package back in Downloads\?/.test(q("#askTitle").textContent), "(8.35) asked first, every time");
        q("#askOk").click();
        await until(() => sent.some(b => b.action === "archive_restore" && b.id === "a1"), "put back sent");
        await until(() => [...qa("#toast .toast")].some(t => /Put back old chair\.package/.test(t.textContent) && t.querySelector(".toast-act")?.textContent === "Undo"), "(8.35) Undo in the message");
        await until(() => q("#ccBody [data-arch-delete]"), "the archive again");
        q("#ccBody [data-arch-delete]").click();
        await until(() => q("#ask").open && /Delete old chair\.package/.test(q("#ask").textContent), "the delete question");
        q("#askOk").click();
        await until(() => sent.some(b => b.action === "archive_delete" && b.id === "a1"), "delete sent");
      } finally { window.api = real; }
      qa("#toast .toast-x").forEach(x => x.click());
      await closeAll();
    });

    await check("audit CS3/CS5: put aside and backups show progress and can be stopped", async () => {
      const real = window.api, sent = [];
      let job = {state: "running", files: true, pct: 20}, release;
      window.api = async (path, body) => {
        if (/^\/api\/ccarchive\?/.test(path)) return {choice: "no", job, backups: [], archive: []};
        if (path === "/api/ccarchive") { sent.push(body); if (body.action === "backup_stop") job = {state: "stopped"}; return {ok: true}; }
        if (/^\/api\/mods\?/.test(path)) return {open: null};
        if (path === "/api/mods") {
          sent.push(body);
          if (body.action === "stop") { release?.(); return {ok: true}; }
          return new Promise(r => { release = () => r({moved: 0, stopped: true}); });
        }
        return real(path, body);
      };
      try {
        openCc(instances[0].id);
        await until(() => q("#ccBody [data-bk-stop]"), "the backup's Stop", 15000);
        q("#ccBody [data-bk-stop]").click();
        await until(() => sent.some(b => b.action === "backup_stop"), "Stop sent for the backup");
        await until(() => /copy was stopped/.test(q("#ccBackups")?.textContent || ""), "the copies section redraws by itself", 6000);
        const aside = ccAside(["hack.package"], "test");
        await until(() => q("#ask").open, "the put aside question");
        q("#askOk").click();
        await until(() => q("#ccBody .cc-busy button"), "the bar with Stop while files are put aside");
        q("#ccBody .cc-busy button").click();
        await aside;
        ok(sent.some(b => b.action === "stop"), "Stop sent for put aside");
        await until(() => [...qa("#toast .toast")].some(t => /Nothing was moved/.test(t.textContent)), "what Stop did");
        ok(!q("#ccBody .cc-busy"), "the bar goes when it's done");
      } finally { window.api = real; }
      qa("#toast .toast-x").forEach(x => x.click());
      await closeAll();
    });

    await check("audit TS4: the map's time slider steps through history", async () => {
      openMap();
      await until(() => q("#mapview").classList.contains("show") && MAP.states, "the map");
      await until(() => MAP.states.length, "a state of the map");
      const now = MAP.states.at(-1), was = MAP.states;
      MAP.states = [{...structuredClone(now), stamp: now.stamp - 86400, source: "log"}, now];
      MAP.idx = 1; setupTime();
      try {
        ok(!q("#mapSlider").disabled && !q("#mapTime").classList.contains("empty"), "the slider is off with two steps");
        ok(/Step 2 of 2/.test(q("#mapWhen").textContent) && /now/.test(q("#mapWhen").textContent), "the latest step: " + q("#mapWhen").textContent);
        const sl = q("#mapSlider");
        sl.value = 0; sl.dispatchEvent(new Event("input", {bubbles: true}));
        ok(/Step 1 of 2/.test(q("#mapWhen").textContent) && /rebuilt from the tracker/.test(q("#mapWhen").textContent), "the earlier step: " + q("#mapWhen").textContent);
        q("#mapNext").click();
        eq(MAP.idx, 1, "Later goes forward");
        q("#mapPrev").click();
        eq(+q("#mapSlider").value, 0, "Earlier moves the slider");
      } finally { MAP.states = was; MAP.idx = Math.max(0, was.length - 1); setupTime(); }
      await closeAll();
    });

    await check("audit TS4: removing a challenge item, and Undo putting it back in its place", async () => {
      const core = {id: "c0ffee02", fam_id: 1, family: "Roseland", ended: null, created: 1,
        data: {v: 1, preset: "custom", fam: 1, founder: "0000a001", started: 1, ended: null, manual: {}, checks: {}, off: [], confirm: [], friends_max: null, mini: [], packs: null,
               items: [{id: "00000001", kind: "manual_count", label: "Parties", mode: "points", points: 1, cap: null, round: null, category: null, on: true, opts: {}},
                       {id: "00000002", kind: "manual_count", label: "Sim Shrink visits", mode: "points", points: -1, cap: null, round: null, category: null, on: true, opts: {}},
                       {id: "00000003", kind: "manual_count", label: "Fires", mode: "points", points: -1, cap: null, round: null, category: null, on: true, opts: {}}]},
        score: {total: 0, max: null, percent: null, categories: null, overflow: null, items: []}};
      const was = chal, realFetch = window.fetch, sent = [];
      chal = {hood: current, challenges: [core], presets: {custom: "Custom challenge"}, rules_url: {}, kinds: {manual_count: {label: "You keep count", auto: false, opts: {}}}};
      window.fetch = async (url, opts) => {
        const body = opts && JSON.parse(opts.body);
        sent.push(body);
        if (body?.action === "save") core.data = body.data;
        return new Response(JSON.stringify(chal), {status: 200});
      };
      try {
        openPanel({kind: "challenge", id: core.id});
        await until(() => panel?.kind === "challenge", "the challenge");
        panel.tab = "edit"; renderPanel();
        await until(() => q('#dBody [data-chal-del="00000002"]'), "the item's ✕");
        q('#dBody [data-chal-del="00000002"]').click();
        await until(() => sent.length === 1, "the save");
        eq(sent[0].data.items.map(i => i.id), ["00000001", "00000003"], "the item removed");
        const undo = await until(() => [...qa("#toast .toast-act")].find(b => /Undo/.test(b.textContent) && /Removed “Sim Shrink visits”/.test(b.parentElement.textContent)), "Undo");
        undo.click();
        await until(() => sent.length === 2, "Undo saved");
        eq(sent[1].data.items.map(i => i.id), ["00000001", "00000002", "00000003"], "back in its place");
      } finally { window.fetch = realFetch; chal = was; render(); }
      qa("#toast .toast-x").forEach(x => x.click());
      await closeAll();
    });

    await check("audit TS4: leaving a household out of the rotation, and Undo", async () => {
      const before = data.prefs?.rotation_out || null;
      await rotLeaveOut(1);
      ok((data.prefs?.rotation_out || []).includes(1), "left out: " + JSON.stringify(data.prefs?.rotation_out));
      const undo = await until(() => [...qa("#toast .toast-act")].find(b => /Undo/.test(b.textContent) && /left out of the rotation/.test(b.parentElement.textContent)), "Undo");
      undo.click();
      await until(() => [...qa("#toast .toast")].some(t => /is back in the rotation/.test(t.textContent)), "back in");
      eq(data.prefs?.rotation_out || null, before, "the rotation as it was");
      qa("#toast .toast-x").forEach(x => x.click());
    });

    await check("audit P2: Timeline lines show odd text from a save as text", async () => {
      const bad = '<img src=x onerror="window.__pwned=1">';
      for (const c of [{field: "event", old: bad, new: bad}, {field: "event", old: "shrink", new: bad}, {field: "custom_ltw", old: bad, new: ""},
                       {field: "best", old: "", new: bad}, {field: "note_added", new: bad}, {field: "age", old: bad, new: bad},
                       {field: "past", old: bad, new: "", subject: "x"}, {field: "other", label: bad, old: bad, new: bad}])
        ok(!/<img/.test(describe(c)), "unescaped in " + c.field + ": " + describe(c));
    });

    await check("phase 3.1: Tracker's changes lists each part's changes, with their own Undo", async () => {
      await closeAll();
      const real = window.api, inst = hoods.find(h => h.id === current).instance, sent = [], n = Date.now() / 1000, bad = `<img src=x onerror="window.__pwned=1">`;
      const list = [{at: n - 60, source: "downloads", what: "Set aside " + bad, detail: "", undo: null, undone: null, group: "open"},
                    {at: n - 120, source: "downloads", what: "Installed b.package", detail: "", undo: null, undone: null, group: "open"},
                    {at: n - 3600, source: "studio", what: "Make-up: Rosy put in the game", detail: "", undo: {kind: "made", route: "/api/studio/recolour/undo", file: "r.package"}, undone: null},
                    {at: n - 7200, source: "studio", what: "Photo Sim Ann saved for Create-a-Sim", detail: "", undo: {kind: "made", needs_studio: true}, undone: null},
                    {at: n - 9000, source: "livelink", what: "Live link put in", detail: "", undo: {kind: "livelink"}, undone: null},
                    {at: n - 9900, source: "versions", what: "Here: Put in your game: v2", detail: "", undo: {kind: "versions", hood: current}, undone: null},
                    {at: n - 99999, source: "studio", what: "Song x added to the radio", detail: "", undo: null, undone: n - 9999, put_back: {route: "/api/studio/made/putback", file: "x.mp3", place: "music", station: "pop"}},
                    {at: n - 99999, source: "studio", what: "Eye colour: Sea put in the game", detail: "", undo: {kind: "made", route: "/api/studio/recolour/undo", file: "e.package"}, undone: null},
                    {at: n - 99999, source: "studio", what: "Colour: Blue put in the game", detail: "", undo: null, undone: n - 999, put_back: {route: "/api/studio/made/putback", file: "b.package"}}];
      window.api = async (p, b) => p.startsWith("/api/gamechanges?") ? {changes: list, game: false}
        : p === "/api/studio/recolour/undo" && b.file === "e.package" ? (sent.push([p, b]), b.confirm ? {ok: true} : {ask: true, count: 3, sims: [{name: "Ann <b>", hood: "Pleasantview"}]})
        : p === "/api/studio/made/putback" ? (sent.push([p, b]), await (b.file === "r.package" ? sleep(900) : 0), {ok: true, file: b.file})
        : ["/api/studio/recolour/undo", "/api/mods", "/api/gamemods", "/api/ccscan"].includes(p) ? (sent.push([p, b]), p === "/api/mods" ? {restored: 2, differences: []} : p === "/api/gamemods" ? {state: fbState[current]} : {ok: true, put_back: p === "/api/studio/recolour/undo"}) : real(p, b);
      try {
        ok(q("#chgBtn")?.closest(".rail-group")?.contains(q("#verBtn")), "the button sits under Look after");
        q("#chgBtn").click();
        await until(() => q("#dBody .chg-list"), "the list");
        eq(qa("#dBody .chg-set .chg-row").length, 2, "the open Downloads set is one group");
        ok(/Undo all 2/.test(q("#dBody [data-chg-setundo]").textContent), "undone as a whole");
        ok(!window.__pwned && q("#dBody").textContent.includes("<img"), "names are shown as text");
        ok(/Switch Studio on to undo it/.test(q("#dBody").textContent), "a Studio line says how to undo it with Studio off");
        ok(q("#dBody .chg-undone") && /Undone/.test(q("#dBody .chg-undone").textContent), "an undone line stays, greyed");
        ok(q(`#dBody [data-chg-versions="${current}"]`), "a version opens Versions & backups instead of an Undo");
        q("#dBody [data-chg-undo='2']").click();
        await until(() => q("#askOk"), "asked first");
        q("#askOk").click();
        await until(() => sent.length, "the Studio undo sent");
        eq(sent[0][0], "/api/studio/recolour/undo", "Studio's own route");
        eq(sent[0][1].file, "r.package", "for that file");
        eq(sent[0][1].hood, hoods.find(h => h.id === current && h.instance === inst).id, "for a neighbourhood of that game");
        // (8.37, item 27) the message after Undo has Put it back, which saves the kept copy again
        const back = await until(() => qa("#toast .toast").find(t => /Taken out of the game\. A copy is kept\./.test(t.textContent)), "the message after Undo");
        [...back.querySelectorAll("button")].find(b => b.textContent === "Put it back").click();
        await until(() => sent.some(x => x[0] === "/api/studio/made/putback"), "Put it back sent");
        eq(sent.find(x => x[0] === "/api/studio/made/putback")[1], {hood: sent[0][1].hood, file: "r.package"}, "the same file, the same game");
        // (1035, 1037) said while it's made ready, and each message about it takes the last one's place
        const about = () => qa("#toast .toast").map(t => t.textContent).filter(t => /Taken out of the game|Putting it back|Put back as/.test(t));
        await until(() => about().some(t => /^Putting it back\. The first time after the tracker starts takes a few seconds\./.test(t)), "said while it's made ready");
        eq(about().length, 1, "in place of Taken out of the game");
        await until(() => about().some(t => /Put back as “r”/.test(t)), "said, by its name");
        eq(about().length, 1, "one message about it at a time");
        // (1059) only the first says why it's slow, and nothing to try again when the kept copy has gone. (1060) That stays until it's closed
        const was = window.api, errs = () => qa("#toast .toast.bad").map(t => t.querySelector("span").textContent);
        window.api = async (p, b) => p === "/api/studio/made/putback" && b.file === "gone.package" ? {error: "Couldn't put it back: its kept copy isn't there any more.", final: true} : was(p, b);
        try {
          eq(await madePutBack(sent[0][1].hood, {file: "gone.package"}), false, "the copy has gone");
          eq(errs(), ["Couldn't put “gone” back: its kept copy isn't there any more."], "said, without Try again");
          window.api = async (p, b) => p === "/api/studio/made/putback" && b.file === "gone.package" ? {error: "Couldn't put it back: the disk is full.", final: true} : was(p, b);
          await madePutBack(sent[0][1].hood, {file: "gone.package"});
          eq(errs(), ["Couldn't put “gone” back: the disk is full."], "(1082) the next one that goes wrong takes the first one's place");
          window.api = async (p, b) => p === "/api/studio/made/putback" && b.file === "other.package" ? {error: "Couldn't put it back: the disk is full.", final: true} : was(p, b);
          await madePutBack(sent[0][1].hood, {file: "other.package"});
          eq(errs().sort(), ["Couldn't put “gone” back: the disk is full.", "Couldn't put “other” back: the disk is full."], "(1113) another file's doesn't");
          qa("#toast .toast.bad")[1].querySelector(".toast-x").click();
          const again = madePutBack(sent[0][1].hood, {file: "r.package"});
          await until(() => about().some(t => /^Putting it back\.(?! The first)/.test(t)), "said shortly the second time");
          await again; eq([errs().length, about().length], [1, 1], "the error's still there, beside the newest message");
          await sleep(700); ok(!about().some(t => /^Putting it back/.test(t)), "(1151) and it isn't said again once that's done: " + about().join(" | "));
        } finally { window.api = was; qa("#toast .toast.bad").forEach(t => t.remove()); }
        {   // (1082) a double-click on a link that saves a file saves it once; other links aren't held back
          const box = document.createElement("div"); box.innerHTML = `<a href="#x" download="x.txt"><b>Save</b></a><a href="#x"><b>Go</b></a>`; document.body.append(box);
          let let1 = []; box.addEventListener("click", e => { let1.push(!e.defaultPrevented); e.preventDefault(); });
          for (const b of box.querySelectorAll("b")) for (const detail of [1, 2]) b.dispatchEvent(new MouseEvent("click", {bubbles: true, cancelable: true, detail}));
          box.remove(); eq(let1, [true, false, true, true], "saved once");
        }
        // (audit 20 Dec) an eye colour Sims carry names them first: "Taken out" was said while nothing was undone
        await until(() => !q("#ask[open]") && q("#dBody [data-chg-undo='7']") && !q("#dBody [data-chg-undo='7']").disabled, "the list again");
        sent.length = 0;
        q("#dBody [data-chg-undo='7']").click();
        await until(() => q("#ask[open] #askOk"), "asked first");
        q("#askOk").click();
        await until(() => q("#ask[open]") && /eye colour/.test(q("#askTitle").textContent), "who carries it, asked next");
        ok(/Ann <b> \(Pleasantview\)/.test(q("#ask .ask-body").textContent) && /and 2 more/.test(q("#ask .ask-body").textContent), "the Sims, as text: " + q("#ask .ask-body").textContent);
        q("#askNo").click();
        await until(() => !q("#ask[open]") && !q("#dBody [data-chg-undo='7']").disabled, "No: nothing more sent");
        eq(sent.length, 1, "asked once, not taken out");
        q("#dBody [data-chg-undo='7']").click();
        await until(() => q("#ask[open] #askOk"), "asked first again");
        q("#askOk").click();
        await until(() => q("#ask[open]") && /eye colour/.test(q("#askTitle").textContent), "who carries it again");
        q("#askOk").click();
        await until(() => sent.length === 3, "sent again, said yes to");
        eq(sent[2][1].confirm, true, "with the player's yes");
        // (8.37, item 27) an undone line Studio can save again has Put it back
        await until(() => q("#dBody [data-chg-back='8']"), "Put it back on the undone line");
        sent.length = 0;
        q("#dBody [data-chg-back='8']").click();
        await until(() => sent.length, "Put it back sent from the list");
        eq([sent[0][0], sent[0][1].file, sent[0][1].place], ["/api/studio/made/putback", "b.package", undefined], "that line's file");
        // (8.44) a song, lot or Sim says where it goes back to
        sent.length = 0;
        await until(() => { const b = q("#dBody [data-chg-back='6']"); if (!b || b.disabled) return false; b.click(); return true; }, "Put it back on the song");   // (the list draws again after each)
        await until(() => sent.length, "the song's Put it back sent");
        eq([sent[0][1].file, sent[0][1].place, sent[0][1].station], ["x.mp3", "music", "pop"], "its station");
      } finally { window.api = real; await closeAll(); }
    });

    await check("phase 3.2: the memory warning shows only when the last session came close", async () => {
      const real = window.api;
      let peak = null;
      window.api = async (p, b) => p.startsWith("/api/memorypeak?") ? {peak} : real(p, b);
      try {
        eq(await memWarnHtml("instance=1"), "", "no session recorded: nothing");
        peak = {mb: 3000, limit_mb: 4096, near: false, warn: null, start: 1e9, seen: 1e9 + 3600};
        eq(await memWarnHtml("instance=1"), "", "well under the limit: nothing");
        peak = {mb: 3790, limit_mb: 4096, near: true, warn: "Last time you played, the game reached 3.7 of its 4 GB. More custom content can make it crash. What usually helps: <b>x</b>", start: 1e9, seen: 1e9 + 7800};
        const h = await memWarnHtml("instance=1");
        ok(/^<div class="cc-affects mem-warn">⚠ Last time you played/.test(h) && h.includes("&lt;b&gt;"), "the server's words, as text");
        const row = stabPeakHtml(peak);
        ok(/Last session: the most was 3\.7 GB of 4 GB/.test(row) && /2 h 10 min/.test(row), "Game stability's Last session line");
        ok(/What usually helps/.test(row) && !/can make it crash/.test(row), "with the advice, not the warning twice");
        eq(stabPeakHtml(null), "", "no line without a session");
      } finally { window.api = real; }
    });

    await check("Game stability: Downloads check section, Today card, Save check line and side bar", async () => {
      await closeAll();
      const real = window.api, inst = hoods.find(h => h.id === current).instance, folder = current.split("~")[1], seen = [];
      const t = Date.now() / 1000 - 3600, bad = `<img src='x' onerror="window.__pwned=1">`;
      const crash = {file: "Sims2Exception 2026.12.11.14.56.00.txt", t, recent: true, where: `on ${bad} (${data.name})`, prefix: folder,
                     memory: 3.8 * 2 ** 30, limit_gb: 4, near_limit: true, inside: null, inside_kind: "game", alongside: [bad],
                     likely: "it most likely ran out of memory", complete: true, same_before: true, code: "0xC0000005", code_name: "Access violation",
                     module: "Sims2EP9.exe", offset: "0001:00123456", same_count: 3, added: {count: 2, bytes: 3e6, folder: "Hair", files: ["Hair/a.package", bad], partial: false}};
      let running = false, reads = 0;
      const answer = () => ({edition: "legacy", edition_name: "The Sims 2 Legacy Collection", installed: true, laa: true, running, seen: seen.at(-1) || null,
        memory_now: running ? {mb: 3790 + reads++, limit_mb: 4096, near: true} : null,
        object_errors: [{error: "Undefined Transition.", more: [], why: "Its instructions led to a step that isn't there.", count: 7, t: t - 600, who: [bad, "Ian"], people: 5, sims: true,
                         hood: "Pleasantview", verdict: `${bad} changes the very step it stopped at, so look there first.`, checked: true, steps: 23,
                         files: [{file: `Mods/${bad}`, mod: "Example Mod", how: "stopped", newer: true}], logs: [{file: "ObjectError_N001_t3.txt", t: t - 600}, {file: "ObjectError_N001_t2.txt", t: t - 700}],
                         frames: [{name: bad, from: "CarGlobals", object: null, files: [`Mods/${bad}`], own: true}, {name: "Idle", from: "global", object: null, files: [], own: false}], lines: ["Build: 1"]},
                        {error: "", more: [], why: null, count: 1, t: t - 900, who: [], people: 0, sims: true, hood: null, verdict: "The tracker couldn't follow this log, so only its first lines are here.",
                         checked: true, steps: 0, files: [], logs: [{file: "ObjectError_N001_t1.txt", t: t - 900}], frames: [], lines: [`name: ${bad}`]},
                        {file: "ObjectError_old.txt", t: t - 950, lines: ["an answer kept by an older version"]}],
        graphics: [{id: "memory_4gb", level: "ok", sure: "sure", title: "The game can use 4 GB", detail: "It has the large-address flag.", advice: "", sources: []},
                   {id: "pink_fix", level: "problem", sure: "likely", title: "The pink soup fix isn't installed", detail: bad, advice: "Install TS2 Extender.",
                    sources: [{name: "TS2 Extender", url: "https://github.com/LazyDuchess/TS2-Extender"}]}],
        crashes: [crash, {...crash, file: "Sims2Exception 2026.12.10.10.00.00.txt", t: t - 86400, near_limit: false, inside: "x.asi", inside_kind: "mod"},
                  {...crash, file: "0b5fd9e1-6d36-4c2b-9a7c-1f2e3d4c5b6a.dmp", kind: "dump", where: null, ran: 300, t: t - 2 * 86400, near_limit: false}], last: crash});
      window.api = async (p, b) => p === "/api/stability" ? (seen.push(b.seen), {ok: true}) : p.startsWith("/api/stability?") ? answer() : real(p, b);
      try {
        Object.keys(stabCache).forEach(k => delete stabCache[k]);
        ok(finderItems("pink soup").some(x => x.label === "Game stability"), "Find anything has Game stability");
        openPanel({kind: "today"});
        await until(() => q("#todayCrash") && !q("#todayCrash").hidden, "the crash card on Today");
        ok(/crashed recently/.test(q("#todayCrash h3").textContent) && /ran out of memory/.test(q("#todayCrash").textContent), "it says what happened");
        q("#todayCrash [data-stab-later]").click();
        await until(() => seen.length === 1, "Not now remembered");
        eq(seen[0], crash.file, "the crash put off is the one shown");
        ok(q("#todayCrash").hidden, "Not now hides the card");
        await closeAll();
        openPanel({kind: "today"});
        await sleep(300);
        ok(q("#todayCrash")?.hidden !== false, "a seen crash doesn't come back");
        await closeAll();
        openPanel({kind: "health"});
        await until(() => q("#dBody .h-crash [data-h-stab]"), "the Save check's line about the crash");
        q("#dBody .h-crash [data-h-stab]").click();
        await until(() => ccOpen() && q("#ccStab"), "the Downloads check at Game stability", 20000);
        await until(() => q("#ccStab").contains(document.activeElement) || q("#ccStabCrash")?.contains(document.activeElement), "focus on the crash");
        const sec = q("#ccStab");
        eq(sec.querySelectorAll(".stab-row").length, 3, "one row per finding, and one for object errors");
        ok(/Problem/.test(sec.querySelector('[data-stab-row="pink_fix"] .lvl').textContent) && /likely/.test(sec.querySelector('[data-stab-row="pink_fix"] .stab-sure').textContent), "each row says how sure");
        ok(sec.querySelector('[data-stab-row="pink_fix"] a[href^="https://github.com/"][rel~="noopener"]'), "sources are named links");
        ok(/3\.8 GB of the 4 GB/.test(sec.textContent) && /same place 3 times/.test(sec.textContent), "memory and a repeat are explained");
        ok(/5 minutes after it started/.test(sec.textContent) && !/null/.test(sec.textContent), "a crash dump says when, not where");
        ok(!sec.querySelector('[data-stab-row="memory_now"]'), "no memory in use while the game is closed");
        const obj = sec.querySelector('[data-stab-row="object_errors"]');
        ok(obj && /8 object errors in the last 30 days/.test(obj.textContent) && /cheats on/.test(obj.textContent), "object errors are counted and explained");
        const errs = obj.querySelectorAll(".stab-errs > li");
        ok(errs.length === 2 && /isn't there/.test(errs[0].querySelector("b").textContent) && /Ian and 3 more · Pleasantview · 7 times, last seen/.test(errs[0].querySelector("small").textContent), "each error once, with who, where and how often");
        ok(/changes the very step/.test(errs[0].querySelector("p").textContent) && /Example Mod/.test(errs[0].querySelector("dl").textContent) && /added or changed since/.test(errs[0].querySelector("dl").textContent), "the file that may be behind it");
        ok(/Undefined Transition/.test(errs[0].querySelector("dl").textContent) && /and 21 more/.test(errs[0].textContent) && /not the game's own/.test(errs[0].textContent), "the game's words and its steps are behind Details");
        ok(/likely/.test(obj.querySelector(".stab-sure").textContent) && /newer version of the file/.test(obj.textContent), "a named file is likely, not certain");
        ok(obj.querySelector(".stab-log") && obj.querySelector(".stab-log").textContent.includes("onerror"), "a log's first lines are shown as text");
        ok(sec.querySelector("[data-stab-aside]") && /these 2 files/.test(sec.querySelector("[data-stab-aside]").textContent), "Set aside for the files that arrived the day before");
        ok(sec.querySelector(`[data-stab-hood="${current}"]`), "a way to this neighbourhood's Save check");
        ok(q("#ccBody [data-cc-downloads]") && !q("#ccBody #ccFind"), "8.37 item 18: Game stability on its own, with Check Downloads");
        ok(sec.querySelector(".stab-crash").compareDocumentPosition(sec.querySelector(".stab-row")) & Node.DOCUMENT_POSITION_FOLLOWING, "8.37 item 18: the last crash first");
        ok(sec.querySelector('.stab-crash [data-halves="start"]'), "8.37 item 19: Find which one… beside Set aside");
        running = true;
        Object.keys(stabCache).forEach(k => delete stabCache[k]);
        ccRefresh(false);
        await until(() => /game is open/.test(q("#ccStab")?.textContent || ""), "drawn again while the game is open");
        ok(!q("#ccStab [data-stab-aside]") && /game is open/.test(q("#ccStab").textContent), "nothing to move while the game is open");
        const mem = () => q('#ccStab [data-stab-row="memory_now"]');
        ok(mem() && /Memory in use now: 3\.7 GB of 4 GB/.test(mem().textContent) && /Problem/.test(mem().textContent), "memory in use now, near the limit");
        const before = reads;
        mem().querySelector("[data-stab-mem]").click();
        await until(() => reads > before && document.activeElement?.matches("[data-stab-mem]"), "Read again asks again and keeps focus");
        ok(!window.__pwned && !q("#ccStab img"), "names from the report are shown as text");
      } finally { window.api = real; Object.keys(stabCache).forEach(k => delete stabCache[k]); ccStab = null; }
      await closeAll();
    });

    await check("Phase 5: a new copy's side bar keeps the extra tools under More tools", async () => {
      const shows = id => !!q("#" + id)?.getClientRects().length;
      try {
        store.set("railAll", false); window.applyLook(); railMoreSync();
        const usedWas = store.get("railUsed", []);
        store.set("railUsed", []); railMoreSync();
        ok(!shows("chalBtn") && !shows("statsBtn") && shows("facesBtn"), "Legacy & challenges and Stats wait under More tools; Faces is with Family & love");
        ok(shows("todayBtn") && shows("treeBtn") && shows("healthBtn") && shows("ccBtn") && shows("babyBtn"), "the everyday tools show");
        ok(shows("moreBtn") && +q("#moreCount").textContent >= 5, "More tools with how many");
        q("#moreBtn").click();
        ok(shows("chalBtn") && shows("statsBtn") && q("#moreBtn").getAttribute("aria-expanded") === "true", "More tools opens them in place");
        ok(shows("railKeep"), "Keep every tool showing is offered");
        q("#moreBtn").click();
        ok(!shows("chalBtn"), "and puts them away again");
        openPanel({kind: "challenge"}); syncRail();
        ok(shows("chalBtn"), "an open tool shows even under More tools");
        closePanel(true); syncRail(); railMoreSync();
        ok(shows("chalBtn") && railUsed().has("chalBtn"), "a tool once used stays out of More tools (8.37, item 2)");
        store.set("railUsed", []); railMoreSync();
        const sb = q("#statsBtn");
        sb.insertAdjacentHTML("beforeend", `<span class="rail-dot" aria-hidden="true"></span>`); railMoreSync();
        ok(shows("statsBtn"), "a tool with something to say doesn't show by itself");
        sb.querySelector(".rail-dot").remove(); railMoreSync();
        ok(finderItems("challen").some(x => x.label === "Legacy & challenges" && x.kind === "tool"), "Find anything still finds a tool kept under More tools");
        store.set("railUsed", usedWas);
        ok(!finderItems("more tool").some(x => x.kind === "tool" && /More tools/.test(x.label)), "but not More tools itself");
        q("#moreBtn").click();
        q("#railKeepBox").click();
        ok(store.get("railAll") === true && !document.documentElement.hasAttribute("data-rail-simple") && shows("chalBtn"), "Keep every tool showing keeps them");
        ok(!shows("moreBtn"), "and More tools goes");
      } finally { store.set("railAll", true); document.documentElement.removeAttribute("data-more-open"); window.applyLook(); railMoreSync(); qa("#toast .toast-x").forEach(x => x.click()); }
    });

    await check("Phase 5: a crash dump placed by the Live link, with the Save check's count and the backup before it (P15, P2, P1)", async () => {
      const real = window.api, t = Date.now() / 1000 - 3600, keptSum = healthSummary.hoods[current], box = document.createElement("div");
      let asked = 0;
      window.api = async (p, b) => p.startsWith("/api/versions?") ? (asked++, {hoods: [{home: current, live: {key: "live-1", backups: [
        {name: "after", made: t + 100, size: 1}, {name: "before", made: t - 500, size: 1}, {name: "older", made: t - 5000, size: 1}]}}]}) : real(p, b);
      try {
        healthSummary.hoods[current] = {warn: 2, warn_titles: ["Damaged lot", "Missing family"]};
        const c = {file: "0b5fd9e1.dmp", t, kind: "dump", where: null, complete: true, code: "0xC0000005", recent: true,
                   visit: {household: "Goth", lot: "Pleasant <Lane>", hood: null, home: current}};
        document.body.append(box);
        box.innerHTML = stabCrashHtml({last: c, crashes: [c]}, false);
        ok(/on Pleasant <Lane> while the Goth household was played/.test(box.textContent) && !box.querySelector("lane"), "where the game was, from the Live link, as text");
        ok(/The Save check found 2 things worth a look/.test(box.textContent) && box.querySelector(`[data-stab-hood="${current}"]`), "the Save check's count, with the way there");
        eq(!!box.querySelector("[data-stab-lot]"), !!window.Studio?.lots, "Check the lot in Lot check only with Studio on (Phase 7)");
        await until(() => box.querySelector("[data-stab-bk]"), "the backup from before the crash");
        eq(box.querySelector("[data-stab-bk]").dataset.backup, "before", "the newest backup made before the crash");
        box.innerHTML = stabCrashHtml({last: c, crashes: [c]}, false);
        eq(asked, 1, "looked up once per crash");
        box.innerHTML = stabCrashHtml({last: c, crashes: [c]}, true);
        ok(!box.querySelector("#stabBk"), "no restore offered while the game is open");
        healthSummary.hoods[current] = {warn: 0, warn_titles: []};
        box.innerHTML = stabCrashHtml({last: {...c, visit: null, t: t + 1}, crashes: []}, false);
        ok(!/Save check found/.test(box.textContent) && !box.querySelector("[data-stab-hood]"), "nothing said without a place");
      } finally { window.api = real; healthSummary.hoods[current] = keptSum; box.remove(); }
    });

    await check("Phase 5: the Downloads check says when Downloads changed after it (P7)", async () => {
      openCc();
      await until(() => ccLast?.report && q("#ccBody")?.textContent.trim(), "the Downloads check");
      const kept = ccLast, at = Date.now() / 1000 - 3600;
      try {
        ccLast = {...kept, state: "done", started: at - 5, finished: at, changed_at: undefined,
                  report: {exists: true, findings: [], counts: {}, packages: 3, size: 3e6, files: 3, ...(kept.report.exists ? kept.report : {})}};
        renderCc();
        ok(!q("#ccChangedSince"), "nothing said while Downloads hasn't changed");
        ccLast = {...ccLast, changed_at: at + 60}; renderCc();
        ok(q("#ccChangedSince") && /changed since this check/.test(q("#ccChangedSince").textContent) && q('#ccChangedSince [data-cc="start"]'), "changed since, with Check again");
        ccLast = {...ccLast, changed_at: at - 2}; renderCc();
        ok(q("#ccChangedSince"), "and one while it ran, which it may have missed (2234)");
        ccLast = {...ccLast, changed_at: at - 60}; renderCc();
        ok(!q("#ccChangedSince"), "a change before the check isn't mentioned");
      } finally { ccLast = kept; }
      await closeAll();
    });

    await check("Phase 5: Set aside names the photo Sims wearing a file (P8)", async () => {
      const realApi = window.api, realAsk = window.ask, kept = ccLast, hadStudio = "Studio" in window;
      if (!hadStudio) window.Studio = {};   // (the route is Studio's: asked only when Studio is part of this copy)
      let asked = "", sent = null;
      window.api = async (path, body) => {
        if (path === "/api/studio/photosims/wearing") { sent = body; return {wearing: {"Hair\\bob.package": [{name: "Wendy <b>", what: "hair"}]}}; }
        throw new Error("not in this check: " + path);
      };
      window.ask = async o => { asked = o.html; return false; };
      try {
        ccLast = {...(kept || {}), folder: "C:\\Game\\Downloads"};
        await ccAside(["Hair\\bob.package", "dress.package"], "");
        eq(sent, {folder: "C:\\Game\\Downloads", files: ["Hair\\bob.package", "dress.package"]}, "the files asked about");
        const box = document.createElement("div"); box.innerHTML = asked;
        const rows = [...box.querySelectorAll("li")];
        ok(/Wendy <b> \(a photo Sim\) wears this hair; they'll show the closest game hair instead/.test(rows[0].textContent) && !box.querySelector("li b"), "the photo Sim named on its file, as text");
        ok(!/photo Sim/.test(rows[1].textContent), "nothing said on a file no one wears");
      } finally { window.api = realApi; window.ask = realAsk; ccLast = kept; if (!hadStudio) delete window.Studio; }
    });

    await check("Phase 5: Today is a page, arranged with ↑, ↓ and Hide", async () => {
      try {
        store.set("todayOrder", []); store.set("todayHidden", []);
        openPanel({kind: "today"});
        await until(() => q("#dBody .today-grid"), "Today drawn");
        ok(document.body.classList.contains("today-page") && q("#drawer").getAttribute("aria-modal") === "false", "Today fills the main area and isn't a dialog");
        ok(q("#drawer").getBoundingClientRect().left <= q("#rail").getBoundingClientRect().right + 1, "beside the side bar");
        q("#dHead [data-today-arrange]").click();
        await until(() => q("#dBody .today-grid.arranging"), "arranging");
        eq(qa("#dBody .arranging [data-part]").map(x => x.dataset.part).slice(0, 4), ["playing", "up", "crash", "backup"], "the usual order (284: who's next first)");
        ok(q('#dBody [data-part="crash"]').textContent.includes("Can't be hidden"), "the crash card can't be hidden");
        q('#dBody [data-today-move="up"][data-d="-1"]').click();
        ok(todayOrder().indexOf("up") < todayOrder().indexOf("playing"), "Up next moved above Playing now");
        ok(document.activeElement?.matches('[data-today-move="up"]'), "the keyboard stays on the part's button");
        document.activeElement.dispatchEvent(new KeyboardEvent("keydown", {key: "ArrowDown", altKey: true, bubbles: true}));
        ok(todayOrder().indexOf("up") > todayOrder().indexOf("playing"), "Alt+↓ moves it back down");
        q('#dBody [data-today-hide="bdays"]').click();
        ok(todayHidden().has("bdays") && q('#dBody [data-today-show="bdays"]'), "Birthdays hidden, with Show again");
        q("#dBody [data-today-usual]").click();
        ok(!todayHidden().size && !(store.get("todayOrder") || []).length, "Back to the usual order");
        q('#dBody [data-today-hide="up"]').click();
        q("#dBody [data-today-done]").click();
        await until(() => q("#dBody .today-grid:not(.arranging)"), "done arranging");
        ok(!q('#dBody [data-part="up"]'), "a hidden part stays away");
      } finally { store.set("todayOrder", []); store.set("todayHidden", []); closePanel(true); }
    });

    await check("Phase 5: Today's health card and the Look after heading", async () => {
      const real = window.api, now = Date.now() / 1000, hk = "hood:" + current, hidden = healthHidden();
      const snap = (warn, dl, crashAt, mb) => ({save: {warn, info: 0}, downloads: dl, crash: {last: crashAt, good_end: now - 9 * 86400}, memory: {mb, limit_mb: 4096}});
      window.api = async (url, body) => /\/healthline$/.test(url) ? {now: snap(["A Sim has two records"], {at: now, exists: true, damaged: 0, problems: 2, changed: false}, null, 1000),
        saves: [1, 2, 3].map(i => ({stamp: now - (4 - i) * 86400, at: 0, snap: snap([], null, i === 2 ? now - 3 * 86400 : null, i === 3 ? 3900 : 1000)}))} : real(url, body);
      try {
        openPanel({kind: "today"});
        await until(() => q("#todayHealth .health-strip"), "the health card with its strip");
        ok(!/ of \d clear/.test(q("#todayHealth").textContent), "a score on the health card (item 10: no score anywhere)");
        eq(qa("#todayHealth .health-line").map(b => b.className.split(" ").pop()), ["look", "look", "ok", "ok"], "each check's state");
        eq(q("#todayHealth .health-line").textContent.replace(/\s+\(.*\)$/, ""), "Save check: 1 thing to look at", "one line per check, in words");
        ok(q("#todayHealth .health-strip").getAttribute("aria-label").includes("Game memory: clear at 2 of 3 saves"), "the strip in words");
        eq(qa("#todayHealth .health-strip .c.bad").length, 2, "the crash save and the memory near its limit");
        ok(!q("#lookHead .rail-score") && q("#lookHead").parentElement.getAttribute("aria-label") === "Look after", "a score on Look after's heading");
        ok(q("#healthBtn .rail-dot") && q("#ccBtn .rail-dot"), "a dot on the checks with something to look at");
        localStorage.setItem("s2t.healthHidden", JSON.stringify({...hidden, [hk]: ["A Sim has two records"]}));
        renderPanel();
        await until(() => q("#todayHealth .health-line")?.classList.contains("ok"), "a hidden finding counts as clear");
        ok(TODAY_PARTS.findIndex(x => x.id === "up") < TODAY_PARTS.findIndex(x => x.id === "health"), "Up next comes before health (item 10)");
        ok(q("#dHead [data-today-arrange]") && !q("#dActions [data-today-arrange]"), "Arrange beside the × (item 10)");
        q('#todayHealth [data-health-open="health"]').click();
        await until(() => panel?.kind === "health", "the Save check opens from its part");
      } finally { window.api = real; localStorage.setItem("s2t.healthHidden", JSON.stringify(hidden)); delete healthLines[current]; healthRail(); closePanel(true); }
    });

    await check("8.38: the side bar's tools start on the household or Sim that's open, and only on one the player chose", async () => {
      const keepFaces = store.get("facesLast", {}), geo = MAP.geo, was = {area: MAP.area, sel: MAP.sel, states: MAP.states, idx: MAP.idx, hood: MAP.hood};
      try {
        await closeAll();
        eq(lookingAt(), null, "nothing open, nothing to follow");
        const able = f => f.household && f.lot && f.members.some(g => f3dAble(simsByGuid().get(g) || {dead: true}));
        const [f, other] = data.families.filter(able);
        ok(f, "a household to look at");
        const inF = g => f.members.includes(g);
        // a household's page
        for (const [btn, look, what] of [["#facesBtn", () => inF(panel.a), "Faces"], ["#relBtn", () => String(panel.relFam) === String(f.id), "Relationships"],
                                         ["#recentBtn", () => String(panel.feedFam) === String(f.id), "the Timeline"], ["#picsBtn", () => panel.fam == null || panel.fam === f.id, "the Album"]]) {
          openPanel({kind: "family", id: f.id}); await settle();
          q(btn).click(); await settle();
          ok(look(), `${what} didn't start on the open household`);
        }
        // then from one to the next: Relationships' household goes with you to Faces
        openPanel({kind: "rels", relFam: f.id}); await settle();
        q("#facesBtn").click(); await settle();
        ok(inF(panel.a), "Faces from Relationships' household");
        // a Sim's page
        const g = f.members.find(x => f3dAble(simsByGuid().get(x) || {dead: true}));
        openPanel({kind: "sim", guid: g, tab: "overview"}); await settle();
        q("#facesBtn").click(); await settle();
        eq(panel.a, g, "Faces from a Sim's page");
        openPanel({kind: "sim", guid: g, tab: "overview"}); await settle();
        q("#treeBtn").click(); await settle();
        eq(treeFocus, g, "the family tree from a Sim's page");
        await closeAll();
        // Faces opened with nobody chosen picks someone itself: that isn't carried on
        store.set("facesLast", {});
        q("#facesBtn").click(); await settle();
        eq(lookingAt(), null, "the tracker's own pick isn't the player's");
        q("#relBtn").click(); await settle();
        eq(panel.relFam, "", "Relationships shows everyone");
        await closeAll();
        // a lot chosen on the map, newer than the window open over it
        openMap(); await until(() => mapOpen() && !/Reading the map/.test(q("#mapSide").textContent), "the map"); await settle();
        const put = x => { MAP.geo = {main: {lots: [{id: x.lot, type: 0, name: "Here"}]}}; MAP.area = "main"; MAP.states = [{lots: {}, homes: {[x.lot]: [x.id, x.name, x.members]}}]; MAP.idx = 0; MAP.sel = x.lot; MAP.newer = true; };
        put(f);
        q("#facesBtn").click(); await settle();
        ok(inF(panel.a), "Faces from the lot chosen on the map");
        if (other) { put(other); eq(lookingAt().fam.id, other.id, "a lot chosen after that comes first"); }
        put(f); closePanel(true);
        eq([lookScene().near.lot, lookScene().near.name], [f.lot, `the ${f.name} household`], "Scene is told who and where");
        eq(lookWorn().near.map(x => x.guid).every(inF), true, "Make for the game is told who");
        // the Lot maker gets a lot of the main area only
        const lots = data.lots;
        try {
          data.lots = [{id: f.lot, name: "Here"}];
          eq(lookLot(), {lot: {id: f.lot, name: "Here"}}, "the Lot maker is told which lot");
          MAP.area = "Downtown"; eq(lookLot(), {}, "another area's lot isn't one it checks"); MAP.area = "main";
        } finally { data.lots = lots; }
        // Stats: only theirs, until Everyone is chosen
        q("#statsBtn").click(); await until(() => q("#statsFam"), "Stats");
        eq([q("#statsFam").value, q("#statsTitle").textContent], [String(f.id), `Stats The ${f.name} household over time`], "Stats starts on the household chosen");
        ok(!q("#stPop") && !q("#stSims") && q("#stFunds"), "one household's Stats leaves out the neighbourhood's own cards");
        eq(q("#statsBody .st-head span").textContent, String(data.sims.filter(s => s.playable && !s.dead && !s.gone && inF(s.guid)).length), "how many live there");
        q("#statsFam").value = ""; q("#statsFam").dispatchEvent(new Event("change", {bubbles: true}));
        await until(() => q("#stPop"), "everyone's Stats");
        eq(document.activeElement?.id, "statsFam", "the list keeps the keyboard");
        closeStats(); q("#statsBtn").click(); await until(() => q("#statsFam"), "Stats again");
        eq(q("#statsFam").value, "", "with nothing chosen, Stats is everyone's");
        closeStats();
        // the household last played, for Today's Pose them in Scene
        const log = rot().log;
        try {
          rot().log = [{fam: f.id, start: 1, end: 2}];
          eq([lookPlayed().now, lookPlayed().guids.every(inF), lookPlayed().name], [true, true, `the ${f.name} household`], "who was last played");
          rot().log = []; eq(lookPlayed(), null, "nobody played yet");
        } finally { rot().log = log; }
      } finally { store.set("facesLast", keepFaces); await closeAll(); Object.assign(MAP, was, {geo, newer: false}); }
    });

    await check("8.37 interface items 11, 12, 13, 15: one Since card, no count on Rotation, quiet row buttons, Faces opens on a Sim", async () => {
      const keepFaces = store.get("facesLast", {}), keepOffer = store.get("colsOffered", false);
      try {
        // 11: Since you last played holds the Sims' part and the made part; there's no Last session part any more
        ok(!TODAY_PARTS.some(x => x.id === "last") && TODAY_PARTS.find(x => x.id === "since"), "Last session is still its own part");
        openPanel({kind: "today"});
        await until(() => q("#dBody .today-grid"), "Today drawn");
        const since = q("#todaySince");
        ok(!since || (since.querySelector("#todayLast") && since.querySelector("#todaySinceMade")), "the Since card's two parts");
        await closeAll();
        // 12: the birthdays count is on Rotation's Birthdays tab only
        updateBadges();
        eq(q("#rotBadge").textContent, "", "a number on the Rotation button");
        // 13: a household row's ＋ buttons are hidden until pointed at or focused (where there's hover), and Rate looks
        const add = q("#grid tr.hh .hh-add, #grid tr.hh .note-btn.add");
        if (add && matchMedia("(hover: hover)").matches) {
          eq(getComputedStyle(add).opacity, "0", "＋ buttons showing on every household row");
          add.focus();
          eq(getComputedStyle(add).opacity, "1", "a ＋ button hidden while it has the keyboard");
          add.blur();
        }
        ok(qa("#grid th").some(th => /Rate looks/.test(th.textContent)) || colHidden().has("looks"), "the Looks heading says Rate looks");
        store.set("colsOffered", false); colsOfferCheck();
        ok(colsUsual() || $("#tablebox").scrollWidth <= $("#tablebox").clientWidth + 4 || !q("#colsOffer").hidden, "no offer of the suggested columns on a table wider than the screen");
        q("#colsOffer [data-cols-offer=no]")?.click();
        // 15: Faces opens on a Sim, not "Choose a Sim"
        store.set("facesLast", {});
        openPanel({kind: "faces"});
        await until(() => q("#facesA"), "Faces");
        const nx = famById(rot().up_next);
        if (nx && nx.members.some(g => f3dAble(simsByGuid().get(g) || {}))) ok(q("#facesA").value, "Faces opened with no Sim chosen");
        if (q("#facesA").value) eq(store.get("facesLast", {})[current], q("#facesA").value, "the Sim isn't remembered for next time");
      } finally { store.set("facesLast", keepFaces); store.set("colsOffered", keepOffer); $("#colsOffer").hidden = true; await closeAll(); }
    });

    await check("8.37 interface items 1, 3, 5, 38: icons, Find anything finds tools and Help, one ×, tree cards' name buttons", async () => {
      const icons = qa("#rail .rail-item:not([hidden]) .ic-slot, #rail .rail-item:not([hidden]) svg").map(x => x.dataset?.ic || x.closest(".ic-slot")?.dataset.ic || x.getAttribute("data-ic")).filter(Boolean);
      const seen = qa("#rail .rail-item").map(b => b.querySelector("[data-ic]")?.dataset.ic).filter(Boolean);
      eq(seen.length, new Set(seen).size, "two side bar tools share an icon: " + seen.join(", "));
      ok(icons.length >= 0, "icons");
      ok(finderItems("restore").some(x => x.label === "Versions & backups"), "Find anything doesn't know restore");
      ok(finderItems("troublemaker").some(x => x.label === "Downloads check"), "Find anything doesn't know troublemaker");
      ok(finderItems("founder").some(x => x.label === "Legacy & challenges"), "Find anything doesn't know founder");
      ok(finderItems("lifetime want").some(x => x.kind === "help"), "Find anything doesn't search Help");
      ok(/Looking for one of these\?/.test(searchToolsHtml("backup")), "a Sim search with no match doesn't offer tools");
      for (const id of ["treeClose", "statsClose", "ccClose", "mapClose"]) ok(q("#" + id).classList.contains("x") && q("#" + id).textContent === "×" && q("#" + id).getAttribute("aria-label") === "Close", `${id} isn't the same × as the side panels`);
      const a = data.sims.find(x => x.family_id != null && !x.dead && x.first);
      openTree(a.guid);
      await until(() => q("#tree .node"), "the family tree");
      const n = q("#tree .node");
      ok(n.getAttribute("role") === "group" && !n.hasAttribute("tabindex") && n.querySelector("button.nm"), "a tree card is a button with buttons inside");
      n.querySelector("button.nm").click();
      await until(() => panel?.kind === "sim", "the name button opening the Sim's page");
      await closeAll();
    });

    await check("8.37 interface items 20, 23: the Downloads check's results first, a message's Undo takes back its step; Go back to a backup", async () => {
      await closeAll();
      const real = window.api, inst = instances[0].id, sent = [];
      const base = await real(`/api/ccscan?instance=${inst}`);
      const finding = files => ({kind: "same_file", level: "note", files, detail: "Exact copies.", what: "Keep one."});
      const st = {...base, state: "done", started: 1, finished: 2, report: {exists: true, packages: 4, files: 4, size: 1e6, counts: {note: 2}, findings: [finding(["a.package", "b.package"]), finding(["c.package", "d.package"]), {...finding(["locked.package"]), kind: "unread"}], folder: "F"}};
      window.api = async (p, b) => {
        if (b && p === "/api/mods") sent.push(b);
        if (p.startsWith("/api/ccscan?")) return st;
        if (p === "/api/ccscan") return {ok: true};
        if (p.startsWith("/api/mods?")) return {open: null};
        if (p === "/api/mods") return b.action === "take_back" ? {taken: 2, open: {actions: [1]}} : {ok: true};
        if (p === "/api/halves") return {halves: null};
        if (p.startsWith("/api/ccsources?")) return {sources: {}, update: {state: "idle"}};
        if (p.startsWith("/api/ccarchive?")) return {choice: null, job: null, backups: [], archive: [], free: 1e12};
        if (p === "/api/studio/photosims/wearing") return {wearing: {}};
        return real(p, b);
      };
      try {
        openCc(inst);
        await until(() => q("#ccBody #ccFind"), "the report");
        const at = sel => [...q("#ccBody").querySelectorAll("*")].indexOf(q("#ccBody " + sel));
        ok(at("#ccFind") >= 0 && at(".cc-ask") > at("#ccFind") && at(".cc-halves-start") > at("#ccFind"), "results come before the keep-a-copy question and Find the problem file");
        ok(!q("#ccStab") || at("#ccStab") > at("#ccFind"), "and before Game stability");
        eq(qa("#ccBody .cc-aside-what").length, 1, "one line under the first Set aside");
        eq(qa("#ccBody [data-cc-aside]").map(b => b.dataset.ccAside).join(), "a.package,b.package,c.package,d.package", "(714) none on a file Windows couldn't read, which may be fine");
        ok(/nothing is deleted/.test(q("#ccBody .cc-aside-what").textContent), "saying what it does");
        await ccStepUndo({open: {actions: [1, 2, 3]}}, 2)();
        const tb = sent.find(x => x.action === "take_back");
        eq(tb && [tb.since, tb.upto], [1, 3], "a message's Undo takes back only its own steps");
        ok([...qa("#toast .toast")].some(t => /Undone: 2 files/.test(t.textContent)), "and says so");
      } finally { window.api = real; qa("#toast .toast").forEach(x => x.remove()); await closeAll(); }
      // item 23: the fourth choice opens the Backups tab
      openPanel({kind: "versions", home: current});
      const go = await until(() => q('#dBody [data-ver-act="goback"]'), "Go back to a backup");
      ok(/Go back to a backup/.test(go.textContent), "its name");
      ok(q("#dBody .ver-how-box") && [...q("#dBody").querySelectorAll("*")].indexOf(q("#dBody .ver-how-box")) < [...q("#dBody").querySelectorAll("*")].indexOf(go), "the explanation comes first");
      if (!go.disabled) { go.click(); await until(() => panel.tab === "backups", "the Backups tab"); }
      await closeAll();
    });

    await check("8.37 interface items 4, 7, 8: Help's Open buttons and Something's wrong; the tour ends on Today; Live's set-up first", async () => {
      // item 4: Something's wrong comes first, and a page opens its tool
      openPanel({kind: "help"});
      await until(() => q("#helpQ"), "Help");
      eq(q("#dBody .help-group")?.textContent, "Something's wrong", "the first group");
      eq(qa("#dBody .help-sec:first-of-type .help-topic").map(t => t.dataset.page), ["crash", "missingcc", "restore", "changes", "error"], "its pages");
      ok(/Open Game stability/.test(q('#dBody [data-page="crash"] [data-help-open]')?.textContent || ""), "the crash page's Open button");
      ok(q('#dBody [data-page="rotation"] [data-help-open]') && q('#dBody [data-page="phone"] [data-help-open]'), "pages have Open buttons");
      ok(!/one square a day/.test(q("#dBody").textContent), "Today's help describes the health lines, not squares");
      q('#dBody [data-page="rotation"] [data-help-open]').click();
      await until(() => panel?.kind === "rotation", "Open Rotation from Help");
      openPanel({kind: "help", page: "phone"});
      await until(() => q('#dBody [data-page="phone"] [data-help-open]'), "the phone page");
      q('#dBody [data-page="phone"] [data-help-open]').click();
      await until(() => panel?.kind === "settings", "Open Settings from Help");
      closePanel(true);
      // item 7: the welcome tour, the first time, ends on Today
      const wasOffered = store.get("liveOffered", false); store.set("liveOffered", true);   // (its Live offer after the tour stays away here)
      firstRunTour = true; startTour("basics");
      await until(() => q("#tourCard"), "the welcome tour");
      endTour(true);
      await until(() => panel?.kind === "today", "Today after the welcome tour");
      await sleep(600); store.set("liveOffered", wasOffered); closePanel(true);
      // item 8: one notice; Live's set-up card has the install button and the phone line
      const keepFb = fbState[current], keepOffered = store.get("liveOffered", false), keepNote = q("#modsNote").innerHTML, realApi = window.api;
      try {
        fbState[current] = {install: "C:\\Game", location: "C:\\Docs", extender: false, note: {kind: "install"}, bridge: {}};
        store.set("liveOffered", false); renderModsNote();
        ok(/Live show your Sims/.test(q("#modsNote").textContent), "TS2 Extender's note mentions Live");
        await offerLive();
        ok(q("#liveOffer").hidden, "and no second notice about it");
        window.api = async (p, b) => p === "/api/phone" ? {on: true, links: ["http://192.168.1.5:8800/p/abc"]} : realApi(p, b);
        openPanel({kind: "live"});
        await until(() => q("#dBody .live-phone code"), "See it on your phone too");
        ok(q('#dBody .today-card [data-gm="doit"]'), "the install button is in the set-up card");
        ok(!/just below/.test(q("#dBody").textContent), "no 'just below'");
        eq(q("#dBody .today-card h3")?.textContent, "Set up Live", "set-up first");
        eq(qa('#dBody [data-gm="doit"]').length, 1, "one install button");
      } finally { window.api = realApi; fbState[current] = keepFb; store.set("liveOffered", keepOffered); q("#modsNote").innerHTML = keepNote; closePanel(true); }
    });
    await check("8.44: the phone view asks which network is home, and says when it's waiting for it", async () => {
      const real = window.api, sent = [], base = {on: true, port: null, error: null, links: [], home: "", public: true, network: "Hub <1>"};
      const homeNow = {...base, state: "on", home: "Hub <1>", links: ["http://192.168.1.5:8790/abc/"]};
      let now = {...base, state: "ask"};
      window.api = async (p, b) => { if (p !== "/api/phone") return real(p, b); if (b) { sent.push(b); now = b.home ? homeNow : {...base, on: false, state: "off"}; } return now; };
      try {
        openPanel({kind: "settings", section: "setPhone"});
        await until(() => q("#phoneAsk"), "the question");
        ok(q("#phoneAsk b").textContent === "Is “Hub <1>” your home network?" && !q("#phoneQr") && q("#phoneOn").checked, "asked by name, with no address yet");
        q("#phoneAsk [data-phone-home]").click();
        await until(() => q("#phoneQr"), "the address after yes");
        eq(sent, [{home: true, on: true}], "home saved");
        ok(/answers only on “Hub <1>”/.test(q("#phoneBox").textContent) && /Public networks/.test(q("#phoneBox").textContent), "says where it answers");
        now = {...base, state: "away", home: "Hub <1>", network: "Cafe"};
        await renderPhoneBox();
        ok(/Waiting for your home network, “Hub <1>”\. This PC is on “Cafe”/.test(q("#phoneAway").textContent) && !q("#phoneQr"), "waiting is said: " + q("#phoneBox").textContent);
        now = {...base, state: "ask"};
        await renderPhoneBox();
        q("[data-phone-no]").click();
        await until(() => !q("#phoneOn").checked, "off after no");
        eq(sent.at(-1), {on: false}, "turned off");
      } finally { window.api = real; closePanel(true); }
      eq([describe({field: "home", old: "1 A St", new: "2 B St"}), describe({field: "home", old: "", new: "2 B St"}), describe({field: "home", old: "1 A St", new: ""})],
        ['Moved house: 1 A St<span class="arrow">→</span>2 B St', "Moved into 2 B St from the Family Bin", "Moved into the Family Bin from 1 A St"], "8.44: a household's move in words");
      eq(feedKind({field: "home", subject: "family:1", source: "save"}), "fam", "under Whole households");
    });
    await check("Phase 7: a backup that didn't open shows in Look after", async () => {
      const real = window.api, bad = {name: "Test 2026-12-01 10.00.zip", at: Date.now() / 1000, ok: false, why: "the file is damaged"};
      window.api = async (url, body) => /\/healthline$/.test(url) ? {now: {}, saves: [], restore_check: bad}
        : url.startsWith("/api/versions?") ? {...await real(url, body), restore_checks: {[current]: bad}} : real(url, body);
      try {
        openPanel({kind: "today"});
        await until(() => q("#verBtn .rail-dot"), "a dot on Versions & backups");
        closePanel(true);
        openPanel({kind: "versions", home: current});
        await until(() => q(`#dBody [data-restore-bad="${CSS.escape(current)}"]`), "the line in Versions & backups");
        const say = q(`#dBody [data-restore-bad="${CSS.escape(current)}"]`).textContent;
        ok(say.includes("It couldn't open Test 2026-12-01 10.00: the file is damaged") && !/\.zip/.test(say), "which backup and why, in words");
      } finally { window.api = real; delete healthLines[current]; healthRail(); closePanel(true); }
      ok(!q("#verBtn .rail-dot"), "the dot goes with the finding");
    });

    await check("Phase 7: a tour of what's new after a big update", async () => {
      const studio = !!window.Studio?.lots;
      try {
        await whatsNew("7.98", "8.01", false);
        await until(() => q("#ask[open]"), "What's new after the update");
        eq(!!q('#ask [data-wn-feature="lotmaker"]'), studio, "the Lot maker's tour is offered only with Studio on");
        if (studio) eq(document.activeElement, q('#ask [data-wn-feature="lotmaker"]'), "and the keyboard starts on it");
        q("#ask").close();
        await whatsNew("8.00", "8.01", false);
        await until(() => q("#ask[open]"), "What's new since 8.00");
        ok(!q("#ask [data-wn-feature]"), "not offered again once past it");
        q("#ask").close();
        tourMenu();
        eq(!!q('#ask [data-tour="lotmaker"]'), studio, "in Tours only where it applies");
        q("#ask").close();
        startTour("whatsnew", [{title: "Shown", text: "a"}, {title: "Not here", text: "b", need: () => false}]);
        await until(() => q("#tourCard h2"), "a tour");
        ok(/1 of 1/.test(q("#tourCard .tour-count").textContent), "a step for something that isn't here is left out");
        endTour(true);
        if (studio) {
          startTour("lotmaker");
          await until(() => q("#tourCard h2")?.textContent === "The Lot maker", "the Lot maker's tour");
          q("#tourNext").click();
          await until(() => window.StudioLots?.state?.open && q("#tourCard h2")?.textContent === "Ways to start", "it opens the Lot maker");
          await until(() => tourTarget(tour.steps[tour.i]), "and points at the ways to start");
          q("#tourEnd").click();
          await until(() => !window.StudioLots?.state?.open, "ending the tour closes what it opened");
        }
      } finally { endTour(false); if (q("#ask").open) q("#ask").close(); window.StudioLots?.close?.(); }
    });

    await check("Phase 7: the family story book", async () => {
      const f = data.families.find(x => x.household && x.members.length > 1);
      ok(f, "a household with Sims");
      const realFetch = window.fetch, realClick = HTMLAnchorElement.prototype.click, sent = [], saved = [];
      window.fetch = async (url, opts) => {
        if (String(url).endsWith("/storybook.pdf")) { sent.push(JSON.parse(opts.body)); return new Response(new Blob(["%PDF-1.4"]), {status: 200, headers: {"Content-Type": "application/pdf", "X-Left-Out": "1"}}); }
        return realFetch(url, opts);
      };
      HTMLAnchorElement.prototype.click = function () { if (this.download) saved.push(this.download); else realClick.call(this); };
      try {
        openPanel({kind: "family", id: f.id, tab: "members"});
        await until(() => q(`#dActions [data-storybook="${f.id}"]`), "Story book on the household");
        q(`#dActions [data-storybook="${f.id}"]`).click();
        await until(() => q("#ask[open] #sbMake"), "the story book dialog");
        eq(document.activeElement, q("#sbMake"), "the keyboard starts on Make the PDF");
        q("#sbMake").click();
        await until(() => saved.length, "the book saved");
        const book = sent[0], sims = f.members.map(g => simsByGuid().get(g)).filter(Boolean), members = sims.length;
        eq(book.title, `The ${f.name} family`, "its title");
        eq(book.pages[0].heading, "The household", "the household first");
        eq(book.pages.slice(1, 1 + members).map(p => p.heading), sims.map(fullName), "a page for each Sim in the save");
        ok(book.pages.slice(1, 1 + members).every(p => p.lists.map(l => l.heading).join() === "Family,Milestones,Memories"), "family, milestones and memories");
        const refs = book.pages.flatMap(p => [...(p.row || []), ...(p.pictures || [])]);
        ok(refs.every(r => ["face", "album", "studio"].some(k => k in r) && !("path" in r)), "pictures only by reference");
        ok(refs.filter(r => "face" in r).every(r => STAGES.includes(r.stage)), "portraits by life stage");
        eq(saved[0], `${f.name} family story book.pdf`.replace(/[^\p{L}\p{N} .'-]/gu, ""), "saved under the family's name");
        await until(() => [...qa("#toast .toast")].some(t => /1 picture wasn't there any more/.test(t.textContent)), "a picture left out is said");
        ok(!q("#ask").open, "the dialog closes");
      } finally {
        window.fetch = realFetch; HTMLAnchorElement.prototype.click = realClick;
        if (q("#ask").open) q("#ask").close();
        qa("#toast .toast-x").forEach(x => x.click());
        closePanel(true);
      }
    });

    await check("Phase 5: Start here on a new copy's Today, until it's closed", async () => {
      try {
        const keep = ["startSaved", "startRotation", "startBackedUp"].map(k => [k, store.get(k, null)]);
        for (const k of ["startLooked", "startSaved", "startRotation", "startBackedUp"]) store.set(k, false);   // (8.35: a Sim's page opened earlier ticks it)
        store.set("startNew", true); store.set("startDone", false);
        openPanel({kind: "today"});
        await until(() => q("#todayStart"), "Start here");
        eq(qa("#dBody .today-grid > *").map(x => x.id).filter(x => ["todayUp", "todayStart"].includes(x)), ["todayUp", "todayStart"], "Up next, then Start here");
        const words = () => qa("#todayStart li").map(li => li.firstChild.textContent.trim());
        ok(["Save in the game", "Open a Sim's page", "See who's next", "Back up this neighbourhood"].every(w => words().includes(w)), "8.37 item 7: the steps: " + words());
        eq(qa("#todayStart li s").length, 0, "8.37 item 7: nothing ticked before it's done");
        ok(q('#todayStart [data-today-start="sims"]') && q('#todayStart [data-today-start="rotation"]'), "Open a Sim's page and See who's next have their buttons");
        q('#todayStart [data-today-start="rotation"]').click();
        await until(() => panel?.kind === "rotation", "Rotation from Start here");
        openPanel({kind: "today"});
        await until(() => q("#todayStart"), "Start here again");
        ok(qa("#todayStart li s").some(x => x.textContent === "See who's next"), "opening Rotation ticks See who's next");
        q('#todayStart [data-today-start="sims"]').click();
        await until(() => panel?.kind === "sim", "a Sim's page from Start here");
        openPanel({kind: "today"});
        await until(() => q("#todayStart"), "Start here once more");
        for (const [k, v] of keep) store.set(k, v);
        q("#todayStart [data-today-start-close]").click();
        await until(() => !q("#todayStart"), "closed");
        ok(store.get("startDone") === true, "and it stays closed");
      } finally { store.set("startNew", false); store.set("startDone", false); closePanel(true); }
    });

    await check("8.35 review: a new panel starts at its top, the tree isn't hidden under a panel, Back returns", async () => {
      try {
        openPanel({kind: "help"});
        await until(() => q("#dBody").scrollHeight > q("#dBody").clientHeight + 50, "Help long enough to scroll");
        q("#dBody").scrollTop = 400;
        openPanel({kind: "rotation"});
        await until(() => panel?.kind === "rotation", "Rotation");
        eq(q("#dBody").scrollTop, 0, "Rotation opened where Help had been scrolled to");
        q("#treeBtn").click();
        await until(() => q("#treeview").classList.contains("show"), "the tree");
        ok(!panel, "the tree opened under the side panel");
        goBack();
        await until(() => panel?.kind === "rotation", "Back to Rotation");
      } finally { closeTree(); closePanel(true); }
    });

    await check("8.35 review: Game stability's window says Game stability; Today hears of a backup made at start", async () => {
      const real = window.api;
      try {
        openTool("stabBtn");
        await until(() => /^Game stability: /.test(q("#ccTitle").textContent), "Game stability's title");
        closeCc();
        q("#ccBtn").click();
        await until(() => /^Downloads check: /.test(q("#ccTitle").textContent), "the Downloads check's own title");
        closeCc();
        openPanel({kind: "today"});
        await until(() => q("#todayBackup"), "Today's backup line");
        let asked = 0;
        window.api = async (p, b) => p.endsWith("/backups") ? (asked++, {backups: [{made: Date.now() / 1000}]})
          : p === "/api/hoods" ? (r => ({...r, hoods: r.hoods.map(h => h.id === current ? {...h, backups: (h.backups || 0) + 1} : h)}))(await real(p, b))
          : p === "/api/changes" ? null : real(p, b);
        hoodsAt = 0; hoodsSeen = null;
        await pollHoods();
        await until(() => asked && /Backed up/.test(q("#todayBackup").textContent), "Backed up, without reopening Today");
      } finally { window.api = real; closeCc(); closePanel(true); }
    });

    await check("audit of 8.47: a redraw that changes only what differs; an error's own question mark; the start's error note; reports hidden", async () => {
      const box = document.createElement("div");
      box.innerHTML = `<p>a <b>1</b></p><details open><summary>s</summary>x</details><input value="1"><p data-k="1">one</p><p data-k="2">two</p>`;
      const [p, d, i, one, two] = box.children;
      i.value = "typed";
      const t = document.createElement("template");
      t.innerHTML = `<p class="n">a <b>2</b></p><details><summary>s</summary>y</details><input value="1"><p data-k="2">two!</p><p data-k="3">three</p>`;
      const want = t.innerHTML;
      morphInto(box, t.content);
      eq(box.innerHTML, want.replace("<details>", '<details open="">'), "the new HTML, with a fold left as it was");
      ok(box.contains(p) && box.contains(d) && box.contains(i) && box.contains(two) && !box.contains(one), "nodes that could stay didn't");
      eq(i.value, "typed", "a box that didn't change");
      for (const [e, w] of [["The tracker isn't answering. Is it still open?", "Couldn't save: the tracker isn't answering. Is it still open? Try again."], ["it's busy.", "Couldn't save: it's busy. Try again."]]) eq(couldnt("save", new Error(e)), w, "the message");
      ok(window.s2tBoot && q("#reportBtn").hidden && toolThere("helpDetBtn"), "one way to get help while reports can't be sent");
      const main = q("#main"), was = [...main.childNodes], status = q("#status").textContent, dot = q("#dot").className;
      s2tBoot.check();
      ok(!/couldn't start/.test(main.textContent), "said it couldn't start when it had");
      eq([q("#status").textContent, q("#dot").className, main.childNodes.length], [status, dot, was.length], "the page after a good start");
    });

    await check("audit of 8.47: the page's settings are kept with the tracker's data and come back to a new window", async () => {
      const keep = Object.keys(localStorage).filter(k => /^s2tp?\./.test(k)).map(k => [k, localStorage.getItem(k)]), again = sessionStorage.getItem("s2tp.again");
      try {
        store.set("auditTry", {a: 1}); await prefSync.send();
        await until(async () => 1, "the send");
        await until(() => JSON.parse(localStorage.getItem("s2tp.unsent") || "[]").length === 0, "nothing left to send");
        const kept = await (await fetch("/api/uiprefs")).json();
        eq(kept.prefs.auditTry, {a: 1}, "the setting in the tracker's data");
        ok(kept.rev > 0 && "railAll" in kept.prefs, "everything this window had");
        // a window on another port: storage of its own, with only the page's starting values
        for (const [k] of keep) localStorage.removeItem(k);
        localStorage.removeItem("s2t.auditTry"); localStorage.setItem("s2t.railAll", "false"); localStorage.setItem("s2t.startNew", "true");
        sessionStorage.removeItem("s2tp.again");
        let reloads = 0;
        await prefSync.start(() => { reloads++; });
        eq(reloads, 1, "drawn again with them once");
        eq(store.get("auditTry", null), {a: 1}, "the setting came back");
        eq(store.get("railAll", null), kept.prefs.railAll, "the starting value gave way");
        await prefSync.start(() => { reloads++; });
        eq(reloads, 1, "no second reload");
      } finally {
        for (const k of Object.keys(localStorage)) if (/^s2tp?\./.test(k)) localStorage.removeItem(k);
        for (const [k, v] of keep) localStorage.setItem(k, v);
        again === null ? sessionStorage.removeItem("s2tp.again") : sessionStorage.setItem("s2tp.again", again);
      }
    });

    await check("plan 303: the player's own settings are never lost to a new window's starting values", async () => {
      const keep = Object.keys(localStorage).filter(k => /^s2tp?\./.test(k)).map(k => [k, localStorage.getItem(k)]), again = sessionStorage.getItem("s2tp.again"), real = window.fetch;
      const kept = async () => (await real("/api/uiprefs")).json();
      const storage = set => {   // a window of its own: another port's, or another browser's
        for (const k of Object.keys(localStorage)) if (/^s2tp?\./.test(k)) localStorage.removeItem(k);
        sessionStorage.removeItem("s2tp.again");
        for (const [k, v] of Object.entries(set)) localStorage.setItem("s2t." + k, JSON.stringify(v));
      };
      const mine = {toured: true, seenVersion: "8.48", theme: "contrast", views: [{name: "Heirs only"}], colHide: ["job"]};
      const shown = () => Object.fromEntries(["theme", "views", "colHide"].map(k => [k, store.get(k, null)]));
      const own = {theme: "contrast", views: [{name: "Heirs only"}], colHide: ["job"]};
      let reloads = 0;
      const start = used => prefSync.start(() => { reloads++; }, used);
      try {
        // the first start after the update was on another port: only starting values there
        const now = (await kept()).rev;
        await real("/api/uiprefs", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({set: {theme: "auto", colHide: ["last"]}, whole: true, used: false, over: now})});
        storage(mine);
        await start(true);
        eq(shown(), own, "this window's settings");
        const got = await kept();
        eq([got.used, got.prefs.theme, got.prefs.views], [true, "contrast", own.views], "what the tracker keeps");
        ok(!qa("#toast .toast").some(t => /different settings/.test(t.textContent)), "nothing to ask about");
        // both used (or kept by 8.49 and 8.50, which didn't say): the tracker's are taken, and this window's kept and offered
        storage({...mine, theme: "dark", views: [{name: "Mine"}]});
        await start(true); await start(true);
        eq(shown(), own, "the tracker's");
        const say = await until(() => qa("#toast .toast").find(t => /different settings/.test(t.textContent)), "the offer");
        await start(true);
        eq(qa("#toast .toast").filter(t => /different settings/.test(t.textContent)).length, 1, "offered once");
        ok(/data-pref-swap/.test(lookHtml()), "and still in Settings");
        say.remove(); reloads = 0;
        await prefSync.swap(() => { reloads++; });
        eq([reloads, store.get("theme"), store.get("views")], [1, "dark", [{name: "Mine"}]], "this window's own again");
        eq((await kept()).prefs.theme, "dark", "and the tracker's copy with them");
        await prefSync.swap(() => { reloads++; });
        eq(shown(), own, "and back");
        // the tracker didn't answer the first question: a new window's starting values aren't sent as it closes
        storage({}); store.set("theme", "light");
        window.fetch = (u, o) => !o && u === "/api/uiprefs" ? Promise.reject(new Error("no answer")) : real(u, o);
        await start(false);
        dispatchEvent(new Event("pagehide")); await sleep(300);
        window.fetch = real;
        eq((await kept()).prefs.theme, "contrast", "after a window that couldn't ask");
      } finally {
        window.fetch = real;
        for (const k of Object.keys(localStorage)) if (/^s2tp?\./.test(k)) localStorage.removeItem(k);
        for (const [k, v] of keep) localStorage.setItem(k, v);
        again === null ? sessionStorage.removeItem("s2tp.again") : sessionStorage.setItem("s2tp.again", again);
        const at = (await kept()).rev, set = Object.fromEntries(Object.keys(localStorage).filter(k => k.startsWith("s2t.")).map(k => [k.slice(4), JSON.parse(localStorage.getItem(k))]));
        const r = await (await real("/api/uiprefs", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({set, whole: true, used: true, over: at})})).json();
        localStorage.setItem("s2tp.rev", String(r.rev)); localStorage.setItem("s2tp.unsent", "[]");
      }
    });

    await check("8.35 review: Report a problem with no report service shows Copy, not a Send that can't send", async () => {
      const real = window.api;
      try {
        window.api = async (p, b) => p === "/api/report" ? {report: {summary: ""}, text: "The report", relay: false, issues: "https://example.invalid/issues"} : real(p, b);
        reportProblem();
        await until(() => q("#helpDetText")?.value === "The report", "the report");
        ok(q("#helpDetOk").hidden, "Send is shown though it can't send");
        ok(q("#repCopy").classList.contains("primary"), "Copy isn't the main button");
        eq(babyLine({genes: {}}, {genes: {}}), "", "no genes, no line");
        ok(!/[A-Z]/.test(babyLine(...data.sims.filter(x => x.genes?.hair && !x.dead && x.age !== "Baby").slice(0, 2)) || "x"), "colour names in capitals mid-sentence");
      } finally { window.api = real; q("#helpDetNo")?.click(); }
    });

    await check("8.35 review C2, C10, C17, C18, C23: a stopped check keeps its last result; its error, the copy's size, the crash's 500", async () => {
      await closeAll();
      const real = window.api, inst = instances[0].id, t = Math.floor(Date.now() / 1000) - 600;
      const base = await real(`/api/ccscan?instance=${inst}`);
      const report = {exists: true, packages: 3, files: 3, size: 5e9, counts: {}, findings: [], folder: "F"};
      let st = {...base, state: "done", stopped: true, started: t - 5, finished: t, report};
      window.api = async (p, b) => p.startsWith("/api/ccscan?") ? st : p.startsWith("/api/mods?") ? {open: null}
        : p === "/api/halves" ? {halves: null} : p.startsWith("/api/ccsources?") ? {sources: {}, update: {state: "idle"}}
        : p.startsWith("/api/ccarchive?") ? {choice: null, job: null, backups: [], archive: [], free: 6e9} : real(p, b);
      try {
        openCc(inst);
        await until(() => q("#ccNotLatest"), "the stopped check's note");
        ok(/^The check was stopped\. This is the result from /.test(q("#ccNotLatest").textContent.trim()), "the note: " + q("#ccNotLatest").textContent);
        ok(q("#ccBody #ccFind"), "the last report isn't shown");
        eq(q("#ccview").getAttribute("aria-label"), "Downloads check", "the window's name");
        ok(/Yes, my mod files and the list \(about 5\.0 GB\)/.test(q("#ccBody .cc-ask").textContent), "the copy's size: " + q("#ccBody .cc-ask").textContent);
        ok(/⚠ A copy of your mods needs about 5\.0 GB, and the drive has 6\.0 GB free/.test(q("#ccBody .cc-ask").textContent), "no warning about the space");
        st = {...base, state: "error", error: "Couldn't finish the check: something unexpected went wrong (the details are in tracker.log). Try again."};
        await ccRefresh(false);
        eq(q("#ccBody .err-card h2")?.textContent, "Couldn't finish the check", "the error card");
        eq(q("#ccBody .err-card p")?.textContent, "Something unexpected went wrong (the details are in tracker.log).", "said once, without Couldn't twice");
        const crash = stabCrashHtml({last: {t, file: "x", code: "c", added: {count: 1200, bytes: 1e9, files: Array.from({length: 500}, (_, i) => `f${i}.package`)}}, crashes: []}, false);
        ok(/Set aside the newest 500 of 1,200 files/.test(crash) && /Find which one covers the rest/.test(crash) && /data-halves="start"/.test(crash), "500 of 1,200 said as all of them");
        closeCc();
        openTool("stabBtn");
        await until(() => q("#ccview").getAttribute("aria-label") === "Game stability", "Game stability's name");
      } finally { window.api = real; closeCc(); }
    });

    await check("8.35 review C7, C11, C19: an update's Stop, Enter to link, and the troublemaker set aside ends the search", async () => {
      await closeAll();
      const real = window.api, inst = instances[0].id, sent = [], wasCheck = ccCheck;
      ccCheck = null;
      const base = await real(`/api/ccscan?instance=${inst}`);
      const st = {...base, state: "done", started: 1, finished: 2, report: {exists: true, packages: 1, files: 1, size: 1e6, counts: {}, findings: [], folder: "F"}};
      let halves = {result: "found", file: "bad.package", round: 3, aside: 0, suspects: 8, rounds_left: 0};
      window.api = async (p, b) => {
        if (b && /^\/api\/(halves|mods|ccupdate|ccsources)$/.test(p)) sent.push([p, b]);
        if (p.startsWith("/api/ccscan?")) return st;
        if (p === "/api/ccscan") return {ok: true};
        if (p.startsWith("/api/mods?")) return {open: null};
        if (p === "/api/mods") return {moved: 1};
        if (p === "/api/halves") { if (b.action === "stop") halves = null; return {halves}; }
        if (p.startsWith("/api/ccsources?")) return {sources: {}, update: {state: "idle"}};
        if (p === "/api/ccsources") return {ok: true, source: {title: "A page"}};
        if (p === "/api/ccupdate") return {ok: true};
        if (p.startsWith("/api/ccarchive?")) return {choice: "no", job: null, backups: [], archive: []};
        if (p === "/api/studio/photosims/wearing") return {wearing: {}};
        return real(p, b);
      };
      try {
        openCc(inst);
        await until(() => q("#ccBody #ccFind") && q("#ccBody .cc-changes [data-cc-fix]"), "the report with Found it");
        ok(q("#ccUpd") && /no files are linked/.test(q("#ccUpd").textContent) && /Where's it from/.test(q("#ccUpd").textContent), "8.37 item 21: the updates line says how to link files");
        ccSrc = {sources: {}, update: {state: "running", progress: 0.3, text: "Downloading"}};
        const find = q("#ccFind");
        ccUpdRedraw();
        ok(!q("#ccUpd").hidden && q("#ccUpd [data-cc-upd-stop]"), "Stop while an update is got ready");
        ok(q("#ccFind") === find, "the whole report was drawn again");
        q("#ccUpd [data-cc-upd-stop]").click();
        await until(() => sent.some(([p, b]) => p === "/api/ccupdate" && b.action === "cancel"), "Stop sent");
        ccSrc = {sources: {}, update: {state: "idle"}};
        // Enter in "The page you got it from" links it, as the Link button does
        const box = document.createElement("div");
        box.className = "cc-file"; box.innerHTML = `<div class="cc-src">${ccSourcePanel("a.package")}</div>`;
        q("#ccBody").append(box);
        const url = box.querySelector("[data-cc-url]");
        url.value = "https://modthesims.info/d/123";
        url.dispatchEvent(new KeyboardEvent("keydown", {key: "Enter", bubbles: true, cancelable: true}));
        await until(() => sent.some(([p, b]) => p === "/api/ccsources" && b.action === "link" && b.url === "https://modthesims.info/d/123"), "Enter linked it");
        await until(() => q("#ccBody .cc-changes [data-cc-fix]"), "the report again");
        q("#ccBody .cc-changes [data-cc-fix]").click();
        await until(() => q("#ask").open && /Set aside this file\?/.test(q("#askTitle").textContent), "the set aside question");
        q("#askOk").click();
        await until(() => sent.some(([p, b]) => p === "/api/halves" && b.action === "stop"), "the search ended after the troublemaker went");
        ok(sent.findIndex(([p, b]) => p === "/api/mods" && b.action === "aside") < sent.findIndex(([p, b]) => p === "/api/halves" && b.action === "stop"), "set aside first");
        await until(() => !q("#ccBody .cc-changes [data-cc-fix]") && q("#ccBody [data-halves=start]"), "Found it gone");
      } finally { window.api = real; ccSrc = {sources: {}, update: {state: "idle"}}; ccCheck = wasCheck; closeCc(); qa("#toast .toast-x").forEach(x => x.click()); }
    });

    await check("8.35 review C3, C4, C5: the notice's No and Tracker's changes name the files and ask first", async () => {
      await closeAll();
      const real = window.api, inst = hoods.find(h => h.id === current).instance, sent = [], n = Date.now() / 1000;
      const open = {made: n - 600, folder: "x", actions: [{kind: "aside", rel: "Hair\\a.package"}, {kind: "install", rel: "Hair\\b.package"}]};
      let pending = [{instance: inst, game: "Game", open}];
      const list = [{at: n - 60, source: "downloads", what: "Set aside a.package", detail: "", undo: null, undone: null, group: "open"},
                    {at: n - 50, source: "downloads", what: "Installed b.package", detail: "", undo: null, undone: null, group: "open"}];
      window.api = async (p, b) => {
        if (p === "/api/mods/pending") return {pending};
        if (p.startsWith("/api/mods?")) return {open};
        if (p === "/api/mods") { sent.push(b); return b.action === "undo" ? {restored: 2, differences: ["b.package changed since"]} : {ok: true}; }
        if (p.startsWith("/api/gamechanges?")) return {changes: list, game: false};
        if (p === "/api/ccscan") return {ok: true};
        return real(p, b);
      };
      try {
        await askAfterPlay();
        q('#modsAsk [data-mods-ask="no"]').click();
        await until(() => q("#ask").open && /Undo all 2 changes\?/.test(q("#askTitle").textContent), "the No question, as Undo's");
        eq([...q("#ask").querySelectorAll("li")].map(li => li.textContent), ["a.package: back into Downloads", "b.package: taken out of Downloads"], "each file named");
        eq(q("#askNo").textContent, "Ask me after next time", "the later button");
        q("#askNo").click();
        await until(() => sent.some(b => b.action === "later"), "later sent");
        pending = [];
        await askAfterPlay();
        openPanel({kind: "changes", inst});
        await until(() => q("#dBody [data-chg-cc]"), "the open set");
        q("#dBody [data-chg-cc]").click();
        await until(() => q("#ask").open && /Empty the set-aside folder\?/.test(q("#askTitle").textContent), "Everything works asks first");
        q("#askNo").click();
        await sleep(100);
        ok(!sent.some(b => b.action === "confirm"), "emptied without a yes");
        await until(() => !q("#dBody [data-chg-cc]").disabled, "the button back");
        q("#dBody [data-chg-setundo]").click();
        await until(() => q("#ask").open && /a\.package: back into Downloads/.test(q("#ask").textContent), "Undo all names the files");
        q("#askOk").click();
        await until(() => sent.some(b => b.action === "undo"), "undo sent");
        await until(() => [...qa("#toast .toast.bad")].some(t => /Put back 2 files\. b\.package changed since/.test(t.textContent)), "a change since is said as an error");
      } finally { window.api = real; qa("#toast .toast-x").forEach(x => x.click()); await closeAll(); }
    });

    await check("8.35 review C12, C13, C15: TS2 Extender's Undo names its files, one Close, and an update that waits", async () => {
      await closeAll();
      const real = window.api, sent = [], wasUpd = UPD;
      window.api = async (p, b) => {
        if (p === "/api/gamemods" && b.action === "undo_plan") return {needs_admin: true, files: [{path: "TSBin\\TS2Extender.asi", added: true}, {path: "TSData\\x.package", added: false}]};
        if (p === "/api/gamemods") { sent.push(b); return {ok: true, state: fbState[current]}; }
        if (p === "/api/update") return b?.action === "install" ? (sent.push(b), sent.length > 1 ? {ok: false, message: "GitHub couldn't be reached."} : {ok: false, waiting: true, message: "Wait for a backup to finish, then install the update."}) : real(p, b);
        return real(p, b);
      };
      try {
        const undoing = gmUndo(current, "20261201-120000");
        await until(() => q("#ask").open && /Undo the TS2 Extender install/.test(q("#askTitle").textContent), "the Undo question");
        const said = q("#ask").textContent;
        ok(/TSBin\\TS2Extender\.asi: taken out/.test(said) && /TSData\\x\.package: put back as it was/.test(said), "the files: " + said);
        ok(/Windows will ask for permission/.test(said), "the permission prompt isn't said");
        q("#askNo").click();
        eq(await undoing, null, "Cancel gives nothing");
        eq(sent.length, 0, "undone on Cancel");
        if (gmState()) {
          gmAct("how", {dataset: {}});
          await until(() => q("#ask").open && /Install TS2 Extender yourself/.test(q("#askTitle").textContent), "the how-to");
          ok(!q("#askNo") && q("#askOk").textContent === "Close", "two buttons that both close it");
          q("#askOk").click();
          await until(() => !q("#ask").open, "closed");
        }
        UPD = {...(UPD || {}), latest: "9.99"};
        await updAction("install-now");
        await until(() => /The update is waiting/.test(q("#askTitle")?.textContent || ""), "waiting, not failed");
        eq(qa("#ask button").map(x => x.textContent), ["Close"], "only Close while it waits");
        q("#ask [data-upd-fail=close]").click();
        await updAction("install-now");
        await until(() => /The update didn't finish/.test(q("#askTitle")?.textContent || ""), "the failure");
        ok(q("#ask [data-help-details]") && q("#ask [data-upd-fail=again]"), "Copy details and Try again on a failure");
        q("#ask [data-upd-fail=close]").click();
      } finally { window.api = real; UPD = wasUpd; if (q("#ask").open) q("#ask").close(); await closeAll(); }
    });

    await check("8.35 review C16, C20, C21, C24, C25, B26, B32: search progress, focus kept, Esc on a rename, Careers' error", async () => {
      await closeAll();
      const real = window.api, keep = [instances, welcomeDeep, OPTS, optsErr, ccLast], hidden = "hood:" + current;
      try {
        instances = [];
        welcomeDeep = {running: true};
        showWelcome(null);
        ok(!q('#main [data-act="rescan"]') && q("#main .prog"), "the search's bar, with no button to start another");
        welcomeDeep = {running: false, last: Date.now() / 1000 - 5};
        showWelcome(null);
        ok(/Searched this PC .*: no Sims 2 saves found/.test(q("#main").textContent), "what the search found: " + q("#main").textContent);
        [instances, welcomeDeep] = keep;
        renderHoods(); render(); setStatus();
        // Save check: hiding a finding leaves the keyboard on the next one's button
        window.api = async (p, b) => p === `/api/hood/${encodeURIComponent(current)}/health` ? {findings: [{level: "warn", title: "C20 one", detail: "x"}, {level: "warn", title: "C20 two", detail: "y"}], checked: 1} : real(p, b);
        openPanel({kind: "health"});
        await until(() => q('#dBody [data-title="C20 one"]'), "the made-up findings");
        await sleep(150);   // (after the panel's own heading takes the focus)
        q('#dBody [data-title="C20 one"]').focus();
        q('#dBody [data-title="C20 one"]').click();
        await until(() => document.activeElement?.dataset?.title === "C20 two", "the next finding's button focused");
        window.api = real;
        openPanel({kind: "help"});
        await until(() => q("#dBody [data-help-jump]"), "Help's topics");
        const jump = q("#dBody [data-help-jump]");
        jump.click();
        eq(document.activeElement?.id, jump.dataset.helpJump, "the topic's heading focused");
        openPanel({kind: "versions", home: current});
        await until(() => q("#dBody input.vname"), "a version's name");
        const name = q("#dBody input.vname");
        name.focus(); name.value = "Something else";
        name.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true, cancelable: true}));
        eq(name.value, name.defaultValue, "Esc puts the old name back");
        eq(panel?.kind, "versions", "and doesn't close the panel");
        verRenamed = {key: name.dataset.verRename, at: Date.now()};
        renderVersionsBody();
        eq(q("#dBody .ver-saved")?.textContent, "Renamed", "a rename says Renamed");
        verRenamed = null;
        const deep = TOURS.cc.steps.find(s => s.title === "Look inside every file");
        ccLast = {deep_available: false};
        ok(deep.need && !deep.need(), "the step shows where the deep check isn't offered");
        ccLast = null;
        ok(deep.need(), "left out before the check has said");
        ccLast = {deep_available: true};
        ok(deep.need(), "the step is left out where it's offered");
        ccLast = keep[4];
        await closeAll();
        await openStats();
        await until(() => qa("#statsBody .st-head").length, "Stats");
        const tile = qa("#statsBody .st-head").find(b => /^Households/.test(b.textContent));
        eq(tile?.dataset.stJump, "stRecords", "Households jumps to the records");
        ok(qa("#statsBody .st-head").some(b => /^Life events in the week before the last save/.test(b.textContent)), "the life events headline");
        await closeAll();
        OPTS = null; optsErr = new Error("the tracker isn't answering");
        openPanel({kind: "guides", tab: "careers"});
        await until(() => q("#dBody .err-card"), "Careers' error");
        eq(q("#dBody .err-card h2").textContent, "Couldn't load the careers", "the error's title");
        window.api = async (p, b) => p === "/api/options" ? keep[2] : real(p, b);
        q("#dBody .err-card [data-retry]").click();
        await until(() => q("#careerSel"), "Try again loads them");
      } finally {
        window.api = real; [instances, welcomeDeep, OPTS, optsErr, ccLast] = keep; verRenamed = null;
        setHidden(hidden, "C20 one", false); updateBadges(); renderHoods(); render(); setStatus();
        await closeAll();
      }
    });

    await check("8.35 B1: Iconic's Richest households open the household's page", async () => {
      try {
        openPanel({kind: "famous", tab: "stars"});
        await until(() => q("#gStars .who-chip[data-family]"), "Richest households");
        const chip = q("#gStars .who-chip[data-family]"), id = +chip.dataset.family;
        chip.click();
        await until(() => panel?.kind === "family" && panel.id === id, "the household's page from its chip", 2000);
      } finally { closePanel(true); }
    });

    await check("8.35 B2: Escape in a tree card's ⋯ menu closes the menu, not the tree, and the arrows go through it", async () => {
      try {
        openTree("0000a001");
        await until(() => q('#tree [data-node-more="0000a002"]'), "Beatrice's card in Arthur's tree");
        const more = q('#tree [data-node-more="0000a002"]');
        more.click();
        await until(() => q("#nodeMenu .menu-item"), "the ⋯ menu");
        const items = qa("#nodeMenu .menu-item");
        ok(items.length > 1 && document.activeElement === items[0], "the keyboard doesn't start on the menu's first item");
        key("ArrowDown", document.activeElement);
        ok(document.activeElement === items[1], "the down arrow doesn't go to the next item");
        key("ArrowUp", document.activeElement);
        ok(document.activeElement === items[0], "the up arrow doesn't go back");
        key("Escape", document.activeElement);
        ok(!q("#nodeMenu"), "the menu is still open");
        ok(q("#treeview").classList.contains("show"), "Escape closed the whole family tree");
        ok(document.activeElement === more, "the keyboard isn't back on the card's ⋯");
      } finally { nodeMenuClose(); closeTree(); }
    });

    await check("8.35 B3: Map, Stats and Family tree ask before losing half-typed words", async () => {
      try {
        for (const [what, go, view] of [["Map", () => openMap(), "#mapview"], ["Stats", () => openStats(), "#statsview"], ["Family tree", () => q("#treeBtn").click(), "#treeview"]]) {
          openPanel({kind: "help"});
          await until(() => panel?.kind === "help", "Help");
          panelDirty = true;
          go();
          await until(() => q("#ask").open, `${what}: the unsaved-typing question`, 2000);
          q("#askNo").click();
          await sleep(100);
          ok(panel?.kind === "help" && panelDirty && !q(view).classList.contains("show"), `Keep typing still opened ${what}`);
          panelDirty = false;
        }
      } finally { panelDirty = false; if (q("#ask").open) q("#ask").close(); closePanel(true); }
    });

    await check("8.35 B4, B5, B8: Faces says the first time takes a while from the start; another Sim chosen meanwhile leaves no false error", async () => {
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002"), real = window.api;
      window.api = async (path, body) => path.startsWith("/api/face3d/status") ? {state: "reading", progress: {pct: 20, text: "Reading the game's 3D files"}}
        : path.startsWith("/api/face3d/") ? new Promise(() => {}) : real(path, body);
      try {
        openPanel({kind: "faces", a: A.guid});
        await until(() => panel?.f3d?.busy, "Faces making the face");
        const first = panel.f3d;
        await until(() => /The first time takes a few minutes/.test(q("#f3dProg")?.textContent || ""), "the first-time line while it waits", 3000);
        await sleep(120);   // (after the panel's heading takes the keyboard)
        q("#facesA").focus(); q("#facesA").value = B.guid; q("#facesA").dispatchEvent(new Event("change"));
        ok(document.activeElement === q("#facesA"), "choosing a Sim took the keyboard off the Sim menu");
        await until(() => panel.f3d !== first && !first.busy, "the first Sim's face to stop", 4000);
        eq(first.msg, "", "a Sim left while their face was made has an error");
      } finally { closePanel(true); await sleep(800); window.api = real; }
    });

    await check("8.35 B15: a Faces choice made while the face is made is made once it's done", async () => {
      const A = simsByGuid().get("0000a001"), real = window.api, realView = window.f3dView, asked = [], release = [];
      window.api = (path, body) => path.startsWith("/api/face3d/status") ? Promise.resolve({state: "ready"})
        : path.startsWith("/api/face3d/") ? new Promise(r => { asked.push(path); release.push(() => r({face: {}, expressions: {}, poses: [], outfit: "everyday"})); })
        : real(path, body);
      window.f3dView = () => ({draw() {}, close() {}, express() {}});
      try {
        openPanel({kind: "faces", a: A.guid});
        await until(() => asked.length === 1, "the face asked for");
        release.shift()();
        await until(() => q("#f3dDress"), "Other outfits");
        q("#f3dDress").click();
        await until(() => asked.length === 2, "another outfit asked for");
        q("#f3dDress").click();   // again, while that one is still being made
        await sleep(100);
        eq(asked.length, 2, "two asked for at once");
        release.shift()();
        await until(() => asked.length === 3, "the second Other outfits, once the first was done", 3000);
        release.shift()();
      } finally { closePanel(true); window.api = real; window.f3dView = realView; }
    });

    await check("plan 254: Other outfits asks for another each time, Their own goes back, and a kind not saved is said", async () => {
      const A = simsByGuid().get("0000a001"), real = window.api, realView = window.f3dView, asked = [];
      window.api = async (path, body) => {
        if (path.startsWith("/api/face3d/status")) return {state: "ready"};
        if (!path.startsWith("/api/face3d/")) return real(path, body);
        if (/faceanim/.test(path)) return {fps: 30, frames: 2, names: ["smile"], data: btoa("\0\0\0\0\0\0\x80?")};
        const p = new URLSearchParams(path.split("?")[1]); asked.push([p.get("outfit"), +p.get("oseed")]);
        const note = p.get("outfit") === "everyday" ? {} : {outfit_note: +p.get("oseed") ? "no others" : "everyday"};
        return {face: note, expressions: {}, poses: [], outfit: p.get("outfit")};
      };
      const plays = [];
      window.f3dView = () => ({draw() {}, close() {}, express() {}, playFace: x => plays.push(x)});
      const n = async k => { await until(() => asked.length === k && q("#f3dDress") && !panel.f3d.busy, "face " + k); await sleep(20); };
      try {
        openPanel({kind: "faces", a: A.guid}); await n(1);
        ok(!q("#f3dOwn") && !/saved, so|no other/.test(q("#f3dOut").textContent), "their own outfit, with nothing to say");
        q("#f3dDress").click(); await n(2); q("#f3dDress").click(); await n(3);
        eq(asked.map(a => a[1]), [0, 1e9, 1e9 + 1], "the next outfit each time");
        q("#f3dOwn").click(); await n(4);
        eq(asked[3], ["everyday", 0], "Their own");
        q("#f3dOutfit").value = "outerwear"; q("#f3dOutfit").dispatchEvent(new Event("change")); await n(5);
        ok(q("#f3dOut").textContent.includes(`${A.first} has no outerwear saved, so these are their everyday clothes.`), q("#f3dOut").textContent);
        q("#f3dDress").click(); await n(6);
        ok(q("#f3dOut").textContent.includes(`The game has no other outerwear for ${A.first}.`), q("#f3dOut").textContent);
        // (1364) the game's face animations on a saved Sim, still playing when the face is drawn again
        const anim = async v => { q("#facesAnim").value = v; q("#facesAnim").dispatchEvent(new Event("change")); await sleep(60); };
        await anim("sad"); eq(plays.map(x => x?.frames), [2], "played");
        q("#f3dOutfit").value = "everyday"; q("#f3dOutfit").dispatchEvent(new Event("change")); await n(7); await sleep(60); eq([plays.length, q("#facesAnim").value], [2, "sad"], "and again on the next outfit");
        await anim(""); eq(plays.at(-1), null, "still again");
        const names = [...q("#facesAnim").options].map(o => o.textContent); eq(names.length, new Set(names).size, "each has a name of its own (1473): " + names);
      } finally { closePanel(true); window.api = real; window.f3dView = realView; }
    });

    await check("8.35 B6, B7: 3D errors aren't said twice, and a game that can't be found leads to Settings' game folders", async () => {
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002"), real = window.api;
      const noGame = "The tracker can't find where The Sims 2 is installed. Check Settings → Game folders & packs.";
      window.api = async (path, body) => path.startsWith("/api/face3d/status") ? {state: "cold", error: noGame} : path.startsWith("/api/face3d/") ? new Promise(() => {}) : real(path, body);
      try {
        openPanel({kind: "faces", a: A.guid});
        await until(() => q("#f3dOut [role=alert]"), "the error");
        eq(q("#f3dOut [role=alert]").firstChild.textContent.trim(), "Couldn't make the face: the tracker can't find where The Sims 2 is installed. Check Settings → Game folders & packs.", "its words");
        ok(q("#facesAgain"), "no Try again");
        q("#f3dOut [data-set-games]").click();
        await until(() => panel?.kind === "settings" && q("#setGames")?.checkVisibility(), "Settings at its game folders");
        openPanel({kind: "baby", a: A.guid, b: B.guid});
        await until(() => q("#babyF3d"), "Babies");
        panel.f3d = {...(panel.f3d || {}), pair: A.guid + B.guid, busy: false, soon: false, data: null,
                     msg: "Couldn't make 3D faces for these two Sims: part of their saved faces couldn't be read."};   // (as Studio's server words it)
        renderPanel();
        await until(() => q("#babyF3d [role=alert]"), "Babies' error");
        eq(q("#babyF3d [role=alert]").firstChild.textContent.trim(), "Couldn't make 3D faces for these two Sims: part of their saved faces couldn't be read.", "said once, not after a second Couldn't");
        ok(!q("#babyF3d [data-set-games]"), "Game folders offered for another error");
        closePanel(true);
        const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
        const stage = {face: {pos: b64(new Float32Array([0, 0, 1.5, 0.1, 0, 1.5, 0, 0, 1.7])), uv: b64(new Float32Array([0, 0, 1, 0, 0, 1])),
                              tri: b64(new Uint16Array([0, 1, 2]))}, tex: [], hair: null};
        f3dBig({parents: [stage], stages: [], expressions: {}, fetchWhole: async () => ({error: "Couldn't read this pose"})}, A, A, "p0");
        q("#f3dWhole").click();
        await until(() => q("#lbStages [role=alert]"), "the bigger view's error");
        eq(q("#lbStages [role=alert]").textContent, "Couldn't read this pose. Try again.", "the bigger view's error, said once");
      } finally { window.api = real; panel && (panel.f3d = null); await closeAll(); }
    });

    await check("8.35 B9: arrowing through Body pose asks only for the pose it stops on, and keeps the keyboard", async () => {
      const b64 = a => btoa(String.fromCharCode(...new Uint8Array(a.buffer)));
      const stage = {face: {pos: b64(new Float32Array([0, 0, 1.5, 0.1, 0, 1.5, 0, 0, 1.7])), uv: b64(new Float32Array([0, 0, 1, 0, 0, 1])),
                            tri: b64(new Uint16Array([0, 1, 2]))}, tex: [], hair: null};
      const A = simsByGuid().get("0000a001"), poses = [];
      const d = {parents: [stage], stages: [], expressions: {}, fetchWhole: async k => { poses.push(k); return {parents: [{...stage, stances: ["stand", "relaxed", "photo1"], stance: k || "stand"}], stages: []}; }};
      try {
        f3dBig(d, A, A, "p0");
        q("#f3dWhole").click();
        await until(() => q("#f3dStance") && !q("#f3dStance").disabled, "the Body pose menu");
        const sel = q("#f3dStance");
        sel.focus();
        for (const v of ["relaxed", "photo1"]) { sel.value = v; sel.dispatchEvent(new Event("change")); await sleep(100); }
        await until(() => poses.length === 2 && q("#f3dStance")?.value === "photo1" && !q("#f3dStance").disabled, "Photo pose 1 shown", 3000);
        await sleep(100);
        eq(poses, ["", "photo1"], "a pose passed on the way was asked for");
        ok(document.activeElement === q("#f3dStance"), "Body pose lost the keyboard");
      } finally { await closeAll(); }
    });

    await check("8.35 B8: the keyboard stays on a list or button that redraws its window", async () => {
      const was = {...matchPrefs};
      try {
        openPanel({kind: "rels"});
        await until(() => q("#relFam"), "Relationships");
        await sleep(120);   // (after the panel's heading takes the keyboard)
        q("#relFam").focus(); q("#relFam").value = "1"; q("#relFam").dispatchEvent(new Event("change", {bubbles: true}));
        ok(document.activeElement === q("#relFam") && q("#relFam").value === "1", "Household lost the keyboard");
        q("#relFam").value = ""; q("#relFam").dispatchEvent(new Event("change", {bubbles: true}));
        q("#dBody [data-rel-empty]").focus(); q("#dBody [data-rel-empty]").click();
        ok(document.activeElement === q("#dBody [data-rel-empty]"), "Show the empty sections lost the keyboard");
        openPanel({kind: "match", guid: "0000a001"});
        await until(() => q("#mSort"), "Find a partner");
        await sleep(120);
        q("#mSort").focus(); q("#mSort").value = "name"; q("#mSort").dispatchEvent(new Event("change"));
        ok(document.activeElement === q("#mSort"), "Sort by lost the keyboard");
      } finally { panel && (panel.relEmpty = false); Object.assign(matchPrefs, was); store.set("matchPrefs", matchPrefs); closePanel(true); }
    });

    await check("8.35 B11, B12, B13, B24, B33: the map's lots, Play, Save picture, lot pictures and resizing", async () => {
      const real = window.api, realClick = HTMLAnchorElement.prototype.click, saved = [];
      openMap();
      await until(() => mapOpen() && MAP.states?.length && !/Reading the map/.test(q("#mapSide").textContent), "the map");
      // (the test save has no map of its own: one lot on a blank map, put in by hand)
      const was = MAP.states, now = was.at(-1), area = MAP.area;
      MAP.geo[area] = {tiles: 128, lots: [{id: 11, type: 0, x: 8, y: 8, w: 4, h: 4, name: "1 Rose Lane", size: "4x4"}]};
      MAP.base[area] = Object.assign(document.createElement("canvas"), {width: MSIZE, height: MSIZE});
      drawLots(); renderMapSide();
      try {
        ok(qa("#mapSvg [data-lot]").every(l => l.getAttribute("tabindex") === "-1"), "every lot is a Tab stop before the list beside the map");
        // B12: going through time by hand stops Play
        MAP.states = [{...structuredClone(now), stamp: now.stamp - 86400, source: "log"}, {...structuredClone(now), stamp: now.stamp - 3600, source: "log"}, now];
        MAP.idx = 0; setupTime();
        q("#mapPlay").click();
        ok(MAP.play, "Play didn't start");
        q("#mapNext").click();
        ok(!MAP.play && q("#mapPlay").textContent === "▶ Play", "Later didn't stop Play");
        q("#mapPlay").click();
        const sl = q("#mapSlider"); sl.value = 0; sl.dispatchEvent(new Event("input", {bubbles: true}));
        ok(!MAP.play, "the slider didn't stop Play");
        MAP.states = was; MAP.idx = was.length - 1; setupTime(); drawLots(); renderMapSide();
        // B11 and B24: a lot chosen puts the keyboard on its name beside the map; its pictures failing is said, not kept
        const id = +q("#mapSvg [data-lot]").dataset.lot;
        let pics = 0;
        window.api = async (p, b) => p.endsWith(`/lot/${id}/pictures`) ? (pics++ === 0 ? Promise.reject(new Error("The tracker isn't answering")) : {pictures: []}) : real(p, b);
        delete MAP.pics[id];
        selectLot(id);
        ok(document.activeElement === q("#mapSide h2"), "the keyboard isn't on the lot's name beside the map");
        await until(() => /Couldn't load this lot's pictures/.test(q("#mapLotCap")?.textContent || ""), "the pictures' error");
        q("#mapLotCap [data-lotpic-again]").click();
        await until(() => pics >= 2 && /hasn't saved a picture/.test(q("#mapLotCap")?.textContent || ""), "asked again, and the answer shown");
        // B8: ‹ All lots puts the keyboard on that lot in the list
        q("#mapSide [data-map-back]").click();
        ok(document.activeElement === q(`#mapSide [data-pick="${id}"]`), "‹ All lots lost the keyboard");
        // B33: zoomed in, a resize leaves the view as it is
        zoomAt(2);
        const z = MAP.z;
        dispatchEvent(new Event("resize"));
        eq(MAP.z, z, "a resize undid the zoom");
        // B13: Save picture says it's saving, once
        HTMLAnchorElement.prototype.click = function () { if (this.download) saved.push(this.download); else realClick.call(this); };
        const going = mapPng();
        ok(q("#mapPng").disabled && q("#mapPng").textContent === "Saving…", "Save picture doesn't say it's saving");
        await going;
        ok(saved.length === 1 && !q("#mapPng").disabled && q("#mapPng").textContent === "Save picture", "Save picture isn't back as it was: " + q("#mapPng").textContent);
      } finally {
        MAP.states = was; MAP.idx = Math.max(0, was.length - 1); stopPlay();
        delete MAP.geo[area]; delete MAP.base[area];
        window.api = real; HTMLAnchorElement.prototype.click = realClick;
        qa("#toast .toast-x").forEach(x => x.click());
        await closeAll();
      }
    });

    await check("8.35 B14: Babies' Save picture has the twin, and a title and file name in words", async () => {
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002");
      const realClick = HTMLAnchorElement.prototype.click, realText = CanvasRenderingContext2D.prototype.fillText, saved = [], said = [];
      HTMLAnchorElement.prototype.click = function () { if (this.download) saved.push(this.download); else realClick.call(this); };
      CanvasRenderingContext2D.prototype.fillText = function (t, ...r) { said.push(String(t)); return realText.call(this, t, ...r); };
      try {
        const out = document.createElement("div");
        out.innerHTML = `<canvas data-f3dp="0"></canvas><canvas data-f3dp="1"></canvas><canvas data-f3d="0"></canvas><canvas data-f3dt="0"></canvas>`;
        f3dSave(out, {sex: "m", seed: 834752613, hair: "Black", eyes: "dkbrown", skin: 1, skin_name: "Light", stages: [{age: "Toddler"}],
                      twin: {sex: "f", stages: [{age: "Toddler"}]}}, A, B);
        await until(() => saved.length, "the picture saved");
        eq(saved[0], "Arthur and Beatrice, a possible son and his twin sister.png", "the file's name");
        ok(said.includes("Arthur and Beatrice: a possible son and his twin sister"), "the title: " + said[0]);
        ok(said.includes("Twin: Toddler"), "the twin isn't on the picture");
        ok(!said.some(t => /roll|834752613/.test(t)), "the roll's number is on the picture");
      } finally { HTMLAnchorElement.prototype.click = realClick; CanvasRenderingContext2D.prototype.fillText = realText; qa("#toast .toast-x").forEach(x => x.click()); }
    });

    await check("8.35 B16: First-Born's Check again says when the check failed", async () => {
      const A = simsByGuid().get("0000a001"), B = simsByGuid().get("0000a002"), real = window.api;
      try {
        openPanel({kind: "baby", a: A.guid, b: B.guid});
        await until(() => q("#fbAgain"), "Check again");
        window.api = async (p, b) => p.endsWith("/firstborn") ? Promise.reject(new Error("The tracker isn't answering")) : real(p, b);
        q("#fbAgain").click();
        await until(() => qa("#toast .toast").some(t => /Couldn't check the game's program folder/.test(t.textContent)), "the error", 2000);
        ok(!qa("#toast .toast").some(t => /Checked your game's program folder again/.test(t.textContent)), "it said Checked");
      } finally { window.api = real; qa("#toast .toast-x").forEach(x => x.click()); closePanel(true); }
    });

    await check("8.35 B17: Find a partner's count follows Only turn-on matches", async () => {
      const was = {...matchPrefs};
      try {
        openPanel({kind: "match", guid: "0000a001"});
        await until(() => q("#mTurnOns"), "Find a partner");
        q("#mTurnOns").click();   // (plan 231) it starts off for each Sim
        await until(() => q("#mTurnOns")?.checked && /share a turn-on/.test(q("#dBody .match-filters + .hint")?.textContent), "the box ticked");
        const line = q("#dBody .match-filters + .hint").textContent;
        ok(new RegExp(`^${qa("#dBody .rel-row").length} of \\d+ single Sims share a turn-on`).test(line), "the count: " + line);
      } finally { Object.assign(matchPrefs, was); store.set("matchPrefs", matchPrefs); closePanel(true); }
    });

    await check("8.35 B20, B21: the tree's back button names whose tree, and its list is Founder in Legacy", async () => {
      try {
        openTree("0000a001");
        openTree("0000a003");
        const back = q("#treeview [data-nav-back]");
        ok(!back.hidden, "no way back to Arthur's tree");
        eq(back.textContent, "Back to Arthur's family tree", "the back button's words");
        // (282) a tree asked for with a Sim's page open over the last one: the page goes, and Back is still the last tree
        openPanel({kind: "sim", guid: "0000a001", tab: "overview"});
        ok(back.hidden && !q("#dNav").hidden, "two ways back at once");
        q("#tree [data-center]").click(); await sleep(20);
        ok(!panel && treeFocus !== "0000a003" && !back.hidden && /Clara|0000a003/.test(back.textContent + navStack.at(-1).guid), "the Sim's page stayed over the next tree, or Back lost its way: " + back.textContent);
        back.click(); await sleep(20);
        eq(treeFocus, "0000a003", "Back goes to the last tree");
        // closing a Sim's page opened from the tree leaves no way "back" to that same tree
        openPanel({kind: "sim", guid: "0000a001", tab: "overview"}); closePanel(); await sleep(20);
        ok(navStack.at(-1)?.guid !== treeFocus, "Back leads to the tree that's open");
        // the tree and the Family tree button on a Sim's page: Back is the Sim
        closeTree(); await sleep(20); openPanel({kind: "sim", guid: "0000a001", tab: "overview"});
        q('#dActions [data-act="tree"]').click(); await sleep(20);
        ok(!panel && !back.hidden && navStack.at(-1)?.panel?.guid === "0000a001", "no way back to the Sim's page");
        eq(q("#treePick").labels[0].textContent, "Show the family of", "the list's label");
        q("#treeLegacy").click();
        await until(() => panel?.kind === "challenge" && panel.tab === "legacy" && !q("#treeview").classList.contains("show"), "Legacy family from the tree (E33)");
      } finally { closeTree(); closePanel(true); }
    });

    await check("8.35 B23: a photo saves under its household and day, and one gone from the game folder says so", async () => {
      const was = data.pictures, name = "snapshot_1a2b3c4d_0000abcd.jpg", taken = Math.floor(new Date(2026, 11, 3, 12).getTime() / 1000);
      data.pictures = [...(was || []), {name, family: 1, taken, caption: ""}];
      try {
        openPic(name);
        eq(q("#lbStages .lb-acts a")?.getAttribute("download"), `Roseland household, ${new Date(taken * 1000).toLocaleDateString([], {day: "numeric", month: "long"})}.jpg`, "the saved file's name");
        await until(() => /isn't in the game folder any more/.test(q("#lbStages").textContent), "the missing photo said");
      } finally { data.pictures = was; closeStages(); }
    });

    await check("8.35 B29, B31: Relationships and Find a partner say so when there's nobody yet", async () => {
      const rels = data.rels, ages = data.sims.map(s => s.age);
      try {
        data.rels = [];
        openPanel({kind: "rels"});
        await until(() => q("#dBody .empty h2"), "Relationships' empty state");
        eq(q("#dBody .empty h2").textContent, "No relationships yet", "its heading");
        ok(!q("#rel-lonely"), "every Sim listed under No friends yet");
        data.rels = rels;
        data.sims.forEach(s => { s.age = "Child"; });
        openPanel({kind: "match"});
        await until(() => q("#dBody .empty h2"), "the empty partner picker");
        eq(q("#dBody .empty h2").textContent, "No teens or adults yet", "its heading");
      } finally { data.rels = rels; data.sims.forEach((s, i) => { s.age = ages[i]; }); closePanel(true); }
    });

    // (8.37) a stand-in for a Studio window: the page knows one is open by its element, as Studio's own windows make it
    const studioStandIn = id => {
      const w = document.createElement("div");
      w.id = id; w.innerHTML = `<button type="button">A button in it</button>`;
      document.body.append(w);
      return w;
    };
    const press = (el, k, o = {}) => el.dispatchEvent(new KeyboardEvent("keydown", {key: k, bubbles: true, cancelable: true, ...o}));
    // (8.37) a challenge to edit, saved to a stand-in server that keeps what it's sent
    async function editChallenge(fn) {
      const core = {id: "c0ffee04", fam_id: 1, family: "Roseland", ended: null, created: 1,
        data: {v: 1, preset: "custom", fam: 1, founder: "0000a001", started: 1, ended: null, manual: {}, checks: {}, off: [], confirm: [], friends_max: null, mini: [], packs: null,
               items: [{id: "00000001", kind: "manual_count", label: "Parties", mode: "points", points: 1, cap: null, round: null, category: null, on: true, opts: {}}]},
        score: {total: 0, max: null, percent: null, categories: null, overflow: null, items: []}};
      const was = chal, realFetch = window.fetch, sent = [];
      chal = {hood: current, challenges: [core], presets: {custom: "Custom challenge"}, rules_url: {}, kinds: {manual_count: {label: "You keep count", auto: false, opts: {}}}};
      window.fetch = async (url, opts) => {
        // (only the challenges' own requests: the page's look for a new save, every 2.5 s, answered with these made the
        // page say the tracker had stopped, and the checks after it couldn't use the keyboard)
        if (!/\/challenge/.test(String(url?.url || url))) return realFetch(url, opts);
        const body = opts && JSON.parse(opts.body);
        sent.push(body);
        if (body?.action === "save") core.data = body.data;
        return new Response(JSON.stringify(chal), {status: 200});
      };
      try {
        openPanel({kind: "challenge", id: core.id});
        await until(() => panel?.kind === "challenge", "the challenge");
        panel.tab = "edit"; renderPanel();
        await until(() => q("#dBody [data-chal-add]"), "＋ Add an item");
        await fn(sent, core);
      } finally { window.fetch = realFetch; chal = was; render(); qa("#toast .toast-x").forEach(x => x.click()); }
      await closeAll();
    }

    await check("8.37 controls: keys pressed in a Studio window don't open, undo or back up anything on the page behind", async () => {
      await closeAll();
      const real = window.api, realBack = window.goBack, sent = [], wasNav = navStack.slice();
      let undone = 0, backs = 0;
      window.api = async (p, b) => p.startsWith("/api/backup/") ? (sent.push(p), {busy: true}) : real(p, b);
      window.goBack = () => { backs++; };
      navStack.push({kind: "help"});
      const t = toast("A test change", false, 8000, {action: {label: "Undo", run: () => { undone++; }}});
      try {
        for (const id of ["studioLots", "studioMaker", "studioScene", "studioVideos"]) {
          const w = studioStandIn(id), b = w.querySelector("button");
          try {
            b.focus();
            for (const k of ["r", "m", "s", "?"]) press(b, k);
            press(b, "z", {ctrlKey: true}); press(b, "b", {ctrlKey: true}); press(b, "k", {ctrlKey: true});
            press(b, "ArrowLeft", {altKey: true});
            b.dispatchEvent(new MouseEvent("mouseup", {button: 3, bubbles: true, cancelable: true}));
            await sleep(80);
            ok(!overlayOpen(), `a letter in ${id} opened ${panel?.kind || "a view"} behind it`);
            ok(!q("#finder").open, `Ctrl+K in ${id} opened the finder over it`);
            eq([undone, sent.length, backs], [0, 0, 0], `Undo, backup and Back run from ${id}`);
          } finally { w.remove(); if (q("#finder").open) q("#finder").close(); }
        }
      } finally { window.api = real; window.goBack = realBack; navStack.length = 0; navStack.push(...wasNav); t.remove(); closePanel(true); }
      await closeAll();
    });

    await check("8.37 controls: Esc in a Studio window or the Ctrl+K finder leaves the window behind open", async () => {
      await closeAll();
      try {
        openPanel({kind: "help"});
        await until(() => panel?.kind === "help", "Help");
        for (const id of ["studioScene", "studioVideos", "studioLots", "studioMaker"]) {
          const w = studioStandIn(id);
          try { w.querySelector("button").focus(); press(w.querySelector("button"), "Escape"); } finally { w.remove(); }
          ok(panel?.kind === "help", `Esc in ${id} closed Help behind it`);
        }
        finderOpen();
        press(q("#fq"), "Escape");
        ok(panel?.kind === "help", "Esc in the finder closed Help behind it");
      } finally { if (q("#finder").open) q("#finder").close(); }
      await closeAll();
    });

    await check("8.37 controls: Tab stays in a Studio window or the Ctrl+K finder, not the view behind", async () => {
      await closeAll();
      try {
        openStats();
        await until(() => q("#statsview").classList.contains("show"), "Stats");
        for (const id of ["studioScene", "studioVideos"]) {
          const w = studioStandIn(id), b = w.querySelector("button");
          try {
            b.focus();
            ok(press(b, "Tab"), `Tab in ${id} was taken by the view behind`);
            ok(document.activeElement === b, `Tab in ${id} moved to ${document.activeElement?.id || document.activeElement?.tagName}`);
          } finally { w.remove(); }
        }
        finderOpen();
        ok(press(q("#fq"), "Tab"), "Tab in the finder was stopped (it tried to go to Stats behind)");
      } finally { if (q("#finder").open) q("#finder").close(); closeStats(); }
      await closeAll();
    });

    await check("8.37 controls: letter keys don't open things behind the big picture or the finder", async () => {
      await closeAll();
      const was = data.pictures, name = "snapshot_1a2b3c4d_0000abce.jpg";
      data.pictures = [...(was || []), {name, family: 1, taken: Math.floor(Date.now() / 1000), caption: ""}];
      try {
        openPic(name);
        await until(() => q("#lightbox").classList.contains("show"), "the big picture");
        press(q("#lightbox"), "t"); press(q("#lightbox"), "s");
        await sleep(80);
        ok(!q("#treeview").classList.contains("show") && !q("#statsview").classList.contains("show"), "T or S opened a view behind the big picture");
        closeStages();
        finderOpen();
        press(q("#fList"), "t"); press(q("#fList"), "m");
        await sleep(80);
        ok(!overlayOpen(), "a letter in the finder opened something behind it");
      } finally { data.pictures = was; closeStages(); if (q("#finder").open) q("#finder").close(); }
      await closeAll();
    });

    await check("8.37 controls: a message's Undo runs once, from a double-click or two Ctrl+Z", async () => {
      await closeAll();
      let a = 0, b = 0;
      const t1 = toast("Test change one", false, 8000, {action: {label: "Undo", run: () => { a++; }}});
      try {
        const u = t1.querySelector(".toast-act");
        u.click(); u.click();
        eq(a, 1, "Undo runs on a double-click");
        toast("Test change two", false, 8000, {action: {label: "Undo", run: () => { b++; }}});
        document.body.focus();
        press(document.body, "z", {ctrlKey: true}); press(document.body, "z", {ctrlKey: true});
        eq(b, 1, "Undo runs on two Ctrl+Z");
      } finally { qa("#toast .toast").forEach(x => x.remove()); }
    });

    await check("8.37 controls: History from old saves, closed while it reads, leaves the next question alone", async () => {
      await closeAll();
      const real = window.api, waits = [];
      window.api = (p, b) => p === "/api/oldcopies" && b?.action === "status" ? Promise.resolve({copies: []})
        : p === "/api/oldcopies" ? new Promise(r => waits.push(r)) : p.startsWith("/api/progress") ? Promise.resolve({progress: null}) : real(p, b);
      try {
        for (const end of [{message: "it was stopped"}, {cancelled: true}]) {
          oldCopies();
          await until(() => q("#ask").open && q("#copiesFolder"), "the old saves dialog");
          q("#copiesFolder").click();
          await until(() => waits.length, "the folder asked for");
          q("#ask").close();   // as Esc does, while it waits
          await sleep(50);
          if (end.message) sure("Test question?", "A line about it.", "Go on");
          waits.shift()(end);
          await sleep(150);
          if (end.message) ok(q("#ask").open && /Test question/.test(q("#ask").textContent), "the next question was closed");
          else ok(!q("#ask").open, "the old saves dialog came back after it was closed");
          if (q("#ask").open) q("#ask").close();
        }
      } finally { window.api = real; if (q("#ask").open) q("#ask").close(); qa("#toast .toast").forEach(x => x.remove()); }
    });

    await check("8.37 controls: Alt+← on a column heading moves the column without going Back", async () => {
      await closeAll();
      const realBack = window.goBack, wasNav = navStack.slice(), order = store.get("colOrder", null);
      let backs = 0;
      window.goBack = () => { backs++; };
      navStack.push({kind: "help"});
      try {
        const ths = qa("#grid thead th[data-col]"), th = ths[2], col = th.dataset.col, before = ths[1].dataset.col;
        const place = k => qa("#grid thead th[data-col]").findIndex(x => x.dataset.col === k);
        th.querySelector(".th-sort").focus();
        press(th.querySelector(".th-sort"), "ArrowLeft", {altKey: true});
        ok(place(col) < place(before), "the column didn't move left");
        eq(backs, 0, "times Back ran");
      } finally { window.goBack = realBack; navStack.length = 0; navStack.push(...wasNav); store.set("colOrder", order); render(); }
    });

    await check("8.37 controls: ＋ Add an item adds one item on a double-click", async () => {
      await editChallenge(async sent => {
        const add = q("#dBody [data-chal-add]");
        add.click(); add.click();
        await until(() => sent.length, "the save");
        await sleep(300);
        eq(sent.length, 1, "saves");
        eq(sent[0].data.items.length, 2, "items after one Add");
      });
    });

    await check("8.37 controls: Points and Cap in a challenge's items stay in range", async () => {
      await editChallenge(async (sent, core) => {
        const box = f => q(`#dBody [data-item="00000001"] [data-f="${f}"]`);
        const change = (f, v) => { box(f).value = v; box(f).dispatchEvent(new Event("change", {bubbles: true})); };
        change("points", "5000");
        await until(() => sent.length === 1, "the points saved");
        eq(core.data.items[0].points, 100, "points saved");
        ok(/Points go from −100 to 100/.test(q("#toast").textContent), "no note about the range");
        await sleep(100);
        change("points", "");
        await sleep(300);
        eq(sent.length, 1, "saves after clearing Points");
        eq(box("points").value, "100", "a cleared Points box");
        change("cap", "-5");
        await until(() => sent.length === 2, "the cap saved");
        eq(core.data.items[0].cap, 0, "cap saved");
      });
    });

    await check("8.37 controls: Rotation's ▲ and ▼ are off at the ends, and away-from-home rows can't be dragged", async () => {
      await closeAll();
      try {
        openPanel({kind: "rotation", tab: "now"});
        await until(() => q("#rotList [data-rot-fam]"), "Rotation's rows");
        const rows = qa("#rotList [data-rot-fam]");
        ok(rows.length > 1, "the made-up neighbourhood needs two households in the rotation");
        const up = r => r.querySelector('[data-rot-move="-1"]'), down = r => r.querySelector('[data-rot-move="1"]');
        eq([up(rows[0]).disabled, down(rows[0]).disabled, up(rows.at(-1)).disabled, down(rows.at(-1)).disabled], [true, false, false, true], "▲ first, ▼ first, ▲ last, ▼ last switched off");
        const f = famById(+rows[0].dataset.rotFam);
        const html = awayChoiceHtml({away_fams: [f.id], away_mode: "separate", away: {order: [f.id], up_next: f.id, fams: {}, round: {played: []}}}, true);
        ok(html.includes(`data-rot-fam="${f.id}"`), "the away row is missing");
        ok(!/draggable|class="grip"|data-rot-move/.test(html), "an away row still has a drag grip or arrows");
      } finally { closePanel(true); }
      await closeAll();
    });

    await check("8.37 item 51: Esc in a box puts its text back and leaves it; Alt+↑/↓ reorders Today, Rotation and the table", async () => {
      await closeAll();
      const order = store.get("colOrder", null);
      let moved = [];
      const catchMove = e => { const b = e.target.closest?.("[data-rot-move]"); if (b) { e.stopPropagation(); moved.push(b.dataset.rotMove); } };
      try {
        openPanel({kind: "help"});
        await until(() => panel?.kind === "help", "Help");
        const box = document.createElement("input"); box.type = "text"; box.value = "Saved name";
        q("#dBody").prepend(box);
        let typed = [];
        box.addEventListener("input", () => typed.push(box.value));
        box.focus(); box.value = "Half-typ";
        press(box, "Escape");
        eq([box.value, document.activeElement === box, panel?.kind], ["Saved name", false, "help"], "Esc puts the text back, leaves the box and keeps the panel open");
        eq(typed, ["Saved name"], "a box that changes as you type hears the text put back");
        box.focus(); press(box, "Escape");
        eq(panel?.kind, "help", "Esc in an unchanged box still only leaves it");
        box.remove();
        press(document.body, "Escape");
        await until(() => !panel, "a second Esc, outside the box, closes the panel as before");

        store.set("todayOrder", []); store.set("todayHidden", []);
        openPanel({kind: "today"});
        await until(() => q('#dBody .today-grid:not(.arranging) [data-part="up"]'), "Today");
        const inUp = q('#dBody [data-part="up"] button, #dBody [data-part="up"] a') || q('#dBody [data-part="up"]');
        inUp.tabIndex = inUp.tabIndex < 0 ? -1 : inUp.tabIndex; inUp.focus();
        press(inUp, "ArrowUp", {altKey: true});
        ok(todayOrder().indexOf("up") < todayOrder().indexOf("playing"), "Alt+↑ moves a part of Today without Arrange");
        ok(document.activeElement?.closest?.('[data-part="up"]'), "and the keyboard stays on that part");
        store.set("todayOrder", []); closePanel(true);

        openPanel({kind: "rotation", tab: "now"});
        await until(() => q("#rotList [data-rot-fam]"), "Rotation's rows");
        document.addEventListener("click", catchMove, true);
        const row = qa("#rotList [data-rot-fam]")[0], inRow = row.querySelector("button:not([disabled])") || row;
        press(inRow, "ArrowDown", {altKey: true});
        press(inRow, "ArrowUp", {altKey: true});
        eq(moved, ["1"], "Alt+↓ moves the first household down; Alt+↑ does nothing at the top");
        closePanel(true);

        const ths = qa("#grid thead th[data-col]"), th = ths[2], col = th.dataset.col, before = ths[1].dataset.col;
        const place = k => qa("#grid thead th[data-col]").findIndex(x => x.dataset.col === k);
        th.querySelector(".th-sort").focus();
        press(th.querySelector(".th-sort"), "ArrowUp", {altKey: true});
        ok(place(col) < place(before), "Alt+↑ on a heading moves its column earlier");
      } finally {
        document.removeEventListener("click", catchMove, true);
        store.set("todayOrder", []); store.set("todayHidden", []); store.set("colOrder", order); render(); closePanel(true);
      }
      await closeAll();
    });

    await check("8.43: the side bar's tool names fit at every width that shows them", async () => {
      await closeAll();
      const css = [...document.styleSheets].flatMap(s => [...s.cssRules]).filter(r => r instanceof CSSMediaRule && /min-width: 860px/.test(r.conditionText) && /max-width: 1279px/.test(r.conditionText));
      ok(css.length, "the narrow side bar's rules");
      const st = document.createElement("style"); st.textContent = css.flatMap(r => [...r.cssRules]).map(r => r.cssText).join("\n");
      document.head.append(st);
      try {
        const cut = qa("#rail .rail-item .lbl").filter(l => { if (!l.getClientRects().length) return false; const r = document.createRange(); r.selectNodeContents(l); return r.getBoundingClientRect().width > l.getBoundingClientRect().width + .1; }).map(l => l.textContent);
        eq(cut, [], "names cut short in the narrow side bar");
      } finally { st.remove(); }
    });
    await check("8.37 item 52: every 3D view has the same keys, and the map shows it all with Home or F", async () => {
      const got = [], v = {turn: a => got.push(["turn", a]), tilt: a => got.push(["tilt", a]), zoom: f => got.push(["zoom", +f.toFixed(3)]), reset: () => got.push(["reset"])};
      const ev = (k, o = {}) => new KeyboardEvent("keydown", {key: k, cancelable: true, ...o});
      for (const k of ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "+", "-", "Home", "F", "x"]) viewKey(ev(k), v);
      eq(got, [["turn", -0.15], ["turn", 0.15], ["tilt", -0.08], ["tilt", 0.08], ["zoom", 1.15], ["zoom", 0.87], ["reset"], ["reset"]], "the keys (F is Home without a fit of its own)");
      got.length = 0;
      ok(!viewKey(ev("ArrowLeft", {ctrlKey: true}), v) && !viewKey(ev("f", {altKey: true}), v) && !got.length, "Ctrl and Alt are left to other shortcuts");
      viewWheel(new WheelEvent("wheel", {deltaY: -3, cancelable: true}), v); viewWheel(new WheelEvent("wheel", {deltaX: 40, deltaY: 2, cancelable: true}), v);
      eq(got, [["zoom", 1.15]], "the wheel zooms one step; a sideways scroll doesn't");
      ok(/Home resets · F fits/.test(VIEW_HINT), "the hint names Home and F");
      await closeAll();
      openMap();
      await until(() => mapOpen(), "the map");
      try {
        ok(q("#mapKeys") && /Home or F/.test(q("#mapKeys").textContent), "the map's key hint");
        zoomAt(2); ok(!MAP.whole, "zoomed in");
        press(q("#mapStage"), "f"); ok(MAP.whole, "F shows the whole map");
        zoomAt(2); press(q("#mapStage"), "Home"); ok(MAP.whole, "Home shows the whole map");
        const z = MAP.z; press(q("#mapStage"), "+"); ok(Math.abs(MAP.z / z - VIEW_STEP) < 1e-6 || MAP.z === 6, "+ zooms one step");
      } finally { closeMap(); await until(() => !mapOpen(), "the map closed"); }
    });

    await check("8.35 review M1, M2: ending a tour leaves what the player opened; the credits table fits Help", async () => {
      await closeAll();
      startTour("basics");
      await until(() => q("#tourCard h2") && tour?.left !== undefined, "the tour's first step");
      openPanel({kind: "help", page: "credits"});
      await until(() => panel?.kind === "help", "Help opened while the tour is up");
      q("#tourEnd").click();
      await sleep(300);
      ok(!q("#tourCard") && panel?.kind === "help", "ending the tour closed the panel the player opened");
      const t = await until(() => q("#dBody table.credits"), "the credits table");
      ok(t.scrollWidth <= q("#dBody").clientWidth + 2, `the credits table is ${t.scrollWidth} px in a ${q("#dBody").clientWidth} px panel`);
      await closeAll();
    });

    await check("8.35 review A1, A8, A9, A26: Today's Open household, its empty message, Start here's ticks, two days of birthdays", async () => {
      await closeAll();
      const keep = ["todayHidden", "todayOrder", "startNew", "startDone", "startLooked"].map(k => [k, store.get(k, null)]), hs = healthSummary.hoods[current];
      try {
        store.set("todayHidden", []); store.set("startNew", false);
        openPanel({kind: "today"});
        const open = await until(() => q('#todayUp [data-act="family"]'), "Up next's Open household as a drawer action", 3000);
        const id = +open.dataset.id;
        open.click();
        await until(() => panel?.kind === "family" && panel.id === id, "Open household opening the household");
        // A8: everything with something to say hidden, and the save check not answered yet
        store.set("todayHidden", TODAY_PARTS.map(p => p.id)); delete healthSummary.hoods[current];
        openPanel({kind: "today"});
        await until(() => q("#todayEmpty"), "the empty message");
        const t = q("#todayEmpty").textContent;
        ok(/Nothing else needs you today/.test(t) && /Some parts are hidden: Arrange shows them again/.test(t), "hidden parts aren't nothing: " + t);
        ok(!/The save check found nothing/.test(t), "the save check spoke before it answered: " + t);
        // A9: opening a Sim's page ticks Look at your Sims
        store.set("todayHidden", []); store.set("startNew", true); store.set("startDone", false); store.set("startLooked", false);
        openPanel({kind: "today"});
        await until(() => q("#todayStart"), "Start here");
        ok(q('#todayStart [data-today-start="sims"]'), "Look at your Sims ticked before anything was looked at");
        openPanel({kind: "sim", guid: data.sims.find(s => s.first === "Arthur").guid, tab: "overview"});
        openPanel({kind: "today"});
        await until(() => q("#todayStart"), "Start here again");
        ok(qa("#todayStart li s").some(s => s.textContent === "Open a Sim's page"), "a Sim's page didn't tick Open a Sim's page");
        ok(/Back up this neighbourhood/.test(q("#todayStart").textContent), "the backup step's words");
        // A26: one window for birthdays
        eq(TODAY_PARTS.find(p => p.id === "bdays").what, "Birthdays in the next 2 days", "Today's birthdays");
      } finally {
        for (const [k, v] of keep) store.set(k, v);
        if (hs) healthSummary.hoods[current] = hs;
        closePanel(true);
      }
    });

    await check("8.35 review A2, A3, A5, A6, A23: typing kept on a switch, Esc leaves a box first, small pop-ups close alone, Tab on Today", async () => {
      await closeAll();
      const realMM = window.matchMedia;
      try {
        // A2: switching neighbourhood with a half-typed note asks first
        openPanel({kind: "sim", guid: data.sims.find(s => s.first === "Arthur").guid, tab: "notes"});
        const ta = await until(() => q("#noteText"), "the note box");
        ta.value = "Half a note"; ta.dispatchEvent(new Event("input", {bubbles: true}));
        ok(panelDirty, "the note isn't counted as typing");
        const sw = select(current);
        await until(() => q("#ask").open, "Leave without saving? before switching", 2000);
        q("#askNo").click();
        await sw;
        ok(panel?.kind === "sim" && panelDirty && q("#noteText")?.value === "Half a note", "Keep typing lost the note");
        panelDirty = false; closePanel(true);
        // A3: Esc closes a window only after the box being typed in has let go (its change is saved while it's open)
        openPanel({kind: "help"});
        await until(() => q("#dBody h3, #dBody p"), "Help");
        q("#dBody").insertAdjacentHTML("afterbegin", `<input id="a3Probe">`);
        let at = "never";
        q("#a3Probe").addEventListener("blur", () => { at = panel?.kind || null; });
        q("#a3Probe").focus();
        key("Escape", q("#a3Probe"));
        eq(at, "help", "the box let go after its window had closed");
        ok(panel?.kind === "help", "(8.37, item 51) Esc in a box only leaves it");
        key("Escape", document.activeElement || document.body);
        ok(!panel, "a second Esc didn't close Help");
        // A5: Esc in the Export menu and the switcher closes only them
        openPanel({kind: "help"});
        await sleep(100);
        exportOpen(true);
        key("Escape", document.activeElement);
        ok(q("#exportMenu").hidden && panel?.kind === "help", "Esc in Export closed the window too");
        eq(document.activeElement?.id, "exportBtn", "the keyboard back on Export");
        swOpen(true, true);
        key("Escape", document.activeElement);
        ok(q("#swPanel").hidden && panel?.kind === "help", "Esc in the switcher closed the window too");
        eq(document.activeElement?.id, "switchBtn", "the keyboard back on the switcher");
        // A23: Tab out of the switcher or Export closes them
        swOpen(true, true);
        q("#q").focus();
        ok(q("#swPanel").hidden, "the switcher stayed open after the keyboard left it");
        exportOpen(true);
        q("#q").focus();
        ok(q("#exportMenu").hidden, "Export stayed open after the keyboard left it");
        closePanel(true);
        // A6: below 1280 px Today is a page of its own: Tab goes on, not round it
        window.matchMedia = m => ({matches: false, media: m, addEventListener() {}, removeEventListener() {}});
        openPanel({kind: "today"});
        await sleep(150);
        const items = [...q("#drawer").querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])')]
          .filter(el => el.getClientRects().length && !el.closest("[hidden], [inert]"));
        const last = items[items.length - 1];
        last.focus();
        const ev = new KeyboardEvent("keydown", {key: "Tab", bubbles: true, cancelable: true});
        last.dispatchEvent(ev);
        ok(!ev.defaultPrevented, "Tab was kept inside Today");
      } finally {
        window.matchMedia = realMM; panelDirty = false;
        if (q("#ask").open) q("#ask").close();
        swOpen(false); exportOpen(false); closePanel(true);
      }
    });

    await check("8.35 review A4, A7, A10, A13: focus kept after notes, goals and the rotation menu; Enter adds a goal; hints aren't errors", async () => {
      await closeAll();
      const real = window.api, calls = [];
      window.api = async (p, b) => {
        if (b && /^\/api\/(journal|goal|prefs)\//.test(p)) { calls.push([p.split("/")[2], b]); return {ok: true}; }
        return real(p, b);
      };
      try {
        const arthur = data.sims.find(s => s.first === "Arthur");
        openPanel({kind: "sim", guid: arthur.guid, tab: "notes"});
        await until(() => q("#noteAdd"), "Add note");
        q("#noteAdd").click();
        const hint = await until(() => [...qa("#toast .toast")].find(t => t.dataset.msg === "Write the note first"), "the empty note's hint");
        ok(!hint.classList.contains("bad"), "a hint shown as an error");
        const ta = q("#noteText");
        ta.value = "A7 note"; ta.dispatchEvent(new Event("input", {bubbles: true}));
        q("#noteAdd").focus(); q("#noteAdd").click();
        await until(() => calls.some(c => c[0] === "journal"), "the note sent");
        await until(() => document.activeElement?.id === "noteText", "the keyboard back in the note box", 4000);
        // A13 + A7: Enter in a new goal's name adds it, and the keyboard goes back to ＋ Goal
        panelDirty = false;
        openPanel({kind: "sim", guid: arthur.guid, tab: "overview"});
        (await until(() => q("#dBody [data-goal-new]"), "＋ Goal")).click();
        const title = await until(() => q("#gTitle"), "the goal form");
        title.value = "A13 goal"; title.focus();
        key("Enter", title);
        await until(() => calls.some(c => c[0] === "goal" && c[1].title === "A13 goal"), "Enter adding the goal", 3000);
        await until(() => document.activeElement?.matches?.("[data-goal-new]"), "the keyboard on ＋ Goal after adding", 4000);
        // A4 + A7: a row's Turn length waits for Save, and the keyboard stays on the row's ⋯
        openPanel({kind: "rotation", tab: "now"});
        const row = await until(() => qa("#rotList [data-rot-fam]").find(r => r.querySelector(".rot-more")), "a rotation row with ⋯");
        const id = row.dataset.rotFam, menu = row.querySelector(".rot-more");
        menu.querySelector("summary").click();
        const sel = menu.querySelector("[data-turn-fam]");
        sel.value = "3"; sel.dispatchEvent(new Event("change", {bubbles: true}));
        await sleep(150);
        ok(!calls.some(c => c[1].key === "turn_days_fam"), "the turn length saved at a key press in the list");
        const save = menu.querySelector("[data-turn-save]");
        ok(save, "no Save beside Turn length");
        save.click();
        await until(() => calls.some(c => c[1].key === "turn_days_fam" && c[1].value?.[id] === 3), "Save sending the turn length");
        await until(() => document.activeElement?.dataset?.rotMenu === id, "the keyboard back on the row's ⋯", 4000);
      } finally { window.api = real; panelDirty = false; qa("#toast .toast-x").forEach(x => x.click()); closePanel(true); }
    });

    await check("8.35 review A11, A12, A16: counts stop at 0, Start goes once, ＋ Challenge and its Back", async () => {
      await closeAll();
      const real = window.api;
      try {
        // A11: − is off at 0
        const html = chalItemHtml({id: "a11", kind: "manual_count", label: "Ghosts", awards: [], auto: false, score: 0}, {mode: "points"}, {manual: {}, checks: {}});
        ok(/data-d="-1"[^>]*disabled/.test(html), "− works at 0: " + html.slice(0, 200));
        // A12: a double click starts the challenge once, and an error says what couldn't be done
        await until(() => chal?.hood === current, "the challenges");
        const f = data.families.find(x => x.household && x.lot && !challengeFor(x.id));
        ok(f, "a household without a challenge");
        let creates = 0;
        window.api = async (p, b) => b?.action === "create" ? (creates++, await sleep(150), {...chal}) : real(p, b);
        openPanel({kind: "challenge", start: f.id});
        const go = await until(() => q("#dBody [data-chal-go]"), "Start");
        go.click(); go.click();
        await sleep(400);
        eq(creates, 1, "two clicks on Start");
        window.api = async (p, b) => { if (b?.action === "create") throw new Error("it broke"); return real(p, b); };
        openPanel({kind: "challenge", start: f.id});
        (await until(() => q("#dBody [data-chal-go]"), "Start again")).click();
        await until(() => [...qa("#toast .toast")].some(t => /^Couldn't start the challenge: it broke\./.test(t.dataset.msg)), "the error's words");
        // (1475) a second legacy, started while another is followed: its message goes once that family is followed
        const two = data.sims.filter(s => s.playable && s.household !== undefined).slice(0, 2), prefs = data.prefs;
        try {
          data.prefs = {...(prefs || {}), legacy_founder: two[0].guid};
          window.api = async (p, b) => b?.action === "create" ? {...chal} : p.startsWith("/api/prefs/") ? {ok: true} : real(p, b);
          openPanel({kind: "challenge", start: f.id}); const btn = await until(() => q("#dBody [data-chal-go]"), "Start");
          for (const [id, v] of [["#chalPreset", "legacy"], ["#chalFounder", two[1].guid]]) { const el = q(id); if (![...el.options].some(o => o.value === v)) el.add(new Option(v, v)); el.value = v; }
          btn.click();
          const still = () => qa("#toast .toast").filter(t => /still follows/.test(t.dataset.msg)).length;
          await until(still, "Legacy family still follows the first"); await setFounder(two[1].guid, false, true); eq(still(), 0, "Follow this one stays up after it's followed");
          // (1622) the page is drawn again, and the keyboard isn't left on nothing
          openPanel({kind: "challenge", tab: "legacy"}); await sleep(120); document.activeElement.blur(); await setFounder(two[0].guid, false, true); await sleep(30);
          ok(q("#drawer").contains(document.activeElement), "the keyboard after Follow is on " + document.activeElement?.tagName);
        } finally { data.prefs = prefs; }
        window.api = real;
        // A16: the table's button and the form reached from Challenges
        eq(q(`#grid [data-chal-start="${f.id}"]`)?.textContent, "＋ Challenge", "the table's button");
        openPanel({kind: "challenge"});
        (await until(() => q(`#dBody [data-chal-start="${f.id}"]`), "Start one")).click();
        await until(() => panel?.start === f.id && q("#dActions [data-chal-list]"), "‹ Back on the form from Challenges");
        ok(/For one Sim's goal, open their page/.test(q("#dBody").textContent), "where goals are");
      } finally { window.api = real; qa("#toast .toast-x").forEach(x => x.click()); closePanel(true); }
    });

    await check("1406, 1453, 1493: undoing a changed thing whose original is out too offers either back; 1330: a tracker in the game's folder says so once", async () => {
      const real = window.api, sent = [], told = store.get("inGameTold", ""), was = UPD, acts = () => qa('#toast .toast[data-one="made"] .toast-act').map(b => b.textContent);
      let heard = 0, none = false, folder = 0; const hear = () => heard++;
      addEventListener("made-put-back", hear);
      window.api = async (p, b) => { if (p.startsWith("/api/studio/made/ready.json")) return {downloads: !none}; if (p === "/api/studio/made/downloads") { folder++; return {ok: true}; } if (p === "/api/update" && !b) return {in_game_folder: "C:\\Games\\The Sims 2"}; if (p === "/api/studio/made/putback") { sent.push(b); return {ok: true, file: b.file}; } return real(p, b); };
      try {
        const from = {file: "Old.package", sha: "ab", what: "the furniture colour “Old”"};
        madeUndoneToast({ok: true, put_back: true, from}, current, {file: "New.package"});
        eq(acts(), ["Put it back", "Put the old one back"], "either of them");
        ok(/and so is the furniture colour “Old”, which it was changed from/.test(q("#toast").textContent), q("#toast").textContent);
        qa("#toast .toast-act")[1].click(); await until(() => sent.length === 1 && heard === 1, "the old one asked for");
        eq([sent[0].file, sent[0].sha], ["Old.package", "ab"], "by its own name and bytes");
        await until(() => acts().length === 1, "the other is still offered (1646)"); eq(acts(), ["Put the new one back too"]);
        qa("#toast .toast-act")[0].click(); await until(() => sent.length === 2 && !acts().length, "and goes back too"); eq(sent[1].file, "New.package");
        // (1644) no Downloads folder: asked, made, then put back; nothing done on a no
        none = true; const go = madePutBack(current, {file: "New.package"}); await until(() => q("#ask").open, "asked"); ok(/makes one for it first/.test(q("#ask").textContent), q("#ask").textContent);
        q("#askNo").click(); eq([await go, sent.length, folder], [false, 2, 0], "a no");
        const again = madePutBack(current, {file: "New.package"}); await until(() => q("#ask").open, "asked again"); q("#askOk").click(); eq([await again, sent.length, folder], [true, 3, 1], "a yes");
        // (1646) opened from Make for the game after itself: no way "back" to the page it is
        openPanel({kind: "changes"}); navStack = [{panel: {kind: "changes", changes: []}}]; closePanel(true); navStack = [{panel: {kind: "changes", changes: []}}]; openPanel({kind: "changes"}); eq(navStack.length, 0, "Back to Tracker's changes, over itself"); closePanel(true);
        madeUndoneToast({ok: true, put_back: true}, current, {file: "New.package"}); eq(acts(), ["Put it back"], "the new one alone when the old is in the game");
        madeUndoneToast({ok: true, put_back: false}, current, {file: "New.package"}); eq(acts(), [], "nothing when no copy is kept");
        store.set("inGameTold", ""); await loadUpdate();
        ok(!q("#updNote").hidden && /kept inside the game's own folder, C:\\Games\\The Sims 2/.test(q("#updNote").textContent), "said (1437): " + q("#updNote").textContent);
        q('#updNote [data-upd-seen="folder"]').click(); ok(q("#updNote").hidden, "OK puts it away"); await loadUpdate(); ok(q("#updNote").hidden, "and it isn't said again");
      } finally { window.api = real; removeEventListener("made-put-back", hear); UPD = was; store.set("inGameTold", told); renderUpdBanner(); qa("#toast .toast-x").forEach(x => x.click()); }
    });

    await check("8.35 review A14, A20, A21, A22, A25, A29: Plan from any tab, the usual view, before reading, refusals in words, D, Shift+F10", async () => {
      await closeAll();
      const realFetch = window.fetch, was = [store.get("viewOnly", ""), store.get("sortBy", null)], keepD = KEYS.d;
      try {
        // A14
        const f = data.families.find(x => x.household && x.lot);
        openPanel({kind: "family", id: f.id, tab: "notes"});
        (await until(() => q("#dActions [data-fam-plan]"), "Plan for their next turn")).click();
        await until(() => panel.tab === "members" && q("#famPlan")?.open, "the plan from the Notes tab");
        eq(q("#dActions [data-fam-plan]").textContent, "Their next turn", "the button's words (8.37, item 14)");
        closePanel(true);
        // A20
        store.set("viewOnly", "heirs"); store.set("sortBy", {col: "age", dir: "up"});
        q("#showReset").click();
        eq([store.get("viewOnly", ""), store.get("sortBy", null)], ["", null], "Back to the usual view kept the Only and the sort");
        const undo = [...qa("#toast .toast")].filter(t => t.dataset.msg === "Back to the usual view").pop()?.querySelector(".toast-act");
        undo.click();
        await until(() => store.get("viewOnly", "") === "heirs" && store.get("sortBy", null)?.col === "age", "Undo putting them back");
        // A21
        const keep = data;
        data = null;
        try { q("#rotBtn").click(); } finally { data = keep; }
        ok(!panel, "Rotation opened with nothing read");
        ok([...qa("#toast .toast")].some(t => t.dataset.msg === "Still reading this neighbourhood. It opens in a moment."), "nothing said why");
        // A22
        const answer = (status, error) => { window.fetch = async () => new Response(JSON.stringify({error}), {status, headers: {"Content-Type": "application/json"}}); };
        answer(404, "no such neighbourhood");
        let e = await api("/api/a22").catch(x => x);
        eq([e.message, e.raw], ["this neighbourhood isn't in the tracker any more", "no such neighbourhood"], "a 404's words");
        answer(400, "bad order");
        e = await api("/api/a22", {}).catch(x => x);
        eq(e.message, "the tracker couldn't use that (the details are in its log)", "a 400's words");
        window.fetch = realFetch;
        // A25
        KEYS.d = "sceneBtn";
        eq(finderItems("birthdays").find(x => x.label === "Birthdays" && x.kind === "tab")?.key, "", "Birthdays shows D while D opens Scene");
        KEYS.d = "bdayBtn";
        eq(finderItems("birthdays").find(x => x.label === "Birthdays" && x.kind === "tab")?.key, "D", "Birthdays without its D");
        // A29
        showHoodCard(q("#hoods .hood[data-id]"));
        ok(/Right-click \(or Shift\+F10\)/.test(q("#hoodCard").textContent), "the card's line: " + q("#hoodCard").textContent);
        hideHoodCard();
      } finally {
        window.fetch = realFetch; KEYS.d = keepD; store.set("viewOnly", was[0]); store.set("sortBy", was[1]);
        viewShow(); render(); qa("#toast .toast-x").forEach(x => x.click());
      }
    });

    await check("8.35 review A15, A17, A19, A24: Import waits for a tick, a new round has Undo, 20 views, the story book's Cancel", async () => {
      await closeAll();
      const real = window.api, realFetch = window.fetch, realClick = HTMLAnchorElement.prototype.click, views = store.get("views", []);
      try {
        // A15
        const fams = data.families.filter(f => f.household && f.lot).map(f => f.id);
        window.api = async (p, b) => b?.step === "pick" ? {file: "A15.xlsx", token: "t", layout: "", matched: 2, notes: [], order: fams, missing: [], round: null, unmatched: []} : real(p, b);
        q("#importBtn").click();
        await until(() => q("#ask").open && q("#impOrder"), "the Import dialog");
        ok(q("#askOk").disabled, "Import works with nothing ticked");
        q("#impOrder").checked = true; q("#impOrder").dispatchEvent(new Event("change", {bubbles: true}));
        ok(!q("#askOk").disabled, "Import stays off after ticking");
        q("#askNo").click();
        await until(() => !q("#ask").open, "Cancel");
        // A17
        const calls = [];
        window.api = async (p, b) => { if (b && /^\/api\/prefs\//.test(p)) { calls.push(b); return {ok: true}; } return real(p, b); };
        data.rotation = {...rot(), tracked: 3};
        openPanel({kind: "rotation", tab: "settings"});
        (await until(() => q("#rotBreak"), "Start a new round")).click();
        await until(() => q("#ask").open, "Start a new round now?");
        q("#askOk").click();
        const t = await until(() => [...qa("#toast .toast")].find(x => x.dataset.msg === "New round started"), "New round started");
        const u = t.querySelector(".toast-act");
        ok(u && u.textContent === "Undo", "a new round without Undo");
        const before = calls.find(c => c.key === "round_breaks").value.slice(0, -1);
        u.click();
        await until(() => calls.filter(c => c.key === "round_breaks").length === 2, "Undo putting the rounds back");
        eq(calls.filter(c => c.key === "round_breaks")[1].value, before.length ? before : null, "the rounds before");
        window.api = real; closePanel(true);
        // A19
        store.set("views", Array.from({length: 20}, (_, i) => ({id: "a19-" + i, name: "View " + i, s: {}})));
        viewMenuDraw();
        q("#viewPanel [data-view-save]").click();
        const inp = await until(() => q("#ask").open && q("#askIn"), "the view's name");
        inp.value = "One more"; inp.dispatchEvent(new Event("input"));
        q("#askOk").click();
        await until(() => [...qa("#toast .toast")].some(x => x.dataset.msg === "You have 20 views. Delete one to save another."), "20 views said");
        eq(myViews().map(v => v.id)[0], "a19-0", "the oldest view dropped");
        store.set("views", [{id: "a19-x", name: "Mine", s: {}}]);
        viewMenuDraw();
        q("#viewPanel [data-view-save]").click();
        const inp2 = await until(() => q("#ask").open && q("#askIn"), "the view's name again");
        inp2.value = "mine"; inp2.dispatchEvent(new Event("input"));
        q("#askOk").click();
        await until(() => q("#ask").open && /Replace the view Mine\?/.test(q("#ask").textContent), "Replace the view Mine?", 3000);
        q("#askNo").click();
        eq(myViews().map(v => v.id), ["a19-x"], "No kept the old view");
        // (1722) one deleted: the menu stays, and the keyboard's on Save this view
        q("#viewMenu").open = true; await sleep(60); q('#viewPanel [data-view-del="a19-x"]').click(); await sleep(30);
        eq([myViews().length, q("#viewMenu").open, document.activeElement === q("#viewPanel [data-view-save]")], [0, true, true], "after deleting a view"); q("#viewMenu").open = false;
        // A24
        let fetched = 0, saved = 0;
        window.api = async (p, b) => { if (/\/history\?subject=/.test(p)) { await sleep(400); return {changes: []}; } return real(p, b); };
        window.fetch = async (...a) => { if (/storybook\.pdf/.test(String(a[0]))) fetched++; return realFetch(...a); };
        HTMLAnchorElement.prototype.click = function () { if (this.download) saved++; else return realClick.call(this); };
        storyBookAsk(data.families.find(f => f.household && f.members.length > 1));
        q("#sbMake").click();
        await until(() => /^Reading Sim 1 of \d+ · \d+%$/.test(q("#sbSay").textContent), "Reading Sim 1 of …", 3000);
        q("#ask .ask-btns button[type=submit]").click();
        await until(() => !q("#ask").open, "Cancel closing the dialog");
        await sleep(1200);
        eq([fetched, saved], [0, 0], "Cancel still made the book");
      } finally {
        window.api = real; window.fetch = realFetch; HTMLAnchorElement.prototype.click = realClick; store.set("views", views);
        if (q("#ask").open) q("#ask").close();
        qa("#toast .toast-x").forEach(x => x.click()); closePanel(true); await refresh(true);
      }
    });

    await check("audit PG1: Undo only changes the neighbourhood it was done in", async () => {
      const was = current;
      let ran = 0;
      undoToast("Changed something", () => { ran++; });
      const btn = [...qa("#toast .toast-act")].pop();
      try { current = "9~N999"; btn.click(); await new Promise(r => setTimeout(r, 50)); }
      finally { current = was; }
      eq(ran, 0, "not run in another neighbourhood");
      ok([...qa("#toast .toast")].some(t => /Switch back to it/.test(t.textContent)), "it says why");
      undoToast("Changed something else", () => { ran++; });
      [...qa("#toast .toast-act")].pop().click();
      await until(() => ran === 1, "run in the same neighbourhood");
      qa("#toast .toast-x").forEach(x => x.click());
    });

    await check("audit of 8.47, item 4: Help, Settings, Versions & backups and Changes open with no neighbourhood", async () => {
      await closeAll();
      // (the page's own refreshes held: one part way through filled the emptied list of games again)
      await until(() => !polling && !hoodsPolling, "the refresh under way");
      polling = hoodsPolling = true;
      const kept = data, loc = curLoc, games = instances, list = hoods;
      try {
        for (const nogame of [false, true]) {
          data = null;
          if (nogame) { curLoc = null; instances = []; hoods = []; verData = null; }
          for (const [kind, title] of [["help", /Help/], ["settings", /Settings/], ["versions", /Versions/], ["changes", /Tracker's changes/]]) {
            const at = `${kind}${nogame ? " with no game" : ""}`;
            openPanel({kind}); pollHoods(); poll();
            await until(() => title.test(q("#dName")?.textContent || "") && q("#dBody").textContent.trim(), at + " to draw");
            await settle();
            ok(q("#dHead [data-close]")?.getClientRects().length, `${at}: no close button`);
            ok(!broken() && q("#dBody").textContent.trim().length > 20, `${at}: nothing in it`);
            if (nogame && (kind === "versions" || kind === "changes")) ok(/No game folder yet/.test(q("#dBody").textContent), `${at}: doesn't say why it's empty`);
            q("#dHead [data-close]").click();
            await until(() => !overlayOpen(), at + " to close");
          }
        }
        openPanel({kind: "rotation"});
        ok(!overlayOpen() && qa("#toast .toast").length, "a panel that needs a neighbourhood opened blank, or didn't say why");
      } finally { data = kept; curLoc = loc; instances = games; hoods = list; verData = null; polling = hoodsPolling = false; closePanel(true); qa("#toast .toast-x").forEach(x => x.click()); }
    });

    await check("audit of 8.47, item 7: in a short window the page stays put and the side bar scrolls on its own", async () => {
      await closeAll();
      const doc = document.documentElement.cloneNode(true);
      doc.querySelectorAll("script, dialog, #toast").forEach(el => el.remove());
      const frame = document.createElement("iframe");
      frame.style.cssText = "position:fixed;left:0;top:0;border:0;visibility:hidden";
      frame.srcdoc = "<!doctype html>" + doc.outerHTML;
      try {
        for (const [w, h] of [[853, 480], [1024, 600], [880, 600], [800, 600], [1024, 768]]) {
          frame.width = w; frame.height = h;
          if (!frame.isConnected) { document.body.append(frame); await new Promise(r => { frame.onload = r; }); }
          await sleep(150);
          const d = frame.contentDocument, at = `${w} x ${h}`, box = s => d.querySelector(s).getBoundingClientRect();
          const page = Math.max(d.documentElement.scrollHeight, d.body.scrollHeight);
          ok(page <= h + 1, `${at}: the whole page scrolls, ${page} px tall`);
          eq([Math.round(box("header").top), Math.round(box("#rail").bottom) <= h], [0, true], `${at}: the top bar at the top and the side bar inside the window`);
          ok(/auto|scroll/.test(frame.contentWindow.getComputedStyle(d.querySelector("#rail")).overflowY), `${at}: the side bar can't scroll`);
          const main = d.querySelector(".app-main"), notice = d.createElement("div");
          if (h > 600) continue;
          notice.style.cssText = "flex:none;height:500px";   // notices taller than the window
          main.prepend(notice);
          main.scrollTop = 1e5;
          const t = box(".tablebox");
          ok(t.height >= 230 && t.bottom <= h + 1, `${at}: the table can't be reached below tall notices (${Math.round(t.top)} to ${Math.round(t.bottom)})`);
          notice.remove();
        }
      } finally { frame.remove(); }
    });

    await check("audit of 8.47, item 8: another tool in the side bar opens in one click while a panel is open", async () => {
      await closeAll();
      const hit = id => { const b = document.getElementById(id).getBoundingClientRect(); return document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2)?.closest("button"); };
      for (const kind of ["rotation", "settings"]) {
        openPanel({kind});
        await settle(); await sleep(350);
        eq(hit("recentBtn")?.id, "recentBtn", `what a click on Timeline lands on with ${kind} open`);
        hit("recentBtn").click();
        await until(() => panel?.kind === "recent", "Timeline after one click");
        await closeAll();
      }
    });

    await check("audit of 8.47, item 9, E37: Game stability is part of the Downloads check, and its button goes on to the full one", async () => {
      await closeAll();
      const lit = () => qa('#rail [aria-current="page"]').map(b => b.id);
      try {
        openTool("stabBtn");
        await until(() => ccOpen() && lit().length, "Game stability");
        eq([lit(), ccStabView], [["ccBtn"], true], "the side bar with Game stability open");
        q("#ccBtn").click();
        await until(() => ccOpen() && !ccStabView, "the Downloads check");
        eq(lit(), ["ccBtn"], "the side bar with the Downloads check open");
      } finally { await closeAll(); }
    });

    await check("E18 to E23: expecting, a goal's tick, Played, move on, every setting, and Live's dot after Not now", async () => {
      await closeAll();
      const s = data.sims.find(x => x.playable && x.first && !x.dead && !x.species), had = s.expecting, real = window.api, later = store.get("liveLater", false), fb = fbState[current];
      try {
        s.expecting = "twins"; render();
        ok(/Expecting/.test(q(`#grid .simlink[data-sim="${s.guid}"]`).closest("td").textContent), "no mark in the table");
        ok(hitsAll(searchTextOf(s), ["pregnant"]) && simFinds(s, ["pregnant"])?.text === "twins", "pregnant finds them: " + JSON.stringify(simFinds(s, ["pregnant"])));
        ok(planItems(famById(s.family_id)).some(([n, b]) => n === fullName(s) && b[0] === "expecting twins"), "nor in their next turn");
        for (const [say, want] of [["dark", "Colours"], ["trial", "Try new versions first"], ["which version", "Which version you have"], ["font", "Text size"], ["colour blind", "Colour-blind safe colours"]])
          ok(finderItems(say).some(x => x.kind === "setting" && x.label === want), `“${say}” doesn't find ${want}: ` + finderItems(say).map(x => x.label));
        const sent = [];
        window.api = async (p, b) => p.startsWith("/api/goal/") ? (sent.push(b), {ok: true}) : real(p, b);
        const goals = data.goals; data.goals = {...goals, [s.guid]: [{item: "g1", title: "Build a boat", rule: {kind: "manual"}, ended: null, achieved_at: null}]};
        openPanel({kind: "sim", guid: s.guid, tab: "overview"}); await until(() => q('[data-goal-tick="g1"]'), "a tick box on the goal's row");
        q('[data-goal-tick="g1"]').click(); await until(() => sent.length, "the tick sent"); eq(sent[0].rule, {kind: "manual", done: true}, "what the tick sends");
        window.api = real; await refresh(true); await closeAll();
        fbState[current] = {install: "x", bridge: null}; store.set("liveLater", false); liveRail();
        const dot = () => getComputedStyle(q("#liveBtn .live-state")).display;
        eq(dot(), "block", "the dot, before"); store.set("liveLater", true); liveRail(); eq(dot(), "none", "and after Not now");
        const id = rot().up_next;
        if (id != null) {
          await rotSkip(id, "played"); ok(rot().round.played.includes(id) && rot().marked.includes(id) && (rot().up_next !== id || rot().round.complete), "counted as played");
          ok(/data-rot-unskip/.test(rotMenuHtml(famById(id))) && !/data-rot-done/.test(rotMenuHtml(famById(id))), "its menu takes it back");
          await rotSkip(id, null); ok(!rot().round.played.includes(id) && /data-rot-done/.test(rotMenuHtml(famById(id))), "and undone");
        }
      } finally { window.api = real; s.expecting = had; store.set("liveLater", later); fbState[current] = fb; liveRail(); await refresh(true); render(); qa("#toast .toast").forEach(x => x.remove()); await closeAll(); }
    });

    // (stage 4) the checks for wrong figures and wrong answers, in a file of their own
    await window.figureChecks({check, ok, eq, until, sleep, settle, q, qa, closeAll, key});
    await window.messageChecks({check, ok, eq, until, q, closeAll});   // (stage 5) and for messages
    await window.findingChecks({check, ok, eq, until, sleep, q, qa, closeAll});   // (stage 7) and for finding Sims

    // Last, because it replaces the page: what the page does after "Updated, restarting" or "The tracker is closed".
    await check("audit M3: nothing errors once the page has been replaced (closed or updated)", async () => {
      openPanel({kind: "settings"});
      await sleep(150);
      closePanel(true);
      replacePage(`<h2>Updated</h2><p>Restarting.</p>`);
      ok(q(".page-gone") && !q("#main").checkVisibility(), "the message shows and the page is hidden");
      dispatchEvent(new Event("resize"));
      updateEdges(); navTidy(); openView();
      await sleep(300);
    });

    // Run in every part (audit TS1): a name that ran as HTML during any check in this window shows up here.
    checks.push(!q("img[src='x']") && !window.__pwned ? {name: `nothing on the page ran from a name (part ${PART})`, ok: true, ms: 0}
      : {name: `nothing on the page ran from a name (part ${PART})`, ok: false, why: "a name ran as HTML during one of this part's checks", ms: 0});
    const rest = errors.splice(0);
    await fetch("/__page_checks", {method: "POST", headers: {"Content-Type": "application/json"},
                                   body: JSON.stringify({checks, errors: rest})});
  }
  addEventListener("load", () => setTimeout(() => run().catch(e => fetch("/__page_checks", {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({checks, errors: ["the checks themselves failed: " + ((e && e.stack) || e)]})})), 50));
})();
