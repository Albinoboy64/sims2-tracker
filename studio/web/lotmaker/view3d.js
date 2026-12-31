  // ---------------------------------------------------------------- the 3D view (owner, 16 Dec: plan first; E36: a switch between the plan, 3D and both side by side)
  // The lot as the plan has it, in the game's own wallpapers and floors (lots_view: the made lot's records, read as
  // Scene reads a placed lot's), drawn by Scene's S3View. Its canvas is kept across redraws of the screen (a new
  // canvas would need a new 3D context each time); drag it to turn round the lot.
  const VIEW3_HINT = `${VIEW_HINT}. Doors, windows and furniture aren't drawn here.`;   // (2392)
  // (2392) a plain daylight: under a portrait's lights a grey roof looked cream, and under Scene's day a white wall was nearly black on its
  // shaded side. Light from every side and above, so each wall shows its own colours, and a sun to tell the sides apart
  const DAYLIGHT = [[[1, 0, 0], 1], [[-1, 0, 0], 1], [[0, 1, 0], 1], [[0, -1, 0], 1], [[0, 0, 1], 0.5], [[1.5, 1.2, 2], 0.35]].map(([from, k]) => [from, [k, k, k]]);
  const V3 = {mode: "plan", on: false, cv: null, view: null, yaw: Math.PI / 2, tilt: -0.75, zoom: 1, gen: 0, msg: "", t: 0};   // (pi / 2: from the street)
  let scripts3dP = null;
  const scripts3d = () => (scripts3dP ||= ["/studio/s3math.js", "/studio/s3view.js"].reduce((p, src) => p.then(() => window[src.includes("math") ? "S3" : "S3View"] ? null
    : new Promise((ok, no) => document.head.appendChild(Object.assign(document.createElement("script"), {src, onload: ok, onerror: () => { scripts3dP = null; no(new Error("its files didn't load")); }})))), Promise.resolve()));
  const VIEWS = [["plan", "Plan", "Draw on the lot from above"], ["3d", "3D", "The lot in your game's own walls and floors"], ["both", "Both", "The plan and 3D side by side"]];
  const viewSwitch = () => `<span class="lm-views" role="group" aria-label="View">${VIEWS.map(([k, n, tip]) =>
    `<button type="button" class="chip-btn${V3.mode === k ? " on" : ""}" data-lm-view="${k}" aria-pressed="${V3.mode === k}" title="${tip}">${n}</button>`).join("")}</span>`;
  const view3dText = () => V3.on ? `<div class="lm-3d"><div id="lm3dHost" class="lm-3d-host"></div><p class="hint" id="lm3dMsg" role="status">${esc(V3.msg || VIEW3_HINT)}</p></div>` : "";
  function viewAs(mode) {
    if (V3.mode === mode) return;
    const was = V3.on;
    V3.mode = mode;
    if (mode === "plan") return hide3d();
    if (!was) return show3d();
    draw(); refresh3d();   // (another size)
  }
  function attach3d() {   // (after each redraw: the kept canvas back in its place)
    const host = $l("#lm3dHost");
    if (host && V3.cv && V3.cv.parentElement !== host) host.appendChild(V3.cv);
  }
  const say3d = t => { V3.msg = t; const m = $l("#lm3dMsg"); if (!m) return; if (/…$|\d%/.test(t)) waitText(m, t); else m.textContent = t || VIEW3_HINT; };
  async function show3d() {
    V3.on = true; V3.msg = "Reading the game's 3D files…"; draw();
    try {
      await scripts3d();
      await face3dReady(() => L.open && V3.on, s => say3d(`Reading the game's 3D files (${Math.round(s.progress?.pct || 1)}%). The first time takes a few minutes.`));
    } catch (e) { say3d(couldnt("show it in 3D", e)); return; }
    if (L.open && V3.on) refresh3d();
  }
  function hide3d() {
    V3.on = false; V3.gen++; V3.view?.close?.(); V3.view = null; V3.cv = null; V3.msg = ""; draw();
  }
  const later3d = () => { if (V3.on) { clearTimeout(V3.t); V3.t = setTimeout(refresh3d, 700); } };
  async function refresh3d() {
    if (!V3.on || !L.w || !window.S3View) return;
    const n = ++V3.gen;
    say3d("Drawing…");
    let got;
    try { got = await api("/api/studio/lots/view", ask()); } catch (e) { got = {error: couldnt("draw it", e)}; }
    if (n !== V3.gen || !L.open || !V3.on) return;
    if (got.error) return say3d(L.steep && /too steep/.test(got.error) ? "Drawn once nothing's on ground too steep." : got.error);   // (1007: said under the plan already)
    // (a new canvas each time: S3View's close lets its 3D context go, and a canvas never gets another)
    V3.view?.close?.();
    V3.cv?.remove();
    V3.cv = document.createElement("canvas"); V3.cv.className = "lm-3d-cv"; V3.cv.setAttribute("aria-label", "The lot in 3D. Drag to turn and tilt it, scroll to zoom.");
    wire3d(V3.cv);
    attach3d();
    const host = $l("#lm3dHost"), room = Math.max(280, Math.round(host?.getBoundingClientRect().width || 480)), tall = Math.max(260, innerHeight - 260), dpr = devicePixelRatio || 1;
    const h = Math.min(tall, Math.round(room * (V3.mode === "both" ? 0.9 : 0.62))), w = Math.min(room, Math.round(h / 0.55));
    // (framed for the part that can be built on: the camera 1.3 times its width away, that width filling the view; S3View's
    // scale is the picture's size at what the camera looks at, its x in proportion to the distance)
    const span = Math.max(L.w, L.d - STREET) + 4, D = 1.3 * span;
    V3.view = window.S3View(V3.cv, [got], {size: [w * dpr | 0, h * dpr | 0], places: [{x: 0, y: 0, turn: 0}], shadows: () => false,
      frame: {s: 2 * D / span, cx: 0, cz: 0, dist: D}, wide: () => true, lot: () => ({walls: "", top: null}), onReady: () => paint3dLot()});
    if (!V3.view) return say3d(Studio.no3d("show it in 3D"));
    V3.view.setLights?.(DAYLIGHT, true);
    V3.cv.style.width = w + "px"; V3.cv.style.height = h + "px";
    say3d("");
    paint3dLot();
  }
  function paint3dLot() {   // (from above: S3View's tilt is down for less than 0)
    if (V3.view) V3.view.draw(V3.yaw, V3.tilt, V3.zoom, 0);
  }
  function wire3d(cv) {   // (8.37, item 52: the same as every 3D view, page/view_keys.js: it used to only spin)
    viewControls(cv, {turn: a => { V3.yaw += a; paint3dLot(); },
      tilt: a => { V3.tilt = Math.max(-1.45, Math.min(-0.1, V3.tilt - a)); paint3dLot(); },
      zoom: f => { V3.zoom = Math.max(0.5, Math.min(4, V3.zoom * f)); paint3dLot(); },
      reset: () => { V3.yaw = Math.PI / 2; V3.tilt = -0.75; V3.zoom = 1; paint3dLot(); }, fit: () => { V3.tilt = -0.75; V3.zoom = 1; paint3dLot(); }});
  }

