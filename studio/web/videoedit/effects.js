  // ---------------------------------------------------------------- (8.45) speed, volume that changes, two pictures at once, several moved
  // A part of videoedit.js. The finished video (videomake.js) uses the same functions, so it does what the preview does.
  // - c.speed: 0.25 to 4 on a clip with its own video; its sound goes slower and deeper, or faster and higher, with it.
  // - vary: [[seconds into the media, volume 0 to 1]...] on a clip or a sound, a straight line between; without it, vol throughout.
  // - c.pair: a second clip shown with it for as long as it lasts: {id, kind, m, name, len, in, out, sound, vol, speed, place}.
  const SPEEDS = {0.25: "A quarter of the speed", 0.5: "Half speed", 0.75: "A little slower", 1: "Normal", 1.5: "A little faster", 2: "Twice the speed", 4: "Four times the speed"};
  const PLACES = {right: "Side by side, this one on the left", left: "Side by side, this one on the right", bottom: "One above the other, this one on top",
                  tl: "Small, top left", tr: "Small, top right", bl: "Small, bottom left", br: "Small, bottom right"};
  const VARY_MOST = 12, SMALL = 0.34;   // (a small picture's share of the frame's width)
  // where in a clip's own video the video's moment t is
  const mediaAt = (x, t, c = x.c) => Math.min(c.out, c.in + Math.max(0, t - x.start) * rateOf(c));
  function volAt(it, m, most) {
    const v = it.vary;
    if (!v?.length) return it.vol ?? most;
    if (m <= v[0][0]) return v[0][1];
    for (let i = 1; i < v.length; i++) if (m <= v[i][0]) { const [a, va] = v[i - 1], [b, vb] = v[i]; return b > a ? va + (vb - va) * (m - a) / (b - a) : vb; }
    return v.at(-1)[1];
  }
  // the frame's two parts, [x, y, w, h] each: the clip's own and its pair's
  function halves(place, W, H) {
    if (place === "right") return [[0, 0, W / 2, H], [W / 2, 0, W / 2, H]];
    if (place === "left") return [[W / 2, 0, W / 2, H], [0, 0, W / 2, H]];
    if (place === "bottom") return [[0, 0, W, H / 2], [0, H / 2, W, H / 2]];
    const w = W * SMALL, h = H * SMALL, g = H * 0.045;
    return [[0, 0, W, H], [place[1] === "l" ? g : W - w - g, place[0] === "t" ? g : H - h - g, w, h]];
  }
  const smallPlace = p => p.length === 2;
  function pairDraw(ctx, W, H, c, src) {
    const [x, y, w, h] = halves(c.pair.place, W, H)[1], small = smallPlace(c.pair.place), line = small ? Math.max(2, H / 180) : 0;
    ctx.save();
    if (small) { ctx.fillStyle = "#fff"; ctx.fillRect(x - line, y - line, w + 2 * line, h + 2 * line); }
    ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
    ctx.fillStyle = "#000"; ctx.fillRect(x, y, w, h);
    ctx.translate(x, y);
    if (src && srcSize(src)[0]) fitDraw(ctx, src, w, h, true);
    ctx.restore();
    if (!small) { ctx.fillStyle = "#000"; const g = Math.max(2, H / 270); c.pair.place === "bottom" ? ctx.fillRect(0, H / 2 - g / 2, W, g) : ctx.fillRect(W / 2 - g / 2, 0, g, H); }
  }
  function pairGain(p, i, t, L = layout(p)) {   // (how loud the second picture's own sound is: with the clip's joins and the video's fades)
    const x = L.clips[i], q = x?.c.pair;
    if (!q?.sound || t < x.start || t >= x.end || q.in + (t - x.start) * rateOf(q) >= q.out) return 0;
    return (q.vol ?? 1) * joinGain(p, x, t, L);
  }

  // ---- the panel
  function speedField(c) {
    const now = String(rateOf(c)), list = SPEEDS[now] ? SPEEDS : {...SPEEDS, [now]: `${now} times the speed`};
    return fld("Speed", `<select data-f="c.speed">${Object.keys(list).sort((a, b) => a - b).map(k => `<option value="${k}"${k === now ? " selected" : ""}>${list[k]}</option>`).join("")}</select>`)
      + (c.sound && rateOf(c) !== 1 ? `<p class="hint">Its own sound is ${rateOf(c) < 1 ? "slower and deeper" : "faster and higher"} too.</p>` : "");
  }
  function volumeField(it, w) {   // (one volume, or one at each of several moments)
    if (!it.vary?.length) return "";
    const from = w === "c" ? layout(P()).clips.find(x => x.c === it).start - it.in / rateOf(it) : it.at - it.in, rate = w === "c" ? rateOf(it) : 1;
    return `<div class="sc-field"><span>Volume, by time</span><ul class="ve-vary">${it.vary.map(([m, v], i) => `<li><button type="button" class="btn small" data-act="varygo:${i}" title="Move the red line there">${tm(from + m / rate, true)}</button>`
      + `<input type="range" data-f="${w}.vary${i}" min="0" max="100" step="1" value="${Math.round(v * 100)}" aria-label="How loud at ${tm(from + m / rate, true)}">`
      + `<button type="button" class="btn small" data-act="varyoff:${i}" aria-label="Take away the volume at ${tm(from + m / rate, true)}" title="Take this one away">×</button></li>`).join("")}</ul></div>`;
  }
  const varyBtn = it => `<div class="sc-tools ve-acts"><button type="button" class="btn small" data-act="varyadd" title="Sets how loud it is at the red line">${it.vary?.length ? "Set the volume here too" : "Change the volume here…"}</button></div>`;
  function varyAdd() {   // (at the red line: the first time, the volume it has now is kept at both ends)
    const it = selItem(), k = V.sel?.k, x = k === "clip" ? layout(P()).clips.find(y => y.c === it) : null;
    if (!it || k === "title") return;
    const a = x ? x.start : it.at, b = x ? x.end : it.at + it.dur;
    if (V.t < a - 1e-6 || V.t > b + 1e-6) return toast(`Put the red line inside the ${k === "clip" ? "clip" : "sound"} first.`);
    if ((it.vary?.length || 0) >= VARY_MOST) return toast(`Up to ${VARY_MOST} changes of volume. Take one away first.`);
    const m = r3(x ? mediaAt(x, V.t) : it.in + V.t - it.at), now = Math.round(volAt(it, m, k === "clip" ? 1 : 0.8) * 100) / 100;
    if (it.vary?.some(p => Math.abs(p[0] - m) < 0.05)) return toast("There's already a volume set there.");
    change(() => {
      const z = selItem(), list = z.vary?.length ? z.vary : [[r3(z.in), now], [r3(k === "clip" ? z.out : z.in + z.dur), now]].filter(p => Math.abs(p[0] - m) >= 0.05);
      z.vary = [...list, [m, now]].sort((p, q) => p[0] - q[0]);
    });
  }
  function varyAct(a) {
    const [what, n] = a.split(":"), it = selItem(), k = V.sel?.k;
    if (!it?.vary?.[+n]) return;
    if (what === "varygo") { const x = k === "clip" ? layout(P()).clips.find(y => y.c === it) : null; return seek(x ? x.start + (it.vary[+n][0] - it.in) / rateOf(it) : it.at + it.vary[+n][0] - it.in); }
    change(() => { const z = selItem(); z.vary.splice(+n, 1); if (z.vary.length < 2) { if (z.vary.length) z.vol = z.vary[0][1]; delete z.vary; } });
  }
  function pairField(c, x) {
    const cs = P().clips, next = cs[x.i + 1], q = c.pair;
    if (!q) return next && next.kind !== "card" && !next.pair ? `<div class="sc-tools ve-acts"><button type="button" class="btn small" data-act="pairon" title="Both play at once, for as long as this one lasts">Show the next clip with this one</button></div>` : "";
    const short = moving(q) && lenOf(q) < lenOf(c) - 0.05;
    return `<h4 class="ve-ph">With it: ${esc2(q.name || KIND_NAME[q.kind])}</h4>` + fld("Where", `<select data-f="c.place">${opts(PLACES, q.place)}</select>`)
      + (moving(q) ? speedFor(q) + (q.sound ? fld("The second one's sound", `<input type="range" data-f="c.pairvol" min="0" max="100" step="1" value="${Math.round((q.vol ?? 1) * 100)}" aria-label="How loud the second one's own sound is">`) : "") : "")
      + (short ? `<p class="hint">It's shorter than this clip, so its last picture stays on until the end.</p>` : "")
      + `<div class="sc-tools ve-acts"><button type="button" class="btn small" data-act="pairoff">Make it a clip of its own again</button></div>`;
  }
  const speedFor = q => speedField(q).replaceAll('data-f="c.speed"', 'data-f="c.pairspeed"').replace("<span>Speed</span>", "<span>The second one's speed</span>");
  function pairOn() {
    const c = selItem(), i = P().clips.indexOf(c), n = P().clips[i + 1];
    if (V.sel?.k !== "clip" || !n || n.kind === "card" || n.pair || c.pair) return;
    if (change(p => {
      const [q] = p.clips.splice(i + 1, 1);
      p.clips[i].pair = {id: q.id, kind: q.kind, m: q.m, name: q.name, len: q.len, in: q.in, out: q.out, sound: !!q.sound, vol: q.vol ?? 1, place: "right", ...(q.speed ? {speed: q.speed} : {})};
    })) toast(`“${n.name || KIND_NAME[n.kind]}” shows with it now.`);
  }
  function pairOff() {
    const c = selItem(), i = P().clips.indexOf(c);
    if (!c?.pair) return;
    change(p => { const {place, ...q} = p.clips[i].pair; delete p.clips[i].pair; p.clips.splice(i + 1, 0, {...q, join: {...p.join}, cam: "none"}); });
  }
  function effectApply(c, key, v) {   // (the clip's fields above; true when it was one)
    if (key === "speed" || key === "pairspeed") { const q = key === "speed" ? c : c.pair, s = clamp(+v || 1, 0.25, 4); if (s === 1) delete q.speed; else q.speed = s; return true; }
    if (key === "place") { if (PLACES[v]) c.pair.place = v; return true; }
    if (key === "pairvol") { c.pair.vol = clamp01(v / 100); return true; }
    const n = /^vary(\d+)$/.exec(key);
    if (n) { if (c.vary?.[+n[1]]) c.vary[+n[1]][1] = clamp01(v / 100); return true; }
    return false;
  }

  // ---- several moved together: titles and sounds by the same time, clips as one block
  function manyDragStart(e, it, area) {
    const snap = JSON.stringify(P());
    V.drag = {kind: "many", x0: e.clientX, snap, was: JSON.parse(snap), moved: false, area, ids: new Set(V.many), el: it};
    try { area.setPointerCapture(e.pointerId); } catch {}
  }
  function manyShift(p, was, ids, dt) {   // (titles and sounds by dt seconds, as far as the earliest of them can go)
    const old = [...was.titles.filter(x => ids.has(`title:${x.id}`)), ...was.sounds.filter(x => ids.has(`sound:${x.id}`))];
    if (!old.length) return 0;
    dt = Math.max(dt, -Math.min(...old.map(x => x.at)));
    dt = Math.min(dt, ...old.map(x => 600 - x.at - (x.src ? 0 : x.dur)));
    for (const x of old) { const z = (x.src ? p.sounds : p.titles).find(y => y.id === x.id); if (z) z.at = r3(x.at + dt); }
    return dt;
  }
  function manyBlock(p, ids, to) {   // (the chosen clips, in their order, put before the to-th of the others)
    const mine = p.clips.filter(c => ids.has(`clip:${c.id}`)), rest = p.clips.filter(c => !ids.has(`clip:${c.id}`));
    p.clips = [...rest.slice(0, to), ...mine, ...rest.slice(to)];
  }
  function manyDragMove(e, d) {
    const p = P(), clips = [...d.ids].some(k => k.startsWith("clip:"));
    let dt = (e.clientX - d.x0) / V.pps;
    if (clips) {
      const L0 = layout(d.was), others = L0.clips.filter(x => !d.ids.has(`clip:${x.c.id}`)), first = L0.clips.find(x => d.ids.has(`clip:${x.c.id}`)), tp = first.start + dt;
      const to = others.filter(x => x.start + x.len / 2 < tp + (dt > 0 ? L0.clips.filter(y => d.ids.has(`clip:${y.c.id}`)).reduce((n, y) => n + y.len, 0) : 0)).length;
      p.clips = d.was.clips.map(c => p.clips.find(z => z.id === c.id));
      p.titles.forEach(ti => { const o = d.was.titles.find(z => z.id === ti.id); ti.at = o.at; });
      manyBlock(p, d.ids, to);
      follow(d.was, true);   // (their titles with them; a sound chosen too goes as far as the first clip did)
      dt = layout(p).clips.find(x => x.c.id === first.c.id).start - first.start;
      manyShift(p, {titles: [], sounds: d.was.sounds}, d.ids, dt);
    } else manyShift(p, d.was, d.ids, dt);
    drawTl(); draw();
  }
  function manyNudge(dir) {   // (Alt and an arrow: clips one place, the rest a tenth of a second)
    const ids = new Set(V.many), was = JSON.parse(JSON.stringify(P())), clips = was.clips.filter(c => ids.has(`clip:${c.id}`));
    change(p => {
      if (clips.length) { const rest = was.clips.filter(c => !ids.has(`clip:${c.id}`)), at = rest.filter(c => was.clips.indexOf(c) < was.clips.indexOf(clips[0])).length; manyBlock(p, ids, clamp(at + dir, 0, rest.length)); }
      else manyShift(p, was, ids, dir * 0.1);
    });
  }
