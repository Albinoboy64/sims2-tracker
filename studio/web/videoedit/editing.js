  // ---------------------------------------------------------------- (8.37, item 50) editing on the strip
  // Snapping, titles that stay with their clip, several selected at once, [ and ] to trim at the red line, Ctrl+wheel
  // zoom and Whole video, no handles on very short clips, and a Split button that says what it will cut.
  const SNAP_PX = 8, SHORT_PX = 24, NAME_MAX = 18;

  // ---- snapping: a time near the red line, a clip's start or end, or a title's or sound's, is put on it (Alt: free)
  function snapTargets(skip) {
    const p = P(), L = layout(p), out = [0, V.t];
    for (const x of L.clips) if (x.c.id !== skip) out.push(x.start, x.end);
    for (const it of [...p.titles, ...p.sounds]) if (it.id !== skip) out.push(it.at, it.at + it.dur);
    return [...out, ...allBeats()];   // (8.45: and a beat, once it's been found)
  }
  // the nearest target to any of the times given, within SNAP_PX: {by, at} (by: how far to move), or null
  function snapBy(times, skip, e) {
    if (e?.altKey || !V.pps) return null;
    const most = SNAP_PX / V.pps, targets = snapTargets(skip);
    let best = null;
    for (const t of times) for (const g of targets) { const d = g - t; if (Math.abs(d) <= most && (!best || Math.abs(d) < Math.abs(best.by))) best = {by: d, at: g}; }
    return best;
  }
  function snapShow(at) {   // (a thin line where it snapped, gone when the drag ends)
    let line = $v("#veSnapLine");
    if (at == null) { line?.remove(); return; }
    if (!line) { line = document.createElement("i"); line.id = "veSnapLine"; line.className = "ve-snapline"; line.setAttribute("aria-hidden", "true"); }
    if (!line.isConnected) $v("#veRows")?.appendChild(line);
    line.style.left = X(at) + "px";
  }
  // a drag's item after the pointer moved it: put on the nearest target, as the drag goes
  function snapDrag(d, it, e) {
    let hit = null;
    if (d.kind === "clip" && d.edge === "r") {
      const x = layout(P()).clips.find(y => y.c.id === d.id);
      hit = x && snapBy([x.end], d.id, e);
      if (hit) {
        const len = r3(x.len + hit.by);
        if (moving(it)) it.out = r3(clamp(it.in + len * rateOf(it), it.in + 0.1 * Math.max(1, rateOf(it)), it.len)); else it.out = r3(clamp(len, 0.5, Math.min(60, it.len)));
      }
    } else if (d.kind === "title" || d.kind === "sound") {
      if (!d.edge) { hit = snapBy([it.at, it.at + it.dur], it.id, e); if (hit) it.at = r3(Math.max(0, it.at + hit.by)); }
      else if (d.edge === "r") { hit = snapBy([it.at + it.dur], it.id, e); if (hit) it.dur = r3(Math.max(d.kind === "title" ? 0.2 : 0.1, it.dur + hit.by)); }
      else {
        hit = snapBy([it.at], it.id, e);
        if (hit && it.dur - hit.by >= 0.1 && (d.kind === "title" || it.in + hit.by >= 0)) { it.at = r3(it.at + hit.by); it.dur = r3(it.dur - hit.by); if (d.kind === "sound") it.in = r3(it.in + hit.by); }
      }
    }
    d.snapAt = hit ? hit.at : null;   // (shown once the strip is drawn again)
  }

  // ---- titles stay with the clip under them: moved, trimmed, split or reordered, a title keeps to the moment it's over
  // was: the project before the change. A title that was itself moved or changed in the change is left where it was put.
  function follow(was, every = false) {
    if (!was || !V.project) return;
    const L0 = layout(was), L1 = layout(P()), now = new Map(L1.clips.map(x => [x.c.id, x])), before = new Map(was.titles.map(t => [t.id, t]));
    for (const ti of P().titles) {
      const o = before.get(ti.id);
      if (!o || (!every && (o.at !== ti.at || o.dur !== ti.dur))) continue;
      const x0 = [...L0.clips].reverse().find(x => o.at >= x.start - 1e-6 && o.at < x.end - 1e-6);   // (the top clip at its start)
      const x1 = x0 && now.get(x0.c.id);
      if (!x1) continue;   // (over no clip, or its clip taken out: it stays at its time)
      const off = moving(x1.c) ? (x0.c.in + (o.at - x0.start) * rateOf(x0.c) - x1.c.in) / rateOf(x1.c) : o.at - x0.start;   // (a moving clip: the same moment of its video)
      ti.at = r3(clamp(x1.start + clamp(off, 0, Math.max(0, x1.len - 0.1)), 0, 600 - ti.dur));
    }
  }

  // ---- several at once: Shift-click adds or takes away one; Remove takes them all
  const keyOf = s => s ? `${s.k}:${s.id}` : "";
  const isOn = (k, id) => (V.many?.size > 1 ? V.many.has(`${k}:${id}`) : V.sel?.k === k && V.sel.id === id) ? " sel" : "";
  function manyToggle(k, id) {
    const m = V.many?.size ? V.many : new Set(V.sel ? [keyOf(V.sel)] : []), key = `${k}:${id}`;
    if (m.has(key)) m.delete(key); else m.add(key);
    V.many = m;
    const last = [...m].at(-1);
    V.sel = last ? (([a, b]) => ({k: a, id: b}))(last.split(":")) : null;
    closePop(); drawTl(); panel();
  }
  const manyItems = () => {
    const p = P();
    return [...(V.many || [])].map(s => { const [k, id] = s.split(":"); return {k, it: (k === "clip" ? p.clips : k === "title" ? p.titles : p.sounds).find(x => x.id === id)}; }).filter(x => x.it);
  };
  function manyPanel() {   // (true when the panel shows the several selected)
    if (!(V.many?.size > 1)) return false;
    const n = manyItems().length, el = $v("#vePanel");
    el.innerHTML = `<h3>${n} selected</h3><p class="hint">Shift-click another to add it, or one of these to leave it out. Drag any of them to move them all, or press Alt and an arrow.</p>`
      + `<div class="sc-tools ve-acts"><button type="button" class="btn small" data-act="remove">Remove all ${n}</button><button type="button" class="btn small" data-act="selnone">Select none</button></div>`;
    return true;
  }
  function removeMany() {
    const all = manyItems();
    change(p => {
      for (const {k, it} of all) { const arr = k === "clip" ? p.clips : k === "title" ? p.titles : p.sounds, i = arr.indexOf(it); if (i >= 0) arr.splice(i, 1); }
    });
    for (const {k, it} of all) if (k === "clip") dropVid(it.id);
    V.many = null;
    select(null);
  }

  // ---- [ and ]: the selected clip, title or sound (or the clip under the red line) starts or ends at the red line
  function trimAt(start) {
    const t = V.t, p = P(), L = layout(p);
    const k = V.sel?.k || "clip", it = selItem();
    if (k !== "clip" && it) {
      if (t <= it.at + 0.05 || t >= it.at + it.dur - 0.05) return toast(`Put the red line inside the ${k === "title" ? "title" : "sound"} first.`);
      return change(() => {
        const x = selItem(), cut = r3(t - x.at);
        if (!start) x.dur = cut;
        else { x.at = r3(t); x.dur = r3(x.dur - cut); if (k === "sound") x.in = r3(x.in + cut); }
      });
    }
    const under = L.clips.filter(x => t > x.start + 0.05 && t < x.end - 0.05);
    const x = under.find(y => V.sel?.k === "clip" && y.c.id === V.sel.id) || under.at(-1);
    if (!x) return toast("Put the red line inside a clip first.");
    const id = x.c.id, cut = r3(t - x.start);
    if (!moving(x.c) && (start ? lenOf(x.c) - cut : cut) < 0.5) return toast("A picture or a title card is at least half a second long.");
    const done = change(q => {
      const c = q.clips.find(y => y.id === id);
      if (moving(c)) { if (start) c.in = r3(c.in + cut * rateOf(c)); else c.out = r3(c.in + cut * rateOf(c)); }
      else { c.out = r3(start ? lenOf(c) - cut : cut); c.in = 0; }
    });
    if (done && V.sel?.id !== id) select("clip", id, false);
    if (done && start) { const y = layout(P()).clips.find(z => z.c.id === id); if (y) seek(y.start); }
  }

  // ---- zoom: Ctrl+wheel round the pointer, and the whole video in view
  function zoomTo(pps, aroundT) {
    pps = clamp(Math.round(pps), 8, 240);
    if (pps === V.pps) return;
    const sc = $v("#veScroll"), x0 = X(aroundT) - sc.scrollLeft;
    V.pps = pps; store.set("veZoom", pps); $v("#veZoom").value = pps;
    drawTl();
    sc.scrollLeft = Math.max(0, X(aroundT) - x0);
  }
  function wholeVideo() {
    const sc = $v("#veScroll"), total = Math.max(1, layout(P()).total);
    zoomTo((sc.clientWidth - LABEL - 24) / total, 0);
    sc.scrollLeft = 0;
  }

  // ---- what Split will cut, on its button (not while playing: it would change every frame)
  function splitTarget() {
    const L = layout(P()), t = V.t, at = L.clips.filter(x => t > x.start + 0.1 && t < x.end - 0.1);
    return at.find(y => V.sel?.k === "clip" && y.c.id === V.sel.id) || at.at(-1) || null;
  }
  function splitSay() {
    const b = $v("#veSplit");
    if (!b || V.playing) return;
    const x = splitTarget(), nm = x ? (x.c.name || x.c.text || KIND_NAME[x.c.kind] || "the clip") : "";
    const text = x ? `Split “${nm.length > NAME_MAX ? nm.slice(0, NAME_MAX - 1) + "…" : nm}” at ${tm(V.t, true)}` : "Split";
    if (b.textContent !== text) b.textContent = text;
  }

  function editWire() {
    $v("#veScroll").addEventListener("wheel", e => {
      if (!(e.ctrlKey || e.metaKey) || !V.project) return;
      e.preventDefault();
      zoomTo(V.pps * (e.deltaY < 0 ? 1.25 : 0.8), tAtX(e.clientX, $v("#veRows")));
    }, {passive: false});
  }
