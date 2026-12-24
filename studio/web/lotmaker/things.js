  // ---------------------------------------------------------------- doors, windows and things: choosing and drawing them (split from lotmaker.js in 8.61)
  // A part of lotmaker.js. What's placed, and the rules for placing it, are there still (addThing, thingTiles).
  // The Thing list with a picker beside it (pictures, Find and groups), and the way the next one faces; it sits in the tool's own bar
  // above the plan (optionBar), so choosing Things doesn't push the plan down.
  function thingBar() {
    const one = (L.offer || []).find(r => r.key === L.thingKey), turns = one && asThing(one.kind) === "thing";
    if (L.offerErr) return errP(L.offerErr);
    if (!L.offer) return say("Reading your game's own lots…");
    if (!L.offer.length) return say("None of your game's own lots has things that fit this size of lot.");
    return `<label class="lm-field lm-thing">Thing <select id="lmThing">${thingGroups().map(([n, rows]) =>
      rows.length ? `<optgroup label="${n}">${rows.map(r => `<option value="${esc(r.key)}"${r.key === L.thingKey ? " selected" : ""}>${esc(thingLabel(r))}</option>`).join("")}</optgroup>` : "").join("")}</select></label>${pickBtn("thing")}`
      + `<button type="button" class="btn small" id="lmThingTurn" title="Turn it a quarter (R)"${turns ? "" : " disabled"}>Turn</button>`
      + (turns ? ` <span class="hint" id="lmThingFace" role="status">${one.kind === "stairs" ? stairsFace(one, L.thingDir) : ({steps: GOES_DOWN}[one.kind] || FACES)[L.thingDir] || ""}</span>` : "");
  }
  function loadThings() {   // (resolves once they're read, for whoever asks while they're being read too)
    const want = `${L.kind}/${L.d}/${L.w}`;
    if (L.offerFor !== want) L.offerRun = readThings(want);
    return L.offerRun;
  }
  async function readThings(want) {
    L.offerFor = want; L.offer = null; L.offerErr = "";
    try {
      const r = await api(`/api/studio/lots/things.json?hood=${encodeURIComponent(L.hood)}&kind=${L.kind}&width=${L.d}&depth=${L.w}`);
      if (L.offerFor !== want) return;
      if (r.error) L.offerErr = r.error; else { L.offer = r.things; L.thingsTested = !!r.tested; }
      if (L.offer && !L.offer.some(o => o.key === L.thingKey)) L.thingKey = (L.offer.find(o => o.kind === "door") || L.offer[0])?.key || "";
    } catch (e) { if (L.offerFor === want) L.offerErr = couldnt("read your game's own lots", e); }
    if (L.open && L.start) draw();
  }
  // (plan 267: a colour for each of Buy mode's groups, so a kitchen and a bedroom don't look alike on the plan; the picker shows them too)
  const THING_COLOURS = {Comfort: "#8a6d4a", Surfaces: "#b98a4e", Appliances: "#6f7f8c", Electronics: "#46566e", Plumbing: "#4f97a3", Lighting: "#c9a227",
                         Decorative: "#9a5f7a", Garden: "#3f6b3a", Hobbies: "#7a5aa0", Miscellaneous: "#77706a", "Made by you": "#b0553a"};
  const thingColour = t => THING_COLOURS[(L.offer || []).find(r => r.key === t.key)?.group] || "#8a6d4a";
  // What a picked-up thing, door or window is called, or "" (its name isn't known until the game's lots are read)
  const thingName = s => s?.kind === "thing" || s?.kind === "opening" ? (L.offer || []).find(r => r.key === L.things[s.i]?.key)?.name || "" : "";
  function thingsDraw(g, t) {
    const X = v => t + v * t;
    for (const th of L.things) {
      if (isStairs(th)) { stairsDraw(g, t, th); continue; }
      if (isSteps(th)) { stepsDraw(g, t, th); continue; }
      if (th.level !== L.level) continue;
      const k = kindOf(th);
      if (k === "thing") {
        const on = thingTiles(th), xs = on.map(p => p[0]), ys = on.map(p => p[1]), x0 = Math.min(...xs), y0 = Math.min(...ys);
        const w = Math.max(...xs) - x0 + 1, h = Math.max(...ys) - y0 + 1, [dx, dy] = FRONT[th.dir];   // (its front: a light bar on that side)
        // (8.47: over every tile it takes, in one piece where they make a block)
        for (const [x, y, a, b] of on.length === w * h ? [[x0, y0, w, h]] : on.map(p => [...p, 1, 1])) {
          g.fillStyle = thingColour(th); g.fillRect(X(x) + t * .15, X(y) + t * .15, t * (a - .3), t * (b - .3));
          g.fillStyle = "#f2efe6";
          g.fillRect(X(x) + t * (dx > 0 ? a - .3 : .2), X(y) + t * (dy > 0 ? b - .3 : .2), t * (dx ? .1 : a - .4), t * (dy ? .1 : b - .4));
        }
        continue;
      }
      const [x, y, o] = wallKey(th).split(","), A = [X(+x), X(+y)], B = [X(+x + (o === "h")), X(+y + (o === "v"))];
      g.strokeStyle = k === "door" ? "#b07a3e" : "#8ec3e6"; g.lineWidth = Math.max(2, t / 3);
      g.beginPath(); g.moveTo(A[0] + (B[0] - A[0]) * .15, A[1] + (B[1] - A[1]) * .15); g.lineTo(A[0] + (B[0] - A[0]) * .85, A[1] + (B[1] - A[1]) * .85); g.stroke();
    }
  }
