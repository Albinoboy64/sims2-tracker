/* ================= neighbourhood map ================= */
/* Drawn from the save itself (land, water, roads, bridges, trees and lots; see hoodmap.py), for the
   neighbourhood and each area attached to it, with a time slider over every change of who lived where
   (each save that moved someone, plus the tracker's backups). */
const MAP = {hood: null, areas: [], area: "main", states: [], idx: 0, geo: {}, base: {}, z: 1, tx: 0, ty: 0, sel: null,
             story: {}, pics: {}, play: null, poll: null, pic: null};
const MSIZE = 1024;   // the whole map in pixels; 8 per tile for the game's own 128-tile neighbourhoods
const mpx = g => MSIZE / (g?.tiles || 128);   // map pixels per tile: a bigger neighbourhood (audit WC4) gets smaller tiles
const LOT_COLORS = {home: ["#f0a64a", "#8a4f0e"], empty: ["#f7e8cc", "#9c7a48"], apartments: ["#b48ddc", "#5e3496"],
  community: ["#5aa7e6", "#1b5a93"], college: ["#ec8e6c", "#97391a"], holiday: ["#e2c24e", "#7a6312"], special: ["#59c3ad", "#1c7262"]};
/* (8.35) The kinds of lot, named the same on the map and in Lots: [kind, one lot, the group's heading, in a count] */
const LOT_KINDS = [["home", "Home", "Homes", ["home lived in", "homes lived in"]], ["empty", "Empty home", "Empty homes", ["empty home", "empty homes"]],
  ["apartments", "Apartment building", "Apartment buildings", ["apartment building", "apartment buildings"]],
  ["community", "Community lot", "Community lots", ["community lot", "community lots"]],
  ["college", "Dorm, Greek house or secret society", "University (dorms, Greek houses, secret societies)", ["university lot", "university lots"]],
  ["holiday", "Hotel or secret vacation lot", "Holiday (hotels, secret vacation lots)", ["holiday lot", "holiday lots"]],
  ["special", "Hobby or magic lot", "Hobby and magic lots", ["hobby or magic lot", "hobby and magic lots"]]];
const LOT_WHAT = Object.fromEntries(LOT_KINDS.map(([k, one]) => [k, one]));
const TERRAIN_RAMP = {
  Temperate: [[0, [156, 199, 119]], [.22, [125, 179, 94]], [.5, [95, 148, 71]], [.78, [134, 131, 106]], [1, [180, 174, 156]]],
  Desert: [[0, [226, 207, 154]], [.4, [212, 180, 122]], [.75, [185, 140, 90]], [1, [160, 120, 90]]],
  Concrete: [[0, [194, 196, 189]], [.5, [169, 171, 163]], [1, [141, 143, 136]]],
  Dirt: [[0, [184, 156, 110]], [.5, [156, 127, 85]], [1, [127, 102, 70]]]};
let mapReturn = null;
MAP.above = store.get("mapAbove", true);   // each lot as the game draws it from far away, or plain colours
$("#mapAbove").onclick = () => { MAP.above = !MAP.above; store.set("mapAbove", MAP.above); $("#mapAbove").setAttribute("aria-pressed", String(MAP.above)); drawLots(); };
const mapOpen = () => !!$("#mapview")?.classList.contains("show");   // ?.: the page may have been replaced (tracker closed)
const mapKey = () => encodeURIComponent(MAP.hood);
function lotCat(l, homes) {
  if (l.type === 1) return "community";
  if (l.type === 8) return "apartments";
  if ([2, 3, 4].includes(l.type)) return "college";
  if ([5, 6].includes(l.type)) return "holiday";
  if ([7, 10].includes(l.type)) return "special";
  return homes.length ? "home" : "empty";
}
const curState = () => MAP.states[MAP.idx] || {lots: {}, homes: {}};
const atLatest = () => MAP.idx >= MAP.states.length - 1;
/* Households on a lot at a state; an apartment building gathers those in its apartments. */
function homesOn(l, st, g) {
  const ids = [l.id, ...(l.type === 8 ? g.lots.filter(u => u.base === l.id).map(u => u.id) : [])];
  return ids.flatMap(i => [st.homes[i], ...(st.homes_more?.[i] || [])]).filter(Boolean);
}
async function openMap(lotId, at) {
  if (!hasData()) return;
  if (panel && panelDirty && !await leaveTyping()) return;   // (8.35) a half-typed note isn't lost without asking
  if (!mapOpen()) navRemember("map");
  closeTree(); closePanel(true); closeStats(); closeCc();
  if (!mapOpen()) mapReturn = document.activeElement;
  $("#mapview").classList.add("show");
  $("#mapClose").focus();
  if (MAP.hood !== current) Object.assign(MAP, {geo: {}, base: {}, story: {}, pics: {}});
  MAP.hood = current; MAP.sel = lotId ?? null; MAP.v = stamp || Date.now();   // a new save, fresh lot pictures
  $("#mapTitle").innerHTML = `Map <small>${esc(data.name)}</small>`;
  $("#mapSide").innerHTML = loadingHtml("Reading the map from your save");
  if (!await loadMapSummary(true)) return;   // its error stays on screen
  let area = "main";
  if (lotId != null) {
    const lot = (data.lots || []).find(l => l.id === lotId);
    const want = lot?.area ? MAP.areas.find(a => a.kind === lot.area) : null;
    if (want) area = want.key;
  } else if (at) area = (MAP.areas.find(a => a.kind === at.kind && a.name === at.name) || MAP.areas.find(a => a.kind === at.kind) || {}).key || "main";
  await showArea(area);
}
async function loadMapSummary(first) {
  let sum;
  const hood = MAP.hood, still = () => mapOpen() && MAP.hood === hood;   // a late reply for another neighbourhood's map is dropped
  try { sum = await api(`/api/hood/${mapKey()}/map`); }
  catch (e) { if (still()) $("#mapSide").innerHTML = errorCard("Couldn't read the map", e, () => mapOpen() && openMap(MAP.sel), true); return false; }
  if (!still()) return false;
  const wasLatest = atLatest();
  MAP.areas = sum.areas; MAP.states = sum.states;
  if (first || wasLatest) MAP.idx = Math.max(0, MAP.states.length - 1);
  MAP.idx = Math.min(MAP.idx, Math.max(0, MAP.states.length - 1));
  renderAreaTabs(); setupTime();
  clearTimeout(MAP.poll);
  MAP.importing = sum.importing || null;
  if (sum.importing) MAP.poll = setTimeout(() => mapOpen() && loadMapSummary(false).then(ok => { if (ok) { drawLots(); renderMapSide(); } }), 2500);
  return true;
}
function renderAreaTabs() {
  const tabs = $("#mapAreas");
  tabs.innerHTML = MAP.areas.length > 1 ? MAP.areas.map(a => `<button class="tab" role="tab" data-area="${esc(a.key)}" aria-selected="${a.key === MAP.area}">`
    + `${esc(a.name)}</button>`).join("") : "";
}
$("#mapAreas").addEventListener("click", e => { const b = e.target.closest("[data-area]"); if (b) { MAP.sel = null; showArea(b.dataset.area); } });
$("#mapSide").addEventListener("click", e => { const b = e.target.closest("[data-area-go]"); if (b) { MAP.sel = null; showArea(b.dataset.areaGo); } });
async function showArea(key) {
  MAP.area = MAP.areas.some(a => a.key === key) ? key : "main";
  renderAreaTabs();
  let g = MAP.geo[MAP.area];
  if (!g) {
    const area = MAP.area, hood = mapKey(), geo = MAP.geo;
    $("#mapSide").innerHTML = progHtml(null, "Reading the map from your save");
    try { g = await api(`/api/hood/${hood}/map/${encodeURIComponent(area)}.json`); }
    catch (e) { if (MAP.area === area && mapOpen()) $("#mapSide").innerHTML = errorCard("Couldn't read this part of the map", e, () => mapOpen() && showArea(area), true); return; }
    geo[area] = g;
    if (!mapOpen() || MAP.area !== area || mapKey() !== hood || MAP.geo !== geo) return;   // another area was picked meanwhile
  }
  const cv = $("#mapCanvas"), c = cv.getContext("2d");
  if (!MAP.base[MAP.area]) MAP.base[MAP.area] = drawMapBase(g);
  c.clearRect(0, 0, MSIZE, MSIZE); c.drawImage(MAP.base[MAP.area], 0, 0);
  $("#mapLegend").innerHTML = Object.entries(LOT_WHAT).filter(([k]) => g.lots.some(l => l.type !== 9 && lotCat(l, homesOn(l, curState(), g)) === k))
    .map(([k, t]) => `<span><i style="background:${LOT_COLORS[k][0]};border-color:${LOT_COLORS[k][1]}"></i>${t}</span>`).join("")
;
  $("#mapAbove").setAttribute("aria-pressed", String(MAP.above));
  drawLots(); fitMap(); renderMapSide();
}
/* The land: heights shaded as if lit from the top left, water by depth, a beach along the shore,
   then roads, bridges, trees and the neighbourhood's decorations. Drawn once per area. */
function drawMapBase(g) {
  const cv = document.createElement("canvas"); cv.width = cv.height = MSIZE;
  const c = cv.getContext("2d"), t = g.terrain;
  let wet = () => false;   // (is this point of the picture under water?)
  if (t) {
    const [n, m] = t.size, raw = atob(t.h), hv = new Float32Array(n * m);
    let top = -1e9;
    for (let i = 0; i < n * m; i++) { hv[i] = t.lo + (raw.charCodeAt(2 * i) | (raw.charCodeAt(2 * i + 1) << 8)) * t.step; top = Math.max(top, hv[i]); }
    const W = MSIZE, sx = (n - 1) / W, sy = (m - 1) / W, H = new Float32Array(W * W);
    for (let y = 0; y < W; y++) {
      const fy0 = y * sy, y0 = Math.min(m - 2, Math.floor(fy0)), fy = fy0 - y0;
      for (let x = 0; x < W; x++) {
        const fx0 = x * sx, x0 = Math.min(n - 2, Math.floor(fx0)), fx = fx0 - x0, i = y0 * n + x0;
        const a = hv[i], b = hv[i + 1], d = hv[i + n], e = hv[i + n + 1];
        H[y * W + x] = a + (b - a) * fx + (d - a) * fy + (a - b - d + e) * fx * fy;
      }
    }
    const img = c.createImageData(W, W), px = img.data, ramp = TERRAIN_RAMP[t.kind] || TERRAIN_RAMP.Temperate;
    const span = Math.max(20, top - t.water), cell = (g.tiles || 128) * 10 / (n - 1);   // world units between grid points
    const L = [-0.55, -0.55, 0.63], lightG = new Float32Array(n * m);
    for (let j = 0; j < m; j++) for (let i = 0; i < n; i++) {   // light on the grid, then blended between points (no blocky hills)
      const dx = (hv[j * n + Math.min(n - 1, i + 1)] - hv[j * n + Math.max(0, i - 1)]) / (2 * cell);
      const dy = (hv[Math.min(m - 1, j + 1) * n + i] - hv[Math.max(0, j - 1) * n + i]) / (2 * cell);
      lightG[j * n + i] = Math.max(0, (-dx * L[0] - dy * L[1] + L[2]) / Math.hypot(dx, dy, 1));
    }
    for (let pass = 0; pass < 2; pass++) {   // a light blur, so the grid's squares don't show
      const src = lightG.slice();
      for (let j = 0; j < m; j++) for (let i = 0; i < n; i++) {
        let sum = 0, cnt = 0;
        for (let b = -1; b <= 1; b++) for (let a = -1; a <= 1; a++) {
          const ii = i + a, jj = j + b;
          if (ii >= 0 && jj >= 0 && ii < n && jj < m) { sum += src[jj * n + ii] * (a || b ? 1 : 2); cnt += a || b ? 1 : 2; }
        }
        lightG[j * n + i] = sum / cnt;
      }
    }
    const LIT = new Float32Array(W * W);
    for (let y = 0; y < W; y++) {
      const fy0 = y * sy, y0 = Math.min(m - 2, Math.floor(fy0)), fy = fy0 - y0;
      for (let x = 0; x < W; x++) {
        const fx0 = x * sx, x0 = Math.min(n - 2, Math.floor(fx0)), fx = fx0 - x0, i = y0 * n + x0;
        const a = lightG[i], b = lightG[i + 1], d = lightG[i + n], e = lightG[i + n + 1];
        LIT[y * W + x] = a + (b - a) * fx + (d - a) * fy + (a - b - d + e) * fx * fy;
      }
    }
    const mix = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
    const rampAt = v => { for (let k = 1; k < ramp.length; k++) if (v <= ramp[k][0]) return mix(ramp[k - 1][1], ramp[k][1], (v - ramp[k - 1][0]) / (ramp[k][0] - ramp[k - 1][0])); return ramp[ramp.length - 1][1]; };
    for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) {
      const i = y * W + x, h = H[i], lit = LIT[i];
      let col;
      if (h < t.water) {
        const depth = t.water - h, k = Math.min(1, depth / 14);
        col = mix([132, 200, 222], [38, 104, 152], Math.sqrt(k));
        if (depth < 0.7) col = mix([214, 236, 236], col, depth / 0.7);
      } else {
        const up = h - t.water;
        col = up < 1.4 && t.kind !== "Concrete" ? [228, 214, 166] : rampAt(Math.min(1, up / span));
        const shade = 0.5 + 0.72 * lit;
        col = [col[0] * shade, col[1] * shade, col[2] * shade];
      }
      px[4 * i] = col[0]; px[4 * i + 1] = col[1]; px[4 * i + 2] = col[2]; px[4 * i + 3] = 255;
    }
    c.putImageData(img, 0, 0);
    wet = (x, y) => H[Math.max(0, Math.min(W - 1, y | 0)) * W + Math.max(0, Math.min(W - 1, x | 0))] < t.water;
  } else { c.fillStyle = "#9cc777"; c.fillRect(0, 0, MSIZE, MSIZE); }
  const s = mpx(g) / 10, r = v => v * s;
  c.fillStyle = "#cfccc2";   // pavements
  for (const b of [...g.roads, ...g.bridges]) c.fillRect(r(b[0]) - 1, r(b[1]) - 1, r(b[2] - b[0]) + 2, r(b[3] - b[1]) + 2);
  c.fillStyle = "#7d7467";
  for (const b of g.bridges) c.fillRect(r(b[0]) - 2, r(b[1]) - 2, r(b[2] - b[0]) + 4, r(b[3] - b[1]) + 4);
  c.fillStyle = "#575b60";
  for (const b of [...g.roads, ...g.bridges]) c.fillRect(r(b[0]), r(b[1]), r(b[2] - b[0]), r(b[3] - b[1]));
  for (const b of g.things) {   // the neighbourhood's decorations: small, quiet shapes, so lots stand out
    const w = r(b[2] - b[0]), h = r(b[3] - b[1]);
    c.fillStyle = wet(r(b[0]) + w / 2, r(b[1]) + h / 2) ? "rgba(20,50,80,.16)" : "rgba(92,84,70,.42)";   // (8.39) at sea they stood out as grey squares
    if (w < 3 && h < 3) { c.beginPath(); c.arc(r(b[0]) + w / 2, r(b[1]) + h / 2, 1.2, 0, 7); c.fill(); continue; }
    c.beginPath(); c.roundRect ? c.roundRect(r(b[0]) + w * .2, r(b[1]) + h * .2, w * .6, h * .6, 3) : c.rect(r(b[0]) + w * .2, r(b[1]) + h * .2, w * .6, h * .6); c.fill();
  }
  /* Trees: a big plant record is a clump of trees, drawn as several crowns around its centre. */
  const greens = ["#3e7d39", "#4a8a3f", "#336f35", "#5b9445", "#2f6531"], crowns = [];
  g.trees.forEach(([x, y, size], k) => {
    if (size <= 22) { crowns.push([r(x), r(y), Math.max(1.4, r(size) * 0.45), k]); return; }
    const n = Math.min(14, Math.round(size / 7)), spread = r(size) * 0.38;
    for (let j = 0; j < n; j++) {
      const a = (j * 2.39996) + k, d = spread * Math.sqrt((j + 0.5) / n);
      crowns.push([r(x) + Math.cos(a) * d, r(y) + Math.sin(a) * d, Math.max(1.6, r(size) * 0.16), k + j]);
    }
  });
  c.fillStyle = "rgba(20,40,20,.28)";   // shadows first, so no tree is darkened by its neighbour's shadow
  for (const [x, y, rad] of crowns) { c.beginPath(); c.arc(x + 1.6, y + 1.6, rad, 0, 7); c.fill(); }
  for (const [x, y, rad, k] of crowns) {
    c.fillStyle = greens[(k * 7 + Math.round(x)) % greens.length]; c.beginPath(); c.arc(x, y, rad, 0, 7); c.fill();
    if (rad > 2.5) { c.fillStyle = "rgba(255,255,220,.16)"; c.beginPath(); c.arc(x - rad * .3, y - rad * .3, rad * .5, 0, 7); c.fill(); }
  }
  return cv;
}
function drawLots() {
  const g = MAP.geo[MAP.area];
  if (!g) return;
  const st = curState(), prev = MAP.states[MAP.idx - 1];
  const svg = $("#mapSvg"), sig = h => h ? h[0] + ":" + [...h[2]].sort().join(",") : "";
  svg.innerHTML = g.lots.filter(l => l.type !== 9).map(l => {
    const homes = homesOn(l, st, g), cat = lotCat(l, homes), [fill, line] = LOT_COLORS[cat];
    const then = st.lots[l.id], name = (then?.[0] || l.name || "A lot");
    const future = MAP.states.length && !then;   // built after this point in time
    const changed = prev && homesOn(l, prev, g).map(sig).join("|") !== homes.map(sig).join("|");
    const P = mpx(g), x = l.x * P, y = l.y * P, w = l.w * P, h = l.h * P;
    const who = homes.map(h => h[1]).filter(Boolean);
    const label = `${name}, ${LOT_WHAT[cat]}${who.length ? ", " + who.join(" and ") : ""}${future ? ", not there yet at this time" : ""}`;
    const above = MAP.above && !future ? `<image href="/api/hood/${mapKey()}/lot/${l.id}/above.png?area=${encodeURIComponent(MAP.area)}&amp;v=${MAP.v}" x="${x + 1}" y="${y + 1}" width="${w - 2}" height="${h - 2}" preserveAspectRatio="none"/>` : "";
    return `<g class="lot${MAP.sel === l.id ? " sel" : ""}${future ? " future" : ""}${changed ? " changed" : ""}${l.hidden ? " hidden" : ""}" data-lot="${l.id}" tabindex="-1" role="button" aria-label="${esc(label)}">`
      + `<title>${esc(label)}</title><rect x="${x + 1}" y="${y + 1}" width="${w - 2}" height="${h - 2}" rx="3" fill="${fill}" fill-opacity="${above ? ".5" : ".86"}" stroke="${above ? "none" : line}"/>`
      + (above ? above + `<rect x="${x + 1}" y="${y + 1}" width="${w - 2}" height="${h - 2}" rx="3" fill="none" stroke="${line}"/>` : "")
      + `<rect class="ring" x="${x - 1}" y="${y - 1}" width="${w + 2}" height="${h + 2}" rx="4" fill="none" stroke="none"/>`
      + (changed ? `<rect class="pulse" x="${x - 3}" y="${y - 3}" width="${w + 6}" height="${h + 6}" rx="5"/>` : "")
      + `<text class="lbl" x="${x + w / 2}" y="${y + h / 2}" dominant-baseline="middle" text-anchor="middle" data-full="${esc(who[0] || name)}" data-w="${w}"></text></g>`;
  }).join("");
  fitLabels();
}
/* Lot names stay the same size on screen at any zoom, shortened to fit their lot. */
function fitLabels() {
  const px = 12 / MAP.z;
  $("#mapSvg").style.fontSize = px + "px";
  for (const t of $("#mapSvg").querySelectorAll(".lbl")) {
    const full = t.dataset.full, room = Math.floor(+t.dataset.w * MAP.z / 7);
    t.textContent = room < 3 ? "" : full.length > room ? full.slice(0, room - 1) + "…" : full;
  }
}
/* Zoom and pan: the map is 1024 px square, moved and scaled as one piece. */
function setView(z, tx, ty) {
  const st = $("#mapStage"), W = st.clientWidth, H = st.clientHeight;
  MAP.whole = false;   // (fitMap sets it again: a resize refits only a map showing whole)
  MAP.z = Math.max(0.25, Math.min(6, z));
  const m = 60, w = MSIZE * MAP.z, h = MSIZE * MAP.z;   // keep some of the map in view
  MAP.tx = Math.min(W - m, Math.max(m - w, tx)); MAP.ty = Math.min(H - m, Math.max(m - h, ty));
  $("#mapInner").style.transform = `translate(${MAP.tx}px, ${MAP.ty}px) scale(${MAP.z})`;
  st.classList.toggle("near", MAP.z >= 1.5);
  if (MAP.lz !== MAP.z) { MAP.lz = MAP.z; fitLabels(); }
}
function fitMap() {
  const st = $("#mapStage"), W = st.clientWidth, H = st.clientHeight, z = Math.min(W, H) / MSIZE * 0.96;
  setView(z, (W - MSIZE * z) / 2, (H - MSIZE * z) / 2);
  MAP.whole = true;
}
function zoomAt(f, cx, cy) {
  const st = $("#mapStage"), r = st.getBoundingClientRect();
  cx ??= r.width / 2; cy ??= r.height / 2;
  const z = Math.max(0.25, Math.min(6, MAP.z * f)), k = z / MAP.z;
  setView(z, cx - (cx - MAP.tx) * k, cy - (cy - MAP.ty) * k);
}
$("#mapStage").addEventListener("wheel", e => { e.preventDefault(); const r = $("#mapStage").getBoundingClientRect(); zoomAt(e.deltaY < 0 ? VIEW_STEP : 1 / VIEW_STEP, e.clientX - r.left, e.clientY - r.top); }, {passive: false});   // (8.37, item 52: one step, as every view)
let mapDrag = null;
$("#mapStage").addEventListener("pointerdown", e => {
  if (e.button !== 0 || e.target.closest(".map-tools, .map-legend")) return;
  mapDrag = {x: e.clientX, y: e.clientY, tx: MAP.tx, ty: MAP.ty, moved: false, id: e.pointerId};
});
window.addEventListener("pointermove", e => {
  if (!mapDrag) return;
  const dx = e.clientX - mapDrag.x, dy = e.clientY - mapDrag.y;
  if (!mapDrag.moved && Math.hypot(dx, dy) < 4) return;
  if (!mapDrag.moved) { mapDrag.moved = true; $("#mapStage").classList.add("dragging"); }
  setView(MAP.z, mapDrag.tx + dx, mapDrag.ty + dy);
});
window.addEventListener("pointerup", e => {
  if (!mapDrag) return;
  const d = mapDrag; mapDrag = null; $("#mapStage").classList.remove("dragging");
  if (d.moved) return;
  const lot = e.target.closest?.("[data-lot]");
  if (lot && $("#mapStage").contains(lot)) selectLot(+lot.dataset.lot);
});
$("#mapStage").addEventListener("keydown", e => {
  const lot = e.target.closest("[data-lot]");
  if (lot && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); return selectLot(+lot.dataset.lot); }
  const step = 60, moves = {ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step]};
  if (moves[e.key] && !lot) { e.preventDefault(); setView(MAP.z, MAP.tx + moves[e.key][0], MAP.ty + moves[e.key][1]); }
  else if (e.key === "+" || e.key === "=") { e.preventDefault(); zoomAt(VIEW_STEP); }
  else if (e.key === "-" || e.key === "_") { e.preventDefault(); zoomAt(1 / VIEW_STEP); }
  // (8.37, item 52: Home and F, as in every view; the map is flat, so there's nothing to turn and Home shows it all)
  else if ((e.key === "0" || e.key === "Home" || e.key.toLowerCase() === "f") && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); e.stopPropagation(); fitMap(); }
});
$("#mapIn").onclick = () => zoomAt(VIEW_STEP);
$("#mapOut").onclick = () => zoomAt(1 / VIEW_STEP);
$("#mapFit").onclick = fitMap;
window.addEventListener("resize", () => { if (mapOpen() && MAP.whole) fitMap(); });   // (8.35) zoomed in: left as it is
function selectLot(id) {
  MAP.newer = true;   // (looking.js: chosen after any window over the map)
  MAP.sel = id;   // clicking the chosen lot again keeps it chosen ("‹ All lots" in the side panel goes back)
  drawLots(); renderMapSide();
  const h = $("#mapSide h2");   // (8.35) the keyboard goes to the lot's details beside the map (lots aren't Tab stops)
  if (MAP.sel != null && h) { h.tabIndex = -1; h.focus({preventScroll: true}); }
}
/* The time slider: one step per change of who lived where. */
function setupTime() {
  const n = MAP.states.length, sl = $("#mapSlider");
  sl.max = Math.max(0, n - 1); sl.value = MAP.idx; sl.disabled = n < 2;
  ["#mapPrev", "#mapNext", "#mapPlay"].forEach(id => { $(id).disabled = n < 2; });
  $("#mapTime").classList.toggle("empty", n < 2);   // no history yet: only the reason shows
  sl.style.setProperty("--segs", Math.max(1, Math.min(n - 1, 120)));   // a tick for each step (each time someone moved in or out)
  showWhen();
}
function showWhen() {
  const st = MAP.states[MAP.idx], n = MAP.states.length;
  if (!st || n < 2) { $("#mapWhen").innerHTML = `<small>The time slider appears once a save moves someone in or out, or after you add history from old saves you kept.</small>`; return; }
  const src = st.source?.startsWith("backup:") ? "from your backup" : st.source === "log" ? "rebuilt from the tracker's history (assuming households stayed on their lot)" : "from a save";
  $("#mapWhen").innerHTML = `${esc(when(st.stamp))}${atLatest() ? " · now" : ""}<small>Step ${MAP.idx + 1} of ${n}, ${src}`
    + (n < 2 ? ". Each save that moves someone in or out adds a step" : "") + `</small>`;
  $("#mapSlider").setAttribute("aria-valuetext", when(st.stamp));
  $("#mapSay").textContent = `${when(st.stamp)}, step ${MAP.idx + 1} of ${n}`;
}
function goTime(i) {
  MAP.idx = Math.max(0, Math.min(MAP.states.length - 1, i));
  $("#mapSlider").value = MAP.idx; showWhen(); drawLots(); renderMapSide();
}
// (8.35) moving through time by hand stops Play
$("#mapSlider").addEventListener("input", e => { stopPlay(); goTime(+e.target.value); });
$("#mapPrev").onclick = () => { stopPlay(); goTime(MAP.idx - 1); };
$("#mapNext").onclick = () => { stopPlay(); goTime(MAP.idx + 1); };
function stopPlay() { clearInterval(MAP.play); MAP.play = null; $("#mapPlay").textContent = "▶ Play"; }
$("#mapPlay").onclick = () => {
  if (MAP.play) return stopPlay();
  if (atLatest()) goTime(0);
  $("#mapPlay").textContent = "⏸ Pause";
  MAP.play = setInterval(() => {
    if (!mapOpen() || atLatest()) return stopPlay();
    if (document.hidden || !document.hasFocus()) return;   // paused while the window is in the background
    goTime(MAP.idx + 1);
  }, reduceMotion() ? 2500 : 1300);
};
function reduceMotion() { return matchMedia("(prefers-reduced-motion: reduce)").matches; }
/* The side panel: what changed at this step, or the chosen lot then (and its whole story at the latest step). */
const simOf = g => simsByGuid().get(g);
function whoButton(g, t, ages) {
  const s = simOf(g);
  if (!s) return `<div class="who"><span class="face" aria-hidden="true">?</span><span>A Sim who's gone from the save</span></div>`;
  const age = t == null ? s.age : ageThen(g, t, ages, s.age);
  return `<button class="who" data-map-sim="${esc(g)}">${faceHtml(s, "", true)}<span><b>${esc(fullName(s))}</b><small>${esc([age, s.dead ? "died" : "", s.gone ? "left the save" : ""].filter(Boolean).join(" · "))}</small></span></button>`;
}
function ageThen(g, t, ages, now) {
  const rows = ages?.[g] || [];
  const before = rows.filter(r => r[0] <= t);
  if (before.length) return before[before.length - 1][2] || now;
  return rows.length ? rows[0][1] || now : now;
}
function changesHtml(g) {
  const st0 = curState(), prev0 = MAP.states[MAP.idx - 1];
  if (!prev0) return "";
  const here = new Set(g.lots.map(l => String(l.id)));   // this area's lots (and its apartments)
  const only = o => Object.fromEntries(Object.entries(o).filter(([k]) => here.has(k)));
  // every household on a lot, those sharing it too (112): [lot, household]
  const homes = s => Object.keys({...s.homes, ...s.homes_more}).filter(k => here.has(k)).flatMap(k => [s.homes[k], ...(s.homes_more?.[k] || [])].filter(Boolean).map(h => [k, h]));
  const st = {lots: only(st0.lots), homes: homes(st0)}, prev = {lots: only(prev0.lots), homes: homes(prev0)};
  const at = (s, id, fam) => s.homes.find(([k, h]) => k === id && h[0] === fam)?.[1];
  const lotName = id => st.lots[id]?.[0] || prev.lots[id]?.[0] || "a lot";
  const out = [];
  for (const [id, h] of st.homes) {
    const was = at(prev, id, h[0]);
    if (!was) out.push(`The ${esc(h[1] || "")} household moved into ${esc(lotName(id))}`);
    else if ([...was[2]].sort().join() !== [...h[2]].sort().join()) out.push(`The ${esc(h[1] || "")} household changed (${h[2].length} living there)`);
  }
  for (const [id, h] of prev.homes) if (!at(st, id, h[0])) out.push(`The ${esc(h[1] || "")} household left ${esc(lotName(id))}`);
  for (const id of Object.keys(st.lots)) if (!prev.lots[id]) out.push(`${esc(st.lots[id][0] || "A lot")} appeared`);
  for (const id of Object.keys(prev.lots)) if (!st.lots[id]) out.push(`${esc(prev.lots[id][0] || "A lot")} went`);
  for (const [id, l] of Object.entries(st.lots)) if (prev.lots[id] && prev.lots[id][0] !== l[0]) out.push(`${esc(prev.lots[id][0] || "A lot")} was renamed ${esc(l[0])}`);
  return `<h3>Since the step before</h3>` + (out.length ? out.map(x => `<div class="ev">${x}</div>`).join("") : `<p class="hint">Nothing moved on the map.</p>`);
}
function renderMapSide() {
  const g = MAP.geo[MAP.area], side = $("#mapSide");
  if (!g) return;
  queueMicrotask(() => {   // reading backups for the time slider: how far it has got, above the lot list
    if (!MAP.importing || !Array.isArray(MAP.importing) || side.querySelector(".map-import")) return;
    const [k, n] = MAP.importing;
    side.insertAdjacentHTML("afterbegin", progHtml(100 * k / Math.max(n, 1), `Reading your backups for the time slider: ${k} of ${n}`, "map-import"));
  });
  const st = curState();
  if (MAP.sel == null) {
    const lots = g.lots.filter(l => l.type !== 9);
    const lived = lots.map(l => [l, homesOn(l, st, g)]).filter(([, h]) => h.length);
    const cats = {}; lots.forEach(l => { const c = lotCat(l, homesOn(l, st, g)); cats[c] = (cats[c] || 0) + 1; });
    const counts = LOT_KINDS.filter(([k]) => cats[k]).map(([k, , , noun]) => `${cats[k]} ${noun[cats[k] === 1 ? 0 : 1]}`);
    const here = MAP.areas.find(a => a.key === MAP.area), others = MAP.areas.filter(a => a.kind !== "main");
    side.innerHTML = `<h2>${esc(here?.name || data.name)}</h2>`
      + (here && here.kind !== "main" ? `<p class="hint" style="margin:2px 0 0">${esc(areaKindName(here.kind))} attached to <button class="btn link small" data-area-go="main" type="button">${esc(data.name)}</button>: the same save and the same Sims.</p>` : "")
      + `<p class="hint" style="margin-top:4px">${counts.length ? counts.join(", ") : here && here.kind !== "main" ? "The tracker couldn't find any lots in this area's file, so only its land is drawn" : "No lots"}${atLatest() ? "" : " at this time"}.${lots.length ? " Click a lot to see who lived there." : ""}</p>`
      + (here?.kind === "main" && others.length ? `<h3>Attached areas</h3><p class="hint" style="margin-top:0">Part of ${esc(data.name)}, each with its own map.</p>`
        + others.map(a => `<button class="pick" data-area-go="${esc(a.key)}"><b>${esc(a.name)}</b>${a.name !== areaKindName(a.kind) ? ` <small>${esc(areaKindName(a.kind))}</small>` : ""}</button>`).join("") : "")
      + changesHtml(g)
      + (lived.length ? `<h3>Who lives where${atLatest() ? "" : " then"}</h3>` + lived.sort((a, b) => (a[1][0][1] || "").localeCompare(b[1][0][1] || ""))
          .map(([l, hs]) => `<button class="pick" data-pick="${l.id}"><b>${esc(hs.map(h => h[1]).join(", "))}</b> <small>${esc(st.lots[l.id]?.[0] || l.name)}</small></button>`).join("") : "")
      + (lots.some(l => !homesOn(l, st, g).length) ? `<h3>Other lots</h3>` : "") + lots.filter(l => !homesOn(l, st, g).length).sort((a, b) => a.name.localeCompare(b.name))
          .map(l => `<button class="pick" data-pick="${l.id}">${esc(st.lots[l.id]?.[0] || l.name || "A lot")} <small>${esc(LOT_WHAT[lotCat(l, [])])}</small></button>`).join("")
      + `<p class="hint">Drawn from your save: the land, water, roads, trees and every lot, as the game's camera sees it.</p>`;
    return;
  }
  const l = g.lots.find(x => x.id === MAP.sel);
  if (!l) { MAP.sel = null; return renderMapSide(); }
  const homes = homesOn(l, st, g), cat = lotCat(l, homes), name = st.lots[l.id]?.[0] || l.name || "A lot";
  const story = MAP.story[l.id];
  side.innerHTML = `<button class="btn small" data-map-back>‹ All lots</button>`
    + `<div style="margin-top:10px"><img class="lotpic" id="mapLotPic" alt="The game's picture of ${esc(name)}"><div class="cap" id="mapLotCap">Loading the picture…</div></div>`
    + `<h2>${esc(name)}</h2><p class="hint" style="margin:2px 0 0">${esc([LOT_WHAT[cat], l.size + " lot", l.hidden ? "hidden" : ""].filter(Boolean).join(" · "))}</p>`
    + (st.lots[l.id] ? "" : `<p class="hint">This lot wasn't in the neighbourhood yet at this time.</p>`)
    + `<h3>${atLatest() ? "Living here now" : "Living here then"}</h3>`
    + (homes.length ? homes.map(h => `<button class="pick" data-family="${h[0]}"><b>The ${esc(h[1] || "")} household</b></button>`
        + h[2].map(gd => whoButton(gd, atLatest() ? null : st.stamp, story?.ages)).join("")).join("") : `<p class="hint">Nobody${atLatest() ? "" : " lived here then"}.</p>`)
    + `<div id="mapStory">${atLatest() ? loadingHtml("Loading the lot's history") : `<p class="hint">Move the slider to the latest step to see this lot's whole history.</p><button class="btn small" data-map-now>Go to now</button>`}</div>`
    // (Phase 7, awareness map) the Lot maker's Lot check and Lot history for this lot (Studio; the main area's lots)
    + (window.Studio?.lots && MAP.area === "main" && st.lots[l.id] ? `<p class="map-lot-tools"><button class="btn small" type="button" data-map-lotcheck="${l.id}" title="Missing content, rooms out of reach, crashes">Check this lot</button>`
      + ` <button class="btn small" type="button" data-map-lothist="${l.id}" title="Things added and taken away across your backups, in 3D">Lot history</button></p>` : "");
  lotPicture(l.id, st.stamp);
  if (atLatest() || !story) loadLotStory(l.id);
}
async function loadLotStory(id) {
  let s = MAP.story[id];
  if (!s) {
    try { s = MAP.story[id] = await api(`/api/hood/${mapKey()}/lot/${id}/story`); }
    catch (e) { const el = $("#mapStory"); if (el && atLatest()) el.innerHTML = `<p class="hint" role="alert">${esc(couldnt("read this lot's story", e))}</p>`; return; }
    if (MAP.sel === id && !atLatest()) renderMapSide();   // ages "then" need the story
  }
  const el = $("#mapStory");
  if (!el || MAP.sel !== id || !atLatest()) return;
  const lotNm = n => n.name || "an unnamed lot";
  el.innerHTML = `<h3>History of this lot</h3>`
    + (s.periods.length ? s.periods.slice().reverse().map(p => `<div class="period"><b>The ${esc(p.name || "")} household</b>`
        + `<small class="hint">${esc(when(p.from))} – ${p.to ? esc(when(p.to)) : "now"}</small>`
        + `<div>${p.members.map(g => simOf(g) ? `<button class="simlink" data-map-sim="${esc(g)}">${esc(simOf(g).first)}</button>` : "").filter(Boolean).join(", ")}</div></div>`).join("")
      : `<p class="hint">Nobody has lived here since the tracker started watching.</p>`)
    + (s.names.length > 1 ? `<h3>Names</h3>` + s.names.map(n => `<div class="ev"><time>${esc(when(n.at))}</time>${n.name == null ? "Gone from the neighbourhood" : esc(lotNm(n))}</div>`).join("") : "")
    + (s.events.length ? `<h3>What happened here</h3>` + s.events.slice().reverse().map(e => `<div class="ev"><time>${esc(when(e.at))}</time>${esc(e.text)}</div>`).join("") : "")
    + `<div id="mapStrip"></div>`
    + `<p class="hint">Since ${s.since ? esc(when(s.since)) : "the tracker started"}: the tracker remembers each save that moves someone, and reads your backups for earlier ones.</p>`;
  lotStrip(id);
}
async function lotPics(id) {
  if (!MAP.pics[id]) {
    try { MAP.pics[id] = (await api(`/api/hood/${mapKey()}/lot/${id}/pictures`)).pictures; } catch { return null; }   // (8.35) not kept: asked again next time
  }
  return MAP.pics[id];
}
const lotPicUrl = (id, from) => `/api/hood/${mapKey()}/lot/${id}.jpg?from=${encodeURIComponent(from)}`;
/* The game's own picture of the lot nearest the time shown: from a backup for earlier steps. */
async function lotPicture(id, t) {
  const pics = await lotPics(id), img = $("#mapLotPic"), cap = $("#mapLotCap");
  if (!img || MAP.sel !== id) return;
  if (!pics) {
    img.hidden = true;
    cap.innerHTML = `Couldn't load this lot's pictures. <button class="btn link small" type="button" data-lotpic-again>Try again</button>`;
    cap.querySelector("[data-lotpic-again]").onclick = () => { img.hidden = false; cap.textContent = "Loading the picture…"; lotPicture(id, t); };
    return;
  }
  let pick = pics[0];
  if (!atLatest()) pick = pics.filter(p => p.from !== "now" && p.at <= t + 60).sort((a, b) => b.at - a.at)[0] || pics.find(p => p.from !== "now") || pics[0];
  if (!pick) { img.remove(); cap.textContent = "The game hasn't saved a picture of this lot."; return; }
  img.src = lotPicUrl(id, pick.from);
  cap.textContent = pick.from === "now" ? "The game's picture of the lot now"
    : !atLatest() && pick.at > t + 60 ? `No picture from then; the earliest is from your backup of ${when(pick.at)}` : `As it was in your backup of ${when(pick.at)}`;
  img.onerror = () => { img.remove(); cap.textContent = "The game hasn't saved a picture of this lot."; };
}
async function lotStrip(id) {
  const pics = ((await lotPics(id)) || []).slice().reverse(), el = $("#mapStrip");
  if (!el || MAP.sel !== id || pics.length < 2) return;
  el.innerHTML = `<h3>How it changed</h3><div class="strip">` + pics.map(p => `<button data-strip="${esc(p.from)}" aria-pressed="${p.from === "now"}" title="${esc(p.from === "now" ? "Now" : when(p.at))}">`
    + `<img src="${lotPicUrl(id, p.from)}" alt="" loading="lazy"><small>${esc(p.from === "now" ? "Now" : dayMonth(p.at))}</small></button>`).join("") + `</div>`;
}
$("#mapSide").addEventListener("click", e => {
  const t = e.target;
  const sim = t.closest("[data-map-sim]"); if (sim) return openPanel({kind: "sim", guid: sim.dataset.mapSim, tab: "overview"});
  const fam = t.closest("[data-family]"); if (fam) return openPanel({kind: "family", id: +fam.dataset.family, tab: "members"});
  const pick = t.closest("[data-pick]"); if (pick) return selectLot(+pick.dataset.pick);
  if (t.closest("[data-map-back]")) {   // (8.35) the keyboard goes to the lot just left, in the list
    const was = MAP.sel; MAP.sel = null; drawLots(); renderMapSide();
    return $(`#mapSide [data-pick="${was}"]`)?.focus();
  }
  if (t.closest("[data-map-now]")) return goTime(MAP.states.length - 1);
  const lt = t.closest("[data-map-lotcheck], [data-map-lothist]");
  if (lt) {   // (Phase 7) in the Lot maker, over the map
    const id = +(lt.dataset.mapLotcheck ?? lt.dataset.mapLothist), l = MAP.geo[MAP.area]?.lots?.find(x => x.id === id);
    const name = curState().lots[id]?.[0] || l?.name || "";
    return window.Studio?.lots({hood: MAP.hood, lot: {id, name}, check: true, history: !!lt.dataset.mapLothist});
  }
  const sb = t.closest("[data-strip]");
  if (sb) {
    const img = $("#mapLotPic"), p = (MAP.pics[MAP.sel] || []).find(x => x.from === sb.dataset.strip);
    if (img && p) { img.src = lotPicUrl(MAP.sel, p.from); $("#mapLotCap").textContent = p.from === "now" ? "The game's picture of the lot now" : `As it was in your backup of ${when(p.at)}`; }
    $("#mapStrip").querySelectorAll("[data-strip]").forEach(b => b.setAttribute("aria-pressed", b === sb));
  }
});
function closeMap(stay) {   // stay: leave the keyboard where it is (a neighbourhood switch, Part 9 review)
  if (!mapOpen()) return;
  stopPlay(); clearTimeout(MAP.poll);
  $("#mapview").classList.remove("show"); navTidy();
  if (!stay && mapReturn?.isConnected) mapReturn.focus();
  mapReturn = null;
}
$("#mapClose").onclick = closeMap;
$("#mapBtn").onclick = () => openMap(hasData() && panel ? lookingAt()?.lot : null);   // (8.38: the lot of whoever's open)
/* Save the map (land, lots and their names) as a picture. */
async function mapPng() {
  const g = MAP.geo[MAP.area], base = MAP.base[MAP.area], btn = $("#mapPng");
  if (!g || !base || btn.disabled) return;
  btn.disabled = true; btn.textContent = "Saving…";   // (8.35) the houses take a moment: one click, and it says so
  try { await mapPngMake(g, base); } finally { btn.disabled = false; btn.textContent = "Save as picture"; }
}
async function mapPngMake(g, base) {
  const pics = new Map();   // the houses from above, as shown (same pictures the map has loaded)
  if (MAP.above) await Promise.all([...$("#mapSvg").querySelectorAll(".lot")].map(async el => {
    const src = el.querySelector("image")?.getAttribute("href");
    if (!src) return;
    const im = new Image(); im.src = src;
    try { await im.decode(); pics.set(+el.dataset.lot, im); } catch {}
  }));
  const head = 56, k = 2, cv = document.createElement("canvas"); cv.width = MSIZE * k; cv.height = (MSIZE + head) * k;   // twice the size, as the tree's
  const c = cv.getContext("2d"), st = curState();
  c.scale(k, k);
  c.fillStyle = "#ffffff"; c.fillRect(0, 0, MSIZE, MSIZE + head);
  c.fillStyle = "#1c2620"; c.font = "700 22px Segoe UI, sans-serif"; c.fillText(MAP.areas.find(a => a.key === MAP.area)?.name || data.name, 16, 30);
  c.fillStyle = "#56645b"; c.font = "14px Segoe UI, sans-serif"; c.fillText(MAP.states[MAP.idx] ? when(st.stamp) : "", 16, 48);
  c.drawImage(base, 0, head);
  for (const l of g.lots.filter(x => x.type !== 9)) {
    const homes = homesOn(l, st, g), [fill, line] = LOT_COLORS[lotCat(l, homes)];
    const P = mpx(g), x = l.x * P, y = l.y * P + head, w = l.w * P, h = l.h * P;
    c.globalAlpha = st.lots[l.id] || !MAP.states.length ? 0.88 : 0.25;
    const pic = pics.get(l.id), alpha = c.globalAlpha;
    c.globalAlpha = pic ? alpha * .57 : alpha;
    c.fillStyle = fill; c.strokeStyle = line; c.lineWidth = 1.6; c.fillRect(x + 1, y + 1, w - 2, h - 2);
    if (pic) { c.globalAlpha = 1; c.drawImage(pic, x + 1, y + 1, w - 2, h - 2); c.globalAlpha = alpha; }
    c.strokeRect(x + 1, y + 1, w - 2, h - 2);
    c.globalAlpha = 1;
    const txt = (homes[0]?.[1] || st.lots[l.id]?.[0] || l.name || "").slice(0, 16);
    c.font = "700 10px Segoe UI, sans-serif"; c.textAlign = "center"; c.lineWidth = 3; c.strokeStyle = "rgba(255,255,255,.9)";
    c.strokeText(txt, x + w / 2, y + h / 2 + 3); c.fillStyle = "#1b1b1b"; c.fillText(txt, x + w / 2, y + h / 2 + 3); c.textAlign = "start";
  }
  const blob = await new Promise(r => cv.toBlob(r, "image/png"));
  if (!blob) return toast("Couldn't make the picture: the browser couldn't draw it. Try again.", true);
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${(MAP.areas.find(x => x.key === MAP.area)?.name || data.name).replace(/[^\p{L}\p{N} '-]/gu, "").trim() || "Neighbourhood"} map.png`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  toast("Saved to Windows' Downloads folder");
}
$("#mapPng").onclick = mapPng;
document.addEventListener("click", e => { const b = e.target.closest("[data-map-lot]"); if (b) openMap(+b.dataset.mapLot); });
/* A Sim's story: every life-stage portrait, their family, and the milestones the tracker has seen. */
const STORY_FIELDS = new Set(["new", "age", "level", "career", "partner", "dead", "gone", "household", "aspiration", "ltw", "grade", "college", "badges", "goal"]);
async function loadStory(s, body = $("#dBody")) {
  const showing = () => panel?.guid === s.guid && panel.tab === "history" && panel.storyView;
  body.innerHTML = loadingHtml();
  let changes = [];
  try { changes = (await api(`/api/hood/${encodeURIComponent(current)}/history?subject=${encodeURIComponent(s.guid)}&limit=2000`)).changes; }
  catch (e) { if (showing()) body.innerHTML = errorCard("Couldn't load the story", e, () => showing() && loadStory(s, body), true); return; }
  if (!showing()) return;
  const sims = simsByGuid(), nm = g => sims.get(g) ? fullName(sims.get(g)) : null;
  const have = new Set(data.face_stages?.[s.guid] || []);
  const stages = STAGES.filter(st => have.has(st));
  const t = s.tree || {};
  const fam = [["Parents", t.parents], ["Partner", t.spouses], ["Brothers and sisters", t.siblings], ["Children", t.children]]
    .map(([k, gs]) => [k, (gs || []).map(nm).filter(Boolean)]).filter(([, n]) => n.length);
  if (s.partner && !fam.some(([k]) => k === "Partner")) fam.splice(1, 0, ["Partner", [s.partner]]);
  const miles = changes.filter(c => STORY_FIELDS.has(c.field)).sort((a, b) => a.stamp - b.stamp);
  const tmp = document.createElement("div");
  const line = c => { tmp.innerHTML = describe(c); return tmp.textContent.trim(); };
  panel.story = {s, stages, fam, miles: miles.map(c => [dayName(c.stamp), line(c)])
    .concat((s.memories || []).slice(-12).map(([m, o]) => ["Memory", m.replace(" - ", " · ") + (o && nm(o) && o !== s.guid ? ` with ${nm(o)}` : "")]))};
  body.innerHTML = `<div class="story">`
    + (stages.length ? `<div class="story-faces">${stages.map(st => `<figure><img src="/api/face/${encodeURIComponent(current)}/${esc(s.guid)}/${encodeURIComponent(st)}.jpg?v=${data.stamp}" alt="${esc(fullName(s))} as ${esc(st.toLowerCase())}" crossorigin="anonymous"><figcaption>${esc(st)}${(data.stages_before?.[s.guid] || []).includes(st) ? `<br><small class="hint">before the tracker</small>` : ""}</figcaption></figure>`).join("")}</div>` : "")
    + `<p>${esc([s.age, s.zodiac, s.aspiration && s.aspiration + " aspiration", s.career && (s.job || s.career)].filter(Boolean).join(" · "))}</p>`
    + (fam.length ? `<h3 class="sec">Family</h3><ul class="story-fam">${fam.map(([k, n]) => `<li><b>${k}:</b> ${esc(n.join(", "))}</li>`).join("")}</ul>` : "")
    + ((s.memories || []).length ? `<h3 class="sec">Memories <span class="count">${s.memories.length}</span></h3><ol class="story-miles">`
        + s.memories.map(([m, o]) => `<li>${esc(m.replace(" - ", " · "))}${o && nm(o) && o !== s.guid ? ` <span>with ${esc(nm(o))}</span>` : ""}</li>`).join("") + `</ol>` : "")
    + `<h3 class="sec">Milestones</h3>` + (miles.length ? `<ol class="story-miles">${panel.story.miles.map(([d, l]) => `<li><span>${esc(d)}</span> ${esc(l)}</li>`).join("")}</ol>`
      : `<p class="hint">Milestones appear here as you play: birthdays, promotions, partners and more, from each save the tracker sees.</p>`)
    + `<p><button class="btn small" id="storySave" type="button">Save as picture</button></p></div>`;
  $("#storySave").onclick = () => storySave(panel.story);
}
function storySave(st) {
  const {s, stages, fam, miles} = st, W = 900, pad = 24;
  const cv = document.createElement("canvas"), c = cv.getContext("2d");
  const lines = fam.map(([k, n]) => `${k}: ${n.join(", ")}`).concat([""], miles.slice(-28).map(([d, l]) => `${d}   ${l}`));
  cv.width = W; cv.height = 120 + (stages.length ? 170 : 0) + lines.length * 22 + pad;
  c.fillStyle = "#ffffff"; c.fillRect(0, 0, cv.width, cv.height);
  c.fillStyle = "#1c2620"; c.font = "700 26px Segoe UI, system-ui, sans-serif"; c.fillText(fullName(s), pad, 44);
  c.font = "15px Segoe UI, system-ui, sans-serif"; c.fillStyle = "#56645b";
  c.fillText([s.age, s.zodiac, s.aspiration && s.aspiration + " aspiration", data.name].filter(Boolean).join(" · "), pad, 70);
  let y = 92;
  const imgs = [...$("#dBody").querySelectorAll(".story-faces img")];
  imgs.forEach((im, i) => { try { c.drawImage(im, pad + i * 124, y, 112, 140); } catch {} c.fillStyle = "#56645b"; c.font = "12px Segoe UI, system-ui, sans-serif"; c.fillText(stages[i], pad + i * 124, y + 156); });
  if (imgs.length) y += 176;
  c.fillStyle = "#1c2620"; c.font = "14px Segoe UI, system-ui, sans-serif";
  lines.forEach(l => { c.fillText(l, pad, y); y += 22; });
  cv.toBlob(blob => {
    if (!blob) return toast("Couldn't make the picture. Try again, or try a shorter story.", true);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${fullName(s)} story.png`.replace(/[^\p{L}\p{N} .'-]/gu, "");
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    toast("Saved to Windows' Downloads folder");
  });
}

/* (Phase 7) The family story book: a page for each of the household's Sims (their portraits, family, milestones and
   memories, in the Timeline's own words), Studio pictures kept with them and the album, as a PDF to print. The
   tracker makes it on this PC from its own pictures; nothing leaves it. */
const bookDay = t => okTime(t) ? new Date(t * 1000).toLocaleDateString("en-GB", {day: "numeric", month: "short", year: "numeric"}) : "";
function storyBookAsk(f) {
  const d = $("#ask");
  if (d.open) d.close();
  const pics = (data.pictures || []).filter(p => p.family === f.id).length;
  const tick = (id, label, on = true, off = false) => `<label class="pref-check"><input type="checkbox" id="${id}"${on && !off ? " checked" : ""}${off ? " disabled" : ""}> ${label}</label>`;
  d.innerHTML = `<form method="dialog"><button class="x" type="submit" aria-label="Close" title="Close (Esc)" style="float:right">×</button><h2 id="askTitle">The ${esc(f.name)} family's story book</h2><div class="ask-body">`
    + `<p style="margin-top:0">A book to print or keep: a page for each of their Sims with what the Timeline saw, then their pictures. It's made on this PC and saved to Windows' Downloads folder as a PDF.</p>`
    + tick("sbFaces", "Portraits at each life stage") + tick("sbMem", "Memories")
    + tick("sbAlbum", pics ? `The album (${pics} photo${pics === 1 ? "" : "s"})` : "The album (no photos yet)", true, !pics)
    + (window.Studio ? tick("sbStudio", "Pictures kept from Studio") : "")
    + `<p class="hint" id="sbSay" role="status"></p></div><div class="ask-btns"><button class="btn" type="submit">Cancel</button>`
    + `<button class="btn primary" type="button" id="sbMake">Make the PDF</button></div></form>`;
  d.oncancel = null; d.onclick = null;
  let stopped = false;   // (8.35) Cancel, ✕ or Esc while it's being made stops it: nothing is saved
  d.addEventListener("close", () => { stopped = true; }, {once: true});
  $("#sbMake").onclick = async () => {
    const o = {faces: $("#sbFaces").checked, memories: $("#sbMem").checked, album: $("#sbAlbum").checked, studio: !!$("#sbStudio")?.checked};
    $("#sbMake").disabled = true;
    waitText($("#sbSay"), "Making the book…");
    try {
      const book = await storyBookOf(f, o, (i, n) => { if (stopped) throw new Error(""); $("#sbSay").innerHTML = progHtml(100 * i / Math.max(n, 1), `Reading Sim ${i} of ${n}`); });
      if (stopped) return;
      let r;
      try { r = await fetch(`/api/hood/${encodeURIComponent(current)}/storybook.pdf`, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(book)}); }
      catch { throw new Error("The tracker isn't answering. Is it still open?"); }
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || `the tracker answered ${r.status}`);
      const left = +r.headers.get("X-Left-Out") || 0, blob = await r.blob();
      if (stopped) return;
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${f.name} family story book.pdf`.replace(/[^\p{L}\p{N} .'-]/gu, "");
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 10000);
      d.close();
      toast(`Saved to Windows' Downloads folder${left ? `. ${left} picture${left === 1 ? " wasn't" : "s weren't"} there any more, so ${left === 1 ? "it's" : "they're"} left out` : ""}`);
    } catch (e) {
      if (stopped) return;
      $("#sbSay").textContent = couldnt("make the book", e);
      $("#sbMake").disabled = false;
    }
  };
  d.showModal();
  $("#sbMake").focus();
}
async function storyBookOf(f, o, step = () => {}) {   // step(i, n): before each Sim is read
  const sims = simsByGuid(), nm = g => sims.get(g) ? fullName(sims.get(g)) : null;
  const members = f.members.map(g => sims.get(g)).filter(Boolean);
  const tmp = document.createElement("div"), seen = new Set();
  const line = c => { tmp.innerHTML = describe(c); return tmp.textContent.trim(); };
  const pages = [{heading: "The household", paragraphs: [f.about, `${members.filter(m => !m.dead).length} Sims · ${money(f.funds)} · ${f.lot ? "Living on a lot" : "In the Family Bin"}`].filter(Boolean),
                  lists: [{heading: "Who's who", items: members.map(m => [m.dead ? "Died" : m.age || "", fullName(m)])}]}];
  for (const [i, s] of members.entries()) {
    step(i + 1, members.length);
    const {changes} = await api(`/api/hood/${encodeURIComponent(current)}/history?subject=${encodeURIComponent(s.guid)}&limit=2000`);
    const have = new Set(data.face_stages?.[s.guid] || []), t = s.tree || {};
    const fam = [["Parents", t.parents], ["Partner", t.spouses], ["Brothers and sisters", t.siblings], ["Children", t.children]]
      .map(([k, gs]) => [k, (gs || []).map(nm).filter(Boolean).join(", ")]).filter(([, n]) => n);
    let pictures = [];
    if (o.studio && window.Studio) {
      try {
        const {kept} = await api(`/api/studio/kept?hood=${encodeURIComponent(current)}&guid=${s.guid}`);
        pictures = kept.filter(k => !seen.has(k.id) && seen.add(k.id))
          .map(k => ({studio: k.id, guid: s.guid, caption: (k.guids || []).map(nm).filter(Boolean).join(", ")}));
      } catch { /* the book is made without them */ }
    }
    pages.push({heading: fullName(s),
      paragraphs: [[s.age, s.zodiac, s.aspiration && s.aspiration + " aspiration", s.career && (s.job || s.career), s.dead && "Died"].filter(Boolean).join(" · ")].filter(Boolean),
      row: o.faces ? STAGES.filter(st => have.has(st)).map(st => ({face: s.guid, stage: st, caption: st})) : [],
      lists: [{heading: "Family", items: fam},
              {heading: "Milestones", items: changes.filter(c => STORY_FIELDS.has(c.field)).sort((a, b) => a.stamp - b.stamp).slice(-400).map(c => [bookDay(c.stamp), line(c)])},
              {heading: "Memories", items: o.memories ? (s.memories || []).slice(-300).map(([m, w]) => ["", m.replace(" - ", " · ") + (w && nm(w) && w !== s.guid ? ` with ${nm(w)}` : "")]) : []}],
      pictures});
  }
  const album = o.album ? (data.pictures || []).filter(p => p.family === f.id).sort((a, b) => (a.taken || 0) - (b.taken || 0)) : [];
  if (album.length) pages.push({heading: "The album", pictures: album.slice(-300).map(p => ({album: p.name, caption: [p.caption, bookDay(p.taken)].filter(Boolean).join(" · ")}))});
  return {title: `The ${f.name} family`, subtitle: `${data.name} · ${new Date().toLocaleDateString("en-GB", {day: "numeric", month: "long", year: "numeric"})}`, pages};
}
document.addEventListener("click", e => { const b = e.target.closest("[data-storybook]"); if (b) { const f = famById(+b.dataset.storybook); if (f) storyBookAsk(f); } });

function renderFamilyPanel() {
  const f = famById(panel.id);
  if (!f) return closePanel(true);
  const sims = simsByGuid();
  const members = f.members.map(g => sims.get(g)).filter(Boolean);
  const fkey = "family:" + f.id;
  $("#dHead").innerHTML = `<span class="face icon" aria-hidden="true">${ic("home")}</span><div class="d-title"><h2 id="dName">${esc(f.name)} household</h2>`
    + `<p>${members.filter(m => !m.dead).length} Sims · ${money(f.funds)} · ${f.lot ? "Living on a lot" : "In the Family Bin"}</p></div>` + closeBtn;
  const head = members.find(m => !m.dead && !m.gone) || members[0], c = f.household ? challengeFor(f.id) : null;
  $("#dActions").innerHTML = rotMenuHtml(f, "Rotation")
    + (head ? `<button class="btn small" data-act="tree" data-guid="${head.guid}">Family tree</button>` : "")
    + (!f.household ? "" : c ? `<button class="btn small" data-chal="${c.id}" title="${esc(chalName(c))}: open it">Challenge</button>`
      : `<button class="btn small" data-chal-start="${f.id}" title="Legacy Core, Advanced Legacy or your own rules, scored from your saves">Start a challenge</button>`)
    + (f.household && f.lot ? `<button class="btn small" data-fam-plan title="Wants and plans for this household's next turn">Their next turn</button>` : "")
    + (f.lot ? `<button class="btn small" data-map-lot="${f.lot}">Show on map</button>` : "")
    + `<button class="btn small" type="button" data-storybook="${f.id}" title="Their story as a book to print, saved as a PDF">Story book</button>`;
  const fpics = (data.pictures || []).filter(p => p.family === f.id);
  setTabs([["members", "Members"], ["pics", "Album", fpics.length], ["notes", "Notes", notesFor(fkey).length], ["history", "Timeline"]]);
  const body = $("#dBody");
  if (panel.tab === "members") {
    const rpos = (rot().order || []).indexOf(f.id) + 1;
    body.innerHTML = (f.about ? `<p class="about-text">${esc(f.about)}</p>` : "") + `<p class="hint">${rpos ? `Number ${rpos} in your <button class="btn link" data-rot-open>rotation</button> · ` : ""}${lastPlayedText(f, true)}${driftTxt(rot().fams[f.id]?.drift)}${rot().up_next === f.id ? " · <b>▶ up next in the rotation</b>" : ""}</p>`
      + `<div class="members">${members.map(m => `<div class="member">${faceHtml(m)}<div><button class="simlink" data-open-sim="${m.guid}">${esc(fullName(m))}</button>`
      + `<small>${esc([m.age, m.job || m.career, m.dead ? "died" : ""].filter(Boolean).join(" · "))}</small>`
      + (aspSaveText(m) ? `<small class="asp-save">Aspiration: ${esc(aspSaveText(m))}</small>` : "") + `</div>`
      + (notesFor(m.guid).length ? `<span class="count" title="Notes">${ic("note")} ${notesFor(m.guid).length}</span>` : "") + `</div>`).join("") || `<p class="hint">No members.</p>`}</div>`
      + (petsOf(f).length ? `<h3 class="sec">Pets</h3><ul class="pets">${petsOf(f).map(p => `<li>${petLine(p)}</li>`).join("")}</ul>` : "")
      + challengeLine(f) + familyPromoHtml(f) + familyBabiesHtml(members)
      + (f.household && f.lot ? `<details class="fold" id="famPlan"><summary>Their next turn</summary>${sessionPlanHtml(f)}${nextWantsHtml(f)}</details>` : "")
      + `<details class="fold" id="turnFold" hidden><summary>Last turn</summary><div id="turnBox"></div></details>`
      + `<details class="fold" id="awayFold" hidden><summary>While you were away</summary><div id="awayBox"></div></details>`;
    loadAway(f);
  } else if (panel.tab === "pics") {
    body.innerHTML = fpics.length ? `<div class="pics">${fpics.map(p => picHtml(p)).join("")}</div><p class="hint">Photos from Storytelling mode and the family album. Select one to see it larger. The tracker keeps its own copy, so they stay here even if the game removes them.</p>`
      : `<div class="empty"><h2>No photos yet</h2>Take snapshots in the game (the camera in Live mode, or Storytelling mode) and save. They appear here automatically.</div>`;
  } else if (panel.tab === "notes") {
    body.innerHTML = notesHtml(fkey, `the ${f.name} household`, f.id);
    wireNotes(fkey, f.id);
  } else {
    loadHistory(fkey, () => panel?.id === f.id && panel.tab === "history");
  }
}

/* While you were away: what happened to this household's Sims since you last played them
   (other households' play can change them: new partners, babies, deaths, promotions…) */
async function loadAway(f) {
  const lp = lastPlayed(f);
  if (!lp) return;
  const fid = f.id, subjects = new Set(f.members.concat("family:" + f.id));
  let changes;
  try { changes = await turnChanges(f, lp.at); } catch { return; }
  if (panel?.kind !== "family" || panel.id !== fid || panel.tab !== "members" || !$("#awayBox")) return;
  const turn = lastTurnHtml(f, changes, subjects, true);
  if (turn) { $("#turnBox").innerHTML = turn.html; $("#turnFold summary").textContent = `Last turn · ${turn.when}`; $("#turnFold").hidden = false; }
  const away = changes.filter(c => subjects.has(c.subject) && c.stamp > lp.at + 90 && c.source !== "you" && c.field !== "funds");
  $("#awayBox").innerHTML = away.length
    ? feedHtml(away.slice(0, 20), true) + (away.length > 20 ? `<p class="hint">And ${away.length - 20} more in their Timeline tab.</p>` : "")
    : `<p class="hint" style="margin-top:0">Nothing has changed for them since you last played them ${esc(ago(lp.at))}.</p>`;
  $("#awayFold summary").textContent = `While you were away · ${away.length ? `${away.length} change${away.length === 1 ? "" : "s"}` : "nothing new"}`;
  $("#awayFold").hidden = false;
}

/* Couples in a household and what their children could look like. */
function familyBabiesHtml(members) {
  const seen = new Set(), rows = [];
  for (const m of members) {
    if (m.dead || seen.has(m.guid)) continue;
    const p = partnerOf(m);
    if (!p || seen.has(p.guid)) continue;
    seen.add(m.guid); seen.add(p.guid);
    const line = babyLine(m, p);
    if (line) rows.push(`<li><b>${esc(m.first)} &amp; ${esc(p.first)}</b>: ${esc(line)}</li>`);
  }
  return rows.length ? `<h3 class="sec">Future children (chances)</h3><ul class="babies">${rows.join("")}</ul>` : "";
}
/* Last turn: what happened while you played this household last time (from its last play
   session the tracker saw), so you can pick up the story where you left off. */
const turnFrom = ses => ses.after ?? ses.start ?? ses.end - 6 * 3600;
/* A household's own changes since its last turn began (or since `at`), however long ago that was (105: they were picked
   from the newest 800 of the whole neighbourhood, and only from its last 60 play sessions). */
async function turnChanges(f, at = Infinity) {
  const ses = rot().fams?.[f.id]?.turn, since = Math.min(at, ses ? turnFrom(ses) : at);
  const {changes} = await api(`/api/hood/${encodeURIComponent(current)}/history?limit=2000&fam=${f.id}${Number.isFinite(since) ? `&since=${since}` : ""}`);
  return changes;
}
function lastTurnHtml(f, changes, subjects, parts) {
  const ses = rot().fams?.[f.id]?.turn;
  if (!ses) return "";
  const lo = turnFrom(ses), hi = ses.end + 90;
  const inTurn = changes.filter(c => subjects.has(c.subject) && c.stamp > lo && c.stamp <= hi && c.source !== "you");
  const fund = inTurn.filter(c => c.field === "funds" && c.subject === "family:" + f.id).sort((a, b) => a.stamp - b.stamp);
  const delta = fund.length ? +fund[fund.length - 1].new - +fund[0].old : null;
  const events = inTurn.filter(c => c.field !== "funds");
  const bits = [ses.days != null ? daysTxt(ses.days) : "", ses.secs ? `${Math.round(ses.secs / 60)} minutes of real time` : "",
    delta ? `${delta > 0 ? "earned" : "spent"} ${money(Math.abs(delta))}` : ""].filter(Boolean);
  const body = (bits.length ? `<p class="hint" style="margin-top:0">${esc(bits.join(" · "))}</p>` : "")
    + (events.length ? feedHtml(events.slice(0, 15), true) + (events.length > 15 ? `<p class="hint">And ${events.length - 15} more in their Timeline tab.</p>` : "")
                     : `<p class="hint" style="margin-top:0">No big life events last turn.</p>`);
  return parts ? {html: body, when: when(ses.end)} : `<h3 class="sec">Last turn <small class="hint" style="font-weight:400">${esc(when(ses.end))}</small></h3>` + body;
}

