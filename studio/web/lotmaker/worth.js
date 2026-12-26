  // ---------------------------------------------------------------- what things are called and what the lot costs (8.45)
  // A part of lotmaker.js. A thing's name and price are its Buy or Build mode ones; `what` is what it is in plain words ("Bathtub value").
  const plainName = o => o ? o.what || o.name || "" : "";
  const money = n => "§" + n.toLocaleString("en-GB");
  const OTHER_THINGS = "Everything else";   // (719: it holds ashes and roofing pieces too: whatever Buy mode has in no group)
  // The Thing list's groups, [[name, rows]]: stairs, steps, doors and windows, then the rest by Buy mode group.
  function thingGroups() {
    const out = THING_KINDS.slice(0, -1).map(([k, n]) => [n, L.offer.filter(r => r.kind === k)]), rest = new Map();
    for (const r of L.offer.filter(x => x.kind === "thing")) { const g = r.group || OTHER_THINGS; if (!rest.has(g)) rest.set(g, []); rest.get(g).push(r); }
    return [...out, ...[...rest].sort((a, b) => (b[0] === "Made by you") - (a[0] === "Made by you") || (a[0] === OTHER_THINGS) - (b[0] === OTHER_THINGS) || a[0].localeCompare(b[0]))].map(([n, rows]) => [n, [...rows].sort((a, b) => a.name.localeCompare(b.name))]);
  }
  function coverList(rows, now) {   // (your own made walls and floors first, in a group of their own)
    const opts = list => list.map(r => `<option value="${r.guid}"${r.guid === now ? " selected" : ""}>${esc(r.name)}</option>`).join(""), mine = rows.filter(r => r.made);
    return mine.length ? `<optgroup label="Made by you">${opts(mine)}</optgroup><optgroup label="The game's">${opts(rows.filter(r => !r.made))}</optgroup>` : opts(rows);
  }
  const thingLabel = r => r.name + (r.cost ? `, ${money(r.cost)}` : "");
  function worthStale() { L.worthWait = true; const w = $l("#lmWorth"); if (w) w.textContent = worthText(); }   // (721: the plan has changed, and the old figure isn't its)
  const worthText = () => L.worthWait ? "Working it out…" : !L.worth ? L.steep ? "Worked out once nothing's on ground too steep" : "Not worked out" : L.worthTested ? `${money(L.worth.move_in)}${L.worth.things ? `, ${money(L.worth.things)} of it for things` : ""}`
    : `${money(L.worth.land)}, the land alone: the game doesn't charge for what's built here yet`;
