  // ---------------------------------------------------------------- Copy a Sim, and an outfit for each occasion (2 Jan 2027, N2, N3)
  // (N2) a copy of a Sim in the player's game, in the New Sim window to change: the server reads them into a record (server_parts/copy_sim.py)
  // and nothing is kept until Save. hood: their neighbourhood.
  const copyName = x => fullName(x) || "this Sim";
  const COPY_AGES = ["Child", "Teen", "Young Adult", "Adult", "Elder"];
  const copyAble = x => !!x && !x.gone && !x.species && COPY_AGES.includes(x.age);
  async function copyFrom(hood, guid, who = "") {
    const back = S.backTo;
    dialog("Copy a Sim", `<div id="scCopyWait">${progHtml(null, `Copying ${esc(who || "them")}`)}</div>`, null);
    const box = $("#scCopyWait"), here = () => !!box?.isConnected;
    try {
      await face3dReady(here, s => waitText(box, `Reading the game's 3D files${s.progress?.pct == null ? "…" : `: ${s.progress.pct}%`}`));
      const got = await api("/api/studio/copysim", {hood, guid});
      if (!here()) return;   // (closed meanwhile)
      if (got?.error || !got?.spec) throw Object.assign(new Error(got?.error || "the tracker didn't send them"), {body: got});
      newSim(got.spec, {name: who || got.spec.name, lost: got.lost || [], own: !!got.own, plain: !!got.plain});
      S.backTo = back;
    } catch (er) {
      if (!here() || !er.message) return;
      box.innerHTML = `<p class="hint sc-err" role="alert">${esc(couldnt(`copy ${who || "them"}`, er))}</p><div class="sc-tools">${er.body?.final ? "" : `<button type="button" class="btn small" id="scCopyAgain">Try again</button>`}<button type="button" class="btn small" id="scCopyOther">Choose another Sim</button></div>`;
      const again = box.querySelector("#scCopyAgain"), other = box.querySelector("#scCopyOther");   // (2434: none where trying again can't help)
      if (again) again.onclick = () => copyFrom(hood, guid, who);
      other.onclick = () => copySimDialog(hood);
      (again || other).focus();
    }
  }
  let copyTok = 0;
  async function copySimDialog(hood = S.scene.hood) {
    const tok = ++copyTok;
    let d = hoodNow(hood);
    dialog("Copy a Sim", `<div id="scCopyWait">${loadingHtml(`Reading ${esc(hoodLabel(hood))}`)}</div>`, null);
    const wait = $("#scCopyWait"), left = () => tok !== copyTok || !S.open || !wait?.isConnected;   // (closed or changed meanwhile)
    if (!d) {
      try { d = await hoodData(hood); } catch (er) { if (left()) return; toast(couldnt(`open ${hoodLabel(hood)}`, er), true); if (hood === S.scene.hood) return closeDialog(); return copySimDialog(); }
      if (left()) return;
    }
    // (2434) the dead ancestors in the game's own family trees have no body to copy; if the tracker can't say who they are, they're listed and say so
    const none = new Set((await api(`/api/studio/copysim/none.json?hood=${encodeURIComponent(hood)}`).catch(() => null))?.none);
    if (left()) return;
    const all = d.sims.filter(x => copyAble(x) && !none.has(x.guid)).sort((a, b) => (b.playable - a.playable) || (!!a.dead - !!b.dead) || fullName(a).localeCompare(fullName(b)));
    const row = x => `<li><button type="button" class="sc-addrow haspic" data-sc-copy="${x.guid}" data-find="${esc(fullName(x).toLowerCase())}">${facePic(d, hood, x)}<b>${esc(fullName(x))}</b><small>${esc(x.age)}${x.dead ? ", died" : ""}</small></button></li>`;
    const group = (title, list) => list.length ? `<div class="sc-addgrp"><h4>${title}</h4><ul class="sc-addlist">${list.map(row).join("")}</ul></div>` : "";
    dialog("Copy a Sim", `<p class="hint sc-copyhint">Their face, colours, hair and clothes go into a new Sim for you to change. The Sim you copy stays as they are.</p>`
      + hoodPick(hood).replace(`id="scAddHood"`, `id="scCopyHood"`)
      + `<label class="sc-field"><span class="sr">Find</span><input type="search" id="scCopyFind" placeholder="Find a Sim" aria-label="Find a Sim"></label>`
      + `<div class="sc-addbox" id="scCopyList">${group("In your households", all.filter(x => x.playable))}${group("Townies and other Sims", all.filter(x => !x.playable))}<p class="hint" id="scCopyNone" hidden>Nobody here matches.</p></div>`, box => {
      const h = box.querySelector("#scCopyHood"), find = box.querySelector("#scCopyFind");
      if (h) h.onchange = () => copySimDialog(h.value);
      find.oninput = () => {
        const q = find.value.trim().toLowerCase();
        let any = false;
        for (const g of box.querySelectorAll(".sc-addgrp")) {
          let some = false;
          for (const b of g.querySelectorAll("[data-sc-copy]")) { const yes = !q || b.dataset.find.includes(q); b.closest("li").hidden = !yes; some ||= yes; }
          g.hidden = !some; any ||= some;
        }
        box.querySelector("#scCopyNone").hidden = any;
      };
      find.oninput();
      box.querySelector("#scCopyList").onclick = e => {
        const b = e.target.closest("[data-sc-copy]"), x = b && all.find(s => s.guid === b.dataset.scCopy);
        if (x) copyFrom(hood, x.guid, copyName(x));
      };
      requestAnimationFrame(() => find.isConnected && find.focus());
    });
  }
  // from the New Sim window: what's in it is asked about first if it was changed
  async function copyInstead() {
    const back = S.backTo;
    if (!await leavePhoto()) return;
    copySimDialog(); S.backTo = back;
  }
  const listed = l => l.length > 1 ? l.slice(0, -1).join(", ") + " and " + l.at(-1) : l[0] || "";
  // what the window says about a copy, above the faces to start from
  const copySaid = ph => {
    const c = ph.copy;
    return !c ? "" : `<div class="sc-copysaid"><p class="hint"><b>Copied from ${esc(c.name)}.</b> ${esc(c.name.split(" ")[0])} stays as they are.</p>`
      + (c.lost.length ? `<p class="hint">This couldn't be copied: ${esc(listed(c.lost))}. The nearest there is stands in for it where there is one.</p>` : "")
      + (c.plain ? `<p class="hint">The game kept only their grown-up face. At other ages the copy has the same face, where theirs would be a plain one.</p>` : "") + `</div>`;
  };
  // (N2) a face the sliders can't make is kept beside them ("shape"), and the sliders move it from there
  const shapeHint = sp => sp.shape ? `<p class="hint" id="scPhShapeSay">Their face keeps the shape it has in the game, and the sliders change it from there.</p>` : "";

  // ---------------------------------------------------------------- clothes for other than every day (N3)
  // "wears" in the record: {kind: [top or full outfit, bottom or ""]}. ph.occ: the kind shown and chosen now ("" for every day). Their names are
  // asked for with the lists the first time (WARD.lists), as the record has only the clothes' own keys.
  const OCCASIONS = [["formal", "Formal wear", 32], ["pyjamas", "Pyjamas", 16], ["underwear", "Underwear", 64], ["swimwear", "Swimwear", 8], ["athletic", "Athletic wear", 512], ["outerwear", "Outerwear", 4096]];
  const occWord = k => (OCCASIONS.find(o => o[0] === k)?.[1] || "").toLowerCase();
  const occPick = ph => field("Clothes for", `<select id="scPhOcc"><option value="">Every day</option>${OCCASIONS.map(([k, t]) => `<option value="${k}"${k === ph.occ ? " selected" : ""}>${t}${ph.spec.wears?.[k] ? " (chosen)" : ""}</option>`).join("")}</select>`);
  const occHtml = ph => {
    const w = ph.spec.wears?.[ph.occ];
    if (w) setTimeout(() => occNames(ph));   // (once it's in the window, however it came to be drawn)
    return `<div id="scPhClothesBox">${occPick(ph)}<p class="hint" id="scPhOccSay">${w ? "Reading what these are called…" : "The game's choice."}</p>`
      + `<div class="sc-tools"><button type="button" class="btn small" id="scPhWardOpen" title="Any installed clothes, custom content too">Choose ${occWord(ph.occ)}…</button>`
      + (w ? `<button type="button" class="btn small" id="scPhOccOff">Use the game's choice</button>` : "") + `</div></div>`;
  };
  // the clothes chosen for the kind shown, by name (kept in step: a later one shown meanwhile isn't written over)
  async function occNames(ph) {
    const k = ph.occ, w = ph.spec.wears?.[k], at = $("#scPhOccSay");
    if (!w || !at) return;
    let say = "";
    try {
      const age = ph.age || "Adult", sx = ph.spec.sex, under = k === "underwear";
      const [full, top, low] = await Promise.all(["full", "top", "bottom"].map(n => wardItems(age, sx, n, S.scene.hood, under)));
      const name = key => { const x = [...full, ...top, ...low].find(i => i[0] === key); return x ? wearName(x[1]) : ""; };
      const [a, b] = [name(w[0]), name(w[1])];
      const drawn = ph.bodyOcc?.keys?.[0] === w[0] && ph.bodyOcc.outfit || "";   // (some of a copied Sim's are on no list: the game made them for that Sim. Their name comes with the drawing)
      say = a ? `${a}${b ? `, with ${b}` : ""}.` : drawn ? `${wearName(drawn.replace(/^casie_/, ""))}.` : ph.copy ? `As ${ph.copy.name} wears.` : "As chosen before.";
    } catch (er) { console.warn("names of an occasion's clothes:", er); say = "Chosen."; }
    if (at.isConnected && ph.occ === k && ph.spec.wears?.[k] === w) at.textContent = say;
  }
  function occSet(ph, k, w) {
    const all = {...(ph.spec.wears || {})};
    if (w) all[k] = w; else delete all[k];
    if (Object.keys(all).length) ph.spec.wears = all; else delete ph.spec.wears;
    (ph.chose ??= new Set()).add("wears");
  }
  function occWire(ph, set, {redo, view, show, shut, mainBtn}) {
    ph.occDraw = redo;
    set.addEventListener("change", e => {
      if (e.target.id !== "scPhOcc") return;
      ph.occ = e.target.value; shut(); view("body"); redo(); show();
    });
    set.addEventListener("click", e => {
      if (!e.target.closest("#scPhOccOff")) return;
      occSet(ph, ph.occ, null); shut(); redo(); show(); mainBtn();
    });
  }
  // what the clothes panel (moves.js, wardrobePanel) is told when it's for one occasion
  const occWard = (ph, {show, mainBtn}) => !ph.occ ? {} : {
    fixed: ph.occ, wears: () => !!ph.spec?.wears?.[ph.occ], body: () => ph.bodyOcc,
    wear: () => { const w = ph.spec.wears?.[ph.occ]; return w ? {outfit: w[0], oname: "", ...(w[1] ? {bottom: w[1], bname: ""} : {})} : {}; },
    put: async w => { occSet(ph, ph.occ, w?.outfit ? [w.outfit, w.bottom || ""] : null); ph.occDraw(); await show(); mainBtn(); },
  };
  // before and after Put in the game
  const copyGameSay = (ph, g, age) => {
    const sp = ph.spec || {}, out = [];
    if (sp.shape && !g.shapes) out.push("Keeping their own face shape hasn't had its test in the game yet, so they go in with the nearest the sliders make.");
    else if (sp.shape) out.push("In Create-a-Sim their sliders work as usual. Picking one of its ready-made faces there replaces the shape kept from the original.");
    if (sp.wears && !g.outfits) out.push("Clothes for other than every day haven't had their test in the game yet, so the game chooses those.");
    return out.map(t => `<p class="hint">${esc(t)}</p>`).join("");
  };
  const copyDone = got => [(got.off || []).includes("shape") ? "Their face is the nearest the sliders make to the original's." : "",
    (got.off || []).includes("wears") ? "The game chooses their clothes for other than every day." : "",
    got.unwears?.length ? `The ${listed(got.unwears.map(occWord))} you chose ${got.unwears.length > 1 || got.unwears[0] === "pyjamas" ? "aren't" : "isn't"} made for that age, so the game chooses ${got.unwears.length > 1 || got.unwears[0] === "pyjamas" ? "those" : "that"}.` : ""];
