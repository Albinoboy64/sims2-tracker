/* ---------- partner finder ---------- */
const GROWN = ["Young Adult", "Adult", "Elder"];
let matchPrefs = store.get("matchPrefs", {gender: "any", where: "all"});
/* Close family the game wouldn't let them romance, and that a legacy shouldn't marry:
   anyone descended from their grandparents (siblings, aunts, uncles, cousins, nieces…), plus their own line. */
function closeFamily(guid) {
  const sims = simsByGuid();
  const parents = g => sims.get(g)?.tree?.parents || [], kids = g => sims.get(g)?.tree?.children || [];
  const fam = new Set([guid]);
  let gen = [guid];
  for (let i = 0; i < 2; i++) { gen = gen.flatMap(parents).filter(g => !fam.has(g)); gen.forEach(g => fam.add(g)); }
  let front = [...fam];
  for (let i = 0; i < 4; i++) { front = front.flatMap(kids).filter(g => !fam.has(g)); front.forEach(g => fam.add(g)); }
  (sims.get(guid)?.tree?.siblings || []).forEach(g => fam.add(g));
  fam.delete(guid);
  return fam;
}
/* Too closely related for the game: family in a straight line, brothers and sisters, aunts, uncles, nieces, nephews and
   first cousins. Those are the ties the game itself marks as family between two Sims (each pair in seven real
   neighbourhoods, 23 Dec 2026), and its dating list leaves a first cousin out and offers one once removed (Legacy copy, 25 Dec); it marks nothing
   for a second cousin, step-family or in-laws. Great-grandparents are marked in
   some saves and not in others (423), and so is the odd great-aunt: the straight line counts here all the way up, a great-aunt doesn't. */
function tooRelated(a, b) {
  const sims = simsByGuid(), up = x => { const d = new Map([[x.guid, 0]]); let gen = [x.guid];
    for (let i = 1; i <= 6 && gen.length; i++) { gen = gen.flatMap(g => sims.get(g)?.tree?.parents || []).filter(g => !d.has(g)); gen.forEach(g => d.set(g, i)); }
    return d; };
  const ua = up(a), ub = up(b);
  return ua.has(b.guid) || ub.has(a.guid) || (a.tree?.siblings || []).includes(b.guid) || (b.tree?.siblings || []).includes(a.guid)
    || [...ua].some(([g, d]) => d <= 2 && ub.has(g) && ub.get(g) <= 2);
}
/* "Are they related?": what b is to a, from the family tree ("first cousin", "half-brother", "aunt",
   "step-mother", "sister-in-law"...), or "" if the tree shows no tie. Blood ties are found through the nearest
   shared ancestor (up to 6 generations back); then marriage ties (step- and in-law). */
function kinship(a, b) {
  if (!a || !b || a.guid === b.guid) return "";
  const sims = simsByGuid(), T = x => ({parents: [], spouses: [], siblings: [], children: [], ...(x?.tree || {})});
  const up = x => { const d = new Map([[x.guid, 0]]); let gen = [x.guid];
    for (let i = 1; i <= 6 && gen.length; i++) { gen = gen.flatMap(g => T(sims.get(g)).parents).filter(g => !d.has(g)); gen.forEach(g => d.set(g, i)); }
    return d; };
  const ua = up(a), ub = up(b), word = (m, f, n) => gw(b, m, f, n);
  const greats = n => n > 0 ? "great-".repeat(n) : "";
  if (ua.has(b.guid)) { const d = ua.get(b.guid); return d === 1 ? word("father", "mother", "parent") : greats(d - 2) + word("grandfather", "grandmother", "grandparent"); }
  if (ub.has(a.guid)) { const d = ub.get(a.guid); return d === 1 ? word("son", "daughter", "child") : greats(d - 2) + word("grandson", "granddaughter", "grandchild"); }
  let best = null;
  for (const [g, da] of ua) if (da > 0 && ub.has(g) && (!best || da + ub.get(g) < best[0] + best[1])) best = [da, ub.get(g)];
  // brothers and sisters the tree lists without parents in the save
  if (!best && T(a).siblings.includes(b.guid)) best = [1, 1];
  if (best) {
    const [da, db] = best;
    if (da === 1 && db === 1) {
      const pa = T(a).parents, shared = pa.filter(g => T(b).parents.includes(g)).length;
      return (pa.length === 2 && shared === 1 ? "half-" : "") + word("brother", "sister", "sibling");
    }
    if (da === 1) return greats(db - 2) + word("nephew", "niece", "niece or nephew");   // b is a's sibling's descendant
    if (db === 1) return greats(da - 2) + word("uncle", "aunt", "aunt or uncle");
    const n = Math.min(da, db) - 1, removed = Math.abs(da - db);
    const nth = ["", "first", "second", "third", "fourth", "fifth"][n] || n + "th";
    return `${nth} cousin${removed ? ` ${removed === 1 ? "once" : removed === 2 ? "twice" : removed + " times"} removed` : ""}`;
  }
  const ta = T(a), tb = T(b), any = (list, f) => list.some(g => f(T(sims.get(g)), g));
  if (ta.spouses.includes(b.guid)) return word("husband", "wife", "spouse");
  if (any(ta.parents, p => p.spouses.includes(b.guid))) return word("step-father", "step-mother", "step-parent");
  if (any(tb.parents, p => p.spouses.includes(a.guid))) return word("step-son", "step-daughter", "step-child");
  if (any(ta.parents, p => any(tb.parents, (q, qg) => p.spouses.includes(qg)))) return word("step-brother", "step-sister", "step-sibling");
  if (any(ta.spouses, sp => sp.parents.includes(b.guid))) return word("father-in-law", "mother-in-law", "parent-in-law");
  if (any(ta.children, c => c.spouses.includes(b.guid))) return word("son-in-law", "daughter-in-law", "child-in-law");
  const sibsA = relatives(a, sims).siblings.map(x => x.guid);
  if (any(ta.spouses, (sp, g) => sims.get(g) && relatives(sims.get(g), sims).siblings.some(x => x.guid === b.guid))
      || sibsA.some(g => T(sims.get(g)).spouses.includes(b.guid))) return word("brother-in-law", "sister-in-law", "sibling-in-law");
  return "";
}
function kinshipText(a, b) {
  const k = kinship(a, b);
  return k ? `${b.first || fullName(b)} is ${a.first || fullName(a)}'s ${k}` : "";
}
const canDate = s => s && !s.dead && !s.gone && (s.age === "Teen" || GROWN.includes(s.age));
const isTaken = s => s.partner && !/\(Steady\)$/.test(s.partner);
const BADGE_RANK = {Gold: 3, Silver: 2, Bronze: 1};
/* Genes from the save: [the one that shows, the hidden one] for hair, eyes and skin. */
function genesText(s) {
  const g = s.genes || {};
  const part = (k, word) => g[k] ? `${g[k][0]} ${word}${g[k][1] !== g[k][0] ? ` (also carries ${g[k][1].toLowerCase()})` : ""}` : "";
  return [part("hair", "hair"), part("eyes", "eyes"), g.skin ? `${g.skin[0]} skin` : ""].filter(Boolean).join(" · ");
}
/* What we can tell about a Sim that a turn-on looks at. Hair is the natural (genetic) colour. */
const SKILL_TURN = {"Logical": "logic", "Charismatic": "charisma", "Mechanical": "mechanical", "Creative": "creativity",
                    "Athletic": "body", "Great Cook": "cooking", "Good at Cleaning": "cleaning"};
const HAIR_TURN = {"Black Hair": "Black", "Brown Hair": "Brown", "Blonde Hair": "Blond", "Red Hair": "Red", "Grey Hair": "Grey"};
function turnHits(list, o) {
  const out = [];
  for (const t of list || []) {
    const hair = o.age === "Elder" ? "Grey" : o.genes?.hair?.[0];   // elders' hair turns grey
    if (HAIR_TURN[t] && hair === HAIR_TURN[t]) out.push(`${t.toLowerCase().replace(" hair", "")} hair`);
    else if (t === "Unemployed" && !o.career && GROWN.includes(o.age)) out.push("no job");
    else if (SKILL_TURN[t] && skillPts(o.skills?.[SKILL_TURN[t]]) >= 5) out.push(`${SKILL_TURN[t] === "body" ? "body" : SKILL_TURN[t]} ${skillPts(o.skills[SKILL_TURN[t]])}`);
  }
  return out;
}
/* ---- The game's genetics, exactly: a line-for-line port of ts2gen/genetics.py (which follows Sims2EP9.exe's own
   code; the page checks compare the two). Each parent passes one of their two genes (50/50). Hair and eyes: the
   colour with the LOWER "genetic" value in the game's catalog shows; equal values, or a colour the catalog hasn't
   got, are a coin toss; a catalog colour with genetic 0 (grey hair, most custom colours) beats everything. Skin:
   the tone shown is any catalog skin tone between the tones picked from the parents' SHOWN skin genes. Face parts:
   50/50 each, but 67% from parent 2 when only parent 2's DNA lists that part as dominant. Parent 1 is the Sim who
   carries the baby. The game's dice can't be read from a save, so these are exact chances, not one baby. ---- */
const GEN_HALF = 0.5, GEN_67 = Math.ceil(67 * 2 ** 32 / 100) / 2 ** 32;   // rand(100) <= 66 with the game's dice
const GEN_REGIONS = ["nose", "brow", "mouth", "eyes", "jaw", "ears"], GEN_FOLLOWS = {eyes: "cheekbones", mouth: "cheek"};
const GEN_CATALOG = {   // the base game's own values (the tracker reads the install's and custom content's when it can)
  hair: [["00000001-0000-0000-0000-000000000000", "Black", 1], ["00000002-0000-0000-0000-000000000000", "Brown", 1],
         ["00000003-0000-0000-0000-000000000000", "Blond", 2], ["00000004-0000-0000-0000-000000000000", "Red", 2],
         ["00000005-0000-0000-0000-000000000000", "Grey", 0], ["00000006-0000-0000-0000-000000000000", "Other", 0]],
  eye: [["32dee745-b6ce-419f-9e86-ae93802d2682", "Dark Brown", 1], ["2d6839c5-0b7c-48a1-9c55-4bd9cc873b0f", "Dark Blue", 1],
        ["12d4f3e1-fdbe-4fe7-ace3-46dd9ff52b51", "Alien", 1], ["0758508c-7111-40f9-b33b-706464626ac9", "Grey", 2],
        ["51c4a750-c9f4-4cfe-801c-898efc360cb7", "Green", 2], ["e43f3360-3a08-4755-8b83-a0d37a6c424b", "Light Blue", 2]],
  skin: [["00000001-0000-0000-0000-000000000000", "Light", 0.1], ["00000002-0000-0000-0000-000000000000", "Medium", 0.3],
         ["00000003-0000-0000-0000-000000000000", "Medium-Dark", 0.6], ["00000004-0000-0000-0000-000000000000", "Dark", 0.9]]};
function genCatalog() {
  const c = typeof data !== "undefined" && data?.genetics_catalog;
  if (c && Array.isArray(c.hair) && Array.isArray(c.eye) && Array.isArray(c.skin)) return c;
  const out = {};
  for (const [k, list] of Object.entries(GEN_CATALOG)) out[k] = list.map(([id, name, genetic]) => ({id, name, genetic, type: 3}));
  return out;
}
/* A GUID as the game compares them (no braces or dashes, lower case), or null (matches nothing). */
function genKey(s) {
  if (typeof s !== "string") return null;
  const h = s.trim().replace(/^[{}]+|[{}]+$/g, "").replace(/-/g, "").toLowerCase();
  return /^[0-9a-f]{32}$/.test(h) ? h : null;
}
const genLower = s => String(s).replace(/[A-Z]/g, c => c.toLowerCase());   // the C library's: A-Z only
const genFind = (hay, needle) => genLower(hay).indexOf(genLower(needle));
const genItems = list => list.map(it => ({id: it.id, name: it.name, g: Math.fround(Number(it.genetic) || 0), type: it.type ?? 3}));
function genFindTwo(items, a, b, tf) {   // the game's "search until both are found"
  const ka = genKey(a), kb = genKey(b);
  let ma = null, mb = null;
  for (const it of items) {
    if (ma && mb) break;
    if (tf != null && it.type !== tf) continue;
    const k = genKey(it.id);
    if (k !== null && k === ka) ma = it;
    if (k !== null && k === kb) mb = it;
  }
  return [ma, mb];
}
const genPicks = pair => [[pair[0], GEN_HALF], [pair[1], 1 - GEN_HALF]];
const genAdd = (o, k, p) => { if (p) o[k] = (o[k] || 0) + p; };
function genCompare(items, a, b, tf) {
  const [ia, ib] = genFindTwo(items, a, b, tf);
  let na = 0, nb = 0;
  if (ia && ib) { na = -ia.g; nb = -ib.g; }
  if (na <= nb) return nb <= na ? [[[a, b], GEN_HALF], [[b, a], 1 - GEN_HALF]] : [[[b, a], 1]];
  return [[[a, b], 1]];
}
/* Hair (gene 1) or eyes (gene 3, catalog subtype 3): {JSON [shown, carried]: chance}. */
function genGeneOdds(pair1, pair2, list, tf = null) {
  const items = genItems(list), out = {};
  for (const [a, pa] of genPicks(pair1)) for (const [b, pb] of genPicks(pair2))
    for (const [pair, pc] of genCompare(items, a, b, tf)) genAdd(out, JSON.stringify(pair), pa * pb * pc);
  return out;
}
/* Skin: {JSON [shown tone (or null: the game leaves it as it was), [skin range gene from parent 1, from parent 2]]: chance}. */
function genSkinOdds(range1, range2, shown1, shown2, list) {
  const r1 = range1 ? [...range1] : ["", ""], r2 = range2 ? [...range2] : ["", ""];
  const s1 = (shown1 ? [...shown1] : ["", ""]).map((x, i) => x || r1[i]), s2 = (shown2 ? [...shown2] : ["", ""]).map((x, i) => x || r2[i]);
  const items = genItems(list), out = {}, key = (s, p) => JSON.stringify([s, p]);
  for (const [a, pa] of genPicks(r1)) for (const [b, pb] of genPicks(r2))
    for (const [t1, q1] of genPicks(s1)) for (const [t2, q2] of genPicks(s2)) {
      const p = pa * pb * q1 * q2, [i1, i2] = genFindTwo(items, t1, t2);
      if (!i1 || !i2) { genAdd(out, key(null, [a, b]), p * GEN_HALF); genAdd(out, key(null, [b, a]), p * (1 - GEN_HALF)); continue; }
      if (i1.g === 0 || i2.g === 0) {   // a "pure" custom skin (genetic 0)
        const pure1 = genLower(s1[0]) === genLower(s1[1]) && i1.g === 0, pure2 = genLower(s2[0]) === genLower(s2[1]) && i2.g === 0;
        if (pure1 === pure2) { genAdd(out, key(a, [a, b]), p * GEN_HALF); genAdd(out, key(b, [b, a]), p * (1 - GEN_HALF)); }
        else { const pair = pure1 ? [a, b] : [b, a]; genAdd(out, key(pair[0], pair), p); }
        continue;
      }
      const lo = Math.min(i1.g, i2.g), hi = Math.max(i1.g, i2.g), cands = items.filter(it => lo <= it.g && it.g <= hi).map(it => it.id);
      if (!cands.length) { genAdd(out, key(null, ["", ""]), p); continue; }
      for (const c of cands) genAdd(out, key(c, [a, b]), p / cands.length);
    }
  return out;
}
/* Face parts: {region: {parent1, parent2, dominant}} (dominant: the chance the baby's own DNA lists it; null for the
   two parts that just follow another). */
function genRegionOdds(regions1, regions2, useDominance = true) {
  const out = {};
  for (const reg of GEN_REGIONS) {
    const d1 = genFind(regions1 || "", reg) >= 0, d2 = genFind(regions2 || "", reg) >= 0;
    let p1, dom;
    if (!useDominance || d1 || !d2) { p1 = GEN_HALF; dom = p1 * d1 + (1 - p1) * d2; }
    else { p1 = 1 - GEN_67; dom = GEN_67; }   // only parent 2 has it: 67% from parent 2
    out[reg] = {parent1: p1, parent2: 1 - p1, dominant: dom};
    if (GEN_FOLLOWS[reg]) out[GEN_FOLLOWS[reg]] = {parent1: p1, parent2: 1 - p1, dominant: null};
  }
  return out;
}
/* ---- The Baby planner's use of it ---- */
let babyCarrier = {};   // two men: who's carrying (an alien pregnancy), per couple
const f3dFb = {};       // First-Born mode, per couple (sorted guids): the eldest child the 3D children copy, or none
/* The two Sims the game makes a couple's baby from. Parent 1 carries the baby (the woman; with two men, the one
   abducted). If exactly one of them passes on no genes (the game's Unsavory Charlatans), the other is used twice
   and the baby is always the opposite sex to them. */
function babyParents(a, b) {
  let p1 = a, p2 = b;
  if (a.gender !== "Female" && b.gender === "Female") [p1, p2] = [b, a];
  else if (a.gender === "Male" && b.gender === "Male" && babyCarrier[[a.guid, b.guid].sort().join()] === b.guid) [p1, p2] = [b, a];
  let s1 = p1, s2 = p2, single = null;
  if (!p1.no_genes && p2.no_genes) { s2 = p1; single = {from: p1, gone: p2}; }
  else if (p1.no_genes && !p2.no_genes) { s1 = p2; single = {from: p2, gone: p1}; }
  return {p1, p2, s1, s2, single};
}
const genRaw = (s, k) => { const v = s?.genes?.raw?.[k]; return Array.isArray(v) && v.length === 2 ? v : null; };
/* Every exact chance for a couple: {p1, p2, s1, s2, single, hair, eyes, skin, regions} (null where genes are missing). */
function babyChances(a, b) {
  const who = babyParents(a, b), cat = genCatalog(), {s1, s2} = who;
  const both = k => genRaw(s1, k) && genRaw(s2, k);
  return {...who, cat,
    hair: both("1") ? genGeneOdds(genRaw(s1, "1"), genRaw(s2, "1"), cat.hair) : null,
    eyes: both("3") ? genGeneOdds(genRaw(s1, "3"), genRaw(s2, "3"), cat.eye, 3) : null,
    skin: (genRaw(s1, "6") || genRaw(s1, "2")) && (genRaw(s2, "6") || genRaw(s2, "2"))
      ? genSkinOdds(genRaw(s1, "2"), genRaw(s2, "2"), genRaw(s1, "6"), genRaw(s2, "6"), cat.skin) : null,
    regions: genRegionOdds(genRaw(s1, "5")?.[0] || "", genRaw(s2, "5")?.[0] || "")};
}
/* A colour's name from the catalog ("Custom" for one it hasn't got). */
function genName(cat, kind, id) {
  if (!id) return "None";
  const k = genKey(id), it = (cat[kind] || []).find(x => genKey(x.id) === k);
  return it ? (it.custom ? `Custom (${it.name || "?"})` : it.name) : "Custom";
}
const genPct = p => { const n = p * 100; return Math.abs(n - Math.round(n)) < 0.05 ? Math.round(n) : Math.round(n * 10) / 10; };
/* [[colour, percent]] of what shows, most likely first (skin: light to dark). */
function babyShown(ch, key) {
  const odds = ch[key];
  if (!odds) return [];
  const kind = {hair: "hair", eyes: "eye", skin: "skin"}[key], tally = new Map();
  for (const [k, p] of Object.entries(odds)) {
    const shown = JSON.parse(k)[0], name = shown === null ? "As before (custom skin)" : genName(ch.cat, kind, shown);
    tally.set(name, (tally.get(name) || 0) + p);
  }
  const list = [...tally].map(([c, p]) => [c, genPct(p)]);
  if (key === "skin") {
    const order = n => (ch.cat.skin.find(x => x.name === n)?.genetic ?? 9);
    return list.sort((x, y) => order(x[0]) - order(y[0]));
  }
  return list.sort((x, y) => y[1] - x[1] || x[0].localeCompare(y[0]));
}
/* Chances as a list of [colour, percent], for the Baby planner's bars (rank: no longer used). */
function odds(a, b, key, rank) { return babyShown(babyChances(a, b), key); }
function skinOdds(a, b) { return babyShown(babyChances(a, b), "skin"); }
/* Plain text: "hair black 50%, brown 50% · eyes grey 100% · skin medium" (or "" if genes are missing). (8.35) Hair and
   eye colours are lower case like the skin's, as they're words in a sentence here. */
function babyLine(a, b) {
  const ch = babyChances(a, b), fmt = list => list.map(([c, n]) => `${c.toLowerCase()} ${n}%`).join(", ");
  const hair = babyShown(ch, "hair"), eyes = babyShown(ch, "eyes"), skin = babyShown(ch, "skin");
  if (!hair.length && !eyes.length) return "";
  return [hair.length ? `hair ${fmt(hair)}` : "", eyes.length ? `eyes ${fmt(eyes)}` : "",
    skin.length ? `skin ${skin.length === 1 ? skin[0][0].toLowerCase() : skin.map(([t, n]) => `${t.toLowerCase()} ${n}%`).join(", ")}` : ""].filter(Boolean).join(" · ");
}
/* The Sim's spouse, fiancé(e) or steady partner (alive), from the relationship flags. */
function partnerOf(s) {
  return cached("partners", () => {
    const sims = simsByGuid(), best = new Map();
    for (const r of data.rels || []) {
      const o = sims.get(r[1]);
      if (!o || o.dead || o.gone) continue;
      const k = r[4] & REL.married ? 3 : r[4] & REL.engaged ? 2 : r[4] & REL.steady ? 1 : 0;
      if (k && k > (best.get(r[0])?.[0] || 0)) best.set(r[0], [k, o]);
    }
    return best;
  }).get(s.guid)?.[1] || null;
}
/* Where a Sim lives, as a small coloured tag: a household on a lot, the Family Bin, or a townie. */
function whereKind(x) { return !x.playable ? "town" : x.family_bin ? "bin" : "hh"; }
function whereText(x) {
  const k = whereKind(x);
  return k === "hh" ? `${x.household} household` : k === "bin" ? `${x.household} household · Family Bin` : (x.group || "Townie");
}
function whereTag(x) {
  const k = whereKind(x);
  const tip = {hh: "Lives in one of your households, on a lot", bin: "In a household waiting in the Family Bin", town: "A townie or other Sim who isn't in one of your households"}[k];
  return `<span class="where ${k}" title="${tip}">${esc(whereText(x))}</span>`;
}
const COLOR_SWATCH = {Black: "#1b1b1b", Brown: "#6b4226", Blond: "#e2c36b", Red: "#c4502b", Grey: "#a5a5a5",
  "Dark Brown": "#5a3a1e", "Dark Blue": "#1f4fa3", "Light Blue": "#7fb6e6", Green: "#3f9b4a", Alien: "#2f2f2f",
  Light: "#f1d0b4", Medium: "#d6a47c", "Medium-Dark": "#a46c48", Dark: "#6a432d"};
/* The gene pairs a child could get: what shows and what it carries hidden (for later generations), skin included. */
function carriesHtml(a, b) {
  const ch = babyChances(a, b);
  const row = (key, kind, word) => {
    if (!ch[key]) return "";
    const tally = {};
    for (const [k, p] of Object.entries(ch[key])) {
      const [sh, hid] = JSON.parse(k), s = genName(ch.cat, kind, sh), h = genName(ch.cat, kind, hid);
      const label = s === h ? `${s} only` : `${s}, carries ${h.toLowerCase()}`;
      tally[label] = (tally[label] || 0) + p;
    }
    return `<li><b>${word}:</b> ${Object.entries(tally).sort((p, q) => q[1] - p[1] || p[0].localeCompare(q[0])).map(([l, n]) => `${esc(l)} ${genPct(n)}%`).join(" · ")}</li>`;
  };
  let skin = "";
  if (ch.skin) {   // the two "skin range" genes the baby keeps, one from each parent: they decide its own children's tones
    const tally = {};
    for (const [k, p] of Object.entries(ch.skin)) {
      const pair = JSON.parse(k)[1].map(x => genName(ch.cat, "skin", x)).sort();
      const label = pair[0] === pair[1] ? `${pair[0]} only` : `${pair[0]} and ${pair[1].toLowerCase()}`;
      tally[label] = (tally[label] || 0) + p;
    }
    skin = `<li><b>Skin genes:</b> ${Object.entries(tally).sort((p, q) => q[1] - p[1]).map(([l, n]) => `${esc(l)} ${genPct(n)}%`).join(" · ")}</li>`;
  }
  const rows = row("hair", "hair", "Hair") + row("eyes", "eye", "Eyes") + skin;
  return rows ? `<p class="hint" style="margin-top:0">A child shows one colour but can carry another, which may show up in their own children. Their skin genes decide which tones their own children can have.</p><ul class="babies">${rows}</ul>` : "";
}
/* Face parts: which parent each comes from, the game's way, and the dominant parts. */
function facePartsHtml(a, b) {
  const ch = babyChances(a, b), {p1, p2, s1, s2, single} = ch;
  const dom = s => (s?.genes?.dominant || []).filter(r => GEN_REGIONS.includes(r));
  const label = {nose: "Nose", brow: "Brow", mouth: "Mouth (and cheeks)", eyes: "Eyes (and cheekbones)", jaw: "Jaw", ears: "Ears"};
  if (single) return `<p class="hint" style="margin:0">Every face part comes from ${esc(single.from.first)}: ${esc(single.gone.first)} passes on no genes.</p>`;
  const rows = GEN_REGIONS.map(r => {
    const o = ch.regions[r], biased = o.parent2 > 0.6;
    const parts = biased ? `${esc(s2.first)} <b>${genPct(o.parent2)}%</b> <span class="hint">(${gw(s2, "his", "her", "their")} ${r} is dominant)</span> · ${esc(s1.first)} ${genPct(o.parent1)}%`
      : `${esc(s1.first)} ${genPct(o.parent1)}% · ${esc(s2.first)} ${genPct(o.parent2)}%`;
    return `<li><b>${label[r]}:</b> ${parts}${o.dominant ? ` <span class="hint">· dominant in the baby ${genPct(o.dominant)}%</span>` : ""}</li>`;
  }).join("");
  const domLine = s => `${esc(s.first)}: ${dom(s).length ? esc(dom(s).join(", ")) : "none"}`;
  return `<p class="hint" style="margin-top:0">The game takes each face part whole from one parent. It's 50/50, except that a part only ${esc(s2.first)}'s DNA lists as dominant comes from ${gw(s2, "him", "her", "them")} 67% of the time (the game favours only the parent who didn't carry the baby). The baby's own dominant parts are the ones it got from a parent who had them dominant.</p>`
    + `<ul class="babies">${rows}</ul><p class="hint" style="margin:0">Dominant face parts: ${domLine(s1)} · ${domLine(s2)}</p>`;
}
/* Can these two have a baby by the game's rules, children they already have, their relationship and household room. */
function babyCan(a, b) {
  const female = [a, b].find(x => x.gender === "Female"), male = [a, b].find(x => x.gender === "Male");
  if (tooRelated(a, b)) return {k: "no", short: "Close relatives", text: "No: they're close relatives, and the game doesn't allow romance between them."};   // (517) before their ages: growing up won't change it
  if ([a, b].some(x => ["Baby", "Toddler", "Child"].includes(x.age))) return {k: "no", short: "Too young for a baby", text: "Not yet: they're too young."};
  if ([a, b].some(x => x.age === "Teen")) return {k: "no", short: "Too young for a baby", text: "Not yet: teens can't try for a baby."};
  if ([a, b].some(x => x.age === "Young Adult")) return {k: "no", short: "Not while at university", text: "Not yet: young adults at university can't try for a baby. They can once they're adults."};
  if (!female || !male) return {k: "no", short: "Can adopt, not try for a baby", text: "Two women or two men can't try for a baby in the game, but they can adopt (call the adoption service)."};
  if (female.age === "Elder") return {k: "no", short: "Too old for a baby", text: `No: ${esc(female.first)} is an elder, and elder women can't have babies.`};
  return {k: "yes", short: "Can try for a baby", text: `Yes: ${esc(female.first)} could have a baby with ${esc(male.first)} (“Try for Baby”).`};
}
/* (424) The save's list has only ties that stand out, so a pair missing from it may well have met. */
const acquainted = (a, b) => !!(relOf(a.guid, b.guid) || relOf(b.guid, a.guid)) || (a.family_id != null && a.family_id === b.family_id);
/* One line of the facts that matter most, shown under the parents; the full list is in "Good to know". */
function babyStatusHtml(a, b) {
  const sims = simsByGuid(), can = babyCan(a, b), chips = [`<span class="bchip ${can.k}"><span aria-hidden="true">${can.k === "yes" ? "✓" : "✗"}</span> ${esc(can.short)}</span>`];
  const r = relOf(a.guid, b.guid), back = relOf(b.guid, a.guid), tags = r || back ? relTags(r, back, a, b) : [];
  const near = tags[0] || (acquainted(a, b) ? "Know each other" : tooRelated(a, b) ? "" : "Not close");   // (617: "Not close" beside "Close relatives")
  if (near) chips.push(`<span class="bchip">${near}</span>`);
  const kids = (a.tree?.children || []).filter(g => (b.tree?.children || []).includes(g)).length;
  if (kids) chips.push(`<span class="bchip">${kids} child${kids > 1 ? "ren" : ""} together</span>`);
  for (const x of [a, b].filter(x => x.playable && x.family_id != null)) {
    const f = famById(x.family_id);
    if (!f || chips.some(c => c.includes(`data-fam="${x.family_id}"`))) continue;
    const n = f.members.map(g => sims.get(g)).filter(m => m && !m.dead && !m.gone).length + petsOf(f).length;   // (109: pets count, as below)
    chips.push(`<span class="bchip${n >= 8 ? " no" : ""}" data-fam="${x.family_id}">${esc(f.name)}: ${n >= 8 ? "full" : `room for ${8 - n}`}</span>`);
  }
  return `<div class="baby-status">${chips.join("")}</div>`;
}
/* Personality suggestion for a newborn. The game gives babies random personality points: it doesn't inherit them.
   Players who want inheritance set it by hand (SimPE and similar tools), often with Mod The Sims' "Personality
   Inheritance Generator": its Range mode picks each trait between the parents' scores (widened by 1), Fixed mode
   uses their average, and the total is kept between 25 and 35 points. This shows both, from each parent's
   genetic personality (the one the game stores for passing on) where the save has it. Only a suggestion: the
   tracker never changes a save. */
const persOf = s => [s.born_personality, s.personality].find(p => p && Object.values(p).some(Boolean)) || null;
function persRange(a, b) {
  const pa = persOf(a), pb = persOf(b);
  if (!pa || !pb) return null;
  return TRAITS.map(([k, hi, lo]) => {
    const x = pa[k] ?? 0, y = pb[k] ?? 0;
    return {k, hi, lo, min: Math.max(0, Math.min(x, y) - 1), max: Math.min(10, Math.max(x, y) + 1), avg: Math.round((x + y) / 2)};
  });
}
function persSuggestHtml(a, b) {
  const r = persRange(a, b);
  if (!r) return `<p class="hint" style="margin:0">The save doesn't hold a personality for both parents.</p>`;
  return `<p class="hint" style="margin-top:0">The game gives each baby a random personality: it isn't inherited. If you like to set an inherited one yourself (with SimPE or a similar tool), here's what the parents suggest.</p>`
    + `<table class="pers-sug"><thead><tr><th>Trait</th><th>${esc(a.first)}</th><th>${esc(b.first)}</th><th>Range</th><th>Average</th></tr></thead><tbody>`
    + r.map(t => `<tr><td>${t.hi} / ${t.lo}</td><td>${persOf(a)[t.k] ?? 0}</td><td>${persOf(b)[t.k] ?? 0}</td><td>${t.min}–${t.max}</td><td>${t.avg}</td></tr>`).join("")
    + `</tbody></table><p><button class="btn small" id="persRoll" type="button">Roll one within the range</button></p><div id="persRolled" role="status" aria-live="polite"></div>`
    + `<p class="hint">Range and Average work like the Range and Fixed modes of Mod The Sims' Personality Inheritance Generator; a roll keeps the total between 25 and 35 points, as it does.</p>`;
}
function persRollHtml(a, b) {
  const r = persRange(a, b);
  let pick = null;
  for (let i = 0; i < 500 && !pick; i++) {
    const v = r.map(t => t.min + Math.floor(Math.random() * (t.max - t.min + 1))), sum = v.reduce((x, y) => x + y, 0);
    if (sum >= 25 && sum <= 35) pick = v;
  }
  if (!pick) return `<p class="hint">These parents' ranges can't make 25 to 35 points in total. Use the averages instead.</p>`;
  return `<p>${r.map((t, i) => `${t.hi} <b>${pick[i]}</b>`).join(" · ")} <span class="hint">(${pick.reduce((x, y) => x + y, 0)} points)</span></p>`;
}
function babyFactsHtml(a, b) {
  const sims = simsByGuid(), facts = [];
  facts.push(`<li><b>Can they have a baby?</b> ${babyCan(a, b).text}</li>`);
  const r = relOf(a.guid, b.guid), back = relOf(b.guid, a.guid);
  const tags = r || back ? relTags(r, back, a, b) : [];
  const kin = kinship(a, b);
  facts.push(`<li><b>Related?</b> ${kin ? `Yes: ${esc(kinshipText(a, b))}.` : "Not that the family tree shows."}</li>`);
  facts.push(`<li><b>Together:</b> ${tags.length ? tags.join(" · ") : acquainted(a, b) ? "they know each other" : "nothing between them that stands out yet"}${r ? ` (Daily ${esc(r[2])}, Lifetime ${esc(r[3])})` : ""}</li>`);
  const kids = (a.tree?.children || []).filter(g => (b.tree?.children || []).includes(g)).map(g => sims.get(g)).filter(Boolean);
  if (kids.length) facts.push(`<li><b>Children together:</b> ${kids.map(k => `<button class="simlink" data-open-sim="${k.guid}">${esc(k.first)}</button>${k.genes?.hair ? ` <span class="hint">(${esc(k.genes.hair[0].toLowerCase())} hair, ${esc((k.genes.eyes?.[0] || "?").toLowerCase())} eyes)</span>` : ""}`).join(", ")}</li>`);
  for (const x of [a, b].filter(x => x.playable && x.family_id != null)) {
    if (facts.some(f => f.includes(`data-fam-room="${x.family_id}"`))) continue;
    const f = famById(x.family_id);
    if (!f) continue;
    const pets = petsOf(f).length, n = f.members.map(g => sims.get(g)).filter(m => m && !m.dead && !m.gone).length + pets;
    facts.push(`<li data-fam-room="${x.family_id}"><b>Room in the ${esc(f.name)} household:</b> ${n} of 8${pets ? ` (${pets} pet${pets > 1 ? "s" : ""} count too)` : " Sims"}${n >= 8 ? ". It's full, so a baby or adoption isn't possible until someone moves out" : `, with room for ${8 - n} more`}</li>`);
  }
  // the game's own birth rules (decoded from its program; see docs/TECHNICAL.md)
  const mum = [a, b].find(x => x.gender === "Female");
  const fam = mum && mum.family_id != null ? famById(mum.family_id) : null;
  const size = fam?.household ? fam.members.map(g => sims.get(g)).filter(m => m && !m.dead && !m.gone).length : null;   // (pets aren't in the Sims list)
  const ch = babyChances(a, b);
  for (const x of [a, b].filter(x => x.expecting)) {
    const dad = x.expecting_by && simsByGuid().get(x.expecting_by);
    facts.push(`<li><b>Already expecting:</b> ${esc(x.first)} is expecting ${esc(x.expecting)}${dad && fullName(dad).trim() ? ` by ${esc(dad.first || fullName(dad).trim())}` : ""} (in your last save). The game has already decided how many; the genes are rolled at the birth.</li>`);
  }
  facts.push(`<li><b>Twins:</b> 11% (the game's own figure)${size != null && size > 6 ? `, <b>but not now</b>: the ${esc(fam.name)} household already has ${size} Sims, and the game only allows twins in a household of 6 or fewer` : ", as long as the mother's household has 6 Sims or fewer"}. A Family Sim with the game's "more twins" perk gets a 50% chance. Never triplets. Twins aren't identical: each gets their own genes.</li>`);
  facts.push(`<li><b>Boy or girl:</b> ${ch.single ? `always a ${ch.single.from.gender === "Female" ? "boy" : "girl"} (the opposite of ${esc(ch.single.from.first)}, who the baby is made from)` : "50/50, decided at the birth, separately from the genes"}.</li>`);
  facts.push(`<li><b>Personality:</b> random at birth: the game doesn't pass personality down.</li>`);
  facts.push(`<li><b>As a baby:</b> every newborn in the game has the same baby face; babies differ only in skin, eyes and (hidden under the cap) hair colour. The face parts show from toddler on.</li>`);
  return `<ul class="babies">${facts.join("")}</ul>`
    + `<p class="hint" style="margin:0">Tip: eating cheesecake once pregnant is widely reported to give twins (Open for Business).</p>`;
}
/* ---- First-Born Syndrome: is a fix installed in the game? (gamemods.py: it only lists the game's program folder)
   Without a fix the game restarts its genetics dice at every load, so the first baby born in each play session
   repeats the couple's first child. Read once per neighbourhood; "Check again" reads it afresh. */
const fbState = {};
const FB_NAME = {extender: "TS2 Extender", rpc: "Sims2RPC"};
function fbEldest(A, B) {   // the couple's eldest child together: the one the next first baby probably copies
  const sims = simsByGuid(), bs = new Set(B.tree?.children || []);
  return (A.tree?.children || []).filter(g => bs.has(g)).map(g => sims.get(g)).filter(k => k && k.genes?.raw)
    .sort((x, y) => AGE_ORDER_JS.indexOf(y.age) - AGE_ORDER_JS.indexOf(x.age) || (x.age_days_left ?? 99) - (y.age_days_left ?? 99))[0] || null;
}
function fbLinks(st) {
  const a = (url, t) => `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(t)}</a> <small class="hint">(${esc(url)})</small>`;
  if (st.blocked) return `<b>Fix:</b> install ${a(st.links.rpc, "Sims2RPC")} (it only works when you start the game with Sims2RPC.exe).`;
  return `<b>Fix:</b> install ${a(st.links.extender, "TS2 Extender")}${st.warn ? " (not tried with this copy yet)" : ""}, or ${a(st.links.rpc, "Sims2RPC")} (it only works when you start the game with Sims2RPC.exe).`;
}
function firstBornHtml(A, B) {
  const st = fbState[current];
  return `<div id="fbNote" class="fb-note">${st ? fbNoteHtml(st, A, B) : ""}</div>`;
}
function fbNoteHtml(st, A, B) {
  if (!st.install) return "";
  const what = `<details class="fb-what"><summary>What's this?</summary><p class="hint">Without a fix, The Sims 2 restarts its random choice of genes from the same point every time it loads.
    So the first baby born in each play session repeats the couple's first child: same colours, same face parts, same personality (only boy or girl is rolled again).
    The tracker only looks for the mod's files in your game's program folder (<code>${esc(st.tsbin || "TSBin")}</code>) and changes nothing.</p></details>`;
  const tick = `<label class="fb-tick"><input type="checkbox" id="fbManual"${st.confirmed ? " checked" : ""}> I've fixed this another way</label>`;
  if (st.fix === "official") return `<p><b>First-Born fix: fixed in your game's version</b> (${esc(st.version || "")}). Every baby's genes are chosen afresh, so these chances hold.</p>` + what;
  if (st.fix === "extender" && st.blocked) return `<p>⚠ <b>TS2 Extender is in this game, but the tracker can't manage it here.</b> ${esc(st.blocked)}</p>` + what;
  if (st.fix === "extender") return `<p><b>First-Born fix: TS2 Extender found</b>${st.note?.installed ? ` (version ${esc(st.note.installed)})` : ""}: every baby's genes are chosen afresh, so these chances hold.</p>` + what;
  if (st.fix === "rpc") return `<p><b>First-Born fix: Sims2RPC found</b>. It only works when you start the game with Sims2RPC.exe.</p>` + what;
  if (st.fix === "manual") return `<p><b>First-Born fix: you've told the tracker it's fixed.</b> ${tick}</p>` + what;
  const kid = fbEldest(A, B), mode = !!(kid && f3dFb[[A.guid, B.guid].sort().join()] === kid.guid);
  return `<div class="banner" role="status">⚠ <div><p style="margin:0"><b>No First-Born fix found:</b> the first baby after you load the game will probably copy ${kid ? esc(kid.first) : "this couple's first child"}.`
      + (st.blocked ? "" : ` <button class="btn small primary" type="button" data-gm="doit">Install TS2 Extender for me…</button>`) + `</p>
      ${kid ? `<label class="fb-mode"><input type="checkbox" id="fbMode"${mode ? " checked" : ""}> <b>First-Born mode:</b> in 3D, show the likely first baby of your next play session, a copy of ${esc(kid.first)}</label>` : ""}
      <details class="fb-what"><summary>Details</summary>
      <p>These chances are right for the <b>second and later</b> babies born in one play session.
      The <b>first</b> baby born after you load the game will probably be a genetic copy of this couple's first child${kid ? ` (${esc(kid.first)})` : ""}: same colours, same face parts, same personality. Only boy or girl is rolled again.</p>
      <p>${fbLinks(st)}</p>
      ${st.blocked ? `<p class="hint">${esc(st.blocked)}</p>` : `<p><button class="btn small" type="button" data-gm="what">What TS2 Extender fixes</button></p>`}
      <p><b>No mod?</b> Before the birth, in the same play session, press Randomize in Create-a-Sim a few times.</p>
      <p style="margin-bottom:0"><button class="btn small" id="fbAgain" type="button">Check again</button> ${tick}</p></details></div></div>` + what
    + (kid ? `<details class="fb-what"><summary>When First-Born mode doesn't apply</summary><p class="hint">It says "probably", never "will": the copy only happens when this birth is the first thing in the play session that makes the game choose genes at random.
      It doesn't apply if the game had already chosen genes at random in the session ${esc(kid.first)} was born in, or if something else made random choices of genes earlier in this session: another birth,
      pressing Randomize or the pacifier in Create-a-Sim, or the game making new townies. Rolling the pacifier is exactly the workaround players use.
      Before a couple's first child, their first baby can't be predicted.</p></details>` : "");
}
async function firstBornWire(A, B, fresh) {
  const box = $("#fbNote");
  if (!box || !A || !B || A.guid === B.guid) return;
  const hood = current;
  if (!fbState[hood] || fresh) {
    try { fbState[hood] = await api(`/api/hood/${encodeURIComponent(hood)}/firstborn`); } catch (e) { if (fresh) throw e; return; }   // (Check again says it failed)
    if (hood === current) liveRail();
    if (current !== hood || panel?.kind !== "baby") return;
  }
  const st = fbState[hood], el = $("#fbNote");
  if (!el) return;
  el.innerHTML = fbNoteHtml(st, A, B);
  $("#fbAgain") && ($("#fbAgain").onclick = () => firstBornWire(A, B, true).then(() => toast("Checked your game's program folder again."),
    e => toast(couldnt("check the game's program folder", e), true)));   // (8.35) not "Checked" when it wasn't
  $("#fbManual") && ($("#fbManual").onchange = async e => {
    try { fbState[hood] = await api(`/api/hood/${encodeURIComponent(hood)}/firstborn`, {confirmed: e.target.checked}); } catch (err) { toast(couldnt("save your answer", err), true); }
    renderPanel();
  });
  const pk = [A.guid, B.guid].sort().join();
  $("#fbMode") && ($("#fbMode").onchange = e => {
    const kid = fbEldest(A, B);
    f3dFb[pk] = e.target.checked && kid ? kid.guid : "";
    renderPanel();
  });
  // with a fix, or no shared child, First-Born mode is off
  if (f3dFb[pk] && (st.fix || !fbEldest(A, B))) { f3dFb[pk] = ""; renderPanel(); }
}
/* The Sims Babies can pair (genes read from the save), households' Sims first, and the couples living in your
   households, for its quick picks (and the tours, which open Babies on the first couple). */
function babyAble() {
  return data.sims.filter(x => !x.dead && !x.gone && x.genes?.hair && (x.first || x.last))
    .sort((a, b) => (a.playable === b.playable ? 0 : a.playable ? -1 : 1) || fullName(a).localeCompare(fullName(b)));
}
function babyCouples(able = babyAble()) {
  const couples = [], seen = new Set();
  for (const x of able.filter(y => y.playable)) {
    const ptn = partnerOf(x);
    if (ptn && ptn.genes?.hair && !seen.has(x.guid) && !seen.has(ptn.guid)) { seen.add(x.guid); seen.add(ptn.guid); couples.push([x, ptn]); }
  }
  return couples;
}
// (Part 7, round 2) a tour step on Babies: opened on a household couple, so it can point at their children in 3D
function tourBabies() {
  if (!data) return;
  const c = babyCouples()[0];
  openPanel(c ? {kind: "baby", a: c[0].guid, b: c[1].guid} : {kind: "baby"});
}
function renderBabyPanel() {
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("person")}</span><div class="d-title"><h2 id="dName">Babies</h2><p>Any two Sims' likely children, townies included</p></div>` + closeBtn;
  $("#dActions").innerHTML = ""; setTabs([]);
  const sims = simsByGuid();
  const able = babyAble();
  if (able.length < 2) { $("#dBody").innerHTML = `<div class="empty"><h2>No genes to work with yet</h2>The tracker reads each Sim's genes from your save. Save in the game and try again.</div>`; return; }
  // Couples living in your households, for quick picks
  const couples = babyCouples(able);
  if (!panel.a || !sims.get(panel.a)) {
    [panel.a, panel.b] = couples[0] ? [couples[0][0].guid, couples[0][1].guid] : [able[0].guid, able[1].guid];
    panel.own = panel.a;   // (the tracker's pick, see looking.js)
  }
  const A = sims.get(panel.a), B = sims.get(panel.b);
  const optsIn = list => list.map(x => opt(x.guid, `${fullName(x)} · ${x.age}${x.family_bin ? " · Family Bin" : ""}`, false)).join("");
  const pick = (id, sel) => `<select id="${id}">`
    + `<optgroup label="In your households">${optsIn(able.filter(x => x.playable))}</optgroup>`
    + `<optgroup label="Townies &amp; other Sims">${optsIn(able.filter(x => !x.playable))}</optgroup></select>`;
  const bars = (title, list) => list.length ? `<div class="odds"><b>${title}</b>` + list.map(([c, n]) =>
      `<div class="odd"><span class="sw" style="background:${COLOR_SWATCH[c] || "var(--line)"}"></span><span class="nm">${esc(c)}</span><span class="bar"><i style="width:${n}%"></i></span><span class="pc">${n}%</span></div>`).join("") + `</div>` : "";
  const parent = x => `<div class="parent">${faceHtml(x)}<div><button class="simlink" data-open-sim="${x.guid}">${esc(fullName(x))}</button> ${whereTag(x)}<small>${esc(genesText(x) || "Genes not known")}</small></div></div>`;
  // fold-away sections keep the panel short; which ones are open is remembered
  const folds = store.get("babyFolds", {});
  const fold = (id, title, sub, html) => html ? `<details class="bfold" id="bf-${id}" data-fold="${id}"${folds[id] ? " open" : ""}><summary>${title}${sub ? ` <span class="sub">${sub}</span>` : ""}</summary><div>${html}</div></details>` : "";
  let result = "";
  if (A && B && A.guid !== B.guid) {
    const kin = tooRelated(A, B), tie = !kin && (closeFamily(A.guid).has(B.guid) || closeFamily(B.guid).has(A.guid)) ? kinship(A, B) : "";   // (617) the same rule as the answer below
    const looks = A.genes?.hair && B.genes?.hair ? odds(A, B, "hair").length * odds(A, B, "eyes").length : 0;
    const ch = babyChances(A, B), men = [A, B].every(x => x.gender === "Male" && ["Adult", "Elder"].includes(x.age)) && !tooRelated(A, B);   // (224, 409: not with a child, a teen or a brother)
    const pairKey = [A.guid, B.guid].sort().join();
    // (Part 7) their children in 3D, straight under the pair (made on a click, or by themselves once asked for
    // before: f3dAutoOn). First-Born mode (its tick box
    // is in the First-Born note below): the children are a copy of the couple's eldest child.
    if (!panel.f3d || panel.f3d.pair !== A.guid + B.guid)
      panel.f3d = {pair: A.guid + B.guid, seed: 1 + Math.floor(Math.random() * 1e9), sex: "", style: "", pins: {}, twins: false, firstborn: "", outfit: "everyday", pose: "", expr: ""};
    const fb = fbState[current], fbKid = fb && !fb.fix ? fbEldest(A, B) : null;
    const fbWant = fbKid && f3dFb[pairKey] === fbKid.guid ? fbKid.guid : "";
    if (panel.f3d.firstborn !== fbWant) { panel.f3d.firstborn = fbWant; panel.f3d.data = null; panel.f3d.msg = ""; }
    result = (kin || tie || ch.single ? `<div class="baby-warn">` + (kin ? `<div class="banner" role="status">⚠ <div>${esc(A.first)} and ${esc(B.first)} are close family.</div></div>` : "")
      + (tie ? `<div class="banner" role="status"><div>${esc(B.first)} is ${esc(A.first)}'s ${esc(tie)}. The game doesn't count that as family.</div></div>` : "")
      + (ch.single ? `<div class="banner" role="status"><div>${esc(ch.single.gone.first)} passes on no genes (in the game only the Unsavory Charlatans do), so a baby with ${gw(ch.single.gone, "him", "her", "them")} is made from ${esc(ch.single.from.first)} alone: every colour and face part comes from ${gw(ch.single.from, "him", "her", "them")}, and the baby is always a ${ch.single.from.gender === "Female" ? "boy" : "girl"}.</div></div>` : "") + `</div>` : "")
      + f3dHtml(A, B)
      + `<div class="baby-card">`
      + `<nav class="jump" aria-label="Jump to">${[["babyColours", "Colours"], ["bf-take", "Who they take after"], ["bf-parts", "Face parts"],
        ["bf-hidden", "Hidden genes"], ["bf-pers", "Personality"], ["bf-facts", "Good to know"]].map(([id, t]) => `<button type="button" class="chip-btn" data-jump="${id}">${t}</button>`).join("")}</nav>`
      + `<div class="parents">${parent(A)}<span class="plus">+</span>${parent(B)}</div>`
      + babyStatusHtml(A, B)
      + (men ? `<div class="baby-carrier"><label>Alien pregnancy: who's carrying? <select id="babyCarrier">${[A, B].map(x => `<option value="${x.guid}"${(babyCarrier[pairKey] || A.guid) === x.guid ? " selected" : ""}>${esc(x.first)}</option>`).join("")}</select></label>`
        + `<span class="hint"> Two men can't try for a baby, but a man abducted by aliens can come back pregnant. The Sim carrying the baby is the game's "parent 1".</span></div>` : "")
      + firstBornHtml(A, B)
      + `<h3 class="sec" id="babyColours">Their children's colours</h3>`
      + `<div class="looks-grid">${bars("Hair", odds(A, B, "hair"))}${bars("Eyes", odds(A, B, "eyes"))}</div>`
      + (skinOdds(A, B).length ? `<div class="looks-grid">${bars("Skin", skinOdds(A, B))}</div>` : "")
      + `<div style="margin-top:10px">`
      + fold("take", "Who they might take after", looks ? "relatives with each likely look" : "", lookalikesHtml(A, B))
      + fold("parts", "Face parts: who they come from", "", facePartsHtml(A, B))
      + fold("hidden", "Hidden colours and skin genes they could carry", "", carriesHtml(A, B))
      + fold("pers", "A personality like theirs (suggestion)", "", persSuggestHtml(A, B))
      + fold("facts", "Good to know", "", babyFactsHtml(A, B))
      + fold("how", "How these chances work", "", `<p class="hint" style="margin:0">These are the game's own rules, read from its program and checked against a real birth, so the chances are exact. Each parent passes on one of their two genes for hair, eyes and skin, at random. Which hair or eye colour shows depends on the strength the game gives each colour: black and brown hair beat blond and red; dark brown, dark blue and alien eyes beat light blue, green and grey. Two colours of the same strength are a coin toss, and custom colours follow their own strength. The skin is any tone between the tones picked from the two parents' skin. Each face part comes whole from one parent. Dyed hair doesn't count, and elders' grey hair isn't passed on. The mother counts as the game's "parent 1". What the game can't tell you in advance is which of these possibilities it will roll: that depends on its dice at the moment of birth.</p>`)
      + `</div></div>`;
  } else result = `<p class="hint">Choose two different Sims.</p>`;
  const chip = ([x, y]) => `<button class="chip-btn${x.guid === panel.a && y.guid === panel.b ? " on" : ""}" data-baby="${x.guid},${y.guid}">${esc(x.first)} &amp; ${esc(y.first)}</button>`;
  $("#dBody").innerHTML = `<div class="baby-pick"><label>One parent ${pick("babyA", panel.a)}</label><label>The other parent ${pick("babyB", panel.b)}</label></div>`
    + (couples.length ? `<div class="chips" aria-label="Couples in your households">${couples.slice(0, 6).map(chip).join("")}</div>`
      + (couples.length > 6 ? `<details class="more-couples"${couples.slice(6, 30).some(([x, y]) => x.guid === panel.a && y.guid === panel.b) ? " open" : ""}><summary>+ ${couples.length - 6} more couples</summary><div class="chips">${couples.slice(6, 30).map(chip).join("")}</div></details>` : "") : "")
    + result;
  $("#dBody").querySelectorAll("details.bfold").forEach(d => d.ontoggle = () => { const f = store.get("babyFolds", {}); f[d.dataset.fold] = d.open; store.set("babyFolds", f); });
  $("#babyA").value = panel.a; $("#babyB").value = panel.b;
  simFinder($("#babyA")); simFinder($("#babyB"));
  $("#babyA").onchange = e => { panel.a = e.target.value; keepFocus(renderPanel); };
  $("#babyB").onchange = e => { panel.b = e.target.value; keepFocus(renderPanel); };
  $("#babyCarrier") && ($("#babyCarrier").onchange = e => { babyCarrier[[panel.a, panel.b].sort().join()] = e.target.value; if (panel.f3d) panel.f3d.data = null; keepFocus(renderPanel); });
  firstBornWire(A, B);
  $("#persRoll") && ($("#persRoll").onclick = () => { $("#persRolled").innerHTML = persRollHtml(A, B); });
  $("#dBody").querySelectorAll("[data-baby]").forEach(b => b.onclick = () => { [panel.a, panel.b] = b.dataset.baby.split(","); keepFocus(renderPanel); });
  if (A && B && A.guid !== B.guid && $("#babyF3d")) {
    f3dWire(A, B);
    const st = panel.f3d;
    // (Part 7, round 2) it waits for Show their children in 3D; once that's been pressed, later couples start by
    // themselves (f3dAutoOn); not for a photo Sim parent (Studio's shell.js: Scene makes theirs)
    // (Part 7 review: only once the pair has stayed chosen a moment, so going through the couples doesn't queue a
    // whole family's faces for each one; the server makes one family at a time)
    if (f3dAutoOn(st) && !st.data && !st.busy && !st.msg && !panel.pa && !panel.pb && !st.soon)
      st.soon = setTimeout(() => { st.soon = 0; if (panel?.f3d === st && !st.data && !st.busy && !st.msg) f3dLoad(A, B); }, 400);
  }
}
/* ---- 3D faces: possible children at every life stage, built from the game's own face data ----
   The server (face3d.py) reads the parents' stored 3D faces and the game's heads, templates, skin,
   eyes and hair, and sends a mesh + textures per stage; this draws them with plain WebGL. */
function f3dHtml(A, B) {
  const st = panel.f3d && panel.f3d.pair === A.guid + B.guid ? panel.f3d : null, d = st?.data;
  const said = s => d.style_words?.[s] || s, all = (d?.styles || []).slice().sort((a, b) => said(a).localeCompare(said(b)));
  const opts = all.map((s, i) => { const twin = all.slice(0, i).filter(x => said(x) === said(s)).length; return `<option value="${esc(s)}"${st.style === s ? " selected" : ""}>${esc(said(s))}${twin ? ` ${twin + 1}` : ""}</option>`; }).join("");
  const sexSel = `<select id="f3dSex" aria-label="Girl or boy"><option value="">Girl or boy</option><option value="f"${st?.sex === "f" ? " selected" : ""}>Girl</option><option value="m"${st?.sex === "m" ? " selected" : ""}>Boy</option></select>`;
  const more = store.get("f3dMore", false), pinned = Object.values(st?.pins || {}).some(v => v && v !== "-");
  // (Part 7) while the faces are made: a place for each face, each with the progress (f3dBar fills them)
  const wait = (label, i) => `<figure${i === undefined ? "" : ` role="listitem"`}><div class="f3d-wait" data-f3d-wait>${progHtml(st?.pct ?? 1, "Making the faces")}</div><figcaption>${label}</figcaption></figure>`;
  const waiting = `<div class="f3d-tree f3d-waiting" aria-busy="true">`
    + `<div class="f3d-par" role="group" aria-label="The parents">${wait(`<b>${esc(A.first)}</b>`)}<div class="wed" aria-hidden="true"><span>♥</span></div><div class="wed-down" aria-hidden="true"></div>${wait(`<b>${esc(B.first)}</b>`)}</div>`
    + `<div class="f3d-down" aria-hidden="true"></div>`
    + `<div class="f3d-kids" role="list" style="--n:5">${["Toddler", "Child", "Teen", "Adult", "Elder"].map((a, i) => wait(a, i)).join("")}</div></div>`;
  const failed = st?.msg ? f3dErrHtml("make their children in 3D", st.msg, "f3dGo") : "";
  // (Part 7, round 2) not asked for yet: the button that makes them, and what it does
  const ask = !st?.busy && !f3dAutoOn(st) ? `<div class="f3d-ask"><button class="btn primary" id="f3dShow" type="button">Show their children in 3D</button>`
    + `<p class="hint">A possible child at every age beside the parents, made from the game's own 3D faces.</p></div>` : "";
  return `<section class="f3d-hero" id="babyF3d" aria-labelledby="babyF3dH">`
    + `<div class="f3d-head"><h3 id="babyF3dH" tabindex="-1">Their children in 3D</h3></div>`
    + (d?.first_born ? `<p class="lead"><b>Likely first baby of your next play session (First-Born Syndrome): a copy of ${esc(simsByGuid().get(st.firstborn)?.first || "their first child")}</b>, drawn from that child's own genes and saved faces. Only boy or girl is rolled again: use Girl or boy to see either.</p>` : "")
    + `<div id="f3dOut">${d ? "" : failed || ask || waiting}</div><div id="f3dProg"></div>`
    + (!d ? "" : `<div class="f3d-bar f3d-group" role="group" aria-labelledby="f3dGChild"><span class="f3d-glabel" id="f3dGChild">Child</span>`
        + sexSel
        + `<select id="f3dStyle" aria-label="Hairstyle"><option value="">Hair like their ${d.sex === "f" ? "mum" : "dad"}</option>${opts}</select>`
        + (d.first_born ? "" : `<button class="btn primary" id="f3dRoll" type="button" title="Another possible child of the same parents; a chosen hairstyle stays">Another child</button>`)
        + `</div><div class="f3d-bar f3d-group" role="group" aria-labelledby="f3dGView"><span class="f3d-glabel" id="f3dGView">View</span>`
        + f3dExprSel(st)
        + `<button class="btn small" id="f3dBig" type="button" data-f3d-big="k3" title="One face big: whole body, poses and animations">Bigger view</button>`
        + `<button class="btn small" id="f3dSave" type="button" title="Save these faces as one picture in Windows' Downloads folder">Save picture</button>`
        + `<button class="btn small f3d-more-btn" id="f3dMoreBtn" type="button" aria-expanded="${more}" aria-controls="f3dMoreBox">More <span aria-hidden="true">▾</span></button></div>`
        // the rarer controls, under More (whether it's open is remembered)
        + `<div class="f3d-more" id="f3dMoreBox"${more ? "" : " hidden"}>`
        + `<div class="f3d-field"><span>Outfit</span><span class="f3d-outfit">${f3dOutfitSel(st)}<button class="btn small" id="f3dDress" type="button" title="Other outfits of the same kind, at every age">Other outfits</button></span></div>`
        + `<label class="f3d-field"><span>Head</span>${f3dPoseSel(st)}</label>`
        + `<div class="f3d-bar">`
        + (d.first_born ? "" : `<label class="f3d-twins"><input type="checkbox" id="f3dTwins"${st.twins ? " checked" : ""}> Show possible twins</label>`)
        + `<button class="btn small" id="f3dReal" type="button" aria-pressed="${store.get("f3dReal", false)}" title="Every age at its real size, as in the game">Real sizes</button>`
        + `<button class="btn small" id="f3dCas" type="button" aria-pressed="${store.get("f3dCas", false)}" title="Faces as Create-a-Sim's camera and lights show them">Create-a-Sim view</button></div>`
        + (d.first_born ? "" : `<details class="f3d-pins"${pinned ? " open" : ""}><summary>Choose who a face part comes from</summary>`
          + `<p class="hint">Each face part comes whole from one parent. Pick one to see the children where it comes from that parent; the rest stay as rolled.</p><div class="f3d-pinrow">`
          + GEN_REGIONS.map((r, i) => `<label>${esc(r)} <select data-f3d-pin="${i}"><option value="-">Either</option>`
            + [A, B].map(x => `<option value="${x.guid}"${f3dPinOf(st, i) === x.guid ? " selected" : ""}>${esc(x.first)}</option>`).join("") + `</select></label>`).join("")
          + `</div></details>`)
        + `<label class="f3d-auto"><input type="checkbox" id="f3dAuto"${store.get("f3dAuto", false) === true ? " checked" : ""}> Make their children in 3D for each couple I choose</label>`
        + `</div>`)
    + `<div id="f3dDesc"></div></section>`;
}
/* (Part 7, round 2) Babies makes the children in 3D only when asked, with Show their children in 3D. The first press
   also turns on the f3dAuto setting (the tick box under More), so later couples start by themselves; a setting the
   player turned off stays off. Once asked for, this couple's are made again by themselves (a new carrier, First-Born
   mode). */
const f3dAutoOn = st => !!st?.asked || store.get("f3dAuto", false) === true;
/* Outfit kinds for the 3D faces: the child wears one picked from the game's catalog at each age (the same
   kind of outfit the game offers in Create-a-Sim), the parents wear their own as the game saved them. */
/* The game's facial expressions (its "facepose" animations, read by face3d.py): the face's own blend shapes
   (mouth corners, brows, eyes...) set as the game sets them. Toddlers have no expressions in the game. */
const F3D_EXPRESSIONS = [["", "Resting face"], ["smile", "Smile"], ["laugh", "Laugh"], ["embarrassedsmile", "Shy smile"],
  ["interested", "Interested"], ["surprise", "Surprised"], ["kiss", "Kiss"], ["winkl", "Wink"], ["pout", "Pout"],
  ["tired", "Tired"], ["confused", "Confused"], ["embarrassed", "Embarrassed"], ["frown", "Frown"], ["sorrow", "Sad"],
  ["disgusted", "Disgusted"], ["fear", "Scared"], ["horror", "Horrified"], ["anger", "Angry"], ["yelling", "Yelling"]];
/* The game's portrait head poses (its "thumbnail" animations, read by face3d.py): the neck and head turned as
   the game turns them for Sims' portraits. */
const F3D_POSES = [["", "Facing ahead"], ["down", "Looking down"], ["downright", "Looking down, to one side"],
  ["tiltleft", "Head tilted one way"], ["tiltright", "Head tilted the other way"]];
const F3D_OUTFITS = [["everyday", "Everyday clothes"], ["formal", "Formal wear"], ["pyjamas", "Pyjamas"],
  ["swimwear", "Swimwear"], ["athletic", "Athletic wear"], ["outerwear", "Outerwear"]];
/* The outfit, expression and head-pose menus, shared by Babies and Faces. */
const f3dOutfitSel = st => `<select id="f3dOutfit" aria-label="Outfits">${F3D_OUTFITS.map(([k, t]) => `<option value="${k}"${(st.outfit || "everyday") === k ? " selected" : ""}>${t}</option>`).join("")}</select>`;
const f3dExprSel = st => `<select id="f3dExpr" aria-label="Expression">${F3D_EXPRESSIONS.filter(([k]) => !k || st.data.expressions?.[k]).map(([k, t]) => `<option value="${k}"${(st.expr || "") === k ? " selected" : ""}>${t}</option>`).join("")}</select>`;
const f3dPoseSel = st => `<select id="f3dPose" aria-label="Head pose">${F3D_POSES.filter(([k]) => !k || st.data.poses?.includes(k)).map(([k, t]) => `<option value="${k}"${(st.pose || "") === k ? " selected" : ""}>${t}</option>`).join("")}</select>`;
/* Pins are kept by Sim (guid per face part), and sent as the game's parent 1 / parent 2. */
function f3dPinOf(st, i) { return st?.pins?.[i] || "-"; }
function f3dPinParam(st, A, B) {
  // parent 1 is the Sim carrying the baby: the woman, else (two men) the one chosen, as face3d.py decides
  const p1 = A.gender === "Female" ? A.guid : B.gender === "Female" ? B.guid : babyCarrier[[A.guid, B.guid].sort().join()] || A.guid;
  return GEN_REGIONS.map((r, i) => { const g = f3dPinOf(st, i); return g === "-" ? "-" : g === p1 ? "1" : "2"; }).join("");
}
function f3dWire(A, B) {
  const pair = A.guid + B.guid;
  if (!panel.f3d || panel.f3d.pair !== pair) panel.f3d = {pair, seed: 1 + Math.floor(Math.random() * 1e9), sex: "", style: "", pins: {}, twins: false, firstborn: ""};
  const st = panel.f3d;
  $("#f3dTwins") && ($("#f3dTwins").onchange = e => { st.twins = e.target.checked; f3dLoad(A, B); });
  $("#dBody").querySelectorAll("[data-f3d-pin]").forEach(sel => sel.onchange = () => { st.pins[+sel.dataset.f3dPin] = sel.value; f3dLoad(A, B); });
  const go = () => f3dLoad(A, B);
  // (Try again, after an error; started before drawing, so the places for the faces show rather than the button)
  $("#f3dGo") && ($("#f3dGo").onclick = () => { st.msg = ""; st.asked = true; if (!st.busy) go(); renderPanel(); });
  // (Part 7, round 2) Show their children in 3D: these now, and the first press turns on later couples by themselves
  $("#f3dShow") && ($("#f3dShow").onclick = () => {
    if (store.get("f3dAuto", null) === null) store.set("f3dAuto", true);
    st.asked = true; st.msg = "";
    if (!st.busy) go();
    renderPanel();
    $("#babyF3dH")?.focus({preventScroll: true});
  });
  $("#f3dAuto") && ($("#f3dAuto").onchange = e => store.set("f3dAuto", e.target.checked));
  $("#f3dRoll") && ($("#f3dRoll").onclick = () => { st.seed = 1 + Math.floor(Math.random() * 1e9); st.oseed = 0; go(); });   // a chosen hairstyle stays
  $("#f3dSex") && ($("#f3dSex").onchange = e => { st.sex = e.target.value; st.style = ""; if (st.data) go(); });
  $("#f3dMoreBtn") && ($("#f3dMoreBtn").onclick = e => {
    const open = e.currentTarget.getAttribute("aria-expanded") !== "true";
    e.currentTarget.setAttribute("aria-expanded", String(open)); $("#f3dMoreBox").hidden = !open; store.set("f3dMore", open);
  });
  $("#f3dStyle") && ($("#f3dStyle").onchange = e => { st.style = e.target.value; st.styleSex = st.data?.sex || ""; go(); });
  $("#f3dOutfit") && ($("#f3dOutfit").onchange = e => { st.outfit = e.target.value; st.oseed = 0; go(); });
  $("#f3dExpr") && ($("#f3dExpr").onchange = e => { st.expr = e.target.value; f3dExpress(); });
  $("#f3dPose") && ($("#f3dPose").onchange = e => { st.pose = e.target.value; go(); });
  $("#f3dDress") && ($("#f3dDress").onclick = () => { st.oseed = 1 + Math.floor(Math.random() * 1e9); go(); });
  if (st.busy) f3dBar(st.pct || 0, st.text || "");
  if (st.data) f3dShow(st.data, A, B);
}
function f3dBar(pct, text) {
  const box = $("#f3dProg");
  if (!box) return;
  if (pct === null) { box.innerHTML = ""; return; }
  // (Part 7) Babies, before its first faces: the progress in each face's place, and the step in words below
  const tiles = $("#dBody").querySelectorAll("[data-f3d-wait]");
  tiles.forEach(t => { t.innerHTML = progHtml(pct, "Making the faces"); });
  box.innerHTML = (tiles.length ? (text && text !== "Starting" ? `<p class="hint" style="margin:6px 0 0">${esc(text)}</p>` : "") : progHtml(pct, text || "Making the faces"))
    + (panel?.f3d?.firstUse ? `<p class="hint" style="margin:4px 0 0">The first time takes a few minutes while the tracker reads the game's 3D files. You can keep using the tracker meanwhile.</p>` : "");
}
// a server's reason for an error, to follow "Couldn't X: " (lower-case start, no closing stop)
const errReason = m => { m = String(m || "").trim().replace(/[.?!]+$/, ""); return /^[A-Z][a-z]/.test(m) ? m[0].toLowerCase() + m.slice(1) : m; };
async function f3dLoad(A, B) {
  const st = panel.f3d, pair = st.pair;
  if (st.busy) { st.again = true; return; }   // (Part 7 review: a change made while it loads is made once it's done)
  const show = (pct, text) => { st.pct = pct; st.text = text; if (panel?.f3d === st) f3dBar(pct, text); };
  st.busy = true; st.msg = "";
  ["#f3dGo", "#f3dRoll", "#f3dDress"].forEach(id => $(id) && ($(id).disabled = true));
  show(1, "Starting");
  let done = false;
  const poll = (async () => {   // the server says how far it has got while it works
    while (!done) {
      try { const s = await api("/api/face3d/status"); if (s.error) throw new Error(s.error); if (s.progress && !done) { const g = progOf(s.progress); show(g.pct, g.text); } } catch (e) { if (e.message) st.err = e.message; }
      await new Promise(r => setTimeout(r, 400));
    }
  })();
  try {
    // the very first time, wait for the game's 3D files to be read: up to 10 minutes, and only while it's on screen
    st.firstUse = (await face3dReady(() => panel?.f3d === st, () => { st.firstUse = true; })).state !== "ready";   // (8.35) said from the first answer
    const men = A.gender === "Male" && B.gender === "Male";
    const pin = st.firstborn ? "" : f3dPinParam(st, A, B);
    // a hairstyle belongs to a girl's or a boy's styles: with one chosen, Another child keeps the same girl or boy
    const q = new URLSearchParams({seed: st.seed, sex: st.sex || (st.style && st.styleSex) || "", style: st.style, outfit: st.outfit || "everyday", oseed: st.oseed || 0, pose: st.pose || "",
      carrier: men ? babyCarrier[[A.guid, B.guid].sort().join()] || A.guid : "", pin: /[12]/.test(pin) ? pin : "",
      twins: st.twins && !st.firstborn ? 1 : 0, firstborn: st.firstborn || ""});
    const d = await api(`/api/face3d/${encodeURIComponent(current)}/${A.guid}/${B.guid}.json?${q}`);
    if (d.error) throw new Error(d.error);
    // the same family head to toe, asked for only when the bigger view's Whole body is first switched on
    const hood = current;
    d.fetchWhole = (stance = "", anim = "", only = "") => api(`/api/face3d/${encodeURIComponent(hood)}/${A.guid}/${B.guid}.json?${q}&body=whole`
      + (stance ? "&stance=" + stance : "") + (anim ? `&anim=${anim}&only=${only}` : ""));
    done = true; await poll;
    st.firstUse = false;
    show(100, "Done");
    st.data = d;
  } catch (e) { done = true; st.msg = e?.message === "" ? "" : e?.message || "the tracker didn't answer"; }   // (8.35) "": left, not an error
  st.busy = false;
  if (st.again && panel?.f3d === st) { st.again = false; st.msg = ""; return f3dLoad(A, B); }
  if (panel?.f3d === st && panel.f3d.pair === pair) renderPanel();
}
