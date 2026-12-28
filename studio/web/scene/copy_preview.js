  // ---------------------------------------------------------------- the copy box's preview, and Smooth and fix (plan 630)
  // A movement played on its Sims in a view of its own, beside the video where there is one: nothing in the scene or
  // in Undo changes until it's added. Used by Copy a dance or a move (copy_box.js) and by Smooth and fix (below).
  const FIX_COPY = ["carry", "Keep feet on the floor", "As it's copied: the foot that's down carries them"];
  const FIX_TICKS = [["floor", "Never through the floor", "They sit, kneel and lie on it"], ["feet", "Keep planted feet where they are", "A foot that's down doesn't slide"], ["still", "Hold still where they stand still", ""],
                     ["flips", "Undo sudden turns", "Where the video's hips seemed to swap sides"]];
  const FIX_MORE = [["limits", "Keep joints within a body's range", ""], ["stay", "Stay on the spot", "They don't travel across the floor"]];
  // The fixes as last chosen. carry is how it's copied, not a fix: with it on and every fix off, a copy is what 8.63 made
  // to begin with (801: 8.64 had it, floor and feet as one tick, so that couldn't be made).
  const FIX_FIRST = {flips: true, smooth: "normal", still: true, floor: true, feet: true, limits: true, stay: false};
  // (910) 8.64's one feet tick was kept as carry alone: whoever unticked it there has floor and feet off too, carried over once
  const fixChoices = () => {
    let kept = store.get("scFix", {});
    const carry = store.get("scMvFeet", true);
    if (Object.keys(kept).length && kept.floor === undefined && kept.feet === undefined) store.set("scFix", kept = {...kept, floor: carry, feet: carry});
    return {...FIX_FIRST, ...kept, carry};
  };
  const fixStart = () => ({...fixChoices(), smooth: FIX_FIRST.smooth});   // (805: each new copy starts on Normal, whatever the last one had)
  const fixKeep = o => { const {carry, ...rest} = o; store.set("scFix", rest); if (carry !== undefined) store.set("scMvFeet", carry); };
  const fixAny = o => !!(o.smooth || o.still || o.flips || o.floor || o.feet || o.limits || o.stay);
  const fixed = (a, m, o) => { if (!fixAny(o)) return m; const got = smoothFix(a, m, o); FIXED.add(got); return got; };
  const fixFields = (o, copying = false) => {   // (copying: in the copy box, where how it's copied can still change)
    const tick = ([k, t, tip]) => `<label class="sc-check"${tip ? ` title="${tip}"` : ""}><input type="checkbox" data-fix="${k}"${o[k] ? " checked" : ""}> ${t}</label>`;
    return field("Smoothing", `<select id="scFixSmooth">${[["", "None"], ["light", "Light"], ["normal", "Normal"], ["strong", "Strong"]].map(([k, t]) => `<option value="${k}"${(o.smooth || "") === k ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + (copying ? [FIX_COPY, ...FIX_TICKS] : FIX_TICKS).map(tick).join("") + fold("mvfixes", "More fixes", FIX_MORE.map(tick).join(""), false);
  };
  const fixRead = el => ({smooth: el.querySelector("#scFixSmooth").value, ...Object.fromEntries([...el.querySelectorAll("[data-fix]")].map(c => [c.dataset.fix, c.checked]))});
  const LEFT_UP = 0.25;   // (2133: "mended" was said of someone still off the floor in 49% of the frames, as only half of them counted)
  // what the fixes did, in words: before and after are fixMetrics' figures, one for each Sim (names), and on their choices
  function fixWords(names, before, after, strong, on = []) {
    // (907: what's left to tick for whoever still floats; the fixes leave what looks like a jump alone)
    const floating = on.filter((o, k) => o && after[k].over > LEFT_UP), up = floating.some(o => !o.floor) || !floating.length ? "Never through the floor mends that"
      : floating.some(o => o.carry === false) ? "Keep feet on the floor mends that" : "it may be a jump, so it's left";
    const which = (test) => names.filter((_, k) => test(before[k], after[k])), out = [];
    const say = (hit, left, what, tip, tick = "") => {   // (813, 906: tick is the fix that mends it. Smoothing alone only spreads a sudden turn out)
      const all = which(b => hit(b)), still = names.filter((_, k) => hit(before[k]) && (left(after[k]) || tick && on[k]?.[tick] === false));
      if (all.length) out.push(`${andList(all)} ${what} in places${still.length ? (still.length < all.length ? `, and still ${still.length === 1 ? andList(still) + " does" : "some do"}` : "") + `: ${tip}` : ", and that's mended"}.`);
    };
    say(b => b.under > 2, x => x.under > 2, "went through the floor", "Never through the floor mends that");
    say(b => b.over > 0.5, x => x.over > LEFT_UP, "floated above the floor", up);
    say(b => b.flips > 0, x => x.flips > 0, "turned round suddenly", "Undo sudden turns mends that", "flips");
    if (!strong && which((b, x) => x.jitter > 45).length) out.push("It shakes in places: more smoothing steadies it.");
    return out;
  }
  const fixFigures = (b, x, first = "as copied") => {
    const slide = m => m.planted ? `${m.slide.toFixed(1)} cm a second` : "no feet planted";
    // (1089: feet held where they're planted pull the legs about a little, which read as the choices making a steady copy worse)
    const held = b.planted && x.planted && x.jitter > b.jitter + 0.5 && x.slide < b.slide - 1 ? " (a little more, from holding their feet still)" : "";
    return `Shaking: ${b.jitter.toFixed(1)} mm ${first}, ${x.jitter.toFixed(1)} mm with your choices${held}. Planted feet sliding: ${slide(b)}, then ${slide(x)}. `
      + `Frames under the floor: ${b.under}, then ${x.under}. Sudden turns: ${b.flips}, then ${x.flips}.`;
  };
  const playerHtml = (names, first = "As copied") => `<div class="sc-cp-play"><button type="button" class="btn small" id="scCpPlay">Play</button><input type="range" id="scCpAt" data-no-number min="0" max="1" step="0.01" value="0" aria-label="Where in the movement"><output id="scCpTime"></output></div>`
    + `<div class="sc-tools"><div class="sc-seg" role="group" aria-label="Which to see"><button type="button" class="chip-btn" data-cp-mode="was" aria-pressed="false">${first}</button><button type="button" class="chip-btn on" data-cp-mode="now" aria-pressed="true">With your choices</button></div>`
    + `<span class="hint">Drag to see ${esc(names)} from another side.</span></div><div id="scCpSay" role="status"></div>`;
  // The player. o: simBox (where the Sims are drawn), bar (holds playerHtml), sims: [{a, x, y}] (metres apart, seen
  // from the front), vid: the video beside them or null, and from and speed: where in it the movement starts; onShow:
  // told at each drawing; onSize: when its box has changed size.
  // set({was, now, dur}): the movements to play, a list for each Sim, as they are and with the choices.
  function copyPlayer(o) {
    const P = {t: 0, on: false, yaw: 0, mode: "now", lists: null, dur: 1, dead: false}, bar = o.bar, slide = bar.querySelector("#scCpAt"), time = bar.querySelector("#scCpTime"), playB = bar.querySelector("#scCpPlay");
    let raf = 0, last = 0, cv = null, sought = 0, path = {}, watch = null;
    const recOf = L => ({rec: {motion: L[0], more: L.slice(1)}});
    // the middle of them all as they travel, over about two seconds: the camera follows that, not each step or shake
    const pathOf = lists => {
      const n = Math.max(2, Math.ceil(P.dur * 10) + 1), raw = Array.from({length: n}, (_, f) => {
        const at = f / 10, sum = [0, 0];
        lists.forEach((L, k) => {
          let q = L.length - 1; while (q > 0 && at < L[q].at) q--;
          const m = L[q], g = Math.max(0, Math.min(m.lift.length - 1, Math.round((at - m.at) * m.fps)));
          sum[0] += o.sims[k].x + (m.x?.[g] || 0) / 1000; sum[1] += o.sims[k].y + (m.y?.[g] || 0) / 1000;
        });
        return sum.map(v => v / Math.max(1, lists.length));
      });
      return raw.map((_, f) => { const w = raw.slice(Math.max(0, f - 10), f + 11); return [0, 1].map(c => w.reduce((s, v) => s + v[c], 0) / w.length); });
    };
    const show = () => {
      if (P.dead) return;
      slide.value = P.t; slide.setAttribute("aria-valuetext", `${P.t.toFixed(1)} seconds`);
      time.textContent = `${P.t.toFixed(1)} of ${P.dur.toFixed(1)} s`;
      const v = P.view, L = P.lists?.[P.mode];
      if (!v || !L) return;
      o.sims.forEach(({a}, k) => {
        if (!a.sk) return;
        const one = recOf(L[k]), sk = moved(one, M.copySk(a.sk), P.t), w = {...(faceWeights(a) || {}), ...(movedFace(one, P.t) || {})};
        v.poseActor(k, M.bonesOf(sk, M.world(sk)));
        v.gaze?.(k, w.look_x || 0, w.look_y || 0); delete w.look_x; delete w.look_y;
        v.express(Object.keys(w).length ? w : null, k);
      });
      const pt = path[P.mode] ||= pathOf(L), mid = o.sims.reduce((t, q) => t + q.x, 0) / o.sims.length, c = pt[Math.min(pt.length - 1, Math.round(P.t * 10))];
      v.draw(P.yaw, 0.06, 1, 0, [c[0] - mid, c[1]]);
      o.onShow?.();
    };
    const toVideo = () => { if (o.vid) { sought = performance.now(); o.vid.currentTime = o.from + P.t * o.speed; } };
    const tick = now => {
      if (!P.on || P.dead) return;
      let dt = Math.min(0.1, (now - last) / 1000); last = now;
      const v = o.vid;
      if (v?.seeking && now - sought < 1000) dt = 0;   // (the two start each turn together)
      P.t += dt;
      if (v && dt) {   // (the video keeps the time while it plays, so they stay in step)
        if (v.paused) v.play().catch(() => {});
        else if (v.readyState >= 3) { const d = (v.currentTime - o.from) / o.speed - P.t; if (Math.abs(d) < 0.4) P.t += d * 0.15; else if (P.t + d >= 0 && P.t + d < P.dur) P.t += d; }
      }
      if (P.t >= P.dur) { P.t = 0; toVideo(); }
      P.t = Math.max(0, P.t);
      show(); raf = requestAnimationFrame(tick);
    };
    P.play = on => {
      if (P.dead || P.on === on) return;
      P.on = on; playB.textContent = on ? "Pause" : "Play"; cancelAnimationFrame(raf);
      if (on) { if (P.t >= P.dur - 0.05) P.t = 0; toVideo(); if (o.vid) { o.vid.playbackRate = o.speed; o.vid.play().catch(() => {}); } last = performance.now(); raf = requestAnimationFrame(tick); }
      else o.vid?.pause();
    };
    P.seek = t => { P.t = Math.max(0, Math.min(P.dur, t)); toVideo(); show(); };
    P.set = x => { P.lists = {was: x.was, now: x.now}; path = {}; if (x.dur) { P.dur = x.dur; slide.max = x.dur; P.t = Math.min(P.t, x.dur); } show(); };
    P.see = mode => { P.mode = mode; bar.querySelectorAll("[data-cp-mode]").forEach(b => { const on = b.dataset.cpMode === mode; b.classList.toggle("on", on); b.setAttribute("aria-pressed", on); }); show(); };
    P.video = (vid, from, speed) => { if (o.vid && o.vid !== vid) o.vid.pause(); o.vid = vid; o.from = from; o.speed = speed; if (vid) { vid.playbackRate = speed; toVideo(); } };
    P.end = () => { if (P.dead) return; P.play(false); P.dead = true; watch?.disconnect(); if (PH.dlgView === P.view) PH.dlgView = null; P.view?.close?.(); P.view = null; cv?.remove(); };
    playB.onclick = () => P.play(!P.on);
    slide.oninput = () => { P.play(false); P.seek(+slide.value); };
    bar.querySelectorAll("[data-cp-mode]").forEach(b => { b.onclick = () => P.see(b.dataset.cpMode); });
    // their own picture, made again when its box changes size (the video beside it comes or goes, or the window changes)
    const names = andList(o.sims.map(q => q.a.sim?.first || q.a.rec.name || "The Sim")), sizeOf = () => [o.simBox.clientWidth, o.simBox.clientHeight];
    let drag = null, size = null, sizeT = 0;
    const make = () => {
      const [w, h] = size = sizeOf(), dpr = Math.min(2, devicePixelRatio || 1), focus = cv && document.activeElement === cv;
      if (PH.dlgView === P.view) PH.dlgView = null;
      P.view?.close?.(); cv?.remove(); drag = null;
      cv = document.createElement("canvas");
      cv.tabIndex = 0; cv.setAttribute("role", "img"); cv.setAttribute("aria-label", `${names}, moving. The left and right arrow keys turn the view.`);
      o.simBox.appendChild(cv);
      P.view = PH.dlgView = S3View(cv, o.sims.map(q => q.a.stage), {size: [Math.max(200, w) * dpr | 0, Math.max(200, h) * dpr | 0], places: o.sims.map(q => ({x: q.x, y: q.y, turn: 0})), shadows: () => true, onReady: () => setTimeout(show)});   // (dlgView: closed with the box, as the photo window's is)
      if (focus) cv.focus({preventScroll: true});
      cv.addEventListener("pointerdown", e => { drag = {x: e.clientX, yaw: P.yaw}; cv.setPointerCapture(e.pointerId); });
      cv.addEventListener("pointermove", e => { if (drag) { P.yaw = drag.yaw + (e.clientX - drag.x) * 0.012; show(); } });
      for (const k of ["pointerup", "pointercancel"]) cv.addEventListener(k, () => { drag = null; });
      cv.addEventListener("keydown", e => { const d = {ArrowLeft: -1, ArrowRight: 1}[e.key]; if (d) { e.preventDefault(); P.yaw += d * Math.PI / 12; show(); } else if (e.key === "Home") { e.preventDefault(); P.yaw = 0; show(); } });
    };
    P.fit = () => { if (P.dead || !P.view || String(sizeOf()) === String(size) || !sizeOf()[0]) return; make(); o.onSize?.(); show(); };
    if (S3View.able()) { make(); watch = new ResizeObserver(() => { clearTimeout(sizeT); sizeT = setTimeout(P.fit, 150); }); watch.observe(o.simBox); }
    else o.simBox.insertAdjacentHTML("beforeend", `<p class="err">${esc(Studio.no3d())}</p>`);
    return P;
  }
  const stillMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;   // (the preview then waits for Play)

  // Smooth and fix, on a movement a Sim already has (the Moves tab): the same preview and the same choices; with
  // several joined, one of them or all
  function fixDialog(i) {
    const a = act(i), r = simRec(i), list = copiedMoves(r);
    if (!a?.sk || !list.length) return;
    const first = esc(a.sim?.first || r.name || "this Sim"), R = S.refVideo, last = fixChoices(), start = last.smooth || last.still || last.flips || last.floor || last.feet ? last : FIX_FIRST;   // (nothing chosen last time, on a copy: the usual fixes, as it's opened to use them)
    dialog(`Smooth and fix ${a.sim?.first || r.name ? first + "'s" : "their"} movement`,
      `<div class="sc-cp" data-step="3"><div class="sc-cp-left"><div class="sc-cp-panes"><div class="sc-cp-pane" id="scFixVidBox" hidden><b class="sc-cp-tag">The video</b><video muted playsinline preload="auto" id="scFixVid" aria-hidden="true"></video></div>`
      + `<div class="sc-cp-pane sc-cp-sims" id="scFixSim"><b class="sc-cp-tag">${first}</b></div></div>${playerHtml(a.sim?.first || r.name || "them", "As it is now")}</div>`
      + `<div class="sc-cp-set">${list.length > 1 ? field("Which movement", `<select id="scFixWhich"><option value="">All ${list.length}</option>${list.map((m, k) => `<option value="${k}">${k + 1}: ${esc(m.name || "Copied from a video")}</option>`).join("")}</select>`) : ""}`
      + `<h4>Smooth and fix</h4><div id="scFixSet">${fixFields(start)}</div></div></div>`
      + `<div class="sc-cp-end"><p class="hint" id="scFixSay" role="status"></p><button type="button" class="btn" id="scFixNo">Cancel</button><button type="button" class="btn primary" id="scFixGo">Fix it</button></div>`, box => {
      box.classList.add("sc-cpdlg");
      const vid = box.querySelector("#scFixVid"), set = box.querySelector("#scFixSet"), say = box.querySelector("#scFixSay"), go = box.querySelector("#scFixGo");
      let made = null, P = null, timer = 0;
      const which = () => { const w = box.querySelector("#scFixWhich")?.value; return w ? [+w] : list.map((_, k) => k); };
      const work = () => {
        const ks = which(), o = fixRead(set), t0 = list[ks[0]].at, at0 = m => ({...m, at: m.at - t0});
        try {
          made = new Map(ks.map(k => [k, fixed(a, list[k], o)]));
          const was = ks.map(k => list[k]), now = ks.map(k => made.get(k)), sum = xs => { const m = xs.map(x => fixMetrics(a, x)), mean = q => m.reduce((t, x) => t + x[q], 0) / m.length, all = q => m.reduce((t, x) => t + x[q], 0); return {jitter: mean("jitter"), slide: mean("slide"), planted: all("planted"), over: mean("over"), under: all("under"), flips: all("flips")}; };
          P.set({was: [was.map(at0)], now: [now.map(at0)], dur: Math.max(...was.map(moveEnd)) - t0});
          const b = sum(was), x = sum(now), words = fixWords([a.sim?.first || r.name || "They"], [b], [x], o.smooth === "strong", [o]);
          box.querySelector("#scCpSay").innerHTML = hintMore(esc(words.join(" ") || "Nothing went through the floor or turned round suddenly."), esc(fixFigures(b, x, "as it is now")));
          say.textContent = ""; go.disabled = false;
        } catch (e) { made = null; go.disabled = true; say.textContent = `Couldn't fix the movement: ${lc(e.message || "a step went wrong")}. Try other choices.`; console.warn("smooth and fix:", e); }
      };
      // (the video beside it, when it's here and is this movement's)
      const beside = () => {
        const ks = which(), m = list[ks[0]], ok = ks.length === 1 && R?.url && R.at !== undefined && R.who.includes(r.guid) && Math.abs(R.at - m.at) < 0.02;
        box.querySelector("#scFixVidBox").hidden = !ok;
        if (ok && !vid.src) vid.src = R.url;
        P.fit(); P.video(ok ? vid : null, ok ? R.from : 0, ok ? R.speed || 1 : 1);
      };
      MV.end = () => { clearTimeout(timer); P?.end(); vid.removeAttribute("src"); };
      P = copyPlayer({simBox: box.querySelector("#scFixSim"), bar: box.querySelector(".sc-cp-left"), sims: [{a, x: 0, y: 0}], vid: null, from: 0, speed: 1});
      beside(); work();
      if (!stillMotion()) P.play(true);
      set.addEventListener("change", () => { clearTimeout(timer); P.see("now"); timer = setTimeout(work, 30); });
      const wh = box.querySelector("#scFixWhich");
      if (wh) wh.onchange = () => { P.t = 0; beside(); work(); };
      box.querySelector("#scFixNo").onclick = () => closeDialog();
      go.onclick = async () => {
        clearTimeout(timer); work();
        if (!made) return;
        fixKeep(fixRead(set)); go.disabled = true;
        const next = list.map((m, k) => made.get(k) || m), n = made.size;
        closeDialog();
        if (!await change(["s" + i], () => { const rr = simRec(i); rr.motion = next[0]; if (next.length > 1) rr.more = next.slice(1); })) return toast("Couldn't fix the movement: the scene is busy. Try again.", true);
        MOTION_REPORTS.delete(r.guid || "");   // (the figures from copying it no longer apply)
        a.shown = null; posed(a); draw(); sideAndTop();
        toast(n > 1 ? `${n} movements fixed.` : "Movement fixed.");
      };
    });
  }

  // ---- (652) Make it loop: a copied dance comes round to the start without a jump. The game never blends a loop, its clips begin and end
  // on the same pose, so a long stretch is looked for whose ends are nearly alike already (each bone's turn, and
  // how it's moving), and the little that's left is shared between its last and first third of a second. People copied together keep together.
  const LOOP_EASE = 5, LOOP_MIN = 2, LOOP_LONG = 30, LOOP_FAR = 20;   // (frames each side of the join; the shortest loop, in seconds, and
  // not under two fifths of the movement up to 4 s, or it found them standing still at the end; what half the length lost, or a metre walked,
  // counts for against degrees of difference: 15 and 20)
  const LOOP_BONES = /^(pelvis|spine[0-2]|neck|head|[lr]_(clavicle|upperarm|forearm|hand|thigh|calf|foot))$/;
  const loopQ = (m, f, b) => { const o = (f * m.bones.length + b) * 4; return [m.q[o] / 1e4, m.q[o + 1] / 1e4, m.q[o + 2] / 1e4, m.q[o + 3] / 1e4]; };
  function loopGap(m, s, e) {   // (how unlike frame e is to frame s, in degrees a bone, with the frames either side so they move alike too)
    const n = m.lift.length;
    let t = 0, w = 0;
    for (const d of [-2, 0, 2]) {
      const x = s + d, y = e + d, k = d ? 0.5 : 1;
      if (x < 0 || y >= n) continue;
      m.bones.forEach((nm, b) => {
        if (!LOOP_BONES.test(nm)) return;
        const A = loopQ(m, x, b), B = loopQ(m, y, b);
        t += k * 2 * Math.acos(Math.min(1, Math.abs(A[0] * B[0] + A[1] * B[1] + A[2] * B[2] + A[3] * B[3]))) / deg; w += k;
      });
      t += k * Math.abs(m.lift[x] - m.lift[y]) / 10;   // (a centimetre in height as much as a degree)
    }
    return w ? t / w : 0;
  }
  // the best stretch for these movements, made together: {s, len, gap}, or null. fromStart: a song or the lights started with it, so its
  // start can't move. Lengths go in fifths of a second.
  function loopFind(ms, fromStart) {
    const m0 = ms[0], fps = m0.fps, n = Math.min(...ms.map(m => m.lift.length));
    let best = null;
    const gone = (m, s, e) => m.x ? Math.hypot(m.x[e] - m.x[s], m.y[e] - m.y[s]) / 1000 : 0, step = Math.max(1, Math.round(fps / 5));
    for (let L = Math.ceil(Math.max(LOOP_MIN, Math.min(4, 0.4 * n / fps)) * fps / step) * step; L < n; L += step) {
      for (let s = 0; s + L < n && (!fromStart || !s); s++) {
        if (ms.some(m => m.cuts?.some(c => c > s && (!fromStart && c < s + 3 || c > s + L - 3) && c <= s + L))) continue;
        const short = LOOP_LONG * (1 - L / n);
        if (best && short >= best.cost) continue;
        const gap = ms.reduce((t, m) => t + loopGap(m, s, s + L), 0) / ms.length, far = ms.reduce((t, m) => t + gone(m, s, s + L), 0) / ms.length, cost = gap + short + LOOP_FAR * far;
        if (!best || cost < best.cost) best = {s, len: Math.round(L / fps * 100) / 100, L, gap, far, cost};
      }
    }
    return best;
  }
  function loopMade(m, s, L) {   // (frames s to s + L, the last the same as the first)
    const B = m.bones.length, cut = (xs, k = 1) => xs.slice(s * k, (s + L + 1) * k), F = m.face, W = LOOP_EASE + 1;
    const out = {...m, at: 0, q: cut(m.q, 4 * B), lift: cut(m.lift), turn: cut(m.turn), ...(m.x ? {x: cut(m.x), y: cut(m.y)} : {}), ...(F ? {face: {...F, v: cut(F.v, F.names.length)}} : {})};
    if (m.cuts) { out.cuts = m.cuts.map(c => c - s).filter(c => c > 0 && c <= L); if (!out.cuts.length) delete out.cuts; }
    const ease = k => { const x = Math.max(0, 1 - k / W); return 0.5 * x * x * (3 - 2 * x); };   // (half the difference at the join itself, none a third of a second away)
    const meet = (xs, k, j, whole) => { const at = f => f * k + j, d = xs[at(L)] - xs[at(0)] - whole; for (let f = 0; f <= Math.min(LOOP_EASE, L >> 1); f++) { xs[at(f)] = Math.round(xs[at(f)] + d * ease(f)); xs[at(L - f)] = Math.round(xs[at(L - f)] - d * ease(f)); } };
    // (where they stand and which way they face: they end where they began, the difference spread over the whole of it so no one step slides. Whole turns are kept)
    const spread = (xs, d) => { for (let f = 0; f <= L; f++) xs[f] = Math.round(xs[f] - d * f / L); };
    const turned = out.turn[L] - out.turn[0], round = Math.round(turned / (2000 * Math.PI)) * 2000 * Math.PI;
    spread(out.turn, turned - round);
    for (const k of ["x", "y"]) if (out[k]) spread(out[k], out[k][L] - out[k][0]);
    meet(out.lift, 1, 0, 0);
    if (F) F.names.forEach((_, j) => meet(out.face.v, F.names.length, j, 0));
    const put = (f, b, q) => { const l = Math.hypot(...q) || 1, o = (f * B + b) * 4; for (let c = 0; c < 4; c++) out.q[o + c] = Math.round(q[c] / l * 1e4); };
    for (let b = 0; b < B; b++) {
      const A = loopQ(out, 0, b);
      let Z = loopQ(out, L, b);
      if (A.reduce((t, c, j) => t + c * Z[j], 0) < 0) Z = Z.map(c => -c);
      const D = M.qmul(Z, M.conj(A)), none = [0, 0, 0, 1];   // (from the first to the last)
      for (let f = 0; f <= Math.min(LOOP_EASE, L >> 1); f++) { const w = ease(f); put(f, b, M.qmul(M.slerp(none, D, w), loopQ(out, f, b))); put(L - f, b, M.qmul(M.slerp(none, M.conj(D), w), loopQ(out, L - f, b))); }
      put(L, b, loopQ(out, 0, b));
    }
    return out;
  }
  // who it's for: this Sim, and anyone copied with them (the same start and length)
  const loopWho = i => { const m = simRec(i)?.motion; return m ? S.scene.sims.map((_, j) => j).filter(j => { const x = simRec(j)?.motion; return j === i || x && !simRec(j).more?.length && Math.abs(x.at - m.at) < 0.02 && x.lift.length === m.lift.length && x.fps === m.fps; }) : []; };
  async function makeLoop(i) {
    const r = simRec(i), m = r?.motion;
    if (!m) return;
    if (r.more?.length) return toast("It can only loop a single movement. Remove it, and copy just the part you want.", true);
    if (S.scene.camtrack) return toast("The copied camera would jump. Remove the copied camera first, under More on the timeline.", true);
    const who = loopWho(i), ms = who.map(j => simRec(j).motion);
    if (ms.some(x => x.lift.length < LOOP_MIN * x.fps + 1)) return toast("That movement is too short to loop.", true);
    if (tl().loop && ms.every(x => !x.at && Math.abs((x.lift.length - 1) / x.fps - tl().len) < 0.05 && loopGap(x, 0, x.lift.length - 1) < 0.5)) return toast("It already loops.");   // (1366: a second press was one more step of Undo, for nothing)
    const song = !!(S.scene.music || S.scene.lighttrack || who.some(j => simRec(j).sound));
    // (1455) a loop starts at 0, and the sound and lights come forward as far as the movement does; one going already when it starts can't
    const lead = song && m.at > 0.05 ? m.at : 0, stays = x => lead && x && x.at < lead - 0.05, sooner = x => lead && x && !stays(x) ? {...x, at: Math.max(0, Math.round((x.at - lead) * 100) / 100)} : x || null;
    const off = [(stays(S.scene.music) || who.some(j => stays(simRec(j).sound))) && "music", stays(S.scene.lighttrack) && "lights"].filter(Boolean);
    const got = loopFind(ms, song);
    if (!got) return toast("That movement is too short to loop.", true);
    const made = ms.map(x => loopMade(x, got.s, got.L)), R = S.scene.refvideo, from = got.s / m.fps;
    if (!await change(["bg", ...who.map(j => "s" + j)], () => {
      who.forEach((j, q) => { if (FIXED.has(ms[q])) FIXED.add(made[q]); simRec(j).motion = made[q]; if (simRec(j).sound) simRec(j).sound = sooner(simRec(j).sound); });
      if (S.scene.music) S.scene.music = sooner(S.scene.music);
      if (S.scene.lighttrack) S.scene.lighttrack = sooner(S.scene.lighttrack);
      tl().len = got.len; tl().loop = true;
      if (R) {   // (the video beside them: from the same moment)
        const next = {...R, from: Math.round((R.from + Math.max(0, m.at - R.at + from) * R.speed) * 1000) / 1000, at: 0}, here = REF_LOCAL.get(R);
        if (here) REF_LOCAL.set(next, {...here, from: next.from, at: 0});
        S.scene.refvideo = next;
      }
    })) return toast("Couldn't make it loop: the scene is busy. Try again.", true);
    // (1366: what else is on the timeline stays where it is, and what's past the loop's end no longer plays)
    const rest = [S.scene.sims.some(r => r.keys?.length) && "poses", (S.scene.camkeys || []).length && "camera points", S.scene.sims.some((r, j) => !who.includes(j) && r.motion) && "other Sims' movements"].filter(Boolean);
    S.anim = true; S.time = 0; sideAndTop(); render(); scrub(0);
    toast(`It now loops every ${+got.len.toFixed(1)} s${got.gap > 25 ? ". The start and end were quite different, so you may see where they join" : got.far > 0.5 ? ". They drift back to where they began, so their feet may slide a little" : ""}.${rest.length ? ` The timeline's ${andList(rest)} are left as they were, and nothing after ${+got.len.toFixed(1)} s plays.` : ""}${off.length ? ` The ${andList(off)} started before they did, so may not fit as before.` : ""} Undo puts it back.`);
  }
