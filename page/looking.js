/* ================= What you're looking at =================
   (8.38) The side bar's tools start on what's open: a household's lot chosen on the map, a Sim's or household's page,
   a family tree, the Sims chosen in Faces or Babies, or the household another tool is filtered to. Only what the player
   chose counts: a Sim or couple a tool picked by itself (panel.own) isn't carried on to the next one. */
function lookingAt() {
  if (!data) return null;
  const sims = simsByGuid(), alive = g => { const x = sims.get(g) || (data.pets || []).find(p => p.guid === g); return x && !x.dead && !x.gone ? x : null; };
  const some = guids => guids.filter(g => g && alive(g));
  const ofSims = (...gs) => { const guids = some(gs), f = guids.length ? famById(alive(guids[0]).family_id) : null; return guids.length ? {sims: guids, sim: guids[0], fam: f || null, lot: f?.lot ?? null} : null; };
  const ofFam = (id, lot) => { const f = famById(+id), guids = f ? some(f.members) : []; return f && guids.length ? {sims: guids, sim: "", fam: f, lot: lot ?? f.lot ?? null} : null; };
  const onMap = () => {
    if (!mapOpen() || MAP.hood !== current || MAP.sel == null) return null;
    const g = MAP.geo[MAP.area], l = g?.lots.find(x => x.id === MAP.sel);
    for (const h of l ? homesOn(l, curState(), g) : []) { const got = ofFam(h[0], MAP.sel); if (got) return got; }
    return null;
  };
  const inPanel = () => {
    const p = panel;
    if (!p) return null;
    if (p.kind === "sim" || p.kind === "match") return ofSims(p.guid);
    if (p.kind === "family") return ofFam(p.id);
    if ((p.kind === "faces" || p.kind === "baby") && p.a && p.a !== p.own) return ofSims(p.a, p.b);
    const fid = {rels: p.relFam, recent: p.feedFam, pictures: p.fam}[p.kind];
    return fid != null && fid !== "" ? ofFam(fid) : null;
  };
  // (a lot chosen on the map since the window over it was opened is the newer choice)
  return (MAP.newer && onMap()) || inPanel() || onMap() || ($("#treeview").classList.contains("show") && treeFocus ? ofSims(treeFocus) : null);
}
/* The first of them a tool can use, or "" (the tool then chooses for itself). */
const lookSim = can => { const l = lookingAt(), all = simsByGuid(); return l?.sims.find(g => all.get(g) && can(all.get(g))) || ""; };
/* Their household, for a tool that lists one household at a time. */
const lookFam = (can = f => f.household && f.members.length) => { const f = lookingAt()?.fam; return f && can(f) ? f.id : ""; };
/* Two of them for Babies: the Sim and their partner, or the household's couple; else the Sim and nobody yet. */
function lookPair() {
  const l = lookingAt(), all = simsByGuid(), able = new Set(babyAble().map(x => x.guid));
  if (!l) return {};
  const [a, b] = l.sims;
  if (l.sim && b && able.has(a) && able.has(b)) return {a, b};
  for (const g of l.sims) {
    const p = able.has(g) && partnerOf(all.get(g));
    if (p && able.has(p.guid)) return {a: g, b: p.guid};
  }
  return {};
}
/* Someone for Find a partner: the Sim, or a household's only single Sim. With more than one, its list shows them first. */
function lookSingle() {
  const l = lookingAt(), all = simsByGuid();
  if (!l) return {};
  const free = l.sims.filter(g => all.get(g) && canDate(all.get(g)) && !isTaken(all.get(g)));
  return free.length === 1 ? {guid: free[0]} : free.length ? {near: all.get(free[0]).household} : {};
}
/* For Make for the game: them by name, the ones with hair and clothes of their own. */
function lookWorn() {
  const l = lookingAt(), all = simsByGuid();
  const near = (l?.sims || []).map(g => all.get(g)).filter(x => x && !x.species && x.age !== "Baby").slice(0, 12).map(x => ({guid: x.guid, name: x.first || fullName(x)}));
  return near.length ? {near} : {};
}
/* For the Lot maker: their lot, or an empty or community lot chosen on the map (the main area's: the others aren't checked). */
function lookLot() {
  const onMap = mapOpen() && MAP.hood === current && MAP.sel != null && (MAP.newer || !panel);
  const id = onMap ? (MAP.area === "main" ? MAP.sel : null) : (l => l?.lot != null && !l.fam?.area ? l.lot : null)(lookingAt());
  const lot = id != null && (data.lots || []).find(x => x.id === id && !x.area);
  return lot ? {lot: {id, name: lot.name || ""}} : {};
}
/* For Scene: who, what to call them, and their lot when it was chosen on the map. */
function lookScene() {
  const l = lookingAt(), all = simsByGuid();
  if (!l) return {};
  const guids = l.sims.slice(0, 16), one = l.sim && guids.length === 1 && all.get(l.sim);
  const name = one ? one.first || fullName(one) : l.sim && guids.length > 1 ? guids.map(g => all.get(g)?.first).filter(Boolean).join(" and ") : l.fam ? `the ${l.fam.name} household` : "";
  if (!name) return {};
  const lot = !l.sim && mapOpen() && MAP.sel === l.lot && MAP.area === "main" ? l.lot : null;
  return {near: {guids, name, ...(lot != null ? {lot, lotName: (data.lots || []).find(x => x.id === lot)?.name || ""} : {})}};
}
/* The household last played, for a new scene of them outside their home (Today's Since you last played). */
function lookPlayed() {
  const f = famById(rot().log?.[0]?.fam), all = simsByGuid();
  const guids = (f?.members || []).filter(g => { const x = all.get(g); return x && !x.dead && !x.gone; }).slice(0, 16);
  if (!guids.length) return null;
  const lot = f.lot && !f.area ? (data.lots || []).find(x => x.id === f.lot && !x.area) : null;
  return {guids, name: `the ${f.name} household`, now: true, ...(lot ? {lot: lot.id, lotName: lot.name || ""} : {})};
}
