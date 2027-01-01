  // ---------------------------------------------------------------- the picture
  const shown = () => S.actors.filter(a => a.stage && !a.rec.hidden);
  const shownItems = () => S.items.filter(it => it.stage && !it.rec.hidden);
  // (step 4b) what's drawn: the pieces shown and the room, if there is one (never listed, picked or framed)
  const drawnItems = () => [...shownItems(), ...shown().filter(a => a.held?.stage && heldWant(a)).map(a => a.held), ...(S.room?.stage ? [S.room] : [])];   // (0.46: and what Sims hold)
  // (0.33) how hard the drawing works: High (sharp, as before), Balanced (a little softer), Light (plain: no floor
  // shadows, the screen's own pixels); Auto starts at High and steps down if playing can't keep up (frames over about
  // 33 ms), saying so once. Remembered on this PC.
  const QUALITY = [["auto", "Auto"], ["high", "High"], ["balanced", "Balanced"], ["light", "Light"]];
  const Q = {auto: "high", slow: 0, n: 0, told: false};
  const quality = () => { const q = store.get("scQuality", "auto"); return q === "auto" ? Q.auto : q; };
  const pixelCap = () => ({high: 2, balanced: 1.25, light: 1}[quality()] || 2);
  function frameTime(ms) {   // (each played frame's drawing time: Auto steps down after a second of slow frames)
    if (store.get("scQuality", "auto") !== "auto" || Q.auto === "light") return;
    Q.n++; if (ms > 33) Q.slow++;
    if (Q.n < 30) return;
    const step = Q.slow > 20;
    Q.n = Q.slow = 0;
    if (!step) return;
    Q.auto = Q.auto === "high" ? "balanced" : "light";
    if (!Q.told) { Q.told = true; toast("Drawing more simply to keep up. To change this, press ⋯, then Quality."); }
    Q.redo = true;   // (made again once playing stops: doing it now would stop the animation)
  }
  function canvasSize() {
    const box = $("#scStage"), dpr = Math.min(pixelCap(), window.devicePixelRatio || 1);
    const w = Math.max(200, box?.clientWidth || 800), h = Math.max(200, box?.clientHeight || 600);
    return {w, h, px: [Math.round(w * dpr), Math.round(h * dpr)]};
  }
  // each Sim or piece in the view by who it is and which drawing it has (two sofas share a drawing, not a slot)
  let uidN = 0;
  const uid = (o, n = 0) => (o.rec?.guid ? "sim" + o.rec.guid + "@" + (o.rec.age || "") + "#" + n : (o.uid ||= ++uidN)) + ":" + stageId(o.stage);
  // (each copy of the same Sim at the same age its own slot: the second such copy is #1, and so on)
  const uids = list => { const seen = new Map(); return list.map(o => { const k = o.rec?.guid ? o.rec.guid + "@" + (o.rec.age || "") : ""; const n = seen.get(k) || 0; seen.set(k, n + 1); return uid(o, k ? n : 0); }); };   // (a Sim by who they are: Undo keeps their drawing)
  function build() {
    const have = shown(), its = drawnItems(), sz = canvasSize();
    const key = [...have.map(a => stageId(a.stage)), "|", ...its.map(it => stageId(it.stage)), "|", sz.w, sz.h, sz.px[0]].join(",");   // (0.33: a new sharpness is a new picture)
    if (S.view && key === S.viewKey) return false;
    if (S.veDrawing) return false;   // (1.07: a clip for the video editor is being drawn into a second view: made afterwards)
    stopPlay();
    // (step 4) the same picture size: only the Sims and pieces that came, went or changed drawing are added or taken
    // away; the rest stay as they are (no reload, no flicker)
    const want = [...have, ...its];
    if (S.view && S.viewSize === sz.w + "x" + sz.h + "@" + sz.px[0] && want.length && S.view.addStage) {   // (0.33: a new sharpness: made again)
      const ids = uids(want);
      S.viewSlots.forEach((id, k) => { if (id && !ids.includes(id)) { S.view.dropStage(k); S.viewSlots[k] = null; } });
      S.actors.forEach(a => { a.slot = undefined; }); S.items.forEach(it => { it.slot = undefined; });
      for (const [w, o] of want.entries()) {
        const id = ids[w];
        let k = S.viewSlots.indexOf(id);
        if (k < 0) { k = S.view.addStage(o.stage, o.rec.place); S.viewSlots[k] = id; }
        S.view.places[k] = o.rec.place; o.slot = k;
      }
      S.viewKey = key;
      have.forEach(a => { posed(a); express(a); });
      return true;
    }
    if (S.view) { S.view.close(); S.view = null; }
    const old = $("#scCv"), cv = old.cloneNode(false);   // (a closed view's canvas can't be drawn on again)
    const hadKeys = document.activeElement === old;
    old.replaceWith(cv);
    if (hadKeys) cv.focus({preventScroll: true});   // (8.37: the keyboard stays on the picture, so its keys go on working)
    cv.style.width = sz.w + "px"; cv.style.height = sz.h + "px";
    S.viewKey = key;
    S.actors.forEach(a => { a.slot = undefined; }); S.items.forEach(it => { it.slot = undefined; });
    wireCanvas(cv);
    cv.style.background = f3dBackdropCss(backdropStops());
    if (!have.length && !its.length) { fxLive(); return true; }
    if (!S3View.able()) { S.err = Studio.no3d(); return true; }
    const places = [...have.map(a => a.rec.place), ...its.map(it => it.rec.place)];
    S.view = S3View(cv, [...have.map(a => a.stage), ...its.map(it => it.stage)], {backdrop: backdropOf, size: sz.px, places, shadows: () => !S.scene.noshadows && quality() !== "light", ghost: ghostAt, lot: lotView, gaps: hiddenTubs, wide: () => !!lotInfo()});
    if (S.view) lensDraw(S.view, fxLive);   // (step 8: effects and captions follow every picture; 0.72: Create-a-Sim's closer camera while its view is on)
    if (S.view) heldFollow(S.view, k => { const a = S.actors.find(x => x.slot === k); return a?.held && heldWant(a) ? a.held.slot : undefined; }, it => it.slot);
    S.viewSize = sz.w + "x" + sz.h + "@" + sz.px[0]; S.viewSlots = uids([...have, ...its]);
    if (!S.view) { S.err = Studio.no3d(); return true; }
    have.forEach((a, k) => { a.slot = k; });
    its.forEach((it, k) => { it.slot = have.length + k; });
    S.view.onRestore = () => draw();   // after a graphics card reset (7.80)
    S.view.onDead = () => { if (S.open) { S.viewKey = ""; S.viewSize = ""; render(); } };   // taken away for good (7.81): made again
    S.view.onStageReady = () => draw();   // (a Sim or piece added since: its textures are on)
    have.forEach(a => { posed(a); express(a); });
    return true;
  }
  // the scene's lens on a view's drawing: Create-a-Sim's closer camera while its view is on, and the camera following
  // a Sim; then after() (Scene's own view: its effects and captions). (1.07: also the video editor's second view.)
  function lensDraw(view, after) {
    const raw = view.draw;
    view.draw = function (...x) { this.lens?.(casOn()?.d); if (casOn() && this.frame?.s) x[2] = 1 / (Math.tan(CAS_WIDE / 2 * deg) * this.frame.s); if (camFollow()) x = [x[0], x[1], x[2], cam().lift, cam().pan]; raw.apply(this, x); after?.(); };
    return view;
  }
  // (step 3) joints kept within a body's range unless the scene allows more
  const limit = a => { if (!S.scene.free && !isPet(a) && a.sk && a.start0) M.clampPose(a.sk, a.start0); };   // (ours are for people: none for pets)
  // (G12) where a Sim looks: the camera, or another Sim's face; the neck takes 40% of the turn, the head the rest,
  // within the joint limits (ours: the game's own look-at, cIKStrategyLookAt, isn't traced yet)
  function lookTarget(a) {
    const r = a.rec, f = S.view?.frame, c = S.playCam || cam();   // (as it plays with camera points: where the camera is then)
    if (!r.look || !f) return null;
    // the camera as this draw will place it (view.camera is the last draw's)
    const k = {cx: f.cx, cz: f.cz + c.lift, px: c.pan[0], py: c.pan[1], yaw: c.yaw, tilt: -c.pitch * deg, dist: S.view.camera?.dist || 3.3868};
    if (r.look === "camera") {
      const ct = Math.cos(k.tilt), st = Math.sin(k.tilt), D = k.dist;
      return [k.cx + k.px + D * ct * Math.sin(k.yaw), k.py + D * ct * Math.cos(k.yaw), k.cz - D * st];
    }
    if (isPoint(r.look)) return lookPoint(a);   // (E9: a piece, a thing on the lot, what they're holding)
    const j = S.scene.sims.findIndex(x => x.guid === r.look), b = j >= 0 && act(j);
    const bs = b && (b.shown?.sk || b.sk), hi = bs?.at.head, h = b && bs && hi !== undefined && b.slot !== undefined ? S.view.placed(M.world(bs)[hi].t, b.slot) : null;   // (where their head is shown now: playing, it moves)
    return h ? [h[0], h[1], h[2] + 0.07] : null;
  }
  function looking(a) {
    const target = lookTarget(a), sk = a.sk;
    const neck = sk.at.neck !== undefined ? "neck" : "neck1";   // (a pet's top neck bone)
    if (!target || sk.at.head === undefined || sk.at[neck] === undefined) return sk;
    const out = M.copySk(sk), pl = a.rec.place, c = Math.cos(-(pl.turn || 0)), sn = Math.sin(-(pl.turn || 0));
    const rel = [target[0] - pl.x, target[1] - pl.y, target[2]], tgt = [c * rel[0] - sn * rel[1], sn * rel[0] + c * rel[1], rel[2]];
    const W0 = M.world(a.start0), h0 = W0[out.at.head].q;
    for (const [bone, share] of [[neck, 0.4], ["head", 1]]) {
      // where the face points: straight ahead (+y) in the body pose's start, turned as the head has turned since
      const W = M.world(out), H = W[out.at.head].t, el = out.at.l_eye_grip, er = out.at.r_eye_grip;
      const eyes = el !== undefined && er !== undefined ? W[el].t.map((v, k2) => (v + W[er].t[k2]) / 2) : H;
      const f = M.unit(M.qrot(M.qmul(W[out.at.head].q, M.conj(h0)), [0, 1, 0])), d = M.unit(M.sub(tgt, eyes)), axis = M.cross(f, d), sinA = M.len(axis);
      if (sinA < 1e-5) continue;
      const ang = Math.atan2(sinA, M.dot(f, d)) * share;
      M.turnWorld(out, out.at[bone], M.unit(axis), Math.min(ang, 85 * deg));
    }
    if (!S.scene.free && !isPet(a) && a.start0) M.clampPose(out, a.start0);
    return out;
  }
  // (0.30) the eyes, where the head didn't get there: the way to what they look at, against where the face points,
  // as a look across (to the Sim's left) and up, each -1 to 1 (30 degrees across, 20 up or down, as far as eyes turn
  // before the head has to). Their eyes move as the game's do: s3view's gaze slides the eye texture.
  function eyesAt(a, sk) {
    const target = lookTarget(a);
    if (!target || sk.at.head === undefined || !a.start0) return [0, 0];
    const pl = a.rec.place, c = Math.cos(-(pl.turn || 0)), sn = Math.sin(-(pl.turn || 0));
    const rel = [target[0] - pl.x, target[1] - pl.y, target[2]], tgt = [c * rel[0] - sn * rel[1], sn * rel[0] + c * rel[1], rel[2]];
    const W = M.world(sk), h0 = M.world(a.start0)[sk.at.head].q, el = sk.at.l_eye_grip, er = sk.at.r_eye_grip;
    const eyes = el !== undefined && er !== undefined ? W[el].t.map((v, k) => (v + W[er].t[k]) / 2) : W[sk.at.head].t;
    const d = M.qrot(M.conj(M.qmul(W[sk.at.head].q, M.conj(h0))), M.unit(M.sub(tgt, eyes)));   // (in the face's own terms: +y ahead, -x its left, +z up)
    return [Math.max(-1, Math.min(1, Math.atan2(-d[0], d[1]) / (30 * deg))), Math.max(-1, Math.min(1, Math.atan2(d[2], Math.hypot(d[0], d[1])) / (20 * deg)))];
  }
  const posed = a => {
    if (!S.view || !a.sk || a.slot === undefined) return;
    const sk = a.rec.look ? looking(a) : a.sk;
    S.view.poseActor(a.slot, M.bonesOf(sk, M.world(sk)));
    S.view.gaze?.(a.slot, ...(a.rec.look && !isPet(a) ? eyesAt(a, sk) : [0, 0]));
  };
  // (0.94) a posed pet's expressions: each kind's own (studio_server.PET_EXPRESSIONS: the faces of the game's pet
  // idles, on that kind's face shapes), asked for once
  const petFaces = a => (isPet(a) && S.petFaces?.[petLetter(a)]) || [];
  function loadPetFaces() {
    if (S.petFacesAsked) return;
    S.petFacesAsked = true;
    api("/api/studio/petfaces.json").then(r => { S.petFaces = r?.kinds || {}; }, () => { S.petFacesAsked = false; })
      .finally(() => { if (S.open) { S.actors.forEach(express); sideAndTop(); draw(); } });
  }
  // (2383) a Sim posed asleep has their eyes shut, as the game's own sleeping loops do (both lids at 1), unless they've an expression of
  // their own or a movement of their own is on them
  const ASLEEP = /^(o-sleepback|u-sleepside|u-nap|u-doze|u-cribsleep|b-sleep|c-bedspoon.*)$/;
  const asleep = a => !isPet(a) && !a.rec.motion && (a.sk?.shut || ASLEEP.test(a.rec.stance || "")) ? {l_eye: 1, r_eye: 1} : null;
  // the expression with the face sliders added on top
  const faceWeights = a => {
    const base = isPet(a) ? petFaces(a).find(x => x[0] === a.rec.expr)?.[2] || null : (S.expressions || {})[a.rec.expr] || asleep(a), extra = a.rec.face || {};
    if (!Object.keys(extra).length) return base;
    const w = {...(base || {})};
    for (const [k, v] of Object.entries(extra)) w[k] = (w[k] || 0) + v;
    return w;
  };
  const express = a => { if (S.view && a.slot !== undefined) S.view.express(faceWeights(a), a.slot); };
  // ---- (phase 3.3) the Live link in Scene: the game's light state, sky and weather while it plays on a lot
  const GAME_SKY_ON = ["sky", "garden", "sunset", "night"];
  const WEATHER = [["", "None"], ["game", "As in the game"], ["rain:1", "Light rain"], ["rain:2", "Heavy rain"], ["rain:3", "Torrential rain"],
                   ["snow:1", "Light snow"], ["snow:2", "Heavy snow"], ["lying:2", "Snow on the ground"]];
  const GS = {from: "day", to: "day", at: 0, seen: null};   // (the state faded from and to, since when; the last the game showed)
  const GSK = {from: "day", to: "day", at: 0, seen: null};  // (the same for the sky picture, which has its own rule: r71)
  // the light state the game is using (E3's chooser), from a Live link reading; null without one
  const gameStateOf = lv => {
    const h = lv?.clock?.hour;
    if (typeof h !== "number") return null;
    if (h < 7 || h > 18) return "night";
    const w = lv.weather || {};
    return w.cloudy ? "Overcast" : ({Spring: "Spring", Autumn: "Autumn", Winter: "Winter"}[w.season] || "day");
  };
  // (research r71, exact) the sky picture the game shows: it follows what's falling, not the cloudy flag, which only
  // dims the light. Rain or hail: the overcast sky; snow: the snowy grey one (ours: overcast too); nothing falling: the
  // season's day sky, even on a cloudy day
  const skyStateOf = lv => {
    const st = gameStateOf(lv);
    if (!st || st === "night") return st;
    const w = lv.weather || {};
    if (w.precip) return "Overcast";
    return st === "Overcast" ? ({Spring: "Spring", Autumn: "Autumn", Winter: "Winter"}[w.season] || "day") : st;
  };
  const followLive = () => { const lv = liveReading(); return lv && lv.hood === S.scene.hood ? lv : null; };
  const fader = (G, stateOf) => () => {   // [from, to, share of the way] (a change seen while open fades over 100 s; the first is at once)
    const lv = (S.scene.light === "game" || S.scene.weather === "game") ? followLive() : null, st = stateOf(lv), now = performance.now() / 1000;
    if (st) G.seen = st;
    const want = st || G.seen || "day";
    if (!G.at) { G.from = G.to = want; G.at = now; }
    else if (want !== G.to) { G.from = Math.min(1, (now - G.at) / GAME_FADE) >= 0.5 ? G.to : G.from; G.to = want; G.at = now; }
    return [G.from, G.to, Math.min(1, (now - G.at) / GAME_FADE)];
  };
  const gameFade = fader(GS, gameStateOf), skyFade = fader(GSK, skyStateOf);
  const mixN = (a, b, w) => a.map((v, i) => v * (1 - w) + b[i] * w);
  const gameLightsOf = st => {   // the state as Scene's lights, in the scene's frame (a lot's is turned half round)
    const g = GAME_STATES[st] || GAME_STATES.day, k = GAME_LIGHT_SCALE, fit = GAME_FIT[st] || GAME_FIT.day;
    const out = g.lights.map(([d, c, n]) => [[-d[0], -d[1], d[2]], c.map((x, i) => x * n * k * fit[i])]);
    while (out.length < 5) out.push([[0, 0, 1], [0, 0, 0]]);
    out.push([[0, 0, 1], g.sky[0].map((x, i) => x * g.sky[1] * k * fit[i])]);
    return out;
  };
  const gameLights = () => {
    const [a, b, w] = gameFade(), A = gameLightsOf(a), B = gameLightsOf(b);
    return w >= 1 ? B : A.map((l, i) => [mixN(l[0], B[i][0], w), mixN(l[1], B[i][1], w)]);
  };
  const hexMix = (x, y, w) => "#" + [1, 3, 5].map(i => Math.round(parseInt(x.substr(i, 2), 16) * (1 - w) + parseInt(y.substr(i, 2), 16) * w).toString(16).padStart(2, "0")).join("");
  const gameSky = () => {
    const [a, b, w] = skyFade(), ground = weatherNow().ground;
    const of = st => { const c = [...(GAME_SKY[st] || GAME_SKY.day)]; if (ground) { const sn = SNOW_GROUND[st === "night" ? "night" : "day"]; c[2] = sn[0]; c[3] = sn[1]; } return c; };
    const A = of(a), B = of(b), c = A.map((x, i) => hexMix(x, B[i], w));
    return [[0, c[0]], [0.62, c[1]], [0.62, c[2]], [1, c[3]]];
  };
  // the weather drawn: {fall: "rain", "snow", "hail" or null, amount 1-3, ground 0-2, share}; with "As in the game",
  // the Live link's (bridge 20 for snow lying), else nothing while the game isn't on a lot
  const weatherNow = () => {
    const v = S.scene.weather || "", share = quality() === "light" ? 0.5 : 1;
    if (v === "game") {
      const w = followLive()?.weather || {};
      return {fall: w.precip || null, amount: {light: 1, heavy: 2, torrential: 3}[w.intensity] || (w.precip ? 1 : 0), ground: w.ground || 0, share};
    }
    const [kind, n] = v.split(":"), amount = +n || 0;
    if (kind === "lying") return {fall: null, amount: 0, ground: amount, share};
    return {fall: kind === "rain" || kind === "snow" ? kind : null, amount, ground: kind === "snow" ? amount : 0, share};
  };
  // the lights and weather onto a view (Scene's own, the second view for pictures and videos, the music video's)
  // what the game is doing, under the Light and Weather menus when either follows it
  const gameLine = () => {
    const lv = followLive(), follow = S.scene.light === "game" || S.scene.weather === "game";
    if (!lv) return follow ? `<p class="hint">The game isn't on a lot in this neighbourhood, so Scene uses ${GS.seen ? "the light it last showed" : "the game's day light"} and no weather.</p>` : "";
    const fam = S.scene.hood === current ? (data?.families || []).find(f => f.id === lv.household?.id) : null, have = new Set(S.scene.sims.map(r => r.guid));
    const missing = (fam?.members || []).some(g => !have.has(g) && sceneAble(whoOf(g)) && !whoOf(g)?.dead);
    const bring = missing ? `<div class="sc-tools"><button type="button" class="btn small" id="scBringPlayed" title="The household the game is playing, on its lot">Bring in the ${esc(fam.name || lv.household.name || "played")} household</button></div>` : "";
    if (!follow) return bring;
    const w = lv.weather || {}, c = lv.clock || {}, st = gameStateOf(lv);
    const bits = [lv.household?.name ? `${lv.household.name} household` : "", c.text || "", w.season ? w.season.toLowerCase() : "",
                  w.precip ? `${w.intensity || "light"} ${w.precip}` : "", w.ground ? (w.ground > 1 ? "deep snow on the ground" : "snow on the ground") : ""].filter(Boolean);
    return `<p class="hint">The game: ${esc(bits.join(", "))}. Light: ${{day: "day", Spring: "spring day", Autumn: "autumn day", Winter: "winter day", Overcast: "overcast", night: "night"}[st] || "day"}.</p>` + bring;
  };
  // (phase 3.3) the household the game is playing in this neighbourhood, from the Live link: {name, guids, selected,
  // lot, lotName}, or null
  async function playedHousehold() {
    let lv = null, d = null;
    try { lv = (await api("/api/live"))?.live; } catch {}
    if (!lv || lv.hood !== S.scene?.hood || !lv.household?.id) return null;
    try { d = await hoodData(S.scene.hood); } catch {}
    const fam = (d?.families || []).find(f => f.id === lv.household.id), byGuid = new Map((d?.sims || []).map(x => [x.guid, x]));
    const guids = (fam?.members || []).filter(g => sceneAble(byGuid.get(g)) && !byGuid.get(g).dead);
    return guids.length ? {name: fam.name || lv.household.name || "", guids, selected: lv.selected || null, lot: lv.lot_id || null, lotName: lv.lot || ""} : null;
  }
  // brought into the scene: on their lot (when the scene has no lot or room yet), with the Sim selected in the game chosen
  async function bringPlayed(hh) {
    hh = hh || await playedHousehold();
    if (!S.open) return;
    if (!hh) return toast("The game isn't playing a household in this neighbourhood.");
    if (hh.lot && !S.scene.lot && !S.scene.room) await useLot({id: hh.lot, name: hh.lotName.slice(0, 120), where: "front", turn: 0, things: true});
    const have = new Set(S.scene.sims.map(r => r.guid)), add = hh.guids.filter(g => !have.has(g));
    if (add.length) await addSims(add, S.scene.hood);
    const i = S.scene.sims.findIndex(r => r.guid === hh.selected);
    if (i >= 0 && S.open) selectNew(["s" + i]);
    sideAndTop();
  }
  // (8.47) a lot's lamps light what's round them at sunset and night: the 12 nearest the Sims (or the scene's middle)
  const LAMP_REACH = 3.8, LAMP_COLOUR = {sunset: [0.28, 0.23, 0.15], night: [0.48, 0.39, 0.26]};   // (metres, and how bright: set by eye)
  function lampsNow() {
    const at = litNow() && S.scene.lot?.things && S.room?.stage?.lamps, look = LAMP_COLOUR[S.scene.light === "sunset" ? "sunset" : "night"];
    if (!at) return [[], look];
    const t = S.room.rec.place.turn || 0, c = Math.cos(t), s = Math.sin(t), who = shown().map(a => a.rec.place).filter(Boolean);
    const mx = who.reduce((n, p) => n + (p.x || 0), 0) / (who.length || 1), my = who.reduce((n, p) => n + (p.y || 0), 0) / (who.length || 1);
    const list = at.map(([x, y, z]) => [c * x - s * y, s * x + c * y, z, LAMP_REACH]);
    return [list.sort((p, q) => Math.hypot(p[0] - mx, p[1] - my, 2 * p[2] - 3) - Math.hypot(q[0] - mx, q[1] - my, 2 * q[2] - 3)).slice(0, 12), look];   // (its own storey first)
  }
  const lightUp = v => { v.setLamps?.(...lampsNow()); v.setLights?.(lights(), S.scene.light === "game"); v.setWeather?.(weatherNow()); };
  // while something falls, or the game is followed, Scene keeps drawing: falling things at up to 30 frames a second
  // (Auto quality steps down if that's slow), the game's light and sky every 3 seconds
  const WX = {raf: 0, last: 0};
  function weatherLoop() {
    if (WX.raf) return;
    const tick = now => {
      WX.raf = 0;
      if (!S.open || !S.view) return;
      const falling = !!weatherNow().fall, follow = S.scene.light === "game" || S.scene.weather === "game";
      if (!falling && !follow) return;
      if (!S.playing && now - WX.last >= (falling ? 33 : 3000)) {
        WX.last = now;
        const gl = document.getElementById("scGameLine");   // (the line under Weather kept up with the game)
        if (gl) { const h = gameLine(); if (h !== WX.line) { WX.line = h; if (gl.innerHTML !== h) gl.innerHTML = h; } }
        if (S.scene.lot?.things && S.scene.light === "game") { const lit = litNow(); if (WX.lit !== undefined && lit !== WX.lit) loadRoom().then(draw); WX.lit = lit; }
        const t0 = performance.now();
        draw();
        if (falling) frameTime(performance.now() - t0);
      }
      if (!WX.raf) WX.raf = requestAnimationFrame(tick);   // (2368: draw() may have asked for the next one: twice, and they doubled every frame)
    };
    WX.raf = requestAnimationFrame(tick);
  }
  const lights = () => {
    if (S.scene.light === "game") return gameLights();   // (phase 3.3: fixed in the scene, as the game's are)
    if (S.scene.light === "copied" && S.scene.lighttrack) {   // (0.32: copied from a video or photo, as it is at this moment)
      const T = S.scene.lighttrack, n = T.v.length / 9, f = Math.max(0, Math.min(n - 1, Math.round(((S.playCam ? S.time : S.time) - T.at) * T.fps))), v = T.v.slice(f * 9, f * 9 + 9);
      return [[v.slice(0, 3), v.slice(3, 6)], [[0, 0, 1], v.slice(6, 9)], [[-v[0], 0.4, 0.3], v.slice(6, 9).map(c => c * 0.6)]];
    }
    return (LIGHTS.find(l => l[0] === (S.scene.light || "")) || LIGHTS[0])[2] || null;
  };
  function draw() {
    if (!S.view) { place(); return; }
    const c = cam();
    lightUp(S.view);
    for (const a of S.actors) if (a.rec.look && !a.shown) posed(a);   // (they follow the camera, or the Sim they look at, as either moves)
    S.view.draw(c.yaw, -c.pitch * deg, c.zoom, c.lift, c.pan);
    place();
    wayOver();   // (1203)
    lotLifeStart();   // (1.05: a lot's fans and doors)
    weatherLoop();   // (phase 3.3: rain, snow and the game's light kept moving)
    waterLoop();   // (a hot tub's water, while someone's in it)
  }
  const worldOf = (a, bone) => { const i = a.sk?.at[bone]; return i === undefined || a.slot === undefined ? null : S.view.placed(M.world(a.sk)[i].t, a.slot); };
  const projectOf = (a, p) => S.view && a.slot !== undefined ? S.view.project(p, a.slot) : null;
  function simAt(px, py) {
    let best = -1, bd = 90;
    S.actors.forEach((a, i) => {
      const b = a.sk?.at.pelvis ?? a.sk?.at.root_trans;
      if (b === undefined || a.slot === undefined) return;
      const p = projectOf(a, M.world(a.sk)[b].t); if (!p) return;
      const d = Math.hypot(p.x - px, p.y - py); if (d < bd) { bd = d; best = i; }
    });
    return best;
  }
  function itemAt(px, py) {
    let best = -1, bd = 80;
    S.items.forEach((it, k) => {
      const q = it.slot !== undefined && S.view?.project([0, 0, 0.4], it.slot);
      if (q) { const d = Math.hypot(q.x - px, q.y - py); if (d < bd) { bd = d; best = k; } }
    });
    return best;
  }

  // ---- the camera
  // (B) Create-a-Sim's camera, kept with the scene: {age, d} (d its distance), or null
  const casAge = a => { const g = a?.rec.age || a?.sim?.age || ""; return /^(Young Adult|Elder)$/.test(g) || !g ? "Adult" : g; };
  const casOk = v => v && CAS_CAMERA[v.age] && Number.isFinite(v.d) ? {age: v.age, d: Math.max(CAS_CAMERA[v.age].d[1], Math.min(CAS_CAMERA[v.age].d[2], v.d))} : null;
  const casOn = () => S.scene?.camera?.cas || null;
  // (1.06 review) the camera as the usual lens draws it, for camera points and music videos (which use the usual
  // lens): Create-a-Sim's nearer camera given the zoom that draws what it looks at the same size, and the usual
  // distance (dist); otherwise the camera as it is, with the view's own distance
  const camUsual = (view = S.view) => {
    const c = cam(), g = casOn(), usual = view?.usual || 3.3868;
    if (!g || !view?.frame?.s) return {...c, pan: [...c.pan], dist: g ? usual : view?.camera?.dist || usual};
    return {...c, pan: [...c.pan], cas: null, zoom: usual / (Math.tan(CAS_WIDE / 2 * deg) * g.d * view.frame.s), dist: usual};
  };
  const viewTo = (y = cam().yaw, p = cam().pitch) => { cam().yaw = f3dWrap(y); cam().pitch = Math.max(-10, Math.min(85, p)); };
  const lookAt = w => { const b = S.view?.camera?.base; if (!b) return; cam().pan = [w[0] - b[0], w[1]]; cam().lift = w[2] - b[1]; };
  const zoomBy = (f, px, py) => {
    if (casOn()) {   // (B: R10) Create-a-Sim's camera comes nearer or goes back along its own line, between the game's limits
      const c = cam(), g = CAS_CAMERA[c.cas.age], d = Math.max(g.d[1], Math.min(g.d[2], c.cas.d / f));
      c.lift += g.drop * (d - c.cas.d); c.cas = {...c.cas, d};
      return;
    }
    const c = cam(), z = Math.max(lotInfo() ? ZOOM_LOT : ZOOM[0], Math.min(ZOOM[1], c.zoom * f)), cv = $("#scCv");   // (13d: further out over a lot, the camera stepping back)
    if (S.view?.camera && cv && px !== undefined) {
      const v = S.view.unproject(px - cv.clientWidth / 2, py - cv.clientHeight / 2, S.view.camera.dist, -1), k = 1 - c.zoom / z;
      c.pan = [c.pan[0] + v[0] * k, c.pan[1] + v[1] * k]; c.lift += v[2] * k;
    }
    c.zoom = z;
  };
  const panBy = (dx, dy) => {
    if (!S.view?.camera) return;
    const v = S.view.unproject(dx, dy, S.view.camera.dist, -1), c = cam();
    c.pan = [c.pan[0] - v[0], c.pan[1] - v[1]]; c.lift -= v[2];
  };
  // (13d) Follow: the camera stays on one Sim as they move (turning and zooming still work); not kept with the scene
  const camFollow = () => {
    const a = S.follow && S.actors.find(x => x.rec === S.follow);
    if (!a) { S.follow = null; return false; }
    const w = a.slot !== undefined && S.view?.camera && S.view.centre?.(a.slot);
    if (!w) return false;
    lookAt(w);
    return true;
  };
  const resetView = () => Object.assign(cam(), {yaw: 0, pitch: 0, zoom: 1, lift: 0, pan: [0, 0], cas: null});
  function fit() {   // everyone (shown) in the middle, the picture zoomed out until they all fit
    cam().cas = null;
    const pts = [];
    for (const a of shown()) for (const b of ["head", "l_foot", "r_foot", "l_hand", "r_hand"]) { const w = worldOf(a, b); if (w) pts.push(sinkOf(a.rec) ? [w[0], w[1], Math.max(w[2], (a.rec.place.z || 0) - sinkOf(a.rec))] : w); }   // (1982: from the floor up for one in a sunken hot tub, or the camera went under it)
    for (const it of shownItems()) if (it.slot !== undefined) { const h = it.stage.holes?.[0]; pts.push(...(h ? [[h[4], h[5], 0], [h[6], h[7], 0]] : [[0, 0, 0.4]]).map(p => S.view.placed(p, it.slot))); }
    if (!pts.length || !S.view) return resetView();
    const lo = [0, 1, 2].map(k => Math.min(...pts.map(p => p[k]))), hi = [0, 1, 2].map(k => Math.max(...pts.map(p => p[k])));
    const span = Math.max(hi[0] - lo[0], hi[1] - lo[1], (hi[2] - lo[2]) * 1.1, 0.5);
    // (a little room round them; 0.95: by the frame's own height where that's under a grown Sim's, as for a scene of
    // a baby lying down, which was framed 20 cm tall and then zoomed three times closer)
    const f = S.view.frame, asp = S.view.camera?.asp, high = f?.s && asp ? 1.4 * (f.dist || 3.3868) / (f.s * asp) : 1.8;
    cam().zoom = Math.max(ZOOM[0], Math.min(ZOOM[1], 1.55 / span * Math.min(1, high / 1.8)));
    draw();
    lookAt([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2]);
    if (shown().some(a => sinkOf(a.rec)) && cam().pitch < 25) viewTo(cam().yaw, 25);   // (1982: over the rim)
    if (cam().pitch > 60) viewTo(cam().yaw, 0);   // (1204: Fit after Top went on looking straight down)
    clearWay(shown(), [30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180], true);
  }
  function viewOf(key, down = 0) {   // (down: Front from this many degrees above)
    cam().cas = null;
    if (key === "fit") return fit();
    const i = selSims()[0] ?? 0, a = act(i), t = simRec(i)?.place.turn || 0, hip = a && worldOf(a, "pelvis");
    if (key === "front") { viewTo(-t, down); cam().zoom = 1; }
    else if (key === "side") { viewTo(-t - Math.PI / 2, 0); cam().zoom = 1; }
    else if (key === "top") { viewTo(cam().yaw, 85); cam().zoom = 1; }
    else if (key === "cas") {   // (0.72; B: R10) at the camera's height and angle, its lens 54 degrees wide, opening where the game's does
      const age = casAge(a), g = CAS_CAMERA[age];
      const head = a && worldOf(a, "head");
      if (g && head && S.view?.lens) {
        cam().cas = {age, d: g.d[0]}; viewTo(-t - g.side * deg, 0);
        lookAt([head[0], head[1], head[2] + g.above]);
        return;
      }
      key = "close";
    }
    if (key === "portrait") {   // (B, R9 and H2) the game's portrait camera: 3.39 m in front (Scene's own lens), 8.5 degrees
      // across the picture's shorter side, level with the middle of the face and 5 mm above it. The face's middle is
      // found from the head joint as Scene places it, 4.4 cm in front and 6.0 cm up on an adult's bind pose (a teen's or
      // a stooped elder's face mesh isn't where the skeleton draws it). The game most often poses portraits in Photo
      // pose 6 (15 of 36 saved portraits; each other pose 0 to 7), so the camera is aimed before any pose's head turn.
      const W = a?.sk && M.world(a.sk), h = W && a.sk.at.head !== undefined ? W[a.sk.at.head].t : null, v = S.view, cv = v?.gl?.canvas;
      if (h && v?.frame?.s && cv) {
        viewTo(-t, 0);
        cam().zoom = Math.max(ZOOM[0], Math.min(ZOOM[1], Math.min(cv.width, cv.height) / (Math.tan(4.25 * deg) * cv.width) / v.frame.s));
        lookAt(v.placed([h[0], h[1] + 0.044, h[2] + 0.065], a.slot));
        return;
      }
      key = "close";
    }
    if (key === "close") {
      viewTo(-t, 0); cam().zoom = 6;
      // (0.94) a pet's: halfway between its jaw and the top of its head (pets differ: a cat's head joint is near its ears)
      const head = a && worldOf(a, "head"), w = isPet(a) && a.sk && M.world(a.sk), at = a?.sk?.at || {};
      const up = w && at.jaw !== undefined && at.headtarget_surface !== undefined
        ? (w[at.jaw].t[2] + w[at.headtarget_surface].t[2]) / 2 - w[at.head].t[2] : 0.07;
      if (head) { lookAt([head[0], head[1], head[2] + up]); return; }
    }
    if (hip && S.view) lookAt([hip[0], hip[1], (S.view.range[0] + S.view.range[1]) / 2]);
    if (!hip) return;
    const by = [a, ...shown().filter(o => { const w = o !== a && worldOf(o, "pelvis"); return w && Math.hypot(w[0] - hip[0], w[1] - hip[1]) < 2; })];   // (1180: and those beside them)
    if (key === "front") clearWay(by, [15, -15, 30, -30, 45, -45, 60, -60]);   // (1115: still their front)
    if (key === "side") clearWay(by, [15, -15, 30, -30, 180, 165, -165, 150, -150]);   // (1147: or their other side)
    if (key === "top") clearWay([a], []);   // (1174: a floor above, or the roof, is all it showed)
  }

