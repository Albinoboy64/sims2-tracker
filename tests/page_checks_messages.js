/* Page checks for messages and wording (master plan, stage 5). Run by page_checks.js, in the same window and with the
   same made-up neighbourhood; the app never loads it. */
"use strict";
window.messageChecks = async ({check, ok, eq, until, q, closeAll}) => {
  const esc_ = el => el.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true, cancelable: true}));
  const say = e => couldnt("save it", e);

  await check("121, 122: a bare server word is put in plain words, and a reason that won't change isn't given Try again", async () => {
    const was = window.fetch;
    const from = async (status, body) => {
      window.fetch = async () => new Response(typeof body === "string" ? body : JSON.stringify(body), {status, statusText: "Internal Server Error"});
      try { await api("/api/x"); } catch (e) { return say(e); } finally { window.fetch = was; }
    };
    eq(await from(404, {error: "not found"}), "Couldn't save it: it isn't there any more. Try again.");
    eq(await from(403, {error: "forbidden"}), "Couldn't save it: the tracker doesn't know this window. Close it and open the tracker again. Try again.");
    eq(await from(500, "oops"), "Couldn't save it: the tracker hit a problem. Try again.");
    eq(await from(400, {error: "Couldn't save it: the file is damaged.", final: true}), "Couldn't save it: the file is damaged.");
    eq(couldnt("save it", "it's locked", "Unlock it first."), "Couldn't save it: it's locked. Unlock it first.");
  });

  await check("124: the text sizes read in order", () => {
    eq(LOOK_PREFS.find(p => p[0] === "textSize")[2].map(x => x[1].replace(/ \(.*/, "")).join(), "Normal,Large,Larger,Largest");
  });

  await check("125, 222: Help names what's there, and prints its folder path", () => {
    const pages = HELP.flatMap(g => g.pages), text = p => typeof p.b === "function" ? p.b() : p.b, all = pages.map(text).join("\n");
    ok(!/More Columns/.test(all), "the removed More Columns button");
    ok(all.includes("app\\studio\\vendor"), "the licence folder's path");
    ok(!/[\v\f\b]/.test(all), "a stray character");
    for (const id of ["clash", "gamemods", "storage", "lotcheck"]) ok(pages.some(p => p.id === id) && HELP_OPEN[id], "no page for " + id);
    ok(/Legacy &amp; challenges<\/b> \(key E\)/.test(all), "the tool's name");
  });

  await check("126: one more tool, and a household passed over isn't called skipped", () => {
    const f = famById(1), d = document.createElement("div");
    d.innerHTML = rotRow(f, {...rot(), joining: [], skipped: [], passed: [1]}, 0, 1);
    ok(/Passed over/.test(d.textContent) && !/Skipped/.test(d.textContent), d.textContent);
    railMoreSync();
    const t = q("#moreBtn").title;
    ok(!/other \d/.test(t) && !/\b1 more tools/.test(t), t);
  });

  await check("215, 216: an empty view says why, with a way out, and Views goes back to the usual view", async () => {
    const was = data.sims.map(s => s.perm_platinum);
    data.sims.forEach(s => { s.perm_platinum = 0; });
    try {
      viewApply(VIEW_STARTERS.find(v => v.id === "s-plat"));
      const cell = q("#grid tbody .empty");
      ok(/No permanent platinum yet/.test(cell?.textContent) && !/more groups/.test(cell.textContent), cell?.textContent || "no empty message");
      cell.querySelector("[data-view-all]").click();
      ok(!q("#grid tbody .empty") && !viewOnly(), "Show everyone");
      viewApply(VIEW_STARTERS.find(v => v.id === "s-plat"));
      q("#viewMenu").open = true; viewMenuDraw();
      q("#viewPanel [data-view-usual]").click();
      ok(!viewOnly() && !q("#viewMenu").open && !q("#grid tbody .empty"), "Back to the usual view");
    } finally { data.sims.forEach((s, i) => { s.perm_platinum = was[i]; }); render(); }
  });

  await check("245: Esc empties a search box first, then closes; a search isn't kept for next time", async () => {
    openPanel({kind: "settings"});
    await until(() => q("#setQ"), "the settings search");
    q("#setQ").value = "phone"; q("#setQ").dispatchEvent(new Event("input", {bubbles: true}));
    q("#setQ").focus(); esc_(q("#setQ"));
    ok(panel?.kind === "settings" && q("#setQ").value === "", "the first Esc closed Settings");
    esc_(q("#setQ"));
    ok(!panel, "the second Esc didn't close it");
    graveQ = "zz"; openPanel({kind: "graves"}); closePanel(true);
    eq(graveQ, "", "the Graveyard's search was kept");
    await closeAll();
  });
};
