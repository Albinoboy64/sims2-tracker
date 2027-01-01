/* ================= stats ================= */
const SERIES = ["--s1", "--s2", "--s3", "--s4", "--s5", "--s6", "--s7", "--s8"].map(v => `var(${v})`);
let charts = [];
function niceMax(v) { if (v <= 0) return 1; const p = Math.pow(10, Math.floor(Math.log10(v))); for (const m of [1, 2, 2.5, 5, 10]) if (m * p >= v) return m * p; return 10 * p; }
const shortDate = t => new Date(t * 1000).toLocaleDateString([], {day: "numeric", month: "short"});
const compact = v => Math.abs(v) >= 1e6 ? (v / 1e6).toFixed(1).replace(/\.0$/, "") + "M" : Math.abs(v) >= 1e4 ? Math.round(v / 1e3) + "k" : Math.round(v).toLocaleString();
/* A small line of a headline's history (no axes): the shape, not the numbers, which are in the chart below. */
function sparkline(vals) {
  vals = vals.filter(v => v != null && isFinite(v));
  if (vals.length < 2) return `<svg class="spark" viewBox="0 0 100 24" aria-hidden="true"></svg>`;
  const lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1;
  const d = vals.map((v, i) => `${i ? "L" : "M"}${(i / (vals.length - 1) * 100).toFixed(1)} ${(21 - (v - lo) / span * 18).toFixed(1)}`).join("");
  return `<svg class="spark" viewBox="0 0 100 24" preserveAspectRatio="none" aria-hidden="true"><path d="${d}" fill="none" stroke="var(--s1)" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}
function lineChart(series, yfmt = compact, unit = "") {
  const W = 600, H = 230, L = 48, R = series.length <= 4 && series.length > 1 ? 92 : 14, T = 10, B = 26;
  const pts = series.flatMap(s => s.points);
  if (new Set(pts.map(p => Math.round(p[0]))).size < 2) return `<p class="hint">Not enough saves yet. This chart fills in as you play and save, or right away from <button class="btn link small" data-old-copies type="button">old saves you kept</button>, if you have any.</p>`;
  let t0 = Math.min(...pts.map(p => p[0])), t1 = Math.max(...pts.map(p => p[0]));
  if (t1 === t0) t1 = t0 + 86400;
  const ymax = niceMax(Math.max(...pts.map(p => p[1]))), ymin = Math.min(0, ...pts.map(p => p[1]));
  const x = t => L + (t - t0) / (t1 - t0) * (W - L - R), y = v => T + (1 - (v - ymin) / (ymax - ymin)) * (H - T - B);
  let g = "";
  for (let i = 0; i <= 4; i++) { const v = ymin + (ymax - ymin) * i / 4; g += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${yfmt(v)}</text>`; }
  for (let i = 0; i <= 3; i++) { const t = t0 + (t1 - t0) * i / 3; g += `<text x="${x(t)}" y="${H - 6}" text-anchor="${i === 0 ? "start" : i === 3 ? "end" : "middle"}">${shortDate(t)}</text>`; }
  const lines = series.map(s => {
    const sp = s.points.slice().sort((a, b) => a[0] - b[0]);
    let d = ""; sp.forEach((p, i) => { d += (i ? "L" : "M") + x(p[0]).toFixed(1) + " " + y(p[1]).toFixed(1); if (i < sp.length - 1) d += "H" + x(sp[i + 1][0]).toFixed(1); });
    const last = sp[sp.length - 1];
    return `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="2" stroke-linejoin="round"/>`
      + (sp.length === 1 ? `<circle cx="${x(last[0])}" cy="${y(last[1])}" r="4" fill="${s.color}"/>` : "")
      + (R > 20 ? `<text x="${W - R + 6}" y="${y(last[1]) + 4}" style="fill:var(--ink)">${esc(s.name.length > 12 ? s.name.slice(0, 11) + "…" : s.name)}</text>` : "");
  }).join("");
  const id = charts.push({kind: "line", series, x, t0, t1, L, R, W, H, yfmt, unit, times: [...new Set(pts.map(p => p[0]))].sort((a, b) => a - b)}) - 1;
  const times = charts[id].times.slice(-60);
  const table = `<details class="st-table"><summary>Show as table</summary><div class="st-scroll"><table class="pop"><thead><tr><th>When</th>${series.map(s => `<th>${esc(s.name)}</th>`).join("")}</tr></thead><tbody>`
    + times.slice().reverse().map(t => `<tr><td>${esc(when(t))}</td>${series.map(s => { const p = s.points.filter(q => q[0] <= t).sort((a, b) => b[0] - a[0])[0]; return `<td>${p ? esc(yfmt(p[1])) : ""}</td>`; }).join("")}</tr>`).join("")
    + `</tbody></table></div>${charts[id].times.length > 60 ? `<p class="hint">The latest 60 of ${charts[id].times.length} points.</p>` : ""}</details>`;
  return `<div class="chart" data-chart="${id}" tabindex="0" aria-describedby="chartKeys"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(series.map(s => s.name).join(", "))} over time">${g}${lines}<line class="xh" x1="0" x2="0" y1="${T}" y2="${H - B}" stroke="var(--muted)" stroke-dasharray="3 3" visibility="hidden"/></svg></div>`
    + (series.length > 1 ? `<div class="legend2">${series.map(s => `<span><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join("")}</div>` : "") + table;
}
function barList(items, fmt = v => v.toLocaleString(), color = SERIES[0]) {
  if (!items.length) return `<p class="hint">Nothing to show yet.</p>`;
  const max = Math.max(...items.map(i => i[1])) || 1;
  return `<div class="bars" style="grid-template-columns:max-content 1fr max-content">` + items.map(([label, v]) =>
    `<span class="lbl">${esc(label)}</span><span class="bar" title="${esc(label)}: ${fmt(v)}"><i style="width:${v / max * 100}%;background:${color}"></i></span><span class="val">${fmt(v)}</span>`).join("") + `</div>`;
}
/* Weddings, each once: both of a couple have a "partner" change in the save after it (103). A partner whose surname
   changed later isn't a wedding; a new one with the same first name is (426: they have a change of their own then). */
function weddingsOf(events) {
  const sims = simsByGuid(), bySave = new Map(), out = [];
  for (const e of events) {
    if (e.field !== "partner" || !e.new || e.new.includes("(")) continue;
    if (e.old && !e.old.includes("(") && e.old.split(" ")[0] === e.new.split(" ")[0] && !events.some(x => {
      const s = x.field === "partner" && x.stamp === e.stamp && x.subject !== e.subject && x.new && sims.get(x.subject), me = sims.get(e.subject);
      return s && me && e.new === fullName(s) && x.new === fullName(me) && (x.old || "").split(" ")[0] !== x.new.split(" ")[0]; })) continue;
    const seen = bySave.get(e.stamp) || bySave.set(e.stamp, []).get(e.stamp), me = sims.get(e.subject);
    const other = x => { const s = sims.get(x.subject);
      return (me && x.new === fullName(me)) || (s && e.new === fullName(s)) || (me?.tree?.spouses || []).includes(x.subject); };
    const i = seen.findIndex(x => x.subject !== e.subject && other(x));
    if (i >= 0) { seen.splice(i, 1); continue; }   // the other half of one already counted
    seen.push(e);
    out.push(e);
  }
  return out;
}
/* Promotions: a higher level in the same career. A first job, or a new career that starts higher, isn't one (104). */
function promotionsOf(events) {
  const moved = new Set(events.filter(e => e.field === "career").map(e => e.subject + "|" + e.stamp));
  return events.filter(e => e.field === "level" && +e.old > 0 && +e.new > +e.old && !moved.has(e.subject + "|" + e.stamp));
}
function stackedWeeks(events) {
  const wed = new Set(weddingsOf(events)), promoted = new Set(promotionsOf(events));
  const cats = [["New Sims", e => e.field === "new"], ["Birthdays", e => e.field === "age"], ["Promotions", e => promoted.has(e)],
    ["Weddings", e => wed.has(e)], ["Deaths", e => e.field === "dead" && e.new === "Yes"]];
  const wk = t => { const d = new Date(t * 1000); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); return d.getTime() / 1000; };
  const weeks = new Map();
  for (const e of events) for (let i = 0; i < cats.length; i++) if (cats[i][1](e)) { const k = wk(e.stamp); if (!weeks.has(k)) weeks.set(k, cats.map(() => 0)); weeks.get(k)[i]++; }
  const keys = [...weeks.keys()].sort((a, b) => a - b).slice(-16);
  if (!keys.length) return `<p class="hint">No life events recorded yet. Births, birthdays, promotions, weddings and deaths are counted here as they happen.</p>${historyStartHtml()}`;
  const W = 600, H = 220, L = 36, T = 10, B = 26, ymax = niceMax(Math.max(...keys.map(k => weeks.get(k).reduce((a, b) => a + b, 0))));
  const bw = Math.min(46, (W - L - 10) / keys.length - 6), step = (W - L - 10) / keys.length;
  const y = v => T + (1 - v / ymax) * (H - T - B);
  let g = "";
  for (let i = 0; i <= 4; i++) { const v = ymax * i / 4; g += `<line class="grid" x1="${L}" x2="${W - 10}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${Math.round(v)}</text>`; }
  keys.forEach((k, i) => {
    const cx = L + step * i + step / 2; let acc = 0;
    weeks.get(k).forEach((v, c) => { if (!v) return; const y0 = y(acc), y1 = y(acc + v); acc += v;
      g += `<rect x="${cx - bw / 2}" y="${y1 + 1}" width="${bw}" height="${Math.max(1, y0 - y1 - 2)}" rx="3" fill="${SERIES[c]}" data-tip="${esc(`Week of ${shortDate(k)}: ${v} ${cats[c][0].toLowerCase()}`)}"/>`; });
    if (keys.length <= 8 || i % Math.ceil(keys.length / 8) === 0) g += `<text x="${cx}" y="${H - 6}" text-anchor="middle">${shortDate(k)}</text>`;
  });
  return `<div class="chart" data-chart="bars"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Life events per week">${g}</svg></div>`
    + `<div class="legend2">${cats.map((c, i) => `<span><i class="sq" style="background:${SERIES[i]}"></i>${c[0]}</span>`).join("")}</div>`
    + `<details class="st-table"><summary>Show as table</summary><div class="st-scroll"><table class="pop"><thead><tr><th>Week of</th>${cats.map(c => `<th>${c[0]}</th>`).join("")}</tr></thead><tbody>`
    + keys.slice().reverse().map(k => `<tr><td>${esc(shortDate(k))}</td>${weeks.get(k).map(v => `<td>${v}</td>`).join("")}</tr>`).join("") + `</tbody></table></div></details>`;
}
/* Population: everyone living in the neighbourhood (townies too), by life stage, plus who is
   free to marry and who is near the end of their elder years. */
function populationCard() {
  const all = data.sims.filter(s => !s.dead && !s.gone && (s.first || s.last));
  const rows = STAGES.map(a => [a, all.filter(s => s.age === a && s.gender === "Female").length, all.filter(s => s.age === a && s.gender === "Male").length]).filter(r => r[1] + r[2]);
  const single = g => all.filter(s => ["Young Adult", "Adult"].includes(s.age) && s.gender === g && !s.partner).length;
  const w = single("Female"), m = single("Male");
  const old = all.filter(s => s.playable && elderLeft(s) != null && elderLeft(s) <= 5).sort((a, b) => elderLeft(a) - elderLeft(b));
  const grown = all.filter(s => ["Young Adult", "Adult"].includes(s.age)).length, elders = all.filter(s => s.age === "Elder").length;
  const warn = [];
  if (Math.min(w, m) < 3 && w + m) warn.push(`${Math.min(w, m) ? `Only ${Math.min(w, m)}` : "No"} single ${Math.min(w, m) === 1 ? `${w < m ? "woman is a young adult or adult" : "man is a young adult or adult"}` : `${w < m ? "women" : "men"} are young adults or adults`}. New households or townies would give your Sims more choice.`);
  if (elders > grown && grown) warn.push("There are more elders than adults. The neighbourhood is getting older.");
  return `<div class="card" id="stPop"><h3>Population</h3><p class="sub">Everyone living here, townies included</p>`
    + `<table class="pop"><thead><tr><th>Life stage</th><th>Women</th><th>Men</th></tr></thead><tbody>`
    + rows.map(([a, f, ma]) => `<tr><td>${a}</td><td>${f}</td><td>${ma}</td></tr>`).join("")
    + `<tr class="tot"><td>Total</td><td>${rows.reduce((t, r) => t + r[1], 0)}</td><td>${rows.reduce((t, r) => t + r[2], 0)}</td></tr></tbody></table>`
    + `<p class="pop-line">Single young adults and adults: <b>${w}</b> women, <b>${m}</b> men. <button class="btn link small" type="button" data-stats-partner>Find a partner</button></p>`
    + (old.length ? `<p class="pop-line">Elders near the end of their age bar: ${old.map(s => `<button class="simlink" data-open-sim="${s.guid}">${esc(fullName(s))}</button> <span class="hint">(${elderLeft(s) ? daysTxt(elderLeft(s)) : "no Sim days left"})</span>`).join(", ")}</p>` : "")
    + warn.map(x => `<p class="pop-line" style="color:var(--warn)">⚠ ${esc(x)}</p>`).join("") + `</div>`;
}
let statsFam = {hood: "", id: ""};   // (8.38) one household's stats, until another is chosen or the neighbourhood changes
async function openStats(fid) {
  if (typeof fid === "number" || fid === "") statsFam = {hood: current, id: fid};
  if (!hasData() || (panel && panelDirty && !await leaveTyping())) return;   // (8.35) a half-typed note isn't lost without asking
  if (!$("#statsview").classList.contains("show")) navRemember("stats");
  closeTree(); closePanel(true); closeMap(); closeCc();
  if (!$("#statsview").classList.contains("show")) statsReturn = document.activeElement;
  $("#statsview").classList.add("show");
  $("#statsClose").focus();
  $("#statsTitle").innerHTML = `Stats <small>${esc(data.name)} over time</small>`;   // (287) the side bar's name for it first
  $("#statsBody").innerHTML = loadingHtml("Working out the stats");
  let st;
  const hood = current, still = () => current === hood && $("#statsview").classList.contains("show");   // switched or closed meanwhile
  try { st = await api(`/api/hood/${encodeURIComponent(hood)}/stats`); }
  catch (e) { if (still()) $("#statsBody").innerHTML = errorCard("Couldn't work out the stats", e, () => still() && openStats()); return; }
  if (!still()) return;
  charts = [];
  const homes = data.families.filter(f => f.household && f.members.some(g => simsByGuid().get(g) && !simsByGuid().get(g).dead));
  const fam = statsFam.hood === hood && statsFam.id !== "" ? homes.find(f => f.id === statsFam.id) : null, mine = fam && new Set(fam.members.concat("family:" + fam.id));
  if (fam) $("#statsTitle").innerHTML = `Stats <small>The ${esc(fam.name)} household over time</small>`;
  const sims = simsByGuid(), rows = st.rows, ev = fam ? st.events.filter(e => mine.has(e.subject)) : st.events, last = rows[rows.length - 1] || {};
  const hh = fam ? [fam] : homes;
  const living = data.sims.filter(s => s.playable && !s.dead && !s.gone && (!fam || mine.has(s.guid)));
  const count = test => ev.filter(test).length;
  const tiles = [["Households", hh.length, ""], ["Sims in households", living.length, ""], ["Townies & other Sims", data.sims.filter(s => !s.playable && !s.dead && !s.gone && (s.first || s.last)).length, ""],
    ["Pets in households", (data.pets || []).filter(p => p.playable && !p.dead && !p.gone).length, `${(data.pets || []).filter(p => !p.playable && !p.dead && !p.gone).length} for sale, up for adoption or stray`],
    ["Total Family Funds", money(hh.reduce((a, f) => a + (f.funds || 0), 0)), ""],
    ["Births & new Sims", count(e => e.field === "new"), ""], ["Weddings", weddingsOf(ev).length, ""],
    ["Promotions", promotionsOf(ev).length, ""], ["Deaths", count(e => e.field === "dead" && e.new === "Yes"), ""]];
  const NOW = ["Townies & other Sims", "Pets in households"], THERE = ["Households", "Sims in households", "Total Family Funds"];   // (2410) today's figures sit with today's
  const small = list => list.map(([b, v, sm]) => `<div class="tile"><b>${b}</b><span>${typeof v === "number" ? v.toLocaleString() : v}</span>${sm ? `<small>${sm}</small>` : ""}</div>`).join("");
  // household wealth: from logged bank-account changes plus each save's summary
  const fundsPts = new Map();
  const addPt = (id, t, v) => { if (!fundsPts.has(id)) fundsPts.set(id, []); fundsPts.get(id).push([t, +v]); };
  for (const e of ev) if (e.field === "funds" && e.subject.startsWith("family:")) { const id = +e.subject.slice(7); if (!fundsPts.has(id) && e.old !== "") addPt(id, e.stamp - 1, e.old); addPt(id, e.stamp, e.new); }
  for (const r of rows) for (const [id, v] of Object.entries(r.funds || {})) addPt(+id, r.stamp, v);
  const richest = hh.slice().sort((a, b) => b.funds - a.funds).slice(0, 6);
  const wealth = richest.map((f, i) => ({name: famLabel(f), color: SERIES[i], points: (fundsPts.get(f.id) || []).concat([[data.stamp, f.funds]])}));
  const popSeries = [{name: "Sims in households", color: SERIES[0], points: rows.map(r => [r.stamp, r.members])}];
  const ages = ["Baby", "Toddler", "Child", "Teen", "Young Adult", "Adult", "Elder"].map(a => [a, living.filter(s => s.age === a).length]).filter(x => x[1]);
  const careers = Object.entries(living.reduce((m, s) => { if (s.career && s.job !== "Retired") m[s.career] = (m[s.career] || 0) + 1; return m; }, {})).sort((a, b) => b[1] - a[1]).slice(0, 10);
  const skillTotal = s => SKILLS.reduce((a, [k]) => a + skillPts(s.skills?.[k]), 0);
  const friendCount = new Map();   // counted once (it was worked out again for every comparison while sorting)
  for (const r of data.rels || []) if (r[4] & (REL.friend | REL.best) && !sims.get(r[1])?.dead) friendCount.set(r[0], (friendCount.get(r[0]) || 0) + 1);
  const friendsN = s => friendCount.get(s.guid) || 0;
  const rec = (title, s, detail) => s ? `<div class="record">${faceHtml(s)}<div><small>${title}</small><button class="simlink" data-open-sim="${s.guid}">${esc(fullName(s))}</button> <span class="hint">${esc(detail)}</span></div></div>` : "";
  const top = (list, f) => list.filter(s => f(s) > 0).sort((a, b) => f(b) - f(a))[0];   // nobody with 0 is "the most"
  const grown = living.filter(s => !["Baby", "Toddler"].includes(s.age));
  const skilled = top(grown, skillTotal), social = top(grown, friendsN), climber = top(living.filter(s => s.career && s.job !== "Retired"), s => +s.level || 0);
  const masters = living.filter(s => SKILLS.some(([k]) => (s.skills?.[k] || 0) >= 10));
  const rich = hh.slice().sort((a, b) => b.funds - a.funds)[0], big = hh.slice().sort((a, b) => b.members.length - a.members.length)[0];
  // four headlines, each with a small line of its history and the change since a week ago; a click jumps to its chart
  const weekAgo = data.stamp - 7 * 86400;
  const fundsAt = r => Object.values(r.funds || {}).reduce((a, v) => a + (+v || 0), 0);
  const evWeek = (from, to) => ev.filter(e => e.stamp > from && e.stamp <= to && ["new", "age", "dead", "partner", "level"].includes(e.field)).length;
  const head = [
    ["Sims in households", living.length, rows.map(r => r.members), "stSims", v => v.toLocaleString()],
    ["Total Family Funds", hh.reduce((a, f) => a + (f.funds || 0), 0), rows.map(fundsAt), "stFunds", v => money(v)],
    ["Households", hh.length, rows.map(r => Object.keys(r.funds || {}).length), "stRecords", v => v.toLocaleString()],   // (8.35) not Population
    ["Life events in the week before the last save", evWeek(weekAgo, data.stamp), [], "stEvents", v => v.toLocaleString(), evWeek(weekAgo - 7 * 86400, weekAgo)]];
  const before = (vals) => { let v = null; rows.forEach((r, i) => { if (r.stamp <= weekAgo) v = vals[i]; }); return v; };
  if (fam) {
    const pts = (fundsPts.get(fam.id) || []).slice().sort((a, b) => a[0] - b[0]);
    head.splice(0, 3, ["Sims in the household", living.length, null, "stStages", v => v.toLocaleString()],
      ["Family Funds", fam.funds || 0, pts.map(p => p[1]), "stFunds", v => money(v), pts.filter(p => p[0] <= weekAgo).pop()?.[1]]);
  }
  const headHtml = head.map(([label, now, vals, jump, fmt, prev]) => {
    const was = prev ?? (fam || !vals ? null : before(vals)), d = was == null ? null : now - was;
    const life = label.startsWith("Life"), ref = life ? "the week before" : "a week ago";
    const change = vals ? `<small>${d == null ? "No figure from a week ago yet" : d === 0 ? `Same as ${ref}`
      : `${d > 0 ? "▲" : "▼"} ${fmt(Math.abs(d))} ${life ? (d > 0 ? "more than" : "fewer than") : (d > 0 ? "up on" : "down on")} ${ref}`}</small>` : "";   // (a household's size has no figures from before)
    return `<button type="button" class="tile st-head" data-st-jump="${jump}"><b>${label}</b><span>${fmt(now)}</span>${vals ? sparkline(vals.slice(-30)) : ""}${change}</button>`;
  }).join("");
  const jumps = [["stHead", "Headlines"], ["stFunds", "Family Funds"], ["stEvents", "Life events"], ["stSims", "Sims in households"], ["stRecords", "Records"], ["stStages", "Life stages"], ["stPop", "Population"], ["stCareers", "Careers"]]
    .filter(([id]) => !fam || (id !== "stSims" && id !== "stPop")).map(([id, t]) => [id, fam && id === "stRecords" ? "Who stands out" : t]);
  $("#statsBody").innerHTML = `<label class="feed-fam st-fam">Household <select id="statsFam"><option value="">Everyone</option>${homes.slice().sort((a, b) => a.name.localeCompare(b.name)).map(f => opt(f.id, famLabel(f), f === fam)).join("")}</select></label>`
    + `<nav class="help-toc st-jumps" aria-label="Jump to">${jumps.map(([id, t]) => `<button class="chip-btn" data-st-jump="${id}">${t}</button>`).join("")}</nav>`
    + `<div class="tiles" id="stHead">${headHtml}</div>`
    + (fam ? "" : `<div class="tiles st-small">${small(tiles.filter(([b]) => NOW.includes(b)))}</div>`)
    + `<h3 class="sec">Since the tracker started</h3><div class="tiles st-small">${small(tiles.filter(([b]) => !NOW.includes(b) && !THERE.includes(b)))}</div>`
    + `<div class="cards">`
    + `<div class="card" id="stFunds"><h3>Family Funds</h3><p class="sub">${fam ? `The ${esc(fam.name)} household's` : `Family Funds of the ${richest.length} richest households,`} ${fam ? "Family Funds " : ""}each time you saved</p>${lineChart(wealth, v => "§" + compact(v))}</div>`
    + `<div class="card" id="stEvents"><h3>Life events per week</h3><p class="sub">What happened in your game, by the real-life week you played it</p>${stackedWeeks(ev)}</div>`
    + (fam ? "" : `<div class="card" id="stSims"><h3>Sims in households</h3><p class="sub">How many Sims live in your households, at each save</p>${lineChart(popSeries, v => Math.round(v).toLocaleString())}</div>`)
    + `<div class="card" id="stRecords"><h3>${fam ? "Who stands out" : "Neighbourhood records"}</h3><p class="sub">Right now, from your latest save</p><div class="records">`
    + (rich && !fam ? `<div class="record"><span class="face icon" aria-hidden="true">${ic("trophy")}</span><div><small>Richest household</small><button class="simlink" data-family="${rich.id}">${esc(rich.name)}</button> <span class="hint">${money(rich.funds)}</span></div></div>` : "")
    + (big && !fam ? `<div class="record"><span class="face icon" aria-hidden="true">${ic("home")}</span><div><small>Biggest household</small><button class="simlink" data-family="${big.id}">${esc(big.name)}</button> <span class="hint">${big.members.length} Sims</span></div></div>` : "")
    + rec("Most skilled", skilled, skilled ? `${skillTotal(skilled)} skill points` : "")
    + rec("Most friends", social, social ? `${friendsN(social)} friend${friendsN(social) === 1 ? "" : "s"}` : "")
    + rec("Most Reward points", top(living, s => s.asp_points || 0), `${(top(living, s => s.asp_points || 0)?.asp_points || 0).toLocaleString()} points`)
    + rec("Highest career level", climber, climber ? `${climber.job} (${climber.career} ${climber.level})` : "")
    + (masters.length ? `<div class="record"><span class="face icon" aria-hidden="true">${ic("star")}</span><div><small>Skill masters (a skill at 10)</small>${masters.slice(0, 8).map(s => `<button class="simlink" data-open-sim="${s.guid}">${esc(s.first)}</button>`).join(", ")}${masters.length > 8 ? ` and ${masters.length - 8} more` : ""}</div></div>` : "")
    + `</div></div>`
    + `<div class="card" id="stStages"><h3>Life stages</h3><p class="sub">${fam ? "Who lives there" : "Sims in households"} right now</p>${barList(ages)}</div>`
    + (fam ? "" : populationCard())
    + `<div class="card" id="stCareers"><h3>Careers</h3><p class="sub">Sims in ${fam ? "the household" : "households"} working in each career</p>${barList(careers)}</div>`
    + `</div><p class="hint">Stats build up each time you save. Family Funds and life events go back to when the tracker started watching this neighbourhood.</p>`;
}
const tip = $("#tip2");
$("#statsBody").addEventListener("mousemove", e => {
  const r = e.target.closest("[data-tip]");
  if (r) { tip.innerHTML = esc(r.dataset.tip); tip.classList.add("show"); tip.style.left = Math.min(innerWidth - tip.offsetWidth - 8, e.clientX + 14) + "px"; tip.style.top = (e.clientY + 14) + "px"; return; }
  const ch = e.target.closest(".chart[data-chart]"), c = ch && charts[+ch.dataset.chart];
  if (!c || c.kind !== "line") { tip.classList.remove("show"); return; }
  const svg = ch.querySelector("svg"), b = svg.getBoundingClientRect(), vx = (e.clientX - b.left) / b.width * c.W;
  if (vx < c.L || vx > c.W - c.R) { tip.classList.remove("show"); ch.querySelector(".xh").setAttribute("visibility", "hidden"); return; }
  chartAt(ch, c, c.t0 + (vx - c.L) / (c.W - c.L - c.R) * (c.t1 - c.t0), e.clientX, e.clientY);
});
/* The values at time t on a line chart: the crosshair, and the read-out by the pointer (or by the chart, from the keyboard). */
function chartAt(ch, c, t, px, py) {
  const vals = c.series.map(s => { const before = s.points.filter(p => p[0] <= t).sort((a, b) => b[0] - a[0])[0]; return [s, before]; }).filter(x => x[1]);
  if (!vals.length) { tip.classList.remove("show"); return; }
  const vx = c.L + (t - c.t0) / (c.t1 - c.t0) * (c.W - c.L - c.R);
  const xh = ch.querySelector(".xh"); xh.setAttribute("x1", vx); xh.setAttribute("x2", vx); xh.setAttribute("visibility", "visible");
  tip.innerHTML = `<b>${esc(when(t))}</b>` + vals.map(([s, p]) => `<div class="row"><i style="background:${s.color}"></i>${esc(s.name)}<span class="spacer"></span><b>${esc(c.yfmt(p[1]))}</b></div>`).join("");
  tip.classList.add("show"); tip.style.left = Math.min(innerWidth - tip.offsetWidth - 8, px + 14) + "px"; tip.style.top = (py + 14) + "px";
  $("#chartSay").textContent = `${when(t)}: ` + vals.map(([s, p]) => `${s.name} ${c.yfmt(p[1])}`).join(", ");
}
$("#statsBody").addEventListener("keydown", e => {   // ← and → go from point to point on a line chart
  const ch = e.target.closest?.(".chart[data-chart]"), c = ch && charts[+ch.dataset.chart];
  if (!c || c.kind !== "line" || !["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
  e.preventDefault();
  const n = c.times.length, cur = c.at ?? n - 1;
  c.at = e.key === "Home" ? 0 : e.key === "End" ? n - 1 : Math.max(0, Math.min(n - 1, cur + (e.key === "ArrowLeft" ? -1 : 1)));
  const b = ch.getBoundingClientRect(), t = c.times[c.at];
  chartAt(ch, c, t, b.left + (c.L + (t - c.t0) / (c.t1 - c.t0) * (c.W - c.L - c.R)) / c.W * b.width, b.top + 20);
});
$("#statsBody").addEventListener("focusout", e => { if (e.target.matches?.(".chart")) { tip.classList.remove("show"); e.target.querySelector(".xh")?.setAttribute("visibility", "hidden"); } });
$("#statsBody").addEventListener("mouseleave", () => { tip.classList.remove("show"); document.querySelectorAll(".xh").forEach(x => x.setAttribute("visibility", "hidden")); });
$("#statsBody").addEventListener("click", e => {
  const s = e.target.closest("[data-open-sim]"); if (s) return openPanel({kind: "sim", guid: s.dataset.openSim, tab: "overview"});
  const f = e.target.closest("[data-family]"); if (f) return openPanel({kind: "family", id: +f.dataset.family, tab: "members"});
  const j = e.target.closest("[data-st-jump]"); if (j) { const t = $("#" + j.dataset.stJump); t?.scrollIntoView({block: "start", behavior: smooth()}); t?.querySelector(".chart")?.focus({preventScroll: true}); }
});
let statsReturn = null;
const closeStats = () => {
  const was = $("#statsview").classList.contains("show");
  $("#statsview").classList.remove("show"); tip.classList.remove("show"); navTidy();
  if (was && statsReturn?.isConnected) statsReturn.focus();
  statsReturn = null;
};
$("#statsBtn").onclick = () => openStats((hasData() ? lookFam() : null) ?? "");
$("#statsBody").addEventListener("change", async e => { if (e.target.id === "statsFam") { await openStats(e.target.value === "" ? "" : +e.target.value); $("#statsFam")?.focus({preventScroll: true}); } });
$("#statsClose").onclick = closeStats;

/* ================= more columns than fit ================= */
/* (443) On a laptop's screen (under 1,500 px) long words wrap and notes are cut shorter, only when the table wouldn't fit without.
   (614) Still too wide, notes become their mark alone; (616) and when even that isn't enough, it scrolls sideways with everything
   at its usual size. Each try lays the whole table out, so what fitted is kept while the columns, rows and window are the same. */
const narrowScreen = matchMedia("(max-width: 1500px)");
let fitted = "";
function fitCols(again) {
  const m = $("#main"), g = $("#grid");
  if (!g || trackerClosed) return;
  const put = n => { g.classList.toggle("tight", n > 0); g.classList.toggle("tighter", n > 1); }, over = () => m.scrollWidth > m.clientWidth + 1;
  const now = [m.clientWidth, narrowScreen.matches, document.documentElement.dataset.density, document.documentElement.style.cssText, g.tHead?.textContent, g.tBodies[0]?.rows.length].join("|");
  if (now === fitted && !again && !(over() && !g.dataset.wide)) return;
  fitted = now; delete g.dataset.wide;
  for (const n of narrowScreen.matches ? [0, 1, 2] : [0]) { put(n); if (!over()) return; }
  put(0); g.dataset.wide = "1";
}
function updateEdges() {
  if (trackerClosed || !$("#main")) return;   // the page was replaced by "closed" or "updated"
  const m = $("#main"), over = m.scrollWidth - m.clientWidth, x = m.scrollLeft;
  const sbW = m.offsetWidth - m.clientWidth, sbH = m.offsetHeight - m.clientHeight;
  const right = over > 4 && x < over - 4, left = x > 4;
  $("#moreL").hidden = !left;
  $("#moreL").style.bottom = (sbH + 16) + "px";
  const head = $("#grid thead");
  if (head) m.style.setProperty("--headh", head.offsetHeight + "px");   // household rows stick just under the headings
  $("#edgeR").style.right = sbW + "px";
  $("#edgeR").style.bottom = $("#edgeL").style.bottom = sbH + "px";
  $("#edgeR").classList.toggle("on", right); $("#edgeL").classList.toggle("on", left);
  m.classList.toggle("scrolled-x", left);
}
$("#main").addEventListener("scroll", updateEdges, {passive: true});
addEventListener("resize", () => { fitCols(); updateEdges(); });
new ResizeObserver(() => { updateEdges(); requestAnimationFrame(() => fitCols()); }).observe($("#main"));
const smooth = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
$("#moreL").onclick = () => $("#main").scrollTo({left: 0, behavior: smooth()});

/* ================= TS2 Extender: the main-screen note, install / update / undo (modinstall.py) ================= */
let playingNow = null, gmPlan = null, gmBusy = false, gmProgNow = "";
const gmState = () => fbState[current];
async function loadModsNote(fresh) {
  const hood = current;
  if (!hood) return;
  if (!fbState[hood] || fresh) {
    try { fbState[hood] = await api(`/api/hood/${encodeURIComponent(hood)}/firstborn`); } catch { return; }
    if (hood === current) liveRail();
  }
  if (hood === current) renderModsNote();
}
function renderModsNote() {
  const st = gmState(), n = st?.note, el = $("#modsNote");
  if (!el) return;
  if (st?.copies?.length > 1 && st.location && !gmBusy) {   // two installs of one edition share these saves: ask once which one is played
    el.innerHTML = `<div class="mods-note" role="status">${ic("games")}<span class="mn-text">This save folder is used by more than one copy of the game. Which one do you play? The tracker then checks the right one for mods and the Live link.</span><span class="mn-btns">`
      + st.copies.map(c => `<button class="btn small" type="button" data-gm="copy" data-install="${esc(c.install)}" title="${esc(c.install)}">${esc(c.name)}</button>`).join("") + `</span></div>`;
    return;
  }
  if (!st?.install || !st.location || !n?.kind || st.snoozed || gmBusy) { if (!gmBusy) el.innerHTML = ""; return; }
  if (n.kind === "remove") {   // TS2 Extender on an edition it stops from starting
    el.innerHTML = `<div class="mods-note" role="alert"><span aria-hidden="true">⚠</span><span class="mn-text"><b>TS2 Extender</b> is in this game, but it doesn't work with this edition (${esc(st.edition || "this game")}). Undo it in the Live panel.</span><span class="mn-btns">
      <button class="btn small primary" type="button" data-gm="manage">Open in Live</button>
      <button class="btn small" type="button" data-gm="snooze" title="Hide this note for 30 days">Not now</button></span></div>`;
    return;
  }
  const text = n.kind === "install" ? "Your game doesn't have <b>TS2 Extender</b>: it fixes First-Born Syndrome, ageing that stops working in old saves, pink flashing and more, and lets Live show your Sims as you play."
    : n.kind === "switch" ? "You're using <b>Sims2RPC</b>. Its author now recommends <b>TS2 Extender</b>, which works without a launcher. Switch?"
    : n.kind === "fixer" ? `The Legacy Collection Fixer put in its own, older <b>TS2 Extender</b>${(n.loaders || []).length > 1 ? " and a second loader, so it may load twice" : ""}. Fix it?`
    : `Update <b>TS2 Extender</b> (${esc(n.installed)} → ${esc(n.latest)})?`;
  el.innerHTML = `<div class="mods-note" role="status">${ic("puzzle_piece")}<span class="mn-text">${text}</span><span class="mn-btns">
    <button class="btn small" type="button" data-gm="what">What it fixes</button>
    <button class="btn small primary" type="button" data-gm="manage">Open in Live</button>
    <button class="btn small" type="button" data-gm="how">How to do it</button>
    <button class="btn small" type="button" data-gm="snooze" title="Hide this note for 30 days">Not now</button></span></div>`;
}
function gmFixesHtml(st) {
  const f = st.fixes || {}, list = xs => `<ul>${(xs || []).map(x => `<li>${esc(x)}</li>`).join("")}</ul>`;
  const e = f.extender || {}, r = f.rpc || {};
  return `<p><b>TS2 Extender</b> by ${esc(e.author || "LazyDuchess")} (<a href="${esc(e.url)}" target="_blank" rel="noopener noreferrer">its page on GitHub</a>), for the Steam version of the Legacy Collection only.</p>
    <p><b>Fixes:</b></p>${list(e.fixes)}<p><b>Adds:</b></p>${list(e.features)}`
    + (st.rpc ? `<details><summary>Sims2RPC, which you have</summary><p class="hint">${esc(r.note || "")}</p>${list(r.fixes)}${list(r.features)}</details>` : "")
    + (st.latest ? `<p class="hint">Latest version: ${esc(st.latest.version)}${st.latest.published ? ` (${esc(st.latest.published)})` : ""}.</p>` : "");
}
function gmHowHtml(st) {
  const lc = /legacy/i.test(st.install || "");
  return `<ol>
    <li>Close The Sims 2.</li>
    <li>On <a href="${esc(st.fixes?.extender?.url || "https://github.com/LazyDuchess/TS2-Extender")}/releases/latest" target="_blank" rel="noopener noreferrer">TS2 Extender's releases page</a>, download <b>TS2.Extender.…${lc ? ".LC" : ".UC"}.zip</b> (${lc ? "Legacy Collection" : "Ultimate Collection"}) and unzip it.</li>
    <li>Copy its <b>TSBin</b> and <b>TSData</b> folders into <code>${esc(st.tsbin ? st.tsbin.replace(/[\\/]TSBin$/i, "") : "the game's program folder")}</code>, replacing the files there.${lc ? "" : " If you already use another .asi mod, skip TSBin\\dsound.dll."}</li>
    <li>Copy what's inside its <b>Documents</b> folder into <code>${esc(st.location || "")}</code>.</li>
    <li>Start the game, press Ctrl+Shift+C and type <code>ts2extender</code>: it shows the version.</li></ol>
    <p class="hint">Windows may ask for permission to copy into Program Files. Antivirus tools sometimes flag the .asi file; that's expected for this kind of mod.</p>`
    + (gmPlan ? `<p><button class="btn small" type="button" data-gm="show">Open the files the tracker already downloaded and checked</button></p>` : "");
}
const gmShort = (p, st, plan) => {
  const root = (plan?.game_root || "").toLowerCase(), docs = (plan?.user_dir || st.location || "").toLowerCase();
  if (root && p.toLowerCase().startsWith(root)) return "The game's program folder" + p.slice(root.length);   // (8.37, item 22)
  if (docs && p.toLowerCase().startsWith(docs)) return "Documents" + p.slice(docs.length);
  return p;
};
const GM_DOING = {copy: "save that", snooze: "hide it", show: "show it", latest: "check GitHub for the latest version", "bridge-on": "add the Live link", "bridge-off": "turn the Live link off", undo: "undo the install", finish: "finish putting it back"};
/* Live's TS2 Extender and Live link section, opened and in view, with the keyboard there (Part 8, P7: its only home). */
function openLiveGame() {
  openPanel({kind: "live"});
  if (panel) panel.gameBox = true;
  let tries = 0, held = 0, got = false;   // Live draws this part once it has read TS2 Extender's state
  const go = () => {
    const box = $("#liveGame");
    if (!box) {
      if (panel?.kind !== "live") return;
      if (++tries < 40) return void setTimeout(go, 120);
      // (review of 8617a8e) nothing came: say so where the player is, with a way to try again
      $("#liveGameMissing")?.remove();
      const p = document.createElement("div");
      p.className = "banner"; p.id = "liveGameMissing"; p.setAttribute("role", "alert");
      p.innerHTML = `⚠ <div>${esc(couldnt("show TS2 Extender in Live", panel.fbErr || new Error("the tracker hasn't checked your game yet")).replace(/ Try again\.$/, ""))} ${gmLiveLink("Try again")}</div>`;
      $("#dBody").prepend(p);
      p.querySelector("button").focus({preventScroll: true});
      return;
    }
    $("#liveGameMissing")?.remove();
    if (box.tagName === "DETAILS") box.open = true;
    box.scrollIntoView({block: "start", behavior: smooth()});
    const at = box.querySelector(":scope > summary, :scope > h3");   // its own heading, never a More inside
    if (at && !at.matches("summary")) at.tabIndex = -1;
    at?.focus({preventScroll: true});
    setTimeout(again, 120);
  };
  // (8.43) then watched for a moment: the panel may still be sliding in, and Live draws itself again as the game's state
  // comes in. Counted apart from the wait above, so a slow PC gets the keyboard there too. A player who moves on is left alone.
  const again = () => {
    const at = $("#liveGame")?.querySelector(":scope > summary, :scope > h3"), a = document.activeElement;
    if (panel?.kind !== "live" || !at || ++held > 20) return;
    if (a === at) got = true;
    else if (a === document.body || !got && (a?.id === "dName" || !$("#drawer").contains(a))) {
      if (!at.matches("summary")) at.tabIndex = -1;
      at.focus({preventScroll: true});
    } else return;
    setTimeout(again, 120);
  };
  setTimeout(go, 120);
}
async function gmAct(act, btn) {
  const st = gmState(), hood = current;
  if (!st) return;
  try {
    if (act === "manage") return openLiveGame();
    if (act === "copy") {
      await api("/api/gamemods", {hood, action: "copy", install: btn.dataset.install});
      fbState[hood] = await api(`/api/hood/${encodeURIComponent(hood)}/firstborn`);
      if (hood === current) { renderModsNote(); liveLinkChanged(hood); }
      toast("Noted: the tracker checks that copy of the game.");
      return;
    }
    if (act === "snooze") { await api("/api/gamemods", {hood, action: "snooze"}); st.snoozed = true; store.set("liveLater", true); liveRail(); renderModsNote(); toast("Hidden for 30 days. The Live panel has it any time."); return; }
    if (act === "what") {
      api("/api/gamemods", {hood, action: "latest"}).then(r => { fbState[hood] = r; renderModsNote(); }).catch(() => {});
      const inLive = panel?.kind === "live";   // (Part 8, P7) installing starts from Live only
      if (await ask({title: "What TS2 Extender fixes", html: gmFixesHtml(st), ok: st.extender ? "Close" : inLive ? "Install TS2 Extender for me…" : "Open in Live", no: "Not now", info: !!st.extender}) && !st.extender) return inLive ? gmDoIt() : openLiveGame();
      return;
    }
    if (act === "how") { await ask({title: "Install TS2 Extender yourself", html: gmHowHtml(st), info: true}); return; }
    if (act === "show") { await api("/api/gamemods", {hood, action: "show", plan: gmPlan?.id}); return; }
    if (act === "latest") {
      toast("Checking GitHub for TS2 Extender's latest version…");
      fbState[hood] = await api("/api/gamemods", {hood, action: "latest"});
      toast(`TS2 Extender's latest version is ${fbState[hood].latest?.version}`);
    } else if (act === "doit") { return gmDoIt(); }
    else if (act === "bridge-on" || act === "bridge-off") {
      if (act === "bridge-off" && !await sure("Turn the Live link off?", "The Live link is taken out of the game, so Playing now and live details stop until you add it again.", "Turn it off")) return;
      // (owner, 20 Dec: in or out only while the game is closed; the tracker says so if it's open, as the other routes do)
      fbState[hood] = await api("/api/gamemods", {hood, action: "bridge", on: act === "bridge-on"});
      toast(act === "bridge-on" ? "Live link added or updated. It starts the next time you start the game." : "Live link taken out. The game stops using it the next time you start the game.");
    } else if (act === "undo") {
      const r = await gmUndo(hood, btn.dataset.backup);
      if (!r) return;
      toast(r.left?.length ? `Undone, except ${r.left.length} file${r.left.length === 1 ? "" : "s"} changed since: ${r.left.map(p => p.split(/[\\/]/).pop()).join(", ")}` : "Undone: your game is as it was before.", false, 7000);
    } else if (act === "finish") {
      const r = await api("/api/gamemods", {hood, action: "finish"});
      fbState[hood] = r.state;
      if (r.stuck) await gmStuck(hood, r);
      else toast(r.ok ? (r.note ? `Put back. ${r.note}` : "Put back") : couldnt("finish putting it back", r.error || "it isn't finished yet"), !r.ok, 0, {keep: !!r.note});
    }
    renderModsNote();
    if (["bridge-on", "bridge-off", "undo", "finish"].includes(act)) liveLinkChanged(hood);
    gmCcRefresh();
    liveRail();
    if (panel && ["live", "settings"].includes(panel.kind)) renderPanel();   // (7.62: the controls are there too)
  } catch (e) { toast(couldnt(GM_DOING[act] || "do that", e), true); }
}
/* (plan 304) Finish couldn't put everything back (a damaged copy in the backup, a file Windows won't let go): what's left
   by name, then another try later or Leave it as it is, which touches no file and lets TS2 Extender be installed again. */
async function gmStuck(hood, r) {
  const li = f => `<li><b>${esc(f.path)}</b>${f.added ? "<br>Added by the install, and still there." : f.kept ? `<br>The original is kept at ${esc(f.kept)}` : "<br>The backup has no copy of the original."}</li>`;
  const leave = await ask({title: "Some files couldn't be put back", ok: "Leave it as it is", no: "Try again later", html: `<p>${esc(r.error || "")}</p>
    <ul>${r.stuck.map(li).join("")}</ul>
    <p>If a file was in use, close other programs and press Finish putting it back again.</p>
    <p><b>Leave it as it is</b> stops the tracker trying. It changes no files, and you can install TS2 Extender again. Steam's "Verify integrity" or the EA app's "Repair" can bring back the game's own files.</p>`});
  if (!leave) return;
  const got = await api("/api/gamemods", {hood, action: "leave"});
  fbState[hood] = got.state;
  toast(got.ok ? "Left as it is. The backup is kept." : couldnt("leave it as it is", got.error || "the game is open"), !got.ok);
}
/* (8.35) Undo of a TS2 Extender install, from Live or Tracker's changes: the files it puts back or takes out named
   first, Windows' permission prompt said before it comes, and a bar while it runs. The answer, or null if not asked to. */
async function gmUndo(hood, backup) {
  const p = await api("/api/gamemods", {hood, action: "undo_plan", backup}), files = p.files || [];
  const shown = files.slice(0, 15), more = files.length > shown.length ? `<li>and ${files.length - shown.length} more</li>` : "";
  if (!await ask({title: "Undo the TS2 Extender install?", ok: "Undo",
      html: "<p>The tracker puts back every file it replaced or set aside, and takes out the files it added (the Live link too). Files changed since by something else are left alone and listed.</p>"
        + (shown.length ? `<ul class="ask-list">${shown.map(f => `<li><code>${esc(f.path)}</code>: ${f.added ? "taken out" : "put back as it was"}</li>`).join("")}${more}</ul>` : "")
        + (p.needs_admin ? `<p>The game is in a protected folder, so <b>Windows will ask for permission</b>.</p>` : "")})) return null;
  gmProgress(progHtml(null, p.needs_admin ? "Waiting for Windows' permission prompt, then putting files back" : "Putting files back"));
  try {
    const r = await api("/api/gamemods", {hood, action: "undo", backup});
    fbState[hood] = r.state;
    if (!r.ok) throw new Error(r.error || "nothing was changed");
    return r;
  } finally { gmProgress(""); renderModsNote(); }
}
function gmCcRefresh() {   // the Game mods list is worked out again by the server
  if (ccOpen()) ccRefresh(true);
}
/* What an install is doing, on the main screen's note and in every TS2 Extender card on screen (Live, Settings). */
function gmProgress(html) {
  gmProgNow = html;
  $("#modsNote").innerHTML = html ? `<div class="mods-note">${html}</div>` : "";
  document.querySelectorAll(".gm-prog").forEach(el => { el.innerHTML = html; });
  document.querySelectorAll('[data-gm="doit"]').forEach(b => { b.disabled = !!html; });
}
async function gmDoIt() {
  const hood = current, st = gmState();
  if (gmBusy) return toast("TS2 Extender is already being installed");
  if (!st) return;
  if (st.warn && !await ask({title: gmRiskTitle(st.warn), ok: "Install at my own risk", no: "Cancel",
      html: `<div class="ask-p">${shortMoreHtml(st.warn)}</div><p class="hint">${esc(st.edition || "This copy")}. TS2 Extender's own page says it's tested with the Steam Legacy Collection and the Ultimate Collection.</p>`})) return;
  gmBusy = true;
  gmProgress(progHtml(null, "Downloading TS2 Extender from its author's GitHub page and checking it"));
  const done = () => { gmBusy = false; gmProgress(""); renderModsNote(); };
  let plan;
  try { plan = await api("/api/gamemods", {hood, action: "prepare"}); }
  catch (e) { done(); return toast(couldnt("get TS2 Extender ready", e), true); }
  gmPlan = plan;
  const verb = st.rpc ? "Use" : plan.update_from || st.extender ? "Update" : "Install";
  const group = (ops, label) => { const xs = plan.changes.filter(c => ops.includes(c.op)); return xs.length ? `<p><b>${label}</b> (${xs.length})</p><ul class="gm-list">${xs.map(c => `<li><code>${esc(gmShort(c.path, st, plan))}</code>${c.why ? ` <small class="hint">${esc(c.why)}</small>` : ""}</li>`).join("")}</ul>` : ""; };
  const q = plan.questions.find(x => x.id === "loader");
  let loader = q?.default || "keep", addBridge = !st.warn;   // not tried with this copy: TS2 Extender on its own first
  const html = `<p>TS2 Extender <b>${esc(plan.version)}</b> for the ${plan.edition === "LC" ? "Legacy Collection" : "Ultimate Collection and disc copies"}, downloaded from its author's GitHub release and checked to be exactly the file they released.</p>`
    + `<p class="hint" style="word-break:break-all">The game's program folder: <code>${esc(plan.game_root)}</code><br>Documents: <code>${esc(plan.user_dir)}</code></p>`
    + group(["add"], "Added") + group(["replace"], "Replaced (the old ones are backed up)") + group(["aside"], "Set aside (moved into the backup, not deleted)")
    + (q ? `<div class="gm-q"><p style="margin-top:0">${esc(q.text)}</p>${Object.entries(q.options).map(([k, t]) => `<label><input type="radio" name="gmLoader" value="${esc(k)}"${k === loader ? " checked" : ""}> ${esc(t)}</label>`).join(" &nbsp; ")}</div>` : "")
    + `<p><label><input type="checkbox" id="gmBridge"${addBridge ? " checked" : ""}> Also add the Live link (read-only: shows where you're playing and lets you jot notes from the cheat console)</label>`
    + (st.warn ? `<br><small class="hint">Left off for a copy TS2 Extender hasn't been tried with, so you know which one to blame if the game won't start. Add it later from the Live panel.</small>` : "") + `</p>`
    + (plan.needs_admin ? `<p>The game is in a protected folder, so <b>Windows will ask for permission</b>. It asks about Python, the program the tracker runs on.</p>` : "")
    + (plan.rpc ? `<p>From now on, start the game the normal way (EA app, Steam or its shortcut), not with Sims2RPC.exe.</p>` : "")
    + `<p class="hint">Everything replaced or set aside is backed up first, and Undo in the Live panel takes it all out. Keep the game closed until it's done.</p>`
    + await memWarnHtml(`hood=${encodeURIComponent(hood)}`);
  const onChange = e => { if (e.target.name === "gmLoader") loader = e.target.value; if (e.target.id === "gmBridge") addBridge = e.target.checked; };
  document.addEventListener("change", onChange);
  const yes = await ask({title: `${verb} TS2 Extender ${plan.version}?`, html, ok: `${verb} now`, no: "Cancel"});
  document.removeEventListener("change", onChange);
  if (!yes) return done();
  gmProgress(progHtml(null, plan.needs_admin ? "Waiting for Windows' permission prompt, then copying" : "Backing up and copying"));
  let r;
  try { r = await api("/api/gamemods", {hood, action: "apply", plan: plan.id, answers: q ? {loader} : {}, bridge: addBridge, risk_ok: !!st.warn}); }
  catch (e) { done(); return toast(couldnt("install TS2 Extender", e), true); }
  fbState[hood] = r.state;
  done();
  if (panel && ["live", "settings"].includes(panel.kind)) renderPanel();
  liveLinkChanged(hood);
  if (r.declined) { await ask({title: "Nothing was changed", html: `<p>Windows' permission prompt was declined, so the tracker didn't touch your game. You can copy the files yourself instead:</p>` + gmHowHtml(fbState[hood]), info: true}); return; }
  if (!r.ok) {   // (part 9) "as it was" only when it is: a helper still running or a failed rollback leaves a change to finish
    const after = r.interrupted ? "The tracker finishes putting your game back. Keep the game closed: it does this when it next starts, or when you press Finish putting it back in the Live panel."
      : "Your game is as it was.";
    await ask({title: "TS2 Extender wasn't installed", html: `<p>${esc(r.error || "The tracker couldn't say why. Try again.")}</p><p>${after}</p>`, info: true});
    if (r.interrupted) { renderModsNote(); if (panel && ["live", "settings"].includes(panel.kind)) renderPanel(); }
    return;
  }
  await ask({title: `TS2 Extender ${plan.version} is in`, info: true, html: `<ul>
    <li>To check in the game: press <b>Ctrl+Shift+C</b> and type <code>ts2extender</code>. It shows the version. A new splash screen also appears as the game starts.</li>
    <li>If Steam's "Verify integrity" or the EA app's "Repair" runs, it can undo mods. The note on the main screen comes back if so.</li>
    <li>Antivirus tools sometimes flag the .asi file. That's expected for this kind of mod (TS2 Extender's own page says so).</li>
    <li>${st.warn ? "<b>If the game crashes or won't start</b>, open" : "Changed your mind?"} Undo in the Live panel puts everything back.</li></ul>`});
  gmCcRefresh();
}
document.addEventListener("click", e => { const b = e.target.closest?.("[data-gm]"); if (b) { e.preventDefault(); gmAct(b.dataset.gm, b); } });

/* ================= updates ================= */
let UPD = null;
async function loadUpdate() {
  try { UPD = await api("/api/update"); } catch { return; }
  renderUpdBanner();
  if (panel?.kind === "settings") renderUpdBox();
  if (UPD.rolled_back && !rollbackTold) {   // the launcher put the previous version back: say so in a notice
    rollbackTold = true;
    const box = $("#updNote");
    box.innerHTML = `<span class="ic-slot" data-ic="warning" aria-hidden="true"></span><span><b>The new version${UPD.rolled_back !== "?" ? ` (${esc(UPD.rolled_back)})` : ""} didn't start,</b> `
      + `so the previous one was put back. Your data is safe. You can try again later from Settings.</span><button class="btn small" type="button" data-upd-seen>OK</button>`;
    drawIcons(box); box.hidden = false;
  } else if (UPD.data_put_back && !dataBackTold && !UPD.rolled_back) {   // (audit of 8.47, item 18) tracker.db was damaged
    dataBackTold = true;
    const box = $("#updNote"), d = UPD.data_put_back;
    box.innerHTML = `<span class="ic-slot" data-ic="warning" aria-hidden="true"></span><span><b>The tracker's data was damaged,</b> so its daily data copy from ${esc(/^\d{4}-\d\d-\d\d$/.test(d.from) ? vDate(new Date(d.from + "T12:00").getTime() / 1000) : d.from)} is being used. `
      + `Your saves aren't affected. Notes and history added since then are missing. If you've switched versions since then, check Versions &amp; backups. `
      + `The damaged file is kept as ${esc(d.kept)}.</span><button class="btn small" type="button" data-upd-seen="data">OK</button>`;
    drawIcons(box); box.hidden = false;
  } else if (UPD.in_game_folder && store.get("inGameTold", "") !== UPD.in_game_folder && !UPD.rolled_back && !UPD.available) {   // (1330)
    const box = $("#updNote");
    box.innerHTML = `<span class="ic-slot" data-ic="warning" aria-hidden="true"></span><span><b>The tracker is kept inside the game's own folder,</b> ${esc(UPD.in_game_folder)}. `
      + `It still works, but the game reads what's in there, and removing the game could take your notes with it. Close the tracker and move its whole folder somewhere else, such as C:\\Sims 2 Tracker.</span><button class="btn small" type="button" data-upd-seen="folder">OK</button>`;
    drawIcons(box); box.hidden = false;
  }
}
document.addEventListener("click", e => {
  const seen = e.target.closest("[data-upd-seen]");
  if (!seen) return;
  if (seen.dataset.updSeen === "folder") { store.set("inGameTold", UPD.in_game_folder); $("#updNote").hidden = true; $("#updNote").innerHTML = ""; return renderUpdBanner(); }
  $("#updNote").hidden = true; $("#updNote").innerHTML = "";
  if (seen.dataset.updSeen === "data") UPD.data_put_back = null;
  api("/api/update", {action: seen.dataset.updSeen === "data" ? "data_seen" : "rollback_seen"}).catch(() => {});
  renderUpdBanner();
});
let dataBackTold = false, rollbackTold = false, updInstalling = false;
/* A new version: a pop-up once each time the tracker starts (or when one turns up while it runs), and
   "Update ready" in the top-right corner for as long as it's waiting. */
let updPopped = false;
function renderUpdBanner() {
  const chip = $("#updChip");
  // (stage 10) a version you went back from isn't put in front of you again; Settings still offers it
  const offer = !!UPD?.available && UPD.latest !== UPD.left;
  chip.hidden = !offer;
  if (UPD?.available) chip.title = `Version ${UPD.latest} is ready (you have ${UPD.version}). Click to update`;
  const note = $("#updNote");
  if (!note.querySelector("[data-upd-seen]")) {   // the "didn't start" notice comes first
    // (7.64) a banner that's always shown above the table, never folded behind "N more notices", with the update
    // one click away; Later hides it until the tracker next starts
    const show = offer && !updLater;
    note.hidden = !show;
    note.classList.toggle("upd-bar", show);
    note.innerHTML = show ? `<span class="ic-slot" data-ic="download" aria-hidden="true"></span><span><b>Version ${esc(UPD.latest)} of the tracker is ready.</b> You have ${esc(UPD.version)}.</span>`
      + `<button class="btn small primary" type="button" data-upd-now>${UPD.portable ? "Update now" : "Download"}</button>`
      + `<button class="btn small" type="button" data-upd-pop>What's new</button>`
      + `<button class="btn link small" type="button" data-upd-later title="Hide this until the tracker next starts">Later</button>` : "";
    drawIcons(note);
  }
  if (offer && !updPopped && calm()) { updPopped = true; showUpdPopup(); }
}
let updLater = false;   // "Later" on the update banner: hidden until the tracker next starts (7.64)
$("#updNote").addEventListener("click", e => {
  if (e.target.closest("[data-upd-pop]")) showUpdPopup();
  if (e.target.closest("[data-upd-now]")) updAction(UPD?.portable ? "install-now" : "page");
  if (e.target.closest("[data-upd-later]")) { updLater = true; renderUpdBanner(); toast("The Update ready button at the top right brings it back."); }
});
setTimeout(() => UPD && renderUpdBanner(), 125e3);   // the first calm moment after the tracker starts
async function showUpdPopup() {
  if (!UPD?.available || $("#ask").open) return;
  const yes = await ask({title: `Version ${UPD.latest} of the tracker is ready`,
    html: `<p>You have version ${esc(UPD.version)}.${UPD.portable ? " Updating takes a moment: the tracker downloads the new version from GitHub, then closes so it can start fresh. Your notes and history are kept." : ""}</p>`
      + (UPD.notes ? `<div class="relnotes">${esc(UPD.notes)}</div>` : "")
      + `<p class="hint">Not now? The Update ready button at the top right brings this back.</p>`,
    ok: UPD.portable ? "Update now" : "Download", no: "Not now"});
  if (yes) updAction(UPD.portable ? "install-now" : "page");
}
$("#updChip").onclick = () => { updLater = false; renderUpdBanner(); showUpdPopup(); };
/* Update errors in plain words: no internet is the usual reason. */
const updErrorText = e => /reach|connect|network|offline|urlopen|timed? ?out|getaddrinfo|resolve|11001|10060|10061/i.test(String(e))
  ? "Couldn't reach GitHub. Check you're online, then try again." : String(e);
function renderUpdBox() {
  const box = $("#updBox");
  if (!box || !UPD) return;
  const status = UPD.available ? `<b>Version ${esc(UPD.latest)} is available${UPD.trial ? " to try" : ""}.</b> You have ${esc(UPD.version)}.`
    : UPD.error ? esc(updErrorText(UPD.error))
    : UPD.checked ? `You have the latest version (${esc(UPD.version)}).`
    : `You have version ${esc(UPD.version)}.`;
  box.innerHTML = `<p style="margin:0 0 8px">${status} <span class="hint">${UPD.checked ? `Last checked ${esc(when(UPD.checked))}.` : "Not checked yet."}</span></p>`
    + (UPD.available && UPD.notes ? `<div class="relnotes">${esc(UPD.notes)}</div>` : "")
    + `<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">`
    + (UPD.available ? `<button class="btn primary" data-upd="pop">${UPD.portable ? "Update now" : "Download"}…</button>` : "")
    + `<button class="btn" data-upd="check">Check for updates</button><button class="btn link" data-upd="repo">The tracker's page on GitHub</button></div>`
    + `<label class="switch" style="margin-top:10px"><input type="checkbox" data-upd-auto ${UPD.auto ? "checked" : ""}> Check for new versions when the tracker starts and once a day</label>`
    + `<label class="switch" style="margin-top:6px"><input type="checkbox" data-upd-early ${UPD.early ? "checked" : ""}> Try new versions first</label>`
    + `<p class="hint" style="margin-top:2px">Each new version is tried out before it goes to everyone. A trial version may have faults nobody has found yet.</p>`
    + `<p class="hint">Updating only replaces the tracker's program files. Your notes, history and photos stay exactly as they are.</p>`
    + (UPD.previous ? `<p style="margin:8px 0 0"><button class="btn small" data-upd="back">${updOlder() ? "Go back" : "Change"} to version ${esc(UPD.previous)}…</button> <span class="hint">${updOlder() ? "If something in this version isn't right for you." : "The version you went back from."}</span></p>` : "")
    // (audit of 8.47, item 58) an update can't replace the Python a copy came with
    + (UPD.old_python ? `<p class="hint" id="updPython">This copy runs on Python ${esc(UPD.old_python)}, older than new downloads come with, and updates don't replace it. It still works. For the newest, download the tracker again, close this one, and move its data folder into the new copy.</p>` : "");
}
/* Whether the version kept beside this one is an earlier one (it's the later one once you've gone back). */
const updOlder = () => { const [a, b] = [UPD.previous, UPD.version].map(v => String(v).split(".").map(Number)); return a[0] !== b[0] ? a[0] < b[0] : (a[1] || 0) < (b[1] || 0); };
/* (stage 10) The version before this one, kept since the update: the two change places, and the tracker restarts. */
async function updBack() {
  const to = UPD.previous, older = updOlder(), title = `${older ? "Go back" : "Change"} to version ${to}?`;
  if (!await ask({title, ok: `${older ? "Go back" : "Change"} to ${to}`,
    html: `<p>The tracker closes and opens again as version ${esc(to)}. Your notes, history and backups stay as they are, and a copy of your data is made first.</p>`
      + (older ? `<p>Faults mended since version ${esc(to)} will be back, and things made in Studio with a newer version may not open in it.</p>` : "")
      + `<p class="hint">Version ${esc(UPD.version)} is kept here, so you can change back in the same place${older ? ". You won't be reminded about it again until a newer one is out" : ""}.</p>`})) return;
  let r;
  try { r = await api("/api/update", {action: "back"}); } catch (e) { return toast(couldnt("change versions", e), true); }
  if (!r.ok) return toast(r.message, !r.waiting, 8000);
  updDone(`Changed to version ${esc(to)}`, r.restart);
}
/* The other version is in place and the tracker is closing: say so, and load the page again once it answers. */
function updDone(title, restart) {
  trackerClosed = true; closePanel(true);
  replacePage(`<h2>${title}</h2><p>${restart ? "Sims 2 Tracker restarts by itself. This takes a few seconds." : "Close this window and open <b>Sims 2 Tracker</b> again."} Your notes and history are all still there.</p>`);
  if (restart) waitForNewVersion(UPD.version);
}
async function updAction(what) {
  try {
    if (what === "back") return updBack();
    if (what === "later") { renderUpdBanner(); return; }
    if (what === "pop") { showUpdPopup(); return; }
    if (what === "notes") { openPanel({kind: "settings"}); return; }
    if (what === "page" || what === "repo") { await api("/api/update", {action: "open", what: what === "page" ? "release" : "repo"}); toast("Opening GitHub in your browser…"); return; }
    if (what === "check") { toast("Checking for updates…"); if (current) api("/api/gamemods", {hood: current, action: "latest"}).then(r => { fbState[current] = r; renderModsNote(); }).catch(() => {}); await api("/api/update", {action: "check"}); await loadUpdate(); toast(UPD.available ? `Version ${UPD.latest} is available` : UPD.error ? updErrorText(UPD.error) : "You have the latest version", !!UPD.error); return; }
    if (what === "install" || what === "install-now") {
      if (updInstalling) return;   // a second click while it's already installing
      if (what === "install") return showUpdPopup();   // one dialog for updating, wherever it starts
      const d = $("#ask");
      d.innerHTML = `<form><h2 id="askTitle">Updating to version ${esc(UPD.latest)}…</h2><div class="ask-body" id="updProg"></div><p class="hint">Keep this window open. The tracker closes by itself when it's done.</p></form>`;
      d.oncancel = e => e.preventDefault();
      if (!d.open) d.showModal();
      updInstalling = true;
      let r;
      try { r = await withProgress("update", $("#updProg"), "Starting the download", api("/api/update", {action: "install"})); }
      catch (e) { r = {ok: false, message: e.message}; }
      finally { updInstalling = false; }
      if (!r.ok) {   // the dialog stays open with what went wrong and what to do next
        const why = updErrorText(r.message || "The tracker couldn't say why. Try again, or download the new version from its GitHub page.");
        // (8.35) "Wait for a backup to finish" isn't a failure: said as waiting, with Close only
        d.innerHTML = r.waiting ? `<form><h2 id="askTitle">The update is waiting</h2><div class="ask-body"><p>${esc(why)}</p></div><div class="ask-btns"><button type="button" class="btn primary" data-upd-fail="close">Close</button></div></form>`
          : `<form><h2 id="askTitle">The update didn't finish</h2><div class="ask-body"><p>${esc(why)}</p><p class="hint">Your tracker is as it was, and your data is safe.</p></div>`
          + `<div class="ask-btns"><button type="button" class="btn link" data-help-details="${esc("The update didn't finish: " + why)}">Copy details</button><button type="button" class="btn" data-upd-fail="close">Close</button><button type="button" class="btn" data-upd-fail="page">Download from GitHub</button><button type="button" class="btn primary" data-upd-fail="again">Try again</button></div></form>`;
        d.oncancel = e => { e.preventDefault(); d.close(); };
        d.querySelectorAll("[data-upd-fail]").forEach(b => { b.onclick = () => { const w = b.dataset.updFail; d.close(); if (w !== "close") updAction(w === "again" ? "install-now" : "page"); }; });
        d.querySelector(r.waiting ? "[data-upd-fail=close]" : "[data-upd-fail=again]").focus();
        return;
      }
      if (d.open) d.close();
      updDone(`Updated to version ${esc(UPD.latest)}`, r.restart);   // (the launcher starts the new version by itself, if it can)
    }
  } catch (e) { toast(couldnt(what === "check" ? "check for updates" : what === "page" || what === "repo" ? "open GitHub" : "update", e), true); }
}
async function waitForNewVersion(old, reload = () => location.reload(), tries = 120, every = 1000) {
  for (let i = 0; i < tries; i++) {   // up to about two minutes
    await new Promise(r => setTimeout(r, every));
    try {
      const r = await fetch("/api/ping", {cache: "no-store"});
      if (r.ok && (await r.json()).version !== old) return reload();
    } catch {}
  }
  const p = document.querySelector(".page-gone p");
  if (p) p.textContent = "It's taking longer than usual. Close this window and open Sims 2 Tracker again.";
}
document.addEventListener("click", e => { const b = e.target.closest("[data-upd]"); if (b) updAction(b.dataset.upd); });
document.addEventListener("change", async e => {   // (item 56) trial versions: looked for at once
  const c = e.target.closest?.("[data-upd-early]");
  if (!c) return;
  const on = c.checked;
  try { await api("/api/update", {action: "early", value: on}); await loadUpdate(); toast(on ? "You'll be offered new versions first" : "You'll be offered a new version once it's for everyone"); }
  catch (err) { toast(couldnt("save", err), true); renderUpdBox(); }
});
document.addEventListener("change", e => { const c = e.target.closest?.("[data-upd-auto]"); if (c) api("/api/update", {action: "auto", value: c.checked}).then(() => { UPD.auto = c.checked; toast(c.checked ? "Will check for updates daily" : "Won't check for updates automatically"); }).catch(err => toast(couldnt("save", err), true)); });
if (!studioWin) {
setTimeout(loadUpdate, 1500);
setTimeout(loadUpdate, 8 * 1000);    // (7.69) the tracker looks for a new version about 3 seconds after it starts
setTimeout(loadUpdate, 30 * 1000);   // (and a slow connection may take a while to answer)
setTimeout(loadUpdate, 75 * 1000);
setInterval(() => { if (!trackerClosed) loadUpdate(); }, 10 * 60 * 1000);
}

