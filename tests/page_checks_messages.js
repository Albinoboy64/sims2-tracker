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
    eq(await from(404, {error: "not found"}), "Couldn't save it: it isn't there any more.");
    eq(await from(403, {error: "forbidden"}), "Couldn't save it: the tracker didn't take that from this window. Close it and open the tracker again.");
    eq(await from(500, "oops"), "Couldn't save it: the tracker hit a problem. Try again.");
    eq(await from(400, {error: "Couldn't save it: the file is damaged.", final: true}), "Couldn't save it: the file is damaged.");
    eq(couldnt("save it", "it's locked", "Unlock it first."), "Couldn't save it: it's locked. Unlock it first.");
  });

  await check("503, 510 to 512, 514: moved saves by number, every pair kept apart, and first backups in words", async () => {
    const was = MOVED, wasV = verResult, inst = {id: 7001};
    try {
      const pair = n => ({old: 7001, new: n, label: "Old", from: "C:\\Old", to: "C:\\New" + n, here: 2, of: 8});
      MOVED = {ask: null, joined: [], apart: [pair(1), pair(2)]};
      eq((movedRowHtml(inst).match(/same saves after all/g) || []).length, 2, "both pairs can be joined after all");
      MOVED = {ask: null, joined: [], apart: [{...pair(1), sims: [1, 3], maybe: true}]};
      ok(/have 1 of its 3 household Sims/.test(movedRowHtml(inst)) && /data-moved="yes"/.test(movedRowHtml(inst)), "one too different to ask about can be joined here (706)");
      ok(/data-moved="no"[^>]*>They're different</.test(movedRowHtml(inst)), "or said to be different (980)");
      eq(["it broke", "Is it still open?", "Done."].map(stopped), ["it broke.", "Is it still open?", "Done."], "a reason that's a question keeps its own mark (994)");
      MOVED = {ask: pair(1), joined: [], apart: []}; showMoved();
      ok(/2 of its 8 neighbourhoods are in C:/.test(q("#movedNote").textContent), q("#movedNote").textContent);
      for (const [extra, says] of [[{here: 8, sims: [40, 52]}, /all 8 of its neighbourhoods are in C:.New1, with 40 of the 52 Sims in the households\./],   // (604)
                                   [{here: 1, sims: [52, 52]}, /1 of its 8 neighbourhoods is in C:.New1, with every Sim in the households\./]]) {
        q("#movedNote").dataset.now = ""; MOVED = {ask: {...pair(1), ...extra}, joined: [], apart: []}; showMoved();
        ok(says.test(q("#movedNote").textContent), q("#movedNote").textContent);
      }
      const gone = {home: "9~N1", hood: "Old Town", folder: "N1", live: null, stored: [], kept: {key: "9~N1", name: "Old Town", backups: [{name: "a.zip", made: 1.79e9, size: 5}]}};   // (605)
      ok(/Not in your game right now · 1 backup</.test(verListHtml({hoods: [gone]}, true)) && /data-bk-row="a.zip"/.test(verBackupsHtml(gone, {})), "its backups are counted and shown");
      ok(!/New version/.test(verHoodHtml(gone, {})), "no New version button to point at");
      ok(/Restore one of its backups/.test(verHoodHtml(gone, {})) && /no backups or other versions here/.test(verHoodHtml({...gone, kept: null}, {})), "one with no backups isn't told to restore one (2366)");
      const b = {count: 2, done: 0, failed: 0, bytes: 1e8, wait: false, more: false};
      ok(/^<b>Backing up both neighbourhoods/.test(firstBackupText(b)) && /^<b>Both neighbourhoods are/.test(firstBackupText({...b, done: 2})), "two are both");
      ok(/done so far/.test(firstBackupText({...b, count: 4, more: true})), "no number while the rest are read");
    } finally { MOVED = was; verResult = wasV; showMoved(); }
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

  await check("432: an empty view says when Who's listed is what leaves them out", () => {
    const s = data.sims.find(x => x.playable && !x.dead), was = s.dead;
    s.dead = 1;
    try {
      viewApply({id: "old", name: "Sims who died", s: {showBin: true, showTownies: true, showDead: true, showGone: false, only: "dead", sortBy: null, q: ""}});   // (one saved before 8.89)
      $("#showDead").checked = false; store.set("showDead", false); render();
      const cell = q("#grid tbody .empty");
      ok(/None of them are listed/.test(cell?.textContent) && !/Nobody has died/.test(cell.textContent), cell?.textContent || "no empty message");
      cell.querySelector("[data-view-again]").click();
      ok(!q("#grid tbody .empty") && $("#showDead").checked, "Open the view again");
    } finally { s.dead = was; viewApply({id: "", s: {...VIEW_STARTERS[0].s, showBin: true}}); render(); }
  });

  await check("428, 434, 435: Careers keeps looking, Help's Storage page opens that tab, and one point is one point", async () => {
    eq([chalPts(1), chalPts(2), chalPts(0)], ["1 point", "2 points", "0 points"], "points");
    const real = window.api, was = OPTS;
    try {
      OPTS = {career_reqs: {}}; let asked = 0;
      window.api = async (p, b) => p === "/api/options" ? (asked++, was) : real(p, b);
      openPanel({kind: "guides", tab: "careers"});
      ok(/Careers aren't ready yet/.test(q("#dBody").textContent), "not ready");
      await until(() => asked && !/aren't ready/.test(q("#dBody").textContent), "asked again by itself");
    } finally { window.api = real; OPTS = was; await closeAll(); }
    openPanel({kind: "help", page: "storage"});
    (await until(() => q('[data-help-open="storage"]'), "its button")).click();
    await until(() => panel?.kind === "versions" && panel.tab === "storage", "the Storage tab");
    await closeAll();
  });

  await check("417, 421: Undo of a move shows the folder that's there, with Settings still open", async () => {
    const real = window.api, was = {hoods, instances, current, moved: MOVED, curLoc}, h = hoods.find(x => x.id === current), code = h.id.split("~")[1];
    const inst = instances.find(i => i.id === h.instance), next = {...inst, id: 9001, path: "D:\\New"}, id = `9001~${code}`, asked = [];
    try {
      window.api = async (p, b) => {
        if (p === "/api/movedsaves") return {ok: true, moved: {ask: null, apart: [], joined: []}};
        if (p === "/api/hoods") return {...await real(p), hoods: [...was.hoods, {...h, id, instance: 9001}], instances: [...was.instances, next]};
        return real(p.replace(encodeURIComponent(id), encodeURIComponent(h.id)), b);
      };
      MOVED = {ask: null, apart: [], joined: [{id: 5, old: h.instance, from: "C:\\Old", to: "D:\\New", at: 1.79e9, until: 1.8e9, by_itself: true, told: true}]};
      openPanel({kind: "settings", section: "setGames"});
      const b = document.createElement("button"); Object.assign(b.dataset, {moved: "undo", id: "5"}); q("#main").append(b); b.click(); b.remove();
      await until(() => current === id && panel?.kind === "settings", `the new folder's neighbourhood with Settings (${current}, ${panel?.kind})`);
      await until(() => /apart again\. The page now shows .+ in D:\\New/.test(q("#toast").textContent), "(609) and it says so: " + q("#toast").textContent);
      // (608) joined from the new folder's neighbourhood: the same one under the entry that stays, not another folder's
      window.api = async (p, b) => p === "/api/movedsaves" ? {ok: true, moved: {ask: null, apart: [], joined: []}} : real(p, b);
      const y = document.createElement("button"); Object.assign(y.dataset, {moved: "yes", old: String(h.instance), new: "9001"}); q("#main").append(y); y.click(); y.remove();
      await until(() => current === h.id && panel?.kind === "settings", `the same neighbourhood after a join (${current})`);
    } finally { window.api = real; MOVED = was.moved; await closeAll(); await loadHoods(() => was.current); q("#movedNote").hidden = true; document.querySelectorAll("#toast .toast-x").forEach(x => x.click()); }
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

  // (stage 6) a new copy's first minutes
  const listed = async (list, run) => {   // the welcome screen from a made-up list, then everything as it was
    const was = [window.fetch, hoods, instances, current, curLoc, data, stamp];
    const status = list.deep?.running ? {deep: list.deep} : {};
    window.fetch = async (u, o) => /\/api\/(hoods|status)/.test(String(u)) ? new Response(JSON.stringify(String(u).includes("/api/hoods") ? list : status), {status: 200}) : was[0](u, o);
    try { await loadHoods(); await run(); } finally {
      deepWatching = false; welcomeDeep = null;
      [window.fetch, hoods, instances, current, curLoc, data, stamp] = was;
      await loadHoods(); await until(() => data && q("#grid tbody tr"), "the table to come back");
    }
  };
  const none = {hoods: [], stored_only: [], instances: [], progress: {busy: false}, space: null, moved: null, packs: []};
  await check("115: the welcome screen says the PC is still being searched", async () => {
    await listed({...none, deep: {running: true, last: 0}}, () => {
      const t = q("#main .welcome").textContent;
      ok(/Still looking for The Sims 2/.test(t) && !/No Sims 2 game was found/.test(t), t);
      hoods = [{id: "x"}];   // (so the watch on the search ends)
    });
  });
  await check("247: only hidden game folders: says so, and leads to them", async () => {
    await listed({...none, instances: [{id: 1, label: "Mine", path: "C:\\x", hidden: true, available: true}], deep: {running: false, last: 1}}, async () => {
      const t = q("#main .welcome").textContent;
      ok(/hidden from the tracker/.test(t) && !/No Sims 2 game was found/.test(t), t);
      ok(q("#main .welcome [data-act=games]"), "no way to them");
    });
  });
  await check("247: the switcher's Game list comes into view, and Manage game folders opens that page", async () => {
    q("#swBtn, #hoodBtn, [aria-controls=swPanel]").click();
    await until(() => !q("#swPanel").hidden, "the switcher");
    const p = q("#swPanel"); p.style.maxHeight = "160px"; p.scrollTop = 0;
    try {
      q("#locMenu").open = true;
      await until(() => p.scrollTop > 0, "the list to come into view");
      q("#locPanel [data-act=settings]").click();
      await until(() => q("#setGames"), "Settings");
      ok(q(".set-page[data-page=games]").getClientRects().length > 0, "Settings opened on another page");
    } finally { p.style.maxHeight = ""; await closeAll(); }
  });
  await check("stage 10: what's using space lists every part, each with what clears it", async () => {
    const box = document.createElement("div");
    box.innerHTML = spaceHtml({backups: 6e9, kept: 0, kept_extra: 0, safety: 0, orphans: 0, versions: 0, db: 2e7, daily: 1e8, pictures: 4.5e7, studio: 3e7, models: 1e8,
      removed: 5e4, undone: 2e6, aside: 3e8, window: 1e8, working: 3e7, logs: 1e5, other: 900, program: 2e8, previous: 1.3e8, free: 1e11});
    const rows = [...box.querySelectorAll(".row")].map(r => r.querySelector("span").firstChild.textContent);
    for (const t of ["Photos and portraits", "Studio's models", "Things you deleted in Studio", "Copies of made items you undid", "Custom content set aside", "The version before this one"])
      ok(rows.includes(t), t + " isn't there: " + rows);
    ok(!rows.includes("Versions"), "an empty one is listed");
    eq([...box.querySelectorAll("[data-ver-tidy]")].map(b => b.dataset.verTidy), ["removed", "undone"], "the clear buttons");
    ok(!/no Recycle Bin/.test(box.textContent), "said where the drive has one");
    box.innerHTML = spaceHtml({backups: 6e9, kept_extra: 2e6, pictures: 4.5e7, removed: 5e4, undone: 2e6, free: 1e11, bin_room: 0});   // (802)
    eq((box.textContent.match(/no Recycle Bin/g) || []).length, 3, "said on both rows, and under the older backups' button");
    ok(!/30 days|get them back/.test(box.textContent), "nothing goes by itself there");
  });
  await check("stage 10: going back to the version before, and no reminder about the one left", async () => {
    const real = window.api, was = [UPD, updPopped, updLater], sent = [];
    window.api = async (p, b) => p === "/api/update" && b?.action === "back" ? (sent.push(b), {ok: false, waiting: true, message: "Wait for a backup to finish, then change versions."}) : real(p, b);
    try {
      updPopped = true; updLater = false;
      UPD = {...UPD, version: "8.63", latest: "8.63", available: false, portable: true, previous: "8.62", left: null};
      openPanel({kind: "settings"});
      await until(() => q("#updBox"), "Settings");
      renderUpdBox();
      eq(q("[data-upd=back]").textContent, "Go back to version 8.62…", "the button");
      const doing = updAction("back");
      await until(() => q("#ask").open, "the question");
      ok(/closes and opens again as version 8\.62.*a copy of your data is made first.*Faults mended since version 8\.62 will be back/s.test(q("#ask").textContent), q("#ask").textContent);
      q("#askOk").click(); await doing;
      eq(sent.length, 1, "asked once");
      ok(/Wait for a backup/.test(q("#toast").textContent), "why it waits isn't said");
      UPD = {...UPD, version: "8.62", latest: "8.63", available: true, previous: "8.63", left: "8.63"};
      renderUpdBox(); renderUpdBanner();
      eq(q("[data-upd=back]").textContent, "Change to version 8.63…", "the way forward again");
      ok(q("#updNote").hidden && q("#updChip").hidden, "reminded of the version just left");
      UPD = {...UPD, latest: "8.64"};
      renderUpdBanner();
      ok(!q("#updNote").hidden && !q("#updChip").hidden, "a newer one isn't offered");
    } finally { window.api = real; [UPD, updPopped, updLater] = was; if (q("#ask").open) q("#ask").close(); renderUpdBanner(); document.querySelectorAll("#toast .toast").forEach(x => x.remove()); await closeAll(); }
  });
  await check("148: looking for old copies has a Stop, also after the window was closed and opened again", async () => {
    const real = window.api, sent = []; let give, running = false;
    window.api = async (p, b) => {
      if (p.startsWith("/api/progress")) return {progress: {pct: null, text: "Looking for copies: 1,204 folders looked in, 0 found"}};
      if (p !== "/api/oldcopies") return real(p, b);
      sent.push(b.action);
      if (b.action === "status") return {copies: [], running};
      if (b.action === "stop") { running = false; give?.({stopped: true}); return {ok: true}; }
      return new Promise(r => { give = r; });
    };
    try {
      oldCopies();
      await until(() => q("#ask").open && q("#copiesFolder"), "the dialog");
      ok(q("#copiesProg button").hidden, "Stop with nothing to stop");
      q("#copiesFolder").click();
      await until(() => /1,204 folders/.test(q("#copiesProg").textContent), "how far it has got");
      q("#copiesProg button").click();
      await until(() => /Stopped\. Nothing was changed/.test(q("#toast").textContent), "said");
      await until(() => q("#copiesFolder") && !q("#copiesFolder").disabled, "ready again");
      q("#ask").close(); await new Promise(r => setTimeout(r, 60)); running = true;
      oldCopies();
      await until(() => q("#ask").open && q("#copiesProg button") && !q("#copiesProg button").hidden, "Stop again");
      ok(q("#copiesFolder").disabled, "a second search could be started");
      q("#copiesProg button").click();
      await until(() => q("#copiesFolder") && !q("#copiesFolder").disabled, "ready once it stopped");
      eq(sent.filter(x => x === "stop").length, 2, "Stop sent");
    } finally { window.api = real; if (q("#ask").open) q("#ask").close(); document.querySelectorAll("#toast .toast").forEach(x => x.remove()); await closeAll(); }
  });
  await check("235: Start here comes back from Arrange", async () => {
    const was = [store.get("startNew", false), store.get("startDone", false)];
    store.set("startNew", true); store.set("startDone", true);
    try {
      openPanel({kind: "today", arrange: true});
      const b = await until(() => q("#dBody [data-today-show=start]"), "Start here under Hidden");
      b.click(); q("#dBody [data-today-done]").click();
      ok(q("#todayStart"), "it didn't come back");
    } finally { store.set("startNew", was[0]); store.set("startDone", was[1]); await closeAll(); }
  });
  await check("236: a refresh opens what was open again", async () => {
    const s = data.sims.find(x => x.playable && !x.dead);
    openPanel({kind: "sim", guid: s.guid, tab: "notes"});
    dispatchEvent(new Event("pagehide"));
    closePanel(true);
    ok(typeof openKept === "function" && openKept() && panel?.kind === "sim" && panel.guid === s.guid && panel.tab === "notes", "not the same page");
    closePanel(true);
    dispatchEvent(new Event("pagehide"));
    ok(!openKept() && !panel, "with nothing open, nothing opens");
    await closeAll();
  });
  await check("114, 116: the first backups are said with their size, and OneDrive is mentioned once", async () => {
    const was = FIRST, realFetch = window.fetch, sent = [], hid = store.get("syncHidden", false);
    // (only what's pressed is answered here: the page's own background reading still gets the real answers)
    window.fetch = async (u, o) => { if (!String(u).includes("/api/backup-settings")) return realFetch(u, o); sent.push(JSON.parse(o.body)); return new Response(JSON.stringify({ok: true}), {status: 200}); };
    try {
      store.set("syncHidden", false);
      const b = {count: 9, done: 3, failed: 0, bytes: 5.9e9, wait: false}, says = (more, re) => { showFirst({backup: {...b, ...more}, synced: "OneDrive"}); ok(re.test(q("#firstBackup").textContent), q("#firstBackup").textContent); };
      says({wait: true, done: 0}, /9 neighbourhoods have no backup yet\. They're backed up once you close the game, and take up to 5.9 GB/);
      says({}, /Backing up all 9 neighbourhoods for the first time: 3 done\. They take up to 5.9 GB/);
      ok(firstBackupsGoing() && !q("#firstBackup button"), "nothing to press while they're being made");
      says({done: 7, failed: 2}, /7 of 9 neighbourhoods are backed up\. 2 couldn't/);
      says({done: 9, bytes: 2.1e9}, /All 9 neighbourhoods are backed up\. The backups take 2.1 GB/);
      ok(!firstBackupsGoing(), "still going");
      ok(/inside OneDrive/.test(q("#firstSync").textContent), "OneDrive");
      q("#firstSync [data-first=sync]").click();
      ok(q("#firstSync").hidden, "OK didn't put it away");
      q("#firstBackup [data-first=ok]").click();
      await until(() => q("#firstBackup").hidden, "OK");
      eq(sent.filter(x => x.first).map(x => x.first), ["ok"]);
    } finally { window.fetch = realFetch; store.set("syncHidden", hid); FIRST = was; showFirst({backup: null, synced: null}); await closeAll(); }
  });

  await check("2385: two notes changed at once keep both, and one changed elsewhere meanwhile isn't written over", async () => {
    const g = "0000a002", put = body => api(`/api/journal/${encodeURIComponent(current)}`, {subject: g, ...body});
    const at = (id, act) => q(`#dBody [data-note="${id}"] [data-note-act=${act}]`), box = id => q("#edit-" + id);
    let ids = [];
    try {
      await put({text: "Note one"}); await put({text: "Note two"}); await refresh(true);
      openPanel({kind: "sim", guid: g, tab: "notes"}); await until(() => q("#noteText"), "the notes tab");
      ids = notesFor(g).filter(n => /^Note (one|two)$/.test(n.text)).map(n => n.id); const [a, b] = ids;
      at(a, "edit").click(); at(b, "edit").click(); box(a).value = "half typed"; box(b).value = "Note two, changed";
      at(b, "save").click(); await until(() => !box(b), "the second saved");
      eq(box(a)?.value, "half typed", "the other edit is still open");
      await put({id: a, text: "from the phone"}); at(a, "save").click();
      await until(() => [...document.querySelectorAll("#toast .toast")].some(t => /changed somewhere else/.test(t.textContent)), "said");
      eq([box(a)?.value, notesFor(g).find(n => n.id === a).text], ["half typed", "from the phone"], "nothing written, and the edit kept");
      await until(() => !at(a, "save").disabled, "Save again"); at(a, "save").click(); await until(() => !box(a), "saved on the second press");
      ok(![...document.querySelectorAll("#toast .toast")].some(t => /changed somewhere else/.test(t.textContent)), "Not saved goes once it is");
      eq([notesFor(g).find(n => n.id === a).text, panelDirty], ["half typed", false]);
    } finally { for (const id of ids) await put({id, delete: true}); panelDirty = false; await refresh(true); await closeAll(); }
  });

  await check("2390: Help gives a key only as it's set", async () => {
    const was = store.get("keysOn", "off"), said = v => { store.set("keysOn", v); openPanel({kind: "help"}); return q("#dBody").textContent; };
    try {
      ok(/\(key [A-Z]\)/.test(said("on")), "single keys"); ok(/\(Alt\+[A-Z]\)/.test(said("alt")), "with Alt");
      ok(!/\((key |Alt\+)[A-Z]\)/.test(said("off")), "off: none");
    } finally { store.set("keysOn", was); await closeAll(); }
  });

  await check("2392: a household moved by hand in Rotation can be put back with Undo", async () => {
    const real = window.saveOrder, sent = [], r = rot(), own = r.fixed?.length ? r.order || [] : [];
    try {
      window.saveOrder = async (o, said) => { sent.push([o, said]); return true; };
      eq(await rotMoved(1, [2, 1]), true); await until(() => [...document.querySelectorAll("#toast .toast-act")].some(b => b.textContent === "Undo"), "Undo");
      [...document.querySelectorAll("#toast .toast-act")].filter(b => b.textContent === "Undo").at(-1).click();
      eq(sent, [[[2, 1], null], [own, "Order put back"]]);
      window.saveOrder = async () => false; eq(await rotMoved(1, [2, 1]), false, "not saved: no Undo offered");
    } finally { window.saveOrder = real; }
  });
};
