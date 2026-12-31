  // ---- (P8, 30 Dec 2026) Their glasses in the shape of the photo's: the outline of a lens, how far apart they are, how low they sit and how thick the
  // rim is, found in the photo as a start and then the player's to move (lensBox). Kept with the photo Sim as "lens" and put on the game's pair by
  // studio/lensshape.py; all of it in parts of the distance between the eyes' outer corners. The shape is the wearer's left lens's and mirrored.
  const LENS_N = 16, LENS_MAX_TURN = 0.26;   // (a face turned further than that shows one lens squeezed: a front-on photo is asked for)
  const LENS_START = {r: null, gap: 0.74, drop: 0.06, rim: 0.02};
  const lensRound = (a, b, n = 2.3) => Array.from({length: LENS_N}, (_, k) => { const t = 2 * Math.PI * k / LENS_N; return (Math.abs(Math.cos(t) / a) ** n + Math.abs(Math.sin(t) / b) ** n) ** (-1 / n); });
  // where a photo's point is in the eyes' own terms, and back: x to the wearer's left (the photo's right), y down, 1 between the outer corners
  function lensFrame(L, W, H) {
    const P = k => [L[k].x * W, L[k].y * H], a = P(33), b = P(263), c = P(133), e = P(362), d = Math.hypot(b[0] - a[0], b[1] - a[1]), u = [(b[0] - a[0]) / d, (b[1] - a[1]) / d];
    const o = [(a[0] + b[0]) / 2, (a[1] + b[1] + c[1] + e[1]) / 4 + ((a[0] + b[0]) / 2 - (a[0] + b[0] + c[0] + e[0]) / 4) * u[1] / (u[0] || 1)];
    return {d, to: (x, y) => [o[0] + d * (x * u[0] - y * u[1]), o[1] + d * (x * u[1] + y * u[0])],
            from: (X, Y) => [((X - o[0]) * u[0] + (Y - o[1]) * u[1]) / d, (-(X - o[0]) * u[1] + (Y - o[1]) * u[0]) / d]};
  }
  // how far round the face is turned, 0 for front-on, by the nose bridge's place between the outer corners (to the photo's right above 0)
  const lensTurn = L => ((L[168].x - L[33].x) / (L[263].x - L[33].x) - 0.5) * 2;
  // the lens's edge at an angle, a smooth line through its points (as studio/lensshape.py's)
  function lensAt(r, t) {
    const x = ((t / (2 * Math.PI) * LENS_N) % LENS_N + LENS_N) % LENS_N, k = Math.floor(x), f = x - k, [a, b, c, e] = [-1, 0, 1, 2].map(j => r[(k + j + LENS_N) % LENS_N]);
    return b + 0.5 * f * (c - a + f * (2 * a - 5 * b + 4 * c - e + f * (3 * (b - c) + e - a)));
  }
  // The outline as the photo shows it: the closed line round both eyes at once that best keeps to thin lines and edges the two lenses share, near
  // the size lenses are. A start, not a reading: the player sees it on the photo and moves it. "side": how far the pair sits to one side of the
  // eyes, as it does on a face turned a little (it stands forward of them); only for drawing it on the photo.
  function lensGuess(cv, L) {
    const W = cv.width, H = cv.height, F = lensFrame(L, W, H), px = cv.getContext("2d", {willReadFrequently: true}).getImageData(0, 0, W, H).data, A = 64, R0 = 0.13, DR = 0.006, NR = 66;
    const keep = new Map(), lab = (x, y) => {
      const [X, Y] = F.to(x, y), i = Math.max(0, Math.min(W - 1, Math.round(X))), j = Math.max(0, Math.min(H - 1, Math.round(Y))), o = j * W + i, q = 4 * o;
      if (!keep.has(o)) keep.set(o, toLab([px[q] / 255, px[q + 1] / 255, px[q + 2] / 255]));
      return keep.get(o);
    };
    const far = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]), usual = lensRound(0.27, 0.22), want = Array.from({length: A}, (_, a) => lensAt(usual, 2 * Math.PI * a / A));
    const place = (at, s, r, t) => [at.side + s * (at.gap / 2 + r * Math.cos(t)), at.drop - r * Math.sin(t)];
    const look = (at, step) => {   // (the best closed line round these middles: {r, X, Y, cost, sure})
      const score = Array.from({length: A}, (_, a) => {
        const t = 2 * Math.PI * a / A, row = new Float32Array(NR);
        for (const s of [1, -1]) {
          const c = Array.from({length: NR + 12}, (_, i) => lab(...place(at, s, R0 + (i - 6) * DR, t))), v = new Float32Array(NR);
          for (let i = 0; i < NR; i++) {
            const m = c[i + 6];
            for (const w of [2, 3, 5]) {   // (a line: unlike both what's inside and what's outside it, the same way)
              const p = c[i + 6 - w], q = c[i + 6 + w];
              v[i] = Math.max(v[i], Math.min(far(m, p), far(m, q)) * ((m[0] - p[0]) * (m[0] - q[0]) > 0 ? 1 : 0.3));
            }
            v[i] = Math.max(v[i], 0.35 * far(c[i + 4], c[i + 8]));   // (an edge: a thick rim's, or a dark lens's)
          }
          for (let i = 0; i < NR; i++) row[i] += Math.min(30, Math.max(v[i], 0.8 * (v[i - 1] || 0), 0.8 * (v[i + 1] || 0)));
        }
        return row;
      });
      const cost = (a, i) => -score[a][i] / 30 + 72 * (R0 + i * DR - want[a]) ** 2;
      let top = Infinity, line = null;
      for (let s0 = 6; s0 < NR - 6; s0 += step) {
        let T = new Float32Array(NR).fill(1e9);
        const back = [];
        T[s0] = cost(0, s0);
        for (let a = 1; a <= A; a++) {
          const N = new Float32Array(NR).fill(1e9), b = new Int16Array(NR);
          for (let i = 0; i < NR; i++) for (let j = Math.max(0, i - 3); j <= Math.min(NR - 1, i + 3); j++) { const c = T[j] + 0.035 * (i - j) ** 2; if (c < N[i]) { N[i] = c; b[i] = j; } }
          if (a < A) for (let i = 0; i < NR; i++) N[i] += cost(a, i);
          T = N; back.push(b);
        }
        if (T[s0] < top) { top = T[s0]; line = [s0]; for (let a = A - 1; a >= 1; a--) line.unshift(back[a][line[0]]); }
      }
      return {r: line.map(i => R0 + i * DR), cost: top, sure: line.reduce((t, i, a) => t + score[a][i] / 60, 0) / A};
    };
    const across = r => { const X = r.map((q, a) => q * Math.cos(2 * Math.PI * a / A)), Y = r.map((q, a) => q * Math.sin(2 * Math.PI * a / A)); return {X, Y, mx: (Math.max(...X) + Math.min(...X)) / 2, my: (Math.max(...Y) + Math.min(...Y)) / 2}; };
    const turn = lensTurn(L);
    let at = null, best = null;
    for (const side of Math.abs(turn) < 0.04 ? [0] : [0, 0.4 * turn, 0.8 * turn]) for (const gap of [0.68, 0.8]) for (const drop of [0.03, 0.11]) {
      const m = {side, gap, drop}, got = look(m, 6);
      if (!best || got.cost < best.cost) { best = got; at = m; }
    }
    for (let round = 0; round < 3; round++) {   // (again round its own middle, and a little to each side)
      const c = across(best.r), mid = {side: at.side, gap: Math.max(0.5, Math.min(1, at.gap + 2 * c.mx)), drop: Math.max(-0.1, Math.min(0.25, at.drop - c.my))};
      best = null;
      for (const s of [0, -0.02, 0.02]) { const m = {...mid, side: mid.side + s}, got = look(m, round < 2 ? 4 : 2); if (!best || got.cost < best.cost - (s ? 0.3 : 0)) { best = got; at = m; } }
    }
    // the rim's thickness, and the lens's own edge inside it: how far the line's colour goes each way before it's nearer the skin's or the lens's
    const ins = [], outs = [];
    best.r.forEach((r, a) => { for (const s of [1, -1]) {
      const t = 2 * Math.PI * a / A, c = i => lab(...place(at, s, r + i * 0.003, t)), m = [-1, 0, 1].map(c).sort((p, q) => p[0] - q[0])[0];
      for (const [d, list] of [[-1, ins], [1, outs]]) { const o = c(d * 30); let i = 0; while (i < 26 && far(c(d * i), m) < 0.5 * far(o, m)) i++; if (far(o, m) > 12) list.push(i * 0.003); }
    } });
    const mid = v => v.length > 12 ? v.sort((p, q) => p - q)[v.length >> 1] : 0.004, inner = Math.min(0.03, mid(ins)), rim = Math.max(0.006, Math.min(0.07, inner + mid(outs)));
    const c = across(best.r.map(r => r - inner)), gap = at.gap + 2 * c.mx, drop = at.drop - c.my, pol = c.X.map((x, i) => [Math.atan2(c.Y[i] - c.my, x - c.mx), Math.hypot(x - c.mx, c.Y[i] - c.my)]);
    const r = Array.from({length: LENS_N}, (_, k) => {
      const t = 2 * Math.PI * k / LENS_N, near = pol.map(p => { const g = Math.abs(((p[0] - t) % (2 * Math.PI) + 3 * Math.PI) % (2 * Math.PI) - Math.PI); return [Math.exp(-((g / 0.13) ** 2)), p[1]]; }), w = near.reduce((u, x) => u + x[0], 0);
      return near.reduce((u, x) => u + x[0] * x[1], 0) / w;
    });
    return {r, gap, drop, rim, side: at.side, sure: best.sure};
  }
  // ---- the panel: the photo close up with the outline on it, to pull into shape, and the same by sliders
  const LENS_LIM = {r: [0.08, 0.6], gap: [0.4, 1.1], drop: [-0.25, 0.35], rim: [0.004, 0.09], side: [-1, 1]}, lensIn = (k, v) => Math.max(LENS_LIM[k][0], Math.min(LENS_LIM[k][1], v));
  const LENS_SLIDE = [["w", "Width", 0.2, 1], ["h", "Height", 0.2, 1], ["gap", "Apart", 0.4, 1.1], ["drop", "Lower on the face", -0.25, 0.35], ["rim", "Frame thickness", 0.004, 0.09]];
  const lensTidy = l => ({r: l.r.map(v => +lensIn("r", v).toFixed(3)), gap: +lensIn("gap", l.gap).toFixed(3), drop: +lensIn("drop", l.drop).toFixed(3), rim: +lensIn("rim", l.rim).toFixed(3), side: +lensIn("side", l.side || 0).toFixed(3)});   // (side: how far they sit to one side in this photo, for drawing them on it only)
  const lensSpan = r => { const X = r.map((v, k) => v * Math.cos(2 * Math.PI * k / LENS_N)), Y = r.map((v, k) => v * Math.sin(2 * Math.PI * k / LENS_N)); return {w: Math.max(...X) - Math.min(...X), h: Math.max(...Y) - Math.min(...Y)}; };
  const lensPhoto = ph => !!(ph.src && ph.L);
  const LENS_FINE = 0.015;   // (2345: a finer rim than this breaks up on the Sim, so none starts finer; the slider goes there)
  const lensSide = ph => lensPhoto(ph) && ph.spec?.lens?.side || 0;
  // the photo's outline, or a plain one: also where the photo was read and no glasses were seen in it, unless it's asked for (again)
  function lensFind(ph, again = false) {
    let got = null;
    ph.lensPlain = lensPhoto(ph) && ph.glasses !== undefined && !ph.glasses && !again;   // (2346)
    if (lensPhoto(ph) && !ph.lensPlain) try {
      const cv = document.createElement("canvas"); cv.width = ph.src.width; cv.height = ph.src.height;
      cv.getContext("2d", {willReadFrequently: true}).drawImage(ph.src, 0, 0);
      got = lensGuess(cv, ph.L);
    } catch (er) { console.warn("the glasses' outline:", er); }
    ph.lensFor = ph.L;
    return lensTidy(got ? {...got, rim: Math.max(LENS_FINE, got.rim)} : {...LENS_START, r: lensRound(0.25, 0.2)});
  }
  function lensHtml(ph, sp) {
    if (!ph.accOn || !sp.acc?.glasses || !lensPhoto(ph) && !sp.lens) return "";
    const l = sp.lens, span = l && {...lensSpan(l.r), gap: l.gap, drop: l.drop, rim: l.rim};
    return `<label class="sc-check" title="Their pair, with its lenses the shape you set here"><input type="checkbox" id="scPhLens"${l ? " checked" : ""}> Shape the glasses to the photo</label>`
      + (!l ? "" : `<div class="sc-lens" role="group" aria-label="Shape of their glasses"><canvas id="scPhLensCv" width="720" height="360" role="img" aria-label="${lensPhoto(ph) ? "The photo with" : "A drawing of"} the outline of their lenses"></canvas>`
        + `<p class="hint">${ph.lensPlain && lensPhoto(ph) ? "No glasses were found in the photo, so this is a plain outline. Drag it to change its shape." : lensPhoto(ph) && Math.abs(lensTurn(ph.L)) > LENS_MAX_TURN ? "Their face is turned in this photo, so check the outline: one facing the camera works better." : "Drag the outline until it sits on the edge of the lenses. Drag inside one to move both."}</p>`
        + `<details${ph.lensMore ? " open" : ""} id="scPhLensMore"><summary>Adjust with sliders</summary>`
        + LENS_SLIDE.map(([k, t, a, b]) => field(t, `<input type="range" id="scPhLens-${k}" min="0" max="100" value="${Math.round(100 * (span[k] - a) / (b - a))}">`)).join("") + `</details>`
        + (lensPhoto(ph) ? `<div class="sc-tools"><button type="button" class="btn small" id="scPhLensAgain" title="Finds the outline in the photo afresh">${ph.lensPlain ? "Find them in the photo" : "Start again from the photo"}</button></div>` : "") + `</div>`);
  }
  // what the close-up shows: the photo levelled by the eyes, or a plain ground; to and from the eyes' own terms
  const lensView = (ph, cv) => { const q = cv.width / 1.8, x = lensSide(ph); return {q, to: (a, b) => [cv.width / 2 + (a - x) * q, cv.height / 2 + (b - 0.06) * q], from: (X, Y) => [(X - cv.width / 2) / q + x, (Y - cv.height / 2) / q + 0.06]}; };
  function paintLens(set, ph) {
    const cv = set.querySelector("#scPhLensCv"), l = ph.spec?.lens;
    if (!cv || !l) return;
    ph.lensFor = ph.L;   // (also one saved before, opened again)
    const g = cv.getContext("2d"), V = lensView(ph, cv);
    g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = "#3a3f45"; g.fillRect(0, 0, cv.width, cv.height);
    if (lensPhoto(ph)) {
      const F = lensFrame(ph.L, ph.src.width, ph.src.height), o = F.to(0, 0), u = F.to(1, 0), c = V.to(0, 0), k = V.q / F.d;
      g.save(); g.translate(...c); g.rotate(-Math.atan2(u[1] - o[1], u[0] - o[0])); g.scale(k, k); g.translate(-o[0], -o[1]); g.imageSmoothingQuality = "high"; g.drawImage(ph.src, 0, 0); g.restore();
    } else { g.strokeStyle = "#8a9099"; g.lineWidth = 3; for (const s of [1, -1]) { g.beginPath(); g.ellipse(...V.to(s * 0.35, 0), 0.15 * V.q, 0.055 * V.q, 0, 0, 7); g.stroke(); } }
    const side = lensSide(ph);
    for (const s of [1, -1]) {
      const at = (t, more = 0) => { const r = lensAt(l.r, t) + more; return V.to(side + s * (l.gap / 2 + r * Math.cos(t)), l.drop - r * Math.sin(t)); };
      const ring = more => { g.beginPath(); for (let a = 0; a <= 96; a++) g[a ? "lineTo" : "moveTo"](...at(2 * Math.PI * a / 96, more)); g.closePath(); };
      ring(l.rim); g.lineWidth = 2; g.strokeStyle = "rgba(0,0,0,.55)"; g.stroke(); g.setLineDash([6, 5]); g.strokeStyle = "#fff"; g.stroke(); g.setLineDash([]);   // (the rim's outside)
      ring(0); g.lineWidth = 6; g.strokeStyle = "rgba(0,0,0,.6)"; g.stroke(); g.lineWidth = 3; g.strokeStyle = "#4fc3f7"; g.stroke();
      for (let k = 0; k < LENS_N; k += 2) { g.beginPath(); g.arc(...at(2 * Math.PI * k / LENS_N), 7, 0, 7); g.fillStyle = "#4fc3f7"; g.fill(); g.lineWidth = 2; g.strokeStyle = "#000"; g.stroke(); }
    }
  }
  // a drag on the close-up: near the outline it pulls that part of it, inside a lens it moves the pair
  function lensDrag(set, ph, done) {
    let hold = null;
    const where = e => { const cv = e.target, b = cv.getBoundingClientRect(), [x, y] = lensView(ph, cv).from((e.clientX - b.left) * cv.width / b.width, (e.clientY - b.top) * cv.height / b.height); return [x - lensSide(ph), y]; };
    const round = (l, s, x, y) => { const X = s * x - l.gap / 2, Y = l.drop - y; return [Math.hypot(X, Y), Math.atan2(Y, X)]; };
    set.addEventListener("pointerdown", e => {
      const l = ph.spec?.lens;
      if (e.target.id !== "scPhLensCv" || !l || e.button) return;
      const [x, y] = where(e), s = x < 0 ? -1 : 1, [r, t] = round(l, s, x, y), edge = lensAt(l.r, t);
      if (r > edge + 0.12) return;
      hold = {id: e.pointerId, s, x, y, was: l, off: edge - r, move: r < edge - Math.min(0.09, 0.4 * edge), k: ((Math.round(t / (2 * Math.PI) * LENS_N) % LENS_N) + LENS_N) % LENS_N};
      try { e.target.setPointerCapture(e.pointerId); } catch { /* already lifted */ }
      e.preventDefault();
    });
    set.addEventListener("pointermove", e => {
      if (!hold || e.pointerId !== hold.id || e.target.id !== "scPhLensCv" || !ph.spec?.lens) return;
      const [x, y] = where(e), l = hold.was;
      if (hold.move) ph.spec.lens = lensTidy({...l, gap: l.gap + 2 * hold.s * (x - hold.x), drop: l.drop + y - hold.y});
      else {   // (that point goes with the pointer, along its own line from the middle, and its neighbours part of the way)
        const t = 2 * Math.PI * hold.k / LENS_N, d = (hold.s * (x - hold.x)) * Math.cos(t) - (y - hold.y) * Math.sin(t);
        ph.spec.lens = lensTidy({...l, r: l.r.map((v, j) => { const n = Math.min((j - hold.k + LENS_N) % LENS_N, (hold.k - j + LENS_N) % LENS_N); return v + d * [1, 0.72, 0.28][n] || v; })});
      }
      hold.went = true; paintLens(set, ph);
    });
    const end = e => { if (!hold || e.pointerId !== hold.id) return; const went = hold.went; hold = null; if (went) done(); };
    set.addEventListener("pointerup", end); set.addEventListener("pointercancel", end);
    set.addEventListener("input", e => { if (lensSlide(ph, e.target)) paintLens(set, ph); });
    set.addEventListener("toggle", e => { if (e.target.id === "scPhLensMore") ph.lensMore = e.target.open; }, true);
  }
  function lensSlide(ph, t) {
    const l = ph.spec?.lens, k = /^scPhLens-(\w+)$/.exec(t.id || "")?.[1];
    if (!l || !k) return false;
    const [, , from, to] = LENS_SLIDE.find(x => x[0] === k), v = from + (to - from) * +t.value / 100;
    if (k === "w" || k === "h") {   // (stretched that way: each point's new place, read again at the even angles)
      const now = lensSpan(l.r)[k], m = v / (now || 1), a = k === "w" ? m : 1, b = k === "h" ? m : 1;
      ph.spec.lens = lensTidy({...l, r: l.r.map((_, j) => { const w = 2 * Math.PI * j / LENS_N, c = Math.cos(w) / a, s = Math.sin(w) / b; return lensAt(l.r, Math.atan2(s, c)) / Math.hypot(c, s); })});
    } else ph.spec.lens = lensTidy({...l, [k]: v});
    return true;
  }
  // the outline once the photo has been looked at for glasses: a saved photo Sim opened again hasn't been (2350)
  async function lensLook(ph, sp) {
    const L = ph.L, gl = await glassesFrom(ph.src, L).catch(er => { console.warn("glasses:", er); });
    if (ph.L !== L || ph.spec !== sp) return;
    ph.glasses = gl;   // (undefined when it couldn't be read: then the outline is looked for)
    if (sp.acc?.glasses) sp.lens = lensFind(ph);
  }
  // a change in the panel: "look" when the photo has to be looked at first, "all" when the settings are drawn again too, "sim" for their picture only
  function lensChange(ph, t) {
    const sp = ph.spec;
    if (t.id === "scPhLens" && t.checked && ph.glasses === undefined && lensPhoto(ph) && !(ph.lensKept && ph.lensFor === ph.L)) return "look";
    if (t.id === "scPhLens") { if (t.checked) sp.lens = ph.lensKept && (!lensPhoto(ph) || ph.lensFor === ph.L) ? ph.lensKept : lensFind(ph); else { ph.lensKept = sp.lens; delete sp.lens; } return "all"; }
    return /^scPhLens-/.test(t.id) && sp?.lens ? "sim" : "";
  }
