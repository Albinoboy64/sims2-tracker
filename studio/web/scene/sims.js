  // ---------------------------------------------------------------- state
  const S = {
    open: false, scene: null, id: "", saved: "", actors: [], items: [], sel: [], tool: "move", menu: "", rtab: store.get("scTab", "pose"),
    view: null, viewKey: "", stageN: 0, ids: new WeakMap(), done: [], undone: [], dirty: false, lastAuto: "",
    playing: null, err: "", busy: "", sheet: "", returnTo: null, expressions: null, timer: 0, closedAt: 0,
    anim: false, time: 0, moveTab: "dances", moveFind: "",
  };
  const blank = () => ({v: 1, name: "", hood: current, sims: [], items: [], camera: {yaw: 0, pitch: 0, zoom: 1, lift: 0, pan: [0, 0]},
                        backdrop: store.get("f3dBackdrop", "dark"), pair: "", couple: "", guide: "", grid: false, points: "main"});
  const cam = () => S.scene.camera;
  const simRec = i => S.scene.sims[i], act = i => S.actors[i];
  const stageId = st => { if (!S.ids.has(st)) S.ids.set(st, ++S.stageN); return S.ids.get(st); };
  const selSims = () => S.sel.filter(r => r[0] === "s").map(r => +r.slice(1)).filter(i => S.actors[i]);
  const selItems = () => S.sel.filter(r => r[0] === "i").map(r => +r.slice(1)).filter(i => S.items[i]);
  const backdropStops = () => {
    const booth = S.scene.backdrop === "photobooth" && (S.extras || []).find(x => x.key === "photobooth");
    if (booth) return [[0, booth.colour], [1, booth.colour]];   // (the game's own photo booth backdrop colour)
    if (S.scene.light === "game" && (S.scene.lot || GAME_SKY_ON.includes(S.scene.backdrop))) return gameSky();   // (phase 3.3)
    return (F3D_BACKDROPS.find(b => b[0] === S.scene.backdrop) || F3D_BACKDROPS[0])[2];
  };
  // What Scene's own drawing (S3View) paints behind everyone: a gradient, or a picture ("pic:<id>", the player's own,
  // kept in the data folder; "lot:<id>", that lot's picture from the map). A picture still loading: the dark grey.
  const pictures = new Map();   // "<hood>|<key>": ImageBitmap, or "loading" / "failed"
  const picKey = key => `${S.scene.hood}|${key}`;
  const pictureUrl = key => key.startsWith("pic:") ? `/api/studio/picture?id=${encodeURIComponent(key.slice(4))}`
    : `/api/hood/${encodeURIComponent(S.scene.hood)}/lot/${encodeURIComponent(key.slice(4))}.jpg`;
  const isPicture = key => /^(pic|lot):/.test(key || "");
  function loadPicture(key) {
    const pk = picKey(key);
    if (pictures.has(pk)) return;
    pictures.set(pk, "loading");
    for (const [k, v] of pictures) if (k !== pk && typeof v === "object" && k !== picKey(S.scene.backdrop) && pictures.size > 4) { v.close(); pictures.delete(k); }   // (at most a few kept)
    fetch(pictureUrl(key)).then(r => { if (!r.ok) throw new Error(); return r.blob(); }).then(createImageBitmap)
      .then(img => { pictures.set(pk, img); if (S.open && picKey(S.scene.backdrop) === pk) draw(); })
      .catch(() => { pictures.set(pk, "failed"); if (S.open && picKey(S.scene.backdrop) === pk) { S.err = "Couldn't show that picture behind the scene: the tracker couldn't load it. Try again, or choose another background."; sideAndTop(); } });
  }
  const retryPictures = () => { for (const [k, v] of pictures) if (v === "failed") pictures.delete(k); };
  const backdropOf = () => {
    const k = S.scene.backdrop;
    if (isPicture(k)) { loadPicture(k); const img = pictures.get(picKey(k)); if (img && typeof img === "object") return {image: img}; return F3D_BACKDROPS[0][2]; }
    return backdropStops();
  };
  const who = i => S.actors[i]?.sim?.first || simRec(i)?.name?.split(" ")[0] || "This Sim";
  // (round 2 review) the same inside a sentence: "their child" or "this Sim" for one without a name yet
  const whoIn = i => S.actors[i]?.sim?.first || simRec(i)?.name?.split(" ")[0] || (simRec(i)?.kid ? "their child" : "this Sim");

  // ---------------------------------------------------------------- Undo and Redo: only what changed
  // A part is "s<n>" (one Sim: its settings and pose), "items" (the furniture), "sims" (who is in the scene, with
  // everything about them), or "bg" (background and point set). take() copies a part, put() puts a copy back.
  const take = part => {
    if (part === "items") return S.scene.items.map(it => ({...it, place: {...it.place}}));
    if (part === "bg") return {backdrop: S.scene.backdrop, couple: S.scene.couple, pair: S.scene.pair, light: S.scene.light || "", weather: S.scene.weather || "", lighttrack: S.scene.lighttrack || null, music: S.scene.music || null, refvideo: S.scene.refvideo || null, free: !!S.scene.free, noshadows: !!S.scene.noshadows, room: S.scene.room ? {...S.scene.room} : null, lot: S.scene.lot ? {...S.scene.lot} : null,
      timeline: {...tl()}, fx: {...fxOf()}, captions: capsOf().map(c => ({...c})), camkeys: camKeys().map(k => ({...k, camera: {...k.camera, pan: [...k.camera.pan]}})), camtrack: S.scene.camtrack || null};
    if (part === "sims") return {sims: S.scene.sims.map((_, i) => take("s" + i)), items: take("items")};
    const i = +part.slice(1), r = simRec(i), a = act(i);
    return {...r, keys: r.keys || [], sound: r.sound || null, motion: r.motion || null, wear: r.wear || null, place: {...r.place}, seat: r.seat && {...r.seat}, ...(r.oneSpot ? {oneSpot: {...r.oneSpot}} : {}), pose: a?.sk ? {q: a.sk.q.map(x => x.slice()), t: a.sk.t.map(x => x.slice()), ...(a.sk.shut ? {shut: true} : {})} : r.pose};
  };
  const put = (part, v) => {
    if (part === "items") {
      const sameList = v.length === S.scene.items.length && v.every((it, k) => it.key === S.scene.items[k].key);
      if (sameList) v.forEach((it, k) => {
        const {place, ...rest} = it, cur = S.scene.items[k];
        for (const key of Object.keys(cur)) if (key !== "place" && !(key in rest)) delete cur[key];   // (a style chosen after the copy: undone too)
        Object.assign(cur, rest); if (!place.z) delete cur.place.z; delete cur.place.off; Object.assign(cur.place, place);   // (8.37: a raise undone)
        const x = S.items[k];   // (another style put back: fetched again, from the cache)
        if (x && (it.model || "") !== (x.stage?.model || "")) { x.stage = null; x.err = ""; }
      });
      else { S.scene.items = v.map(it => ({...it, place: {...it.place}})); syncItems(); }
      return;
    }
    if (part === "bg") {
      Object.assign(S.scene, v, {timeline: {...(v.timeline || tl())}, fx: {...(v.fx || {})}, captions: (v.captions || []).map(c => ({...c})),
                                camkeys: (v.camkeys || []).map(k => ({...k, camera: {...k.camera, pan: [...k.camera.pan]}}))});
      return;
    }
    if (part === "sims") {
      S.scene.sims = v.sims.map(r => ({...r, place: {...r.place}, seat: r.seat && {...r.seat}}));
      S.actors = S.scene.sims.map(r => newActor(r));   // (their drawings come from the cache: nothing is fetched again)
      v.sims.forEach((r, i) => { S.actors[i].pending = r.pose; });
      put("items", v.items);
      S.sel = [];   // (indices move when Sims come and go: nothing stays selected by mistake)
      return;
    }
    const i = +part.slice(1), r = simRec(i), a = act(i);
    if (!r) return;
    const {place, pose, seat, ...rest} = v;
    for (const key of Object.keys(r)) if (!["place", "pose", "seat"].includes(key) && !(key in rest)) delete r[key];   // (a setting they didn't have before, such as a look or a life stage, goes again)
    Object.assign(r, rest); if (!place?.z) delete r.place.z; Object.assign(r.place, place); r.seat = seat && {...seat};
    if (a) a.pending = pose;
  };
  // change(parts, fn): one step of Undo. fn changes the scene; async fns are awaited before "after" is taken.
  // A change that waits (fetching a Sim, an interaction) holds the scene until it's done, so no other step can slip
  // in between its "before" and "after" (S.held; drags and other changes are refused meanwhile).
  const held = () => { if (!S.held) return false; toast("Wait a moment: the last change is still being made."); return true; };
  const change = async (parts, fn) => {
    if (held()) return false;
    settle();
    stopPlay();
    const tubs = tubsNow(parts), before = [...parts, ...tubs.more].map(take), doc = S.docN, sunk = inTubs();
    let r = fn();
    if (r?.then) { S.held = true; try { r = await r; } finally { S.held = false; } }
    if (!S.open || !S.scene || S.docN !== doc) return false;   // (0.74: another scene was opened meanwhile: not its step)
    outOfTubs(sunk);
    if (bedAfter(tubs)) parts = [...parts, ...tubs.more]; else before.length = parts.length;
    const after = parts.map(take);
    if (JSON.stringify(before) === JSON.stringify(after)) return true;
    S.done.push({parts, before, after});
    if (S.done.length > UNDO_MAX) S.done.shift();
    S.undone = []; S.dirty = true;
    tableCheck();
    return true;
  };
  // (0.93) a table shown, hidden or moved: a bowl that stands on it comes or goes (usePieces)
  const tableCheck = () => { if (S.actors.some(a => a.useProp?.pieces?.some(p => p.table))) syncHeld().then(() => { if (S.open) render(); }); };
  // a drag: the parts before it starts, and the step once it ends (one step per drag, not per movement)
  let dragStep = null;
  const settle = () => { if (dragStep) { clearTimeout(keyStepT); dragEnd(); } };   // (an open run of key presses or a turn: finished first)
  const dragStart = (parts, kind = "") => { if (held()) return false; settle(); stopPlay(); dragStep = {parts, kind, doc: S.docN, before: parts.map(take)}; return true; };
  const dragEnd = () => {
    if (!dragStep) return;
    const after = dragStep.parts.map(take);
    if (dragStep.doc === S.docN && JSON.stringify(after) !== JSON.stringify(dragStep.before)) {
      const {doc, ...one} = dragStep;
      S.done.push({...one, after, at: Date.now()}); if (S.done.length > UNDO_MAX) S.done.shift();
      S.undone = []; S.dirty = true;
    }
    const reload = dragStep.reload;
    dragStep = null; sideAndTop(); tableCheck();
    if (reload) refresh();   // (8.37: a Sim moved off their seat: drawn standing)
  };
  // (8.37) Esc while the mouse is still down on a drag across the picture, a handle or a ring: everything goes back as
  // it was before the drag, and no step of Undo is kept (as in the Lot maker)
  const ptrDrag = () => !!dragStep && (dragStep.kind === "ptr" || dragStep.kind.startsWith("gizmo:"));
  function dragCancel() {
    if (!ptrDrag()) return false;
    const d = dragStep;
    dragStep = null; gz = null;
    d.parts.forEach((p, k) => put(p, d.before[k]));
    refresh();
    return true;
  }
  const step = async back => {
    if (held()) return;
    if (dragStep?.kind === "ptr") return;   // (8.37: not while the mouse is still down on a drag: let go first)
    gz = null;   // (a ring drag under way ends with it)
    settle();
    const from = back ? S.done : S.undone, to = back ? S.undone : S.done, s = from.pop();
    if (!s) return;
    stopPlay();
    s.parts.forEach((p, k) => put(p, back ? s.before[k] : s.after[k]));
    for (const el of [...$("#toast").children]) if (el.dataset.one === "seated") el.remove();   // (1580: "Undo puts it back", said after it had)
    to.push(s); S.dirty = true;
    // (817, 908) stopped part-way, they were still drawn at that moment of a movement that isn't there now, past a shorter timeline's end
    S.time = Math.min(S.time, tl().len);
    for (const a of S.actors) if (a.shown) { a.shown = null; posed(a); }
    await refresh();
    if (S.anim && S.open && !S.playing) for (const a of S.actors) if (a.rec.motion && a.sk) showAt(a, S.time, false);
    sideFresh();
  };

  // ---------------------------------------------------------------- Sims and furniture
  // drawings already fetched, by Sim and body pose, so Undo and Redo of adding or removing a Sim fetch nothing
  const stageCache = new Map();
  // (0.22) Sims from every neighbourhood: each Sim keeps their own (rec.hood, when it isn't the scene's), and another
  // neighbourhood's Sims are fetched once with the tracker's own /api/hood/<key> and kept while Scene is open
  const hoodOf = r => r?.hood || S.scene.hood;
  const HOODS = new Map();
  const hoodData = async h => {
    if (!h || h === current) return data;
    if (!HOODS.has(h)) {
      const p = api(`/api/hood/${encodeURIComponent(h)}`).then(d => { if (!d?.sims) throw new Error(d?.error || "it couldn't be read"); splitPets(d); p.done = d; return d; })   // (pets apart, as the tracker has them)
        .catch(e => { HOODS.delete(h); throw e; });
      HOODS.set(h, p);
    }
    return HOODS.get(h);
  };
  const hoodNow = h => {   // (the data already fetched, or null)
    if (!h || h === current) return data;
    const p = HOODS.get(h);
    return p?.done || null;
  };
  const hoodLabel = h => (typeof hoods !== "undefined" && hoods.find(x => x.id === h)?.name) || "another neighbourhood";
  // (Part 9) what a Sim's drawings, poses and moves are kept by besides who they are: their neighbourhood's reading
  // (its save's time) and their own age, so a Sim who grew up or changed in the game since isn't drawn from an older fetch
  const readOf = (h, sim) => `${hoodNow(h)?.stamp || 0}|${sim?.age || ""}`;
  const whoOf = (g, h) => {
    const d = hoodNow(h);
    if (!d) return null;
    if (d === data) return simsByGuid().get(g) || (data.pets || []).find(p => p.guid === g) || null;
    return d.sims.find(x => x.guid === g) || (d.pets || []).find(p => p.guid === g) || null;
  };
  const sameSim = (r, g, h) => r.guid === g && hoodOf(r) === (h || S.scene.hood);
  const newActor = rec => ({rec, sim: whoOf(rec.guid, hoodOf(rec)), stage: null, start: null, sk: null, loaded: "", busy: false, err: "", slot: undefined, pending: rec.pose || null});
  const loadKey = r => `${r.stance}|${r.with}|${r.outfit || ""}|${r.oseed || 0}|${r.age || ""}|${r.kid ? JSON.stringify(r.kid) : ""}|${r.wear ? JSON.stringify(r.wear) : ""}`;
  const AGES = ["Toddler", "Child", "Teen", "Adult", "Elder"];   // (G5: any of these; Scene draws from toddler up)
  // (a couple pose: the other one, if they're here and from the same neighbourhood; and the age they're drawn at, for a photo Sim's half)
  const mateOf = r => /^c-/.test(r.stance || "") && r.with ? S.scene.sims.find(x => x.guid === r.with && hoodOf(x) === hoodOf(r)) || null : null;
  const ageOf = r => (r.age || (r.photo ? (PH.sims || []).find(x => x.id === r.photo)?.age : S.actors[S.scene.sims.indexOf(r)]?.sim?.age) || "Adult").replace("Young ", "");
  const faceQuery = r => new URLSearchParams({outfit: r.outfit || "everyday", oseed: r.oseed || 0, pose: ""});   // (the outfit and seed, as Faces asks for them)
  async function ready3d() {   // the very first time, the game's 3D files are read once (a few minutes; D17: the page's one wait)
    await face3dReady(() => S.open, s => busy(`Reading the game's 3D files (the first time takes a few minutes)`, s.progress?.pct || 1));
  }
  // who Scene can draw: as 3D faces can, and Sims who have died too (as ghosts, or as they were in life)
  const sceneAble = x => !!x && !x.gone && (x.species ? !x.dead : F3D_AGES.includes(x.age));
  const useCache = new Map();
  // one of Studio's own poses: its skeleton, and what goes with it (a newspaper, a plate), from Studio's route; a pose
  // this game or age hasn't got, and they stand instead, and are still drawn. (1696: a photo Sim's never asked)
  async function useStart(a, start, key, url) {
    let u = useCache.get(key);
    try { u ||= await api(url); } catch (e) { u = {error: e.message}; }
    if (u?.studio) { useCache.set(key, u); a.useProp = u.prop || null; return u.studio; }
    S.err = `Couldn't use that pose for ${a.sim.first || a.rec.name || "this Sim"}: ${(u?.error || "it couldn't be read").replace(/\.$/, "")}. Try again with another pose.`;
    a.lostSeat = {it: S.items[a.rec.seat?.item], z: a.rec.place.z};   // (upFromLost)
    a.rec.stance = ""; a.rec.seat = null; a.pending = null;
    return start;
  }
  const ALONG = new Set(["u-lounge", "u-nap"]);
  // (step 4b) what each Sim can do on furniture besides the game's own seat poses (Studio's USES), asked for once
  const usesBy = new Map();
  // (0.37) a possible child's are asked for by their age and sex (they aren't a Sim in the neighbourhood)
  const kidUseQuery = a => isKid(a) ? `age=${encodeURIComponent(a.sim.age)}&sex=${sexOf(a)}` : (a.rec.age ? "age=" + encodeURIComponent(a.rec.age) : "");
  function usesOf(a) {
    if (!a?.sim || isPet(a) || !a.stage) return [];
    const k = `${hoodOf(a.rec)}|${a.sim.guid}|${a.rec.age || ""}|${isKid(a) ? a.sim.age : ""}|${readOf(hoodOf(a.rec), a.sim)}`;
    if (!usesBy.has(k)) {
      usesBy.set(k, null);
      const uq = kidUseQuery(a);
      api(`/api/studio/uses/${encodeURIComponent(hoodOf(a.rec))}/${a.sim.guid}.json${uq ? "?" + uq : ""}`)
        .then(r => { if (r?.uses) { usesBy.set(k, Object.assign(r.uses, {does: r.does || [], plays: r.plays || [], adds: r.adds || []})); if (S.open) right(); } else usesBy.delete(k); }).catch(() => usesBy.delete(k));
    }
    return usesBy.get(k) || [];
  }
  // a possible child: the whole family as the child route sends it (cached), then this one face
  const kidWord = (sex, A, B) => `${A?.first || "Their"}${B ? " and " + B.first + "'s" : ""} ${sex === "f" ? "daughter" : "son"}`;
  const kidCache = new Map();
  // (0.72c) a photo Sim changed or removed: their children in the scene drawn again from it
  function kidsOfPhoto(id) {
    const p = "p" + id;
    for (const u of [...kidCache.keys()]) if (u.includes(`/${p}/`) || u.includes(`/${p}.json`)) kidCache.delete(u);
    S.actors.forEach(a => { const k = a.rec.kid; if (k && (k.a === p || k.b === p)) { a.loaded = ""; a.err = ""; a.stage = null; a.sk = null; } });
  }
  async function loadKid(a) {
    const r = a.rec, k = r.kid, ha = k.ha || S.scene.hood, hb = k.hb || S.scene.hood;
    const across = ha !== S.scene.hood || hb !== S.scene.hood || k.a[0] === "p" || k.b[0] === "p";   // (0.68: a photo Sim parent: Studio's own route)
    try { await Promise.all([hoodData(ha), hoodData(hb), k.a[0] === "p" || k.b[0] === "p" ? photoSims() : null]); }
    catch (e) { a.busy = false; a.err = couldnt("open their parents' neighbourhood", e.message || "it didn't answer"); return; }
    const parentOf = (g, h) => g[0] === "p" ? (x => x && {first: x.name})((PH.sims || []).find(x => x.id === g.slice(1))) : whoOf(g, h);
    const A = parentOf(k.a, ha), B = parentOf(k.b, hb);
    try {
      if (!A || !B) { a.err = `${r.name || "Their child"} is left out of the picture: ${k.a[0] === "p" || k.b[0] === "p" ? "a parent isn't in your photo Sims or their neighbourhood" : `their parents aren't in ${across ? "their neighbourhoods" : "this neighbourhood"}`} any more.`; a.busy = false; return; }
      const q = new URLSearchParams({seed: k.seed, body: "whole", studio: "1"});
      for (const f of ["sex", "style", "outfit", "oseed", "pin", "carrier", "firstborn"]) if (k[f]) q.set(f, k[f]);
      if (k.twins) q.set("twins", "1");
      if (r.stance && !/^(c-|o-|u-)/.test(r.stance)) q.set("stance", r.stance);
      if (across) { q.delete("firstborn"); q.set("ha", ha); q.set("hb", hb); }   // (parents from two neighbourhoods: Studio's own route, the same roll)
      const url = across ? `/api/studio/kids/${k.a}/${k.b}.json?${q}` : `/api/face3d/${encodeURIComponent(S.scene.hood)}/${k.a}/${k.b}.json?${q}`;
      try { await ready3d(); } catch (e) { throw new Error(e.message || "the game's 3D files aren't read yet"); }
      const got = kidCache.get(url) || await api(url);
      if (got?.error) throw new Error(got.error);
      const list = k.k[0] === "t" ? got.twin?.stages : got.stages, st = list?.[+k.k.slice(1)];
      if (!st?.studio) throw new Error("that child couldn't be drawn");
      // (a whole family with every age's meshes: only the last few kept)
      kidCache.delete(url); kidCache.set(url, got);
      while (kidCache.size > 4) kidCache.delete(kidCache.keys().next().value);
      if (got.portrait?.lights?.length) F3D_LOOK = got.portrait;
      if (got.expressions && Object.keys(got.expressions).length) S.expressions = got.expressions;
      const sex = k.k[0] === "t" ? got.twin?.sex : got.sex;
      a.family = {ages: list.map(x => x.age), twin: !!got.twin, sex};
      a.sim = {guid: r.guid, first: kidWord(sex, A, B), last: "", age: st.age, gender: sex === "f" ? "Female" : "Male", kid: true};
      r.name = `${kidWord(sex, A, B)}, as ${aAge(st.age)}`;
      let start = st.studio;
      if (/^u-/.test(r.stance || "")) {   // (0.37: one of Studio's own poses on furniture, by their age and sex)
        start = await useStart(a, start, `kid|${st.age}|${sex}|${r.stance}`, `/api/studio/use/${encodeURIComponent(S.scene.hood)}/${r.guid}.json?use=${encodeURIComponent(r.stance)}&${kidUseQuery(a)}`);
      }
      a.stage = st; a.start = start; a.sk = M.skeleton(a.start); a.start0 = M.skeleton(a.start); a.loaded = loadKey(r);
      applyPending(a);
    } catch (e) { a.err = couldnt(`put ${r.name || "their child"} in the scene`, e.message || "the tracker didn't answer"); }
    a.busy = false;
  }
  async function loadActor(a) {
    const r = a.rec;
    a.busy = true; a.err = "";
    if (r.kid) return loadKid(a);
    if (r.photo) return loadPhoto(a);
    const hood = hoodOf(r);
    if (!a.sim) {
      try { await hoodData(hood); } catch (e) { a.busy = false; a.err = couldnt(`open ${hoodLabel(hood)}`, e.message || "it didn't answer"); return; }
      a.sim = whoOf(r.guid, hood);
    }
    if (!a.sim || !sceneAble(a.sim)) {
      a.busy = false; a.stage = null; a.sk = null;
      a.err = `${r.name || "This Sim"} isn't in ${hood === S.scene.hood ? "this neighbourhood" : hoodLabel(hood)} any more, so they're left out of the picture.`;
      return;
    }
    r.name = fullName(a.sim);
    try {
      const mateRec = mateOf(r), mate = mateRec ? r.with : "";
      const q = faceQuery(r);
      q.set("body", "whole"); q.set("studio", "1");
      const useKey = /^u-/.test(r.stance || "") ? r.stance : "";   // (step 4b) one of Studio's own poses: its skeleton comes from Studio's route
      if (r.stance && !useKey) q.set("stance", r.stance);
      if (mate) q.set("with", mate);
      if (mateRec?.photo) { await photoSims(); q.set("mate", ageOf(mateRec)); }   // (1587: a photo Sim isn't in the save)
      const wq = mate ? "" : wearQuery(r), own = a.sim.age === "Young Adult" ? "Adult" : a.sim.age;
      const ck = `${hood}|${a.sim.guid}|${q}|${r.age || ""}|${wq}|${readOf(hood, a.sim)}`;
      const url = r.age || wq ? `/api/studio/sim/${encodeURIComponent(hood)}/${a.sim.guid}.json?${q}&age=${encodeURIComponent(r.age || own)}${wq}`
        : `/api/face3d/${encodeURIComponent(hood)}/${a.sim.guid}.json?${q}`;
      const got = stageCache.get(ck) || await api(url);
      if (got?.error) throw new Error(got.error);
      if (!got?.face?.studio) throw new Error("this Sim's skeleton couldn't be read");
      stageCache.delete(ck); stageCache.set(ck, got);
      while (stageCache.size > 48) stageCache.delete(stageCache.keys().next().value);
      if (got.portrait?.lights?.length) F3D_LOOK = got.portrait;
      if (got.expressions && Object.keys(got.expressions).length) S.expressions = got.expressions;
      let start = got.face.studio;
      // (couple poses, 1.04) played as made, with the second Sim standing 0.7 m to the first one's left, as the game
      // does (R8, checked in game 11 Dec). 0.12-1.03 stood both on one spot with each Sim's sideways offset mirrored:
      // the right sides, but too close; a scene saved then is moved to match when it opens (asMade).
      if (useKey) {
        start = await useStart(a, start, `${hood}|${a.sim.guid}|${r.age || ""}|${useKey}|${readOf(hood, a.sim)}`,
          `/api/studio/use/${encodeURIComponent(hood)}/${a.sim.guid}.json?use=${encodeURIComponent(useKey)}${r.age ? "&age=" + encodeURIComponent(r.age) : ""}`);
      }
      a.stage = got.face; a.start = start; a.sk = M.skeleton(a.start); a.start0 = M.skeleton(a.start); a.loaded = loadKey(r);
      a.read = readOf(hood, a.sim);   // (Part 9: see freshen)
      const lostNow = `${r.wear?.outfit}|${r.wear?.bottom}|${r.age || ""}`;
      if (got.lost && a.lostNow !== lostNow) {   // (809, 912: said once; it's kept with the scene, so it's worn again if it comes back)
        a.lostNow = lostNow;
        S.err = `The ${got.lost === "top" ? "top" : "bottom"} chosen for ${a.sim.first || r.name || "this Sim"} is gone, or isn't made for their age, so they're wearing something else. Press Try on… to choose another.`;
      }
      if (isPet(a)) loadPetFaces();
      applyPending(a);
    } catch (e) { a.err = couldnt(`put ${a.sim.first || r.name || "this Sim"} in the scene`, e.message || "the tracker didn't answer"); }
    a.busy = false;
  }
  // a saved pose (or one put back by Undo) on a skeleton that has the same bones
  // (1.04) a couple pose's root as Studio drew it in 0.12-1.03, its sideways offset mirrored (x0: the body pose's own,
  // as made): put back as made. A pose saved before 0.12 already has it as made.
  const oldSide = (a, t) => {
    const r = a.sk?.at.root_trans, x0 = r !== undefined ? (a.start0?.t[r]?.[0] ?? 0) : 0;   // (start0: the body pose's own skeleton)
    return /^c-/.test(a.rec.stance || "") && r !== undefined && t?.[r] && Math.abs(x0) > 0.02 && Math.abs(t[r][0] + x0) < 0.005;
  };
  const sideFix = (a, t) => { if (oldSide(a, t)) { const r = a.sk.at.root_trans; t[r] = [-t[r][0], t[r][1], t[r][2]]; } return t; };
  // (1.04) a couple standing on one spot, as Studio stood them before 1.04, drew each Sim with its sideways offset
  // mirrored: each is moved so it's drawn where it was, now played as made (its place by twice its offset across)
  const asMade = a => {
    const rec = a.rec, r = a.sk?.at.root_trans, x0 = r !== undefined ? (a.start0?.t[r]?.[0] ?? 0) : 0;
    if (!/^c-/.test(rec.stance || "") || !rec.with || Math.abs(x0) < 0.02) return;
    const o = S.scene.sims.find(x => x.guid === rec.with && /^c-/.test(x.stance || ""));
    if (!o || o.place.x !== rec.place.x || o.place.y !== rec.place.y) return;   // (only the old one-spot layout)
    // (each moves when it's opened: the partner may open after this one has moved. 1.06 review: the flag keeps the
    // spot they shared, so a scene saved before both have moved is saved as it was, not half moved; oneSpotOf)
    rec.oneSpot = {x: rec.place.x, y: rec.place.y, moved: false}; o.oneSpot = {x: rec.place.x, y: rec.place.y, moved: false};
  };
  const moveAsMade = a => {
    if (!a.rec.oneSpot || a.rec.oneSpot.moved || !a.sk) return;
    const r = a.sk.at.root_trans, x0 = a.start0?.t[r]?.[0] ?? 0, t = a.rec.place.turn || 0;
    a.rec.place.x -= 2 * x0 * Math.cos(t); a.rec.place.y -= 2 * x0 * Math.sin(t);
    a.rec.oneSpot.moved = true; a.rec.oneSpot.to = {x: a.rec.place.x, y: a.rec.place.y};
    const o = S.scene.sims.find(x => x !== a.rec && x.guid === a.rec.with && x.oneSpot);
    if (!o || o.oneSpot.moved) { delete a.rec.oneSpot; if (o) delete o.oneSpot; }   // (both moved, or the partner gone: done)
  };
  // (1.06 review) the spot to save a Sim at while their couple is half moved (one has opened and moved, the other
  // not yet): the one they shared, so the scene opens and is moved again as a whole; null once both have moved
  const oneSpotOf = r => {
    const o = r.oneSpot && S.scene.sims.find(x => x !== r && x.guid === r.with && x.oneSpot);
    if (!o || (r.oneSpot.moved && o.oneSpot.moved)) return null;
    const to = r.oneSpot.to;   // (one the player has moved on since is saved where they put them)
    return r.oneSpot.moved && (!to || to.x !== r.place.x || to.y !== r.place.y) ? null : {x: r.oneSpot.x, y: r.oneSpot.y};
  };
  // (0.93) eating and dozing at the table were drawn standing behind the chair before 0.91, and a scene saved then
  // kept that pose: one whose hips are far above the chair's is left for the seated one
  const stoodUp = (a, p) => { const r = a.sk.at.root_trans; return /^u-(eat|doze)$/.test(a.rec.stance || "") && r !== undefined && p.t?.[r] && a.sk.t[r] && p.t[r][2] - a.sk.t[r][2] > 0.2; };
  function applyPending(a) {
    const p = a.pending;
    a.pending = null;
    if (p) a.pins = null;   // (a whole pose put on, by Undo or a saved pose: pins let go)
    if (p && a.sk && p.t?.length === a.sk.t.length) sideFix(a, p.t);
    asMade(a); moveAsMade(a);
    if (a.rec.keys?.some(k => oldSide(a, k.t))) a.rec.keys = a.rec.keys.map(k => ({...k, t: sideFix(a, k.t.map(x => x.slice()))}));
    if (a.handed && a.sk && !p) handTurnsBack(a);   // (1765)
    a.handed = null;
    if (!p || !a.sk || p.q.length !== a.sk.q.length || stoodUp(a, p)) { if (a.sk && a.rec.hands) handShape(a, a.rec.hands); if (a.sk) holdStill(a); return; }
    a.sk.q = p.q.map(x => x.slice()); a.sk.t = p.t.map(x => x.slice());
    if (p.shut) a.sk.shut = true; else delete a.sk.shut;
  }
  function syncItems() {   // the furniture's drawings follow the scene's list (each kind and style fetched once)
    const ck = (key, model, dress) => `${key}|${model || ""}|${dressText(dress)}`, have = new Map(S.items.map(it => [ck(it.key, it.stage?.model, it.stage?.dress), it]));
    S.items = S.scene.items.map(r => {
      const got = have.get(ck(r.key, r.model, r.dress));
      return {key: r.key, rec: r, stage: got?.stage || null, use: got?.use || "", slots: got?.slots || [], label: got?.label || r.label, err: "", slot: undefined};
    });
  }
  const dressText = d => Object.entries(d || {}).sort().map(x => x.join(":")).join(",");   // (8.47: a lot thing's chosen colours)
  const objCache = new Map();
  const OBJ_KEPT = 160;   // (Part 9: the most kept; the oldest go first)
  const keepObj = (ck, r) => { objCache.delete(ck); objCache.set(ck, r); while (objCache.size > OBJ_KEPT) objCache.delete(objCache.keys().next().value); };
  async function loadItem(it) {
    try {
      // (Part 9) a thing taken off a lot is kept by its neighbourhood and that neighbourhood's reading too: lot and
      // record numbers repeat across neighbourhoods, and a lot saved again in the game numbers its records afresh
      const model = it.rec.model || "", lm = LOT_MODEL.exec(model);
      const ck = it.key + "|" + model + (lm ? `|${S.scene.hood}|${hoodNow(S.scene.hood)?.stamp || 0}|${dressText(it.rec.dress)}` : "");
      let r = objCache.get(ck);
      if (r) keepObj(ck, r);
      if (!r) {
        // (step 4b) another of the game's styles of this piece, through Studio's own route
        // (13e: lm, a thing taken off the scene's lot, with its own recolour)
        r = await api(lm ? `/api/studio/lotthing.json?hood=${encodeURIComponent(S.scene.hood)}&id=${lm[1]}&n=${lm[2]}&dz=${(lm[3] === "m" ? -1 : 1) * lm[4] / 1000}${it.rec.dress ? `&dress=${encodeURIComponent(dressText(it.rec.dress))}` : ""}`
          : /^cc[0-9a-f]{16}$/.test(model) ? `/api/studio/ccobject.json?id=${model}`   // (0.44: a piece from Downloads)
          : model ? `/api/studio/object/${encodeURIComponent(it.key)}.json?model=${encodeURIComponent(model)}` : `/api/face3d/object/${encodeURIComponent(it.key)}.json`);
        if (r?.error || !r?.body) throw new Error(r?.error || "the tracker didn't answer");
        if (!model && /^(sit|tub)$/.test(r.use)) await giveShapes(it.key, r);
        if (lm) { r.model = model; r.dress = it.rec.dress; }
        keepObj(ck, r);
      }
      const label = r.guess && it.rec.label || r.label;   // (E13: a kept scene's piece, before the game's names are read)
      Object.assign(it, {stage: r, use: r.use, slots: r.slots || [], label});
      it.rec.label = label;
    } catch (e) { it.err = couldnt(`add the ${(it.label || "piece").toLowerCase()}`, e.message || ""); }
  }
  // (13e) a thing from the scene's lot: lot_<lot>_<record>_<p or m><its height above the floor, mm>
  const LOT_MODEL = /^lot_(\d{1,5})_(\d{1,5})_([pm])(\d{1,6})$/;
  const pieceBox = r => {   // a piece's footprint, so it's placed by its middle (and z0, z1: how high it hangs and stands)
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9, z0 = 1e9, z1 = -1e9;
    const bytes = b64 => new Float32Array(Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer);
    for (const pt of [...r.body.parts, ...(r.hair?.more || [])]) {
      const p = bytes(pt.mesh.pos);
      for (let k = 0; k < p.length; k += 3) { x0 = Math.min(x0, p[k]); x1 = Math.max(x1, p[k]); y0 = Math.min(y0, p[k + 1]); y1 = Math.max(y1, p[k + 1]); z0 = Math.min(z0, p[k + 2]); z1 = Math.max(z1, p[k + 2]); }
    }
    return {x0, x1, y0, y1, z0, z1};
  };

  // ---- (0.46) things a Sim holds: the game's own hand props (studio_server.HELD), each drawn as a piece of its own
  // whose points are all tied to the hand bone, so the view moves it with the hand as it skins the Sim (every pose,
  // move and dance). rec.hold is "<item>|<l or r>"; a.held is what's drawn for it ({key, stage, rec}).
  const heldOf = r => { const m = /^([a-z]+)\|([lr])(?:\|([a-z]+))?$/.exec(r?.hold || ""); return m ? {item: m[1], hand: m[2], way: m[3] || ""} : null; };   // (E2: way: one of the game's own ways of holding it)
  // (0.91) a use with pieces of its own (knitting, a bowl and spoon: studio_server.USE_PROPS and USE_EATING) draws
  // those instead, each on the bone it came posed for, while the Sim is in that use
  // (0.93) a piece that stands on the table (the bowl) only where a dining table is in front of the Sim, so it never
  // floats in the air at a chair on its own
  const BOXES = new WeakMap();
  const tableAt = a => S.items.find(it => {
    if (it.rec.hidden || !it.stage || !/table/i.test(`${it.key} ${it.rec.model || ""}`) || /coffee|end|side|night|desk|counter/i.test(it.key)) return false;
    const b = BOXES.get(it.stage) || BOXES.set(it.stage, pieceBox(it.stage)).get(it.stage);
    const p = it.rec.place, t = p.turn || 0, c = Math.cos(t), sn = Math.sin(t), mx = (b.x0 + b.x1) / 2, my = (b.y0 + b.y1) / 2;
    const x = p.x + c * mx - sn * my, y = p.y + sn * mx + c * my, half = Math.max(b.x1 - b.x0, b.y1 - b.y0) / 2;
    return Math.hypot(x - a.rec.place.x, y - a.rec.place.y) < half + 0.6;
  });
  // (1584) a dining table of the lot's own counts: another was put down through it. (Which of its places the plate goes at isn't known, so it stays before them)
  const lotTable = a => {
    const l = S.scene.lot, c = Math.cos(l?.turn || 0), s = Math.sin(l?.turn || 0), p = a.rec.place;
    return !!l && S.room?.slot !== undefined && (S.room.stage?.things || []).some(t => t[2] === "diningtable" && !(l.gone || []).includes(t[0]) && Math.abs(t[6] - (p.z || 0)) < 0.3 && Math.hypot(c * t[4] - s * t[5] - p.x, s * t[4] + c * t[5] - p.y) < 1.6);
  };
  const tableNear = a => !!tableAt(a) || lotTable(a);
  // (1.04, part D) a two-Sim clip's held thing (the pillow in a pillow fight: a.pairProp, studio_server.pair_prop),
  // drawn the same way while that pair plays
  const propOf = a => a.pairProp || a.useProp;
  const usePieces = a => (propOf(a)?.pieces || []).filter(p => !p.table || tableNear(a));
  // (1.05) a piece that stands on the table (p.at: where it stands, in its bone's space) moved onto the nearest of that
  // table's own eating slots (slot_table_eat_*, from its file), as the game sets the bowl; [x, y, z] in the bone's
  // space, or null to leave it where the server put it (no table slots near enough)
  const tableShift = (a, p) => {
    const tb = p.table && p.at && tableAt(a), pts = tb && Object.entries(tb.stage.points || {}).filter(([n]) => /^slot_table_eat_/.test(n));
    const i = a.sk.at[p.bone];
    if (!pts?.length || i === undefined) return null;
    const B = M.world(a.sk)[i], m = M.qrot(B.q, p.at).map((v, k) => v + B.t[k]);
    const ap = a.rec.place, ac = Math.cos(ap.turn || 0), as = Math.sin(ap.turn || 0);
    const w = [ac * m[0] - as * m[1] + ap.x, as * m[0] + ac * m[1] + ap.y];
    const tp = tb.rec.place, tc = Math.cos(tp.turn || 0), ts = Math.sin(tp.turn || 0);
    let best = null;
    for (const [, s] of pts) {
      const x = tc * s[0] - ts * s[1] + tp.x, y = ts * s[0] + tc * s[1] + tp.y, d = Math.hypot(x - w[0], y - w[1]);
      if (!best || d < best.d) best = {d, x, y};
    }
    // (the Sim isn't at one of the table's places, such as the dining set's middle chairs between a long table's two:
    // left where the spoon dips. At a place the spoon's spot is about 13 cm from the slot.)
    if (best.d > 0.3) return null;
    const dx = best.x - w[0], dy = best.y - w[1], mdx = ac * dx + as * dy, mdy = -as * dx + ac * dy;
    return M.qrot(M.conj(B.q), [mdx, mdy, 0]);
  };
  const useHeld = a => usePieces(a).length && (a.pairProp || a.rec.stance === a.useProp.key) && a.sk && !isPet(a) && usePieces(a).every(p => a.sk.at[p.bone] !== undefined);
  const heldWant = a => { if (useHeld(a)) return `use:${propOf(a).key}|${usePieces(a).map(p => p.bone).join(",")}`; const h = heldOf(a.rec); return h && a.sk && !isPet(a) && a.sk.at[h.hand + "_hand"] !== undefined ? `${h.item}|${h.hand}${h.way ? "|" + h.way : ""}` : ""; };
  async function heldList() {
    if (S.heldList?.length) return S.heldList;
    if (S.heldAsking) return S.heldAsking;
    S.heldAsking = (async () => {
      try { const r = await api("/api/studio/held.json"); if (r?.items?.length) S.heldList = r.items; } catch {}
      setTimeout(() => { S.heldAsking = null; }, S.heldList ? 0 : 15000);   // (none yet: asked again in a while, not on every redraw)
      return S.heldList || [];
    })();
    return S.heldAsking;
  }
  const toB64 = arr => { const u = new Uint8Array(arr.buffer, arr.byteOffset, arr.byteLength); let t = ""; for (let i = 0; i < u.length; i += 0x8000) t += String.fromCharCode(...u.subarray(i, i + 0x8000)); return btoa(t); };
  // a copy of the prop's stage with every point on joint n (the hand bone's number in the Sim's own meshes), placed
  // in that bone's space by the grip: x, y, z in metres, then turns about x, y and z in degrees
  function heldRig(r, n, grip, hand) {
    // (the left hand's bone has its x axis the other way across the body: the grip mirrored, as the hand is)
    const [x0, y, z, rx, ry0, rz0] = (grip || []).concat([0, 0, 0, 0, 0, 0]).slice(0, 6), m = hand === "l" ? -1 : 1, x = m * x0, ry = m * ry0, rz = m * rz0;
    const q = M.qmul(M.axisQ([0, 0, 1], rz * deg), M.qmul(M.axisQ([0, 1, 0], ry * deg), M.axisQ([1, 0, 0], rx * deg)));
    const J = new Float32Array(7 * (n + 1)); J.set([...q, x, y, z], 7 * n);
    const joints = toB64(J);
    const rig = m => { const idx = new Uint8Array(4 * m.n), w = new Float32Array(4 * m.n); for (let v = 0; v < m.n; v++) { idx[4 * v] = n; w[4 * v] = 1; } return {idx: toB64(idx), w: toB64(w), joints}; };
    const part = pt => ({...pt, mesh: {...pt.mesh, rig: rig(pt.mesh)}});
    return {...r, body: {parts: (r.body?.parts || []).map(part)}, hair: r.hair?.more ? {more: r.hair.more.map(part)} : null};
  }
  async function loadHeld(a) {
    const want = heldWant(a);
    if (!want) { a.held = null; return; }
    if (want.startsWith("use:")) {   // (0.91: each piece already posed in its bone's space, so tied to it as it comes)
      const pcs = usePieces(a), ns = pcs.map(p => a.sk.num[a.sk.at[p.bone]]), shift = pcs.map(p => tableShift(a, p));
      const key = `${want}|${ns.join(",")}|${shift.map(s => s ? s.map(v => v.toFixed(3)).join(" ") : "").join(",")}`;
      if (a.held?.key === key) return;
      if (!ns.every(n => n >= 0 && n < 96)) { a.held = null; return; }
      const rigged = pcs.map((p, i) => heldRig({body: {parts: p.parts}, hair: p.more ? {more: p.more} : null}, ns[i], shift[i] || [], "r"));
      const more = rigged.flatMap(r => r.hair?.more || []);
      const stage = {body: {parts: rigged.flatMap(r => r.body.parts)}, hair: more.length ? {more} : null};
      a.held = {key, owner: a, label: propOf(a).label, stage, rec: {get place() { return a.rec.place; }, get hidden() { return a.rec.hidden; }}};
      return;
    }
    const [item, hand, way] = want.split("|"), n = a.sk.num[a.sk.at[hand + "_hand"]];
    const got = way ? await holdGot(a, item, hand, way) : null, key = `${want}|${n}|${got?.pieces?.length || 0}`;
    if (a.held?.key === key) return;
    if (got?.pieces?.length && a.sk && got.pieces.every(p => a.sk.at[p.bone] !== undefined)) {   // (E2: where the game has it, made for its bone)
      const rigged = got.pieces.map(p => heldRig({body: {parts: p.parts}, hair: p.more ? {more: p.more} : null}, a.sk.num[a.sk.at[p.bone]], [], "r")), more = rigged.flatMap(r => r.hair?.more || []);
      a.held = {key, owner: a, label: S.heldList?.find(x => x[0] === item)?.[1] || "", stage: {body: {parts: rigged.flatMap(r => r.body.parts)}, hair: more.length ? {more} : null},
                rec: {get place() { return a.rec.place; }, get hidden() { return a.rec.hidden; }}};
      return;
    }
    S.heldStages ||= new Map();
    if (S.heldStages.has(item) && !S.heldStages.get(item)) { a.held = null; return; }   // (couldn't be had: said once)
    let r = S.heldStages.get(item);
    if (!r) {
      try { r = await api(`/api/studio/held.json?item=${encodeURIComponent(item)}`); } catch (e) { r = {error: e.message}; }
      if (r?.error || !r?.body) {
        S.heldStages.set(item, null); a.held = null;
        const what = S.heldList?.find(h => h[0] === item)?.[1] || "it", name = what === "it" ? "it" : "the " + (/^[A-Z]{2}/.test(what) ? what : what[0].toLowerCase() + what.slice(1));
        const why = (r?.error || "the tracker didn't answer").replace(/\.$/, "").replace(/^The /, "the ");
        S.err = couldnt(`give ${who(S.actors.indexOf(a))} ${name}`, why);
        return;
      }
      S.heldStages.set(item, r);
    }
    if (!(n >= 0 && n < 96)) { a.held = null; return; }
    a.held = {key, owner: a, label: r.label, stage: heldRig(r, n, r.grip, hand), rec: {get place() { return a.rec.place; }, get hidden() { return a.rec.hidden; }}};
  }
  const syncHeld = async () => { for (const a of S.actors) if (a.sk) await loadHeld(a); };
  // a view that moves each Sim's prop with them: poseActor for a Sim poses its prop too (slotOf: the prop's slot; slotOfItem: a
  // piece's, whose own shapes go on as it's drawn, moving.js)
  const heldFollow = (view, slotOf, slotOfItem) => {
    if (slotOfItem) shapeFollow(view, slotOfItem);
    const raw = view.poseActor;
    view.poseActor = (k, bones) => { raw(k, bones); const j = slotOf(k); if (j !== undefined && j >= 0) raw(j, bones); };
  };

  // everything the scene needs, fetched; then the picture is made again if what's in it changed
  async function refresh() {
    const need = S.actors.filter(a => !a.busy && (!a.stage || a.loaded !== loadKey(a.rec)) && !a.err);
    const needItems = S.items.filter(it => !it.stage && !it.err);
    const needRoom = !!roomId() && S.room?.id !== roomId();
    if (!roomId()) S.room = null;
    else if (S.room && S.scene.lot && S.room.id === roomId()) S.room.rec.place.turn = lotTurn(S.scene.lot);   // (only turned: nothing fetched)
    if (need.length || needItems.length || needRoom) {
      try { await ready3d(); } catch (e) { if (S.open && e.message) S.err = couldnt("read the game's 3D files", e.message); busy(""); draw(); return; }
      if (needRoom) await loadRoom();
      lotLift();
      let k = 0;
      const total = need.length + needItems.length;
      for (const a of need) {
        // (8.38) the share done counts this Sim's own part too, as the tracker reports it
        const at = k++, say = (pct, text) => { if (S.open) busy((total > 1 ? `Getting them ready (${at + 1} of ${total})` : `Getting ${who(S.actors.indexOf(a))} ready`) + (/animations fit/.test(text) ? ". " + text : ""), pct == null && total === 1 ? null : 100 * (at + (pct || 0) / 100) / total); };
        say(null, "");
        await whileDrawing(loadActor(a), say);
        if (!S.open) return;
      }
      for (const it of needItems) { busy(`Fetching the ${(it.label || "piece").toLowerCase()}`, 100 * k++ / total); await loadItem(it); }
      busy("");
    }
    S.actors.forEach(upFromLost); upFromMissing();
    S.actors.forEach(a => { if (a.pending && a.sk) applyPending(a); });
    S.actors.forEach((a, i) => { if (a.rec.seat) seatPlace(i); });
    if (!S.open) return;
    await syncHeld();
    if (!S.open) return;
    refVideoLoad();
    loadExtras();
    render();
    // (8.39) their skin, hair and clothes are still being read: the bar stays until each is drawn whole
    const view = S.view, text = need.length > 1 ? "Dressing them" : need.length ? `Dressing ${who(S.actors.indexOf(need[0]))}` : "";
    if (text && view && !S.busy) {
      const t = setTimeout(() => { if (S.open && S.view === view && !S.busy) busy(text); }, 250);   // (nothing shown when it's quick)
      view.whole(pct => { if (S.busy === text) busy(text, pct); }).then(() => { clearTimeout(t); if (S.busy === text) busy(""); });
    }
  }

