  // ---- (P9, 30 Dec 2026) A solid beard, for one too thick or long to paint: the game's own full beard, given the photo's outline (how far down it
  // goes and how wide it is on the way). The people finder marks a beard as part of the face, so its outline is where the face ends below the
  // mouth: a start, and the player's to move (solidDrag). Kept with the photo Sim as "solid" and shaped by studio/beardshape.py: its numbers are in
  // parts of the distance between the eyes' outer corners, down from the line through the eyes.
  const SOLID_AT = [0, 1 / 3, 2 / 3, 0.92], SOLID_LIM = {tip: [1.4, 2.5], w: [0.15, 2.4]}, SOLID_MOUTH = 0.92, SOLID_PLAIN = {tip: 1.75, w: [1.5, 1.45, 1.2, 0.75]};
  const SOLID_LONG = 0.4;   // (a beard this far below the chin is more than a painted one can show, and it's worn without being asked for)
  const SOLID_MAX_TURN = 0.5;   // (its length holds on a turned face; its widths are worth a look, and the panel says so)
  const solidIn = (k, v) => +Math.max(SOLID_LIM[k][0], Math.min(SOLID_LIM[k][1], v)).toFixed(3), solidTidy = s => ({tip: solidIn("tip", s.tip), w: s.w.map(v => solidIn("w", v))});
  // where the mouth and the chin are, in the eyes' terms: {x, y, chin}
  function solidMouth(L, W, H) {
    const F = lensFrame(L, W, H), at = k => F.from(L[k].x * W, L[k].y * H), a = at(13), b = at(14), c = at(152);
    return {x: (a[0] + b[0]) / 2, y: Math.max(0.6, Math.min(1.2, (a[1] + b[1]) / 2)), chin: c[1], cx: c[0]};
  }
  // The outline in the photo: {tip, w, side, long, seen}, or null when there's no telling. side: how far its middle is to one side of the eyes'.
  // long: how far below the chin it ends; seen: false when it runs off the photo or into something else.
  async function solidGuess(src, L) {
    const W = src.width, H = src.height, F = lensFrame(L, W, H), m = solidMouth(L, W, H), N = 384, V = 3.6, k = N / (V * F.d);
    const cv = document.createElement("canvas"); cv.width = N; cv.height = N;   // (their face alone and upright, as the finder likes it)
    const g = cv.getContext("2d", {willReadFrequently: true}), o = F.to(m.x, m.y + 0.35), u = F.to(m.x + 1, m.y + 0.35);
    g.fillStyle = "#808080"; g.fillRect(0, 0, N, N); g.translate(N / 2, N / 2); g.rotate(-Math.atan2(u[1] - o[1], u[0] - o[0])); g.scale(k, k); g.translate(-o[0], -o[1]); g.imageSmoothingQuality = "high"; g.drawImage(src, 0, 0);
    const seg = await segModel(), mk = (await seg.segment(cv)).categoryMask;
    let A, n, rows;
    try { A = mk.getAsUint8Array(); n = mk.width; rows = mk.height; } finally { mk.close?.(); }
    const q = n / V, X = x => n / 2 + (x - m.x) * q, Y = y => rows / 2 + (y - m.y - 0.35) * q, face = (x, y) => A[y * n + x] === 3;
    let mid = Math.round(X(m.x)), last = null;
    const run = [];
    for (let y = Math.round(Y(m.y)); y < rows; y++) {   // (row by row down from the mouth, the stretch of face under the one above)
      let c = -1;
      for (let d = 0; d < 0.3 * q && c < 0; d++) c = face(mid - d, y) ? mid - d : face(mid + d, y) ? mid + d : -1;
      if (c < 0) break;
      let a = c, b = c;
      while (a > 0 && face(a - 1, y)) a--;
      while (b < n - 1 && face(b + 1, y)) b++;
      if (last && b - a < 0.1 * q) break;
      run.push([a, b]); last = [a, b]; mid = Math.round((a + b) / 2);
    }
    if (run.length < 0.3 * q) return null;
    const tip = m.y + (run.length - 1) / q, at = t => { const i = Math.min(run.length - 1, Math.round(t * (run.length - 1))), near = run.slice(Math.max(0, i - 2), i + 3); return near.map(r => r[1] - r[0]).sort((a, b) => a - b)[near.length >> 1] / q; };
    const below = F.to(m.x, tip + 0.03), low = run.slice(Math.floor(run.length / 2)), side = low.reduce((t, r) => t + (r[0] + r[1]) / 2, 0) / low.length;
    return {...solidTidy({tip, w: SOLID_AT.map(at)}), y: m.y, side: m.x + (side - n / 2) / q, long: tip - m.chin, seen: below[1] < H - 2 && run.every(r => r[0] > 1 && r[1] < n - 2)};
  }
  // ---- worn
  const solidPhoto = ph => !!(ph.src && ph.L);
  // reads the photo once, kept while the face in it is the same
  async function solidOf(ph) {
    if (!solidPhoto(ph)) return null;
    if (ph.solidOf !== ph.L) { ph.solidOf = ph.L; ph.solidRead = ph.solidKept = null; ph.solidRead = await solidGuess(ph.src, ph.L).catch(e => { console.warn("the beard's outline:", e); return null; }); }
    return ph.solidRead;
  }
  // whether what the photo shows wants one: a face not turned far, and an outline that ends well below the chin
  const solidWanted = ph => { const r = ph.solidOf === ph.L && ph.solidRead; return !!(r && r.seen && r.long > SOLID_LONG && Math.abs(lensTurn(ph.L)) < SOLID_MAX_TURN); };
  // (2344) the outline alone, where no hair was read by its colour at the chin or jaw (white beards mostly): offered, never put on unasked
  const chinSeen = ph => !!(ph.fhRead?.parts?.h || ph.fhRead?.parts?.j);
  const solidOffer = (ph, sp) => solidWanted(ph) && !chinSeen(ph) && !sp.solid && !sp.cmk?.beard && !sp.cmk?.stubble && (sp.fhair ? !sp.fhair.h && !sp.fhair.j : !sp.beard) && beardAges(ph)
    ? `<p class="hint">The photo may show a long beard.</p><div class="sc-tools"><button type="button" class="btn small" id="scPhSolidWear">Wear a solid beard</button></div>` : "";
  // chosen: the outline, over a painted one for where it can't be (a full one, if the photo's own colours show nothing at the chin)
  function takeSolid(ph, sp) {
    if (!wearBeard(ph, sp, true) || !sp.fhair?.h && !sp.fhair?.j) { delete sp.fhair; sp.beard = "uuface-beard"; }
    wearSolid(ph, sp);
  }
  const wearSolid = (ph, sp = ph.spec) => { sp.solid = ph.solidKept || solidTidy(ph.solidOf === ph.L && ph.solidRead || SOLID_PLAIN); };
  const solidOpt = (ph, sp) => sp.solid || beardAges(ph) ? `<option value="solid"${sp.solid ? " selected" : ""}>Solid beard</option>` : "";
  // ---- the panel: the photo with the outline on it, to pull into shape, and the same by sliders
  const SOLID_SLIDE = [["tip", "Length"], ["0", "Width at the mouth"], ["1", "Width below that"], ["2", "Width lower down"], ["3", "Width at the end"]];
  const solidPart = (s, k) => k === "tip" ? s.tip : s.w[+k], solidLim = k => SOLID_LIM[k === "tip" ? "tip" : "w"];
  const solidWith = (s, k, v) => solidTidy(k === "tip" ? {...s, tip: v} : {...s, w: s.w.map((x, j) => j === +k ? v : x)});
  function solidHtml(ph, sp) {
    const s = sp.solid;
    if (!s || !beardAges(ph)) return "";
    return `<div class="sc-lens sc-solid" role="group" aria-label="Shape of their beard"><canvas id="scPhSolidCv" width="560" height="560" role="img" aria-label="${solidPhoto(ph) ? "The photo with" : "A drawing of"} the outline of their beard"></canvas>`
      + `<p class="hint">${solidPhoto(ph) && Math.abs(lensTurn(ph.L)) > LENS_MAX_TURN ? "Their face is turned in this photo, so check the outline: one facing the camera works better." : "Drag the dots until the line follows the edge of the beard."} It comes in the game's own hair colours.</p>`
      + `<details${ph.solidMore ? " open" : ""} id="scPhSolidMore"><summary>Adjust with sliders</summary>`
      + SOLID_SLIDE.map(([k, t]) => { const [a, b] = solidLim(k); return field(t, `<input type="range" id="scPhSolid-${k}" min="0" max="100" value="${Math.round(100 * (solidPart(s, k) - a) / (b - a))}">`); }).join("") + `</details>`
      + (solidPhoto(ph) ? `<div class="sc-tools"><button type="button" class="btn small" id="scPhSolidAgain" title="Finds the outline in the photo afresh">Start again from the photo</button></div>` : "") + `</div>`;
  }
  // what's shown, and to and from the eyes' own terms: {to, from, side, y (the mouth)}
  function solidView(ph, cv) {
    const m = solidPhoto(ph) ? solidMouth(ph.L, ph.src.width, ph.src.height) : {x: 0, y: SOLID_MOUTH}, side = ph.solidOf === ph.L && ph.solidRead?.side || m.x, q = cv.width / 2.7;
    return {q, side, y: m.y, to: (x, y) => [cv.width / 2 + (x - side) * q, (y - 0.05) * q], from: (X, Y) => [(X - cv.width / 2) / q + side, Y / q + 0.05]};
  }
  // the dots: [[which, x, y]], both sides of each width, and the end
  const solidDots = (s, V) => [["tip", V.side, s.tip], ...SOLID_AT.flatMap((t, k) => [1, -1].map(d => [String(k), V.side + d * s.w[k] / 2, V.y + t * (s.tip - V.y)]))];
  function paintSolid(set, ph) {
    const cv = set.querySelector("#scPhSolidCv"), s = ph.spec?.solid;
    if (!cv || !s) return;
    const g = cv.getContext("2d"), V = solidView(ph, cv);
    g.setTransform(1, 0, 0, 1, 0, 0); g.fillStyle = "#3a3f45"; g.fillRect(0, 0, cv.width, cv.height);
    if (solidPhoto(ph)) {
      const F = lensFrame(ph.L, ph.src.width, ph.src.height), o = F.to(0, 0), u = F.to(1, 0), k = V.q / F.d;
      g.save(); g.translate(...V.to(0, 0)); g.rotate(-Math.atan2(u[1] - o[1], u[0] - o[0])); g.scale(k, k); g.translate(-o[0], -o[1]); g.imageSmoothingQuality = "high"; g.drawImage(ph.src, 0, 0); g.restore();
    } else {
      g.strokeStyle = "#8a9099"; g.lineWidth = 3;
      g.beginPath(); g.moveTo(...V.to(-0.2, SOLID_MOUTH)); g.quadraticCurveTo(...V.to(0, SOLID_MOUTH + 0.05), ...V.to(0.2, SOLID_MOUTH)); g.stroke();
      g.beginPath(); g.moveTo(...V.to(-0.12, 0.62)); g.quadraticCurveTo(...V.to(0, 0.7), ...V.to(0.12, 0.62)); g.stroke();
    }
    const side = d => [...SOLID_AT.map((t, k) => V.to(V.side + d * s.w[k] / 2, V.y + t * (s.tip - V.y))), V.to(V.side, s.tip)], a = side(1), b = side(-1).slice(0, -1).reverse();
    for (const [w, c] of [[6, "rgba(0,0,0,.6)"], [3, "#4fc3f7"]]) { g.beginPath(); [...a, ...b].forEach((p, k) => g[k ? "lineTo" : "moveTo"](...p)); g.lineJoin = "round"; g.lineWidth = w; g.strokeStyle = c; g.stroke(); }
    for (const [, x, y] of solidDots(s, V)) { g.beginPath(); g.arc(...V.to(x, y), 9, 0, 7); g.fillStyle = "#4fc3f7"; g.fill(); g.lineWidth = 2; g.strokeStyle = "#000"; g.stroke(); }
  }
  function solidDrag(set, ph, done) {
    let hold = null;
    const where = e => { const cv = e.target, b = cv.getBoundingClientRect(), V = solidView(ph, cv); return [V, ...V.from((e.clientX - b.left) * cv.width / b.width, (e.clientY - b.top) * cv.height / b.height)]; };
    set.addEventListener("pointerdown", e => {
      if (e.target.id !== "scPhSolidCv" || !ph.spec?.solid || e.button) return;
      const [V, x, y] = where(e), [k, far] = solidDots(ph.spec.solid, V).map(([k, a, b]) => [k, Math.hypot(x - a, y - b)]).reduce((p, q) => q[1] < p[1] ? q : p);
      if (far > 0.18) return;
      hold = {id: e.pointerId, k, x, y, was: ph.spec.solid, d: x < V.side ? -1 : 1};
      try { e.target.setPointerCapture(e.pointerId); } catch { /* already lifted */ }
      e.preventDefault();
    });
    set.addEventListener("pointermove", e => {
      if (!hold || e.pointerId !== hold.id || e.target.id !== "scPhSolidCv" || !ph.spec?.solid) return;
      const [, x, y] = where(e);
      ph.spec.solid = solidWith(hold.was, hold.k, solidPart(hold.was, hold.k) + (hold.k === "tip" ? y - hold.y : 2 * hold.d * (x - hold.x)));
      hold.went = true; paintSolid(set, ph);
    });
    const end = e => { if (!hold || e.pointerId !== hold.id) return; const went = hold.went; hold = null; if (went) done(); };
    set.addEventListener("pointerup", end); set.addEventListener("pointercancel", end);
    set.addEventListener("input", e => { if (solidSlide(ph, e.target)) paintSolid(set, ph); });
    set.addEventListener("toggle", e => { if (e.target.id === "scPhSolidMore") ph.solidMore = e.target.open; }, true);
  }
  function solidSlide(ph, t) {
    const k = /^scPhSolid-(tip|[0-3])$/.exec(t.id || "")?.[1];
    if (!k || !ph.spec?.solid) return false;
    const [a, b] = solidLim(k);
    ph.spec.solid = solidWith(ph.spec.solid, k, a + (b - a) * +t.value / 100);
    return true;
  }
