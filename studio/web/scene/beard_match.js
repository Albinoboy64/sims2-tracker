  // ---- (P2) Facial hair in its own outline. The lower face is read at fixed places of the head's own face texture (where the game paints its
  // beards), each found on the photo from its face points (a thin-plate fit, so a smile or a turned head follows). Seven parts are read on each
  // side of the face, the side turned away counting less: M the moustache, C the sides of the mouth, L under the lip, H the chin, J the jaw,
  // K the lower and U the upper cheek. Each part's colour and grain against the bare cheek beside the nose are weighed by /studio/beard_looks.json
  // (tools/beard_looks.py: FairFace and Wikimedia Commons, STAGE_LEDGER). Studio's server paints what's kept (server_parts/photo_beard.py).
  const FH_ZONES = {M: [[0, .61], [.06, .61], [.12, .635], [.155, .675], [.13, .685], [.08, .655], [0, .65]], C: [[.135, .69], [.172, .69], [.172, .8], [.135, .8]],
    L: [[0, .77], [.04, .77], [.04, .81], [0, .81]], H: [[0, .82], [.11, .82], [.11, .885], [0, .89]], J: [[.17, .8], [.3, .75], [.335, .76], [.29, .82], [.17, .87]],
    K: [[.2, .7], [.33, .68], [.34, .74], [.2, .79]], U: [[.24, .62], [.35, .6], [.35, .67], [.24, .68]], R: [[.17, .48], [.3, .47], [.3, .56], [.2, .56]]};   // (R: bare cheek)
  const FH_STEP = 0.01, FH_NEAR = 0.0125, FH_WORDS = {m: "Moustache", c: "Sides of the mouth", l: "Under the lip", h: "Chin", j: "Jaw", k: "Cheeks"};
  let FH_P = null, FH = null;
  const beardLooks = () => FH_P ||= fetch("/studio/beard_looks.json").then(r => r.ok ? r.json() : null).then(t => (FH = t), () => { FH_P = null; return null; });
  // the places read, each as its share of every face point: {pts: the points' numbers, at: {part: [side 0: [...], side 1: [...]]}, w}
  function beardPlaces(T) {
    if (T.places) return T.places;
    const ks = Object.keys(T.points).map(Number), C = ks.map(k => T.points[k]), n = ks.length, M = n + 3, A = [...Array(M)].map(() => new Float64Array(2 * M));
    const phi = r2 => r2 > 1e-12 ? r2 * Math.log(r2) : 0;
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < n; j++) A[i][j] = phi((C[i][0] - C[j][0]) ** 2 + (C[i][1] - C[j][1]) ** 2) + (i === j ? 0.0008 : 0);
      [1, C[i][0], C[i][1]].forEach((p, q) => { A[i][n + q] = p; A[n + q][i] = p; });
    }
    for (let i = 0; i < M; i++) A[i][M + i] = 1;
    for (let c = 0; c < M; c++) {
      let p = c;
      for (let r = c + 1; r < M; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      [A[c], A[p]] = [A[p], A[c]];
      const d = A[c][c];
      for (let j = 0; j < 2 * M; j++) A[c][j] /= d;
      for (let r = 0; r < M; r++) if (r !== c && A[r][c]) { const f = A[r][c]; for (let j = 0; j < 2 * M; j++) A[r][j] -= f * A[c][j]; }
    }
    const share = (u, v) => { const k = C.map(c => phi((u - c[0]) ** 2 + (v - c[1]) ** 2)); k.push(1, u, v);
      const o = new Float32Array(n); for (let j = 0; j < n; j++) { let s = 0; for (let i = 0; i < M; i++) s += k[i] * A[i][M + j]; o[j] = s; } return o; };
    const inside = (poly, x, y) => { let c = false; for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) { const [xi, yi] = poly[i], [xj, yj] = poly[j];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; };
    const at = {}, spots = new Map(), w = [];
    const spot = (u, v) => { const key = u.toFixed(4) + "," + v.toFixed(4); if (!spots.has(key)) { spots.set(key, w.length); w.push(share(u, v)); } return spots.get(key); };
    for (const [z, poly] of Object.entries(FH_ZONES)) at[z] = [1, -1].map(side => { const out = [];
      for (let x = FH_STEP / 2; x < 0.36; x += FH_STEP) for (let y = 0.455; y < 0.92; y += FH_STEP) if (inside(poly, x, y)) {
        const u = 0.5 + side * x;
        out.push([spot(u, y), spot(u - FH_NEAR, y), spot(u + FH_NEAR, y), spot(u, y - FH_NEAR), spot(u, y + FH_NEAR)]);
      }
      return out; });
    return (T.places = {ks, at, w});
  }
  // what the photo shows there: {x: the numbers the rules weigh, skin: the bare cheek's colour, part: each part's colours}
  function beardFeatures(cv, L, T) {
    const {ks, at, w} = beardPlaces(T), W = cv.width, H = cv.height, px = cv.getContext("2d").getImageData(0, 0, W, H).data, n = ks.length;
    const X = ks.map(k => L[k].x * W), Y = ks.map(k => L[k].y * H), size = Math.hypot((L[10].x - L[152].x) * W, (L[10].y - L[152].y) * H), rad = Math.max(0, Math.round(size / 400));
    const rgb = w.map(s => { let x = 0, y = 0; for (let j = 0; j < n; j++) { x += s[j] * X[j]; y += s[j] * Y[j]; }
      const cx = Math.max(rad, Math.min(W - 1 - rad, Math.round(x - 0.5))), cy = Math.max(rad, Math.min(H - 1 - rad, Math.round(y - 0.5))), c = [0, 0, 0]; let m = 0;
      for (let b = -rad; b <= rad; b++) for (let a = -rad; a <= rad; a++) { const o = 4 * ((cy + b) * W + cx + a); c[0] += px[o]; c[1] += px[o + 1]; c[2] += px[o + 2]; m++; }
      return c.map(v => v / m / 255); });
    const lab = rgb.map(toLab), mid = (v, q = 0.5) => { const s = [...v].sort((a, b) => a - b); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
    const nose = (L[4].x - L[234].x) / ((L[454].x - L[234].x) || 1), hold = v => Math.max(0, Math.min(1, v)), near = [hold((nose - 0.15) / 0.35), hold((0.85 - nose) / 0.35)], both = near[0] + near[1] || 1;
    const read = (z, s) => { const q = at[z][s], l = q.map(p => lab[p[0]]); return {L: mid(l.map(v => v[0])), low: mid(l.map(v => v[0]), 0.25), a: mid(l.map(v => v[1])), b: mid(l.map(v => v[2])),
      grain: q.reduce((t, p) => t + Math.abs(lab[p[0]][0] - (lab[p[1]][0] + lab[p[2]][0] + lab[p[3]][0] + lab[p[4]][0]) / 4), 0) / q.length}; };
    const bare = [read("R", 0), read("R", 1)], x = [], part = {};
    for (const z of ["M", "C", "L", "H", "J", "K", "U"]) {
      const f = [0, 0, 0, 0, 0, 0];
      for (const s of [0, 1]) {
        const r = bare[s], q = read(z, s), sk = Math.max(r.L, 12), cr = Math.max(Math.hypot(r.a, r.b), 8), g = near[s] / both;
        [(q.L - r.L) / sk, (q.low - r.L) / sk, (Math.hypot(q.a, q.b) - Math.hypot(r.a, r.b)) / cr, (q.b - r.b) / cr, (q.a - r.a) / cr, Math.log((q.grain + 0.3) / (r.grain + 0.3))].forEach((v, i) => f[i] += g * v);
      }
      x.push(2 * f[0], 2 * Math.max(0, f[0]), 2 * f[1], f[2], 0.7 * f[3], 0.7 * f[4], f[5]);
      const seen = [0, 1].flatMap(s => near[s] < 0.3 * Math.max(...near) ? [] : at[z][s].map(p => [lab[p[0]], rgb[p[0]]])).sort((p, q) => p[0][0] - q[0][0]);
      part[z.toLowerCase()] = {f, seen};
    }
    const skin = [0, 1, 2].map(i => mid([0, 1].flatMap(s => near[s] < 0.3 * Math.max(...near) ? [] : at.R[s].map(p => rgb[p[0]][i]))));
    x.push((near[0] * bare[0].L + near[1] * bare[1].L) / both / 60 - 1);
    return {x: x.map(v => Math.max(-4, Math.min(4, v))), skin, part, nose, size};
  }
  // The facial hair in a photo: {parts: {part: how thick}, maybe, rgb, sure}, parts empty where the face looks bare (maybe: what it'd be if it isn't); null when it can't be read (the rules
  // didn't load, or the face is turned too far). "some" and "full" were set at the moustache, the chin and the jaw; the sides of the mouth, under
  // the lip and the cheeks follow by how near their colour is to the hair found, between it and the bare cheek's.
  const FH_WHOLE = 0.6, FH_TURN = [0.05, 0.95], FH_LIKE = {c: 0.45, l: 0.6, k: 0.35, u: 0.6};
  async function beardRead(cv, L, ph = {}) {
    const T = await beardLooks();
    ph.fhTurned = false;
    if (!T?.rules || !cv || !L) return null;
    const got = beardFeatures(cv, L, T), says = w => w.reduce((t, v, i) => t + v * (i < got.x.length ? got.x[i] : 1), 0), sig = v => 1 / (1 + Math.exp(-v));
    if (got.nose < FH_TURN[0] || got.nose > FH_TURN[1]) { ph.fhTurned = true; return null; }
    const sure = says(T.rules.any), parts = {}, two = v => Math.round(100 * v) / 100;   // (what it would be is worked out either way, for a player who says there's some)
    const some = ["m", "h", "j"].map(k => [k, says(T.rules[k + 1]), says(T.rules[k + 2])]), top = Math.max(...some.map(x => x[1])), found = sure > (PH.beardLeast ?? T.least);
    for (const [k, a, b] of some) if (a > 0 || a === top) parts[k] = two(0.22 + 0.78 * sig(1.5 * b));
    // (2351) not found, yet the whole lower face is far darker than the bare cheek: shadow does that too, so it isn't put on, but a player who says there's some means a full one
    const darker = k => -2 * got.part[k].f[0];
    if (!found && Math.min(...["m", "c", "h", "j", "k"].map(darker)) > FH_WHOLE) for (const k of ["m", "h", "j"]) parts[k] = two(Math.max(parts[k] || 0, Math.min(1, 0.7 * darker(k))));
    // the hair's colour: each part's darker half (its paler where the part is paler than the bare cheek, as grey and fair hair is)
    const skin = toLab(got.skin), seen = Object.keys(parts).flatMap(k => { const s = got.part[k].seen, n = Math.max(1, s.length >> 1), pale = s.length && s[s.length >> 1][0][0] > skin[0] + 1; return pale ? s.slice(-n) : s.slice(0, n); });
    if (!seen.length) return null;
    const mid = v => v.sort((a, b) => a - b)[v.length >> 1], hair = [0, 1, 2].map(i => mid(seen.map(s => s[1][i]))), hl = toLab(hair), d = hl.map((v, i) => v - skin[i]), len = d.reduce((t, v) => t + v * v, 0) || 1;
    const like = k => { const s = got.part[k].seen; return s.length ? s.reduce((t, q) => t + Math.max(0, Math.min(1, q[0].reduce((u, v, i) => u + (v - skin[i]) * d[i], 0) / len)), 0) / s.length : 0; };
    const on = k => parts[k] || 0, add = (k, from) => { const q = like(k); if (from && q > FH_LIKE[k]) parts[k] = two(from * Math.min(1, 0.4 + q)); };
    add("c", on("m") && on("h") ? Math.min(on("m"), on("h")) : 0);
    add("l", on("h"));
    add("k", on("j"));
    add("u", on("k"));
    return {parts: found ? parts : {}, maybe: parts, rgb: hexOf(hair.map(v => 255 * v)), sure, skin: got.skin};
  }
  // the nearest of the game's own, worn where theirs can't be (another age, or the game until its test)
  function gameBeard(parts) {
    const {m = 0, h = 0, j = 0} = parts, most = Math.max(m, h, j);
    if (!most) return "";
    if (j >= 0.25 && j >= 0.45 * most) return most > 0.8 && j > 0.6 ? "uuface-beard" : "uuface-stubble" + (most > 0.58 ? 4 : most > 0.5 ? 3 : most > 0.3 ? 2 : 1);
    if (most < 0.4) return "uuface-stubble2";
    return h >= 0.4 * most ? "uuface-goatee" : "uuface-mustache";
  }
  // the photo's hair in the light the Sim's skin is in: as much lighter or darker as their skin is than the photo's
  // (each channel, so a photo in blue or orange light doesn't colour it; never bluer, greener or pinker than hair is)
  function beardRgb(rd, skin) {
    const c = [1, 3, 5].map((i, k) => parseInt(rd.rgb.slice(i, i + 2), 16) * Math.max(0.6, Math.min(1.6, skin[k] / Math.max(8, 255 * rd.skin[k])))), l = toLab(c.map(v => Math.max(10, Math.min(235, v)) / 255));
    const a = Math.max(0, Math.min(24, l[1])), b = Math.max(0, Math.min(38, l[2]));
    return fromLab([Math.max(4, Math.min(88, l[0])), Math.max(a, 0.4 * b), Math.max(b, 0.8 * a)]);
  }
  // (2340) an elder's: a dark or coloured one greyed as the game greys their hair (photo_beard.py's _fhair_worn); one that's pale and grey already stays
  function beardGreyed(hex) {
    const c = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)), most = Math.max(...c), lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    if (lum >= 110 && most - Math.min(...c) < 45) return hex;
    const grey = Math.min(190, 96 + 0.45 * lum);
    return "#" + c.map(v => Math.round(0.15 * v * grey / Math.max(1, most) + 0.85 * grey).toString(16).padStart(2, "0")).join("");
  }
  // (2349) the colour for one made in Make for the game: the hair as read for As in the photo, in the light the Sim's skin is in; null when it couldn't be read
  function beardMadeRgb(ph, sp) {
    const rgb = ph.fhRead && beardRgb(ph.fhRead, simSkinRgb(sp, customNow(sp.sex, ph.age || "Adult")));
    return rgb && ph.age === "Elder" ? beardGreyed(rgb) : rgb;
  }
  const beardAges = ph => ph.spec?.sex === "m" && ["Adult", "Elder"].includes(photoFitAge(ph));
  // reads the photo once (kept while the photo and the face in it are the same)
  async function beardOf(ph) {
    const {src, L} = ph;   // (2362: the photo itself, never a better-lit one from the side, whose far cheek can't be seen)
    if (!src || !L) return null;
    await solidOf(ph);   // (P9: whether it's one to wear as a solid beard)
    if (ph.fhOf !== L) { ph.fhOf = L; ph.fhRead = ph.fhKept = null; ph.fhRead = await beardRead(src, L, ph).catch(e => { console.warn("facial hair:", e); return null; }); }
    return ph.fhRead;
  }
  // puts the photo's facial hair on them: false when there's none to put (asked: the player chose it, whether or not it was seen)
  function wearBeard(ph, sp = ph.spec, asked = false) {
    if (!asked && solidWanted(ph) && chinSeen(ph)) wearSolid(ph, sp);   // (P9: over the painted one, which they wear where it can't be)
    const rd = ph.fhRead, parts = asked ? rd?.maybe : rd?.parts;
    if (ph.fhKept) { [sp.fhair, sp.beard] = ph.fhKept; ph.fhKept = null; return true; }
    if (!parts || !Object.keys(parts).length) return false;
    const rgb = beardRgb(rd, simSkinRgb(sp, customNow(sp.sex, ph.age || "Adult")));
    sp.fhair = {rgb: ph.age === "Elder" ? beardGreyed(rgb) : rgb, ...parts};
    sp.beard = gameBeard(parts);
    return true;
  }
  // the menu's own line, while there's a photo to read or they have it
  const beardOpt = (ph, sp) => sp.fhair || ph.fhKept || ph.fhRead && beardAges(ph) ? `<option value="photo"${sp.fhair && !sp.solid ? " selected" : ""}>As in the photo</option>` : "";
  // under the colours: which parts have hair, how thick, and its colour
  const FH_THICK = [[0.3, "Light"], [0.55, "Stubble"], [0.8, "Short"], [1, "Full"]];
  function beardHtml(ph, sp) {
    const f = sp.fhair;
    if (sp.solid) return solidHtml(ph, sp);
    const offer = solidOffer(ph, sp);
    if (!f && !sp.beard && !sp.cmk?.beard && ph.fhTurned && beardAges(ph)) return `<p class="hint">Their face is turned too far in the photo to read facial hair. Pick any they have here.</p>` + offer;
    if (!f && !sp.beard && !sp.cmk?.beard && !sp.cmk?.stubble && !offer && beardAges(ph) && ph.fhRead && !Object.keys(ph.fhRead.parts).length)   // (2351: some are missed, and nothing said so)
      return `<p class="hint">No facial hair seen in the photo. If they have some, choose <b>As in the photo</b>.</p>`;
    if (!f || !beardAges(ph)) return offer;
    const most = Math.max(...Object.keys(FH_WORDS).map(k => f[k] || 0)), now = FH_THICK.reduce((b, x) => Math.abs(x[0] - most) < Math.abs(b[0] - most) ? x : b)[0];
    return `<div class="sc-fhair" role="group" aria-label="Facial hair as in the photo"><div class="sc-tools">`
      + Object.entries(FH_WORDS).map(([k, t]) => `<label class="sc-check"><input type="checkbox" id="scPhFh-${k}"${f[k] ? " checked" : ""}> ${t}</label>`).join("") + `</div><div class="sc-mvrow">`
      + field("Thickness", `<select id="scPhFhThick">${FH_THICK.map(([v, t]) => `<option value="${v}"${v === now ? " selected" : ""}>${t}</option>`).join("")}</select>`)
      + field("Colour", `<input type="color" id="scPhFhRgb" value="${f.rgb}">`) + `</div></div>` + offer;
  }
  // a change in those: true when it was one
  function beardChange(ph, t) {
    const sp = ph.spec, f = sp?.fhair;
    if (!f || !/^scPhFh/.test(t.id)) return false;
    const parts = Object.keys(FH_WORDS).filter(k => f[k]), most = Math.max(0, ...parts.map(k => f[k]));
    if (t.id === "scPhFhRgb") f.rgb = t.value.toLowerCase();
    else if (t.id === "scPhFhThick") for (const k of [...parts, ...(f.u ? ["u"] : [])]) f[k] = Math.max(0.1, Math.min(1, Math.round(100 * f[k] * +t.value / most) / 100));
    else {
      const k = t.id.slice(7);
      if (t.checked) f[k] = most || 0.8; else { delete f[k]; if (k === "k") delete f.u; }
      if (!Object.keys(FH_WORDS).some(q => f[q])) { delete sp.fhair; sp.beard = ""; return true; }
    }
    sp.beard = gameBeard(f);
    return true;
  }
